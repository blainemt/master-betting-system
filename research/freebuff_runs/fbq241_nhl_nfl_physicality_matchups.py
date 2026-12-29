#!/usr/bin/env python3
"""FBQ-241: Player physicality matchups (NHL & NFL).

Hypothesis: physicality mismatches drive mispriced tail outcomes in contact sports.
NHL: heavy-checking / high-hits forecheck teams facing smaller, high-skill or tired
B2B rosters suppress opponent SOG/points and boost own physical forwards' SOG/scoring.
NFL: OL-vs-DL trench physicality (rush YPC proxies) and WR/TE-vs-CB size/physicality
mismatches (prior YPR/aDOT proxies vs opponent coverage allowed) shift RB rushing and
WR/TE receiving alt-rung hit rates beyond closing market pricing.

Read-only sources only.  No SQLite is opened by this script.  Historical prices are
book proxies; Dec 2026 real Kalshi asks are a secondary zero-refit check.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

OUT = Path(__file__).resolve().parent
WORK = OUT / "fbq241_work"
EVAL_DIR = WORK / "eval"
WORK.mkdir(exist_ok=True)
EVAL_DIR.mkdir(exist_ok=True)

NHL_FILE = OUT / "fs_nhl_contracts_features.parquet"
NFL_FILE = OUT / "fs_nfl_contracts_features.parquet"
NFL_DS = OUT / "fs_nfl_dataset.parquet"
FORWARD = OUT / "fs_parlay_forward_legs.parquet"
REPORT = OUT / "fbq241_nhl_nfl_physicality_matchups.md"
JSON_OUT = OUT / "fbq241_nhl_nfl_physicality_matchups.json"
PREDS_OUT = OUT / "fbq241_nhl_nfl_physicality_matchups_preds.csv"

STUDY_ID = "FBQ-241"
B = 1000
SEED = 2412026
EXCLUDE_PREFIX = ("2026-11-28", "2026-11-29")
EDGE_THRESH = 0.02
LAM = 0.002
NHL_SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
NFL_SEASONS = [2023, 2024, 2025]


# --------------------------------------------------------------------------- helpers
def fee_exact(a, rate):
    a = np.asarray(a, float)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-9) / 100.0


def logloss_per_row(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


class ClusterBoot:
    def __init__(self, clusters, seed=SEED, B=B):
        codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
        self.codes = codes
        self.C = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=B).astype(float)

    def _stats(self, sums, den):
        den_s = self.W @ den
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(den_s > 0, (self.W @ sums) / den_s, np.nan)
        return st[np.isfinite(st)]

    def mean_ci(self, vals, direction):
        vals = np.asarray(vals, float)
        sums = np.bincount(self.codes, weights=vals, minlength=self.C)
        cnts = np.bincount(self.codes, minlength=self.C).astype(float)
        st = self._stats(sums, cnts)
        return _ci_from_stats(st, direction)

    def ratio_ci(self, num, den, direction):
        num = np.asarray(num, float)
        den = np.asarray(den, float)
        sn = np.bincount(self.codes, weights=num, minlength=self.C)
        sd = np.bincount(self.codes, weights=den, minlength=self.C)
        st = self._stats(sn, sd)
        return _ci_from_stats(st, direction)


def _ci_from_stats(st, direction):
    if len(st) == 0:
        return {"ci": [None, None], "p": None}
    lo, hi = np.quantile(st, [0.025, 0.975])
    if direction == ">0":
        p = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    else:
        p = (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": [float(lo), float(hi)], "p": float(p)}


def boot_gid_date(vals, gid, date, direction, seed=SEED):
    bg = ClusterBoot(gid, seed=seed, B=B)
    bd = ClusterBoot(date, seed=seed + 17, B=B)
    rg = bg.mean_ci(vals, direction)
    rd = bd.mean_ci(vals, direction)
    ps = [x for x in (rg["p"], rd["p"]) if x is not None]
    return {"game_ci": rg["ci"], "date_ci": rd["ci"],
            "p_game": rg["p"], "p_date": rd["p"],
            "p_value": max(ps) if ps else None}


def boot_ratio_gid_date(num, den, gid, date, direction, seed=SEED):
    bg = ClusterBoot(gid, seed=seed, B=B)
    bd = ClusterBoot(date, seed=seed + 17, B=B)
    rg = bg.ratio_ci(num, den, direction)
    rd = bd.ratio_ci(num, den, direction)
    ps = [x for x in (rg["p"], rd["p"]) if x is not None]
    return {"game_ci": rg["ci"], "date_ci": rd["ci"],
            "p_game": rg["p"], "p_date": rd["p"],
            "p_value": max(ps) if ps else None}


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals], float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    if m == 0:
        return [None] * len(p), [None] * len(p)
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx])]
    ps = p[order]
    qs = np.minimum.accumulate((ps * m / np.arange(1, m + 1))[::-1])[::-1]
    qs = np.minimum(qs, 1.0)
    hs = np.maximum.accumulate(np.minimum(1.0, ps * (m - np.arange(m))))
    q[order] = qs
    h[order] = hs
    return [None if not np.isfinite(v) else float(v) for v in q], \
           [None if not np.isfinite(v) else float(v) for v in h]


def fit_offset_logit_l2(X, y, offset, lam=LAM):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    n, k = X.shape

    def obj(beta):
        z = np.clip(X @ beta + off, -30, 30)
        p = expit(z)
        ll = -np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12))
        pen = 0.5 * lam * float(np.sum(beta[1:] ** 2)) if k > 1 else 0.0
        return ll + pen

    def grad(beta):
        z = np.clip(X @ beta + off, -30, 30)
        p = expit(z)
        g = X.T @ (p - y) / n
        if k > 1:
            g[1:] += lam * beta[1:]
        return g

    res = minimize(obj, np.zeros(k), jac=grad, method="L-BFGS-B",
                   options={"maxiter": 1000, "ftol": 1e-12})
    return {"beta": res.x, "success": bool(res.success), "message": str(res.message),
            "nll": float(res.fun), "nit": int(res.nit)}


def predict_offset(beta, X, offset):
    z = np.clip(np.asarray(X, float) @ np.asarray(beta, float) + np.asarray(offset, float), -30, 30)
    return np.clip(expit(z), 1e-6, 1 - 1e-6)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


# --------------------------------------------------------------------------- standardization
def z_fit_transform(tr, te, cols):
    """Return standardized train/test DataFrames (median impute, train mean/std)."""
    tr = tr.copy()
    te = te.copy()
    ztr = pd.DataFrame(index=tr.index)
    zte = pd.DataFrame(index=te.index)
    stats = {}
    for c in cols:
        vtr = pd.to_numeric(tr[c], errors="coerce").astype(float)
        vte = pd.to_numeric(te[c], errors="coerce").astype(float)
        med = float(vtr.median()) if vtr.notna().any() else 0.0
        vtr = vtr.fillna(med)
        vte = vte.fillna(med)
        mu = float(vtr.mean())
        sd = float(vtr.std())
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        ztr[c] = (vtr.to_numpy() - mu) / sd
        zte[c] = (vte.to_numpy() - mu) / sd
        stats[c] = {"median": med, "mean": mu, "std": sd}
    return ztr, zte, stats


def design_from_parts(base_tr, base_te, eng_tr, eng_te):
    """Standardize engineered columns (train statistics) and prepend intercept."""
    eng_tr = eng_tr.fillna(0.0)
    eng_te = eng_te.fillna(0.0)
    ztr = eng_tr.copy()
    zte = eng_te.copy()
    for c in eng_tr.columns:
        mu = float(eng_tr[c].mean())
        sd = float(eng_tr[c].std())
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        ztr[c] = (eng_tr[c].to_numpy(float) - mu) / sd
        zte[c] = (eng_te[c].to_numpy(float) - mu) / sd
    Xtr = np.column_stack([np.ones(len(ztr)), ztr.to_numpy(float)])
    Xte = np.column_stack([np.ones(len(zte)), zte.to_numpy(float)])
    return Xtr, Xte


# --------------------------------------------------------------------------- feature definitions
NHL_BASE = [
    "toi_prior", "pp_share_prior", "pp_toi_prior", "shifts_prior",
    "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior", "sog_rate60_prior",
    "toi_prior3", "pp_share_trend", "pos_D", "home", "rest", "b2b", "three_in_four",
    "tz_shift", "east_shift", "travel_km", "opp_rest", "opp_b2b", "opp_three_in_four",
    "backup", "opp_backup", "goalie_b2b", "opp_goalie_b2b",
    "team_sog_f10", "team_sog_a10", "team_gf10", "team_ga10",
    "opp_team_sog_f10", "opp_team_sog_a10", "opp_team_gf10", "opp_team_ga10",
    "miss_toi_F", "opp_miss_toi_F", "bottom_share", "opp_bottom_share",
    "close_tot", "close_p_ml",
]
NHL_PHYS_RAW = [
    "hits", "opp_hits", "block_rate", "opp_block_rate", "pens_drawn", "opp_pens_drawn",
    "fo_pct", "opp_fo_pct", "b2b", "opp_b2b", "three_in_four", "opp_three_in_four",
    "opp_team_sog_f10",
]

NFL_BASE = [
    "team_spread", "total_line", "team_implied_total", "abs_spread", "dome", "temp_f",
    "wind_mph", "team_rest", "player_rest_days", "short_week", "long_rest", "home_flag",
    "div_game", "weekday_night", "team_pass_rate_ewm5",
    "snap_pct_ewm5", "offense_snaps_ewm5", "targets_ewm5", "carries_ewm5",
    "receptions_ewm5", "receiving_yards_ewm5", "rushing_yards_ewm5",
    "receiving_air_yards_ewm5", "target_share_ewm5", "air_yards_share_ewm5",
    "wopr_ewm5", "is_rb", "is_wr", "is_te", "is_qb", "games_played_prior", "season_game_num",
]
NFL_PHYS_RAW = [
    "own_prior_rush_ypc", "def_prior_opp_rush_ypc",
    "p_ypr_prior", "def_prior_opp_ypr", "p_adot_prior", "def_prior_opp_adot",
    "carries_ewm5", "targets_ewm5", "wopr_ewm5",
    "is_rb", "is_wr", "is_te",
]


def build_nhl_fold(tr, te):
    """Build per-stat designs for NHL variants. Returns dict stat -> dict variant -> (Xtr, Xte, feature_names)."""
    out = {}
    for stat in sorted(tr["stat"].unique()):
        a = tr[tr["stat"] == stat].copy()
        b = te[te["stat"] == stat].copy()
        if len(b) == 0:
            continue
        all_raw = list(dict.fromkeys(NHL_BASE + NHL_PHYS_RAW))
        ztr, zte, _ = z_fit_transform(a, b, all_raw)

        def eng(z, idx):
            base = z[[c for c in NHL_BASE if c in z.columns]].copy()
            heavy = pd.DataFrame(index=z.index)
            heavy["hits_z"] = z["hits"]
            heavy["opp_hits_z"] = z["opp_hits"]
            heavy["pens_z"] = z["pens_drawn"]
            heavy["opp_pens_z"] = z["opp_pens_drawn"]
            heavy["hits_x_opp_b2b"] = z["hits"] * z["opp_b2b"]
            heavy["opp_hits_x_own_b2b"] = z["opp_hits"] * z["b2b"]
            heavy["hits_x_opp_3in4"] = z["hits"] * z["opp_three_in_four"]
            heavy["opp_hits_x_own_3in4"] = z["opp_hits"] * z["three_in_four"]
            mismatch = pd.DataFrame(index=z.index)
            mismatch["hits_z"] = z["hits"]
            mismatch["opp_hits_z"] = z["opp_hits"]
            mismatch["opp_block_z"] = z["opp_block_rate"]
            mismatch["pens_z"] = z["pens_drawn"]
            mismatch["opp_pens_z"] = z["opp_pens_drawn"]
            mismatch["fo_z"] = z["fo_pct"]
            mismatch["opp_fo_z"] = z["opp_fo_pct"]
            mismatch["phys_mismatch_x_opp_skill"] = (z["hits"] - z["opp_hits"]) * z["opp_team_sog_f10"]
            mismatch["forecheck_x_opp_block"] = z["hits"] * z["opp_block_rate"]
            mismatch["pen_mismatch_x_opp_b2b"] = (z["pens_drawn"] - z["opp_pens_drawn"]) * z["opp_b2b"]
            allp = pd.concat([heavy, mismatch], axis=1)
            allp = allp.loc[:, ~allp.columns.duplicated()]
            v = {
                "base": base,
                "nhl_heavy": pd.concat([base, heavy], axis=1),
                "nhl_mismatch": pd.concat([base, mismatch], axis=1),
                "nhl_all": pd.concat([base, allp], axis=1),
            }
            return {k: df.loc[:, ~df.columns.duplicated()] for k, df in v.items()}

        etr = eng(ztr, a)
        ete = eng(zte, b)
        variants = {}
        for v in ["base", "nhl_heavy", "nhl_mismatch", "nhl_all"]:
            Xtr, Xte = design_from_parts(None, None, etr[v], ete[v])
            variants[v] = (Xtr, Xte, list(etr[v].columns))
        out[stat] = {"tr_idx": a.index.to_numpy(), "te_idx": b.index.to_numpy(), "variants": variants}
    return out


def prep_nfl_team_prior():
    d = pd.read_parquet(NFL_DS)
    d["date"] = pd.to_datetime(d["date"])
    agg = d.groupby(["gid", "team"], as_index=False).agg(
        date=("date", "first"), season=("season", "first"), week=("week", "first"),
        opponent=("opponent", "first"), targets=("targets", "sum"), carries=("carries", "sum"),
        receptions=("receptions", "sum"), rec_yds=("receiving_yards", "sum"),
        rush_yds=("rushing_yards", "sum"), air_yds=("receiving_air_yards", "sum"))
    agg["rush_ypc"] = agg["rush_yds"] / agg["carries"].clip(lower=1)
    agg["ypr"] = agg["rec_yds"] / agg["receptions"].clip(lower=1)
    agg["adot"] = agg["air_yds"] / agg["targets"].clip(lower=1)
    agg["yds_per_target"] = agg["rec_yds"] / agg["targets"].clip(lower=1)
    agg["pass_rate"] = agg["targets"] / (agg["targets"] + agg["carries"]).clip(lower=1)
    # opponent's same-game offense = this team's defense allowed
    opp = agg[["gid", "team", "rush_ypc", "ypr", "adot", "yds_per_target", "pass_rate"]].copy()
    opp.columns = ["gid", "opponent", "opp_rush_ypc", "opp_ypr", "opp_adot", "opp_ypt", "opp_pass_rate"]
    agg = agg.merge(opp, on=["gid", "opponent"], how="left")
    agg = agg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    own_cols = ["rush_ypc", "ypr", "adot", "yds_per_target", "pass_rate"]
    def_cols = ["opp_rush_ypc", "opp_ypr", "opp_adot", "opp_ypt", "opp_pass_rate"]
    for c in own_cols + def_cols:
        agg["prior_" + c] = agg.groupby("team")[c].transform(
            lambda s: s.shift(1).ewm(span=8, min_periods=1).mean())
    keep = ["gid", "team"] + ["prior_" + c for c in own_cols] + ["prior_" + c for c in def_cols]
    own = agg[keep].copy()
    own["team_key"] = own["team"]
    # opponent defense prior lookup by (gid, opponent team)
    defs = agg[["gid", "team"] + ["prior_" + c for c in def_cols]].copy()
    defs = defs.rename(columns={"team": "opp_key",
                                **{"prior_" + c: "def_prior_" + c for c in def_cols}})
    return own, defs


def attach_nfl_team_prior(c):
    own, defs = prep_nfl_team_prior()
    c = c.copy()
    c["date"] = pd.to_datetime(c["date"])
    c["team"] = np.where(c["home"].astype(float) > 0.5, c["home_team"], c["away_team"])
    c = c.merge(own[["gid", "team_key", "prior_rush_ypc", "prior_ypr", "prior_adot",
                     "prior_yds_per_target", "prior_pass_rate"]],
                left_on=["gid", "team"], right_on=["gid", "team_key"], how="left")
    c = c.drop(columns=["team_key"])
    c = c.merge(defs, left_on=["gid", "opponent"], right_on=["gid", "opp_key"], how="left")
    c = c.drop(columns=["opp_key"])
    c["own_prior_rush_ypc"] = c["prior_rush_ypc"]
    c["def_prior_opp_rush_ypc"] = c["def_prior_opp_rush_ypc"]
    c["def_prior_opp_ypr"] = c["def_prior_opp_ypr"]
    c["def_prior_opp_adot"] = c["def_prior_opp_adot"]
    c["p_ypr_prior"] = c["receiving_yards_ewm5"] / c["receptions_ewm5"].clip(lower=1)
    c["p_adot_prior"] = c["receiving_air_yards_ewm5"] / c["targets_ewm5"].clip(lower=1)
    return c


def build_nfl_fold(tr, te):
    out = {}
    for market in sorted(tr["market"].unique()):
        a = tr[tr["market"] == market].copy()
        b = te[te["market"] == market].copy()
        if len(b) == 0:
            continue
        all_raw = list(dict.fromkeys(NFL_BASE + NFL_PHYS_RAW))
        ztr, zte, _ = z_fit_transform(a, b, all_raw)

        def eng(z):
            base = z[[c for c in NFL_BASE if c in z.columns]].copy()
            rb = z["is_rb"]
            wrte = np.maximum(z["is_wr"].to_numpy(), z["is_te"].to_numpy())
            trench = pd.DataFrame(index=z.index)
            trench["own_rush_ypc_z"] = z["own_prior_rush_ypc"]
            trench["def_rush_ypc_z"] = z["def_prior_opp_rush_ypc"]
            trench["trench_x_rb"] = (z["own_prior_rush_ypc"] + z["def_prior_opp_rush_ypc"]) * rb
            trench["trench_x_rb_vol"] = (z["own_prior_rush_ypc"] + z["def_prior_opp_rush_ypc"]) * z["carries_ewm5"] * rb
            wr = pd.DataFrame(index=z.index)
            wr["p_ypr_z"] = z["p_ypr_prior"]
            wr["p_adot_z"] = z["p_adot_prior"]
            wr["def_ypr_z"] = z["def_prior_opp_ypr"]
            wr["def_adot_z"] = z["def_prior_opp_adot"]
            wr["ypr_adv_x_wrte"] = (z["p_ypr_prior"] + z["def_prior_opp_ypr"]) * wrte
            wr["ypr_adv_x_wrte_vol"] = (z["p_ypr_prior"] + z["def_prior_opp_ypr"]) * z["targets_ewm5"] * wrte
            wr["deep_adv_x_wrte"] = (z["p_adot_prior"] + z["def_prior_opp_adot"]) * wrte
            wr["deep_adv_x_wrte_vol"] = (z["p_adot_prior"] + z["def_prior_opp_adot"]) * z["wopr_ewm5"] * wrte
            allp = pd.concat([trench, wr], axis=1)
            v = {
                "base": base,
                "nfl_trench": pd.concat([base, trench], axis=1),
                "nfl_wr_cb": pd.concat([base, wr], axis=1),
                "nfl_all": pd.concat([base, allp], axis=1),
            }
            return {k: df.loc[:, ~df.columns.duplicated()] for k, df in v.items()}

        etr = eng(ztr)
        ete = eng(zte)
        variants = {}
        for v in ["base", "nfl_trench", "nfl_wr_cb", "nfl_all"]:
            Xtr, Xte = design_from_parts(None, None, etr[v], ete[v])
            variants[v] = (Xtr, Xte, list(etr[v].columns))
        out[market] = {"tr_idx": a.index.to_numpy(), "te_idx": b.index.to_numpy(), "variants": variants}
    return out


# --------------------------------------------------------------------------- evaluation
def run_sport_models(d, sport):
    if sport == "NHL":
        seasons = NHL_SEASONS
        variants = ["nhl_heavy", "nhl_mismatch", "nhl_all"]
        build = build_nhl_fold
        unit_col = "stat"
    else:
        seasons = NFL_SEASONS
        variants = ["nfl_trench", "nfl_wr_cb", "nfl_all"]
        build = build_nfl_fold
        unit_col = "market"

    pred_parts = []
    fold_info = []
    fit_diags = []
    for ti in range(1, len(seasons)):
        tr_seasons = seasons[:ti]
        test_season = seasons[ti]
        tr = d[d["season"].isin(tr_seasons)].copy()
        te = d[d["season"] == test_season].copy()
        if len(te) == 0:
            continue
        overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        assert overlap == 0, f"gid overlap {sport} {test_season}: {overlap}"
        assert tr["date"].max() < te["date"].min(), "chronology failed"
        designs = build(tr, te)
        te = te.copy()
        for v in variants:
            te[f"p_{v}"] = np.nan
        te["p_base"] = np.nan
        # initialize base from offset only for rows not covered? every market/stat covered
        for unit, obj in designs.items():
            te_idx = obj["te_idx"]
            a_tr = tr.loc[obj["tr_idx"]]
            off_tr = np.log(a_tr["market_p"] / (1 - a_tr["market_p"])).to_numpy(float)
            off_te = np.log(te.loc[te_idx, "market_p"] / (1 - te.loc[te_idx, "market_p"])).to_numpy(float)
            ytr = a_tr["y"].to_numpy(float)
            for v in ["base"] + variants:
                Xtr, Xte, names = obj["variants"][v]
                fit = fit_offset_logit_l2(Xtr, ytr, off_tr)
                p = predict_offset(fit["beta"], Xte, off_te)
                te.loc[te_idx, f"p_{v}"] = p
                fit_diags.append({"sport": sport, "fold": f"F{ti}", "unit": unit, "variant": v,
                                  "n_train": int(len(a_tr)), "n_features": int(len(names)),
                                  "success": fit["success"], "nll": fit["nll"]})
        te["fold"] = f"F{ti}"
        te["test_season"] = test_season
        pred_parts.append(te)
        fold_info.append({
            "sport": sport, "fold": f"F{ti}", "train_seasons": [str(x) for x in tr_seasons],
            "test_season": str(test_season), "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_train_games": int(tr["gid"].nunique()), "n_test_games": int(te["gid"].nunique()),
            "n_test_dates": int(te["date"].nunique()),
            "train_max_date": str(tr["date"].max()), "test_min_date": str(te["date"].min()),
            "test_max_date": str(te["date"].max()), "gid_overlap": int(overlap),
        })
    if not pred_parts:
        return pd.DataFrame(), fold_info, fit_diags, variants
    allp = pd.concat(pred_parts, ignore_index=True)
    return allp, fold_info, fit_diags, variants


def evaluate_model_tests(allp, sport, variants, tests):
    out = []
    slices = []
    for f in sorted(allp["fold"].unique()):
        slices.append((f, allp[allp["fold"] == f]))
    if len(allp) > 0:
        slices.append(("pooled", allp))
    for sl_name, df in slices:
        y = df["y"].to_numpy(float)
        pm = df["p_market"].to_numpy(float)
        pb = df["p_base"].to_numpy(float)
        base_metrics = {
            "sport": sport, "slice": sl_name, "n": int(len(df)),
            "n_games": int(df["gid"].nunique()), "n_dates": int(df["date"].nunique()),
            "brier_market": float(np.mean(brier_per_row(y, pm))),
            "log_loss_market": float(np.mean(logloss_per_row(y, pm))),
            "brier_base": float(np.mean(brier_per_row(y, pb))),
            "log_loss_base": float(np.mean(logloss_per_row(y, pb))),
        }
        out.append(base_metrics)
        for v in variants:
            pv = df[f"p_{v}"].to_numpy(float)
            rec = {"sport": sport, "slice": sl_name, "variant": v, "n": int(len(df)),
                   "brier_model": float(np.mean(brier_per_row(y, pv))),
                   "log_loss_model": float(np.mean(logloss_per_row(y, pv)))}
            for comp_name, pc in (("base", pb), ("market", pm)):
                for metric_name, fn in (("brier", brier_per_row), ("logloss", logloss_per_row)):
                    diff = fn(y, pv) - fn(y, pc)
                    ci = boot_gid_date(diff, df["gid"].to_numpy(), df["date"].to_numpy(), "<0")
                    rec[f"d{metric_name}_vs_{comp_name}"] = float(np.mean(diff))
                    rec[f"d{metric_name}_vs_{comp_name}_game_ci"] = ci["game_ci"]
                    rec[f"d{metric_name}_vs_{comp_name}_date_ci"] = ci["date_ci"]
                    rec[f"d{metric_name}_vs_{comp_name}_p"] = ci["p_value"]
                    tests.append({
                        "test": f"model:{sport}:{sl_name}:{v}:d{metric_name}_vs_{comp_name}",
                        "sport": sport, "slice": sl_name, "variant": v,
                        "statistic": f"d{metric_name}_vs_{comp_name}",
                        "n": int(len(df)), "estimate": float(np.mean(diff)),
                        "game_ci": ci["game_ci"], "date_ci": ci["date_ci"],
                        "p_value": ci["p_value"],
                    })
            out.append(rec)
    return out


def evaluate_roi(allp, sport, variants, tests):
    rows = []
    if sport == "NHL":
        rung_masks = {
            "standard": allp["modal"].astype(bool).to_numpy(),
            "extreme": (~allp["modal"].astype(bool)).to_numpy(),
        }
    else:
        rung_masks = {
            "standard": (allp["alt_dir"].astype(str) == "main").to_numpy(),
            "extreme": (allp["alt_dir"].astype(str) != "main").to_numpy(),
        }
    slices = [(f, allp[allp["fold"] == f]) for f in sorted(allp["fold"].unique())]
    slices.append(("pooled", allp))
    for sl_name, df in slices:
        pos_in_all = df.index.to_numpy()
        # create masks on df index by aligning using loc index? simpler use df columns directly
        if sport == "NHL":
            masks = {"standard": df["modal"].astype(bool).to_numpy(),
                     "extreme": (~df["modal"].astype(bool)).to_numpy()}
        else:
            masks = {"standard": (df["alt_dir"].astype(str) == "main").to_numpy(),
                     "extreme": (df["alt_dir"].astype(str) != "main").to_numpy()}
        y = df["y"].to_numpy(float)
        pm = df["p_market"].to_numpy(float)
        ao = (1.0 / df["over_decimal"].astype(float)).to_numpy()
        au = (1.0 / df["under_decimal"].astype(float)).to_numpy()
        for v in variants:
            pv = df[f"p_{v}"].to_numpy(float)
            edge = pv - pm
            sel = np.abs(edge) >= EDGE_THRESH
            side_over = edge > 0
            for rung in ["standard", "extreme"]:
                m = sel & masks[rung]
                n = int(m.sum())
                rec = {"sport": sport, "slice": sl_name, "variant": v, "rung": rung,
                       "threshold": EDGE_THRESH, "n": n,
                       "n_games": int(df.loc[m, "gid"].nunique()) if n else 0,
                       "n_dates": int(df.loc[m, "date"].nunique()) if n else 0}
                if n == 0:
                    rec.update({"roi_taker_post_fee": None, "roi_maker_post_fee": None})
                    rows.append(rec)
                    continue
                so = side_over[m]
                ask = np.where(so, ao[m], au[m])
                hit = np.where(so, y[m], 1.0 - y[m])
                gid = df.loc[m, "gid"].to_numpy()
                date = df.loc[m, "date"].to_numpy()
                for fee_name, rate in (("taker", 0.07), ("maker", 0.0175)):
                    fee = fee_exact(ask, rate)
                    net = hit - ask - fee
                    cap = ask + fee
                    roi = float(net.sum() / cap.sum()) if cap.sum() > 0 else None
                    ci = boot_ratio_gid_date(net, cap, gid, date, ">0")
                    rec[f"roi_{fee_name}_post_fee"] = roi
                    rec[f"roi_{fee_name}_game_ci"] = ci["game_ci"]
                    rec[f"roi_{fee_name}_date_ci"] = ci["date_ci"]
                    rec[f"roi_{fee_name}_p"] = ci["p_value"]
                    rec[f"hit_rate_{fee_name}"] = float(np.mean(hit))
                    rec[f"mean_ask_{fee_name}"] = float(np.mean(ask))
                    tests.append({
                        "test": f"roi:{sport}:{sl_name}:{v}:{rung}:{fee_name}",
                        "sport": sport, "slice": sl_name, "variant": v, "rung": rung,
                        "statistic": f"roi_{fee_name}_post_fee",
                        "n": n, "estimate": roi,
                        "game_ci": ci["game_ci"], "date_ci": ci["date_ci"],
                        "p_value": ci["p_value"],
                    })
                # pre-fee descriptive
                rec["roi_taker_pre_fee"] = float(((hit - ask).sum() / ask.sum())) if ask.sum() > 0 else None
                rows.append(rec)
    return rows


# --------------------------------------------------------------------------- forward check
def forward_check():
    fwd = pd.read_parquet(FORWARD)
    fwd["date"] = fwd["date"].astype(str)
    nhl = fwd[(fwd["sport"].astype(str).str.upper() == "NHL")
              & (fwd["price_source"].astype(str) == "kalshi_ask")
              & (fwd["date"].between("2026-12-01", "2026-12-22"))].copy()
    nfl_fwd = fwd[(fwd["sport"].astype(str).str.upper() == "NFL")
                  & (fwd["price_source"].astype(str) == "kalshi_ask")
                  & (fwd["date"].between("2026-12-01", "2026-12-22"))].copy()
    c = pd.read_parquet(NHL_FILE)
    c2 = pd.read_parquet(NFL_FILE)
    nhl_gid_overlap = len(set(nhl["gid"].astype(str)) & set(c["gid"].astype(str)))
    nfl_gid_overlap = len(set(nfl_fwd["gid"].astype(str)) & set(c2["gid"].astype(str))) if len(nfl_fwd) else 0
    # NFL Nov 29 forward CSV exists but is excluded by the fixed Nov 28-29 rule.
    nfl_nov29 = OUT / "fs_nfl_forward_legs.csv"
    nov29_rows = 0
    if nfl_nov29.exists():
        try:
            nov = pd.read_csv(nfl_nov29)
            nov29_rows = int(len(nov))
        except Exception:
            nov29_rows = 0
    # read-only audit of data/real_kalshi_combos.jsonl dates (no secrets, no edits)
    combos_dec = 0
    combos_total = 0
    rk = Path("/workspace/master-betting/data/data/real_kalshi_combos.jsonl")
    if rk.exists():
        with open(rk) as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                combos_total += 1
                if str(r.get("placed_at", "")).startswith("2026-12"):
                    combos_dec += 1
    return {
        "file": "fs_parlay_forward_legs.parquet",
        "n_nhl_real_ask_dec1_22": int(len(nhl)),
        "nhl_date_range": [str(nhl["date"].min()), str(nhl["date"].max())] if len(nhl) else [None, None],
        "nhl_markets": {str(k): int(v) for k, v in nhl["market"].value_counts().items()} if len(nhl) else {},
        "n_nfl_real_ask_dec1_22": int(len(nfl_fwd)),
        "nfl_nov29_forward_csv_rows_excluded": nov29_rows,
        "nhl_gid_overlap_with_contracts": int(nhl_gid_overlap),
        "nfl_gid_overlap_with_contracts": int(nfl_gid_overlap),
        "nhl_forward_has_pregame_feature_columns": bool(any(
            c in nhl.columns for c in ("hits", "opp_hits", "team_sog_f10", "toi_prior", "own_prior_rush_ypc",
                                       "p_ypr_prior", "p_adot_prior"))),
        "real_kalshi_combos_total_records": int(combos_total),
        "real_kalshi_combos_dec2026_records": int(combos_dec),
        "evaluable_zero_refit": False,
        "note": ("Dec 2026 real-ask rows in fs_parlay_forward_legs.parquet have no pregame feature columns, "
                 "no NFL rows, zero gid overlap with the historical contract panels, and the 65 NFL rows in "
                 "fs_nfl_forward_legs.csv are dated 2026-11-29 (excluded). data/real_kalshi_combos.jsonl has "
                 "2026-12 records but no joinable physicality feature payload. Dec 2026 zero-refit forward "
                 "execution evaluation is therefore not evaluable for the rebuilt physicality models."),
    }


# --------------------------------------------------------------------------- report
def fmt(x, nd=6, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{v * 100:.2f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{ci[0] * 100:.2f}%, {ci[1] * 100:.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def write_report(r):
    L = []
    L.append("# FBQ-241: Player Physicality Matchups (NHL & NFL) — Heavy Checking/Forecheck & Trench OL/DL/WR-CB Mismatches")
    L.append("")
    L.append(f"Generated: {r['generated']}. Study: FBQ-241. Verdict: **{r['verdict']}**")
    L.append("")
    L.append("## 1. Hypothesis and pre-registered design")
    L.append("Physicality mismatches should drive mispriced tail outcomes. In the NHL, heavy-checking/high-hits "
             "forecheck teams facing high-skill or tired B2B rosters should suppress opponent SOG/points and "
             "lift physical-team skater SOG/points. In the NFL, OL-vs-DL trench mismatch (prior rush YPC "
             "offense vs prior rush YPC allowed) should shift RB rushing, and WR/TE physicality/skill "
             "mismatch (prior YPR and aDOT vs opponent YPR/aDOT allowed) should shift receiving outcomes "
             "beyond vig-free closing lines.")
    L.append("")
    L.append("### 1.1 Verifiable physicality field audit (on-disk coverage)")
    L.append("- **NHL (`fs_nhl_contracts_features.parquet` / `fs_nhl_dataset.parquet`)**: strictly-prior team "
             "EWMA factors `hits` (team hits/game), `opp_hits`, `block_rate`, `opp_block_rate`, `pens_drawn`, "
             "`opp_pens_drawn`, `fo_pct`, `opp_fo_pct`, plus fatigue/rest `b2b`, `three_in_four`, `rest`, "
             "`travel_km` and team shot environment `team_sog_f10`, `team_sog_a10`, `opp_team_sog_f10`, "
             "`opp_team_sog_a10`; player prior usage/rates `toi_prior`, `pp_share_prior`, `*_rate60_prior`; "
             "`close_tot`, `close_p_ml`; `modal` marks main vs alt lines. **Missing locally**: player-level "
             "hits/blocked shots/PIM outcomes, roster height/weight, and hits/blocks prop prices (absent from "
             "the allowed sources; FEATURES.md documents no historical hits/blocks props). Team physicality "
             "is therefore used as a verifiable proxy; no player physicality field is invented.")
    L.append("- **NFL (`fs_nfl_contracts_features.parquet`, `fs_nfl_dataset.parquet`, `fbq006_nfl_props_dataset.parquet`)**: "
             "prior player usage/yards/air-yards rolling columns (`*_ewm5`, `*_ewm10`, `*_last`, `*_ma3`) "
             "support RB rush-YPC and WR/TE YPR/aDOT proxies; team offense and opponent-defense prior rolling "
             "metrics (prior rush YPC, receiving YPR, aDOT, yards/target, pass rate) are computed strictly "
             "causally from `fs_nfl_dataset.parquet` (2020-2026, shift(1)+EWM span 8 before each game). "
             "**Missing locally**: sacks, pressures, hurries, yards-before-contact, missed tackles, true "
             "charting yards-after-contact, height/weight, contested-catch rate, and CB-level coverage "
             "metrics. Prior rush YPC / receiving YPR / aDOT are documented verifiable proxies, not true "
             "trench or size measurements. `fbq006_nfl_props_dataset.parquet` confirms positions and market "
             "lines but adds no physicality columns.")
    L.append("- **Leakage controls**: target-game outcomes (`y`, `actual`, current `receiving_air_yards`, "
             "current `snap_pct`, current `target_share`, `route_proxy*`) are excluded from all features; "
             "FBQ-006 flagged `route_proxy`/`route_proxy_prior` as current-game leakage and all route_proxy "
             "columns are excluded here. Only prior rolling columns and pregame context enter models.")
    L.append("")
    L.append("### 1.2 Pre-registered folds, variants, and gates")
    L.append("- Walk-forward: NHL F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> "
             "2026-27 YTD; NFL F1 2023 -> 2024, F2 2023..2024 -> 2025. F3 NFL is unavailable (contract panel ends "
             "2025; 2026-27 has no NFL prop outcomes/prices in the allowed files). Nov 28-29 excluded; zero gid overlap.")
    L.append("- Models: per-market offset logistic anchored on `logit(market_p)` with L2 (lam=0.002) on "
             "train-season rows only. Baseline includes only standard usage/context; physicality variants add a "
             "pre-registered block. NHL blocks: `nhl_heavy` (hits/pens main + heavy-vs-tired interactions), "
             "`nhl_mismatch` (hits/block/pens/FO main + mismatch x opponent skill/block/fatigue), `nhl_all`. "
             "NFL blocks: `nfl_trench` (RB rush-YPC mismatch main+interactions), `nfl_wr_cb` (WR/TE YPR/aDOT "
             "vs opponent YPR/aDOT allowed main+interactions), `nfl_all`.")
    L.append("- Selection: model edge `|p_model - p_market| >= 0.02`, side = model sign; standard rung = "
             "modal/main line, extreme rung = non-modal/alt line. Exact Kalshi fees: taker "
             "`ceil(0.07*p*(1-p)*100)/100`, maker stress `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(hit-ask-fee)/"
             "sum(ask+fee). Historical asks `1/over_decimal`, `1/under_decimal` are book proxies.")
    L.append("- Multiplicity: BH and Holm over every registered model-difference and ROI test; CIs are 95% "
             "game-clustered and date-clustered bootstrap (B=1,000).")
    L.append("")
    L.append("## 2. Data, folds, and model fits")
    d = r["data"]
    L.append(f"- NHL rows used: {d['nhl']['rows_used']} (excluded Nov 28-29: {d['nhl']['excluded_nov28_29']}); "
             f"seasons {d['nhl']['seasons']}; markets {d['nhl']['markets']}; dates {d['nhl']['date_min']}..{d['nhl']['date_max']}.")
    L.append(f"- NFL rows used: {d['nfl']['rows_used']} (excluded Nov 28-29: {d['nfl']['excluded_nov28_29']}); "
             f"seasons {d['nfl']['seasons']}; markets {d['nfl']['markets']}; dates {d['nfl']['date_min']}..{d['nfl']['date_max']}.")
    L.append("")
    L.append("| Sport | Fold | Train seasons | Test season | n train | n test | games train/test | dates test | train max | test range | gid overlap |")
    L.append("|---|---|---|---|---:|---:|---|---:|---|---|---:|")
    for fo in r["folds"]:
        L.append(f"| {fo['sport']} | {fo['fold']} | {', '.join(fo['train_seasons'])} | {fo['test_season']} | "
                 f"{fo['n_train']} | {fo['n_test']} | {fo['n_train_games']}/{fo['n_test_games']} | {fo['n_test_dates']} | "
                 f"{fo['train_max_date']} | {fo['test_min_date']}..{fo['test_max_date']} | {fo['gid_overlap']} |")
    L.append("")
    L.append("### 2.1 OOS Brier / log-loss vs baseline model and vig-free closing market")
    L.append("Negative differences are improvements. Paired differences per row; CIs are 95% game/date-clustered bootstrap.")
    base_lookup = {(m["sport"], m["slice"]): m for m in r["model_results"] if "variant" not in m}
    L.append("| Sport | Slice | Variant | n | Brier model | Brier base | Brier market | dBrier vs base [game; date] | dBrier vs market [game; date] | dLL vs base [game; date] | dLL vs market [game; date] |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---|---|---|")
    for m in r["model_results"]:
        if "variant" not in m:
            continue
        bm = base_lookup[(m["sport"], m["slice"])]
        L.append(f"| {m['sport']} | {m['slice']} | {m['variant']} | {m['n']} | {fmt(m['brier_model'])} | "
                 f"{fmt(bm['brier_base'])} | {fmt(bm['brier_market'])} | "
                 f"{fmt(m['dbrier_vs_base'])} {ci_str(m['dbrier_vs_base_game_ci'], 6)}; {ci_str(m['dbrier_vs_base_date_ci'], 6)} | "
                 f"{fmt(m['dbrier_vs_market'])} {ci_str(m['dbrier_vs_market_game_ci'], 6)}; {ci_str(m['dbrier_vs_market_date_ci'], 6)} | "
                 f"{fmt(m['dlogloss_vs_base'])} {ci_str(m['dlogloss_vs_base_game_ci'], 6)}; {ci_str(m['dlogloss_vs_base_date_ci'], 6)} | "
                 f"{fmt(m['dlogloss_vs_market'])} {ci_str(m['dlogloss_vs_market_game_ci'], 6)}; {ci_str(m['dlogloss_vs_market_date_ci'], 6)} |")
    L.append("")
    L.append("## 3. Post-fee ROI on physicality-mismatch selected legs")
    L.append("Selection `|p_model - p_market| >= 0.02`, side = model sign; standard = main/modal rung, extreme = alt rung; "
             "historical asks are vig-inclusive book proxies. Taker and maker-stress fees use the exact Kalshi formula.")
    L.append("| Sport | Slice | Variant | Rung | n | games/dates | hit | mean ask | ROI taker post-fee [game; date] | ROI maker post-fee [game; date] |")
    L.append("|---|---|---|---|---:|---|---:|---:|---|---|")
    for x in r["roi_results"]:
        if x["n"] == 0:
            L.append(f"| {x['sport']} | {x['slice']} | {x['variant']} | {x['rung']} | 0 | 0/0 | NA | NA | NA | NA |")
            continue
        L.append(f"| {x['sport']} | {x['slice']} | {x['variant']} | {x['rung']} | {x['n']} | "
                 f"{x['n_games']}/{x['n_dates']} | {fmt(x.get('hit_rate_taker'), 4)} | {fmt(x.get('mean_ask_taker'), 4)} | "
                 f"{fmt(x['roi_taker_post_fee'], 4, True)} {ci_str(x['roi_taker_game_ci'], pct=True)}; {ci_str(x['roi_taker_date_ci'], pct=True)} | "
                 f"{fmt(x['roi_maker_post_fee'], 4, True)} {ci_str(x['roi_maker_game_ci'], pct=True)}; {ci_str(x['roi_maker_date_ci'], pct=True)} |")
    L.append("")
    L.append("## 4. Dec 2026 real-ask forward sanity check (secondary, zero refit)")
    fw = r["forward_dec2026_check"]
    L.append(f"- NHL real `kalshi_ask` Dec 1-22 rows: n={fw['n_nhl_real_ask_dec1_22']} "
             f"({fw['nhl_date_range'][0]}..{fw['nhl_date_range'][1]}), markets {fw['nhl_markets']}; "
             f"NFL real-ask Dec rows: n={fw['n_nfl_real_ask_dec1_22']} (NFL Nov 29 CSV rows excluded: "
             f"{fw['nfl_nov29_forward_csv_rows_excluded']}).")
    L.append(f"- Gid overlap with historical contract panels: NHL {fw['nhl_gid_overlap_with_contracts']}, "
             f"NFL {fw['nfl_gid_overlap_with_contracts']}; forward file has pregame physicality features: "
             f"{fw['nhl_forward_has_pregame_feature_columns']}. `data/real_kalshi_combos.jsonl` records: "
             f"{fw['real_kalshi_combos_total_records']} total, {fw['real_kalshi_combos_dec2026_records']} in Dec 2026.")
    L.append(f"- Evaluable zero-refit: {fw['evaluable_zero_refit']}. {fw['note']}")
    L.append("")
    L.append("## 5. Multiplicity and canonical evaluation")
    mu = r["multiplicity"]
    L.append(f"- Registered tests: m={mu['n_tests']} (with numeric p: {mu['n_tests_with_p']}); BH q<=0.05: "
             f"{mu['n_bh_q_le_0.05']}; Holm p<=0.05: {mu['n_holm_p_le_0.05']}; min BH q={fmt(mu['min_bh_q'], 6)}; "
             f"min Holm p={fmt(mu['min_holm_p'], 6)}.")
    L.append(f"- Frozen evaluator variants: {len(r['frozen_evaluator'])}; all exit codes zero: "
             f"{all(x.get('exit_code') == 0 for x in r['frozen_evaluator'])}. "
             f"Headline frozen eval: {r['frozen_evaluator'][0] if r['frozen_evaluator'] else 'NA'}")
    bl = r["blind_recompute"]
    bl_res = bl.get("result", {}).get("result") if isinstance(bl.get("result"), dict) else None
    L.append(f"- Blind recompute headline: {bl_res} (exit {bl['exit_code']}); compact JSON in `fbq241_work/`.")
    L.append("")
    L.append(f"## 6. Verdict: **{r['verdict']}**")
    vg = r["verdict_gates"]
    L.append(f"- EDGE gate: {vg['edge_gate_met']}; requirements {vg['edge_requirements']}.")
    L.append(f"- DEPLOYABLE FIX gate: {vg['deployable_fix_gate_met']}; requirements {vg['deployable_fix_requirements']}.")
    L.append("")
    L.append("## 7. Why it missed / next hypothesis")
    L.append(f"- Why it missed: {r['why_missed']}")
    L.append(f"- Next hypothesis: {r['next_hypothesis']}")
    L.append("")
    L.append("## 8. Five-line summary")
    for line in r["five_line_summary"]:
        L.append(line)
    with open(REPORT, "w") as f:
        f.write("\n".join(L) + "\n")


# --------------------------------------------------------------------------- main
def main():
    # -------- load NHL
    nhl_all = pd.read_parquet(NHL_FILE)
    nhl_all["date"] = nhl_all["date"].astype(str)
    nhl_excl = nhl_all["date"].str.startswith(EXCLUDE_PREFIX)
    nhl = nhl_all[~nhl_excl].copy()
    nhl["y"] = nhl["y"].astype(float)
    nhl["market_p"] = nhl["market_p"].astype(float)
    nhl["p_market"] = nhl["market_p"]
    nhl["modal"] = nhl["modal"].astype(bool)
    nhl["date"] = nhl["date"].astype(str)
    assert ((nhl["y"].astype(int)) == (nhl["actual"] >= nhl["k"]).astype(int)).all()
    nhl = nhl.sort_values(["date", "gid", "pid", "stat", "line"]).reset_index(drop=True)

    # -------- load NFL
    nfl_all = pd.read_parquet(NFL_FILE)
    nfl_all["date"] = pd.to_datetime(nfl_all["date"]).dt.strftime("%Y-%m-%d")
    nfl_excl = nfl_all["date"].str.startswith(EXCLUDE_PREFIX)
    nfl = nfl_all[~nfl_excl].copy()
    nfl["y"] = nfl["y"].astype(float)
    nfl["market_p"] = nfl["market_p"].astype(float)
    nfl["p_market"] = nfl["market_p"]
    nfl = attach_nfl_team_prior(nfl)
    nfl = nfl.sort_values(["date", "gid", "pid", "market", "line"]).reset_index(drop=True)

    all_tests = []
    model_results = []
    roi_results = []
    folds = []
    fit_diags = []

    nhl_pred, fi, fd, nhl_variants = run_sport_models(nhl, "NHL")
    folds += fi
    fit_diags += fd
    model_results += evaluate_model_tests(nhl_pred, "NHL", nhl_variants, all_tests)
    roi_results += evaluate_roi(nhl_pred, "NHL", nhl_variants, all_tests)

    nfl_pred, fi, fd, nfl_variants = run_sport_models(nfl, "NFL")
    folds += fi
    fit_diags += fd
    model_results += evaluate_model_tests(nfl_pred, "NFL", nfl_variants, all_tests)
    roi_results += evaluate_roi(nfl_pred, "NFL", nfl_variants, all_tests)

    # multiplicity
    pvals = [t["p_value"] for t in all_tests]
    qs, hs = bh_holm(pvals)
    for t, q, h in zip(all_tests, qs, hs):
        t["bh_q"] = q
        t["holm_p"] = h
    n_tests = len(all_tests)
    n_p = int(sum(1 for t in all_tests if t["p_value"] is not None))
    n_bh = int(sum(1 for t in all_tests if t["bh_q"] is not None and t["bh_q"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["holm_p"] is not None and t["holm_p"] <= 0.05))
    min_bh = min([t["bh_q"] for t in all_tests if t["bh_q"] is not None], default=None)
    min_holm = min([t["holm_p"] for t in all_tests if t["holm_p"] is not None], default=None)

    # forward
    fwd = forward_check()

    # -------- frozen evaluator + blind recompute on headline slice
    # Headline: NHL nhl_all model-side rows, standard rung, pooled OOS, taker.
    def make_headline_preds():
        df = nhl_pred.copy()
        df = df[df["modal"].astype(bool)].copy()
        side_over = (df["p_nhl_all"] >= df["p_market"]).to_numpy()
        out = pd.DataFrame({
            "outcome": np.where(side_over, df["y"].to_numpy(), 1 - df["y"].to_numpy()).astype(int),
            "date": df["date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "p_market": np.where(side_over, 1.0 / df["over_decimal"].astype(float).to_numpy(),
                                 1.0 / df["under_decimal"].astype(float).to_numpy()),
            "p_model": np.where(side_over, df["p_nhl_all"].to_numpy(), 1.0 - df["p_nhl_all"].to_numpy()),
            "fee_type": "taker",
            "split": "test",
        })
        out.to_csv(PREDS_OUT, index=False)
        return out

    make_headline_preds()

    frozen_results = []
    fe = OUT / "frozen_evaluator.py"
    # Save compact variant preds in work dir (temporary) and evaluate 3 variants.
    eval_specs = [
        ("nhl_all_standard_model_side", PREDS_OUT, "keep"),
    ]
    # add NFL all standard model-side and NHL all extreme model-side as discards
    for sport, pred_df, variant_col, rung_name, rung_mask, vid in [
        ("NFL", nfl_pred, "p_nfl_all", "standard", nfl_pred["alt_dir"].astype(str) == "main", "nfl_all_standard_model_side"),
        ("NHL", nhl_pred, "p_nhl_all", "extreme", ~nhl_pred["modal"].astype(bool), "nhl_all_extreme_model_side"),
    ]:
        sub = pred_df[rung_mask].copy()
        if sport == "NHL":
            side_over = (sub[variant_col] >= sub["p_market"]).to_numpy()
            ask = np.where(side_over, 1.0 / sub["over_decimal"].astype(float).to_numpy(),
                           1.0 / sub["under_decimal"].astype(float).to_numpy())
            pm = np.where(side_over, sub[variant_col].to_numpy(), 1.0 - sub[variant_col].to_numpy())
            yy = np.where(side_over, sub["y"].to_numpy(), 1.0 - sub["y"].to_numpy())
        else:
            side_over = (sub[variant_col] >= sub["p_market"]).to_numpy()
            ask = np.where(side_over, 1.0 / sub["over_decimal"].astype(float).to_numpy(),
                           1.0 / sub["under_decimal"].astype(float).to_numpy())
            pm = np.where(side_over, sub[variant_col].to_numpy(), 1.0 - sub[variant_col].to_numpy())
            yy = np.where(side_over, sub["y"].to_numpy(), 1.0 - sub["y"].to_numpy())
        out = pd.DataFrame({
            "outcome": yy.astype(int), "date": sub["date"].astype(str).to_numpy(),
            "gid": sub["gid"].astype(str).to_numpy(), "p_market": ask,
            "p_model": np.clip(pm, 1e-6, 1 - 1e-6), "fee_type": "taker", "split": "test",
        })
        pth = WORK / f"fbq241_variant_{vid}.csv"
        out.to_csv(pth, index=False)
        eval_specs.append((vid, pth, "discard"))

    for vid, pth, status in eval_specs:
        out_json = EVAL_DIR / f"{vid}.json"
        cmd = [sys.executable, str(fe), "eval", "--preds", str(pth),
               "--study-id", STUDY_ID, "--variant-id", vid, "--family", "FBQ",
               "--status", status, "--liquidity", "taker", "--bootstrap", str(B),
               "--out", str(out_json)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        rec = {"variant_id": vid, "status": status, "exit_code": proc.returncode,
               "eval_json": f"fbq241_work/eval/{vid}.json"}
        if out_json.exists():
            with open(out_json) as fh:
                obj = json.load(fh)
            met = obj.get("metrics", {})
            for key in ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "hit_rate"]:
                rec[key] = met.get(key)
        else:
            rec["error"] = (proc.stdout + proc.stderr)[-500:]
        frozen_results.append(rec)

    # headline claim + blind recompute
    headline_eval = EVAL_DIR / "nhl_all_standard_model_side.json"
    claimed = {}
    if headline_eval.exists():
        with open(headline_eval) as fh:
            hm = json.load(fh).get("metrics", {})
        for key in ["n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_pre_fee", "roi_one_contract_post_fee"]:
            if hm.get(key) is not None:
                claimed[key] = hm[key]
    claim_path = WORK / "fbq241_headline_claim.json"
    with open(claim_path, "w") as fh:
        json.dump(claimed, fh, indent=2)
    blind = {"exit_code": None, "result": None}
    if claimed:
        bcmd = [sys.executable, str(OUT / "blind_recompute.py"), "--preds", str(PREDS_OUT),
                "--claimed", str(claim_path), "--bootstrap", str(B), "--json"]
        bproc = subprocess.run(bcmd, capture_output=True, text=True)
        blind["exit_code"] = bproc.returncode
        try:
            res = json.loads(bproc.stdout)
            txt = json.dumps(res).replace(str(OUT) + "/", "").replace(str(OUT), ".")
            blind["result"] = json.loads(txt)
        except Exception:
            blind["result"] = None
            blind["error_tail"] = (bproc.stdout + bproc.stderr)[-1000:]
    with open(WORK / "fbq241_blind_recompute_headline.json", "w") as fh:
        json.dump(sanitize(blind), fh, indent=2)

    # -------- verdict gates
    # EDGE: primary physicality variant selected legs positive post-fee ROI date-clustered CI>0
    # replicated in BOTH F1 & F2, BH q<=0.05, and non-negative on Dec 2026 real asks.
    edge_candidates = []
    for sport, variants in (("NHL", nhl_variants), ("NFL", nfl_variants)):
        for v in variants:
            for rung in ["standard", "extreme"]:
                for fee in ["taker", "maker"]:
                    recs = {x["slice"]: x for x in roi_results
                            if x["sport"] == sport and x["variant"] == v and x["rung"] == rung}
                    f1 = recs.get("F1", {})
                    f2 = recs.get("F2", {})
                    test = next((t for t in all_tests if t["test"] == f"roi:{sport}:F1:{v}:{rung}:{fee}"), None)
                    test2 = next((t for t in all_tests if t["test"] == f"roi:{sport}:F2:{v}:{rung}:{fee}"), None)
                    ok = (
                        f1.get(f"roi_{fee}_post_fee") is not None and f1.get(f"roi_{fee}_post_fee") > 0 and
                        f2.get(f"roi_{fee}_post_fee") is not None and f2.get(f"roi_{fee}_post_fee") > 0 and
                        f1.get(f"roi_{fee}_date_ci") and f1[f"roi_{fee}_date_ci"][0] > 0 and
                        f2.get(f"roi_{fee}_date_ci") and f2[f"roi_{fee}_date_ci"][0] > 0 and
                        test and test.get("bh_q") is not None and test["bh_q"] <= 0.05 and
                        test2 and test2.get("bh_q") is not None and test2["bh_q"] <= 0.05 and
                        fwd.get("evaluable_zero_refit", False)
                    )
                    if ok:
                        edge_candidates.append(f"{sport}:{v}:{rung}:{fee}")
    edge = bool(len(edge_candidates) > 0)
    # DEPLOYABLE FIX: physicality variant improves OOS Brier/log-loss over baseline AND market
    # in BOTH F1 and F2 with both game/date-clustered 95% CI upper < 0.
    deploy_candidates = []
    for sport, variants in (("NHL", nhl_variants), ("NFL", nfl_variants)):
        for v in variants:
            ok_metrics = []
            for sl in ["F1", "F2"]:
                m = next((x for x in model_results if x.get("sport") == sport and x.get("slice") == sl and x.get("variant") == v), None)
                if m is None:
                    ok_metrics.append(False)
                    continue
                for comp in ["base", "market"]:
                    for metric in ["brier", "logloss"]:
                        ci_g = m.get(f"d{metric}_vs_{comp}_game_ci")
                        ci_d = m.get(f"d{metric}_vs_{comp}_date_ci")
                        ok = (ci_g and ci_d and ci_g[1] is not None and ci_d[1] is not None
                              and ci_g[1] < 0 and ci_d[1] < 0)
                        ok_metrics.append(ok)
            if ok_metrics and all(ok_metrics):
                # BH on both F1 and F2 brier/logloss vs base & market tests
                tnames = [f"model:{sport}:{sl}:{v}:d{metric}_vs_{comp}"
                          for sl in ["F1", "F2"] for comp in ["base", "market"]
                          for metric in ["brier", "logloss"]]
                ts = [next((t for t in all_tests if t["test"] == tn), None) for tn in tnames]
                if all(t and t.get("bh_q") is not None and t["bh_q"] <= 0.05 for t in ts):
                    deploy_candidates.append(f"{sport}:{v}")
    deployable = bool(len(deploy_candidates) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # why missed / next hypothesis
    best_model = None
    for m in model_results:
        if "variant" not in m:
            continue
        key = m["dlogloss_vs_market"]
        if best_model is None or key < best_model[0]:
            best_model = (key, m)
    why = ("The pre-registered physicality blocks did not clear the strict every-fold + "
           "multiplicity-adjusted gate. The available fields are mostly team-level prior EWMA "
           "proxies (NHL hits/block/FO; NFL prior rush YPC and receiving YPR/aDOT allowed), not "
           "player-level hits/weight/height or NFL charting pressure/YAC/size fields. Historical "
           "ROI uses vig-inclusive sportsbook proxy asks, and Dec 2026 real asks cannot be joined "
           "zero-refit to the required pregame physicality features. Also, offset logistic models "
           "anchor hard on the closing fair probability, so any residual physicality signal is small "
           "relative to vig and exact Kalshi fees.")
    nxt = ("Next hypothesis: capture player-level and charting physicality fields prospectively "
           "(NHL player hits/blocks/weight-height and opponent line-matching; NFL NextGen/pro charting "
           "pressure, sacks, yards-before/after-contact, WR/CB size and coverage) into a forward "
           "pre-game feature store and test physicality mismatch on genuine Kalshi alt-rung asks with "
           "maker-only execution; do not re-test the same team EWMA proxies on historical book proxies.")
    five = [
        f"1. OOS metric: strict walk-forward NHL F1/F2/F3 (n={len(nhl_pred)}) and NFL F1/F2 (n={len(nfl_pred)}) offset-logistic models with physicality blocks vs baseline and vig-free market; best model dLogLoss vs market={fmt(best_model[0]) if best_model else 'NA'}.",
        f"2. 95% CI / multiplicity: B=1000 game- and date-clustered bootstrap; m={n_tests} tests, BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, min BH q={fmt(min_bh)}, min Holm p={fmt(min_holm)}; zero gid overlap and Nov 28-29 excluded.",
        f"3. Mechanism: team-level heavy/forecheck x fatigue/skill mismatch (NHL) and trench/coverage physicality proxies (NFL) were causal and verified, but player-level hits/weight and charting pressure/YAC/size fields are absent on disk, limiting mismatch measurement.",
        f"4. Verdict: {verdict}; EDGE={edge}, DEPLOYABLE_FIX={deployable}; forward Dec 2026 real-ask evaluation evaluable={fwd['evaluable_zero_refit']}.",
        f"5. Artifacts: `research/freebuff_runs/fbq241_nhl_nfl_physicality_matchups.md`, `.json`, `.py`, `{PREDS_OUT.name}`, `fbq241_work/eval/` compact eval JSONs; read-only sources only; no bets, no secrets, no SQLite opened.",
    ]

    result = {
        "study_id": STUDY_ID,
        "title": "Player Physicality Matchups (NHL & NFL): heavy forecheck & trench OL/DL/WR-CB mismatches",
        "generated": pd.Timestamp.now().isoformat(),
        "verdict": verdict,
        "verdict_gates": {
            "edge_gate_met": edge,
            "edge_requirements": {
                "positive_post_fee_roi_both_F1_F2_date_ci_gt0": bool(
                    any(c.startswith("NHL") or c.startswith("NFL") for c in edge_candidates)),
                "bh_q_le_0.05_both_folds": bool(edge_candidates),
                "dec2026_real_ask_evaluable_nonnegative": fwd.get("evaluable_zero_refit", False),
                "proxy_prices_note": "historical asks are book proxies; proxy ROI alone cannot earn EDGE",
            },
            "deployable_fix_gate_met": deployable,
            "deployable_fix_requirements": {
                "beats_baseline_and_closing_market_both_F1_F2_both_CI_upper_lt0": bool(deployable),
                "bh_q_le_0.05": bool(deployable),
                "folds_required": ["F1", "F2"],
            },
        },
        "data": {
            "nhl": {
                "rows_total": int(len(nhl_all)), "rows_used": int(len(nhl)),
                "excluded_nov28_29": int(nhl_excl.sum()),
                "seasons": {str(k): int(v) for k, v in nhl["season"].value_counts().sort_index().items()},
                "markets": {str(k): int(v) for k, v in nhl["stat"].value_counts().items()},
                "date_min": str(nhl["date"].min()), "date_max": str(nhl["date"].max()),
                "modal_main_rows": int(nhl["modal"].sum()),
                "alt_rows": int((~nhl["modal"]).sum()),
            },
            "nfl": {
                "rows_total": int(len(nfl_all)), "rows_used": int(len(nfl)),
                "excluded_nov28_29": int(nfl_excl.sum()),
                "seasons": {str(k): int(v) for k, v in nfl["season"].value_counts().sort_index().items()},
                "markets": {str(k): int(v) for k, v in nfl["market"].value_counts().items()},
                "alt_dir": {str(k): int(v) for k, v in nfl["alt_dir"].value_counts().items()},
                "date_min": str(nfl["date"].min()), "date_max": str(nfl["date"].max()),
            },
            "feature_audit": {
                "nhl_available": ["hits", "opp_hits", "block_rate", "opp_block_rate", "pens_drawn",
                                  "opp_pens_drawn", "fo_pct", "opp_fo_pct", "b2b", "three_in_four",
                                  "rest", "travel_km", "team_sog_f10", "team_sog_a10",
                                  "opp_team_sog_f10", "opp_team_sog_a10", "close_tot", "close_p_ml"],
                "nhl_missing_locally": ["player-level hits/blocks/PIM outcomes", "roster height/weight",
                                        "hits/blocks prop prices"],
                "nfl_available": ["prior player carries/targets/receptions/receiving_yards/rushing_yards/receiving_air_yards rolling",
                                  "team prior rush YPC, receiving YPR, aDOT, yards/target, pass rate computed causally",
                                  "opponent-defense prior YPC/YPR/aDOT/targets allowed computed causally",
                                  "position flags, spread/total/weather/rest"],
                "nfl_missing_locally": ["sacks", "pressures/hurries", "yards-before-contact",
                                        "true charting yards-after-contact/missed tackles", "height/weight",
                                        "contested-catch rate", "CB-level coverage metrics"],
            },
        },
        "folds": folds,
        "model_results": model_results,
        "roi_results": roi_results,
        "tests": all_tests,
        "multiplicity": {
            "n_tests": n_tests, "n_tests_with_p": n_p,
            "n_bh_q_le_0.05": n_bh, "n_holm_p_le_0.05": n_holm,
            "min_bh_q": min_bh, "min_holm_p": min_holm,
            "note": "BH/Holm over every registered paired model-difference and ROI test across both sports, folds, variants, rungs, and fee types.",
        },
        "forward_dec2026_check": fwd,
        "frozen_evaluator": frozen_results,
        "blind_recompute": blind,
        "edge_candidates": edge_candidates,
        "deployable_candidates": deploy_candidates,
        "why_missed": why,
        "next_hypothesis": nxt,
        "five_line_summary": five,
        "headline_preds_csv": PREDS_OUT.name,
        "feature_variants": {
            "NHL": {"base": "standard usage/context", "nhl_heavy": "hits/opp_hits/pens main + heavy x opp tired b2b/3in4 interactions",
                    "nhl_mismatch": "hits/block/pens/FO main + mismatch x opponent skill/block/fatigue interactions",
                    "nhl_all": "union of nhl_heavy + nhl_mismatch"},
            "NFL": {"base": "standard prior usage/context", "nfl_trench": "RB rush-YPC offense vs defense-allowed mismatch",
                    "nfl_wr_cb": "WR/TE prior YPR/aDOT vs opponent YPR/aDOT allowed mismatch",
                    "nfl_all": "union of nfl_trench + nfl_wr_cb"},
        },
    }
    result = sanitize(result)
    with open(JSON_OUT, "w") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    write_report(result)
    # disk hygiene: delete non-headline variant preds
    for _, pth, _ in eval_specs:
        p = Path(pth)
        if p.resolve() != PREDS_OUT.resolve() and p.exists():
            p.unlink()
    print(json.dumps({
        "verdict": verdict, "nhl_rows": len(nhl_pred), "nfl_rows": len(nfl_pred),
        "tests": n_tests, "bh_sig": n_bh, "holm_sig": n_holm,
        "min_bh": min_bh, "min_holm": min_holm,
        "edge_candidates": edge_candidates, "deployable_candidates": deploy_candidates,
        "blind": blind.get("result", {}).get("result") if isinstance(blind.get("result"), dict) else None,
        "frozen": frozen_results,
    }, default=str, indent=2))


if __name__ == "__main__":
    main()
