#!/usr/bin/env python3
"""FBQ-366 (Track B #2, CoS-061): NHL Line/Pair Matching & NFL Coverage/Pressure
Tactical Matchup Models.

Research only. Read-only sources:
  fs_nhl_dataset.parquet, fs_nhl_contracts_features.parquet,
  fs_nfl_dataset.parquet, fs_nfl_contracts_features.parquet,
  fbq006_nfl_props_dataset.parquet, data/raw/nhl_box/*.json,
  data/raw/nfl_week_*.csv, data/raw/nfl_v2/v3/pbp_seasons/*.csv,
  data/raw/nfl_v2/snap_counts_*.csv, data/raw/nfl_games.csv,
  data/real_kalshi_combos.jsonl (read-only),
  fs_parlay_forward_legs.parquet (supplemental Dec-2026 real ask).
No SQLite is opened by this script. No bets, no trading APIs, no live processes,
no secrets. All outputs under research/freebuff_runs/ only. No raw prediction
dumps are retained after frozen_evaluator + blind_recompute finish.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.special import expit, logit

HERE = "/workspace/master-betting/research/freebuff_runs"
DATA = "/workspace/master-betting/data"
STUDY = "FBQ-366"
OUT_JSON = os.path.join(HERE, "fbq366_trackB_nhl_line_nfl_coverage_tactical.json")
OUT_MD = os.path.join(HERE, "fbq366_trackB_nhl_line_nfl_coverage_tactical.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK = os.path.join(HERE, "fbq366_work")
EVAL_DIR = os.path.join(WORK, "eval")
os.makedirs(EVAL_DIR, exist_ok=True)

SEED = 3662026
B_BOOT = 1000
BAD_DATE_PREFIXES = ("2026-11-28", "2026-11-29")
NHL_SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
NHL_FOLDS = [
    ("F1", ["2023-24"], "2024-25"),
    ("F2", ["2023-24", "2024-25"], "2025-26"),
    ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27"),
]
NFL_SEASONS = [2023, 2024, 2025]
NFL_FOLDS = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
RECEIVING_MARKETS = ["player_reception_yds", "player_receptions"]
RUSH_MARKET = "player_rush_yds"
NHL_VARIANTS = ["nhl_line_home", "nhl_line_pp", "nhl_full"]
NFL_VARIANTS = ["nfl_pressure_depth", "nfl_matchup", "nfl_full"]

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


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
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


def fee_exact(price, rate=0.07):
    price = np.asarray(price, float)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logloss_rows(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_rows(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


# ---------------------------------------------------------------------------
# Generic offset logistic with L2 ridge and train-only chronological lambda CV
# ---------------------------------------------------------------------------
def fit_offset_logit(X, y, offset, lam, max_iter=50):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, float)
    off = np.asarray(offset, float)
    n, p = X.shape
    Xi = np.column_stack([np.ones(n), X])
    beta = np.zeros(p + 1)
    pen = np.full(p + 1, float(lam))
    pen[0] = 1e-4
    for _ in range(max_iter):
        eta = np.clip(off + Xi @ beta, -20.0, 20.0)
        mu = expit(eta)
        w = np.maximum(mu * (1.0 - mu), 1e-7)
        g = Xi.T @ (y - mu) - pen * beta
        H = (Xi * w[:, None]).T @ Xi + np.diag(pen) + np.eye(p + 1) * 1e-8
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        step = np.clip(step, -5.0, 5.0)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-6:
            break
    return beta


def predict_offset_logit(beta, X, offset):
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X[:, None]
    off = np.asarray(offset, float)
    eta = np.clip(off + beta[0] + X @ beta[1:], -20.0, 20.0)
    return np.clip(expit(eta), 1e-6, 1 - 1e-6)


def select_lambda(X, y, offset, dates, lambdas=(0.5, 2.0, 10.0, 50.0, 250.0)):
    dates = np.asarray(dates).astype(str)
    uniq = np.sort(np.unique(dates))
    if len(uniq) < 4 or len(y) < 100:
        return 10.0, {"note": "too_few_dates", "lam": 10.0}
    cutoff = uniq[int(math.floor(0.75 * (len(uniq) - 1)))]
    tr_mask = dates <= cutoff
    va_mask = dates > cutoff
    if tr_mask.sum() < 50 or va_mask.sum() < 20:
        return 10.0, {"note": "small_split", "lam": 10.0}
    best_lam, best_ll = 10.0, float("inf")
    grid = []
    for lam in lambdas:
        b = fit_offset_logit(X[tr_mask], y[tr_mask], offset[tr_mask], lam)
        pv = predict_offset_logit(b, X[va_mask], offset[va_mask])
        ll = float(np.mean(logloss_rows(y[va_mask], pv)))
        grid.append({"lam": lam, "val_logloss": ll})
        if ll < best_ll:
            best_ll, best_lam = ll, lam
    return float(best_lam), {"cutoff_date": str(cutoff), "n_inner_train": int(tr_mask.sum()),
                             "n_inner_val": int(va_mask.sum()), "grid": grid,
                             "best_lam": float(best_lam), "best_val_logloss": float(best_ll)}


def fit_predict_variant(Xtr, ytr, off_tr, dates_tr, Xte, off_te, lam=None):
    if lam is None:
        lam, lam_diag = select_lambda(Xtr, ytr, off_tr, dates_tr)
    else:
        lam_diag = {"lam": float(lam), "note": "fixed"}
    fi = fit_offset_logit(Xtr, ytr, off_tr, lam)
    p = predict_offset_logit(fi, Xte, off_te)
    return p, {"lam": float(lam), "lambda_cv": lam_diag}


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    n = len(p)
    out_q = np.full(n, np.nan)
    out_h = np.full(n, np.nan)
    ok = np.where(np.isfinite(p))[0]
    m = len(ok)
    if m == 0:
        return out_q, out_h
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    q = np.empty(m)
    q[order] = q_sorted
    out_q[ok] = q
    # Holm adjusted p: max over prior sorted of (m-j)*p_j
    hs = ranked * (m - np.arange(m))
    hs = np.maximum.accumulate(hs)
    hs = np.clip(hs, 0.0, 1.0)
    h = np.empty(m)
    h[order] = hs
    out_h[ok] = h
    return out_q, out_h


# ---------------------------------------------------------------------------
# Clustered paired bootstrap for Brier / log-loss and ROI
# ---------------------------------------------------------------------------
def cluster_boot_metric_deltas(df, variant_cols, B=B_BOOT, seed=SEED):
    """df has y, market_p, variant cols, gid, date. Returns dict variant -> metric stats."""
    y = df["y"].to_numpy(float)
    pm = df["market_p"].to_numpy(float)
    cols = ["market"] + list(variant_cols)
    preds = [pm] + [df[c].to_numpy(float) for c in variant_cols]
    out = {}
    for metric in ("brier", "logloss"):
        if metric == "brier":
            L = np.column_stack([brier_rows(y, p) for p in preds])
        else:
            L = np.column_stack([logloss_rows(y, p) for p in preds])
        point = L.mean(axis=0)
        res_metric = {}
        for clus_name, clus_col in (("game", "gid"), ("date", "date")):
            codes, uniq = pd.factorize(pd.Series(df[clus_col].astype(str)).to_numpy(), sort=False)
            C = len(uniq)
            rng = np.random.default_rng(seed + (101 if clus_name == "game" else 202) + (0 if metric == "brier" else 303))
            W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
            E = np.empty((C, L.shape[1]))
            for j in range(L.shape[1]):
                E[:, j] = np.bincount(codes, weights=L[:, j], minlength=C)
            den = np.bincount(codes, minlength=C).astype(float)
            denom = W @ den
            boot = (W @ E) / denom[:, None]
            for k, v in enumerate(variant_cols, start=1):
                d = boot[:, k] - boot[:, 0]
                lo, hi = np.percentile(d, [2.5, 97.5])
                p_one = float((np.sum(d >= 0.0) + 1.0) / (B + 1.0))
                res_metric.setdefault(v, {})[clus_name] = {
                    "ci": [float(lo), float(hi)], "p": p_one,
                    "boot": d,
                }
        for k, v in enumerate(variant_cols, start=1):
            rec = out.setdefault(v, {})
            rec[metric] = {
                "metric_market": float(point[0]),
                "metric_model": float(point[k]),
                "delta": float(point[k] - point[0]),
                "game_ci": res_metric[v]["game"]["ci"],
                "date_ci": res_metric[v]["date"]["ci"],
                "p_game": res_metric[v]["game"]["p"],
                "p_date": res_metric[v]["date"]["p"],
                "p_cons": float(max(res_metric[v]["game"]["p"], res_metric[v]["date"]["p"])),
            }
    return out


def cluster_boot_ratio(profit, capital, gid, date, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0 or capital.sum() <= 0:
        return {"n": 0, "roi": None, "game_ci": [None, None], "date_ci": [None, None],
                "p_game": None, "p_date": None, "p_cons": None}
    point = float(profit.sum() / capital.sum())
    res = {}
    for name, clus in (("game", gid), ("date", date)):
        codes, uniq = pd.factorize(pd.Series(np.asarray(clus)).astype(str).to_numpy(), sort=False)
        C = len(uniq)
        rng = np.random.default_rng(seed + (11 if name == "game" else 23))
        W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
        P = np.bincount(codes, weights=profit, minlength=C)
        Cap = np.bincount(codes, weights=capital, minlength=C)
        den = W @ Cap
        with np.errstate(divide="ignore", invalid="ignore"):
            draws = np.where(den > 0, (W @ P) / np.where(den > 0, den, 1.0), np.nan)
        draws = draws[np.isfinite(draws)]
        if len(draws) == 0:
            res[name] = {"ci": [None, None], "p": None}
        else:
            lo, hi = np.percentile(draws, [2.5, 97.5])
            p = float((np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0))
            res[name] = {"ci": [float(lo), float(hi)], "p": p}
    pg = res["game"]["p"]
    pd_ = res["date"]["p"]
    pcons = max(pg, pd_) if (pg is not None and pd_ is not None) else (pg if pg is not None else pd_)
    return {"n": int(len(profit)), "roi": point,
            "game_ci": res["game"]["ci"], "date_ci": res["date"]["ci"],
            "p_game": pg, "p_date": pd_, "p_cons": pcons}


def roi_historical_proxy(df, p_col, threshold=0.02, fee_rate=0.07):
    """Model-side selection vs vig-inclusive sportsbook reciprocal prices."""
    p = df[p_col].to_numpy(float)
    pm = df["market_p"].to_numpy(float)
    y = df["y"].to_numpy(float)
    over_dec = df["over_decimal"].to_numpy(float)
    under_dec = df["under_decimal"].to_numpy(float)
    edge = p - pm
    side_over = edge >= threshold
    side_under = edge <= -threshold
    sel = side_over | side_under
    rec = {"n_sel": int(sel.sum()), "n_rows": int(len(df)),
           "threshold": float(threshold), "fee_rate": float(fee_rate)}
    if sel.sum() == 0:
        rec.update({"roi": None, "game_ci": [None, None], "date_ci": [None, None],
                    "p_game": None, "p_date": None, "p_cons": None,
                    "hit_rate": None, "mean_ask": None})
        return rec
    so = side_over[sel]
    ask = np.where(so, 1.0 / over_dec[sel], 1.0 / under_dec[sel])
    hit = np.where(so, y[sel], 1.0 - y[sel])
    fee = fee_exact(ask, fee_rate)
    profit = hit - ask - fee
    capital = ask + fee
    br = cluster_boot_ratio(profit, capital, df["gid"].to_numpy()[sel],
                            df["date"].to_numpy()[sel], B=B_BOOT, seed=SEED + 77)
    rec.update({"roi": br["roi"], "game_ci": br["game_ci"], "date_ci": br["date_ci"],
                "p_game": br["p_game"], "p_date": br["p_date"], "p_cons": br["p_cons"],
                "hit_rate": float(np.mean(hit)), "mean_ask": float(np.mean(ask))})
    return rec


# ---------------------------------------------------------------------------
# NHL data / features
# ---------------------------------------------------------------------------
def load_nhl_contracts():
    df = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    df["date"] = df["date"].astype(str)
    df = df[~df["date"].str.startswith(BAD_DATE_PREFIXES)].copy()
    df["y"] = df["y"].astype(float)
    df["market_p"] = df["market_p"].astype(float).clip(1e-6, 1 - 1e-6)
    df["home"] = df["home"].astype(float)
    df["pid"] = df["pid"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df = df.sort_values(["date", "gid", "pid", "stat", "line"]).reset_index(drop=True)
    return df


def load_nhl_dataset():
    ds = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"))
    ds["date"] = ds["date"].astype(str)
    ds = ds[~ds["date"].str.startswith(BAD_DATE_PREFIXES)].copy()
    ds["pid"] = ds["pid"].astype(str)
    ds["gid"] = ds["gid"].astype(str)
    ds = ds.sort_values(["pid", "date"]).reset_index(drop=True)
    return ds


def attach_nhl_team_opp(contracts, ds):
    base = contracts[["gid", "pid"]].drop_duplicates().merge(
        ds[["gid", "pid", "team", "opp"]], on=["gid", "pid"], how="left")
    out = contracts.merge(base, on=["gid", "pid"], how="left")
    miss = int(out["team"].isna().sum())
    return out, {"contracts_rows": int(len(contracts)), "team_opp_unmatched_rows": miss}


class NHLFeatBuilder:
    def __init__(self, train_contracts, train_ds, stat):
        self.stat = stat
        self.y_col = "y_points" if stat == "points" else "y_sog"
        self.rate_col = "point_rate60_prior" if stat == "points" else "sog_rate60_prior"
        tr = train_contracts
        self.tr = tr
        self.raw_cols = ["toi_prior", "pp_share_prior", "pp_unit_share_prior", self.rate_col]
        self.means = {c: float(np.nanmean(tr[c].to_numpy(float))) for c in self.raw_cols}
        self.sds = {c: float(np.nanstd(tr[c].to_numpy(float))) for c in self.raw_cols}
        self.sds = {c: (v if v > 1e-9 else 1.0) for c, v in self.sds.items()}
        # EB player factor from train dataset outcomes
        g = train_ds.groupby("pid")[self.y_col].agg(["sum", "count"])
        league_mean = float(train_ds[self.y_col].sum() / max(len(train_ds), 1))
        k_eb = 20.0
        g["eb"] = (g["sum"] + k_eb * league_mean) / (g["count"] + k_eb)
        eb_mu = float(g["eb"].mean())
        eb_sd = float(g["eb"].std()) if float(g["eb"].std()) > 1e-9 else 1.0
        self.eb_map = {str(pid): (int(row["count"]), float((row["eb"] - eb_mu) / eb_sd))
                       for pid, row in g.iterrows()}
        # EB team defense factor (allowed per game by defending team)
        tg = train_ds.groupby(["gid", "team", "opp"], as_index=False)[self.y_col].sum()
        opp_map = tg[["gid", "team", self.y_col]].rename(columns={"team": "opp", self.y_col: "opp_val"})
        tg2 = tg.merge(opp_map, on=["gid", "opp"], how="left")
        ta = tg2.groupby("team")["opp_val"].agg(["sum", "count"])
        league_allow = float(tg2["opp_val"].mean())
        ta["eb"] = (ta["sum"] + k_eb * league_allow) / (ta["count"] + k_eb)
        tb_mu = float(ta["eb"].mean())
        tb_sd = float(ta["eb"].std()) if float(ta["eb"].std()) > 1e-9 else 1.0
        self.team_eb_map = {str(team): float(-(row["eb"] - tb_mu) / tb_sd)
                            for team, row in ta.iterrows()}
        # role composite on train contracts
        role_raw = self._role_raw(tr)
        self.u_eb_train = np.array([self.eb_map.get(pid, (0, 0.0))[1] for pid in tr["pid"].astype(str)])
        self.n_eb_train = np.array([self.eb_map.get(pid, (0, 0.0))[0] for pid in tr["pid"].astype(str)], float)
        u_raw = (self.n_eb_train * self.u_eb_train + 20.0 * role_raw) / (self.n_eb_train + 20.0)
        self.u_mu = float(np.mean(u_raw))
        self.u_sd = float(np.std(u_raw)) if float(np.std(u_raw)) > 1e-9 else 1.0
        # prior defense composite from test-available features
        self.def_raw_cols = ["opp_team_sog_a10", "opp_block_rate"]
        self.def_means = {c: float(np.nanmean(tr[c].to_numpy(float))) for c in self.def_raw_cols}
        self.def_sds = {c: float(np.nanstd(tr[c].to_numpy(float))) for c in self.def_raw_cols}
        self.def_sds = {c: (v if v > 1e-9 else 1.0) for c, v in self.def_sds.items()}
        prior_def_tr = 0.5 * (-self._z(tr, "opp_team_sog_a10", self.def_means, self.def_sds)
                              + self._z(tr, "opp_block_rate", self.def_means, self.def_sds))
        v_eb_tr = np.array([self.team_eb_map.get(str(o), 0.0) for o in tr["opp"].astype(str)])
        v_comb_tr = 0.5 * v_eb_tr + 0.5 * prior_def_tr
        self.v_mu = float(np.mean(v_comb_tr))
        self.v_sd = float(np.std(v_comb_tr)) if float(np.std(v_comb_tr)) > 1e-9 else 1.0
        # PP role and opponent PK
        self.pp_share_mu = float(np.nanmean(tr["pp_share_prior"].to_numpy(float)))
        self.pp_share_sd = max(float(np.nanstd(tr["pp_share_prior"].to_numpy(float))), 1e-9)
        self.pp_unit_mu = float(np.nanmean(tr["pp_unit_share_prior"].to_numpy(float)))
        self.pp_unit_sd = max(float(np.nanstd(tr["pp_unit_share_prior"].to_numpy(float))), 1e-9)
        pp_raw_tr = 0.5 * (self._z(tr, "pp_share_prior", {"pp_share_prior": self.pp_share_mu},
                                   {"pp_share_prior": self.pp_share_sd})
                           + self._z(tr, "pp_unit_share_prior", {"pp_unit_share_prior": self.pp_unit_mu},
                                     {"pp_unit_share_prior": self.pp_unit_sd}))
        self.pp_mu = float(np.mean(pp_raw_tr))
        self.pp_sd = float(np.std(pp_raw_tr)) if float(np.std(pp_raw_tr)) > 1e-9 else 1.0
        self.pk_mu = float(np.nanmean(tr["opp_ppg_against"].to_numpy(float)))
        self.pk_sd = max(float(np.nanstd(tr["opp_ppg_against"].to_numpy(float))), 1e-9)
        pk_tr = self._z(tr, "opp_ppg_against", {"opp_ppg_against": self.pk_mu},
                        {"opp_ppg_against": self.pk_sd})
        self.pk_out_mu = float(np.mean(pk_tr))
        self.pk_out_sd = float(np.std(pk_tr)) if float(np.std(pk_tr)) > 1e-9 else 1.0
        self.audit = {"stat": stat, "n_train_contract_rows": int(len(tr)),
                      "n_train_ds_rows": int(len(train_ds)),
                      "n_players_eb": int(len(self.eb_map)), "n_teams_eb": int(len(self.team_eb_map)),
                      "eb_league_mean": league_mean, "eb_league_allow": league_allow}

    def _z(self, df, col, means, sds):
        x = df[col].to_numpy(float)
        m = means[col]
        s = sds[col] if sds[col] > 1e-9 else 1.0
        x = np.where(np.isfinite(x), x, m)
        return np.clip((x - m) / s, -8.0, 8.0)

    def _role_raw(self, df):
        zs = [self._z(df, c, self.means, self.sds) for c in self.raw_cols]
        return np.mean(np.vstack(zs), axis=0)

    def transform(self, df):
        role_z = self._role_raw(df)
        pid_arr = df["pid"].astype(str).to_numpy()
        n_eb = np.array([self.eb_map.get(p, (0, 0.0))[0] for p in pid_arr], float)
        u_eb = np.array([self.eb_map.get(p, (0, 0.0))[1] for p in pid_arr], float)
        u_raw = (n_eb * u_eb + 20.0 * role_z) / (n_eb + 20.0)
        u = np.clip((u_raw - self.u_mu) / self.u_sd, -8.0, 8.0)
        prior_def = 0.5 * (-self._z(df, "opp_team_sog_a10", self.def_means, self.def_sds)
                           + self._z(df, "opp_block_rate", self.def_means, self.def_sds))
        v_eb = np.array([self.team_eb_map.get(str(o), 0.0) for o in df["opp"].astype(str)])
        v_comb = 0.5 * v_eb + 0.5 * prior_def
        v = np.clip((v_comb - self.v_mu) / self.v_sd, -8.0, 8.0)
        pp_raw = 0.5 * (self._z(df, "pp_share_prior", {"pp_share_prior": self.pp_share_mu},
                                {"pp_share_prior": self.pp_share_sd})
                        + self._z(df, "pp_unit_share_prior", {"pp_unit_share_prior": self.pp_unit_mu},
                                  {"pp_unit_share_prior": self.pp_unit_sd}))
        pp_role = np.clip((pp_raw - self.pp_mu) / self.pp_sd, -8.0, 8.0)
        pk_raw = self._z(df, "opp_ppg_against", {"opp_ppg_against": self.pk_mu},
                         {"opp_ppg_against": self.pk_sd})
        opp_pk = np.clip((pk_raw - self.pk_out_mu) / self.pk_out_sd, -8.0, 8.0)
        return {"u": u, "v": v, "pp_role": pp_role, "opp_pk": opp_pk,
                "home": df["home"].to_numpy(float)}


def nhl_design(feat, variant):
    u = feat["u"]
    v = feat["v"]
    pp = feat["pp_role"]
    pk = feat["opp_pk"]
    home = feat["home"].astype(float)
    ha = (home >= 0.5).astype(float)
    aw = 1.0 - ha
    cols = [u * v * ha, u * v * aw]
    names = ["u_v_home", "u_v_away"]
    if variant in ("nhl_line_pp", "nhl_full"):
        cols += [pp * pk * ha, pp * pk * aw]
        names += ["pp_pk_home", "pp_pk_away"]
    if variant == "nhl_full":
        cols += [u, v, pp, u * ha, v * ha, pp * ha]
        names += ["u_main", "v_main", "pp_main", "u_home_diff", "v_home_diff", "pp_home_diff"]
    return np.column_stack(cols), names


# ---------------------------------------------------------------------------
# NHL box scores (2026-27, settles Dec 2026 real Kalshi legs; box team priors)
# ---------------------------------------------------------------------------
def norm_last(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def parse_name(nm):
    parts = str(nm).split()
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", norm_last(parts[0])
    return norm_last(parts[0])[:1], norm_last(" ".join(parts[1:]))


def load_nhl_box():
    by_date = defaultdict(list)
    team_rows = []
    files = sorted(glob.glob(os.path.join(DATA, "raw", "nhl_box", "*.json")))
    for p in files:
        try:
            d = json.load(open(p, "r"))
        except Exception:
            continue
        gd = d.get("gameDate")
        if not gd:
            continue
        away = d.get("awayTeam", {}).get("abbrev")
        home = d.get("homeTeam", {}).get("abbrev")
        if not away or not home:
            continue
        for side, team, opp, h in (
            ("awayTeam", away, home, 0),
            ("homeTeam", home, away, 1),
        ):
            st = d.get("playerByGameStats", {}).get(side, {}) or {}
            blocks = 0
            for grp in ("forwards", "defense"):
                for pl in st.get(grp, []) or []:
                    if grp in ("forwards", "defense"):
                        nm = pl.get("name", {}).get("default", "")
                        first, last = parse_name(nm)
                        sw = pl.get("sweaterNumber")
                        rec = {
                            "date": gd, "team": team, "opp": opp, "home": h,
                            "pid": str(pl.get("playerId")) if pl.get("playerId") is not None else None,
                            "first": first, "last": last, "sweater": sw,
                            "name": nm, "pts": float(pl.get("points") or 0.0),
                            "goals": float(pl.get("goals") or 0.0),
                            "assists": float(pl.get("assists") or 0.0),
                            "sog": float(pl.get("sog") or 0.0),
                        }
                        by_date[gd].append(rec)
                        blocks += float(pl.get("blockedShots") or 0.0)
            ppga = 0.0
            for gl in st.get("goalies", []) or []:
                ppga += float(gl.get("powerPlayGoalsAgainst") or 0.0)
            side_obj = d.get(side, {})
            opp_side_obj = d.get("homeTeam" if side == "awayTeam" else "awayTeam", {})
            sog = float(side_obj.get("sog") or 0.0)
            opp_sog = float(opp_side_obj.get("sog") or 0.0)
            team_rows.append({
                "date": gd, "team": team, "opp": opp,
                "blocks": blocks, "ppga": ppga,
                "sog_for": sog, "sog_against": opp_sog,
                "block_rate_proxy": blocks / max(blocks + opp_sog, 1.0),
            })
    tg = pd.DataFrame(team_rows)
    if len(tg):
        tg = tg.sort_values(["date", "team"]).reset_index(drop=True)
    return by_date, tg


def box_prior_zscores(box_tg, dates):
    """Cross-team z of prior-last-10 box defense proxies for each date."""
    out = {}
    if box_tg is None or len(box_tg) == 0:
        return out
    teams = sorted(box_tg["team"].unique())
    metrics = {"block": "block_rate_proxy", "ppga": "ppga", "soga": "sog_against"}
    for d in dates:
        prior = box_tg[box_tg["date"] < d]
        vals = {k: {} for k in metrics}
        for tm in teams:
            sub = prior[prior["team"] == tm].tail(10)
            if len(sub) == 0:
                continue
            for k, col in metrics.items():
                vals[k][tm] = float(sub[col].mean())
        res = {}
        for k in metrics:
            arr = np.array(list(vals[k].values()), float)
            if len(arr) < 5:
                continue
            mu, sd = float(arr.mean()), float(arr.std())
            sd = sd if sd > 1e-9 else 1.0
            for tm, v in vals[k].items():
                res.setdefault(tm, {})[k] = float((v - mu) / sd)
        out[d] = res
    return out


def build_nhl_legs_from_box(box_by_date, box_tg):
    """Build strict and supplemental Dec-2026 real-ask NHL points legs."""
    aliases = {"LAK": ["lak", "la"], "NJD": ["njd", "nj"], "SJS": ["sjs", "sj"],
               "TBL": ["tbl", "tb"], "WSH": ["wsh", "was"], "VGK": ["vgk"]}
    mon = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
           "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}

    def event_date(ev):
        m = re.match(r"(\d{2})([A-Z]{3})(\d{2})", str(ev))
        if not m or m.group(2) not in mon:
            return None
        return f"20{int(m.group(1)):02d}-{mon[m.group(2)]:02d}-{int(m.group(3)):02d}"

    def team_match(key, team):
        return any(key.startswith(a) for a in aliases.get(team, [team.lower()]))

    # ---- strict: real_kalshi_combos Dec-2026 NHL points legs ----
    raw_legs = []
    with open(os.path.join(DATA, "real_kalshi_combos.jsonl"), "r") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            pa = str(r.get("placed_at", ""))
            if pa[:7] != "2026-12":
                continue
            slate = r.get("slate_date") or pa[:10]
            for lg in r.get("legs", []) or []:
                if str(lg.get("sport")).upper() != "NHL":
                    continue
                if "PTS" not in str(lg.get("series", "")).upper():
                    continue
                raw_legs.append({
                    "slate": str(slate), "ticker": lg.get("ticker"),
                    "side": str(lg.get("side", "")).lower(),
                    "ask": lg.get("ask"), "bid": lg.get("bid"),
                    "player": lg.get("player"), "title": lg.get("title"),
                    "is_live": bool(lg.get("is_live", False)),
                })
    strict_rows = []
    strict_seen = set()
    for r in raw_legs:
        if r["side"] not in ("yes", "no"):
            continue
        try:
            ask = float(r["ask"]); bid = float(r["bid"])
        except Exception:
            continue
        if not (np.isfinite(ask) and np.isfinite(bid)):
            continue
        if ask <= 0 or ask >= 1 or bid < 0 or bid > 1:
            continue
        if (ask - bid) > 0.05 + 1e-9:
            continue
        if r["is_live"]:
            continue
        parts = str(r["ticker"]).split("-")
        ev = parts[1] if len(parts) > 1 else ""
        plpart = parts[2] if len(parts) > 2 else ""
        d = event_date(ev) or r["slate"]
        if d.startswith(BAD_DATE_PREFIXES):
            continue
        m_t = re.search(r"(\d+)\s*\+", str(r["title"] or ""))
        k = int(m_t.group(1)) if m_t else None
        if k is None:
            m_tk = re.search(r"(\d+)$", str(r["ticker"]))
            k = int(m_tk.group(1)) if m_tk else None
        if k is None:
            continue
        sw_m = re.search(r"(\d+)$", plpart)
        sw = int(sw_m.group(1)) if sw_m else None
        first, last = parse_name(r["player"])
        cands = [pl for pl in box_by_date.get(d, []) if pl["last"] == last and pl["first"] == first]
        if len(cands) > 1 and sw is not None:
            c2 = [c for c in cands if c["sweater"] == sw]
            if c2:
                cands = c2
        if len(cands) > 1:
            c2 = [c for c in cands if team_match(str(plpart).lower(), c["team"])]
            if c2:
                cands = c2
        if len(cands) != 1:
            continue
        pl = cands[0]
        dedup_key = (r["ticker"], r["side"])
        if dedup_key in strict_seen:
            continue
        strict_seen.add(dedup_key)
        y_yes = 1.0 if pl["pts"] >= k else 0.0
        hit_side = y_yes if r["side"] == "yes" else 1.0 - y_yes
        strict_rows.append({
            "panel": "strict_real_kalshi_dec2026", "date": d, "gid": str(r["ticker"]).split("-")[1],
            "ticker": r["ticker"], "pid": pl["pid"], "team": pl["team"], "opp": pl["opp"],
            "home": pl["home"], "side": r["side"], "ask": ask, "bid": bid,
            "spread": ask - bid, "line": float(k), "k": int(k),
            "y_yes": y_yes, "hit_side": hit_side, "source_hit": None,
            "actual_pts": pl["pts"], "player": r["player"],
        })

    # ---- supplemental: fs_parlay_forward_legs Dec-2026 NHL points ----
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fp = fw[(fw["sport"] == "NHL") & (fw["season"] == "2026-27-Dec")
            & (fw["market"] == "points")].copy()
    fw_rows = []
    for r in fp.itertuples():
        d = str(r.date)
        if d.startswith(BAD_DATE_PREFIXES):
            continue
        try:
            ask = float(r.ask)
        except Exception:
            continue
        if not np.isfinite(ask) or ask <= 0 or ask >= 1:
            continue
        side = str(r.side).lower()
        if side not in ("yes", "no"):
            continue
        rawkey = str(r.player_key).lower()
        key = re.sub(r"\d+$", "", rawkey)
        sw_m = re.search(r"(\d+)$", rawkey)
        sw = int(sw_m.group(1)) if sw_m else None
        cands = [pl for pl in box_by_date.get(d, [])
                 if key.endswith(pl["last"]) and len(key) >= len(pl["last"]) + 1
                 and key[-len(pl["last"]) - 1] == pl["first"]]
        if len(cands) > 1 and sw is not None:
            c2 = [c for c in cands if c["sweater"] == sw]
            if c2:
                cands = c2
        if len(cands) > 1:
            c2 = [c for c in cands if team_match(key, c["team"])]
            if c2:
                cands = c2
        if len(cands) != 1:
            continue
        pl = cands[0]
        k = int(round(float(r.line)))
        y_yes = 1.0 if pl["pts"] >= k else 0.0
        hit_side = y_yes if side == "yes" else 1.0 - y_yes
        fw_rows.append({
            "panel": "supplemental_forward_dec2026", "date": d, "gid": str(r.gid),
            "ticker": getattr(r, "player_key", ""), "pid": pl["pid"], "team": pl["team"],
            "opp": pl["opp"], "home": pl["home"], "side": side, "ask": ask, "bid": np.nan,
            "spread": np.nan, "line": float(k), "k": int(k), "y_yes": y_yes,
            "hit_side": hit_side, "source_hit": int(r.hit),
            "actual_pts": pl["pts"], "player": str(r.entity),
        })
    audit = {
        "strict_real_kalshi_dec2026_nhl_points_raw": int(len(raw_legs)),
        "strict_after_spread05_live_date_dedup_dnp_match": int(len(strict_rows)),
        "strict_dates": sorted(set(x["date"] for x in strict_rows)),
        "supplemental_forward_points_raw": int(len(fp)),
        "supplemental_forward_matched_box_non_dnp": int(len(fw_rows)),
        "supplemental_dates": sorted(set(x["date"] for x in fw_rows)),
        "supplemental_hit_mismatch_vs_source": int(sum(
            1 for x in fw_rows if x["source_hit"] is not None and int(x["hit_side"]) != x["source_hit"])),
        "note": ("Strict panel enforces stored bid/ask spread<=0.05, non-live, DNP/missing-box exclusion, "
                 "and exact ceil fee. Supplemental forward panel has ask==fair and no bid/spread column; "
                 "it is reported separately and cannot earn EDGE."),
    }
    return pd.DataFrame(strict_rows), pd.DataFrame(fw_rows), audit


def build_forward_raw_features(legs_df, ds, box_tg, builder):
    """Attach raw prior features (same columns as historical contracts) for each leg.
    Features use only dataset rows with date < leg date. Output has raw columns for builder.transform.
    """
    if legs_df is None or len(legs_df) == 0:
        return None
    dates = sorted(legs_df["date"].unique())
    box_z = box_prior_zscores(box_tg, dates)
    ds_sorted = ds.sort_values(["pid", "date"]) if "pid" in ds.columns else ds
    # index player rows by pid for quick tail lookup
    by_pid = {pid: g for pid, g in ds_sorted.groupby("pid")}
    by_team = {tm: g for tm, g in ds_sorted.sort_values("date").groupby("team")}
    rows = []
    for r in legs_df.itertuples():
        d = str(r.date)
        pid = str(r.pid)
        opp = str(r.opp)
        pcols = {c: np.nan for c in ("toi_prior", "pp_share_prior", "pp_unit_share_prior",
                                     "point_rate60_prior", "sog_rate60_prior")}
        g = by_pid.get(pid)
        if g is not None:
            sub = g[g["date"] < d]
            if len(sub):
                last = sub.iloc[-1]
                for c in pcols:
                    pcols[c] = last.get(c, np.nan)
        opp_cols = {"team_sog_a10": np.nan, "block_rate": np.nan, "ppg_against": np.nan}
        tg = by_team.get(opp)
        if tg is not None:
            sub = tg[tg["date"] < d]
            if len(sub):
                last = sub.iloc[-1]
                for c in opp_cols:
                    opp_cols[c] = last.get(c, np.nan)
        bz = box_z.get(d, {}).get(opp, {})
        # fill missing 2026-27 rolling defense features with box cross-team z mapped to train scale
        if not np.isfinite(opp_cols["team_sog_a10"]):
            z = bz.get("soga", 0.0)
            opp_cols["team_sog_a10"] = builder.def_means["opp_team_sog_a10"] + builder.def_sds["opp_team_sog_a10"] * z
        if not np.isfinite(opp_cols["block_rate"]):
            z = bz.get("block", 0.0)
            opp_cols["block_rate"] = builder.def_means["opp_block_rate"] + builder.def_sds["opp_block_rate"] * z
        if not np.isfinite(opp_cols["ppg_against"]):
            z = bz.get("ppga", 0.0)
            opp_cols["ppg_against"] = builder.pk_mu + builder.pk_sd * z
        rows.append({
            "date": d, "gid": r.gid, "pid": pid, "team": r.team, "opp": opp,
            "home": float(r.home),
            "toi_prior": pcols["toi_prior"], "pp_share_prior": pcols["pp_share_prior"],
            "pp_unit_share_prior": pcols["pp_unit_share_prior"],
            "point_rate60_prior": pcols["point_rate60_prior"],
            "sog_rate60_prior": pcols["sog_rate60_prior"],
            "opp_team_sog_a10": opp_cols["team_sog_a10"],
            "opp_block_rate": opp_cols["block_rate"],
            "opp_ppg_against": opp_cols["ppg_against"],
        })
    feat = pd.DataFrame(rows)
    return feat


# ---------------------------------------------------------------------------
# NFL team defense causal features from weekly box / PBP / snap counts
# ---------------------------------------------------------------------------
def build_nfl_team_defense():
    wcols = ["season", "week", "game_id", "team", "opponent_team", "position", "season_type",
             "targets", "receiving_air_yards", "def_sacks", "def_qb_hits",
             "def_pass_defended", "def_interceptions", "def_tackles_for_loss"]
    ws = []
    for f in sorted(glob.glob(os.path.join(DATA, "raw", "nfl_week_*.csv"))):
        d = pd.read_csv(f, usecols=lambda c: c in wcols)
        if "season_type" in d.columns:
            d = d[d["season_type"].astype(str).str.upper() == "REG"].copy()
        ws.append(d)
    w = pd.concat(ws, ignore_index=True)
    w["game_id"] = w["game_id"].astype(str)
    w["position"] = w["position"].astype(str).str.upper()

    def pos_group(p):
        if p == "WR":
            return "WR"
        if p == "TE":
            return "TE"
        if p in ("RB", "FB", "HB"):
            return "RB"
        return "OTHER"

    w["pos_group"] = [pos_group(p) for p in w["position"]]
    games = pd.read_csv(os.path.join(DATA, "raw", "nfl_games.csv"),
                        usecols=["game_id", "season", "week", "gameday", "home_team", "away_team"])
    games["game_id"] = games["game_id"].astype(str)
    games["date"] = pd.to_datetime(games["gameday"]).dt.strftime("%Y-%m-%d")
    w = w.merge(games[["game_id", "date"]].drop_duplicates("game_id"), on="game_id", how="left")
    # defensive box aggregates by (game, defense team)
    def_agg = w.groupby(["game_id", "team"]).agg(
        def_sacks=("def_sacks", "sum"), def_qb_hits=("def_qb_hits", "sum"),
        def_pass_defended=("def_pass_defended", "sum"),
        def_interceptions=("def_interceptions", "sum"),
        def_tfl=("def_tackles_for_loss", "sum"),
        season=("season", "first"), week=("week", "first"), date=("date", "first"),
    ).reset_index()
    # targets / air yards allowed by defense team and offensive position group
    off = w[w["pos_group"].isin(["WR", "TE", "RB"])].copy()
    tgt = off.pivot_table(index=["game_id", "opponent_team"], columns="pos_group",
                          values="targets", aggfunc="sum", fill_value=0.0).reset_index()
    air = off.pivot_table(index=["game_id", "opponent_team"], columns="pos_group",
                          values="receiving_air_yards", aggfunc="sum", fill_value=0.0).reset_index()
    tot = off.groupby(["game_id", "opponent_team"])["targets"].sum().reset_index().rename(columns={"targets": "total_targets"})
    allowed = tgt.rename(columns={"opponent_team": "team"}).merge(
        air.rename(columns={"opponent_team": "team"}), on=["game_id", "team"], how="outer", suffixes=("_t", "_a"))
    allowed = allowed.merge(tot.rename(columns={"opponent_team": "team"}), on=["game_id", "team"], how="left")
    for grp in ("WR", "TE", "RB"):
        tc = f"{grp}_t" if f"{grp}_t" in allowed.columns else grp
        ac = f"{grp}_a" if f"{grp}_a" in allowed.columns else grp
        allowed[f"{grp.lower()}_targets"] = allowed.get(tc, 0.0).fillna(0.0)
        allowed[f"{grp.lower()}_air"] = allowed.get(ac, 0.0).fillna(0.0)
        allowed[f"{grp.lower()}_share"] = np.where(
            allowed["total_targets"].fillna(0.0) > 0,
            allowed[f"{grp.lower()}_targets"] / allowed["total_targets"].replace(0, np.nan), 0.0)
        allowed[f"{grp.lower()}_adot"] = np.where(
            allowed[f"{grp.lower()}_targets"] > 0,
            allowed[f"{grp.lower()}_air"] / allowed[f"{grp.lower()}_targets"].replace(0, np.nan), 0.0)
    allowed = allowed[["game_id", "team", "te_share", "wr_share", "rb_share",
                       "te_adot", "wr_adot", "rb_adot"]]
    # PBP defense row: opponent offense stats against this defense
    pb = []
    for f in sorted(glob.glob(os.path.join(DATA, "raw", "nfl_v2", "v3", "pbp_seasons", "*.csv"))):
        pb.append(pd.read_csv(f))
    pb = pd.concat(pb, ignore_index=True)
    pb["game_id"] = pb["game_id"].astype(str)
    pb = pb.rename(columns={"defteam": "team"})
    pb_agg = pb.groupby(["game_id", "team"]).agg(
        epa_allowed=("epa", "sum"), plays_allowed=("plays", "sum"),
        pass_epa_allowed=("pass_epa", "sum"), pass_plays_allowed=("pass_plays", "sum"),
        dropbacks_allowed=("qb_dropback", "sum"),
    ).reset_index()
    # snap counts defensive personnel shares
    sn = []
    for f in sorted(glob.glob(os.path.join(DATA, "raw", "nfl_v2", "snap_counts_*.csv"))):
        d = pd.read_csv(f, usecols=lambda c: c in ["game_id", "position", "team", "defense_snaps"])
        sn.append(d)
    sn = pd.concat(sn, ignore_index=True)
    sn["game_id"] = sn["game_id"].astype(str)
    sn = sn[sn["defense_snaps"].fillna(0) > 0].copy()

    def def_cat(p):
        p = str(p).upper()
        if p in ("CB", "DB", "FS", "SS", "S", "SAF") or p.startswith("CB") or p.startswith("DB"):
            return "DB"
        if "LB" in p:
            return "LB"
        if p in ("DE", "DT", "NT", "DL") or p.startswith("DE") or p.startswith("DT") or p.startswith("DL"):
            return "DL"
        return "OTHER"

    sn["cat"] = [def_cat(p) for p in sn["position"]]
    snp = sn.pivot_table(index=["game_id", "team"], columns="cat", values="defense_snaps",
                         aggfunc="sum", fill_value=0.0).reset_index()
    for c in ("DB", "LB", "DL"):
        if c not in snp.columns:
            snp[c] = 0.0
    snp["def_total_snaps"] = snp["DB"] + snp["LB"] + snp["DL"]
    for c in ("DB", "LB", "DL"):
        snp[f"{c.lower()}_share"] = np.where(snp["def_total_snaps"] > 0,
                                             snp[c] / snp["def_total_snaps"], np.nan)
    snp = snp[["game_id", "team", "db_share", "lb_share", "dl_share"]]
    tg = def_agg.merge(allowed, on=["game_id", "team"], how="left")
    tg = tg.merge(pb_agg, on=["game_id", "team"], how="left")
    tg = tg.merge(snp, on=["game_id", "team"], how="left")
    tg = tg.sort_values(["date", "game_id", "team"]).reset_index(drop=True)
    db = tg["dropbacks_allowed"].replace(0, np.nan)
    pp = tg["pass_plays_allowed"].replace(0, np.nan)
    tg["raw_pressure_rate"] = (tg["def_sacks"] + tg["def_qb_hits"]) / db
    tg["raw_sack_rate"] = tg["def_sacks"] / db
    tg["raw_hit_rate"] = tg["def_qb_hits"] / db
    tg["raw_pass_epa_per_db"] = tg["pass_epa_allowed"] / db
    tg["raw_pd_rate"] = (tg["def_pass_defended"] + tg["def_interceptions"]) / db
    tg["raw_int_rate"] = tg["def_interceptions"] / db
    raw_cols = ["raw_pressure_rate", "raw_sack_rate", "raw_hit_rate", "raw_pass_epa_per_db",
                "raw_pd_rate", "raw_int_rate", "db_share", "lb_share", "dl_share",
                "te_share", "wr_share", "rb_share", "te_adot", "wr_adot", "rb_adot"]
    for c in raw_cols:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    # league prior means from pre-2023 seasons (strictly before contract panel)
    pre = tg[tg["season"] < 2023]
    league_mean = {c: float(pre[c].mean()) if len(pre) and np.isfinite(pre[c].mean()) else float(tg[c].mean())
                   for c in raw_cols}
    # strictly prior EWMA (span=8) + hierarchical EB shrinkage toward league mean (k=4)
    n_prior = tg.groupby("team").cumcount().astype(float)
    shift_dates = tg["date"].fillna("")
    tg = tg.assign(_n_prior=n_prior).sort_values(["date", "game_id", "team"]).reset_index(drop=True)
    for c in raw_cols:
        ewm = tg.groupby("team")[c].transform(
            lambda x: x.shift(1).ewm(span=8, min_periods=1).mean())
        prior_ewm = ewm.fillna(league_mean[c])
        kk = 4.0
        tg["prior_" + c] = (tg["_n_prior"] * prior_ewm + kk * league_mean[c]) / (tg["_n_prior"] + kk)
    tg["date"] = tg["date"].fillna("")
    audit = {
        "weekly_rows_reg": int(len(w)),
        "team_game_rows": int(len(tg)),
        "seasons": [int(x) for x in sorted(tg["season"].dropna().unique())],
        "date_min": str(tg["date"].min()), "date_max": str(tg["date"].max()),
        "metrics": raw_cols,
        "league_prior_seasons": "2020-2022",
        "shrinkage": "strictly-prior EWMA span=8 shifted 1 game, EB shrink k=4 toward pre-2023 league mean",
        "unavailable_local_charting": ["blitz_rate", "pressure_rate_charting", "man_vs_zone_rate",
                                      "time_to_throw", "slot_rate", "CB_level_coverage", "routes_run"],
        "proxies": {"pressure": "(def_sacks + def_qb_hits) / opponent dropbacks (box) + pass EPA allowed/dropback (PBP)",
                    "coverage": "(def_pass_defended + def_interceptions)/dropback + DB/LB/DL snap shares (box/snaps)",
                    "matchup_redistribution": "opponent defense prior target share allowed to WR/TE/RB (box)"},
    }
    return tg, audit


class NFLFeatBuilder:
    def __init__(self, train_df):
        self.tr = train_df
        self.raw_def = ["prior_raw_pressure_rate", "prior_raw_sack_rate",
                        "prior_raw_pass_epa_per_db", "prior_raw_pd_rate",
                        "prior_raw_int_rate", "prior_db_share", "prior_dl_share",
                        "prior_te_share", "prior_wr_share", "prior_rb_share"]
        self.means = {}
        self.sds = {}
        for c in self.raw_def:
            x = train_df[c].to_numpy(float)
            mu = float(np.nanmean(x)) if np.isfinite(np.nanmean(x)) else 0.0
            sd = float(np.nanstd(x)) if np.isfinite(np.nanstd(x)) else 1.0
            self.means[c] = mu
            self.sds[c] = sd if sd > 1e-9 else 1.0
        # depth EB pos means
        self.pos_adot = {}
        self.pos_air = {}
        for grp, sub in train_df.groupby("pos_group"):
            tg = sub["targets_ewm5"].fillna(0.0).to_numpy(float)
            ay = sub["receiving_air_yards_ewm5"].fillna(0.0).to_numpy(float)
            ash = sub["air_yards_share_ewm5"].fillna(0.0).to_numpy(float)
            self.pos_adot[grp] = float(ay.sum() / max(tg.sum(), 1.0))
            w = np.maximum(tg, 1.0)
            self.pos_air[grp] = float(np.sum(w * ash) / np.sum(w)) if len(ash) else 0.0
        all_adot = float(train_df["receiving_air_yards_ewm5"].fillna(0).sum() /
                         max(train_df["targets_ewm5"].fillna(0).sum(), 1.0))
        self.pos_adot["OTHER"] = self.pos_adot.get("OTHER", all_adot)
        self.pos_air["OTHER"] = self.pos_air.get("OTHER", float(train_df["air_yards_share_ewm5"].fillna(0).mean()))
        d_raw = self._depth_raw(train_df)
        self.d_mu = float(np.nanmean(d_raw))
        self.d_sd = float(np.nanstd(d_raw)) if float(np.nanstd(d_raw)) > 1e-9 else 1.0
        # rush volume latent scaler for secondary model
        r = np.log1p(np.maximum(train_df["carries_ewm5"].fillna(0.0).to_numpy(float), 0.0))
        self.rush_mu = float(np.mean(r))
        self.rush_sd = float(np.std(r)) if float(np.std(r)) > 1e-9 else 1.0

    def _z(self, df, c):
        x = df[c].to_numpy(float)
        x = np.where(np.isfinite(x), x, self.means[c])
        return np.clip((x - self.means[c]) / self.sds[c], -8.0, 8.0)

    def _depth_raw(self, df):
        tg = df["targets_ewm5"].fillna(0.0).to_numpy(float)
        ay = df["receiving_air_yards_ewm5"].fillna(0.0).to_numpy(float)
        ash = df["air_yards_share_ewm5"].fillna(0.0).to_numpy(float)
        grp = df["pos_group"].astype(str).to_numpy()
        pa = np.array([self.pos_adot.get(g, self.pos_adot["OTHER"]) for g in grp])
        pa_air = np.array([self.pos_air.get(g, self.pos_air["OTHER"]) for g in grp])
        k = 8.0
        adot_eb = (ay + k * pa) / (tg + k)
        air_eb = (tg * ash + k * pa_air) / (tg + k)
        mu_a, sd_a = float(np.nanmean(adot_eb)), float(np.nanstd(adot_eb)) or 1.0
        mu_s, sd_s = float(np.nanmean(air_eb)), float(np.nanstd(air_eb)) or 1.0
        return 0.7 * np.clip((adot_eb - mu_a) / sd_a, -8, 8) + 0.3 * np.clip((air_eb - mu_s) / sd_s, -8, 8)

    def transform(self, df):
        z_pressure = np.mean(np.vstack([
            self._z(df, "prior_raw_pressure_rate"),
            self._z(df, "prior_raw_sack_rate"),
            -self._z(df, "prior_raw_pass_epa_per_db"),
        ]), axis=0)
        z_coverage = np.mean(np.vstack([
            self._z(df, "prior_raw_pd_rate"),
            self._z(df, "prior_raw_int_rate"),
            self._z(df, "prior_db_share"),
            -self._z(df, "prior_dl_share"),
        ]), axis=0)
        # re-standardize composites on train row distribution
        P = np.clip(z_pressure, -8, 8)
        C = np.clip(z_coverage, -8, 8)
        d = np.clip((self._depth_raw(df) - self.d_mu) / self.d_sd, -8, 8)
        te_s = self._z(df, "prior_te_share")
        wr_s = self._z(df, "prior_wr_share")
        rb_s = self._z(df, "prior_rb_share")
        return {"d": d, "P": P, "C": C,
                "is_te": df["is_te"].to_numpy(float),
                "is_wr": df["is_wr"].to_numpy(float),
                "is_rb": df["is_rb"].to_numpy(float),
                "is_qb": df["is_qb"].to_numpy(float),
                "te_share": te_s, "wr_share": wr_s, "rb_share": rb_s,
                "u_rush": np.clip((np.log1p(np.maximum(df["carries_ewm5"].fillna(0.0).to_numpy(float), 0.0))
                                   - self.rush_mu) / self.rush_sd, -8, 8)}


def nfl_design(feat, variant):
    d, P, C = feat["d"], feat["P"], feat["C"]
    te, wr, rb = feat["is_te"], feat["is_wr"], feat["is_rb"]
    cols = [d * P, d * C, te * P, rb * P, wr * C]
    names = ["depth_pressure", "depth_coverage", "te_pressure", "rb_pressure", "wr_coverage"]
    if variant in ("nfl_matchup", "nfl_full"):
        cols += [te * feat["te_share"], wr * feat["wr_share"], rb * feat["rb_share"]]
        names += ["te_opp_te_share", "wr_opp_wr_share", "rb_opp_rb_share"]
    if variant == "nfl_full":
        cols += [d, te * C, rb * C]
        names += ["depth_main", "te_coverage", "rb_coverage"]
    return np.column_stack(cols), names


def nfl_rush_design(feat):
    u, P, C = feat["u_rush"], feat["P"], feat["C"]
    rb, qb = feat["is_rb"], feat["is_qb"]
    cols = [u * P, u * C, rb * P, rb * C, qb * P]
    names = ["rushvol_pressure", "rushvol_coverage", "rb_pressure", "rb_coverage", "qb_pressure"]
    return np.column_stack(cols), names


# ---------------------------------------------------------------------------
# Model evaluation helpers
# ---------------------------------------------------------------------------
def evaluate_fold_predictions(pred_df, variant_cols, sport, fold_name, stats_tests,
                              include_in_primary=True, family_prefix="primary_scoring"):
    df = pred_df.copy()
    df["y"] = df["y"].astype(float)
    df["market_p"] = df["market_p"].astype(float)
    boot = cluster_boot_metric_deltas(df, variant_cols, B=B_BOOT, seed=SEED + hash(fold_name) % 1000)
    model_results = []
    for v in variant_cols:
        rec = {"sport": sport, "fold": fold_name, "variant": v, "n": int(len(df)),
               "n_games": int(df["gid"].nunique()), "n_dates": int(df["date"].nunique())}
        for metric in ("brier", "logloss"):
            m = boot[v][metric]
            rec[f"{metric}_market"] = m["metric_market"]
            rec[f"{metric}_model"] = m["metric_model"]
            rec[f"d{metric}_vs_market"] = m["delta"]
            rec[f"d{metric}_game_ci"] = m["game_ci"]
            rec[f"d{metric}_date_ci"] = m["date_ci"]
            rec[f"d{metric}_p_game"] = m["p_game"]
            rec[f"d{metric}_p_date"] = m["p_date"]
            rec[f"d{metric}_p_cons"] = m["p_cons"]
            if include_in_primary:
                stats_tests.append({
                    "test": f"{sport}:{fold_name}:{v}:{metric}",
                    "family": family_prefix, "sport": sport, "fold": fold_name,
                    "variant": v, "statistic": metric,
                    "n": int(len(df)), "estimate": m["delta"],
                    "game_ci": m["game_ci"], "date_ci": m["date_ci"],
                    "p_value": m["p_cons"],
                    "p_game": m["p_game"], "p_date": m["p_date"],
                })
        model_results.append(rec)
    return model_results


def evaluate_roi_fold(pred_df, variant_cols, sport, fold_name, stats_tests,
                      threshold=0.02, include_in_primary_roi=True):
    out = []
    for v in variant_cols:
        rec = roi_historical_proxy(pred_df, v, threshold=threshold, fee_rate=0.07)
        rec.update({"sport": sport, "fold": fold_name, "variant": v,
                    "slice": fold_name, "price_source": "sportsbook_reciprocal_proxy"})
        out.append(rec)
        if include_in_primary_roi:
            stats_tests.append({
                "test": f"{sport}:{fold_name}:{v}:roi_proxy_taker",
                "family": "primary_roi_proxy", "sport": sport, "fold": fold_name,
                "variant": v, "statistic": "roi_proxy_taker",
                "n": rec["n_sel"], "estimate": rec["roi"],
                "game_ci": rec["game_ci"], "date_ci": rec["date_ci"],
                "p_value": rec["p_cons"],
            })
    return out


# ---------------------------------------------------------------------------
# NHL folds
# ---------------------------------------------------------------------------
def run_nhl(contracts, ds):
    log("NHL: building hierarchical latent features and running folds")
    stats_tests = []
    model_results = []
    roi_results = []
    folds_info = []
    preds_by_fold = {}
    feature_audit = {}
    for fold_name, train_seasons, test_season in NHL_FOLDS:
        tr_all = contracts[contracts["season"].isin(train_seasons)].copy()
        te_all = contracts[contracts["season"] == test_season].copy()
        overlap = len(set(tr_all["gid"].astype(str)) & set(te_all["gid"].astype(str)))
        assert overlap == 0, f"NHL gid overlap {fold_name}: {overlap}"
        assert str(tr_all["date"].max()) < str(te_all["date"].min()), f"NHL chronology {fold_name}"
        train_ds = ds[ds["season"].isin(train_seasons)].copy()
        te_parts = []
        fit_info = []
        for stat in ("points", "sog"):
            tr = tr_all[tr_all["stat"] == stat].copy()
            te = te_all[te_all["stat"] == stat].copy()
            if len(te) == 0:
                continue
            builder = NHLFeatBuilder(tr, train_ds, stat)
            ftr = builder.transform(tr)
            fte = builder.transform(te)
            off_tr = logit(tr["market_p"].to_numpy(float))
            off_te = logit(te["market_p"].to_numpy(float))
            y_tr = tr["y"].to_numpy(float)
            te = te.copy()
            for v in NHL_VARIANTS:
                Xtr, names = nhl_design(ftr, v)
                Xte, _ = nhl_design(fte, v)
                p, mdl = fit_predict_variant(Xtr, y_tr, off_tr, tr["date"].astype(str).to_numpy(),
                                             Xte, off_te, lam=None)
                te[v] = p
                te[f"p_{v}"] = p
                fit_info.append({"fold": fold_name, "stat": stat, "variant": v,
                                 "n_train": int(len(tr)), "n_test": int(len(te)),
                                 "n_features": len(names), "lambda_selected": mdl["lam"]})
            feature_audit.setdefault(fold_name, {})[stat] = builder.audit
            te["fold"] = fold_name
            te["test_season"] = test_season
            te_parts.append(te)
        te_pred = pd.concat(te_parts, ignore_index=True).sort_values(["date", "gid", "pid", "stat", "line"]).reset_index(drop=True)
        preds_by_fold[fold_name] = te_pred
        folds_info.append({
            "sport": "NHL", "fold": fold_name, "train_seasons": train_seasons,
            "test_season": test_season, "n_train": int(len(tr_all)), "n_test": int(len(te_all)),
            "n_train_games": int(tr_all["gid"].nunique()), "n_test_games": int(te_all["gid"].nunique()),
            "n_test_dates": int(te_all["date"].nunique()), "train_max_date": str(tr_all["date"].max()),
            "test_min_date": str(te_all["date"].min()), "test_max_date": str(te_all["date"].max()),
            "gid_overlap": int(overlap), "fit_info": fit_info,
        })
        inc = fold_name in ("F1", "F2")
        model_results += evaluate_fold_predictions(te_pred, NHL_VARIANTS, "NHL", fold_name,
                                                   stats_tests, include_in_primary=inc)
        if inc:
            roi_results += evaluate_roi_fold(te_pred, NHL_VARIANTS, "NHL", fold_name, stats_tests,
                                             threshold=0.02, include_in_primary_roi=True)
        else:
            # F3 descriptive ROI, not in primary family
            roi_results += evaluate_roi_fold(te_pred, NHL_VARIANTS, "NHL", fold_name, stats_tests,
                                             threshold=0.02, include_in_primary_roi=False)
    return preds_by_fold, folds_info, model_results, roi_results, stats_tests, feature_audit


# ---------------------------------------------------------------------------
# NFL folds
# ---------------------------------------------------------------------------
def prep_nfl_contracts(tg):
    df = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"))
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df[~df["date"].str.startswith(BAD_DATE_PREFIXES)].copy()
    df["y"] = df["y"].astype(float)
    df["market_p"] = df["market_p"].astype(float).clip(1e-6, 1 - 1e-6)
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].astype(str)
    df["opponent"] = df["opponent"].astype(str)
    # position group
    pg = np.where(df["is_te"].to_numpy(float) >= 0.5, "TE",
                  np.where(df["is_wr"].to_numpy(float) >= 0.5, "WR",
                           np.where(df["is_rb"].to_numpy(float) >= 0.5, "RB", "OTHER")))
    df["pos_group"] = pg
    # merge opponent defense prior features (tg row for gid+team already strictly prior)
    tg2 = tg.copy()
    tg2["game_id"] = tg2["game_id"].astype(str)
    tg2["team"] = tg2["team"].astype(str)
    keep = ["game_id", "team"] + [c for c in tg2.columns if c.startswith("prior_")]
    merged = df.merge(tg2[keep].rename(columns={"game_id": "gid", "team": "opponent"}),
                      on=["gid", "opponent"], how="left")
    merge_cov = float(merged["prior_raw_pressure_rate"].notna().mean())
    return merged, {"nfl_contract_rows": int(len(df)), "def_merge_coverage": merge_cov}


def run_nfl(nfl, primary_tests, secondary_tests):
    log("NFL: building causal pressure/coverage proxies and running folds")
    model_results = []
    roi_results = []
    folds_info = []
    preds_by_fold = {}
    secondary_model_results = []
    feature_audit = {}
    for fold_name, train_seasons, test_season in NFL_FOLDS:
        tr_all = nfl[nfl["season"].isin(train_seasons)].copy()
        te_all = nfl[nfl["season"] == test_season].copy()
        overlap = len(set(tr_all["gid"].astype(str)) & set(te_all["gid"].astype(str)))
        assert overlap == 0, f"NFL gid overlap {fold_name}: {overlap}"
        assert str(tr_all["date"].max()) < str(te_all["date"].min()), f"NFL chronology {fold_name}"
        # primary receiving markets
        te_parts = []
        fit_info = []
        for market in RECEIVING_MARKETS:
            tr = tr_all[tr_all["market"] == market].copy()
            te = te_all[te_all["market"] == market].copy()
            if len(te) == 0:
                continue
            builder = NFLFeatBuilder(tr)
            ftr = builder.transform(tr)
            fte = builder.transform(te)
            off_tr = logit(tr["market_p"].to_numpy(float))
            off_te = logit(te["market_p"].to_numpy(float))
            y_tr = tr["y"].to_numpy(float)
            te = te.copy()
            for v in NFL_VARIANTS:
                Xtr, names = nfl_design(ftr, v)
                Xte, _ = nfl_design(fte, v)
                p, mdl = fit_predict_variant(Xtr, y_tr, off_tr, tr["date"].astype(str).to_numpy(),
                                             Xte, off_te, lam=None)
                te[v] = p
                te[f"p_{v}"] = p
                fit_info.append({"fold": fold_name, "market": market, "variant": v,
                                 "n_train": int(len(tr)), "n_test": int(len(te)),
                                 "n_features": len(names), "lambda_selected": mdl["lam"]})
            te["fold"] = fold_name
            te["test_season"] = test_season
            te_parts.append(te)
            feature_audit.setdefault(fold_name, {})[market] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "def_merge_coverage": float(tr["prior_raw_pressure_rate"].notna().mean()),
            }
        te_pred = pd.concat(te_parts, ignore_index=True).sort_values(["date", "gid", "pid", "market", "line"]).reset_index(drop=True)
        preds_by_fold[fold_name] = te_pred
        folds_info.append({
            "sport": "NFL", "fold": fold_name, "train_seasons": [str(x) for x in train_seasons],
            "test_season": str(test_season), "n_train": int(len(tr_all[tr_all["market"].isin(RECEIVING_MARKETS)])),
            "n_test": int(len(te_all[te_all["market"].isin(RECEIVING_MARKETS)])),
            "n_train_games": int(tr_all["gid"].nunique()),
            "n_test_games": int(te_all["gid"].nunique()),
            "n_test_dates": int(te_all["date"].nunique()),
            "train_max_date": str(tr_all["date"].max()),
            "test_min_date": str(te_all["date"].min()),
            "test_max_date": str(te_all["date"].max()),
            "gid_overlap": int(overlap), "fit_info": fit_info,
        })
        model_results += evaluate_fold_predictions(te_pred, NFL_VARIANTS, "NFL_receiving",
                                                   fold_name, primary_tests, include_in_primary=True)
        roi_results += evaluate_roi_fold(te_pred, NFL_VARIANTS, "NFL_receiving", fold_name,
                                         primary_tests, threshold=0.02, include_in_primary_roi=True)
        # secondary rush market tactical variant
        tr_r = tr_all[tr_all["market"] == RUSH_MARKET].copy()
        te_r = te_all[te_all["market"] == RUSH_MARKET].copy()
        if len(te_r) > 0:
            br = NFLFeatBuilder(tr_r)
            ftr_r = br.transform(tr_r)
            fte_r = br.transform(te_r)
            Xtr, names = nfl_rush_design(ftr_r)
            Xte, _ = nfl_rush_design(fte_r)
            p, mdl = fit_predict_variant(Xtr, tr_r["y"].to_numpy(float),
                                         logit(tr_r["market_p"].to_numpy(float)),
                                         tr_r["date"].astype(str).to_numpy(),
                                         Xte, logit(te_r["market_p"].to_numpy(float)), lam=None)
            te_r = te_r.copy()
            te_r["nfl_rush_tactical"] = p
            te_r["p_nfl_rush_tactical"] = p
            te_r["fold"] = fold_name
            te_r["test_season"] = test_season
            mr = evaluate_fold_predictions(te_r, ["nfl_rush_tactical"], "NFL_rush", fold_name,
                                           secondary_tests, include_in_primary=True,
                                           family_prefix="secondary_rush")
            secondary_model_results += mr
            rr = evaluate_roi_fold(te_r, ["nfl_rush_tactical"], "NFL_rush", fold_name,
                                   secondary_tests, threshold=0.02, include_in_primary_roi=False)
            roi_results += rr
            for rec in rr:
                if rec.get("roi") is not None:
                    secondary_tests.append({
                        "test": f"NFL_rush:{fold_name}:nfl_rush_tactical:roi_proxy_taker",
                        "family": "secondary_rush", "sport": "NFL_rush", "fold": fold_name,
                        "variant": "nfl_rush_tactical", "statistic": "roi_proxy_taker",
                        "n": rec.get("n_sel"), "estimate": rec.get("roi"),
                        "game_ci": rec.get("game_ci"), "date_ci": rec.get("date_ci"),
                        "p_value": rec.get("p_cons"),
                    })
            feature_audit.setdefault(fold_name, {})[RUSH_MARKET] = {
                "n_train": int(len(tr_r)), "n_test": int(len(te_r)), "lambda": mdl["lam"]}
    return preds_by_fold, folds_info, model_results, roi_results, secondary_model_results, secondary_tests, feature_audit


# ---------------------------------------------------------------------------
# Zero-refit Dec-2026 real Kalshi panel + forward supplemental
# ---------------------------------------------------------------------------
def run_dec2026_real_kalshi(contracts, ds, box_by_date, box_tg):
    log("Dec-2026 real Kalshi panel: building leg predictions zero-refit")
    strict, supp, leg_audit = build_nhl_legs_from_box(box_by_date, box_tg)
    # Fit points model on all historical seasons 2023-24..2025-26 (zero refit)
    train_seasons = ["2023-24", "2024-25", "2025-26"]
    tr = contracts[(contracts["season"].isin(train_seasons)) & (contracts["stat"] == "points")].copy()
    train_ds = ds[ds["season"].isin(train_seasons)].copy()
    builder = NHLFeatBuilder(tr, train_ds, "points")
    ftr = builder.transform(tr)
    off_tr = logit(tr["market_p"].to_numpy(float))
    y_tr = tr["y"].to_numpy(float)
    dates_tr = tr["date"].astype(str).to_numpy()
    models = {}
    for v in NHL_VARIANTS:
        Xtr, names = nhl_design(ftr, v)
        lam, lam_diag = select_lambda(Xtr, y_tr, off_tr, dates_tr)
        beta = fit_offset_logit(Xtr, y_tr, off_tr, lam)
        models[v] = {"beta": beta, "names": names, "lam": lam, "lambda_cv": lam_diag}
    results = {}
    for panel_name, ldf in (("strict_real_kalshi_dec2026", strict), ("supplemental_forward_dec2026", supp)):
        if ldf is None or len(ldf) == 0:
            results[panel_name] = {"n": 0, "note": "no matched legs"}
            continue
        rawf = build_forward_raw_features(ldf, ds, box_tg, builder)
        feat = builder.transform(rawf)
        panel_out = {"n_legs": int(len(ldf)), "dates": sorted(ldf["date"].unique().tolist()),
                     "variants": {}}
        for v in NHL_VARIANTS:
            X, _ = nhl_design(feat, v)
            # Build market yes probability from stored side price and bid/ask:
            ask = ldf["ask"].to_numpy(float)
            bid = ldf["bid"].to_numpy(float)
            side_yes = (ldf["side"].astype(str).str.lower().to_numpy() == "yes")
            # If leg side is NO, ask is NO price; implied YES midpoint = 1 - mid_NO.
            # If side is YES, mid YES = mid_yes directly.
            has_bid = np.isfinite(bid)
            mid_yes = np.where(side_yes, np.where(has_bid, 0.5 * (ask + bid), ask),
                               np.where(has_bid, 1.0 - 0.5 * (ask + bid), 1.0 - ask))
            mid_yes = np.clip(mid_yes, 1e-4, 1 - 1e-4)
            # Model correction from zero-offset fit is not comparable; refit anchored on logit(mid_yes)
            # using same train features/offset impossible without test offsets. Instead use the
            # train-anchored correction: fit a residual model on historical rows with offset
            # logit(market_p) gives beta; apply beta to test features on top of logit(mid_yes).
            p_yes_model = expit(np.clip(logit(mid_yes) + models[v]["beta"][0] + X @ models[v]["beta"][1:],
                                        -20, 20))
            p_yes_model = np.clip(p_yes_model, 1e-6, 1 - 1e-6)
            p_side_model = np.where(side_yes, p_yes_model, 1.0 - p_yes_model)
            p_side_market_mid = np.where(side_yes, mid_yes, 1.0 - mid_yes)
            hit_side = ldf["hit_side"].to_numpy(float)
            fee = fee_exact(ask, 0.07)
            edge = p_side_model - ask
            for sel_name, mask in (
                ("model_selected_edge_gt0", edge > 0.0),
                ("model_selected_edge_gt002", edge > 0.02),
                ("model_selected_net_fee_gt0", p_side_model - ask - fee > 0.0),
                ("all_legs", np.ones(len(ldf), dtype=bool)),
            ):
                if mask.sum() == 0:
                    rec = {"n": 0, "roi": None, "game_ci": [None, None], "date_ci": [None, None],
                           "p_game": None, "p_date": None, "p_cons": None}
                else:
                    profit = hit_side[mask] - ask[mask] - fee[mask]
                    cap = ask[mask] + fee[mask]
                    br = cluster_boot_ratio(profit, cap, ldf["gid"].to_numpy()[mask],
                                            ldf["date"].to_numpy()[mask], B=B_BOOT, seed=SEED + 999)
                    rec = {"n": int(mask.sum()), "roi": br["roi"],
                           "game_ci": br["game_ci"], "date_ci": br["date_ci"],
                           "p_game": br["p_game"], "p_date": br["p_date"],
                           "p_cons": br["p_cons"],
                           "hit_rate": float(np.mean(hit_side[mask])),
                           "mean_ask": float(np.mean(ask[mask]))}
                panel_out["variants"].setdefault(v, {})[sel_name] = rec
            # scoring on leg side: model vs market mid
            bm = float(np.mean(brier_rows(hit_side, p_side_model)))
            bk = float(np.mean(brier_rows(hit_side, p_side_market_mid)))
            llm = float(np.mean(logloss_rows(hit_side, p_side_model)))
            llk = float(np.mean(logloss_rows(hit_side, p_side_market_mid)))
            panel_out["variants"][v]["scoring_side"] = {
                "n": int(len(ldf)), "brier_model": bm, "brier_market_mid": bk,
                "brier_delta": bm - bk, "logloss_model": llm, "logloss_market_mid": llk,
                "logloss_delta": llm - llk,
                "n_dates": int(ldf["date"].nunique()), "n_gids": int(ldf["gid"].nunique()),
            }
        results[panel_name] = panel_out
    # NFL real Kalshi Dec panel status (not settleable locally)
    nfl_raw = 0; nfl_spread_ok = 0
    with open(os.path.join(DATA, "real_kalshi_combos.jsonl"), "r") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if str(r.get("placed_at", ""))[:7] != "2026-12":
                continue
            for lg in r.get("legs", []) or []:
                if str(lg.get("sport")).upper() == "NFL":
                    nfl_raw += 1
                    try:
                        if float(lg.get("ask")) - float(lg.get("bid")) <= 0.05 + 1e-9:
                            nfl_spread_ok += 1
                    except Exception:
                        pass
    results["nfl_dec2026_real_kalshi"] = {
        "n_raw_nfl_dec_legs": int(nfl_raw),
        "n_spread_le_0.05": int(nfl_spread_ok),
        "n_settleable": 0,
        "evaluable": False,
        "reason": ("Dec-2026 real_kalshi_combos NFL slates are 2026-12-17..23 (NFL week 16); "
                   "local data/raw/nfl_box is archived/empty, nfl_week_2026 ends week 15 "
                   "(2026-12-14), fs_nfl_dataset 2026 ends 2026-12-14, and fs_parlay_forward_legs "
                   "has zero NFL rows. No local box outcome exists for those slates."),
    }
    results["leg_audit"] = leg_audit
    results["model_fit"] = {v: {"lambda": models[v]["lam"], "n_features": len(models[v]["names"]),
                                "lambda_cv": models[v]["lambda_cv"]} for v in NHL_VARIANTS}
    return results, strict, supp


# ---------------------------------------------------------------------------
# Report / summary
# ---------------------------------------------------------------------------
def fmt(x, nd=5, pct=False):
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
        return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def write_report(r):
    L = []
    L.append("# FBQ-366: NHL Line/Pair Matching & NFL Coverage/Pressure Tactical Matchup Models")
    L.append("")
    L.append(f"Generated: {r['generated']}. Study: FBQ-366 (Track B #2, CoS-061). Verdict: **{r['verdict']}**")
    L.append("")
    L.append("## 1. Hypothesis, mechanism, and pre-registered design")
    L.append("**NHL:** home-ice last change lets the home coach pick line pairings; top offensive lines/P-K units "
             "face shutdown D-pairs and penalty-kill units asymmetrically home vs away. A hierarchical empirical-Bayes "
             "player offensive latent `u` (blended train-season outcome rate + prior usage/60 composite) interacts "
             "bilinearly with an opponent defensive latent `v` (train-season shots/points allowed EB factor blended "
             "with test-available prior opponent shot-suppression/block composite), separately home and away. "
             "V2 adds power-play unit role x opponent PK-vulnerability, split home/away. V3 adds main role/defense/PK "
             "home differentials.")
    L.append("**NFL:** defensive pressure and coverage profiles interact with offensive target depth and position "
             "(WR/TE/RB). Strictly-prior team-defense hierarchical EWMA/EB proxies built from local box/PBP/snap "
             "tables: pressure latent `P` = mean z(sacks+qb_hits per dropback, sack rate, -pass EPA allowed/dropback); "
             "coverage latent `C` = mean z(pass defends+INTs per dropback, INT rate, DB snap share, -DL snap share). "
             "Player target-depth latent `d` is a hierarchical EB blend of prior aDOT and air-yards share toward "
             "position-group means. V1 interacts d x P, d x C, TE x P, RB x P, WR x C; V2 adds opponent prior "
             "positional target-share redistribution (TE/WR/RB); V3 adds depth and extra position-coverage terms.")
    L.append("**Baselines and fees:** `B1` = closing consensus no-vig market probability `market_p` of the over "
             "contract (rows with `y = actual >= k`). All models are offset logistic anchored on `logit(market_p)` "
             "with L2 ridge selected by train-only chronological inner holdout. Historical ROI uses vig-inclusive "
             "sportsbook reciprocal proxy asks as secondary diagnostics. Real Dec-2026 Kalshi ROI uses exact "
             "`ceil(0.07*p*(1-p)*100)/100` taker fee, stored bid/ask spread<=0.05, non-live, DNP/missing-box exclusion.")
    L.append("**Folds:** NHL F1 2023-24 -> 2024-25, F2 2023-24..2024-25 -> 2025-26, F3 2023-24..2025-26 -> "
             "2026-27 YTD; NFL receiving F1 2023 -> 2024, F2 2023..2024 -> 2025 (F3 unavailable: no 2026 NFL "
             "contract outcomes/prices). Zero gid overlap asserted; Nov 28-29 excluded.")
    L.append("")
    L.append("## 2. Verifiable local field audit (coverage and missing granular fields)")
    fa = r["field_audit"]
    L.append(f"- **NHL local fields used:** contracts/dataset strictly-prior usage (`toi_prior`, `pp_share_prior`, "
             f"`pp_unit_share_prior`, `point_rate60_prior`, `sog_rate60_prior`), pregame opponent defense rolling "
             f"(`opp_team_sog_a10`, `opp_block_rate`, `opp_ppg_against`), home/away, player/team box outcomes for "
             f"EB latent factors (train seasons only). 2026-27 box files: {fa['nhl_box_games']} games "
             f"({fa['nhl_box_date_min']}..{fa['nhl_box_date_max']}).")
    L.append("- **NHL missing locally:** true shift charts, 5v5 on-ice line/pair identities, player-level "
             "on-ice xG/CF outcomes per matchup, exact D-pair deployment, and 2026-27 `ppg_against` coverage "
             "(0% after early season; forward PK term filled from box/game-level PPGA or shrunk to train mean). "
             "Line matching is therefore modeled via player role latent x opponent defensive latent x home/away, "
             "not literal shift-chart pair tracking.")
    L.append(f"- **NFL local fields used:** `nfl_week_*.csv` 2020-2026 ({fa['nfl_weekly_rows']} REG player-week rows) "
             f"defensive box stats (`def_sacks`, `def_qb_hits`, `def_pass_defended`, `def_interceptions`), offensive "
             f"targets/air yards by WR/TE/RB; `pbp_teams` 2020-2026 opponent pass EPA/dropbacks; `snap_counts_*.csv` "
             f"defensive DB/LB/DL snap shares; `fs_nfl_contracts_features` prior target depth/usage.")
    L.append("- **NFL missing locally:** charted blitz rate, charted pressure/hurry rate, man-vs-zone coverage rate, "
             "time-to-throw, route-level slot rate, CB-level coverage, and routes run. These exact charting fields "
             "do not exist in the allowed local files; box/PBP/snap proxies are documented verifiable substitutes, "
             "not charted blitz/coverage labels.")
    L.append("")
    L.append("## 3. Data, folds, and model fits")
    L.append("| Sport | Fold | Train seasons | Test season | n test | test games | test dates | train max | test range | gid overlap |")
    L.append("|---|---|---|---|---:|---:|---:|---|---|---:|")
    for f in r["folds"]:
        L.append(f"| {f['sport']} | {f['fold']} | {', '.join(map(str, f['train_seasons']))} | {f['test_season']} | "
                 f"{f['n_test']} | {f['n_test_games']} | {f['n_test_dates']} | {f['train_max_date']} | "
                 f"{f['test_min_date']}..{f['test_max_date']} | {f['gid_overlap']} |")
    L.append("")
    L.append("### 3.1 OOS Brier / log-loss vs closing market B1 (negative delta = improvement)")
    L.append("| Sport | Fold | Variant | n | Brier model | Brier B1 | dBrier [game CI; date CI] | "
             "dLogLoss [game CI; date CI] |")
    L.append("|---|---|---|---:|---:|---:|---|---|")
    for m in r["model_results"]:
        L.append(f"| {m['sport']} | {m['fold']} | {m['variant']} | {m['n']} | {fmt(m['brier_model'])} | "
                 f"{fmt(m['brier_market'])} | {fmt(m['dbrier_vs_market'])} "
                 f"({ci_str(m['dbrier_game_ci'])}; {ci_str(m['dbrier_date_ci'])}) | "
                 f"{fmt(m['dlogloss_vs_market'])} ({ci_str(m['dlogloss_game_ci'])}; "
                 f"{ci_str(m['dlogloss_date_ci'])}) |")
    L.append("")
    L.append("### 3.2 Secondary rush-market NFL tactical diagnostic")
    L.append("| Sport | Fold | Variant | n | dBrier [game; date] | dLogLoss [game; date] |")
    L.append("|---|---|---|---:|---|---|")
    for m in r["secondary_model_results"]:
        L.append(f"| {m['sport']} | {m['fold']} | {m['variant']} | {m['n']} | "
                 f"{fmt(m['dbrier_vs_market'])} ({ci_str(m['dbrier_game_ci'])}; {ci_str(m['dbrier_date_ci'])}) | "
                 f"{fmt(m['dlogloss_vs_market'])} ({ci_str(m['dlogloss_game_ci'])}; "
                 f"{ci_str(m['dlogloss_date_ci'])}) |")
    L.append("")
    L.append("### 3.3 Historical sportsbook-reciprocal proxy ROI (threshold 0.02, exact taker ceil fee)")
    L.append("| Sport | Fold | Variant | n sel | ROI | game CI | date CI |")
    L.append("|---|---|---|---:|---:|---|---|")
    for x in r["roi_results"]:
        L.append(f"| {x['sport']} | {x['fold']} | {x['variant']} | {x['n_sel']} | {fmt(x['roi'], 4, True)} | "
                 f"{ci_str(x['game_ci'], pct=True)} | {ci_str(x['date_ci'], pct=True)} |")
    L.append("")
    L.append("## 4. Dec-2026 real Kalshi zero-refit check")
    dec = r["dec2026_real_kalshi"]
    la = dec["leg_audit"]
    L.append(f"- NHL strict panel: raw dec NHL points legs={la['strict_real_kalshi_dec2026_nhl_points_raw']}, "
             f"after spread<=0.05/non-live/DNP/match/dedup n={la['strict_after_spread05_live_date_dedup_dnp_match']} "
             f"dates={la['strict_dates']}; settled from `data/raw/nhl_box`; DNP/missing box excluded.")
    for panel_name, label in (("strict_real_kalshi_dec2026", "strict real Kalshi"),
                              ("supplemental_forward_dec2026", "supplemental forward kalshi_ask")):
        po = dec.get(panel_name, {})
        if not po.get("n_legs"):
            L.append(f"- {label}: not evaluable (n=0).")
            continue
        L.append(f"- {label}: n_legs={po['n_legs']} dates={po['dates']}. "
                 f"Zero-refit points model trained on 2023-24..2025-26 only.")
        for v in NHL_VARIANTS:
            vv = po["variants"].get(v, {})
            sc = vv.get("scoring_side", {})
            sel = vv.get("model_selected_edge_gt0", {})
            net = vv.get("model_selected_net_fee_gt0", {})
            allr = vv.get("all_legs", {})
            L.append(f"  - `{v}`: scoring n={sc.get('n')} Brier {fmt(sc.get('brier_model'))} vs mid "
                     f"{fmt(sc.get('brier_market_mid'))}; edge>0 n={sel.get('n')} ROI={fmt(sel.get('roi'),4,True)} "
                     f"dateCI={ci_str(sel.get('date_ci'), pct=True)}; net-fee>0 n={net.get('n')} "
                     f"ROI={fmt(net.get('roi'),4,True)}; all-legs ROI={fmt(allr.get('roi'),4,True)}.")
    nfl_dec = dec.get("nfl_dec2026_real_kalshi", {})
    L.append(f"- NFL Dec-2026 real Kalshi: raw legs={nfl_dec.get('n_raw_nfl_dec_legs')}, "
             f"spread<=0.05={nfl_dec.get('n_spread_le_0.05')}, settleable={nfl_dec.get('n_settleable')}; "
             f"evaluable={nfl_dec.get('evaluable')}. Reason: {nfl_dec.get('reason')}")
    L.append("")
    L.append("## 5. Multiplicity, canonical evaluation, and blind recomputation")
    mu = r["multiplicity"]
    L.append(f"- Primary scoring family (NHL+NFL F1/F2, 3 variants, Brier+logloss): m={mu['primary_n_tests']}, "
             f"BH q<=0.05={mu['primary_n_bh']}, Holm q<=0.05={mu['primary_n_holm']}, "
             f"min BH q={fmt(mu['primary_min_bh'],6)}, min Holm p={fmt(mu['primary_min_holm'],6)}.")
    L.append(f"- Full registered family (all scoring F1/F2/F3, proxy ROI, secondary rush): m={mu['all_n_tests']}, "
             f"BH q<=0.05={mu['all_n_bh']}, Holm q<=0.05={mu['all_n_holm']}, "
             f"min BH q={fmt(mu['all_min_bh'],6)}, min Holm p={fmt(mu['all_min_holm'],6)}.")
    L.append(f"- Frozen evaluator: {len(r['frozen_evaluator'])} variants, all exit zero="
             f"{all(x.get('exit_code')==0 for x in r['frozen_evaluator'])}. Headline: "
             f"{r['frozen_evaluator'][0] if r['frozen_evaluator'] else 'NA'}.")
    bl = r["blind_recompute"]
    L.append(f"- Blind recompute headline exit={bl.get('exit_code')}; result="
             f"{bl.get('result',{}).get('result') if isinstance(bl.get('result'),dict) else bl.get('result')}.")
    L.append("")
    L.append(f"## 6. Verdict: **{r['verdict']}**")
    vg = r["verdict_gates"]
    L.append(f"- EDGE gate met: {vg['edge_gate_met']}; requirements: {vg['edge_requirements']}.")
    L.append(f"- DEPLOYABLE FIX gate met: {vg['deployable_fix_gate_met']}; requirements: "
             f"{vg['deployable_fix_requirements']}.")
    L.append(f"- Candidate variants: deployable={r['deployable_candidates']}, edge={r['edge_candidates']}.")
    L.append("")
    L.append("## 7. Why it missed / limits and next hypothesis")
    L.append(f"- {r['why_missed']}")
    L.append(f"- {r['next_hypothesis']}")
    L.append("")
    L.append("## 8. Five-line verified summary")
    for line in r["five_line_summary"]:
        L.append(line)
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


def main():
    # ---- load shared inputs read-only
    log("Loading contracts/datasets")
    nhl_contracts = load_nhl_contracts()
    nhl_ds = load_nhl_dataset()
    nhl_contracts, nhl_join_audit = attach_nhl_team_opp(nhl_contracts, nhl_ds)
    log("  NHL contracts", nhl_contracts.shape, "join audit", nhl_join_audit)
    tg, nfl_audit = build_nfl_team_defense()
    log("  NFL team defense rows", len(tg), "audit", {k: v for k, v in nfl_audit.items() if k != "metrics"})
    nfl, nfl_join_audit = prep_nfl_contracts(tg)
    log("  NFL contracts", nfl.shape, "join audit", nfl_join_audit)
    box_by_date, box_tg = load_nhl_box()
    log("  NHL box dates", min(box_by_date), max(box_by_date), "games", len(box_tg) // 2)

    # ---- run historical models
    nhl_preds, nhl_folds, nhl_model, nhl_roi, primary_tests, nhl_fit = run_nhl(nhl_contracts, nhl_ds)
    secondary_tests = []
    nfl_preds, nfl_folds, nfl_model, nfl_roi, nfl_secondary_model, secondary_tests, nfl_fit = run_nfl(
        nfl, primary_tests, secondary_tests)
    all_tests = list(primary_tests) + list(secondary_tests)

    # split families for multiplicity
    primary_scoring = [t for t in all_tests if t.get("family") == "primary_scoring"]
    primary_roi = [t for t in all_tests if t.get("family") == "primary_roi_proxy"]
    secondary_fam = [t for t in all_tests if t.get("family") == "secondary_rush"]
    for fam_tests in (all_tests, primary_scoring, primary_roi, secondary_fam):
        if not fam_tests:
            continue
        qs, hs = bh_holm([t.get("p_value") for t in fam_tests])
        for t, q, h in zip(fam_tests, qs, hs):
            t.setdefault("bh_q", []).append(float(q) if np.isfinite(q) else None)
            t.setdefault("holm_p", []).append(float(h) if np.isfinite(h) else None)
    # For primary gate use primary_scoring BH/Holm
    if primary_scoring:
        qps, hps = bh_holm([t.get("p_value") for t in primary_scoring])
        for t, q, h in zip(primary_scoring, qps, hps):
            t["primary_bh_q"] = float(q) if np.isfinite(q) else None
            t["primary_holm_p"] = float(h) if np.isfinite(h) else None
    # all-family q
    if all_tests:
        qa, ha = bh_holm([t.get("p_value") for t in all_tests])
        for t, q, h in zip(all_tests, qa, ha):
            t["all_bh_q"] = float(q) if np.isfinite(q) else None
            t["all_holm_p"] = float(h) if np.isfinite(h) else None
    def count_sig(tests, key_bh, key_h, thr=0.05):
        nb = sum(1 for t in tests if t.get(key_bh) is not None and t[key_bh] <= thr)
        nh = sum(1 for t in tests if t.get(key_h) is not None and t[key_h] <= thr)
        minb = min([t[key_bh] for t in tests if t.get(key_bh) is not None], default=None)
        minh = min([t[key_h] for t in tests if t.get(key_h) is not None], default=None)
        return nb, nh, minb, minh
    p_bh, p_holm, p_minb, p_minh = count_sig(primary_scoring, "primary_bh_q", "primary_holm_p")
    a_bh, a_holm, a_minb, a_minh = count_sig(all_tests, "all_bh_q", "all_holm_p")
    log("Multiplicity primary scoring m", len(primary_scoring), "BH", p_bh, "minq", p_minb,
        "| all m", len(all_tests), "BH", a_bh, "minq", a_minb)

    # ---- Dec 2026 real Kalshi + forward
    dec_results, strict_legs, supp_legs = run_dec2026_real_kalshi(
        nhl_contracts, nhl_ds, box_by_date, box_tg)
    # add real Kalshi ROI tests to all_tests family for multiplicity
    real_roi_tests = []
    for panel_name, panel_label in (("strict_real_kalshi_dec2026", "strict"),
                                    ("supplemental_forward_dec2026", "supplemental")):
        po = dec_results.get(panel_name, {})
        for v in NHL_VARIANTS:
            vv = po.get("variants", {}).get(v, {}) if isinstance(po.get("variants"), dict) else {}
            sel = vv.get("model_selected_edge_gt0", {})
            if sel.get("roi") is not None:
                real_roi_tests.append({
                    "test": f"real_kalshi:{panel_label}:{v}:model_selected_edge_gt0",
                    "family": "primary_roi_real_kalshi" if panel_label == "strict" else "supplemental_roi_real_kalshi",
                    "sport": "NHL", "fold": "Dec2026", "variant": v,
                    "statistic": "roi_real_kalshi_taker",
                    "n": sel.get("n"), "estimate": sel.get("roi"),
                    "game_ci": sel.get("game_ci"), "date_ci": sel.get("date_ci"),
                    "p_value": sel.get("p_cons"),
                })
    all_tests_full = all_tests + real_roi_tests
    if all_tests_full:
        qa, ha = bh_holm([t.get("p_value") for t in all_tests_full])
        for t, q, h in zip(all_tests_full, qa, ha):
            t["all_bh_q"] = float(q) if np.isfinite(q) else None
            t["all_holm_p"] = float(h) if np.isfinite(h) else None
    a_bh, a_holm, a_minb, a_minh = count_sig(all_tests_full, "all_bh_q", "all_holm_p")

    # ---- gates
    # DEPLOYABLE FIX: any variant in a sport beats B1 on Brier AND logloss in BOTH F1 and F2
    # with both game and date CI upper < 0 and primary BH q <= 0.05.
    deploy_candidates = []
    for sport, variants in (("NHL", NHL_VARIANTS), ("NFL_receiving", NFL_VARIANTS)):
        for v in variants:
            ok_all = True
            detail = {}
            for fold in ("F1", "F2"):
                for metric in ("brier", "logloss"):
                    t = next((x for x in primary_scoring
                              if x["sport"] == sport and x["fold"] == fold
                              and x["variant"] == v and x["statistic"] == metric), None)
                    if t is None:
                        ok_all = False
                        detail[f"{fold}_{metric}"] = "missing"
                        continue
                    gci = t.get("game_ci") or [None, None]
                    dci = t.get("date_ci") or [None, None]
                    cond = (gci[1] is not None and dci[1] is not None and gci[1] < 0 and dci[1] < 0
                            and t.get("primary_bh_q") is not None and t["primary_bh_q"] <= 0.05)
                    detail[f"{fold}_{metric}"] = {
                        "delta": t.get("estimate"), "game_ci": gci, "date_ci": dci,
                        "p_cons": t.get("p_value"), "primary_bh_q": t.get("primary_bh_q"),
                        "pass": bool(cond)}
                    if not cond:
                        ok_all = False
            if ok_all:
                deploy_candidates.append(f"{sport}:{v}")
    deployable = len(deploy_candidates) > 0

    # EDGE: DEPLOYABLE FIX AND positive strict Dec-2026 real Kalshi ceil-fee ask ROI.
    strict_dec = dec_results.get("strict_real_kalshi_dec2026", {})
    edge_candidates = []
    if deployable and strict_dec.get("n_legs", 0) > 0:
        for v in NHL_VARIANTS:
            vv = strict_dec.get("variants", {}).get(v, {})
            sel = vv.get("model_selected_edge_gt0", {})
            net = vv.get("model_selected_net_fee_gt0", {})
            if (sel.get("roi") is not None and sel["roi"] > 0 and
                    net.get("roi") is not None and net["roi"] > 0):
                edge_candidates.append(f"NHL:{v}")
    edge = bool(len(edge_candidates) > 0 and deployable and strict_dec.get("n_legs", 0) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # ---- frozen evaluator + blind recompute (headline: NHL nhl_full over-contract scoring F1+F2)
    log("Frozen evaluator + blind recompute")
    # Build canonical over-contract predictions for headline NHL variant (F1+F2 pooled)
    nhl_head = pd.concat([nhl_preds["F1"], nhl_preds["F2"]], ignore_index=True)
    nhl_head = nhl_head.sort_values(["date", "gid", "pid", "stat", "line"]).reset_index(drop=True)
    headline_csv = os.path.join(WORK, "fbq366_headline_nhl_full_over.csv")
    out = pd.DataFrame({
        "outcome": nhl_head["y"].astype(float).round().astype(int).to_numpy(),
        "date": nhl_head["date"].astype(str).to_numpy(),
        "gid": nhl_head["gid"].astype(str).to_numpy(),
        "p_market": nhl_head["market_p"].astype(float).to_numpy(),
        "p_model": nhl_head["p_nhl_full"].astype(float).to_numpy(),
        "fee_type": "taker", "split": "test",
    })
    out.to_csv(headline_csv, index=False)
    frozen_results = []
    eval_specs = [("nhl_full_oos_over", headline_csv, "keep" if deployable else "discard")]
    # also log NFL full variant as discard and NHL line_pp as discard (temp CSVs removed)
    nfl_head = pd.concat([nfl_preds["F1"], nfl_preds["F2"]], ignore_index=True).sort_values(
        ["date", "gid", "pid", "market", "line"]).reset_index(drop=True)
    for vid, df_, pcol in (("nfl_full_oos_over", nfl_head, "p_nfl_full"),):
        pth = os.path.join(WORK, f"fbq366_variant_{vid}.csv")
        pd.DataFrame({
            "outcome": df_["y"].astype(float).round().astype(int).to_numpy(),
            "date": df_["date"].astype(str).to_numpy(),
            "gid": df_["gid"].astype(str).to_numpy(),
            "p_market": df_["market_p"].astype(float).to_numpy(),
            "p_model": df_[pcol].astype(float).to_numpy(),
            "fee_type": "taker", "split": "test",
        }).to_csv(pth, index=False)
        eval_specs.append((vid, pth, "discard"))
    for vid, pth, status in eval_specs:
        out_json = os.path.join(EVAL_DIR, f"{vid}.json")
        cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
               "--preds", pth, "--study-id", STUDY, "--variant-id", vid,
               "--family", "FBQ", "--status", status, "--liquidity", "taker",
               "--bootstrap", str(B_BOOT), "--out", out_json]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        rec = {"variant_id": vid, "status": status, "exit_code": proc.returncode,
               "eval_json": f"fbq366_work/eval/{vid}.json"}
        if os.path.exists(out_json):
            obj = json.load(open(out_json))
            met = obj.get("metrics", {})
            for key in ("n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee",
                        "roi_post_fee", "hit_rate"):
                rec[key] = met.get(key)
        else:
            rec["error_tail"] = (proc.stdout + proc.stderr)[-500:]
        frozen_results.append(rec)
    # blind recompute on headline
    headline_eval_json = os.path.join(EVAL_DIR, "nhl_full_oos_over.json")
    claimed = {}
    if os.path.exists(headline_eval_json):
        hm = json.load(open(headline_eval_json)).get("metrics", {})
        for key in ("n", "hit_rate", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "log_loss_market",
                    "ece_10bin", "roi_pre_fee", "roi_post_fee",
                    "roi_one_contract_pre_fee", "roi_one_contract_post_fee"):
            if hm.get(key) is not None:
                claimed[key] = hm[key]
    claim_path = os.path.join(WORK, "fbq366_headline_claim.json")
    with open(claim_path, "w") as fh:
        json.dump(claimed, fh, indent=2)
    blind = {"exit_code": None, "result": None}
    if claimed:
        bcmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                "--preds", headline_csv, "--claimed", claim_path,
                "--bootstrap", str(B_BOOT), "--json"]
        bproc = subprocess.run(bcmd, capture_output=True, text=True)
        blind["exit_code"] = bproc.returncode
        try:
            res = json.loads(bproc.stdout)
            txt = json.dumps(res).replace(HERE + "/", "").replace(HERE, ".")
            blind["result"] = json.loads(txt)
        except Exception:
            blind["result"] = None
            blind["error_tail"] = (bproc.stdout + bproc.stderr)[-1000:]
    with open(os.path.join(WORK, "fbq366_blind_recompute_headline.json"), "w") as fh:
        json.dump(sanitize(blind), fh, indent=2)
    # Disk hygiene: delete ALL temp prediction CSVs in WORK (keep compact eval JSONs/scripts/md)
    deleted = []
    for pth in glob.glob(os.path.join(WORK, "*.csv")):
        try:
            os.remove(pth)
            deleted.append(os.path.basename(pth))
        except Exception:
            pass
    log("Deleted temp prediction CSVs:", deleted)

    # ---- assemble results JSON
    why = ("The structural tactical blocks did not beat the closing market B1 on both OOS Brier and "
           "log-loss across both F1 and F2 with both game- and date-clustered CIs below zero and BH q<=0.05. "
           "Local fields are box/PBP/snap proxies: NHL line matching lacks shift charts/pair identities and "
           "NFL lacks charted blitz/pressure/man-zone/time-to-throw; offset logistic anchors close to the "
           "consensus market, so residual tactical signal is small relative to vig and exact Kalshi fees. "
           "NFL Dec-2026 real Kalshi legs cannot be settled locally because week-16 box outcomes are absent.")
    nxt = ("Next hypothesis: prospectively capture true NHL shift-chart on-ice line/pair matchups and NFL "
           "NextGen/PFF blitz/pressure/man-zone/time-to-throw charting into a forward pregame feature store, "
           "then test the same hierarchical bilinear interaction on executable Kalshi order-book asks with "
           "maker-only fee stress; do not recycle box/PBP proxy composites.")
    # five-line summary
    prim_best = sorted(primary_scoring, key=lambda t: (t.get("estimate") if t.get("estimate") is not None else 9))[:4]
    five = [
        f"1. **Verdict:** **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); hierarchical EB bilinear NHL "
        f"line/PK matching (home/away) and NFL pressure/coverage x target-depth/position models, F1/F2 strict "
        f"walk-forward, Nov 28-29 excluded, zero gid overlap, B=1000 game+date cluster bootstrap.",
        f"2. **Primary scoring family:** m={len(primary_scoring)} tests, BH q<=0.05={p_bh}, Holm p<=0.05={p_holm}, "
        f"min BH q={fmt(p_minb,6)}, min Holm p={fmt(p_minh,6)}; best primary cells by delta: " +
        "; ".join(f"{t['test']} n={t['n']} d={fmt(t.get('estimate'),5)} q={fmt(t.get('primary_bh_q'),4)}"
                  for t in prim_best) + ".",
        f"3. **Dec-2026 real Kalshi:** strict NHL points panel n={strict_dec.get('n_legs',0)} "
        f"(spread<=0.05, non-live, DNP excluded, box-settled); model-selected-edge>0 ROI " +
        "; ".join(f"{v}={fmt(strict_dec.get('variants',{}).get(v,{}).get('model_selected_edge_gt0',{}).get('roi'),4,True)}"
                  f"(n={strict_dec.get('variants',{}).get(v,{}).get('model_selected_edge_gt0',{}).get('n')})"
                  for v in NHL_VARIANTS) +
        f"; NFL Dec-2026 settleable=0 (week-16 box absent).",
        f"4. **F3 2026-27 YTD NHL:** " + "; ".join(
            f"{m['fold']}:{m['variant']} n={m['n']} dBrier={fmt(m['dbrier_vs_market'],5)} "
            f"dLL={fmt(m['dlogloss_vs_market'],5)}" for m in nhl_model if m['fold'] == 'F3'
            and m['variant'] == 'nhl_full') + ".",
        "5. **Artifacts:** `fbq366_trackB_nhl_line_nfl_coverage_tactical.py/.json/.md` + compact "
        "`fbq366_work/eval/*.json` and blind recompute; read-only inputs only (no SQLite opened), no bets/APIs/"
        "secrets/live processes, no raw prediction dumps retained, no git push.",
    ]
    result = {
        "study": STUDY, "generated": datetime.now().isoformat(), "verdict": verdict,
        "edge_gate_met": bool(edge), "deployable_fix_gate_met": bool(deployable),
        "verdict_gates": {
            "edge_gate_met": bool(edge),
            "edge_requirements": {
                "beats_B1_Brier_and_logloss_both_F1_F2_clustered_CI_lt0_BH_q_le_0.05": bool(deployable),
                "positive_real_Dec2026_Kalshi_ceil_fee_ask_ROI": bool(
                    any((strict_dec.get("variants", {}).get(v, {}).get("model_selected_edge_gt0", {}).get("roi") or -1) > 0
                        for v in NHL_VARIANTS)) if strict_dec.get("n_legs", 0) > 0 else False,
                "strict_real_kalshi_panel_evaluable": bool(strict_dec.get("n_legs", 0) > 0),
            },
            "deployable_fix_gate_met": bool(deployable),
            "deployable_fix_requirements": {
                "beats_B1_Brier_and_logloss_both_F1_F2_both_CI_upper_lt0_BH_q_le_0.05": bool(deployable),
                "folds_required": ["F1", "F2"],
            },
        },
        "data": {
            "nhl_contracts_join": nhl_join_audit,
            "nfl_contracts_merge": nfl_join_audit,
            "nfl_team_defense_audit": nfl_audit,
            "nhl_feature_fit_audit": nhl_fit,
            "nfl_feature_fit_audit": nfl_fit,
        },
        "folds": nhl_folds + nfl_folds,
        "model_results": nhl_model + nfl_model,
        "secondary_model_results": nfl_secondary_model,
        "roi_results": nhl_roi + nfl_roi,
        "tests": all_tests_full,
        "multiplicity": {
            "primary_family": "primary_scoring (NHL+NFL_receiving F1/F2, 3 variants, Brier+logloss)",
            "primary_n_tests": int(len(primary_scoring)),
            "primary_n_bh": int(p_bh), "primary_n_holm": int(p_holm),
            "primary_min_bh": p_minb, "primary_min_holm": p_minh,
            "all_n_tests": int(len(all_tests_full)),
            "all_n_bh": int(a_bh), "all_n_holm": int(a_holm),
            "all_min_bh": a_minb, "all_min_holm": a_minh,
            "note": "BH/Holm over all registered tests; primary gate uses primary_scoring family q-values.",
        },
        "dec2026_real_kalshi": dec_results,
        "frozen_evaluator": frozen_results,
        "blind_recompute": blind,
        "deployable_candidates": deploy_candidates,
        "edge_candidates": edge_candidates,
        "why_missed": why, "next_hypothesis": nxt,
        "five_line_summary": five,
        "field_audit": {
            "nhl_box_games": int(len(box_tg) // 2),
            "nhl_box_date_min": str(box_tg["date"].min()) if len(box_tg) else None,
            "nhl_box_date_max": str(box_tg["date"].max()) if len(box_tg) else None,
            "nfl_weekly_rows": int(nfl_audit["weekly_rows_reg"]),
        },
        "disk_hygiene": {"deleted_temp_prediction_csvs": deleted,
                         "retained": "compact eval JSONs, blind JSON, report, JSON, script only"},
        "headline_preds_csv_deleted": True,
    }
    result = sanitize(result)
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2, allow_nan=False)
    write_report(result)

    # append 5-line summary to MASTER_FINDINGS.md
    with open(MASTER, "a") as fh:
        fh.write("\n## FBQ-366 verified summary (2026-12-23)\n")
        for line in five:
            fh.write(line + "\n")
    log("Wrote", OUT_JSON, OUT_MD, "and appended MASTER_FINDINGS.md")
    print(json.dumps({
        "verdict": verdict, "deployable": deployable, "edge": edge,
        "primary_tests": len(primary_scoring), "primary_bh": p_bh, "primary_min_q": p_minb,
        "all_tests": len(all_tests_full), "all_bh": a_bh, "all_min_q": a_minb,
        "deployable_candidates": deploy_candidates, "edge_candidates": edge_candidates,
        "strict_dec_n": strict_dec.get("n_legs", 0), "deleted_csvs": deleted,
    }, default=str, indent=2))


if __name__ == "__main__":
    main()
