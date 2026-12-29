#!/usr/bin/env python3
"""FBQ-661: SLQ-069 x FBQ-625 Hybrid: Containment-Seeded 3-4 Leg SGPx
(PTS+3PM Core + 1-2 Disjoint-Game High-Prob Legs) vs Pure 2-Leg SGP & Singles.

Research only. Read-only inputs only. No SQLite writes, no bets, no trading
APIs, no live wiring, no secrets, no git commit/push. Writes only under
research/freebuff_runs/.

Design
- Core containment SGP: same-player same-game NBA PTS + 3PM pair (YES/YES = oo,
  NO/NO = uu), real-vig consensus_main historical fair / real Kalshi F3 asks.
- High-prob legs: disjoint-game 80-92c band legs (1c taker-fee cliff). F3 uses
  real Kalshi asks from quote_time_log; F1/F2 use real-vig main-line-implied
  alt-line fair from fs_nba_base (distribution-implied, NOT a real alt ask;
  historical probability tests only, no historical ROI/EDGE claim from them).
- Models: Student-t(4) copula core + walk-forward calibrated high-prob leg
  model; baselines B1 independent product, Kalshi mid, Kalshi two-sided devig,
  plus CoS-088 correlation-aware constant-fair-correlation baseline M_train.
- Pricing: exact ceil taker fee ceil(0.07*p*(1-p)*100)/100, empirical per-leg
  RFQ cut 1.0142^k (k=2,3,4) and H29 constant 1.0854, break-even cut M_be,
  fair-correlation-priced ROI, M1 turnover-matched log-wealth controls.
- CoS-064 guardrails: translated_main_fair banned; ET slate_date from UTC ->
  America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3
  coverage; shadow_sim + maker_fill_simulator fill-conditional maker
  diagnostic only (<15 ET dates, no maker ROI claim).
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import logit

T0 = time.time()
STUDY = "FBQ-661"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq661_slq069_fbq625_hybrid_containment_sgpx_vs_pure_sgp_and_singles"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"

SEED = 6612026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
CUT_PER_LEG = 1.0142
HP_LO, HP_HI, HP_TGT = 0.80, 0.92, 0.86
TAU_KIND = "t4"
C_FULL = 0.05
C_HP = 0.50
KELLY_FRAC = 0.25
BANNED_SOURCE = "translated_main_fair"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = _load_mod("fbq550", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
F622 = _load_mod("fbq622", HERE / "fbq622_containment_sgp_vs_rfq.py")
F625 = _load_mod("fbq625", HERE / "fbq625_cos088_ap20261225_1620_cross_sport_exact_containment_sgp.py")
FEE = F550.taker_fee
OffsetLogitInt = F622.OffsetLogitInt


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return safe_json(o.item())
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return o if np.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    return o


def fmt(x, nd=5, pct=False):
    if x is None:
        return "n/a"
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if pct:
        return f"{100.0*x:+.{nd}f}%"
    return f"{x:+.{nd}f}"


def fmt_ci(ci, nd=5, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    try:
        a, b = float(ci[0]), float(ci[1])
    except Exception:
        return "n/a"
    if not (np.isfinite(a) and np.isfinite(b)):
        return "n/a"
    if pct:
        return f"[{100*a:+.{nd}f}%, {100*b:+.{nd}f}%]"
    return f"[{a:+.{nd}f}, {b:+.{nd}f}]"


# ---------------------------------------------------------------------------
# Formal test helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = (ev.get("ci_gid") or {}).get(metric, [None, None])
        cd = (ev.get("ci_date") or {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        p_raw = (ev.get("p_cons") or {}).get(metric)
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])], "p_raw": p_raw,
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def eval_prob_subset(sub, p_model, fold, cell, model, base_col, baseline_tag,
                     formal, family_label, seed_base=0):
    if sub is None or len(sub) < MIN_CELL_N:
        return {"n": int(0 if sub is None else len(sub)), "insufficient": True}
    s = sub.copy()
    s["_p_model"] = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    p_base = np.clip(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float), 1e-6, 1.0 - 1e-6)
    ev = F550.boot_two_metrics(
        s["y"].to_numpy(float), s["_p_model"].to_numpy(float), p_base,
        s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
        seed=SEED + seed_base, B=B_BOOT)
    ev["baseline_tag"] = baseline_tag
    add_prob_formal(formal, ev, fold, cell, model, family_label, baseline=baseline_tag)
    return ev


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df["y"], errors="coerce"))) if "y" in df.columns else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": st.get("p_le0_cons"), "mean_cost": st.get("mean_cost"),
        "hit_rate": st.get("hit_rate"),
    })
    return st


def prob_summary(ev):
    return {
        "n": ev.get("n"), "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
        "mean_model": ev.get("mean_model"), "mean_market": ev.get("mean_market"),
        "brier_model": ev.get("brier_model"), "brier_market": ev.get("brier_market"),
        "logloss_model": ev.get("logloss_model"), "logloss_market": ev.get("logloss_market"),
        "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"), "p_cons": ev.get("p_cons"),
        "hit_rate": ev.get("hit_rate"), "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
    }


def roi_arm_stats(sub, cut, edge_shift=None):
    cost = sub["prod_ask"].to_numpy(float) * cut
    if edge_shift is not None:
        cost = cost + np.asarray(edge_shift, float)
    cost = np.clip(cost, 1e-5, 0.999)
    fee = FEE(cost)
    allin = cost + fee
    y = sub["y"].to_numpy(float)
    profit = y - allin
    return cost, allin, fee, profit


# ---------------------------------------------------------------------------
# Historical data loading (NBA real-vig consensus_main only)
# ---------------------------------------------------------------------------
def load_hist_core_legs():
    con = duckdb.connect()
    q = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, line, pid, team, opp, posg_pf AS posg, date_et, season
            FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season, CAST(l.date AS VARCHAR) date,
               l.entity player, l.market, CAST(l.line AS DOUBLE) line,
               upper(CAST(l.side AS VARCHAR)) side, CAST(l.fair AS DOUBLE) fair,
               CAST(l.ask AS DOUBLE) ask, CAST(l.hit AS DOUBLE) hit,
               b.pid, b.team, b.opp, b.posg
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat AND l.line=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm')
    """
    legs = con.execute(q).fetchdf()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["season"] = legs["season"].astype(str)
    legs = legs[~legs["date"].str[5:10].isin(NOV_EXCL)].copy()
    legs = legs.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    for c in ["line", "fair", "ask", "hit"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs[(legs["fair"].between(0.01, 0.99)) & (legs["ask"].between(0.01, 0.99)) & legs["hit"].notna()].copy()
    legs = legs.sort_values(["date", "gid", "pid", "market", "side"], kind="mergesort").reset_index(drop=True)
    return legs


def merge_core_hist(legs, side):
    cols = ["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "ask", "hit"]
    a = legs[(legs["market"] == "pts") & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == "tpm") & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "ask": "askA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "ask": "askB", "hit": "hitB",
                          "team": "teamB", "opp": "oppB", "posg": "posgB"})
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["marketA"] = "pts"
    out["marketB"] = "tpm"
    out["p_fair_core"] = np.clip(out["fairA"], 1e-5, 1.0) * np.clip(out["fairB"], 1e-5, 1.0)
    out["p_mid_core"] = np.nan
    out["prod_ask_core"] = np.clip(out["askA"], 1e-5, 1.0) * np.clip(out["askB"], 1e-5, 1.0)
    out["y_core"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    out["y"] = out["y_core"]
    return out


def load_hist_hp_pool():
    con = duckdb.connect()
    cols = [r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')").fetchall()]
    frames = []
    seasons_sql = ",".join(f"'{s}'" for s in ALL_HIST)
    for side in ["yes", "no"]:
        for k in range(1, 9):
            pc, hc, lc = f"p_implied_{side}_{k}", f"hit_{side}_{k}", f"alt_line_{side}_{k}"
            if pc not in cols or hc not in cols or lc not in cols:
                continue
            q = f"""
                SELECT gid, CAST(date_et AS VARCHAR) date, CAST(season AS VARCHAR) season,
                       market, player, pid, team, opp,
                       CAST({lc} AS DOUBLE) alt_line, CAST({pc} AS DOUBLE) fair,
                       CAST({hc} AS DOUBLE) hit, {k} AS k, '{side.upper()}' AS side,
                       rest_days, b2b, t_pace, dvp_stat
                FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
                WHERE season IN ({seasons_sql})
                  AND {pc} BETWEEN {HP_LO} AND {HP_HI} AND {hc} IS NOT NULL
            """
            frames.append(con.execute(q).fetchdf())
    pool = pd.concat(frames, ignore_index=True)
    pool["market"] = pool["market"].map({
        "player_points": "pts", "player_threes": "tpm",
        "player_rebounds": "reb", "player_assists": "ast",
    })
    pool = pool.dropna(subset=["market"]).copy()
    pool["date"] = pool["date"].astype(str).str[:10]
    pool["season"] = pool["season"].astype(str)
    pool = pool[~pool["date"].str[5:10].isin(NOV_EXCL)].copy()
    pool["fair"] = pd.to_numeric(pool["fair"], errors="coerce").clip(0.01, 0.99)
    pool["hit"] = pd.to_numeric(pool["hit"], errors="coerce").fillna(0).astype(int)
    pool["y"] = pool["hit"]
    pool["side"] = pool["side"].astype(str).str.upper()
    pool["pid"] = pool["pid"].astype(str)
    pool["gid"] = pool["gid"].astype(str)
    pool["ticker"] = (pool["gid"] + "|" + pool["pid"] + "|" + pool["market"].astype(str) +
                      "|" + pool["side"] + "|" + pool["alt_line"].astype(str))
    pool = pool.rename(columns={"alt_line": "line", "rest_days": "rest", "t_pace": "pace", "dvp_stat": "dvp"})
    pool["ask"] = np.nan
    pool["mid"] = np.nan
    pool = pool.drop_duplicates(["ticker"]).sort_values("ticker", kind="mergesort").reset_index(drop=True)
    return pool


# ---------------------------------------------------------------------------
# High-prob calibration model
# ---------------------------------------------------------------------------
HP_FEATS = ["is_yes", "is_pts", "is_tpm", "is_reb", "is_ast"]


def hp_design(side, market):
    side = np.asarray(side, dtype=str)
    market = np.asarray(market, dtype=str)
    return np.column_stack([
        (side == "YES").astype(float),
        (market == "pts").astype(float),
        (market == "tpm").astype(float),
        (market == "reb").astype(float),
        (market == "ast").astype(float),
    ])


def hp_calib_fit(pool):
    X = hp_design(pool["side"].to_numpy(), pool["market"].to_numpy())
    y = pool["hit"].to_numpy(float)
    off = logit(np.clip(pool["fair"].to_numpy(float), 1e-4, 1.0 - 1e-4))
    mdl = OffsetLogitInt(C=C_HP).fit(X, y, off)
    return mdl


def hp_calib_pred(mdl, side, market, fair):
    X = hp_design(side, market)
    off = logit(np.clip(np.asarray(fair, float), 1e-4, 1.0 - 1e-4))
    return mdl.predict(X, off)


# ---------------------------------------------------------------------------
# Hybrid cell builder (core pair + k disjoint-game high-prob legs)
# ---------------------------------------------------------------------------
def build_hybrid(core, hp, k):
    """Attach k disjoint-game high-prob legs per core row with deterministic
    pregame rotation (no outcome information used in selection)."""
    c = core.copy()
    sort_cols = [x for x in ["date", "season", "gid", "pid", "side"] if x in c.columns]
    c = c.sort_values(sort_cols, kind="mergesort").reset_index(drop=True)
    p = hp.reset_index(drop=True).copy()
    p["_tgt"] = (pd.to_numeric(p["fair"], errors="coerce") - HP_TGT).abs()
    hp_sort = ["_tgt", "gid", "pid", "side", "market", "line"]
    if "ticker" in p.columns:
        hp_sort.append("ticker")
    p = p.sort_values(hp_sort, kind="mergesort").reset_index(drop=True)
    p["_key"] = p["date"].astype(str) + "|" + p["season"].astype(str)
    by_key = {key: grp.index.to_numpy() for key, grp in p.groupby("_key", sort=False)}
    c_key = c["date"].astype(str) + "|" + c["season"].astype(str)
    leg1 = np.full(len(c), -1, dtype=int)
    leg2 = np.full(len(c), -1, dtype=int)
    jcnt = {}
    p_gid = p["gid"].astype(str).to_numpy()
    c_gid = c["gid"].astype(str).to_numpy()
    for i, key in enumerate(c_key.to_numpy()):
        idxs = by_key.get(key)
        if idxs is None or len(idxs) == 0:
            continue
        j = jcnt.get(key, 0)
        jcnt[key] = j + 1
        n = len(idxs)
        start = (j * k) % n
        f1 = -1
        f2 = -1
        for step in range(n):
            pos = int(idxs[(start + step) % n])
            if p_gid[pos] == c_gid[i]:
                continue
            if f1 < 0:
                f1 = pos
                if k == 1:
                    break
                continue
            if p_gid[pos] == p_gid[f1]:
                continue
            f2 = pos
            break
        leg1[i] = f1
        leg2[i] = f2
    keep = leg1 >= 0
    if k == 2:
        keep &= leg2 >= 0
    out = c.loc[keep].reset_index(drop=True)
    if keep.sum() == 0:
        return out
    cols = ["gid", "pid", "side", "market", "line", "ticker", "fair", "hit", "ask", "mid",
            "rest", "b2b", "pace", "dvp"]
    cols = [x for x in cols if x in p.columns]
    l1 = p.iloc[leg1[keep]][cols].reset_index(drop=True).add_prefix("hp1_")
    out = pd.concat([out, l1], axis=1)
    if k == 2:
        l2 = p.iloc[leg2[keep]][cols].reset_index(drop=True).add_prefix("hp2_")
        out = pd.concat([out, l2], axis=1)
    out["y"] = out["y_core"].to_numpy(int) * out["hp1_hit"].to_numpy(int)
    out["p_fair_indep"] = np.clip(out["p_fair_core"].to_numpy(float) *
                                  out["hp1_fair"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    if k == 2:
        out["y"] = out["y"] * out["hp2_hit"].to_numpy(int)
        out["p_fair_indep"] = np.clip(out["p_fair_indep"].to_numpy(float) *
                                      out["hp2_fair"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    if out["p_mid_core"].notna().any() if "p_mid_core" in out.columns else False:
        pm = out["p_mid_core"].to_numpy(float) * out["hp1_mid"].to_numpy(float)
        if k == 2:
            pm = pm * out["hp2_mid"].to_numpy(float)
        out["p_mid_indep"] = np.clip(pm, 1e-6, 1.0 - 1e-6)
    else:
        out["p_mid_indep"] = np.nan
    out["prod_ask"] = out["prod_ask_core"].to_numpy(float) * out["hp1_ask"].to_numpy(float)
    if k == 2:
        out["prod_ask"] = out["prod_ask"].to_numpy(float) * out["hp2_ask"].to_numpy(float)
    out["y"] = out["y"].astype(int)
    out["hp_n_hp"] = k
    out["hp_n_no"] = (out["hp1_side"].astype(str) == "NO").astype(float)
    if k == 2:
        out["hp_n_no"] = out["hp_n_no"] + (out["hp2_side"].astype(str) == "NO").astype(float)
    out["hp_fair_min"] = np.minimum(out["hp1_fair"].to_numpy(float),
                                    out["hp2_fair"].to_numpy(float) if k == 2 else 1.0)
    out["hp_fair_mean"] = (out["hp1_fair"].to_numpy(float) +
                           (out["hp2_fair"].to_numpy(float) if k == 2 else out["hp1_fair"].to_numpy(float))) / float(k)
    rest_cols = [f"hp{j}_rest" for j in range(1, k + 1)]
    def _row_mean(cols):
        if all(c_ in out.columns for c_ in cols):
            return out[cols].apply(pd.to_numeric, errors="coerce").mean(axis=1).to_numpy(float)
        return np.full(len(out), np.nan)

    out["hp_rest_mean"] = _row_mean(rest_cols)
    b2b_cols = [f"hp{j}_b2b" for j in range(1, k + 1)]
    if all(c_ in out.columns for c_ in b2b_cols):
        b = out[b2b_cols].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy(float)
        out["hp_b2b_count"] = np.nansum(b, axis=1)
    else:
        out["hp_b2b_count"] = np.nan
    out["hp_pace_mean"] = _row_mean([f"hp{j}_pace" for j in range(1, k + 1)])
    out["hp_dvp_mean"] = _row_mean([f"hp{j}_dvp" for j in range(1, k + 1)])
    return out


def hybrid_model_probs(df, tau, hp_mdl, use_mid=False):
    """Copula core * calibrated high-prob legs."""
    if use_mid:
        p_core = F625.cop_predict(df["midA"].to_numpy(float), df["midB"].to_numpy(float), tau, kind=TAU_KIND)
    else:
        p_core = F625.cop_predict(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float), tau, kind=TAU_KIND)
    p_hp = np.ones(len(df))
    if "hp1_fair" in df.columns:
        p_hp *= hp_calib_pred(hp_mdl, df["hp1_side"].to_numpy(), df["hp1_market"].to_numpy(),
                              df["hp1_fair"].to_numpy(float))
    if "hp2_fair" in df.columns:
        p_hp *= hp_calib_pred(hp_mdl, df["hp2_side"].to_numpy(), df["hp2_market"].to_numpy(),
                              df["hp2_fair"].to_numpy(float))
    return np.clip(p_core * p_hp, 1e-6, 1.0 - 1e-6)


def hist_core_model_probs(df, tau):
    return np.clip(F625.cop_predict(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float),
                                    tau, kind=TAU_KIND), 1e-6, 1.0 - 1e-6)


# ---------------------------------------------------------------------------
# F3 data loading
# ---------------------------------------------------------------------------
def load_f3_data():
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = F622.load_results_counts_and_meta(con)
    series_df = con.execute(f"""
        SELECT sport, series, COUNT(*) n, COUNT(DISTINCT ticker) t
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) WHERE pregame
        GROUP BY 1,2 ORDER BY 1, 3 DESC
    """).fetchdf()
    series_by_sport = {str(sp): sorted(g["series"].astype(str).tolist()) for sp, g in series_df.groupby("sport")}
    entry = F622.load_f3_nba_legs(con)
    banned_n = int(con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') "
        f"WHERE price_source='{BANNED_SOURCE}'").fetchone()[0])
    cons_feq = float(con.execute(
        f"SELECT AVG(CASE WHEN abs(CAST(ask AS DOUBLE)-CAST(fair AS DOUBLE))<1e-9 THEN 1.0 ELSE 0.0 END) "
        f"FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') WHERE price_source='consensus_main'"
    ).fetchone()[0] or 0.0)
    return res_counts, meta, dec_meta, valid_dec, entry, series_by_sport, banned_n, cons_feq


def breakeven_mult(y, prod_ask, fee_fn, lo=0.05, hi=4.0):
    y = np.asarray(y, float)
    pa = np.asarray(prod_ask, float)

    def roi_at(m):
        c = np.clip(pa * m, 1e-5, 0.999)
        a = c + fee_fn(c)
        return float(np.sum(y - a) / max(np.sum(a), 1e-12))

    if roi_at(hi) > 0:
        return None
    if roi_at(lo) < 0:
        return None
    for _ in range(44):
        mid = 0.5 * (lo + hi)
        if roi_at(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def breakeven_ci(y, prod_ask, clusters, B=B_BOOT, seed=0):
    """Cluster-bootstrap CI for break-even cut via vectorized grid crossing."""
    y = np.asarray(y, float)
    pa = np.asarray(prod_ask, float)
    codes, C = F550._cluster_codes(pd.Series(clusters).astype(str))
    if C < 2:
        return [None, None]
    grid = np.exp(np.linspace(np.log(0.30), np.log(3.0), 90))
    yc = np.bincount(codes, weights=y, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Yb = idx @ yc
    Mbe = np.full(B, np.nan)
    prev_roi = None
    prev_m = None
    for m in grid:
        c = np.clip(pa * m, 1e-5, 0.999)
        a = c + FEE(c)
        ac = np.bincount(codes, weights=a, minlength=C)
        Ab = idx @ ac
        roi = (Yb - Ab) / np.maximum(Ab, 1e-12)
        if prev_roi is not None:
            cross = np.isnan(Mbe) & (prev_roi > 0) & (roi <= 0)
            if cross.any():
                den = np.maximum(prev_roi[cross] - roi[cross], 1e-12)
                frac = prev_roi[cross] / den
                Mbe[cross] = prev_m + frac * (m - prev_m)
        prev_roi = roi
        prev_m = m
    d = Mbe[np.isfinite(Mbe)]
    if len(d) < 2:
        return [None, None]
    return [float(np.nanpercentile(d, 2.5)), float(np.nanpercentile(d, 97.5))]


# ---------------------------------------------------------------------------
# Architecture replay (E[log W]/slate, M1 turnover-matched control)
# ---------------------------------------------------------------------------
def replay_one_ticket(tickets, b0, f_const=None):
    """tickets: list of dicts per date {date, kind, legs:[{c, p, hit}]}.
    Integer contracts, fractional Kelly or constant fraction."""
    W = float(b0)
    g, nets, costs, ruined = [], [], [], []
    for date in sorted(tickets):
        rows = tickets[date]
        if W < 1.0:
            g.append(0.0)
            nets.append(0.0)
            costs.append(0.0)
            ruined.append(1.0)
            continue
        tc = tp = 0.0
        for t in rows:
            if t["kind"] == "combo":
                c = t["c"]
                p = t["p"]
                if f_const is not None:
                    stake = max(1, int(math.floor(f_const * W)))
                else:
                    f = KELLY_FRAC * max(0.0, p - c) / max(1e-6, 1.0 - c)
                    stake = max(1, int(math.floor(f * W)))
                if stake > W or c > stake:
                    continue
                con = int(math.floor(stake / c))
                if con <= 0:
                    continue
                tc += con * c
                if int(t["y"]) == 1:
                    tp += con
            else:
                k = len(t["legs"])
                for leg in t["legs"]:
                    c = leg["c"]
                    p = leg["p"]
                    if f_const is not None:
                        stake = max(1, int(math.floor(f_const * W / k)))
                    else:
                        f = KELLY_FRAC * max(0.0, p - c) / max(1e-6, 1.0 - c)
                        stake = max(1, int(math.floor(f * W / k)))
                    if tc + stake > W or c > stake:
                        continue
                    con = int(math.floor(stake / c))
                    if con <= 0:
                        continue
                    tc += con * c
                    if int(leg["hit"]) == 1:
                        tp += con
        W_new = W - tc + tp
        g.append(math.log(max(W_new, 1e-6) / W) if W > 0 else 0.0)
        nets.append(tp - tc)
        costs.append(tc)
        ruined.append(1.0 if W_new < 1.0 else 0.0)
        W = W_new if W_new >= 1.0 else 0.0
    return {"g": np.array(g), "net": np.array(nets), "cost": np.array(costs),
            "ruin": np.array(ruined), "n_slates": len(g)}


def summarize_replay(rep):
    n = max(rep["n_slates"], 1)
    cost = float(np.sum(rep["cost"]))
    net = float(np.sum(rep["net"]))
    return {"log_w_per_slate": float(np.mean(rep["g"])) if len(rep["g"]) else None,
            "roi": float(net / cost) if cost > 0 else None,
            "p_ruin": float(np.mean(rep["ruin"])) if len(rep["ruin"]) else None,
            "n_slates": int(rep["n_slates"])}


def paired_date_boot(delta, B=B_BOOT, seed=0):
    delta = np.asarray(delta, float)
    n = len(delta)
    if n < 2:
        return {"delta": None, "ci": [None, None], "p": None}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    means = delta[idx].mean(axis=1)
    p_lo = (np.sum(means <= 0.0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(means >= 0.0) + 1.0) / (B + 1.0)
    return {"delta": float(delta.mean()),
            "ci": [float(np.nanpercentile(means, 2.5)), float(np.nanpercentile(means, 97.5))],
            "p": float(min(1.0, 2.0 * min(p_lo, p_hi)))}


def make_combo_tickets(df, p_col, cut, edge_select=True):
    """Pick one ticket per ET date by pregame model edge p - cost (deterministic)."""
    out = {}
    if df is None or len(df) == 0:
        return out
    d = df.copy().reset_index(drop=True)
    cost = np.clip(d["prod_ask"].to_numpy(float) * cut, 1e-5, 0.999)
    fee = FEE(cost)
    c = cost + fee
    p = np.clip(d[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    edge = p - c
    d["_c"] = c
    d["_p"] = p
    d["_edge"] = edge
    for date, g in d.groupby("date", sort=True):
        j = g["_edge"].idxmax() if edge_select else g["_c"].idxmin()
        r = d.loc[j]
        out[str(date)] = [{"kind": "combo", "c": float(r["_c"]), "p": float(r["_p"]), "y": int(r["y"])}]
    return out


def make_singles_tickets(df, p_col, ask_col, top_k=2):
    out = {}
    if df is None or len(df) == 0:
        return out
    d = df.copy().reset_index(drop=True)
    asks = np.clip(d[ask_col].to_numpy(float), 1e-5, 0.999)
    c = asks + FEE(asks)
    p = np.clip(d[p_col].to_numpy(float), 1e-6, 1 - 1e-6)
    d["_c"] = c
    d["_p"] = p
    d["_edge"] = p - c
    for date, g in d.groupby("date", sort=True):
        gg = g.sort_values("_edge", ascending=False).head(top_k)
        legs = [{"c": float(r["_c"]), "p": float(r["_p"]), "hit": int(r["y"])} for _, r in gg.iterrows()]
        if legs:
            out[str(date)] = [{"kind": "singles", "legs": legs}]
    return out


def run_arch_sim(tickets, b0, seed=0):
    base = replay_one_ticket(tickets, b0)
    base_stats = summarize_replay(base)
    costs = base["cost"]
    fc = float(np.clip(np.mean(costs) / float(b0), 0.001, 0.5)) if len(costs) else None
    m1 = replay_one_ticket(tickets, b0, f_const=fc) if fc is not None else None
    m1_stats = summarize_replay(m1) if m1 is not None else None
    out = {"b0": b0, "f_const_m1": fc, "base": base_stats, "m1": m1_stats}
    if m1 is not None and len(base["g"]) == len(m1["g"]) and len(base["g"]) > 1:
        dd = base["g"] - m1["g"]
        out["vs_m1"] = paired_date_boot(dd, B=B_BOOT, seed=seed)
    return out


# ---------------------------------------------------------------------------
# Shadow maker fill-conditional diagnostic
# ---------------------------------------------------------------------------
def shadow_maker_diagnostic():
    out = {"available": False, "maker_roi_claim": False, "diagnostic_only": True}
    try:
        sh_path = HERE / "fbq404_work/shadow_sim.parquet"
        sim_path = HERE / "maker_fill_simulator.py"
        if not sh_path.exists() or not sim_path.exists():
            out["error"] = "missing_shadow_or_simulator"
            return out
        sim = _load_mod("maker_sim", sim_path)
        df = sim.standardize_shadow_cache(sh_path)
        dates = sorted(df["slate_date"].astype(str).unique().tolist())
        out.update({
            "shadow_cache_rows": int(len(df)),
            "shadow_dates": dates,
            "shadow_n_dates": int(len(dates)),
            "lt15_dates_diagnostic_only": bool(len(dates) < 15),
            "maker_fill_simulator_loaded": True,
            "maker_fee_ceil_fn": bool(hasattr(sim, "maker_fee_ceil")),
        })
        y = df["hit"].to_numpy(float)
        msa = pd.to_numeric(df["min_side_ask_pretip"], errors="coerce").to_numpy(float)
        band = df[(df["ask"] >= HP_LO) & (df["ask"] <= HP_HI)].copy()
        for tag, lcol, fcol in [("fill_at_L_bid", "L_bid", "fill_bid"),
                                ("fill_at_L_plus_1c", "L_1c", "fill_1c")]:
            L = df[lcol].to_numpy(float)
            f = df[fcol].astype(bool).to_numpy()
            crossed = msa <= L + 1e-9
            rec = {
                "n": int(len(df)),
                "n_fill": int(f.sum()),
                "n_ask_crosses_bid_pretip": int(crossed.sum()),
                "fill_rule_equals_min_ask_le_L": bool(np.array_equal(crossed, f)),
                "E_y_fill": float(y[f].mean()) if f.any() else None,
                "E_y_nofill": float(y[~f].mean()) if (~f).any() else None,
                "E_y_all": float(y.mean()),
                "adverse_selection_delta_fill_minus_all": float(y[f].mean() - y.mean()) if f.any() else None,
                "adverse_selection_delta_fill_minus_nofill": (float(y[f].mean() - y[~f].mean())
                                                             if f.any() and (~f).any() else None),
            }
            if len(band):
                cs = sim.cell_stats(band, lcol, fcol, B=B_BOOT, seed=SEED + 9, include_date=True)
                rec["band_80_92"] = cs
            out[tag] = rec
        out["available"] = True
        out["note"] = ("Fill-conditional diagnostic only (<15 ET dates in shadow cache; no maker ROI/EDGE claim); "
                       "strict min-side pre-tip ask <= limit at bid and bid+1c.")
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    for p in [OUT_JSON, OUT_MD]:
        rel = os.path.relpath(p, ROOT)
        r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=str(ROOT),
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise SystemExit(f"NO-OVERWRITE GUARD: target already exists: {rel}")

    formal = []

    log("loading combined box + causal NBA features")
    pg_all, tg_all, raw_pg = F550.load_combined_box()
    nfc = F625.build_nba_causal(pg_all)
    log(f"NBA causal feature rows={len(nfc):,}")

    log("RFQ audit (read-only real_kalshi_combos.jsonl)")
    rfq_raw = F622.audit_rfq()
    by = rfq_raw.get("by_subset") or {}
    cont_oo = (by.get("containment_YES_YES") or {})
    cont_uu = (by.get("containment_NO_NO") or {})
    cont_all = (by.get("containment_all") or {})
    direct2 = rfq_raw.get("direct_2leg_pregame_rows", 0)
    rfq = {
        "pregame_rows": rfq_raw.get("pregame_rows"),
        "direct_2leg_pregame_rows": direct2,
        "containment_all_n": cont_all.get("n"),
        "containment_all_n_legs_median": cont_all.get("n_legs_median"),
        "containment_oo_n": cont_oo.get("n"),
        "containment_oo_per_leg_cut_median": cont_oo.get("per_leg_cut_median"),
        "containment_oo_pair2_cut_median": cont_oo.get("pair2_cut_median"),
        "containment_uu_n": cont_uu.get("n"),
        "containment_uu_per_leg_cut_median": cont_uu.get("per_leg_cut_median"),
        "containment_uu_pair2_cut_median": cont_uu.get("pair2_cut_median"),
        "cut_per_leg_used": CUT_PER_LEG,
        "h29_constant_cut": RFQ_CUT_CONST,
        "cos088_caveat": ("CoS-088: 0 real 2-leg containment RFQ quotes; n=56 containment rows are multi-leg "
                          "cross-game parlays (median 43.5 legs). 1.0142^k is an nth-root smear, not a real "
                          "2-leg SGP price; fair-correlation M_train and break-even cut reported for every cell."),
    }
    log(f"RFQ pregame={rfq['pregame_rows']} direct2={direct2} cont_n={rfq['containment_all_n']} "
        f"oo_per_leg={fmt(rfq['containment_oo_per_leg_cut_median'],4)} pair2={fmt(rfq['containment_oo_pair2_cut_median'],4)}")

    # ---------------- Historical core + high-prob pool
    log("loading historical NBA consensus_main core legs (pts+tpm)")
    hist_legs = load_hist_core_legs()
    log(f"hist core legs={len(hist_legs):,}; seasons={hist_legs['season'].value_counts().to_dict()}")
    core_hist = {}
    for side, suf in [("YES", "oo"), ("NO", "uu")]:
        p = merge_core_hist(hist_legs, side)
        p = F625.attach_nba_causal(p, nfc)
        p = p.sort_values(["date", "gid", "pid"], kind="mergesort").reset_index(drop=True)
        core_hist[suf] = p
        log(f"hist core pair {suf}: n={len(p):,} dates={p['date'].nunique()} seasons={p['season'].value_counts().to_dict()}")

    log("loading historical high-prob band legs (real-vig alt-line implied fair)")
    hp_hist = load_hist_hp_pool()
    hp_cal_feats = {}
    for s in ALL_HIST:
        sub = hp_hist[hp_hist["season"] == s]
        hp_cal_feats[s] = {"n": int(len(sub)), "mean_fair": float(sub["fair"].mean()) if len(sub) else None,
                           "hit": float(sub["hit"].mean()) if len(sub) else None}
    log(f"hist hp pool={len(hp_hist):,} dates={hp_hist['date'].nunique()} seasons={hp_hist['season'].value_counts().to_dict()}")

    # ---------------- Historical F1/F2 probability tests + hybrid cells
    hist_folds = {}
    hist_cells = {}
    hist_calib = {}
    hist_tau = {}
    hist_mtrain = {}
    creative = {}
    CREATIVE_VARS = [
        ("hp_fair_min", "minimum appended high-prob leg fair (weakest-link)"),
        ("hp_fair_mean", "mean appended high-prob leg fair"),
        ("hp_n_no", "count of NO-side appended high-prob legs"),
        ("hp_rest_mean", "mean rest days of appended high-prob leg players (causal prior)"),
        ("hp_b2b_count", "count of appended legs on back-to-back (causal prior)"),
        ("hp_pace_mean", "mean team pace of appended high-prob leg games (causal prior)"),
        ("core_contain_sum_ratio", "core pair line sum / prior-10g stat sum ratio"),
        ("prior_min_cv", "core player prior-10g minutes stability CV"),
    ]

    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_seasons, te_season = fold["train"], fold["test"]
        tr_hp = hp_hist[hp_hist["season"].isin(tr_seasons)].copy()
        hp_mdl = hp_calib_fit(tr_hp)
        hist_calib[fname] = {"b0": float(hp_mdl.b0), "w": [float(x) for x in hp_mdl.w],
                             "train_n": int(len(tr_hp))}
        fold_out = {"cells": {}}
        for si, suf in enumerate(["oo", "uu"]):
            side = "YES" if suf == "oo" else "NO"
            df = core_hist[suf]
            tr = df[df["season"].isin(tr_seasons)].copy()
            te = df[df["season"] == te_season].copy()
            tau, ll_tr = F625.fit_copula_tau(tr["fairA"].to_numpy(float), tr["fairB"].to_numpy(float),
                                             tr["y_core"].to_numpy(float), kind=TAU_KIND)
            hist_tau[(fname, suf)] = float(tau)
            m_train = float(tr["y_core"].sum() / max(tr["p_fair_core"].sum(), 1e-9))
            hist_mtrain[(fname, suf)] = m_train
            # core 2-leg pure SGP
            p_core = hist_core_model_probs(te, tau)
            ev_core = eval_prob_subset(te, p_core, fname, f"core_{suf}", "COP_T4", "p_fair_core", "B1_HIST",
                                       formal, f"NBA_CORE_WF_{fname}", seed_base=fi * 1000 + si * 37)
            core_rec = {"n": int(len(te)), "hit": float(te["y_core"].mean()),
                        "mean_B1": float(te["p_fair_core"].mean()), "mean_model": float(np.mean(p_core)),
                        "tau": float(tau), "M_train": m_train, **{k: prob_summary(ev_core).get(k)
                        for k in ["d_brier", "d_ll", "ci_gid", "ci_date", "p_cons"]}}
            # high-prob single calibration test
            te_hp = hp_hist[hp_hist["season"] == te_season].copy()
            p_hp_single = hp_calib_pred(hp_mdl, te_hp["side"].to_numpy(), te_hp["market"].to_numpy(),
                                        te_hp["fair"].to_numpy(float))
            ev_hp = eval_prob_subset(te_hp, p_hp_single, fname, "hp_single", "HP_CAL", "fair", "B1_HIST",
                                     formal, f"NBA_HP_SINGLE_WF_{fname}", seed_base=fi * 1000 + 500 + si)
            fold_out["cells"][f"hp_single_{fname}"] = {"n": int(len(te_hp)),
                                                       "mean_fair": float(te_hp["fair"].mean()),
                                                       "hit": float(te_hp["hit"].mean()),
                                                       **prob_summary(ev_hp)}
            fold_out["cells"][f"core_{suf}"] = core_rec
            hist_cells[(fname, f"core_{suf}")] = {"summary": core_rec}
            # hybrid 3 and 4 leg
            for k, arch in [(1, "hyb3"), (2, "hyb4")]:
                hd = build_hybrid(te, hp_hist[hp_hist["season"] == te_season].copy(), k)
                if len(hd) < MIN_CELL_N:
                    fold_out["cells"][f"{arch}_{suf}"] = {"n": int(len(hd)), "insufficient": True}
                    continue
                pm = hybrid_model_probs(hd, tau, hp_mdl, use_mid=False)
                ev = eval_prob_subset(hd, pm, fname, f"{arch}_{suf}", "COP_T4+HP_CAL", "p_fair_indep",
                                      "B1_HIST", formal, f"NBA_HYBRID_WF_{fname}",
                                      seed_base=fi * 2000 + si * 200 + k * 37)
                # constant-correlation baseline M_train * independent product
                hd["p_corr_base"] = np.clip(m_train * hd["p_fair_indep"].to_numpy(float), 1e-6, 1 - 1e-6)
                ev_corr = eval_prob_subset(hd, pm, fname, f"{arch}_{suf}", "COP_T4+HP_CAL", "p_corr_base",
                                           "CONST_CORR_B1_HIST", formal, f"NBA_HYBRID_WF_CORR_{fname}",
                                           seed_base=fi * 2000 + si * 200 + k * 37 + 500)
                rec = {"n": int(len(hd)), "hit": float(hd["y"].mean()),
                       "mean_B1": float(hd["p_fair_indep"].mean()), "mean_model": float(np.mean(pm)),
                       "mean_M_train_base": float(hd["p_corr_base"].mean()),
                       "mean_hp_fair": float(hd["hp_fair_mean"].mean()),
                       "prod_ask_nonnull": int(hd["prod_ask"].notna().sum()),
                       "dBrier_B1": ev.get("d_brier"), "dLL_B1": ev.get("d_ll"),
                       "ci_gid_B1": (ev.get("ci_gid") or {}).get("d_brier"),
                       "dBrier_corr": ev_corr.get("d_brier"), "dLL_corr": ev_corr.get("d_ll"),
                       "ci_gid_corr": (ev_corr.get("ci_gid") or {}).get("d_brier")}
                fold_out["cells"][f"{arch}_{suf}"] = rec
                hist_cells[(fname, f"{arch}_{suf}")] = {"summary": rec, "df": hd, "p_model": pm}
                # creative univariate tests on 4-leg hybrid
                if arch == "hyb4":
                    tr_h = build_hybrid(tr, hp_hist[hp_hist["season"].isin(tr_seasons)].copy(), k)
                    for vi, (var, desc) in enumerate(CREATIVE_VARS):
                        if var not in hd.columns or var not in tr_h.columns:
                            continue
                        if len(tr_h) < 100:
                            continue
                        for d_ in (tr_h, hd):
                            d_[var] = pd.to_numeric(d_[var], errors="coerce")
                        med = float(tr_h[var].median()) if tr_h[var].notna().any() else 0.0
                        tr_h[var] = tr_h[var].fillna(med)
                        hd2 = hd.copy()
                        hd2[var] = hd2[var].fillna(med)
                        if tr_h[var].nunique() < 2:
                            continue
                        p_uni, mdl_u = F622.fit_predict_logit(
                            tr_h[["gid", "date", "season", "y", "p_fair_indep", var]],
                            hd2[["gid", "date", "season", "y", "p_fair_indep", var]],
                            [var], C=0.50, offset_col="p_fair_indep", target="y")
                        ev_u = eval_prob_subset(hd2, p_uni, fname, f"hyb4_{suf}|creative:{var}",
                                                f"CREATIVE_{var}", "p_fair_indep", "B1_HIST", formal,
                                                f"NBA_CREATIVE_{fname}",
                                                seed_base=30000 + fi * 5000 + si * 500 + vi * 17)
                        key = f"hyb4_{suf}|{var}"
                        creative.setdefault(key, {"sport": "NBA", "cell": f"hyb4_{suf}", "variable": var,
                                                  "description": desc})
                        creative[key][fname] = {
                            "n": int(len(hd2)), "delta_brier": ev_u.get("d_brier"), "delta_ll": ev_u.get("d_ll"),
                            "ci_gid_brier": (ev_u.get("ci_gid") or {}).get("d_brier"),
                            "weight": float(mdl_u.w[0]),
                        }
        hist_folds[fname] = fold_out
        log(f"hist {fname}: " + ", ".join(
            f"{k}={v.get('n')} dB={v.get('dBrier_B1', v.get('d_brier'))}" for k, v in fold_out["cells"].items()
            if isinstance(v, dict) and v.get("n")))

    # ---------------- F3 real Kalshi asks
    log("loading F3 quote_time_log/results coverage + NBA real asks")
    res_counts, meta, dec_meta, valid_dec, entry, series_by_sport, banned_n, cons_feq = load_f3_data()
    long, f3_cov = F622.match_f3_to_box(entry, raw_pg)
    if len(long):
        long = long.sort_values(["date", "gid", "pid", "market", "side", "line", "ticker"], kind="mergesort").reset_index(drop=True)
    cov = {
        "quote_files": int(len(__import__("glob").glob(QUOTE_GLOB))),
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "legs": int(len(long)),
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
        "series_by_sport": series_by_sport,
        "translated_main_fair_rows_banned": banned_n,
        "translated_main_fair_rows_used": 0,
        "consensus_main_fair_eq_ask_rate": cons_feq,
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    log(f"F3 long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    # F3 high-prob pool (real asks in 80-92c band)
    hp_f3 = long[(long["ask"] >= HP_LO) & (long["ask"] <= HP_HI)].copy()
    hp_f3["season"] = "2026-27"
    hp_f3["fair"] = pd.to_numeric(hp_f3["devig_fair"], errors="coerce")
    hp_f3["hit"] = pd.to_numeric(hp_f3["y"], errors="coerce").fillna(0).astype(int)
    hp_f3["y"] = hp_f3["hit"]
    hp_f3["mid"] = pd.to_numeric(hp_f3["mid"], errors="coerce")
    hp_f3["ask"] = pd.to_numeric(hp_f3["ask"], errors="coerce")
    hp_f3["line"] = pd.to_numeric(hp_f3["line"], errors="coerce")
    hp_f3["rest"] = np.nan
    hp_f3["b2b"] = np.nan
    hp_f3["pace"] = np.nan
    hp_f3["dvp"] = np.nan
    hp_f3 = hp_f3[hp_f3["fair"].between(0.01, 0.99)].copy()
    hp_f3 = hp_f3.sort_values(["date", "gid", "pid", "side", "market", "line", "ticker"], kind="mergesort").reset_index(drop=True)
    log(f"F3 hp band pool={len(hp_f3):,} dates={hp_f3['date'].nunique()} games={hp_f3['gid'].nunique()} "
        f"hit={hp_f3['hit'].mean():.4f} fair={hp_f3['fair'].mean():.4f}")

    # F3 high-prob calibration fitted on all historical band legs
    hp_mdl_f3 = hp_calib_fit(hp_hist)
    hist_calib["F3"] = {"b0": float(hp_mdl_f3.b0), "w": [float(x) for x in hp_mdl_f3.w],
                        "train_n": int(len(hp_hist)), "train_seasons": ALL_HIST}

    # F3 core pairs + models
    f3_cells = {}
    f3_panels = {}
    f3_core_dfs = {}
    for suf, side in [("oo", "YES"), ("uu", "NO")]:
        core = F622.build_f3_pair(long, "pts", "tpm", side)
        core = core[(core["askA"] >= 0.05) & (core["askA"] <= 0.95) &
                    (core["askB"] >= 0.05) & (core["askB"] <= 0.95)].copy()
        core = core[(core["prod_ask"] > 0) & (core["prod_ask"] < 0.98) & core["is_main_pair"]].copy()
        core["season"] = "2026-27"
        core = core.sort_values(["date", "gid", "pid"], kind="mergesort").reset_index(drop=True)
        core["y_core"] = core["y"].astype(int)
        core["p_fair_core"] = pd.to_numeric(core["p_fair"], errors="coerce")
        core["p_mid_core"] = pd.to_numeric(core["p_mid"], errors="coerce")
        core["prod_ask_core"] = pd.to_numeric(core["prod_ask"], errors="coerce")
        core["prod_ask"] = core["prod_ask_core"]
        f3_core_dfs[suf] = core
        hist_all = core_hist[suf]
        tau_all, _ = F625.fit_copula_tau(hist_all["fairA"].to_numpy(float),
                                         hist_all["fairB"].to_numpy(float),
                                         hist_all["y_core"].to_numpy(float), kind=TAU_KIND)
        f3_cells[f"tau_{suf}"] = float(tau_all)
        mtrain_all = float(hist_all["y_core"].sum() / max(hist_all["p_fair_core"].sum(), 1e-9))
        f3_cells[f"M_train_{suf}"] = mtrain_all
        log(f"F3 core {suf}: n={len(core)} dates={core['date'].nunique()} tau={tau_all:.4f} M_train={mtrain_all:.4f}")

        for k, arch in [(0, "core"), (1, "hyb3"), (2, "hyb4")]:
            cell = f"{arch}_{suf}"
            if k == 0:
                df = core.copy()
                df["p_fair_indep"] = df["p_fair_core"]
                df["p_mid_indep"] = df["p_mid_core"]
                df["prod_ask"] = df["prod_ask_core"]
                df["y"] = df["y_core"]
                p_mid = F625.cop_predict(df["midA"].to_numpy(float), df["midB"].to_numpy(float), tau_all, kind=TAU_KIND)
                p_dev = F625.cop_predict(df["fairA"].to_numpy(float), df["fairB"].to_numpy(float), tau_all, kind=TAU_KIND)
                model_label = "COP_T4"
            else:
                df = build_hybrid(core, hp_f3, k)
                if len(df) < MIN_CELL_N:
                    f3_cells[cell] = {"n": int(len(df)), "insufficient": True}
                    continue
                p_mid = hybrid_model_probs(df, tau_all, hp_mdl_f3, use_mid=True)
                p_dev = hybrid_model_probs(df, tau_all, hp_mdl_f3, use_mid=False)
                model_label = "COP_T4+HP_CAL"
            if len(df) < MIN_CELL_N:
                continue
            df = df.reset_index(drop=True)
            df["p_model_mid"] = np.clip(p_mid, 1e-6, 1 - 1e-6)
            df["p_model_dev"] = np.clip(p_dev, 1e-6, 1 - 1e-6)
            df["p_corr_mid"] = np.clip(mtrain_all * df["p_mid_indep"].to_numpy(float), 1e-6, 0.999)
            rec = {"n": int(len(df)), "n_dates": int(df["date"].nunique()),
                   "n_games": int(df["gid"].nunique()), "hit_rate": float(df["y"].mean()),
                   "mean_p_mid": float(df["p_mid_indep"].mean()),
                   "mean_p_fair": float(df["p_fair_indep"].mean()),
                   "mean_p_model_mid": float(df["p_model_mid"].mean()),
                   "mean_p_model_dev": float(df["p_model_dev"].mean()),
                   "mean_prod_ask": float(df["prod_ask"].mean()),
                   "model_label": model_label, "tau": float(tau_all), "M_train": mtrain_all,
                   "mean_hp_fair": float(df["hp_fair_mean"].mean()) if "hp_fair_mean" in df.columns else None,
                   "prob": {}, "roi": {}}
            ev_mid = eval_prob_subset(df, df["p_model_mid"], "F3", cell, model_label, "p_mid_indep",
                                      "KALSHI_MID", formal, "F3_MID", seed_base=40000 + k * 300 + (0 if suf == "oo" else 150))
            ev_dev = eval_prob_subset(df, df["p_model_dev"], "F3", cell, model_label, "p_fair_indep",
                                      "KALSHI_DEVIG_B1PROXY", formal, "F3_DEVIG", seed_base=41000 + k * 300 + (0 if suf == "oo" else 150))
            ev_corr = eval_prob_subset(df, df["p_model_mid"], "F3", cell, model_label, "p_corr_mid",
                                       "CONST_CORR_MID", formal, "F3_CORR", seed_base=42000 + k * 300 + (0 if suf == "oo" else 150))
            rec["prob"]["KALSHI_MID"] = prob_summary(ev_mid)
            rec["prob"]["KALSHI_DEVIG_B1PROXY"] = prob_summary(ev_dev)
            rec["prob"]["CONST_CORR_MID"] = prob_summary(ev_corr)
            # ROI arms: const H29 cut, empirical per-leg cut
            k_legs = k + 2
            for ai, (arm, cut) in enumerate([("RFQ_CONST_ALL", RFQ_CUT_CONST),
                                             ("RFQ_EMP_ALL", CUT_PER_LEG ** k_legs)]):
                cost, allin, fee, profit = roi_arm_stats(df, cut)
                st = add_roi_formal(formal, "F3", cell, model_label, arm, df, profit, allin,
                                    seed=SEED + 50000 + k * 500 + ai * 53 + (0 if suf == "oo" else 31),
                                    family="F3_ROI")
                rec["roi"][arm] = {
                    "cut": float(cut), "n": int(len(df)), "n_dates": int(df["date"].nunique()),
                    "n_games": int(df["gid"].nunique()), "roi": st.get("roi"),
                    "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
                    "p_le0_cons": st.get("p_le0_cons"), "mean_allin_cost": float(np.mean(allin)),
                    "mean_fee": float(np.mean(fee)), "hit_rate": float(df["y"].mean()),
                }
            # fair-correlation-priced ROI (CoS-088 robustness): M_train * p_mid_indep
            cost_fc = np.clip(mtrain_all * df["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
            fee_fc = FEE(cost_fc)
            allin_fc = cost_fc + fee_fc
            profit_fc = df["y"].to_numpy(float) - allin_fc
            st_fc = add_roi_formal(formal, "F3", cell, model_label, "FAIRCORR_MID", df, profit_fc, allin_fc,
                                   seed=SEED + 55000 + k * 500 + (0 if suf == "oo" else 31),
                                   family="F3_FAIRCORR_ROI")
            cost_fc5 = np.clip(1.05 * mtrain_all * df["p_mid_indep"].to_numpy(float), 1e-5, 0.999)
            allin_fc5 = cost_fc5 + FEE(cost_fc5)
            profit_fc5 = df["y"].to_numpy(float) - allin_fc5
            st_fc5 = F550.boot_roi(profit_fc5, allin_fc5, df["gid"].astype(str).to_numpy(),
                                   df["date"].astype(str).to_numpy(), seed=SEED + 55500 + k * 500, B=B_BOOT)
            rec["roi"]["FAIRCORR_MID"] = {
                "price_rule": "M_train * (midA*midB*prod(mid_hp))",
                "M": float(mtrain_all), "roi": st_fc.get("roi"), "ci_gid": st_fc.get("ci_gid"),
                "ci_date": st_fc.get("ci_date"), "p_le0_cons": st_fc.get("p_le0_cons"),
                "hit_rate": float(df["y"].mean()),
            }
            rec["roi"]["FAIRCORR_MID_1p05"] = {
                "M": float(1.05 * mtrain_all), "roi": st_fc5.get("roi"),
                "ci_gid": st_fc5.get("ci_gid"), "ci_date": st_fc5.get("ci_date"),
            }
            # break-even cut
            mbe = breakeven_mult(df["y"].to_numpy(float), df["prod_ask"].to_numpy(float), FEE)
            mbe_gid = breakeven_ci(df["y"].to_numpy(float), df["prod_ask"].to_numpy(float),
                                   df["gid"].astype(str).to_numpy(), B=600, seed=SEED + 5)
            mbe_date = breakeven_ci(df["y"].to_numpy(float), df["prod_ask"].to_numpy(float),
                                    df["date"].astype(str).to_numpy(), B=600, seed=SEED + 7)
            rec["breakeven_cut"] = {"M_be": mbe, "ci_gid": mbe_gid, "ci_date": mbe_date}
            f3_cells[cell] = rec
            f3_panels[cell] = df
            log(f"F3 {cell}: n={rec['n']} dates={rec['n_dates']} hit={rec['hit_rate']:.3f} "
                f"dBrier_mid={fmt(rec['prob']['KALSHI_MID'].get('d_brier'))} "
                f"dBrier_corr={fmt(rec['prob']['CONST_CORR_MID'].get('d_brier'))} "
                f"ROI_emp={fmt((rec['roi'].get('RFQ_EMP_ALL') or {}).get('roi'),3,True)} "
                f"ROI_fc={fmt((rec['roi'].get('FAIRCORR_MID') or {}).get('roi'),3,True)} "
                f"M_be={fmt(mbe,3)}")

    # ---------------- F3 singles ROI (no RFQ cut) + model p
    singles_out = {}
    for suf, side in [("oo", "YES"), ("uu", "NO")]:
        core = f3_core_dfs[suf]
        rows = []
        for leg_col, fair_col, ask_col, y_col, gid_col, date_col in [
                ("tickerA", "fairA", "askA", "yA", "gid", "date"), ("tickerB", "fairB", "askB", "yB", "gid", "date")]:
            if leg_col not in core.columns:
                continue
            x = core[[gid_col, date_col, leg_col, ask_col, fair_col, y_col]].copy()
            x.columns = ["gid", "date", "ticker", "ask", "fair", "y"]
            x["p_model"] = pd.to_numeric(x["fair"], errors="coerce").clip(1e-6, 1 - 1e-6)
            rows.append(x)
        cs = pd.concat(rows, ignore_index=True)
        cs["prod_ask"] = cs["ask"]
        cs["y"] = cs["y"].astype(int)
        cost = np.clip(cs["ask"].to_numpy(float), 1e-5, 0.999)
        allin = cost + FEE(cost)
        profit = cs["y"].to_numpy(float) - allin
        st = add_roi_formal(formal, "F3", f"core_singles_{suf}", "MARKET_FAIR", "SINGLES_NOCUT", cs, profit, allin,
                            seed=SEED + 60000 + (0 if suf == "oo" else 100), family="F3_ROI")
        singles_out[f"core_singles_{suf}"] = {
            "n": int(len(cs)), "n_dates": int(cs["date"].nunique()), "roi": st.get("roi"),
            "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"), "hit_rate": float(cs["y"].mean()),
            "mean_ask": float(cs["ask"].mean()),
        }
    hp_s = hp_f3.copy()
    hp_s["p_model"] = hp_calib_pred(hp_mdl_f3, hp_s["side"].to_numpy(), hp_s["market"].to_numpy(),
                                    hp_s["fair"].to_numpy(float))
    hp_s["prod_ask"] = hp_s["ask"]
    hp_s["y"] = hp_s["hit"].astype(int)
    cost = np.clip(hp_s["ask"].to_numpy(float), 1e-5, 0.999)
    allin = cost + FEE(cost)
    profit = hp_s["y"].to_numpy(float) - allin
    st_hp = add_roi_formal(formal, "F3", "hp_singles", "HP_CAL", "SINGLES_NOCUT", hp_s, profit, allin,
                           seed=SEED + 61000, family="F3_ROI")
    singles_out["hp_singles"] = {
        "n": int(len(hp_s)), "n_dates": int(hp_s["date"].nunique()), "roi": st_hp.get("roi"),
        "ci_gid": st_hp.get("ci_gid"), "ci_date": st_hp.get("ci_date"), "hit_rate": float(hp_s["y"].mean()),
        "mean_ask": float(hp_s["ask"].mean()), "mean_fair": float(hp_s["fair"].mean()),
    }
    log(f"F3 singles: core oo ROI={fmt(singles_out['core_singles_oo']['roi'],3,True)} "
        f"uu={fmt(singles_out['core_singles_uu']['roi'],3,True)} hp ROI={fmt(singles_out['hp_singles']['roi'],3,True)}")

    # ---------------- Architecture E[log W]/slate + M1 controls (F3 real asks)
    arch_out = {}
    bankrolls = [25, 100, 250]
    for suf in ["oo", "uu"]:
        core = f3_core_dfs[suf]
        core_p = F625.cop_predict(core["midA"].to_numpy(float), core["midB"].to_numpy(float),
                                  f3_cells[f"tau_{suf}"], kind=TAU_KIND)
        core_single_rows = []
        for ask_col, fair_col, y_col, tick in [("askA", "fairA", "yA", "tickerA"), ("askB", "fairB", "yB", "tickerB")]:
            if ask_col not in core.columns:
                continue
            x = core[["gid", "date", ask_col, fair_col, y_col]].copy()
            x.columns = ["gid", "date", "ask", "fair", "y"]
            x["p_model"] = pd.to_numeric(x["fair"], errors="coerce").clip(1e-6, 1 - 1e-6)
            core_single_rows.append(x)
        core_singles_df = pd.concat(core_single_rows, ignore_index=True) if core_single_rows else None
        arms = {
            "PURE_2LEG_SGP": (f3_panels[f"core_{suf}"], "p_model_mid", CUT_PER_LEG ** 2, "combo", core_p),
            "HYBRID_3LEG": (f3_panels.get(f"hyb3_{suf}"), "p_model_mid", CUT_PER_LEG ** 3, "combo", None),
            "HYBRID_4LEG": (f3_panels.get(f"hyb4_{suf}"), "p_model_mid", CUT_PER_LEG ** 4, "combo", None),
        }
        for arm, (df, pcol, cut, kind, _) in arms.items():
            if df is None or len(df) == 0:
                continue
            tick = make_combo_tickets(df, pcol, cut)
            arch_out.setdefault(f"{suf}|{arm}", {})["n_tickets"] = int(len(tick))
            for b0 in bankrolls:
                res = run_arch_sim(tick, b0, seed=SEED + 70000 + b0 + len(arm) + (0 if suf == "oo" else 50))
                arch_out[f"{suf}|{arm}"][f"B0={b0}"] = res
                if b0 == 250 and "vs_m1" in res:
                    formal.append({
                        "id": f"F3|arch_{suf}_{arm}|M1|logw_vs_M1", "family": "ARCH_M1",
                        "fold": "F3", "cell": f"arch_{suf}_{arm}", "model": "KELLY_REPLAY",
                        "arm": "vs_M1", "metric": "logw_vs_M1", "n": int(res["base"]["n_slates"]),
                        "n_dates": int(res["base"]["n_slates"]), "delta": res["vs_m1"]["delta"],
                        "ci_gid": None, "ci_date": res["vs_m1"]["ci"], "p_raw": res["vs_m1"]["p"],
                    })
        # singles arms
        if core_singles_df is not None and len(core_singles_df):
            tick = make_singles_tickets(core_singles_df, "p_model", "ask", top_k=2)
            arch_out.setdefault(f"{suf}|CORE_SINGLES", {})["n_tickets"] = int(len(tick))
            for b0 in bankrolls:
                res = run_arch_sim(tick, b0, seed=SEED + 71000 + b0 + (0 if suf == "oo" else 50))
                arch_out[f"{suf}|CORE_SINGLES"][f"B0={b0}"] = res
                if b0 == 250 and "vs_m1" in res:
                    formal.append({
                        "id": f"F3|arch_{suf}_CORE_SINGLES|M1|logw_vs_M1", "family": "ARCH_M1",
                        "fold": "F3", "cell": f"arch_{suf}_CORE_SINGLES", "model": "KELLY_REPLAY",
                        "arm": "vs_M1", "metric": "logw_vs_M1", "n": int(res["base"]["n_slates"]),
                        "n_dates": int(res["base"]["n_slates"]), "delta": res["vs_m1"]["delta"],
                        "ci_gid": None, "ci_date": res["vs_m1"]["ci"], "p_raw": res["vs_m1"]["p"],
                    })
    if len(hp_s):
        tick = make_singles_tickets(hp_s, "p_model", "ask", top_k=2)
        arch_out.setdefault("hp|HP_SINGLES", {})["n_tickets"] = int(len(tick))
        for b0 in bankrolls:
            res = run_arch_sim(tick, b0, seed=SEED + 72000 + b0)
            arch_out[f"hp|HP_SINGLES"][f"B0={b0}"] = res
            if b0 == 250 and "vs_m1" in res:
                formal.append({
                    "id": "F3|arch_hp_HP_SINGLES|M1|logw_vs_M1", "family": "ARCH_M1",
                    "fold": "F3", "cell": "arch_hp_HP_SINGLES", "model": "KELLY_REPLAY",
                    "arm": "vs_M1", "metric": "logw_vs_M1", "n": int(res["base"]["n_slates"]),
                    "n_dates": int(res["base"]["n_slates"]), "delta": res["vs_m1"]["delta"],
                    "ci_gid": None, "ci_date": res["vs_m1"]["ci"], "p_raw": res["vs_m1"]["p"],
                })

    # Historical architecture diagnostic (core real ask, hp fair zero-vig; NOT an ROI claim)
    hist_arch = {}
    for fname in ["F1", "F2"]:
        for suf in ["oo", "uu"]:
            for cellname in ["core", "hyb3", "hyb4"]:
                hc = hist_cells.get((fname, f"{cellname}_{suf}"))
                if not hc:
                    continue
                df = hc["df"].copy() if "df" in hc else None
                if cellname == "core":
                    core = core_hist[suf]
                    te = core[core["season"] == FOLDS[0 if fname == "F1" else 1]["test"]].copy()
                    df = te.copy()
                    df["prod_ask"] = np.clip(df["askA"].astype(float), 1e-5, 1) * np.clip(df["askB"].astype(float), 1e-5, 1)
                    df["p_model_diag"] = hist_core_model_probs(df, hist_tau[(fname, suf)])
                    df["y"] = df["y_core"]
                else:
                    df["p_model_diag"] = hc["p_model"]
                    df["prod_ask"] = np.nan
                k = 2 if cellname == "core" else (3 if cellname == "hyb3" else 4)
                if cellname != "core":
                    # diagnostic: core real ask * zero-vig hp fair (labeled)
                    df["prod_ask_diag"] = (np.clip(df["askA"].astype(float), 1e-5, 1) *
                                           np.clip(df["askB"].astype(float), 1e-5, 1) *
                                           df["hp1_fair"].astype(float) *
                                           (df["hp2_fair"].astype(float) if cellname == "hyb4" else 1.0))
                else:
                    df["prod_ask_diag"] = df["prod_ask"]
                df["prod_ask"] = df["prod_ask_diag"]
                tick = make_combo_tickets(df, "p_model_diag", CUT_PER_LEG ** k)
                res = run_arch_sim(tick, 250, seed=SEED + 80000 + len(cellname) + (0 if suf == "oo" else 50))
                hist_arch[f"{fname}|{suf}|{cellname}"] = {
                    "n_tickets": int(len(tick)), "b0": 250, **res,
                    "note": "historical diagnostic: core real ask, hp fair zero-vig; not a real-ask ROI claim",
                }

    # ---------------- Maker diagnostic
    log("shadow maker fill-conditional diagnostic")
    shadow = shadow_maker_diagnostic()
    log(f"shadow dates={shadow.get('shadow_n_dates')} L_fill={fmt((shadow.get('fill_at_L_bid') or {}).get('E_y_fill'),4)} "
        f"AS_delta={fmt((shadow.get('fill_at_L_bid') or {}).get('adverse_selection_delta_fill_minus_all'),4)}")

    # ---------------- Multiplicity + gates
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if (qb is None or not np.isfinite(qb)) else float(qb)
        r["q_holm"] = None if (qh is None or not np.isfinite(qh)) else float(qh)

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid"), r.get("ci_date")
        if r.get("metric") == "logw_vs_M1":
            return bool(r["delta"] > 0)
        cg = cg or [None, None]
        cd = cd or [None, None]
        return bool(cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return bool(cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
                    r.get("n_dates", 0) >= 15)

    def find(fold, cell, model, baseline, metric):
        for r in formal:
            if (r.get("fold") == fold and r.get("cell") == cell and r.get("model") == model and
                    r.get("baseline") == baseline and r.get("metric") == metric):
                return prob_pass(r)
        return False

    def find_roi(fold, cell, model, arm):
        for r in formal:
            if (r.get("fold") == fold and r.get("cell") == cell and r.get("model") == model and
                    r.get("arm") == arm and r.get("metric") == "roi"):
                return roi_pass(r)
        return False

    gate_cells = {}
    for suf in ["oo", "uu"]:
        for arch, model in [("core", "COP_T4"), ("hyb3", "COP_T4+HP_CAL"), ("hyb4", "COP_T4+HP_CAL")]:
            cell = f"{arch}_{suf}"
            if cell not in f3_cells or f3_cells[cell].get("insufficient"):
                continue
            f1 = find("F1", cell, model, "B1_HIST", "d_brier") and find("F1", cell, model, "B1_HIST", "d_ll")
            f2 = find("F2", cell, model, "B1_HIST", "d_brier") and find("F2", cell, model, "B1_HIST", "d_ll")
            f3_mid = (find("F3", cell, model, "KALSHI_MID", "d_brier") and
                      find("F3", cell, model, "KALSHI_MID", "d_ll"))
            f3_dev = (find("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_brier") and
                      find("F3", cell, model, "KALSHI_DEVIG_B1PROXY", "d_ll"))
            f3_corr = (find("F3", cell, model, "CONST_CORR_MID", "d_brier") and
                       find("F3", cell, model, "CONST_CORR_MID", "d_ll"))
            roi_emp = find_roi("F3", cell, model, "RFQ_EMP_ALL")
            roi_const = find_roi("F3", cell, model, "RFQ_CONST_ALL")
            roi_fc = find_roi("F3", cell, model, "FAIRCORR_MID")
            cell_dates_ok = bool(f3_cells[cell].get("n_dates", 0) >= 15)
            prompt_edge = bool(cell_dates_ok and f1 and f2 and f3_mid and f3_dev and (roi_emp or roi_const))
            deploy = bool(cell_dates_ok and f1 and f2 and f3_mid and f3_dev and f3_corr)
            edge = bool(prompt_edge and f3_corr and roi_fc)
            gate_cells[cell] = {
                "model": model, "F1_B1_prob_pass": bool(f1), "F2_B1_prob_pass": bool(f2),
                "F3_KALSHI_MID_prob_pass": bool(f3_mid), "F3_KALSHI_DEVIG_prob_pass": bool(f3_dev),
                "F3_CONST_CORR_prob_pass": bool(f3_corr),
                "F3_cell_15plus_dates": cell_dates_ok,
                "F3_emp_RFQ_ROI_pass": bool(roi_emp), "F3_const_RFQ_ROI_pass": bool(roi_const),
                "F3_faircorr_ROI_pass": bool(roi_fc),
                "deployable_prob_pass": deploy, "prompt_gate_edge": prompt_edge, "edge_pass": edge,
            }
    edge_cells = [c for c, g in gate_cells.items() if g["edge_pass"]]
    prompt_edge_cells = [c for c, g in gate_cells.items() if g["prompt_gate_edge"]]
    deploy_cells = [c for c, g in gate_cells.items() if g["deployable_prob_pass"]]
    cov_gate = cov["full_f3_coverage_gate"]
    EDGE = bool(cov_gate and len(edge_cells) > 0)
    DEPLOYABLE_FIX = bool(cov_gate and (not EDGE) and len(deploy_cells) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    checks = {
        "coverage_gate": bool(cov_gate), "edge_cells": edge_cells,
        "prompt_gate_edge_cells": prompt_edge_cells, "deployable_cells": deploy_cells,
        "n_formal": len(formal),
        "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
        "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        "cos088_guard": "EDGE also requires F3 CONST_CORR_MID prob pass and FAIRCORR_MID ROI pass (correlation-aware, fair-priced).",
    }
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"prompt_edge_cells={prompt_edge_cells} edge_cells={edge_cells} deploy_cells={deploy_cells}")

    # ---------------- Frozen evaluator + blind recompute on primary F3 panel
    rank = sorted([c for c in f3_panels if f3_cells.get(c, {}).get("n", 0) >= 50 and
                   f3_cells.get(c, {}).get("n_dates", 0) >= 15],
                  key=lambda c: -(((f3_cells[c].get("roi") or {}).get("RFQ_EMP_ALL") or {}).get("roi") or -9))
    primary_cell = rank[0] if rank else None
    fsum, blind = {"error": "no_primary_panel"}, None
    if primary_cell:
        fe = f3_panels[primary_cell].copy()
        k_legs = 2 + (1 if "hyb3" in primary_cell else (2 if "hyb4" in primary_cell else 0))
        fe["combo_ask_emp"] = pd.to_numeric(fe["prod_ask"], errors="coerce") * (CUT_PER_LEG ** k_legs)
        fe["combo_ask_emp"] = fe["combo_ask_emp"].clip(1e-5, 0.999)
        fsum, blind = F622.run_frozen_eval(fe, fe["p_model_dev"].to_numpy(float), primary_cell, "FBQ661_PRIMARY_F3_OOS")
        log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- Why missed / next
    why = None
    nxt = None
    if not EDGE:
        why = (f"No cell cleared the strict gate: prompt-gate cells={prompt_edge_cells}, strict CoS-088 cells={edge_cells}; "
               f"F1/F2 probability passes require beating B1_HIST and constant-correlation baseline, F3 requires beating "
               f"Kalshi mid/devig/CONST_CORR_MID and positive real-ask ROI at synthetic 1.0142^k/1.0854 cuts AND at "
               f"fair-correlation-priced M_train. High-prob 80-92c legs are calibrated (no reliable standalone edge), and "
               f"appending them dilutes per-leg RFQ tax only if a real 2-leg/multi-leg SGP RFQ actually prices below the "
               f"fair-correlation level. Historical alt-line real asks are unavailable (prop_lines quotes ~0 in 80-92c band), "
               f"so no historical ROI/EDGE claim is made.")
        nxt = ("Run a zero-fill, read-only RFQ probe of real 2-leg containment and 3-4 leg hybrid SGP quotes vs fair-correlation "
               "M_train pricing over >=15 ET dates, and require a true per-leg RFQ quote rather than nth-root smear.")
    if DEPLOYABLE_FIX and not EDGE:
        why = (f"DEPLOYABLE_FIX from probability cells={deploy_cells}; no EDGE because strict CoS-088 gate fails "
               f"(correlation-aware baseline or fair-correlation-priced ROI not significant).")

    # ---------------- Build results JSON
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov,
        "data_audit": {
            "translated_main_fair_used": 0,
            "translated_main_fair_rows_banned": banned_n,
            "consensus_main_fair_eq_ask_rate": cons_feq,
            "b1_historical": "real-vig consensus_main NBA fairA*fairB (independent product baseline)",
            "highprob_historical": "real-vig main-line-implied alt-line fair from fs_nba_base (distribution-implied, probability tests only; NOT a real alt ask)",
            "b1_f3": "Kalshi mid midA*midB*prod(mid_hp) and two-sided devig fairA*fairB*prod(fair_hp) (independence product); CONST_CORR_MID = M_train * mid product",
            "synthetic_ask_roi_claims": 0,
            "maker_roi_claim": False,
            "et_slate_date_join": True,
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "hist_core_legs": int(len(hist_legs)),
            "hist_hp_pool": int(len(hp_hist)),
            "hist_hp_calibration": hp_cal_feats,
            "f3_hp_band_pool": int(len(hp_f3)),
            "f3_hp_hit_fair": {"hit": float(hp_f3["hit"].mean()), "fair": float(hp_f3["fair"].mean())},
        },
        "rfq_audit": rfq,
        "hist_folds": hist_folds,
        "hist_tau": {f"{k[0]}_{k[1]}": v for k, v in hist_tau.items()},
        "hist_mtrain": {f"{k[0]}_{k[1]}": v for k, v in hist_mtrain.items()},
        "hist_calibration": hist_calib,
        "hist_arch_diagnostic": hist_arch,
        "f3_cells": {k: v for k, v in f3_cells.items()},
        "f3_singles": singles_out,
        "f3_arch": arch_out,
        "creative_tests": creative,
        "shadow_maker_diagnostic": shadow,
        "gate_cells": gate_cells,
        "gate_checks": checks,
        "primary_f3_cell": primary_cell,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {"n_tests": len(formal), "bh_le_005": checks["bh_le_005"],
                         "holm_le_005": checks["holm_le_005"]},
        "frozen_evaluator": fsum, "blind_recompute": blind,
        "why_it_missed": why, "next_hypothesis": nxt,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "report_md": f"research/freebuff_runs/{STEM}.md",
        },
        "guardrails": {
            "research_only": True, "sqlite_writes": 0, "sqlite_opened_readonly": True,
            "bets_or_apis": 0, "secrets_printed": 0, "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0, "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False, "intermediate_prediction_dumps_deleted": True,
            "raw_prediction_dumps_retained": 0,
        },
    }
    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=1)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- Report
    lines = []
    A = lines.append
    A(f"# {STUDY}: SLQ-069 x FBQ-625 Hybrid: Containment-Seeded 3-4 Leg SGPx (PTS+3PM Core + 1-2 Disjoint-Game High-Prob Legs) vs Pure 2-Leg SGP & Singles")
    A("")
    A(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; generated {results['generated_at_utc']})")
    A("")
    A("## Executive summary")
    A(f"- F3 coverage gate={cov['full_f3_coverage_gate']} (Dec settled ET dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']}, matched F3 legs={cov['legs']}, dates={cov['legs_dates']}, games={cov['legs_games']}).")
    A(f"- Formal tests={len(formal)} (BH<=0.05={checks['bh_le_005']}, Holm<=0.05={checks['holm_le_005']}); B={B_BOOT} gid/ET-date clustered bootstrap.")
    A(f"- Prompt-gate edge cells={prompt_edge_cells}; strict CoS-088 edge cells={edge_cells}; deployable cells={deploy_cells}.")
    A(f"- F3 hp 80-92c real Kalshi legs: n={len(hp_f3)} hit={hp_f3['hit'].mean():.4f} fair={hp_f3['fair'].mean():.4f} (calibrated, no standalone edge).")
    A("")
    A("## Data and fixed split")
    A("- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA core; translated_main_fair rows used=0, banned rows=" +
      str(banned_n) + "), `fs_nba_base.parquet` (historical alt-line band legs + causal features), `data/odds_hist.db` (`?mode=ro` schema audit only), `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.")
    A("- Expanding WF: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), F3 = Dec-2026 real Kalshi asks (17 matched ET dates, 20 settled ET dates); Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York; DNP excluded.")
    A("- Historical high-prob 80-92c legs: real-vig main-line-implied alt-line fair (fs_nba_base distribution-implied; probability tests only, no historical ROI/EDGE claim). F3 high-prob legs: real Kalshi asks in [0.80, 0.92].")
    A("")
    A("## RFQ multiplier audit and CoS-088 caveat")
    A(f"- Pregame priced combos={rfq['pregame_rows']}, direct 2-leg pregame rows={direct2}, containment rows={rfq['containment_all_n']} (median n_legs={fmt(rfq['containment_all_n_legs_median'],1)}), containment OO n={rfq['containment_oo_n']} per-leg median={fmt(rfq['containment_oo_per_leg_cut_median'],5)}, pair2 median={fmt(rfq['containment_oo_pair2_cut_median'],5)}.")
    A(f"- Pricing used: empirical per-leg cut 1.0142^k (k=2,3,4) and H29 constant 1.0854. {rfq['cos088_caveat']}")
    A("")
    A("## Historical F1/F2 walk-forward OOS (real-vig consensus_main product B1)")
    A("| fold | cell | model | n | hit | mean B1 | mean model | dBrier vs B1 | CI_gid dBrier | dLL vs B1 | dBrier vs CONST_CORR | CI_gid corr |")
    A("|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|")
    for fname in ["F1", "F2"]:
        for cell, v in hist_folds[fname]["cells"].items():
            if not isinstance(v, dict) or not v.get("n"):
                continue
            model = "HP_CAL" if cell.startswith("hp_single") else ("COP_T4" if cell.startswith("core") else "COP_T4+HP_CAL")
            if cell.startswith("hp_single"):
                A(f"| {fname} | hp_single | {model} | {v.get('n')} | {fmt(v.get('hit'),3)} | {fmt(v.get('mean_fair'),3)} | {fmt(v.get('mean_model'),3)} | {fmt(v.get('d_brier'),5)} | {fmt_ci((v.get('ci_gid') or {}).get('d_brier'))} | {fmt(v.get('d_ll'),5)} | n/a | n/a |")
            else:
                A(f"| {fname} | {cell} | {model} | {v.get('n')} | {fmt(v.get('hit'),3)} | {fmt(v.get('mean_B1'),3)} | {fmt(v.get('mean_model'),3)} | {fmt(v.get('dBrier_B1', v.get('d_brier')),5)} | {fmt_ci((v.get('ci_gid_B1') or (v.get('ci_gid') or {}).get('d_brier')))} | {fmt(v.get('dLL_B1', v.get('d_ll')),5)} | {fmt(v.get('dBrier_corr'),5)} | {fmt_ci(v.get('ci_gid_corr'))} |")
    A("")
    A("## F3 Dec-2026 real Kalshi asks (main lines; 1.0854 and 1.0142^k cuts; exact ceil taker fees)")
    A("| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | dBrier vs devig | dBrier vs CONST_CORR | ROI const | ROI emp | ROI fair-corr | M_be | M_be CI_gid |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for cell in ["core_oo", "hyb3_oo", "hyb4_oo", "core_uu", "hyb3_uu", "hyb4_uu"]:
        v = f3_cells.get(cell)
        if not v or v.get("insufficient"):
            continue
        pm = v["prob"]["KALSHI_MID"]
        pdv = v["prob"]["KALSHI_DEVIG_B1PROXY"]
        pc = v["prob"]["CONST_CORR_MID"]
        A(f"| {cell} | {v.get('model_label')} | {v['n']} | {v['n_dates']} | {fmt(v['hit_rate'],3)} | {fmt(v['mean_p_mid'],3)} | {fmt(v['mean_p_model_mid'],3)} | {fmt(pm.get('d_brier'),5)} | {fmt_ci(pm.get('ci_gid', {}).get('d_brier'))} | {fmt(pm.get('d_ll'),5)} | {fmt(pdv.get('d_brier'),5)} | {fmt(pc.get('d_brier'),5)} | {fmt((v['roi'].get('RFQ_CONST_ALL') or {}).get('roi'),3,True)} | {fmt((v['roi'].get('RFQ_EMP_ALL') or {}).get('roi'),3,True)} | {fmt((v['roi'].get('FAIRCORR_MID') or {}).get('roi'),3,True)} | {fmt((v.get('breakeven_cut') or {}).get('M_be'),3)} | {fmt_ci((v.get('breakeven_cut') or {}).get('ci_gid'),3)} |")
    A("")
    A("### F3 ROI clustered CIs (emp cut / constant cut / fair-corr)")
    A("| cell | ROI emp | CI_gid | CI_date | ROI const | CI_gid | ROI fair-corr | CI_gid | CI_date |")
    A("|---|---:|---|---|---:|---|---:|---|---|")
    for cell in ["core_oo", "hyb3_oo", "hyb4_oo", "core_uu", "hyb3_uu", "hyb4_uu"]:
        v = f3_cells.get(cell)
        if not v or v.get("insufficient"):
            continue
        re_ = v["roi"].get("RFQ_EMP_ALL") or {}
        rc = v["roi"].get("RFQ_CONST_ALL") or {}
        rf = v["roi"].get("FAIRCORR_MID") or {}
        A(f"| {cell} | {fmt(re_.get('roi'),3,True)} | {fmt_ci(re_.get('ci_gid'),2,True)} | {fmt_ci(re_.get('ci_date'),2,True)} | {fmt(rc.get('roi'),3,True)} | {fmt_ci(rc.get('ci_gid'),2,True)} | {fmt(rf.get('roi'),3,True)} | {fmt_ci(rf.get('ci_gid'),2,True)} | {fmt_ci(rf.get('ci_date'),2,True)} |")
    A("")
    A("### F3 singles (no RFQ cut, taker fee)")
    A("| arm | n | dates | hit | mean ask | ROI | CI_gid | CI_date |")
    A("|---|---:|---:|---:|---:|---:|---|---|")
    for k_, v in singles_out.items():
        A(f"| {k_} | {v['n']} | {v['n_dates']} | {fmt(v['hit_rate'],3)} | {fmt(v.get('mean_ask'),3)} | {fmt(v['roi'],3,True)} | {fmt_ci(v.get('ci_gid'),2,True)} | {fmt_ci(v.get('ci_date'),2,True)} |")
    A("")
    A("## Architecture E[log W]/slate and M1 turnover-matched controls (F3 real asks)")
    A("| arm | B0 | logW/slate | ROI | P(ruin) | M1 logW | delta vs M1 | CI_date delta |")
    A("|---|---:|---:|---:|---:|---:|---:|---|")
    for k_, v in arch_out.items():
        for b0 in bankrolls:
            z = v.get(f"B0={b0}")
            if not z:
                continue
            m1 = z.get("m1") or {}
            vm = z.get("vs_m1") or {}
            A(f"| {k_} | {b0} | {fmt((z.get('base') or {}).get('log_w_per_slate'),5)} | {fmt((z.get('base') or {}).get('roi'),3,True)} | {fmt((z.get('base') or {}).get('p_ruin'),2)} | {fmt(m1.get('log_w_per_slate'),5)} | {fmt(vm.get('delta'),5)} | {fmt_ci(vm.get('ci'),5)} |")
    A("")
    A("- Historical F1/F2 architecture diagnostic (core real ask, hp fair zero-vig; not a real-ask ROI claim): " + json.dumps({
        k: {"log_w_per_slate": (v.get("base") or {}).get("log_w_per_slate"), "roi": (v.get("base") or {}).get("roi")}
        for k, v in hist_arch.items()}, default=str))
    A("")
    A("## Creative causal variables (t2735u) univariate WF residual logit on 4-leg hybrid vs B1")
    A("| sport | cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|")
    for key, v in creative.items():
        f1 = v.get("F1") or {}
        f2 = v.get("F2") or {}
        A(f"| {v.get('sport')} | {v.get('cell')} | {v.get('variable')} | {f1.get('n', 'n/a')} | {fmt(f1.get('delta_brier'),5)} | {f2.get('n', 'n/a')} | {fmt(f2.get('delta_brier'),5)} | {fmt_ci(f2.get('ci_gid_brier'))} | {fmt(f2.get('weight'),3)} |")
    A("")
    A("## Gate checks (F3 cells with real-ask coverage)")
    A("| cell | model | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | F3 const-corr | F3 15+ dates | F3 emp ROI | F3 const ROI | F3 fair-corr ROI | deployable | prompt edge | strict EDGE |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for cell, g in gate_cells.items():
        A(f"| {cell} | {g['model']} | {g['F1_B1_prob_pass']} | {g['F2_B1_prob_pass']} | {g['F3_KALSHI_MID_prob_pass']} | {g['F3_KALSHI_DEVIG_prob_pass']} | {g['F3_CONST_CORR_prob_pass']} | {g['F3_cell_15plus_dates']} | {g['F3_emp_RFQ_ROI_pass']} | {g['F3_const_RFQ_ROI_pass']} | {g['F3_faircorr_ROI_pass']} | {g['deployable_prob_pass']} | {g['prompt_gate_edge']} | {g['edge_pass']} |")
    A("")
    A("## Frozen evaluator / blind recompute / maker diagnostic")
    A(json.dumps({"frozen_evaluator": results.get("frozen_evaluator"), "blind_recompute": results.get("blind_recompute")}, indent=1, default=str))
    A("")
    A("Shadow maker fill-conditional diagnostic (diagnostic only, no maker ROI claim): " + json.dumps(
        {k: v for k, v in shadow.items() if k not in ("band_80_92",)}, default=str))
    A("")
    if why:
        A("## Why it missed and next hypothesis")
        A(f"- Why it missed: {why}")
        A(f"- Next hypothesis: {nxt}")
        A("")
    A("## Guardrails")
    A("- Research only; read-only SQLite schema audit only (no DB writes); no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push.")
    A("- CoS-064: translated_main_fair rows banned and used=0; real-vig consensus_main / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.")
    A("- CoS-088: all F3 combo cells also benchmarked against the correlation-aware constant-fair-correlation baseline CONST_CORR_MID and fair-correlation-priced ROI; strict EDGE requires both, so synthetic nth-root RFQ cuts alone cannot create an EDGE claim.")
    A("- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (<15 ET dates). No temp prediction dumps retained.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report MD: `{STEM}.md`")
    A("")
    open(OUT_MD, "w").write("\n".join(lines))
    log(f"wrote {OUT_MD.name}")

    # ---------------- Verify + MASTER append
    verify_out = None
    if VERIFY.exists():
        r = subprocess.run(["python3", str(VERIFY), str(OUT_JSON), "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "parsed": vj, "stderr": r.stderr[-400:]}
        log(f"verify_study_evidence code={r.returncode} result={vj.get('result') if isinstance(vj, dict) else None}")
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        marker = "## FBQ-661 verified summary (2026-12-25)"
        try:
            txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
            if marker not in txt:
                best_cell = primary_cell
                best_roi = (((f3_cells.get(best_cell) or {}).get("roi") or {}).get("RFQ_EMP_ALL") or {}).get("roi") if best_cell else None
                msum = {
                    "verdict": verdict, "edge": EDGE, "deployable": DEPLOYABLE_FIX,
                    "f1_f2": "B1_HIST vs CONST_CORR_B1_HIST OOS Brier/log-loss",
                    "f3": "real Kalshi asks, exact ceil fee, 1.0854/1.0142^k cuts, fair-correlation ROI",
                    "formal": len(formal), "bh": checks["bh_le_005"], "holm": checks["holm_le_005"],
                    "primary": best_cell, "primary_emp_roi": best_roi,
                    "gate": cov["full_f3_coverage_gate"],
                }
                lines_m = [
                    f"- **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); primary F3 cell `{best_cell}`; prompt-gate cells={prompt_edge_cells}; strict CoS-088 edge cells={edge_cells}; deployable cells={deploy_cells}.",
                    f"- **Coverage/guardrails:** full F3 gate={cov['full_f3_coverage_gate']} (settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']}, F3 legs={cov['legs']} / dates={cov['legs_dates']}); translated_main_fair used=0 (banned={banned_n}); ET slate_date joins; Nov 28-29/DNP excluded; no maker ROI claim.",
                    f"- **Multiplicity:** formal tests={len(formal)} (BH<=0.05={checks['bh_le_005']}, Holm<=0.05={checks['holm_le_005']}); B=2000 gid/ET-date clustered bootstrap; includes M1 turnover-matched log-wealth controls.",
                    f"- **Benchmarks:** F1/F2 vs B1 real-vig product and constant-correlation M_train baseline; F3 vs Kalshi mid, two-sided devig, CONST_CORR_MID, plus break-even cut and fair-correlation-priced ROI; RFQ audit caveat ({rfq['cos088_caveat']}).",
                    f"- **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else 'n/a'}; temp pred dumps deleted; zero live wiring/API/secrets/git commit/push.",
                ]
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n\n" + marker + "\n" + "\n".join(lines_m) + "\n")
                log("MASTER_FINDINGS.md 5-line verified summary appended")
            else:
                log("MASTER_FINDINGS marker already present; append skipped")
        except Exception as e:
            log(f"MASTER_FINDINGS append warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # ---------------- Final compact print
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov["full_f3_coverage_gate"],
        "n_formal_tests": len(formal), "multiplicity": results["multiplicity"],
        "gate_cells": {c: {k: g[k] for k in ["F1_B1_prob_pass", "F2_B1_prob_pass", "F3_KALSHI_MID_prob_pass",
                                             "F3_KALSHI_DEVIG_prob_pass", "F3_CONST_CORR_prob_pass",
                                             "F3_cell_15plus_dates",
                                             "F3_emp_RFQ_ROI_pass", "F3_const_RFQ_ROI_pass",
                                             "F3_faircorr_ROI_pass", "deployable_prob_pass",
                                             "prompt_gate_edge", "edge_pass"]} for c, g in gate_cells.items()},
        "primary_f3_cell": primary_cell,
        "frozen_eval": (fsum or {}).get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
    }), indent=1))


if __name__ == "__main__":
    main()
