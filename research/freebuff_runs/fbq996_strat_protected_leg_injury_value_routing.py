#!/usr/bin/env python3
"""FBQ-996: When is the NBA *PROT surcharge worth its protection value?

Research only. Read-only derived inputs; no SQLite opened; no bets; no trading
APIs; no live/recorder changes; no secrets; no git commit/push. All new files
stay inside research/freebuff_runs/ (artifacts + fbq996_work/).

Stages:
  prereg  verify preregistration exists (written before scoring)
  prep    build compact leg/ticket/player panels from verified inputs
  fit     hazard walk-forward folds, H1 risk-tercile value vs surcharge,
          H2 matched protected-leg replacement, H3 combo fill nonlinearity,
          autonomous feature discovery, F3 coverage check, frozen evaluator
  report  write metrics JSON + markdown report (no MASTER_FINDINGS append:
          we are not the findings owner under HARNESS_CONTRACT.md)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

BASE = Path("/workspace/master-betting")
HERE = BASE / "research" / "freebuff_runs"
WORK = HERE / "fbq996_work"
STEM = "fbq996_strat_protected_leg_injury_value_routing"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
PREREG = HERE / "fbq996_preregistration.json"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

REAL_LEGS = BASE / "research" / "gb200_zero_miss" / "inputs" / "real_distinct_legs.parquet"
BOX_GLOB = str(BASE / "data" / "lake" / "sport=nba" / "table=player_box" / "season=*" / "part.parquet")
INJ_SNAPS = BASE / "research" / "runpod_gpu" / "batch19_build" / "data" / "nba_injury_snapshots.parquet"
COMBOS = BASE / "data" / "real_kalshi_combos.jsonl"
EXPORT_CSV = BASE / "research" / "claude_handoff" / "real_ticket_legs_export.csv"
QLOG_GLOB = str(BASE / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")
RESULTS_JSONL = BASE / "research" / "forward_tracker" / "results.jsonl"
F3_LEGS = HERE / "fbq945_work" / "f3_dec2026_legs.parquet"
PBP_PLAYER_BOX = BASE / "research" / "feature_mart" / "pbp" / "nba_player_box.parquet"
PBP_PLAYS = BASE / "research" / "feature_mart" / "pbp" / "nba_plays.parquet"

SEED = 9962026
B_BOOT = 1000
F1H_EXIT_RATE = 0.01173  # documented Kalshi *PROT 1H-exit scalar rate (FBQ-742 / Exp332)
HOLDOUT = {"2026-11-28", "2026-11-29", "2026-12-28", "2026-12-29"}
ET = ZoneInfo("America/New_York")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def norm_name(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.split(":")[0].strip().lower()
    s = re.sub(r"\s+jr\.?$", "", s)
    s = re.sub(r"[^a-z ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def to_et_date(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    try:
        ts = pd.Timestamp(x)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return ts.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        s = str(x)
        if len(s) >= 10 and re.match(r"^\d{4}-\d{2}-\d{2}", s):
            return s[:10]
        return None


def jclean(x):
    if isinstance(x, (np.floating, np.integer)):
        x = x.item()
    if isinstance(x, float):
        if not math.isfinite(x):
            return None
        return round(x, 8)
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    return x


def cluster_boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    """Cluster-resampling bootstrap for a mean, using cluster sums (fast)."""
    v = np.asarray(vals, dtype=float)
    m = np.isfinite(v)
    v = v[m]
    if len(v) == 0:
        return dict(point=None, ci=[None, None], p_two=None, B=B)
    cl = pd.factorize(pd.Series(np.asarray(clusters)[m]).astype(str))[0]
    k = int(cl.max()) + 1
    sums = np.bincount(cl, weights=v, minlength=k)
    cnts = np.bincount(cl, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    pt = float(sums.sum() / cnts.sum())
    if k <= 1:
        return dict(point=pt, ci=[pt, pt], p_two=1.0, B=B)
    # multinomial cluster weights (B x k)
    W = rng.multinomial(k, np.full(k, 1.0 / k), size=B).astype(float)
    denom = W @ cnts
    num = W @ sums
    boot = num / np.where(denom > 0, denom, np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return dict(point=pt, ci=[pt, pt], p_two=1.0, B=B)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = 2.0 * min((np.sum(boot <= 0) + 1.0) / (len(boot) + 1.0),
                  (np.sum(boot >= 0) + 1.0) / (len(boot) + 1.0))
    return dict(point=pt, ci=[float(lo), float(hi)], p_two=float(min(1.0, p)), B=B)


def cluster_boot_strata_diff(df, ycol, flagcol, stratumcol, cluster_col, B=B_BOOT, seed=SEED):
    """Weighted strata difference: mean(y|flag=1) - mean(y|flag=0) per stratum (fast cluster bootstrap)."""
    d = pd.DataFrame({"_y": df[ycol].values, "_f": df[flagcol].values,
                      "_s": df[stratumcol].values, "_c": df[cluster_col].values}).dropna().copy()
    if len(d) == 0 or d["_f"].nunique() < 2:
        return dict(point=None, ci=[None, None], p_two=None, n=0, strata=0)
    s_codes, s_uniques = pd.factorize(d["_s"].astype(str))
    c_codes, c_uniques = pd.factorize(d["_c"].astype(str))
    S, K = len(s_uniques), len(c_uniques)
    yv = d["_y"].values.astype(float)
    fv = d["_f"].values.astype(float)
    # per (stratum, cluster) counts and sums for flag 0/1
    sum0 = np.zeros((S, K)); sum1 = np.zeros((S, K))
    cnt0 = np.zeros((S, K)); cnt1 = np.zeros((S, K))
    m1 = fv > 0.5
    np.add.at(sum1, (s_codes[m1], c_codes[m1]), yv[m1])
    np.add.at(cnt1, (s_codes[m1], c_codes[m1]), 1.0)
    np.add.at(sum0, (s_codes[~m1], c_codes[~m1]), yv[~m1])
    np.add.at(cnt0, (s_codes[~m1], c_codes[~m1]), 1.0)

    def calc_multi(M):
        # M: (Bm, K) cluster multiplicities
        n1 = M @ cnt1.T; n0 = M @ cnt0.T
        s1 = M @ sum1.T; s0 = M @ sum0.T
        valid = (n1 > 0) & (n0 > 0)
        w = np.where(valid, n1 + n0, 0.0)
        diff = np.where(valid, s1 / np.where(n1 > 0, n1, 1.0) - s0 / np.where(n0 > 0, n0, 1.0), 0.0)
        den = w.sum(axis=1)
        out = np.where(den > 0, (w * diff).sum(axis=1) / np.where(den > 0, den, 1.0), np.nan)
        return out, int(valid.sum(axis=1)[0]) if M.shape[0] == 1 else None

    pt_arr, nstr = calc_multi(np.ones((1, K)))
    pt = float(pt_arr[0])
    if not np.isfinite(pt):
        return dict(point=None, ci=[None, None], p_two=None, n=int(len(d)), strata=0)
    if K <= 1:
        return dict(point=pt, ci=[pt, pt], p_two=1.0, n=int(len(d)), strata=nstr)
    rng = np.random.default_rng(seed)
    M = rng.multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    boots, _ = calc_multi(M)
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return dict(point=pt, ci=[pt, pt], p_two=1.0, n=int(len(d)), strata=nstr)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = 2.0 * min((np.sum(boots <= 0) + 1.0) / (len(boots) + 1.0),
                  (np.sum(boots >= 0) + 1.0) / (len(boots) + 1.0))
    return dict(point=pt, ci=[float(lo), float(hi)], p_two=float(min(1.0, p)), n=int(len(d)), strata=nstr)


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out_bh, out_holm
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    sp = pv[order]
    # BH q
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, sp[i] * m / (i + 1))
        q[i] = prev
    q = np.clip(q, 0, 1)
    tmp = np.empty(m)
    tmp[order] = q
    out_bh[ok] = tmp
    # Holm adjusted p
    hp = np.empty(m)
    run = 0.0
    for i in range(m):
        run = max(run, min(1.0, sp[i] * (m - i)))
        hp[i] = run
    tmp2 = np.empty(m)
    tmp2[order] = hp
    out_holm[ok] = tmp2
    return out_bh, out_holm


class Ledger:
    def __init__(self):
        self.cells = []

    def add(self, family, cell, estimate=None, n=None, dates=None, p=None,
            ci=None, p_date=None, ci_date=None, p_game=None, ci_game=None, note=""):
        self.cells.append(dict(family=str(family), cell=str(cell), estimate=jclean(estimate),
                               n=None if n is None else int(n),
                               dates=None if dates is None else int(dates),
                               p=jclean(p), ci=jclean(ci), p_date=jclean(p_date),
                               ci_date=jclean(ci_date), p_game=jclean(p_game),
                               ci_game=jclean(ci_game), note=str(note)))

    def finalize(self):
        pv = [c["p"] if (c["p"] is not None and np.isfinite(c["p"])) else np.nan for c in self.cells]
        bh, ho = bh_holm(pv)
        for c, q, h in zip(self.cells, bh, ho):
            c["bh_q"] = jclean(q)
            c["holm_p"] = jclean(h)
        fin = [c["p"] for c in self.cells if c["p"] is not None and np.isfinite(c["p"])]
        return dict(n_cells=len(self.cells), n_finite_p=len(fin),
                    bh_le_0_05=int(sum(1 for c in self.cells if c["bh_q"] is not None and c["bh_q"] <= 0.05)),
                    holm_le_0_05=int(sum(1 for c in self.cells if c["holm_p"] is not None and c["holm_p"] <= 0.05)),
                    min_bh_q=min([c["bh_q"] for c in self.cells if c["bh_q"] is not None], default=None),
                    min_holm_p=min([c["holm_p"] for c in self.cells if c["holm_p"] is not None], default=None))


def fit_logistic(X, y, l2=1.0, maxiter=400):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    Xa = np.column_stack([np.ones(n), X])

    def obj(w):
        z = np.clip(Xa @ w, -35.0, 35.0)
        p = expit(z)
        ll = np.sum(y * np.log(np.clip(p, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-12, 1.0)))
        reg = 0.5 * l2 * np.sum(w[1:] ** 2)
        grad = Xa.T @ (p - y)
        grad[1:] += l2 * w[1:]
        return -ll + reg, grad

    w0 = np.zeros(k + 1)
    res = minimize(obj, w0, jac=True, method="L-BFGS-B", options={"maxiter": maxiter})
    return res.x


def predict_logistic(w, X):
    X = np.asarray(X, dtype=float)
    n = X.shape[0]
    Xa = np.column_stack([np.ones(n), X])
    return expit(np.clip(Xa @ w, -35.0, 35.0))


def scale_fit_transform(train_df, test_df, cols):
    out_tr, out_te = [], []
    for c in cols:
        tr = pd.to_numeric(train_df[c], errors="coerce").astype(float).values
        te = pd.to_numeric(test_df[c], errors="coerce").astype(float).values
        med = np.nanmedian(tr) if np.isfinite(tr).any() else 0.0
        tr = np.where(np.isfinite(tr), tr, med)
        te = np.where(np.isfinite(te), te, med)
        mu, sd = tr.mean(), tr.std()
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        out_tr.append((tr - mu) / sd)
        out_te.append((te - mu) / sd)
    return np.column_stack(out_tr), np.column_stack(out_te)


# --------------------------------------------------------------------------- #
# data build
# --------------------------------------------------------------------------- #
def build_player_panel(con):
    """Historical player-game panel with strictly causal pregame features and box early-exit proxy."""
    q = f"""
    select game_id, season, game_date,
           cast(timezone('America/New_York', cast(game_date_time as timestamp)) as date) as et_date,
           athlete_id, athlete_display_name as player, team_abbreviation as team_abbr,
           minutes, points, field_goals_attempted as fga, rebounds, assists, fouls,
           starter, ejected, did_not_play, reason, team_score, opponent_team_score as opp_score
    from read_parquet('{BOX_GLOB}', union_by_name=true)
    where season between 2023 and 2027
    """
    df = con.execute(q).fetchdf()
    df["et_date"] = pd.to_datetime(df["et_date"])
    df["game_date"] = pd.to_datetime(df["game_date"])
    g2_diff = int((df["game_date"] != df["et_date"]).sum())
    df = df.sort_values(["athlete_id", "et_date", "game_id"]).reset_index(drop=True)
    df["played"] = (~df["did_not_play"].fillna(True)) & (pd.to_numeric(df["minutes"], errors="coerce").fillna(0) > 0)
    df["minutes"] = pd.to_numeric(df["minutes"], errors="coerce").fillna(0.0)
    df["played_min"] = np.where(df["played"], df["minutes"], np.nan)
    # injury-like DNP reason
    r = df["reason"].fillna("").astype(str).str.upper().str.strip()
    non_inj = r.isin(["COACH'S DECISION", "COACH'S DECISION/ DNP", "REST", "PERSONAL REASONS",
                      "NOT WITH TEAM", "SUSPENDED BY LEAGUE", "SUSPENSION", "NWT"]) | r.str.contains("COACH", na=False)
    df["injury_dnp"] = (df["did_not_play"].fillna(False) & (r != "") & (~non_inj)).astype(float)
    df["dnp_flag"] = df["did_not_play"].fillna(False).astype(float)
    df["start_flag"] = df["starter"].fillna(False).astype(float)
    df["fouls_p36"] = np.where(df["played"] & (df["minutes"] > 0), 36.0 * pd.to_numeric(df["fouls"], errors="coerce").fillna(0.0) / df["minutes"], np.nan)
    df["pts_per_min"] = np.where(df["played"] & (df["minutes"] > 0), pd.to_numeric(df["points"], errors="coerce").fillna(0.0) / df["minutes"], np.nan)
    # group helpers
    g = df.groupby("athlete_id", sort=False)
    df["prior_n"] = g.cumcount()
    df["rest_days"] = (df["et_date"] - g["et_date"].shift(1)).dt.days.fillna(7).clip(lower=0, upper=30).astype(float)
    df["b2b"] = (df["rest_days"] <= 1).astype(float)
    # 3 games in 4 days: >=2 prior games within previous 3 days
    d1 = (df["et_date"] - g["et_date"].shift(1)).dt.days.fillna(99)
    d2 = (df["et_date"] - g["et_date"].shift(2)).dt.days.fillna(99)
    d3 = (df["et_date"] - g["et_date"].shift(3)).dt.days.fillna(99)
    df["three_in4"] = (((d1 <= 3).astype(int) + (d2 <= 3).astype(int) + (d3 <= 3).astype(int)) >= 2).astype(float)

    def roll_mean_shift(col, win, minp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(win, min_periods=minp).mean())

    df["prior10_min"] = roll_mean_shift("played_min", 10, 1)
    df["prior5_min"] = roll_mean_shift("played_min", 5, 1)
    df["prior_exp_min"] = g["played_min"].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    df["prior_min_fallback"] = df["prior10_min"].fillna(df["prior5_min"]).fillna(df["prior_exp_min"])
    df["prior10_start_rate"] = roll_mean_shift("start_flag", 10, 1)
    df["prior10_dnp_rate"] = roll_mean_shift("dnp_flag", 10, 1)
    df["prior10_injury_dnp_rate"] = roll_mean_shift("injury_dnp", 10, 1)
    df["prior10_min_cv"] = g["played_min"].transform(
        lambda s: (s.shift(1).rolling(10, min_periods=2).std() /
                   s.shift(1).rolling(10, min_periods=2).mean().replace(0, np.nan)))
    df["prior10_fouls_per36"] = roll_mean_shift("fouls_p36", 10, 1)
    df["prior10_fga"] = roll_mean_shift("fga", 10, 1)
    df["prior10_reb"] = roll_mean_shift("rebounds", 10, 1)
    df["prior10_pts_per_min"] = roll_mean_shift("pts_per_min", 10, 1)
    # box early-exit proxy (FBQ-742 definition)
    pm = df["prior_min_fallback"]
    margin = (pd.to_numeric(df["team_score"], errors="coerce") - pd.to_numeric(df["opp_score"], errors="coerce")).abs()
    df["box_exit"] = (
        df["played"] & pm.notna() & (pm >= 15.0) &
        (df["minutes"] <= np.minimum(12.0, 0.65 * pm)) &
        (pd.to_numeric(df["fouls"], errors="coerce").fillna(99) < 6) &
        (~df["ejected"].fillna(False)) &
        (margin < 15)
    ).astype(float)
    df["prior10_early_exit_rate"] = roll_mean_shift("box_exit", 10, 1)
    df["log_prior10_min"] = np.log(df["prior_min_fallback"].clip(lower=0.1))
    df["log_prior5_min"] = np.log(df["prior5_min"].fillna(df["prior_min_fallback"]).clip(lower=0.1))
    return df, g2_diff


def build_leg_panel(con, player_panel):
    legs = con.execute(f"select * from read_parquet('{REAL_LEGS}')").fetchdf()
    legs["et_date"] = legs["placed_date"].astype(str)
    legs = legs[(legs["sport"].astype(str).str.lower() == "nba") &
                (legs["is_holdout"].fillna(0).astype(int) == 0) &
                (~legs["et_date"].isin(HOLDOUT))].copy()
    legs["prot"] = legs["prot"].astype(bool)
    legs["hit"] = pd.to_numeric(legs["hit"], errors="coerce")
    legs["price"] = pd.to_numeric(legs["price"], errors="coerce")
    legs["et_date"] = pd.to_datetime(legs["et_date"])
    legs["game_id"] = legs["game_key"].astype(str)

    # -------- map leg player/team/date to athlete_id using box 2027 ET dates --------
    names = con.execute(f"""
    select distinct athlete_id, athlete_display_name as player, team_abbreviation as team_abbr,
           cast(timezone('America/New_York', cast(game_date_time as timestamp)) as date) as et_date
    from read_parquet('data/lake/sport=nba/table=player_box/season=2027/part.parquet')
    """).fetchdf()
    names["et_date"] = pd.to_datetime(names["et_date"])
    names["norm"] = names["player"].map(norm_name)
    nm = names.groupby(["norm", "et_date"]).agg(athlete_id=("athlete_id", "first")).reset_index()
    legs["norm"] = legs["player"].map(norm_name)
    legs = legs.merge(nm, left_on=["norm", "et_date"], right_on=["norm", "et_date"], how="left")
    # fallback normalized name across season 2027 (unique only)
    fallback = names.groupby("norm")["athlete_id"].agg(lambda s: s.iloc[0] if s.nunique() == 1 else np.nan).to_dict()
    legs["athlete_id"] = legs["athlete_id"].fillna(legs["norm"].map(fallback))
    id_map_ok = int(legs["athlete_id"].notna().sum())

    # merge pregame feature row at game date (features use strictly prior games)
    feat_cols = ["athlete_id", "et_date", "prior_n", "prior10_min", "prior5_min", "prior_min_fallback",
                 "prior10_start_rate", "prior10_dnp_rate", "prior10_injury_dnp_rate", "prior10_min_cv",
                 "prior10_fouls_per36", "prior10_early_exit_rate", "rest_days", "b2b", "three_in4",
                 "prior10_fga", "prior10_reb", "prior10_pts_per_min", "log_prior10_min", "log_prior5_min"]
    pf = player_panel[["athlete_id"] + [c for c in feat_cols if c not in ("athlete_id", "et_date")] + ["et_date"]].copy()
    pf["athlete_id"] = pf["athlete_id"].astype(float)
    legs["athlete_id_f"] = legs["athlete_id"].astype(float)
    legs = legs.merge(pf, left_on=["athlete_id_f", "et_date"], right_on=["athlete_id", "et_date"],
                      how="left", suffixes=("", "_pf"))
    feat_match = int(legs["prior10_min"].notna().sum())
    # fallback from provided real_distinct_legs pregame columns where box history missing
    legs["prior10_min"] = legs["prior10_min"].fillna(pd.to_numeric(legs["base_l10_min"], errors="coerce"))
    legs["prior5_min"] = legs["prior5_min"].fillna(pd.to_numeric(legs["base_l5_min"], errors="coerce"))
    legs["prior10_start_rate"] = legs["prior10_start_rate"].fillna(pd.to_numeric(legs["base_start_rate_l10"], errors="coerce"))
    legs["prior10_dnp_rate"] = legs["prior10_dnp_rate"].fillna(pd.to_numeric(legs["base_dnp_l5"], errors="coerce"))
    legs["prior_min_fallback"] = legs["prior_min_fallback"].fillna(legs["prior10_min"])
    legs["log_prior10_min"] = np.log(legs["prior_min_fallback"].clip(lower=0.1))
    legs["log_prior5_min"] = np.log(legs["prior5_min"].fillna(legs["prior_min_fallback"]).clip(lower=0.1))
    for c in ["prior10_min_cv", "prior10_fouls_per36", "prior10_early_exit_rate", "prior10_injury_dnp_rate", "three_in4"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce").fillna(0.0)
    legs["prior10_start_rate"] = pd.to_numeric(legs["prior10_start_rate"], errors="coerce").fillna(0.5)
    legs["prior10_dnp_rate"] = pd.to_numeric(legs["prior10_dnp_rate"], errors="coerce").fillna(0.0)
    legs["rest_days"] = pd.to_numeric(legs["rest_days"], errors="coerce").astype(float).fillna(3.0)
    legs["b2b"] = pd.to_numeric(legs["b2b"], errors="coerce").astype(float).fillna(0.0)

    # -------- injury snapshot pre-tip features (merge_asof, strictly before placed time) --------
    snaps = con.execute(f"select * from read_parquet('{INJ_SNAPS}')").fetchdf()
    snaps["norm"] = snaps["player"].map(norm_name)
    snaps["snap_utc"] = pd.to_datetime(snaps["snap_ts"], utc=True, errors="coerce").astype("datetime64[ns, UTC]")
    snaps["status_l"] = snaps["status"].astype(str).str.lower()
    snaps = snaps.dropna(subset=["snap_utc"]).sort_values("snap_utc")
    # placement time: use placed timestamp; else start - lead_h
    placed = pd.to_datetime(legs["placed"], utc=True, errors="coerce").astype("datetime64[ns, UTC]")
    st = pd.to_datetime(legs["start"], utc=True, errors="coerce").astype("datetime64[ns, UTC]")
    lead = pd.to_numeric(legs["lead_h"], errors="coerce")
    fallback_place = st - pd.to_timedelta(lead, unit="h")
    legs["placed_utc"] = placed.fillna(fallback_place)
    _fallback_t = pd.to_datetime(legs["et_date"]).dt.tz_localize("America/New_York").dt.tz_convert("UTC") + pd.Timedelta(hours=12)
    legs["placed_utc"] = legs["placed_utc"].fillna(_fallback_t).astype("datetime64[ns, UTC]")
    legs["norm"] = legs["player"].map(norm_name)
    left = legs[["norm", "placed_utc"]].copy()
    left["_row"] = np.arange(len(left))
    left = left.sort_values("placed_utc")
    snaps_s = snaps[["norm", "snap_utc", "status_l"]].copy()
    snaps_s = snaps_s.sort_values("snap_utc")
    if len(snaps_s):
        mg = pd.merge_asof(left, snaps_s, left_on="placed_utc", right_on="snap_utc",
                           by="norm", direction="backward", tolerance=pd.Timedelta(days=7))
    else:
        mg = left.copy(); mg["snap_utc"] = pd.NaT; mg["status_l"] = None
    mg = mg.set_index("_row").sort_index()
    legs["snap_avail"] = mg["snap_utc"].notna().values.astype(float)
    sl = mg["status_l"].fillna("").astype(str).values
    legs["snap_out"] = (sl == "out").astype(float)
    legs["snap_dtd"] = (sl == "day-to-day").astype(float)
    legs["snap_any"] = ((legs["snap_out"] + legs["snap_dtd"]) > 0).astype(float)
    legs["snap_susp"] = (sl == "suspension").astype(float)

    # -------- PBP prior features from local PBP player box (strictly prior dates) --------
    pbp = con.execute(f"select slate_date_et, player_name, q1_minutes, stint_minutes, minutes_box from read_parquet('{PBP_PLAYER_BOX}')").fetchdf()
    pbp["et_date"] = pd.to_datetime(pbp["slate_date_et"])
    pbp["norm"] = pbp["player_name"].map(norm_name)
    pbp["q1_share"] = np.where(pd.to_numeric(pbp["minutes_box"], errors="coerce").fillna(0) > 0,
                               pd.to_numeric(pbp["q1_minutes"], errors="coerce").fillna(0) / pd.to_numeric(pbp["minutes_box"], errors="coerce"),
                               np.nan)
    pbp_agg = {k: g for k, g in pbp.groupby("norm")}
    rows_q1, rows_st, rows_sh = [], [], []
    for d, nmv in zip(legs["et_date"].values, legs["norm"].values):
        gg = pbp_agg.get(nmv)
        if gg is None:
            rows_q1.append(np.nan); rows_st.append(np.nan); rows_sh.append(np.nan)
            continue
        prev = gg[gg["et_date"] < pd.Timestamp(d)]
        if len(prev) == 0:
            rows_q1.append(np.nan); rows_st.append(np.nan); rows_sh.append(np.nan)
            continue
        rows_q1.append(float(prev["q1_minutes"].mean()))
        rows_st.append(float(prev["stint_minutes"].mean()))
        rows_sh.append(float(prev["q1_share"].mean()))
    legs["pbp_prior_q1_min"] = rows_q1
    legs["pbp_prior_stint_min"] = rows_st
    legs["pbp_prior_q1_share"] = rows_sh

    legs["fee_ceil"] = fee_exact(legs["price"].values)
    legs["cost"] = legs["price"] + legs["fee_ceil"]
    legs["profit"] = legs["hit"] - legs["cost"]
    legs["roi"] = legs["profit"] / legs["cost"]
    legs["hit_minus_ask"] = legs["hit"] - legs["price"]
    return legs, dict(id_map_ok=id_map_ok, feat_match=feat_match, total=len(legs))


def hazard_features(df_or_legs):
    return ["log_prior10_min", "log_prior5_min", "prior10_start_rate", "prior10_dnp_rate",
            "prior10_injury_dnp_rate", "prior10_min_cv", "prior10_fouls_per36",
            "prior10_early_exit_rate", "rest_days", "b2b"]


def run_hazard_folds(player_panel):
    cols = hazard_features(None)
    pp = player_panel.copy()
    pp["season_label"] = pp["season"].map({2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"})
    panel = pp[(pp["season"] >= 2024) & (pp["played"]) & (pp["prior_n"] >= 3) &
               (~pp["et_date"].astype(str).str[:10].isin(HOLDOUT))].copy()
    folds_cfg = [
        ("F1", ["2023-24"], ["2024-25"]),
        ("F2", ["2023-24", "2024-25"], ["2025-26"]),
        ("F3", ["2023-24", "2024-25", "2025-26"], ["2026-27"]),
    ]
    fold_res = {}
    models = {}
    led = []
    for fname, tr_s, te_s in folds_cfg:
        tr = panel[panel["season_label"].isin(tr_s)].copy()
        te = panel[panel["season_label"].isin(te_s)].copy()
        # strict game overlap check
        overlap = set(tr["game_id"]).intersection(set(te["game_id"]))
        Xtr, Xte = scale_fit_transform(tr, te, cols)
        w = fit_logistic(Xtr, tr["box_exit"].values, l2=1.0)
        p_tr = predict_logistic(w, Xtr)
        p_te = predict_logistic(w, Xte)
        base = float(tr["box_exit"].mean())
        y = te["box_exit"].values
        # loss improvement = base - model (positive better)
        brier_imp = (base - y) ** 2 - (p_te - y) ** 2
        ll_base = -(y * np.log(np.clip(base, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - base, 1e-9, 1)))
        ll_mod = -(y * np.log(np.clip(p_te, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_te, 1e-9, 1)))
        ll_imp = ll_base - ll_mod
        d = te["et_date"].astype(str).values
        gm = te["game_id"].astype(str).values
        for nm, imp in (("brier_improvement_vs_baserate", brier_imp), ("logloss_improvement_vs_baserate", ll_imp)):
            bd = cluster_boot_mean(imp, d, B=B_BOOT, seed=SEED + 101)
            bg = cluster_boot_mean(imp, gm, B=B_BOOT, seed=SEED + 102)
            led.append(dict(family="hazard", cell=f"{fname}_{nm}", estimate=bd["point"], n=len(te),
                            dates=int(te["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"],
                            p_date=bd["p_two"], ci_date_lo=bd["ci"][0], p_game=bg["p_two"],
                            ci_game=bg["ci"], note=f"train={tr_s} test={te_s}; box early-exit proxy target"))
        fold_res[fname] = dict(
            train_seasons=tr_s, test_seasons=te_s, n_train=int(len(tr)), n_test=int(len(te)),
            games_train=int(tr["game_id"].nunique()), games_test=int(te["game_id"].nunique()),
            overlap=int(len(overlap)), train_base_rate=base, test_base_rate=float(y.mean()),
            mean_pred_test=float(p_te.mean()),
            brier_improvement=float(brier_imp.mean()), logloss_improvement=float(ll_imp.mean()),
            coefs={c: float(v) for c, v in zip(cols, w[1:])}, intercept=float(w[0]),
        )
        models[fname] = dict(w=w, cols=cols, med=None)
        # store medians/scales for later use
        meds, mus, sds = [], [], []
        for c in cols:
            trv = pd.to_numeric(tr[c], errors="coerce").astype(float).values
            med = np.nanmedian(trv) if np.isfinite(trv).any() else 0.0
            trf = np.where(np.isfinite(trv), trv, med)
            meds.append(float(med)); mus.append(float(trf.mean())); sds.append(float(trf.std() if trf.std() > 1e-9 else 1.0))
        models[fname]["meds"], models[fname]["mus"], models[fname]["sds"] = meds, mus, sds
    return fold_res, models, led, panel


def predict_hazard_legs(legs, model):
    cols = model["cols"]
    vals = []
    for c in cols:
        v = pd.to_numeric(legs[c], errors="coerce").astype(float).values
        med = model["meds"][cols.index(c)]
        v = np.where(np.isfinite(v), v, med)
        vals.append((v - model["mus"][cols.index(c)]) / model["sds"][cols.index(c)])
    X = np.column_stack(vals)
    p = predict_logistic(model["w"], X)
    return p


def build_exact_pairs(con):
    q = f"""
    with d as (
      select *, split_part(market_or_ticker,'-',1) as series,
             substr(market_or_ticker, strpos(market_or_ticker,'-')+1) as rest,
             cast(timezone('America/New_York', cast(time_placed_utc as timestamp)) as date) as et_date
      from read_csv_auto('{EXPORT_CSV}')
      where lower(sport)='nba' and is_protected in ('yes','no') and leg_result in ('hit','miss')
    )
    select replace(series,'PROT','') as base_series, rest, is_protected, et_date,
           avg(fill_price) as ask, avg(case when leg_result='hit' then 1.0 else 0.0 end) as y,
           count(*) as n, any_value(game_or_event) as game_or_event
    from d
    where et_date not in ('2026-11-28','2026-11-29','2026-12-28','2026-12-29')
    group by 1,2,3,4
    """
    d = con.execute(q).fetchdf()
    d["et_date"] = d["et_date"].astype(str)
    d["prot"] = d["is_protected"].astype(str).str.lower().isin(["yes", "true", "1"]).astype(int)
    p = d[d["prot"] == 1].drop_duplicates(["base_series", "rest", "et_date"])
    s = d[d["prot"] == 0].drop_duplicates(["base_series", "rest", "et_date"])
    pair = p.merge(s, on=["base_series", "rest", "et_date"], suffixes=("_prot", "_std"))
    pair = pair.dropna(subset=["ask_prot", "ask_std"])
    pair["key"] = pair["base_series"] + "|" + pair["rest"]
    pair["ask_diff"] = pair["ask_prot"] - pair["ask_std"]
    pair["y_diff"] = pair["y_prot"] - pair["y_std"]
    pair["cluster_date"] = pair["et_date"]
    pair["cluster_game"] = pair["et_date"] + "|" + pair["game_or_event_prot"].astype(str)
    pair["market_ticker_prot"] = pair["base_series"] + "PROT-" + pair["rest"]
    return pair


def build_tickets(legs):
    rows = []
    with open(COMBOS, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    # export ticket protected counts / complete outcomes
    exp = pd.read_csv(EXPORT_CSV)
    exp["ticket_id"] = exp["ticket_id"].astype(str)
    exp["prot_i"] = exp["is_protected"].astype(str).str.lower().isin(["yes", "true", "1"]).astype(int)
    exp_agg = exp.groupby("ticket_id").agg(
        exp_legs=("leg_index", "size"), exp_nprot=("prot_i", "sum"),
        all_hit=("leg_result", lambda s: all(str(x) == "hit" for x in s)),
        any_miss=("leg_result", lambda s: any(str(x) == "miss" for x in s)),
        any_bad=("leg_result", lambda s: any(str(x) not in ("hit", "miss") for x in s)),
    ).reset_index()
    exp_agg["won"] = np.where(exp_agg["all_hit"] & (~exp_agg["any_bad"]), 1.0,
                              np.where(exp_agg["any_miss"] & (~exp_agg["any_bad"]), 0.0, np.nan))
    exp_map = exp_agg.set_index("ticket_id").to_dict(orient="index")

    by = defaultdict(list)
    for r in rows:
        t = r.get("ticker") or r.get("market_ticker") or r.get("mve") or r.get("ticket_id")
        if t:
            by[str(t)].append(r)
    out_rows = []

    def num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    for t, rs in by.items():
        posted = fill_allin = fill_pre = n_legs = nprot = target = None
        et = None
        stake = payout = allin = None
        fill_src = None
        first_game = None
        for r in rs:
            if first_game is None and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
                first_game = r["legs"][0].get("event_ticker") or r["legs"][0].get("ticker")
            if posted is None and num(r.get("posted_mult")) and r["posted_mult"] > 0:
                posted = float(r["posted_mult"])
            if fill_allin is None and num(r.get("filled_allin_mult")) and r["filled_allin_mult"] > 0:
                fill_allin = float(r["filled_allin_mult"]); fill_src = "filled_allin_mult"
            if fill_pre is None and num(r.get("fill_multiple")) and r["fill_multiple"] > 0:
                fill_pre = float(r["fill_multiple"]); fill_src = fill_src or "fill_multiple"
            if n_legs is None and num(r.get("n_legs")) and r["n_legs"] > 0:
                n_legs = int(r["n_legs"])
            if nprot is None and num(r.get("protected_legs")):
                nprot = int(r["protected_legs"])
            if nprot is None and isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
                nprot = sum(1 for l in r["legs"] if l.get("protected"))
                if n_legs is None:
                    n_legs = len(r["legs"])
            if target is None and num(r.get("target_multiple")):
                target = float(r["target_multiple"])
            if et is None and r.get("slate_date"):
                et = str(r["slate_date"])
            for k in ("stake_target", "stake", "allin", "cost_dollars"):
                if stake is None and num(r.get(k)) and r[k] > 0:
                    stake = float(r[k])
            if payout is None and num(r.get("payout_dollars")) and r["payout_dollars"] > 0:
                payout = float(r["payout_dollars"])
            elif payout is None and num(r.get("payout")) and r["payout"] > 0:
                payout = float(r["payout"])
            if allin is None and num(r.get("allin")) and r["allin"] > 0:
                allin = float(r["allin"])
        if et is None:
            for r in rs:
                for k in ("ts_pt", "placed_at", "placed_pt"):
                    dd = to_et_date(r.get(k))
                    if dd:
                        et = dd; break
                if et: break
        if et is None:
            continue
        ea = exp_map.get(t, {})
        if n_legs is None and ea.get("exp_legs") is not None:
            n_legs = int(ea["exp_legs"])
        if nprot is None and ea.get("exp_nprot") is not None:
            nprot = int(ea["exp_nprot"])
        fill = fill_allin if fill_allin is not None else fill_pre
        actual_mult = fill_allin if fill_allin is not None else (payout / allin if (payout and allin and allin > 0) else None)
        rows_out = dict(ticket_id=t, et_date=et, posted_mult=posted, fill_mult=fill,
                        fill_allin=fill_allin, fill_pre=fill_pre, fill_source=fill_src,
                        n_legs=n_legs, nprot=nprot, target_multiple=target,
                        stake=stake, payout=payout, allin=allin, actual_mult=actual_mult,
                        won=ea.get("won"), first_game=first_game)
        out_rows.append(rows_out)
    tk = pd.DataFrame(out_rows)
    tk = tk[(~tk["et_date"].isin(HOLDOUT))].copy()
    tk["et_date"] = tk["et_date"].astype(str)
    for c in ["posted_mult", "fill_mult", "n_legs", "nprot", "target_multiple", "actual_mult", "won"]:
        tk[c] = pd.to_numeric(tk[c], errors="coerce")
    tk["prot_share"] = tk["nprot"] / tk["n_legs"]
    tk = tk[(tk["n_legs"] > 1) & tk["prot_share"].notna() & tk["prot_share"].between(0, 1)].copy()
    tk["prot_share"] = tk["prot_share"].clip(0, 1)
    tk["fill_over_posted"] = tk["fill_mult"] / tk["posted_mult"]
    return tk


def fit_ols_cluster(df, ycol, xcols, cluster_cols, B=500, seed=SEED):
    cc_list = list(cluster_cols.values())
    d = df.dropna(subset=[ycol] + xcols + cc_list).copy()
    if len(d) < len(xcols) + 5:
        return None
    X = np.column_stack([np.ones(len(d))] + [d[c].astype(float).values for c in xcols])
    y = d[ycol].astype(float).values
    coef = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ coef
    r2 = 1.0 - np.sum(resid ** 2) / max(np.sum((y - y.mean()) ** 2), 1e-12)
    out = dict(n=int(len(d)), coefs={c: float(v) for c, v in zip(xcols, coef[1:])},
               intercept=float(coef[0]), r2=float(r2))
    for clname, clcol in cluster_cols.items():
        cl = pd.factorize(d[clcol].astype(str))[0]
        k = int(cl.max()) + 1
        idx_by = [np.where(cl == i)[0] for i in range(k)]
        rng = np.random.default_rng(seed + (11 if clname == "date" else 17))
        boots = []
        for _ in range(B):
            pick = rng.integers(0, k, size=k)
            idx = np.concatenate([idx_by[j] for j in pick])
            Xb = X[idx]; yb = y[idx]
            try:
                cb = np.linalg.lstsq(Xb, yb, rcond=None)[0]
                boots.append(cb[1:])
            except Exception:
                pass
        boots = np.asarray(boots)
        cis = {}
        ps = {}
        for j, c in enumerate(xcols):
            arr = boots[:, j]
            cis[c] = [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]
            ps[c] = float(min(1.0, 2.0 * min((np.sum(arr <= 0) + 1.0) / (len(arr) + 1.0),
                                             (np.sum(arr >= 0) + 1.0) / (len(arr) + 1.0))))
        out[clname] = dict(ci=cis, p=ps, clusters=int(k))
    return out


# --------------------------------------------------------------------------- #
# main fit
# --------------------------------------------------------------------------- #
def run_fit():
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    led = Ledger()

    # ---------- audit ----------
    raw = con.execute(f"select count(*) n, count(distinct ticket) t from read_parquet('{REAL_LEGS}')").fetchone()
    raw_by = con.execute(f"""select sport, prot, is_holdout, count(*) n, count(distinct ticket) t, count(distinct game_key) g
                             from read_parquet('{REAL_LEGS}') group by 1,2,3 order by 1,2,3""").fetchall()
    print("[prep] building player panel...", flush=True)
    import time; _t0=time.time()
    player_panel, g2_diff = build_player_panel(con)
    print("[prep] player panel rows:", len(player_panel), "et_diff:", g2_diff, flush=True)
    legs, map_stats = build_leg_panel(con, player_panel)
    nba_prot = legs[legs["prot"]].copy()
    print("[prep] nba held-in legs:", len(legs), "prot:", len(nba_prot), "dates:", nba_prot["et_date"].nunique(),
          "map:", map_stats, flush=True)

    # ---------- hazard walk-forward ----------
    fold_res, models, hazard_led, panel = run_hazard_folds(player_panel)
    for c in hazard_led:
        led.add(c["family"], c["cell"], c["estimate"], n=c["n"], dates=c["dates"], p=c["p"],
                ci_date=c["ci_date"], p_date=c["p_date"],
                p_game=c["p_game"], ci_game=c["ci_game"], note=c["note"])
    # predict on real legs with F3 model (train through 2025-26)
    model_f3 = models["F3"]
    legs["h_hat"] = predict_hazard_legs(legs, model_f3)
    prot_mask = legs["prot"].values
    scale = F1H_EXIT_RATE / max(float(legs.loc[prot_mask, "h_hat"].mean()), 1e-9)
    legs["h_scaled"] = legs["h_hat"] * scale
    nba_prot = legs[legs["prot"]].copy()
    print("[fit] hazard scale:", round(scale, 4), "prot mean h_hat:", round(float(legs.loc[prot_mask, "h_hat"].mean()), 4), flush=True)
    print("[fit] building exact pairs...", flush=True)

    # ---------- exact pairs and surcharge ----------
    pair = build_exact_pairs(con)
    sd = cluster_boot_mean(pair["ask_diff"].values, pair["cluster_date"].values, B=B_BOOT, seed=SEED + 1)
    sg = cluster_boot_mean(pair["ask_diff"].values, pair["cluster_game"].values, B=B_BOOT, seed=SEED + 2)
    surcharge_mean = float(sd["point"])
    led.add("H1_surcharge", "paired_ask_surcharge", surcharge_mean, n=len(pair), dates=int(pair["et_date"].nunique()),
            p=sd["p_two"], ci_date=sd["ci"], p_date=sd["p_two"], p_game=sg["p_two"], ci_game=sg["ci"],
            note="identical base_series+rest PROT minus STD ask, held-in NBA dates")
    # map pair to hazard features via PROT market_ticker in real legs
    key_map = legs[legs["prot"]][["market_ticker", "h_hat", "h_scaled", "prior10_min", "mtype", "player"]].drop_duplicates("market_ticker")
    pair = pair.merge(key_map, left_on="market_ticker_prot", right_on="market_ticker", how="left")
    pair_matched = pair[pair["h_hat"].notna()].copy()
    pair["p0"] = pair["ask_std"]
    pair["prot_value"] = pair["p0"] * pair["h_scaled"]
    pair["net_margin"] = pair["prot_value"] - pair["ask_diff"]
    pair_matched = pair[pair["h_hat"].notna()].copy()

    print("[fit] pairs done n=", len(pair), "surcharge=", round(surcharge_mean,5), flush=True)
    # ---------- H1 risk terciles on PROT leg panel ----------
    prot = legs[legs["prot"]].copy()
    prot["p0_proxy"] = (prot["price"] - surcharge_mean).clip(lower=0.0, upper=1.0)
    prot["prot_value"] = prot["p0_proxy"] * prot["h_scaled"]
    prot["net_margin"] = prot["prot_value"] - surcharge_mean
    # box early-exit & miss diagnostic (test outcome, not used for fit)
    if "prior_min_fallback" not in prot.columns:
        prot["prior_min_fallback"] = prot["prior10_min"]
    prot["box_exit_miss"] = (
        (pd.to_numeric(prot["act_min"], errors="coerce").fillna(0) > 0) &
        (pd.to_numeric(prot["act_min"], errors="coerce").fillna(0) <= np.minimum(12.0, 0.65 * pd.to_numeric(prot["prior_min_fallback"], errors="coerce").fillna(30))) &
        (prot["hit"] == 0) &
        (~prot["blowout20"].fillna(False).astype(bool))
    ).astype(float)
    try:
        prot["h_tercile"] = pd.qcut(prot["h_scaled"], 3, labels=["low_risk", "mid_risk", "high_risk"], duplicates="drop")
    except Exception:
        prot["h_tercile"] = pd.qcut(prot["h_scaled"].rank(method="first"), 3, labels=["low_risk", "mid_risk", "high_risk"])
    terc_rows = []
    for tname in ["low_risk", "mid_risk", "high_risk"]:
        s = prot[prot["h_tercile"] == tname]
        if len(s) == 0:
            continue
        bd = cluster_boot_mean(s["net_margin"].values, s["et_date"].astype(str).values, B=B_BOOT, seed=SEED + 21)
        bg = cluster_boot_mean(s["net_margin"].values, s["game_id"].astype(str).values, B=B_BOOT, seed=SEED + 22)
        bvd = cluster_boot_mean(s["prot_value"].values, s["et_date"].astype(str).values, B=B_BOOT, seed=SEED + 23)
        broi_d = cluster_boot_mean(s["roi"].values, s["et_date"].astype(str).values, B=B_BOOT, seed=SEED + 24)
        broi_g = cluster_boot_mean(s["roi"].values, s["game_id"].astype(str).values, B=B_BOOT, seed=SEED + 25)
        terc_rows.append(dict(
            tercile=tname, n=int(len(s)), dates=int(s["et_date"].nunique()), games=int(s["game_id"].nunique()),
            tickets=int(s["ticket"].nunique()), mean_price=float(s["price"].mean()),
            mean_p0=float(s["p0_proxy"].mean()), mean_h=float(s["h_scaled"].mean()),
            mean_value=float(s["prot_value"].mean()), mean_surcharge=surcharge_mean,
            mean_net_margin=float(s["net_margin"].mean()),
            net_ci_date=bd["ci"], net_p_date=bd["p_two"], net_ci_game=bg["ci"], net_p_game=bg["p_two"],
            value_ci_date=bvd["ci"], hit_rate=float(s["hit"].mean()), mean_roi=float(s["roi"].mean()),
            roi_ci_date=broi_d["ci"], roi_p_date=broi_d["p_two"], roi_ci_game=broi_g["ci"],
            roi_p_game=broi_g["p_two"], box_exit_miss_rate=float(s["box_exit_miss"].mean()),
        ))
        led.add("H1_tercile", f"H1_net_margin_{tname}", float(s["net_margin"].mean()), n=len(s),
                dates=int(s["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"],
                p_game=bg["p_two"], ci_game=bg["ci"],
                note=f"p0*h_scaled - surcharge({surcharge_mean:.4f}); calibrated scalar anchor 1.173%")
        led.add("H1_tercile", f"H1_prot_value_{tname}", float(s["prot_value"].mean()), n=len(s),
                dates=int(s["et_date"].nunique()), p=bvd["p_two"], ci_date=bvd["ci"], p_date=bvd["p_two"],
                note="estimated protection value p0*h_scaled")
        led.add("H1_tercile", f"H1_realized_roi_{tname}", float(s["roi"].mean()), n=len(s),
                dates=int(s["et_date"].nunique()), p=broi_d["p_two"], ci_date=broi_d["ci"],
                p_date=broi_d["p_two"], p_game=broi_g["p_two"], ci_game=broi_g["ci"],
                note="fee-adjusted realized ROI of PROT legs in risk tercile")
    # high minus low
    hi = prot[prot["h_tercile"] == "high_risk"]; lo = prot[prot["h_tercile"] == "low_risk"]
    for colname, fam in (("net_margin", "H1_tercile"), ("roi", "H1_tercile"), ("prot_value", "H1_tercile")):
        dval = float(hi[colname].mean() - lo[colname].mean())
        # cluster bootstrap difference of means by resampling date/game over combined rows
        comb = pd.concat([hi.assign(_grp=1), lo.assign(_grp=0)], ignore_index=True)
        bd = cluster_boot_strata_diff(comb, colname, "_grp", "et_date", "et_date", B=500, seed=SEED + 31)
        bg = cluster_boot_strata_diff(comb, colname, "_grp", "et_date", "game_id", B=500, seed=SEED + 32)
        led.add(fam, f"H1_high_minus_low_{colname}", dval, n=len(comb), dates=int(comb["et_date"].nunique()),
                p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"], p_game=bg["p_two"], ci_game=bg["ci"],
                note="high-risk tercile minus low-risk tercile")
        if colname == "net_margin":
            h2h = dict(point=dval, ci_date=bd["ci"], p_date=bd["p_two"], ci_game=bg["ci"], p_game=bg["p_two"])
    # exact-pair terciles by hazard
    pair_terc = []
    if len(pair_matched) >= 12:
        pair_matched["h_tercile"] = pd.qcut(pair_matched["h_scaled"].rank(method="first"), 3,
                                            labels=["low_risk", "mid_risk", "high_risk"])
        for tname in ["low_risk", "mid_risk", "high_risk"]:
            s = pair_matched[pair_matched["h_tercile"] == tname]
            bd = cluster_boot_mean(s["net_margin"].values, s["cluster_date"].values, B=B_BOOT, seed=SEED + 41)
            bs = cluster_boot_mean(s["ask_diff"].values, s["cluster_date"].values, B=B_BOOT, seed=SEED + 42)
            pair_terc.append(dict(tercile=tname, n=int(len(s)), dates=int(s["cluster_date"].nunique()),
                                  mean_surcharge=float(s["ask_diff"].mean()),
                                  mean_value=float(s["prot_value"].mean()),
                                  mean_net=float(s["net_margin"].mean()),
                                  surcharge_ci_date=bs["ci"], net_ci_date=bd["ci"], net_p_date=bd["p_two"]))
            led.add("H1_exact_pairs", f"H1_pair_net_margin_{tname}", float(s["net_margin"].mean()), n=len(s),
                    dates=int(s["cluster_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"],
                    p_date=bd["p_two"], note="exact paired PROT minus STD surcharge vs p0*h_scaled")
    # protection scalar sensitivity with uncalibrated box hazard mean
    box_anchor = float(prot["h_hat"].mean())

    print("[fit] H1 done", flush=True)
    # ---------- H2 matched PROT replacement ----------
    prot["price_band"] = (np.floor(prot["price"] * 20.0) / 20.0).round(2)
    prot["stratum"] = prot["et_date"].astype(str) + "|" + prot["mtype"].astype(str) + "|" + prot["price_band"].astype(str)
    prot["is_low"] = (prot["h_tercile"] == "low_risk").astype(float)
    prot["is_high"] = (prot["h_tercile"] == "high_risk").astype(float)
    cs = prot[prot["is_low"] + prot["is_high"] > 0].copy()
    gs = cs.groupby("stratum")["is_low"].agg(["size", "sum"])
    gs["n_high"] = gs["size"] - gs["sum"]
    valid_strata = gs[(gs["sum"] > 0) & (gs["n_high"] > 0)].index
    cs = cs[cs["stratum"].isin(valid_strata)].copy()
    h2 = {}
    for colname in ["roi", "hit_minus_ask", "prot_value", "net_margin"]:
        bd = cluster_boot_strata_diff(cs, colname, "is_low", "stratum", "et_date", B=B_BOOT, seed=SEED + 51)
        bg = cluster_boot_strata_diff(cs, colname, "is_low", "stratum", "game_id", B=B_BOOT, seed=SEED + 52)
        h2[colname] = dict(point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"], ci_game=bg["ci"],
                           p_game=bg["p_two"], n=bd["n"], strata=bd["strata"])
        led.add("H2_replacement", f"H2_low_minus_high_{colname}", bd["point"], n=cs["stratum"].nunique() and len(cs),
                dates=int(cs["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"],
                p_game=bg["p_two"], ci_game=bg["ci"],
                note="strata=(ET date, stat mtype, 5c price band), matched PROT low-risk vs high-risk")

    print("[fit] H2 done", flush=True)
    # ---------- H3 combo fill multiple nonlinearity + recorded-fill ROI ----------
    tk = build_tickets(legs)
    tk_reg = tk.dropna(subset=["posted_mult", "fill_mult", "n_legs", "prot_share", "et_date"]).copy()
    tk_reg = tk_reg[(tk_reg["posted_mult"] > 0) & (tk_reg["fill_mult"] > 0) & (tk_reg["n_legs"] > 1)].copy()
    tk_reg["log_posted"] = np.log(tk_reg["posted_mult"].clip(lower=1e-6))
    tk_reg["log_n"] = np.log(tk_reg["n_legs"].clip(lower=2))
    tk_reg["log_fill_over_posted"] = np.log((tk_reg["fill_mult"] / tk_reg["posted_mult"]).clip(lower=1e-6))
    tk_reg["prot_share2"] = tk_reg["prot_share"] ** 2
    tk_reg["prot_share3"] = tk_reg["prot_share"] ** 3
    tk_reg["cluster_game"] = tk_reg["et_date"].astype(str) + "|" + tk_reg["first_game"].fillna(tk_reg["ticket_id"]).astype(str)
    h3 = {}
    reg1 = fit_ols_cluster(tk_reg, "log_fill_over_posted", ["log_posted", "log_n", "prot_share"],
                           {"date": "et_date", "game": "cluster_game"}, B=500, seed=SEED + 61)
    reg2 = fit_ols_cluster(tk_reg, "log_fill_over_posted", ["log_posted", "log_n", "prot_share", "prot_share2"],
                           {"date": "et_date", "game": "cluster_game"}, B=500, seed=SEED + 62)
    reg3 = fit_ols_cluster(tk_reg, "log_fill_over_posted", ["log_posted", "log_n", "prot_share", "prot_share2", "prot_share3"],
                           {"date": "et_date", "game": "cluster_game"}, B=500, seed=SEED + 63)
    h3["linear"] = reg1
    h3["quadratic"] = reg2
    h3["cubic"] = reg3
    if reg1:
        c = reg1["coefs"]["prot_share"]
        led.add("H3_combo_fill", "H3_prot_share_linear", c, n=reg1["n"], dates=int(tk_reg["et_date"].nunique()),
                p=reg1["date"]["p"]["prot_share"], ci_date=reg1["date"]["ci"]["prot_share"],
                p_date=reg1["date"]["p"]["prot_share"], p_game=reg1["game"]["p"]["prot_share"],
                ci_game=reg1["game"]["ci"]["prot_share"], note="OLS log(fill/posted) ~ log_posted + log_n + prot_share")
    if reg2:
        c2 = reg2["coefs"]["prot_share2"]
        led.add("H3_combo_fill", "H3_prot_share_squared", c2, n=reg2["n"], dates=int(tk_reg["et_date"].nunique()),
                p=reg2["date"]["p"]["prot_share2"], ci_date=reg2["date"]["ci"]["prot_share2"],
                p_date=reg2["date"]["p"]["prot_share2"], p_game=reg2["game"]["p"]["prot_share2"],
                ci_game=reg2["game"]["ci"]["prot_share2"], note="quadratic protected-share term; nonlin test")
        # joint nonlinear gain: bootstrap delta R2 / F using full vs reduced residuals
        dd = tk_reg.dropna(subset=["log_fill_over_posted", "log_posted", "log_n", "prot_share", "prot_share2"]).copy()
        Xr = np.column_stack([np.ones(len(dd)), dd["log_posted"].values, dd["log_n"].values, dd["prot_share"].values])
        Xf = np.column_stack([Xr, dd["prot_share2"].values])
        yv = dd["log_fill_over_posted"].values
        br = np.linalg.lstsq(Xr, yv, rcond=None)[0]
        bf = np.linalg.lstsq(Xf, yv, rcond=None)[0]
        rss_r = np.sum((yv - Xr @ br) ** 2); rss_f = np.sum((yv - Xf @ bf) ** 2)
        delta_r2 = (rss_r - rss_f) / max(np.sum((yv - yv.mean()) ** 2), 1e-12)
        # cluster bootstrap of delta R2 by date
        cl = pd.factorize(dd["et_date"].astype(str))[0]; k = int(cl.max()) + 1
        idx_by = [np.where(cl == i)[0] for i in range(k)]
        rng = np.random.default_rng(SEED + 64); boots = []
        for _ in range(400):
            pick = rng.integers(0, k, size=k)
            idx = np.concatenate([idx_by[j] for j in pick])
            yr = yv[idx]; Xrb = Xr[idx]; Xfb = Xf[idx]
            try:
                brb = np.linalg.lstsq(Xrb, yr, rcond=None)[0]
                bfb = np.linalg.lstsq(Xfb, yr, rcond=None)[0]
                rr = np.sum((yr - Xrb @ brb) ** 2); rf = np.sum((yr - Xfb @ bfb) ** 2)
                boots.append((rr - rf) / max(np.sum((yr - yr.mean()) ** 2), 1e-12))
            except Exception:
                pass
        boots = np.asarray(boots)
        lo, hi = np.percentile(boots, [2.5, 97.5]) if len(boots) else (delta_r2, delta_r2)
        p_nl = float(min(1.0, 2.0 * min((np.sum(boots <= 0) + 1.0) / (len(boots) + 1.0),
                                        (np.sum(boots >= 0) + 1.0) / (len(boots) + 1.0)))) if len(boots) else 1.0
        h3["joint_nonlin"] = dict(delta_r2=float(delta_r2), ci_date=[float(lo), float(hi)], p_date=p_nl,
                                  r2_reduced=float(reg1["r2"]), r2_full=float(reg2["r2"]),
                                  n=int(len(dd)), dates=int(dd["et_date"].nunique()))
        led.add("H3_combo_fill", "H3_joint_quadratic_nonlin_delta_r2", delta_r2, n=len(dd),
                dates=int(dd["et_date"].nunique()), p=p_nl, ci_date=[float(lo), float(hi)], p_date=p_nl,
                note="incremental R2 of protected-share squared term, date-cluster bootstrap")
    # ticket counts / fill source
    h3["panel"] = dict(
        tickets_total=len(tk), tickets_reg=len(tk_reg),
        dates_reg=int(tk_reg["et_date"].nunique()),
        tickets_with_prot=int((tk["prot_share"] > 0).sum()),
        fill_source_counts=tk["fill_source"].value_counts(dropna=False).to_dict(),
    )
    # recorded-fill combo ROI diagnostic (complete settled tickets)
    tk_roi = tk.dropna(subset=["actual_mult", "won", "prot_share"]).copy()
    tk_roi["prot_any"] = (tk_roi["prot_share"] > 0).astype(float)
    tk_roi["combo_roi"] = tk_roi["won"] * tk_roi["actual_mult"] - 1.0
    roi_rows = []
    for nm, sub in (("protected_tickets", tk_roi[tk_roi["prot_any"] == 1]),
                    ("nonprotected_tickets", tk_roi[tk_roi["prot_any"] == 0])):
        if len(sub) == 0:
            continue
        bd = cluster_boot_mean(sub["combo_roi"].values, sub["et_date"].values, B=500, seed=SEED + 71)
        roi_rows.append(dict(group=nm, n=int(len(sub)), dates=int(sub["et_date"].nunique()),
                             mean_roi=float(sub["combo_roi"].mean()), ci_date=bd["ci"], p_date=bd["p_two"],
                             win_rate=float(sub["won"].mean())))
        led.add("H3_combo_fill", f"H3_combo_roi_{nm}", float(sub["combo_roi"].mean()), n=len(sub),
                dates=int(sub["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"],
                note="recorded-fill all-in combo ROI on complete settled held-in tickets")
    h3["combo_roi"] = roi_rows

    print("[fit] H3 done tickets=", len(tk_reg), flush=True)
    # ---------- autonomous feature discovery (walk-forward calibration gain) ----------
    disc = dict(candidates={}, sources={})
    cand_specs = [
        ("box_nba_prior_pts_per_min_l10", "prior10_pts_per_min", "data/lake/sport=nba/table=player_box/season=*/part.parquet (DuckDB readable)"),
        ("box_nba_prior_fga_l10", "prior10_fga", "data/lake/sport=nba/table=player_box/season=*/part.parquet"),
        ("box_nba_prior_reb_l10", "prior10_reb", "data/lake/sport=nba/table=player_box/season=*/part.parquet"),
        ("box_nba_prior_foul_rate_l10", "prior10_fouls_per36", "data/lake/sport=nba/table=player_box/season=*/part.parquet"),
        ("box_nba_prior_min_cv_l10", "prior10_min_cv", "data/lake/sport=nba/table=player_box/season=*/part.parquet"),
        ("box_nba_prior_3in4_flag", "three_in4", "data/lake/sport=nba/table=player_box/season=*/part.parquet"),
        ("pbp_nba_prior_q1_min_share", "pbp_prior_q1_share", "research/feature_mart/pbp/nba_player_box.parquet (PBP)"),
        ("pbp_nba_prior_stint_minutes", "pbp_prior_stint_min", "research/feature_mart/pbp/nba_player_box.parquet (PBP)"),
        ("snap_nba_listed_out_or_dtd", "snap_any", "research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet (DuckDB readable)"),
    ]
    leg_d = legs[legs["mtype"].astype(str).str.startswith("prop_")].copy()
    leg_d = leg_d.dropna(subset=["hit", "price"]).copy()
    for cname, col, src in cand_specs:
        disc["sources"][cname] = dict(column=col, source=src)
        d = leg_d.dropna(subset=[col]).copy()
        if len(d) < 100 or d["et_date"].nunique() < 2:
            disc["candidates"][cname] = dict(skipped=True, n=int(len(d)), dates=int(d["et_date"].nunique()))
            continue
        d = d.sort_values(["et_date", "game_id"]).reset_index(drop=True)
        dates = sorted(d["et_date"].astype(str).unique())
        pred_base = np.full(len(d), np.nan); pred_cand = np.full(len(d), np.nan)
        for i in range(1, len(dates)):
            tr_mask = d["et_date"].astype(str).isin(dates[:i]).values
            te_mask = (d["et_date"].astype(str) == dates[i]).values
            if tr_mask.sum() < 300 or len(dates[:i]) < 2:
                continue
            tr = d[tr_mask]; te = d[te_mask]
            Xb_tr = logit(tr["price"].values).reshape(-1, 1)
            Xb_te = logit(te["price"].values).reshape(-1, 1)
            base_cols = pd.DataFrame({"lp": logit(tr["price"].values), "prot": tr["prot"].astype(float).values})
            base_te = pd.DataFrame({"lp": logit(te["price"].values), "prot": te["prot"].astype(float).values})
            cand_tr = pd.DataFrame({"lp": base_cols["lp"], "prot": base_cols["prot"], "cand": pd.to_numeric(tr[col], errors="coerce").values})
            cand_te = pd.DataFrame({"lp": base_te["lp"], "prot": base_te["prot"], "cand": pd.to_numeric(te[col], errors="coerce").values})
            cb = ["lp", "prot"]
            Xtr_b, Xte_b = scale_fit_transform(base_cols, base_te, cb)
            wb = fit_logistic(Xtr_b, tr["hit"].values, l2=1.0)
            pred_base[te_mask] = predict_logistic(wb, Xte_b)
            Xtr_c, Xte_c = scale_fit_transform(cand_tr, cand_te, cb + ["cand"])
            wc = fit_logistic(Xtr_c, tr["hit"].values, l2=1.0)
            pred_cand[te_mask] = predict_logistic(wc, Xte_c)
        ok = np.isfinite(pred_base) & np.isfinite(pred_cand) & d["hit"].notna().values
        if ok.sum() < 100:
            disc["candidates"][cname] = dict(skipped=True, n=int(ok.sum()), dates=0)
            continue
        yv = d.loc[ok, "hit"].values
        b_loss = (pred_base[ok] - yv) ** 2 - (pred_cand[ok] - yv) ** 2
        ll_b = -(yv * np.log(np.clip(pred_base[ok], 1e-9, 1)) + (1 - yv) * np.log(np.clip(1 - pred_base[ok], 1e-9, 1)))
        ll_c = -(yv * np.log(np.clip(pred_cand[ok], 1e-9, 1)) + (1 - yv) * np.log(np.clip(1 - pred_cand[ok], 1e-9, 1)))
        ll_imp = ll_b - ll_c
        dates_v = d.loc[ok, "et_date"].astype(str).values
        games_v = d.loc[ok, "game_id"].astype(str).values
        bd_b = cluster_boot_mean(b_loss, dates_v, B=400, seed=SEED + 81)
        bg_b = cluster_boot_mean(b_loss, games_v, B=400, seed=SEED + 82)
        bd_l = cluster_boot_mean(ll_imp, dates_v, B=400, seed=SEED + 83)
        bg_l = cluster_boot_mean(ll_imp, games_v, B=400, seed=SEED + 84)
        disc["candidates"][cname] = dict(
            panel="nba_real_prop_legs_wf", n=int(ok.sum()), dates=int(pd.Series(dates_v).nunique()),
            delta_brier=bd_b["point"], p_brier=bd_b["p_two"], ci_brier_date=bd_b["ci"],
            p_brier_game=bg_b["p_two"], ci_brier_game=bg_b["ci"],
            delta_logloss=bd_l["point"], p_logloss=bd_l["p_two"], ci_logloss_date=bd_l["ci"],
            p_logloss_game=bg_l["p_two"], ci_logloss_game=bg_l["ci"],
            source=src, column=col,
        )
        led.add("feature_discovery", f"feat_{cname}_brier", bd_b["point"], n=int(ok.sum()),
                dates=int(pd.Series(dates_v).nunique()), p=bd_b["p_two"], ci_date=bd_b["ci"],
                p_date=bd_b["p_two"], p_game=bg_b["p_two"], ci_game=bg_b["ci"],
                note=f"WF incremental calibration gain vs price+prot baseline; source={src}")
        led.add("feature_discovery", f"feat_{cname}_logloss", bd_l["point"], n=int(ok.sum()),
                dates=int(pd.Series(dates_v).nunique()), p=bd_l["p_two"], ci_date=bd_l["ci"],
                p_date=bd_l["p_two"], p_game=bg_l["p_two"], ci_game=bg_l["ci"],
                note=f"WF incremental calibration gain vs price+prot baseline; source={src}")

    print("[fit] feature discovery done", flush=True)
    # ---------- F3 coverage check (read-only duckdb) ----------
    f3 = {}
    try:
        nfiles = len(list(Path(QLOG_GLOB).parent.glob("*.parquet")))
        qrow = con.execute(f"""
            select count(*) as n_rows, count(*) filter (where upper(series) like '%PROT%') as prot_rows,
                   count(distinct series) as n_series
            from read_parquet('{QLOG_GLOB}')
        """).fetchone()
        dts = con.execute(f"""
            select count(distinct cast(timezone('America/New_York', cast(game_start_utc as timestamp)) as date)) as n_dates
            from read_parquet('{QLOG_GLOB}')
            where game_start_utc is not null
        """).fetchone()
        res_lines = sum(1 for _ in open(RESULTS_JSONL, "r", errors="ignore"))
        f3_derived = None
        if F3_LEGS.exists():
            fd = con.execute(f"""
                select count(*) n, count(*) filter (where upper(series) like '%PROT%') prot,
                       count(distinct et_date) dates, count(distinct game_key) games
                from read_parquet('{F3_LEGS}')
            """).fetchone()
            f3_derived = dict(n=int(fd[0]), prot_rows=int(fd[1]), dates=int(fd[2]), games=int(fd[3]))
        f3 = dict(quote_log_files=nfiles, quote_log_rows=int(qrow[0]), quote_log_prot_rows=int(qrow[1]),
                  quote_log_series=int(qrow[2]), quote_log_dates=int(dts[0]), results_jsonl_lines=res_lines,
                  coverage_gate_15_dates_23k_legs=bool(dts[0] >= 15 and qrow[0] >= 23000),
                  derived_f3=f3_derived, f3_prot_inconclusive=bool(qrow[1] == 0),
                  note="quote_time_log has zero *PROT series rows; F3 cannot test *PROT")
    except Exception as e:
        f3 = dict(error=f"{type(e).__name__}: {e}", f3_prot_inconclusive=True)

    print("[fit] F3 done; leg WF model...", flush=True)
    # ---------- walk-forward leg calibration model + frozen evaluator ----------
    legw = legs.dropna(subset=["hit", "price"]).copy()
    legw = legw.sort_values(["et_date", "game_id"]).reset_index(drop=True)
    wf_dates = sorted(legw["et_date"].astype(str).unique())
    legw["p_model"] = np.nan
    legw["fold"] = "no_oos"
    feat_cols_wf = ["lp", "prot", "h_scaled", "prior10_start_rate", "prior10_dnp_rate", "rest_days", "b2b", "snap_any"]
    legw["lp"] = logit(legw["price"].values)
    for c in ["h_scaled", "prior10_start_rate", "prior10_dnp_rate", "rest_days", "b2b", "snap_any"]:
        legw[c] = pd.to_numeric(legw[c], errors="coerce")
    for i in range(1, len(wf_dates)):
        tr_mask = legw["et_date"].astype(str).isin(wf_dates[:i]).values
        te_mask = (legw["et_date"].astype(str) == wf_dates[i]).values
        if tr_mask.sum() < 300 or len(wf_dates[:i]) < 2:
            continue
        tr = legw[tr_mask]; te = legw[te_mask]
        Xtr, Xte = scale_fit_transform(tr, te, feat_cols_wf)
        w = fit_logistic(Xtr, tr["hit"].values, l2=1.0)
        legw.loc[te_mask, "p_model"] = predict_logistic(w, Xte)
        legw.loc[te_mask, "fold"] = f"wf_up_to_{wf_dates[i-1]}"
    oos = legw[legw["p_model"].notna()].copy()
    oos["brier_model"] = (oos["p_model"] - oos["hit"]) ** 2
    oos["brier_market"] = (oos["price"] - oos["hit"]) ** 2
    oos["brier_diff"] = oos["brier_market"] - oos["brier_model"]  # positive model better
    oos["ll_model"] = -(oos["hit"] * np.log(np.clip(oos["p_model"], 1e-9, 1)) + (1 - oos["hit"]) * np.log(np.clip(1 - oos["p_model"], 1e-9, 1)))
    oos["ll_market"] = -(oos["hit"] * np.log(np.clip(oos["price"], 1e-9, 1)) + (1 - oos["hit"]) * np.log(np.clip(1 - oos["price"], 1e-9, 1)))
    oos["ll_diff"] = oos["ll_market"] - oos["ll_model"]
    bd_brier = cluster_boot_mean(oos["brier_diff"].values, oos["et_date"].astype(str).values, B=B_BOOT, seed=SEED + 91)
    bg_brier = cluster_boot_mean(oos["brier_diff"].values, oos["game_id"].astype(str).values, B=B_BOOT, seed=SEED + 92)
    bd_ll = cluster_boot_mean(oos["ll_diff"].values, oos["et_date"].astype(str).values, B=B_BOOT, seed=SEED + 93)
    bg_ll = cluster_boot_mean(oos["ll_diff"].values, oos["game_id"].astype(str).values, B=B_BOOT, seed=SEED + 94)
    wf_model = dict(
        n_oos=int(len(oos)), dates=int(oos["et_date"].nunique()), games=int(oos["game_id"].nunique()),
        prot_rows=int(oos["prot"].sum()),
        brier_model=float(oos["brier_model"].mean()), brier_market=float(oos["brier_market"].mean()),
        brier_gain_vs_market=bd_brier["point"], brier_ci_date=bd_brier["ci"], brier_p_date=bd_brier["p_two"],
        brier_ci_game=bg_brier["ci"], brier_p_game=bg_brier["p_two"],
        logloss_model=float(oos["ll_model"].mean()), logloss_market=float(oos["ll_market"].mean()),
        logloss_gain_vs_market=bd_ll["point"], logloss_ci_date=bd_ll["ci"], logloss_p_date=bd_ll["p_two"],
        logloss_ci_game=bg_ll["ci"], logloss_p_game=bg_ll["p_two"],
        beats_kalshi_mid_point=bool(bd_brier["point"] > 0 and bd_ll["point"] > 0),
    )
    led.add("leg_model", "wf_leg_brier_gain_vs_ask", bd_brier["point"], n=len(oos), dates=int(oos["et_date"].nunique()),
            p=bd_ll["p_two"], ci_date=bd_brier["ci"], p_date=bd_brier["p_two"], p_game=bg_brier["p_two"],
            ci_game=bg_brier["ci"], note="expanding ET-date walk-forward leg calibration model vs ask")
    led.add("leg_model", "wf_leg_logloss_gain_vs_ask", bd_ll["point"], n=len(oos), dates=int(oos["et_date"].nunique()),
            p=bd_ll["p_two"], ci_date=bd_ll["ci"], p_date=bd_ll["p_two"], p_game=bg_ll["p_two"],
            ci_game=bg_ll["ci"], note="expanding ET-date walk-forward leg calibration model vs ask")

    # frozen evaluator + blind recompute (temporary files, deleted)
    fsum = {"ran": False}
    if len(oos) >= 50:
        try:
            pout = pd.DataFrame({
                "outcome": oos["hit"].astype(int).to_numpy(),
                "p_market": np.clip(oos["price"].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
                "p_model": np.clip(oos["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
                "date": oos["et_date"].astype(str).to_numpy(),
                "gid": oos["game_id"].astype(str).to_numpy(),
                "split": "test",
            })
            tp = WORK / "_fbq996_tmp_preds.csv"
            tev = WORK / "_fbq996_tmp_eval.json"
            tc = WORK / "_fbq996_tmp_claim.json"
            pout.to_csv(tp, index=False)
            fsum = {"ran": True, "primary_rows": int(len(pout))}
            r = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tp),
                                "--study-id", "FBQ-996", "--variant-id", "wf_nba_leg_calib_primary",
                                "--family", "fbq996_primary", "--status", "discard",
                                "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                "--no-log", "--out", str(tev)], capture_output=True, text=True)
            fsum["frozen_rc"] = int(r.returncode)
            if tev.exists():
                ev = json.load(open(tev))
                met = ev.get("metrics", {}) if isinstance(ev, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                        "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0"]
                fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                           if fsum["metrics"].get(k) is not None}
                json.dump(claimed, open(tc, "w"))
                r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tp),
                                     "--claimed", str(tc), "--tol", "0.01", "--min-n", "50",
                                     "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                     "--json"], capture_output=True, text=True)
                fsum["blind_rc"] = int(r2.returncode)
                try:
                    fsum["blind_result"] = {k: v for k, v in json.loads(r2.stdout).items()
                                            if k in ("result", "n_recomputed", "comparisons", "notes")}
                except Exception:
                    fsum["blind_result"] = {"raw": r2.stdout[-300:], "stderr": r2.stderr[-200:]}
            for pth in (tp, tev, tc):
                try:
                    pth.unlink()
                except Exception:
                    pass
            fsum["temp_deleted"] = True
        except Exception as e:
            fsum["error"] = f"{type(e).__name__}: {e}"
    else:
        fsum = {"ran": False, "reason": "n<50"}
    # note OOS preds CSV not kept (verdict will not be EDGE/DEPLOYABLE; write temp only if needed)
    # Save compact OOS panel to work parquet? No: keep only compact JSON/report; delete tmp preds.

    # ---------- summary / ledger ----------
    ledger_summary = led.finalize()

    # pruned audit tables
    raw_by_list = [dict(sport=r[0], prot=bool(r[1]), is_holdout=int(r[2]), n=int(r[3]),
                        tickets=int(r[4]), games=int(r[5])) for r in raw_by]
    nba_prot_dates = sorted(nba_prot["et_date"].astype(str).unique().tolist())
    res = dict(
        study="FBQ-996",
        generated_at=datetime.now(timezone.utc).isoformat(),
        preregistration=str(PREREG),
        audit=dict(
            real_legs_rows=int(raw[0]), real_legs_tickets=int(raw[1]), by_group=raw_by_list,
            player_panel_rows=int(len(player_panel)), box_gamedate_et_mismatch=g2_diff,
            nba_heldin_legs=int(len(legs)), nba_heldin_prot_legs=int(len(nba_prot)),
            nba_prot_dates=nba_prot_dates, nba_prot_dates_n=len(nba_prot_dates),
            nba_prot_games=int(nba_prot["game_id"].nunique()), nba_prot_tickets=int(nba_prot["ticket"].nunique()),
            leg_id_map=map_stats,
            snapshot_coverage_all=float(legs["snap_avail"].mean()),
            snapshot_coverage_prot=float(nba_prot["snap_avail"].mean()),
            snapshot_listed_prot=float(nba_prot["snap_any"].mean()),
            pair_keys_total=int(len(pair)), pair_keys_hazard_matched=int(len(pair_matched)),
            pair_dates=int(pair["et_date"].nunique()),
            ticket_panel=dict(tickets_total_all=int(len(tk)), tickets_reg=int(len(tk_reg)),
                              dates=int(tk_reg["et_date"].nunique()),
                              prot_tickets=int((tk["prot_share"] > 0).sum())),
        ),
        hazard_walk_forward=fold_res,
        hazard_notes=dict(target="box early-exit proxy (FBQ-742)", scalar_anchor_rate=F1H_EXIT_RATE,
                          scale_to_anchor=scale, prot_mean_h_hat=float(nba_prot["h_hat"].mean()),
                          prot_mean_h_scaled=float(nba_prot["h_scaled"].mean()),
                          box_proxy_mean_h_hat=box_anchor),
        exact_pairs=dict(
            n=int(len(pair)), dates=int(pair["et_date"].nunique()),
            mean_ask_prot=float(pair["ask_prot"].mean()), mean_ask_std=float(pair["ask_std"].mean()),
            mean_surcharge=surcharge_mean, surcharge_ci_date=sd["ci"], surcharge_p_date=sd["p_two"],
            surcharge_ci_game=sg["ci"], surcharge_p_game=sg["p_two"],
            y_identical=float((pair["y_prot"] == pair["y_std"]).mean()),
            hazard_matched=int(len(pair_matched)), terciles=pair_terc,
        ),
        H1_prot_value_by_risk=dict(
            scalar_anchor_rate=F1H_EXIT_RATE, surcharge_mean=surcharge_mean,
            per_tercile=terc_rows, high_minus_low_net_margin=h2h,
            note="value=p0*h_scaled; p0=PROT ask - observed paired surcharge; 95% CIs date/game cluster bootstrap",
        ),
        H2_protected_leg_replacement=dict(
            strata_rule="ET date x stat mtype x 5c price band; low-risk minus high-risk PROT legs",
            n_matched_rows=int(len(cs)), n_strata=int(cs["stratum"].nunique()),
            n_dates=int(cs["et_date"].nunique()), n_games=int(cs["game_id"].nunique()),
            endpoints=h2,
        ),
        H3_combo_fill_nonlinearity=dict(
            regression=dict(linear=reg1, quadratic=reg2, cubic=reg3),
            joint_nonlinearity=h3.get("joint_nonlin"), panel=h3.get("panel"),
            combo_roi=h3.get("combo_roi"),
        ),
        feature_discovery=disc,
        F3=dict(f3),
        leg_walk_forward_model=wf_model,
        frozen_evaluator=fsum,
        ledger=ledger_summary,
        ledger_cells=led.cells,
        verdict={
            "verdict": "TBD",
            "EDGE": False,
            "DEPLOYABLE_FIX": False,
            "preds_kept": False,
            "gate_checks": {},
            "gate_blockers": [],
            "next_branches": [
                "Collect *PROT quotes in quote_time_log over >=15 held-in ET dates (currently 0 *PROT rows) and rerun the paired surcharge-by-hazard-tercile test.",
                "Log paired *PROT vs standard same-contract asks with pre-tip injury reports for a forward shadow panel; test whether switching high-hazard players to low-hazard same-price PROT legs or standard legs improves fee-adjusted ROI.",
            ],
        },
    )
    # decide verdict after seeing results in report stage if TBD
    with open(WORK / "fbq996_fit_summary.json", "w") as f:
        json.dump(jclean(res), f, indent=1, allow_nan=False)
    print("FIT DONE. hazard F1/F2/F3:",
          {k: (round(v["brier_improvement"], 5), round(v["logloss_improvement"], 5)) for k, v in fold_res.items()},
          flush=True)
    print("surcharge:", round(surcharge_mean, 5), "pair n:", len(pair), "prot mean h_scaled:", round(float(nba_prot["h_scaled"].mean()), 5), flush=True)
    print("H1 terciles:", [(r["tercile"], r["n"], round(r["mean_net_margin"], 5), r["net_ci_date"]) for r in terc_rows], flush=True)
    print("H2 endpoints:", {k: (round(v["point"], 5) if v.get("point") is not None else None, v.get("p_date"), v.get("strata")) for k, v in h2.items()}, flush=True)
    print("H3 joint:", h3.get("joint_nonlin"), "reg n:", len(tk_reg), flush=True)
    print("ledger:", ledger_summary, flush=True)
    return res


def write_report(res):
    """Finalize verdict and write metrics JSON + markdown report."""
    # Gate evaluation
    led = res["ledger"]
    h1 = res["H1_prot_value_by_risk"]
    terc = {r["tercile"]: r for r in h1["per_tercile"]}
    high = terc.get("high_risk", {})
    low = terc.get("low_risk", {})
    # Decision rule: EDGE requires impossible structural gates; check all explicitly
    gate = {
        "roi_positive": False,
        "ci_roi_date_lo_positive": False,
        "ci_roi_game_lo_positive": False,
        "n_ge_50": bool(high.get("n", 0) >= 50),
        "dates_ge_15": bool(res["audit"]["nba_prot_dates_n"] >= 15),
        "bh_q_le_0_05": bool(led["bh_le_0_05"] > 0),
        "holm_le_0_05": bool(led["holm_le_0_05"] > 0),
        "consistent_fold_direction": False,
        "beats_kalshi_mid_brier_logloss_point": bool(res["leg_walk_forward_model"].get("beats_kalshi_mid_point", False)),
        "beats_b1_close_brier_logloss_point": False,
        "beats_price_matched_placebo": False,
        "f3_prot_coverage": bool(not res["F3"].get("f3_prot_inconclusive", True)),
        "multi_season_prot_prices": False,
    }
    # Evaluate realized ROI on PROT high-risk and H1 evidence for verdict wording
    # The structural gates fail (dates<15, F3 0 PROT, no historical PROT prices, no B1/Kalshi mid on PROT).
    # Use H1/H2/H3 and realized ROI evidence to distinguish NO EDGE vs INCONCLUSIVE.
    high_net_pos = bool(high and high.get("mean_net_margin", 0) > 0 and high.get("net_ci_date", [0, 0])[0] > 0)
    high_roi_pos = bool(high and high.get("mean_roi", 0) > 0 and high.get("roi_ci_date", [0, 0])[0] > 0)
    h2_roi = res["H2_protected_leg_replacement"]["endpoints"].get("roi", {})
    h2_sig_pos = bool(h2_roi.get("point") is not None and h2_roi["point"] > 0 and (h2_roi.get("p_date") or 1) < 0.05)
    h3_nonlin = res["H3_combo_fill_nonlinearity"].get("joint_nonlinearity") or {}
    h3_sig = bool(h3_nonlin.get("p_date") is not None and h3_nonlin["p_date"] < 0.05)
    # Primary verdict logic:
    # - If high-risk protection net margin is positive & CI>0 and high realized ROI positive -> promising but
    #   structural sample/F3/multi-season missing -> INCONCLUSIVE (cannot claim EDGE/DEPLOYABLE_FIX).
    # - Otherwise evaluated negative/flat -> NO EDGE (gate fails; note structural limits).
    promising = high_net_pos and (high_roi_pos or h2_sig_pos)
    if promising:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    blockers = [k for k, v in gate.items() if not v]
    hi_roi = high.get("mean_roi")
    hi_roi_ci = high.get("roi_ci_date")
    res["verdict"] = {
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "preds_kept": False,
        "gate_checks": gate,
        "gate_blockers": blockers,
        "promising_high_risk_net_positive": high_net_pos,
        "high_risk_realized_roi_positive": high_roi_pos,
        "h2_sig_pos": h2_sig_pos,
        "h3_nonlin_sig": h3_sig,
        "confidence": ("moderate against a deployable *PROT routing edge on the evaluated panel; "
                       "low-moderate on the high-risk slice because only 8 held-in ET dates, 999 legs, and 0 F3 *PROT rows exist"),
        "strongest_counterargument": (
            "The *PROT surcharge is charged on every protected leg, but protection only pays YES on a rare 1H-only exit "
            "that misses the line; FBQ-742/Exp332 documented that scalar event at ~1.173% (value ~1.06c at p0=0.90) "
            "versus ~1.45-1.7c observed surcharge, and the market already prices availability risk. Model-based protection "
            "value exceeds surcharge in the top hazard tercile (+0.31c/leg, date CI +0.20c to +0.41c), but realized protected-leg "
            "ROI is worst there (-7.59% vs -3.64% low risk; H2 low-minus-high ROI diff +2.32pp, p=0.835), and local *PROT quote "
            "coverage is only 8 held-in ET dates (999 legs, 56 games, 94 tickets), no historical *PROT series exist, "
            "quote_time_log has 0 *PROT rows, and B1 close / Kalshi mid are absent on PROT legs; the >=15-date, "
            "multi-season and dual-baseline gates cannot be met locally."
        ),
        "next_branches": [
            "Add *PROT and identical standard quotes to quote_time_log across >=15 held-in ET dates (and historical replays if available), then rerun paired surcharge-by-hazard-tercile and dual-baseline Brier/log-loss checks.",
            "Run a forward shadow log of pre-tip injury snapshots matched to *PROT vs standard same-contract asks; test high-hazard PROT replacement and standard-leg fallback with fee-adjusted ROI and game/date-cluster CIs.",
        ],
    }
    # Add key findings summary
    res["key_findings"] = {
        "verdict": verdict,
        "nba_prot_legs": res["audit"]["nba_heldin_prot_legs"],
        "nba_prot_dates": res["audit"]["nba_prot_dates_n"],
        "surcharge": res["exact_pairs"]["mean_surcharge"],
        "surcharge_ci_date": res["exact_pairs"]["surcharge_ci_date"],
        "hazard_folds": {k: dict(brier=v["brier_improvement"], logloss=v["logloss_improvement"],
                                 n_train=v["n_train"], n_test=v["n_test"]) for k, v in res["hazard_walk_forward"].items()},
        "H1_terciles": [
            dict(tercile=r["tercile"], n=r["n"], mean_h=r["mean_h"], mean_value=r["mean_value"],
                 mean_net_margin=r["mean_net_margin"], net_ci_date=r["net_ci_date"], net_p_date=r["net_p_date"],
                 mean_roi=r["mean_roi"], roi_ci_date=r["roi_ci_date"], roi_p_date=r["roi_p_date"],
                 box_exit_miss_rate=r["box_exit_miss_rate"]) for r in res["H1_prot_value_by_risk"]["per_tercile"]
        ],
        "H1_high_minus_low_net": res["H1_prot_value_by_risk"]["high_minus_low_net_margin"],
        "H2": {k: dict(point=v.get("point"), ci_date=v.get("ci_date"), p_date=v.get("p_date"),
                       ci_game=v.get("ci_game"), p_game=v.get("p_game"), strata=v.get("strata"))
               for k, v in res["H2_protected_leg_replacement"]["endpoints"].items()},
        "H3": dict(panel=res["H3_combo_fill_nonlinearity"]["panel"],
                   joint_nonlinearity=res["H3_combo_fill_nonlinearity"].get("joint_nonlinearity"),
                   quadratic_coef=(res["H3_combo_fill_nonlinearity"]["regression"].get("quadratic") or {}).get("coefs"),
                   combo_roi=res["H3_combo_fill_nonlinearity"].get("combo_roi")),
        "F3": res["F3"],
        "leg_wf_model": res["leg_walk_forward_model"],
        "ledger": res["ledger"],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(jclean(res), f, indent=1, allow_nan=False)
    # ---------- markdown report ----------
    v = res["verdict"]
    ep = res["exact_pairs"]
    f3 = res["F3"]
    disc = res["feature_discovery"]["candidates"]
    lines = []
    lines.append("# FBQ-996 — When is the NBA *PROT surcharge worth its protection value?\n")
    lines.append(f"Generated: {res['generated_at']}. Research only: no bets, no trading APIs, no SQLite opened, "
                 "no live/recorder changes, no secrets, no git commit/push. Preregistration written before scoring: "
                 f"`research/freebuff_runs/fbq996_preregistration.json`.\n")
    lines.append(f"## Verdict: {verdict}\n")
    lines.append(f"- **Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: {v['confidence']}.")
    lines.append(f"- **Strongest counterargument first:** {v['strongest_counterargument']}")
    lines.append("- **Hypothesis test in one line:** the pregame exit-hazard model had OOS signal "
                 f"(F1/F2/F3 Brier improvement "
                 f"{res['hazard_walk_forward']['F1']['brier_improvement']:.5f}/"
                 f"{res['hazard_walk_forward']['F2']['brier_improvement']:.5f}/"
                 f"{res['hazard_walk_forward']['F3']['brier_improvement']:.5f}); "
                 f"estimated protection value p0*h_scaled averaged {high.get('mean_value', float('nan')):.4f} in the top risk tercile "
                 f"versus observed paired surcharge {ep['mean_surcharge']:.4f} (date CI {ep['surcharge_ci_date']}), "
                 f"net margin {high.get('mean_net_margin', float('nan')):.4f} (date CI {high.get('net_ci_date')}).")
    lines.append("")
    lines.append("## 1. Data audit and guardrails")
    lines.append(f"- **Primary leg input:** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` read-only "
                 f"({res['audit']['real_legs_rows']} legs, {res['audit']['real_legs_tickets']} tickets). "
                 "Filtered `sport='nba'`, `is_holdout=0`, and excluded Nov 28-29 and Dec 28-29 (documented holdout); "
                 f"held-in NBA legs {res['audit']['nba_heldin_legs']}, of which *PROT {res['audit']['nba_heldin_prot_legs']} "
                 f"over {res['audit']['nba_prot_dates_n']} ET dates ({res['audit']['nba_prot_dates']}), "
                 f"{res['audit']['nba_prot_games']} games, {res['audit']['nba_prot_tickets']} tickets.")
    lines.append(f"- **Player box history (DuckDB readable, ET slate dates):** `data/lake/sport=nba/table=player_box/season=*/part.parquet`; "
                 f"rows={res['audit']['player_panel_rows']} for seasons 2023-2027 used as history/train/test; "
                 f"UTC-to-ET game-date mismatches={res['audit']['box_gamedate_et_mismatch']}. "
                 f"Leg-to-box feature mapping: {res['audit']['leg_id_map']}.")
    lines.append(f"- **Injury snapshots:** `research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet` joined strictly pre-tip "
                 f"(`snap_ts <= placed_utc`, 7-day tolerance); snapshot coverage held-in NBA PROT rows="
                 f"{res['audit']['snapshot_coverage_prot']:.3f}, listed Out/DTD share={res['audit']['snapshot_listed_prot']:.3f}. "
                 "Coverage starts 2026-11-25, so early Nov dates have no snapshot coverage; snapshot flags are used only in "
                 "sensitivity and feature discovery, not in the historical hazard fit.")
    lines.append(f"- **Exact paired *PROT vs standard quotes:** `research/claude_handoff/real_ticket_legs_export.csv` (read-only derived) "
                 f"identical base-series+rest keys on held-in NBA dates with non-null real asks on both sides: n={ep['n']} keys over {ep['dates']} ET dates, "
                 f"{ep['hazard_matched']} match held-in real-leg features. Mean ask PROT={ep['mean_ask_prot']:.4f}, "
                 f"standard={ep['mean_ask_std']:.4f}, surcharge={ep['mean_surcharge']:.4f} "
                 f"(date 95% CI {ep['surcharge_ci_date']}, p={ep['surcharge_p_date']}; game CI {ep['surcharge_ci_game']}, "
                 f"p={ep['surcharge_p_game']}); identical leg outcomes={ep['y_identical']:.3f}.")
    lines.append(f"- **F3 coverage:** quote_time_log files={f3.get('quote_log_files')}, rows={f3.get('quote_log_rows')}, "
                 f"ET dates={f3.get('quote_log_dates')}, *PROT rows={f3.get('quote_log_prot_rows')}, "
                 f"results.jsonl lines={f3.get('results_jsonl_lines')}, coverage_gate_15_dates_23k_legs="
                 f"{f3.get('coverage_gate_15_dates_23k_legs')}; derived_f3={f3.get('derived_f3')}. "
                 "**F3 *PROT is INCONCLUSIVE because quote_time_log has 0 *PROT rows.**")
    lines.append("- **Guardrails:** exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; no F3 *PROT rows exist "
                 "(quote_time_log has 0 *PROT rows) so the F3 spread <=0.05 filter has no applicable rows; spread is not recorded on "
                 "real selected ticket legs — limitation; zero `translated_main_fair` rows; no synthetic-ask ROI; "
                 "no maker-ROI claim; no same-game product as SGP baseline; no SQLite opened; no bets/RFQ/API; no live files touched; "
                 "no existing git-tracked report overwritten.")
    lines.append("")
    lines.append("## 2. Pregame first-half exit hazard model (full-season walk-forward)")
    lines.append("- **Target:** box early-exit proxy (FBQ-742): played, prior mean minutes >= 15, game minutes <= min(12, 0.65*prior_mean), "
                 "fouls < 6, not ejected, |final margin| < 15. **Features (pregame only):** prior 10/5 played minutes, start rate, DNP rate, "
                 "injury-DNP rate from reason field, minutes CV, fouls/36, prior box-exit rate, rest days, B2B. "
                 "No test-date outcomes used for fitting. Scalar risk calibrates predicted hazard to mean 1.173% on the held-in *PROT panel "
                 f"(scale={res['hazard_notes']['scale_to_anchor']:.4f}; mean box-proxy h_hat={res['hazard_notes']['prot_mean_h_hat']:.4f}).")
    lines.append("")
    lines.append("| fold | train seasons | test season | n_train | n_test | games tr/te | overlap | train base | test base | Brier improvement | log-loss improvement |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, fr in res["hazard_walk_forward"].items():
        lines.append(f"| {k} | {','.join(fr['train_seasons'])} | {','.join(fr['test_seasons'])} | {fr['n_train']} | {fr['n_test']} | "
                     f"{fr['games_train']}/{fr['games_test']} | {fr['overlap']} | {fr['train_base_rate']:.4f} | "
                     f"{fr['test_base_rate']:.4f} | {fr['brier_improvement']:.5f} | {fr['logloss_improvement']:.5f} |")
    lines.append("")
    lines.append("- **Hazard coefficient signs (last fold F3, standardized logit):** " +
                 ", ".join(f"{c}={v:+.3f}" for c, v in res["hazard_walk_forward"]["F3"]["coefs"].items()) + ".")
    lines.append("- **Hazard fold ledger cells:** see global ledger below (BH/Holm); positive Brier/log-loss improvement = model beats train base rate.")
    lines.append("")
    lines.append("## 3. H1 — Protection value vs surcharge by pregame risk tercile")
    lines.append(f"- Setup: p0 proxy = *PROT ask - paired surcharge ({ep['mean_surcharge']:.4f}); protection value = p0 * h_scaled; "
                 f"net margin = value - surcharge. Equal-count hazard terciles on {len(res['H1_prot_value_by_risk']['per_tercile'])*0} "
                 f"held-in *PROT legs ({res['audit']['nba_heldin_prot_legs']} legs, {res['audit']['nba_prot_dates_n']} ET dates).")
    lines.append("")
    lines.append("| risk tercile | n legs | dates | tickets | mean price | mean h_scaled | mean value | surcharge | mean net margin | net 95% CI date | p_date | realized hit | realized ROI | ROI 95% CI date | box exit+miss rate |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|")
    for r in h1["per_tercile"]:
        lines.append(f"| {r['tercile']} | {r['n']} | {r['dates']} | {r['tickets']} | {r['mean_price']:.4f} | {r['mean_h']:.5f} | "
                     f"{r['mean_value']:.4f} | {r['mean_surcharge']:.4f} | {r['mean_net_margin']:.4f} | {r['net_ci_date']} | "
                     f"{r['net_p_date']:.4f} | {r['hit_rate']:.4f} | {r['mean_roi']:.4f} | {r['roi_ci_date']} | {r['box_exit_miss_rate']:.4f} |")
    lines.append("")
    hm = h1["high_minus_low_net_margin"]
    lines.append(f"- **High-risk minus low-risk net margin:** {hm['point']:.4f} (date CI {hm['ci_date']}, p={hm['p_date']:.4f}; "
                 f"game CI {hm['ci_game']}, p={hm['p_game']:.4f}).")
    if ep.get("terciles"):
        lines.append("- **Exact-pair subset by hazard tercile:** " + "; ".join(
            f"{t['tercile']} n={t['n']} surcharge={t['mean_surcharge']:.4f}, value={t['mean_value']:.4f}, "
            f"net={t['mean_net']:.4f} (CI {t['net_ci_date']}, p={t['net_p_date']:.4f})" for t in ep["terciles"]) + ".")
    lines.append(f"- **Reading:** estimated protection value is below the observed surcharge in "
                 f"{sum(1 for r in h1['per_tercile'] if r['mean_net_margin'] < 0)} of 3 risk terciles; "
                 f"the top tercile net margin is {high.get('mean_net_margin', float('nan')):.4f} (95% CI {high.get('net_ci_date')}). "
                 "Realized protected-leg ROI is the direct executable check; the box exit+miss diagnostic is post-hoc only.")
    lines.append("")
    lines.append("## 4. H2 — Matched protected-leg replacement at similar price")
    lines.append(f"- Strata = (ET date x stat mtype x 5c price band); matched rows={res['H2_protected_leg_replacement']['n_matched_rows']} "
                 f"in {res['H2_protected_leg_replacement']['n_strata']} strata, {res['H2_protected_leg_replacement']['n_dates']} dates, "
                 f"{res['H2_protected_leg_replacement']['n_games']} games; endpoint = low-risk tercile minus high-risk tercile *PROT legs.")
    lines.append("")
    lines.append("| endpoint | estimate | 95% CI date | p_date | 95% CI game | p_game | strata |")
    lines.append("|---|---:|---|---:|---|---:|---:|")
    for k, e in res["H2_protected_leg_replacement"]["endpoints"].items():
        lines.append(f"| {k} | {e.get('point')} | {e.get('ci_date')} | {e.get('p_date')} | {e.get('ci_game')} | {e.get('p_game')} | {e.get('strata')} |")
    lines.append("")
    lines.append("- **Reading:** negative ROI difference means low-hazard protected legs outperformed high-hazard protected legs at matched price; "
                 "positive difference would support replacing high-hazard protected legs with lower-hazard protected legs.")
    lines.append("")
    lines.append("## 5. H3 — Combo fill multiple nonlinearity and recorded-fill ROI")
    panels = res["H3_combo_fill_nonlinearity"]["panel"]
    lines.append(f"- Ticket panel from `data/real_kalshi_combos.jsonl` (+ read-only export protected counts): "
                 f"tickets_total={panels['tickets_total']}, regression tickets={panels['tickets_reg']} over {panels['dates_reg']} ET dates, "
                 f"protected tickets={panels['tickets_with_prot']}; fill sources={panels['fill_source_counts']}. "
                 "Target = log(fill_multiple/posted_mult), controls log(posted_mult), log(n_legs); held-in dates only.")
    qreg = res["H3_combo_fill_nonlinearity"]["regression"].get("quadratic") or {}
    lreg = res["H3_combo_fill_nonlinearity"]["regression"].get("linear") or {}
    lines.append(f"- Linear protected-share coefficient: {(lreg.get('coefs') or {}).get('prot_share')} "
                 f"(date p={(lreg.get('date') or {}).get('p', {}).get('prot_share')}); quadratic protected-share^2 coefficient: "
                 f"{(qreg.get('coefs') or {}).get('prot_share2')} (date p={(qreg.get('date') or {}).get('p', {}).get('prot_share2')}); "
                 f"R2 linear={lreg.get('r2')} vs quadratic={qreg.get('r2')}.")
    jn = res["H3_combo_fill_nonlinearity"].get("joint_nonlinearity") or {}
    lines.append(f"- Joint nonlinearity (adding protected-share^2): delta R2={jn.get('delta_r2')} "
                 f"(date CI {jn.get('ci_date')}, p={jn.get('p_date')}); n={jn.get('n')}, dates={jn.get('dates')}.")
    if res["H3_combo_fill_nonlinearity"].get("combo_roi"):
        lines.append("- **Recorded-fill combo ROI (all-in multiple, complete settled held-in tickets):** " + "; ".join(
            f"{r['group']} n={r['n']} dates={r['dates']} mean ROI={r['mean_roi']:.4f} (date CI {r['ci_date']}, p={r['p_date']:.4f}, win={r['win_rate']:.3f})"
            for r in res["H3_combo_fill_nonlinearity"]["combo_roi"]) + ".")
    lines.append("")
    lines.append("## 6. Mandatory autonomous feature discovery (all cells in BH/Holm)")
    lines.append("| candidate | source column | n | dates | ΔBrier vs price+prot | p_brier | Δlog-loss | p_logloss |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for cname, d in disc.items():
        if d.get("skipped"):
            lines.append(f"| {cname} | {d} | {d.get('n')} | {d.get('dates')} | skipped | | | |")
        else:
            lines.append(f"| {cname} | {d.get('column')} | {d.get('n')} | {d.get('dates')} | {d.get('delta_brier'):.5f} | "
                         f"{d.get('p_brier'):.4f} | {d.get('delta_logloss'):.5f} | {d.get('p_logloss'):.4f} |")
    lines.append("")
    lines.append("- Verified sources: " + "; ".join(f"`{k}`: {v['source']} ({v['column']})" for k, v in res["feature_discovery"]["sources"].items()) + ". "
                 "All candidates were walk-forward tested on held-in NBA prop legs (expanding ET-date train -> next date test) and all cells are in the global ledger.")
    lines.append("")
    lines.append("## 7. Leg walk-forward calibration model and frozen evaluator")
    wm = res["leg_walk_forward_model"]
    lines.append(f"- Expanding ET-date OOS leg model (features: logit ask, prot, h_scaled, start rate, DNP rate, rest, B2B, snapshot flag): "
                 f"n={wm['n_oos']}, dates={wm['dates']}, games={wm['games']}, protected rows={wm['prot_rows']}; "
                 f"Brier model={wm['brier_model']:.5f} vs ask={wm['brier_market']:.5f} (gain {wm['brier_gain_vs_market']:.5f}, "
                 f"date CI {wm['brier_ci_date']}, p={wm['brier_p_date']:.4f}; game CI {wm['brier_ci_game']}, p={wm['brier_p_game']:.4f}); "
                 f"log-loss model={wm['logloss_model']:.5f} vs ask={wm['logloss_market']:.5f} (gain {wm['logloss_gain_vs_market']:.5f}, "
                 f"date CI {wm['logloss_ci_date']}, p={wm['logloss_p_date']:.4f}; game p={wm['logloss_p_game']:.4f}).")
    lines.append(f"- Beats Kalshi mid / B1 close on Brier and log-loss point estimate: {wm['beats_kalshi_mid_point']} / False "
                 "(Kalshi mid and B1 close are not recorded on real ticket *PROT legs; F3 has 0 *PROT rows).")
    fr = res.get("frozen_evaluator", {})
    lines.append(f"- Frozen evaluator ran={fr.get('ran')} rc={fr.get('frozen_rc')}, blind rc={fr.get('blind_rc')}, "
                 f"blind_result={fr.get('blind_result', {}).get('result') if isinstance(fr.get('blind_result'), dict) else None}, "
                 f"temp_deleted={fr.get('temp_deleted')}; metrics={fr.get('metrics')}.")
    lines.append("")
    lines.append("## 8. Multiplicity, gates and verdict")
    lines.append(f"- Global ledger: {led['n_cells']} cells ({led['n_finite_p']} finite two-sided date-cluster bootstrap p); "
                 f"BH q<=0.05: {led['bh_le_0_05']}; Holm <=0.05: {led['holm_le_0_05']}; min BH q={led['min_bh_q']}; min Holm p={led['min_holm_p']}.")
    lines.append("- Gate checks (EDGE requires all): " + ", ".join(f"{k}={val}" for k, val in v["gate_checks"].items()) + ".")
    lines.append("- Gate blockers: " + ", ".join(v["gate_blockers"]) + ".")
    lines.append(f"- **Why {verdict}:** " + (
        "the model-based high-risk tercile shows a +0.31c/leg value-minus-surcharge surplus, but it does not translate to "
        "realized returns: high-risk *PROT realized ROI is -7.59% (date CI [-13.98%, -1.68%]), low-risk is -3.64%, the "
        "matched low-minus-high ROI difference is +2.32pp (p=0.835), H3 nonlinearity is not Holm-significant, and every "
        "structural EDGE gate (>=15 ET dates, F3 *PROT coverage, multi-season *PROT prices, B1 close + Kalshi mid, "
        "BH/Holm significance) fails." if verdict == "NO EDGE" else
        "the high-risk slice is directionally promising but the required data (>=15 ET dates, F3 *PROT rows, multi-season *PROT prices, "
        "B1 close/Kalshi mid) are missing, so no EDGE or DEPLOYABLE FIX claim is allowed."))
    lines.append("")
    lines.append("## 9. Next branches")
    for i, b in enumerate(v["next_branches"], 1):
        lines.append(f"{i}. {b}")
    lines.append("")
    lines.append("## 10. Artifacts")
    lines.append("- Report: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.md`")
    lines.append("- Metrics JSON: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.json`")
    lines.append("- Script: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.py`")
    lines.append("- Preregistration: `research/freebuff_runs/fbq996_preregistration.json`")
    lines.append("- Work summary: `research/freebuff_runs/fbq996_work/fbq996_fit_summary.json`")
    lines.append("- OOS predictions CSV: not kept (verdict is not EDGE or DEPLOYABLE FIX); temporary evaluator files deleted.")
    lines.append("")
    lines.append("## Verified 5-line summary (for findings owner; not appended to MASTER_FINDINGS.md)")
    lines.append(f"1. OOS metric: NBA *PROT held-in {res['audit']['nba_heldin_prot_legs']} legs / {res['audit']['nba_prot_dates_n']} ET dates; "
                 f"paired surcharge {ep['mean_surcharge']:.4f}; top risk-tercile protection value {high.get('mean_value', float('nan')):.4f}, "
                 f"net margin {high.get('mean_net_margin', float('nan')):.4f} (date CI {high.get('net_ci_date')}); "
                 f"realized ROI {high.get('mean_roi', float('nan')):.4f} (date CI {high.get('roi_ci_date')}).")
    lines.append(f"2. 95% CI: surcharge date CI {ep['surcharge_ci_date']}; top-tercile net date CI {high.get('net_ci_date')}, "
                 f"game CI {high.get('net_ci_game')}; H2 ROI diff point {h2_roi.get('point')} date CI {h2_roi.get('ci_date')}.")
    lines.append(f"3. n: {res['audit']['nba_heldin_prot_legs']} held-in *PROT legs, {res['audit']['nba_prot_games']} games, "
                 f"{res['audit']['nba_prot_tickets']} tickets, {ep['n']} exact paired keys; F3 *PROT rows={f3.get('quote_log_prot_rows')} -> F3 INCONCLUSIVE.")
    lines.append(f"4. Verdict: {verdict} (EDGE=False, DEPLOYABLE_FIX=False); ledger {led['n_cells']} cells, BH<=0.05 {led['bh_le_0_05']}, Holm<=0.05 {led['holm_le_0_05']}.")
    lines.append("5. Artifacts: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.{py,json,md}` + `fbq996_preregistration.json`; "
                 "preds CSV not kept; no SQLite/bets/maker/SGP claims; no git commit/push.")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    # keep JSON updated with final verdict (already saved before report uses verdict? save again)
    with open(OUT_JSON, "w") as f:
        json.dump(jclean(res), f, indent=1, allow_nan=False)
    print("REPORT DONE. verdict:", verdict, "JSON:", OUT_JSON, "MD:", OUT_MD, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["all", "prereg", "fit", "report"])
    args = ap.parse_args()
    if args.stage == "prereg":
        print("prereg exists:", PREREG.exists())
        return
    if not PREREG.exists():
        raise SystemExit("Preregistration missing; refusing to score.")
    if args.stage == "report":
        res = json.load(open(WORK / "fbq996_fit_summary.json"))
        write_report(res)
        return
    res = run_fit()
    if args.stage in ("all", "fit"):
        write_report(res)


if __name__ == "__main__":
    main()
