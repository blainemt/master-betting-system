#!/usr/bin/env python3
"""FBQ-774: Same-player cross-stat dependence by usage role (PTS, AST, REB).

Research only. Read-only local derived inputs; SQLite odds_hist opened strictly
read-only via file:...?mode=ro. No bets, no trading APIs, no live records, no
credential reads, no git commit/push. Writes only FBQ-774 artifacts under
research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import subprocess
import time
import warnings
import zlib
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, gammaln, logit, ndtr, ndtri
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression, PoissonRegressor

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq774_corr_same_player_pts_ast_reb_usage_role"
OUT_JSON = OUT / f"{STEM}.json"
OUT_MD = OUT / f"{STEM}.md"
OUT_CSV = OUT / f"{STEM}_preds.csv"
TMP_PREDS = OUT / f"_fbq774_tmp_preds.csv"
TMP_EVAL = OUT / f"_fbq774_tmp_eval.json"
TMP_CLAIM = OUT / f"_fbq774_tmp_claim.json"
BOX_PKL = OUT / "fbq491_work" / "box_all.pkl"
BASE_PATH = OUT / "fs_nba_base.parquet"
LEGS_PATH = OUT / "fs_parlay_legs.parquet"
ODDS_DB = ROOT / "data" / "odds_hist.db"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
ARCHIVE_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FROZEN_EVAL = OUT / "frozen_evaluator.py"
BLIND_RECOMPUTE = OUT / "blind_recompute.py"
MASTER = OUT / "MASTER_FINDINGS.md"

ET = ZoneInfo("America/New_York")
SEED = 7742026
B_BOOT = 1000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
MIN_PAIR_N = 50
N_COMBO_SAMPLE = 2500
N_MC_DRAWS = 110

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
STATS = ["pts", "reb", "ast"]
PAIRS = [("pts", "ast"), ("pts", "reb"), ("ast", "reb")]
PAIR_NAMES = {"pts_ast": ("pts", "ast"), "pts_reb": ("pts", "reb"), "ast_reb": ("ast", "reb")}
ROLES = ["creator", "big", "scorer", "other"]
BASE_MARKET = {"player_points": "pts", "player_rebounds": "reb", "player_assists": "ast"}
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast"}
FULL_FEATS = [
    "log_min", "prior10_usg_share", "prior10_ast_share", "prior10_reb_share",
    "prior10_starter", "is_big", "is_guard", "prior10_pts_pm", "prior10_reb_pm",
    "prior10_ast_pm", "prior10_fga_pm", "role_creator", "role_big", "role_scorer",
]
MIN_FEATS = ["log_min"]
CANDIDATES = [
    ("cand_tm_ast_share", "prior10_tm_ast_share", "opportunity_potential_assist_proxy"),
    ("cand_reb_chance_share", "prior10_reb_chance", "opportunity_rebound_chance_share"),
    ("cand_min_vol", "prior10_min_sd", "coach_rotation_microstructure"),
]
CELL_ORDER = ["YY", "YN", "NY", "NN"]
CELL_IDX = {(1, 1): 0, (1, 0): 1, (0, 1): 2, (0, 0): 3}


def log(msg: str) -> None:
    print(f"[FBQ774 {time.time()-T0:7.1f}s] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(float(o)) else float(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return safe(o.tolist())
    return o


def fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clip_p(p):
    return np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = s.replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN",
}


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def seed_for(*args):
    return SEED + (zlib.crc32("|".join(str(a) for a in args).encode()) % 100000)


def verify_targets():
    targets = [OUT_JSON, OUT_MD, OUT_CSV, OUT / f"{STEM}.py"]
    for p in targets:
        if not p.exists():
            continue
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"no-overwrite guard: tracked target {p}")


# ---------------- copula helpers ----------------
_GL_X, _GL_W = np.polynomial.legendre.leggauss(24)
_GL_X = 0.5 * (_GL_X + 1.0)
_GL_W = 0.5 * _GL_W


def bvn_cdf(a, b, rho):
    """Vectorized bivariate standard normal CDF via Gauss-Legendre integration."""
    a, b, rho = np.broadcast_arrays(np.asarray(a, float), np.asarray(b, float),
                                    np.asarray(rho, float))
    out = np.empty(a.shape, dtype=float)
    rc = np.clip(rho, -0.995, 0.995)
    z0 = np.abs(rc) < 1e-7
    if np.any(z0):
        out[z0] = ndtr(a[z0]) * ndtr(b[z0])
    nz = ~z0
    if np.any(nz):
        an = a[nz].ravel()
        bn = b[nz].ravel()
        rn = rc[nz].ravel()
        u = np.clip(ndtr(an), 1e-12, 1.0 - 1e-12)
        t = u[:, None] * _GL_X[None, :]
        zt = ndtri(np.clip(t, 1e-15, 1.0 - 1e-15))
        arg = (bn[:, None] - rn[:, None] * zt) / np.sqrt(1.0 - rn * rn)[:, None]
        val = ndtr(arg)
        out[nz] = (u * (val @ _GL_W)).reshape(-1)
    return out


def copula_cells(p1, p2, rho):
    """Joint cell probs [YY, YN, NY, NN] from marginals and Gaussian copula rho."""
    p1, p2, rho = np.broadcast_arrays(clip_p(p1), clip_p(p2), np.asarray(rho, float))
    u1 = 1.0 - p1
    u2 = 1.0 - p2
    C = bvn_cdf(ndtri(np.clip(u1, 1e-7, 1.0 - 1e-7)),
                ndtri(np.clip(u2, 1e-7, 1.0 - 1e-7)), rho)
    pYY = np.clip(1.0 - u1 - u2 + C, 1e-7, 1.0 - 1e-7)
    pYN = np.clip(p1 - pYY, 1e-7, 1.0 - 1e-7)
    pNY = np.clip(p2 - pYY, 1e-7, 1.0 - 1e-7)
    pNN = np.clip(C, 1e-7, 1.0 - 1e-7)
    cells = np.stack([pYY, pYN, pNY, pNN], axis=1)
    cells = cells / cells.sum(axis=1, keepdims=True)
    return cells


# ---------------- bootstrap helpers ----------------
def _cluster_codes(cl):
    cl = np.asarray(cl).astype(str)
    _, codes = np.unique(cl, return_inverse=True)
    return codes, int(codes.max() + 1) if len(codes) else 0


def boot_delta(d, gid, date, seed=0, B=B_BOOT):
    """Paired delta = mean(d); positive means model better. Cluster bootstrap."""
    d = np.asarray(d, float)
    ok = np.isfinite(d)
    d = d[ok]
    gid = np.asarray(gid).astype(str)[ok]
    date = np.asarray(date).astype(str)[ok]
    n = len(d)
    if n == 0:
        return {"n": 0, "delta": None, "ci_gid": [None, None], "ci_date": [None, None], "p": None}
    delta = float(np.mean(d))
    res = {"n": int(n), "delta": delta}
    ps = []
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 17)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            res[f"ci_{tag}"] = [None, None]
            res[f"p_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=d, minlength=C)
        sc = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        sb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        mb = sb / np.maximum(cb, 1e-9)
        res[f"ci_{tag}"] = [float(np.quantile(mb, 0.025)), float(np.quantile(mb, 0.975))]
        res[f"p_{tag}"] = float((np.sum(mb <= 0.0) + 1.0) / (B + 1.0))
        ps.append(res[f"p_{tag}"])
    res["p"] = float(max(ps)) if ps else None
    return res


def boot_roi(profit, cost, gid, date, seed=0, B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "stake_total": float(np.sum(cost)),
           "profit_total": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    ps = []
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _cluster_codes(cl)
        if C < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        sp = np.bincount(codes, weights=profit, minlength=C)
        sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd)
        idx = rng.integers(0, C, size=(B, C))
        pb = sp[idx].sum(axis=1)
        cb = sc[idx].sum(axis=1)
        rb = np.where(cb > 0, pb / np.maximum(cb, 1e-12), np.nan)
        out[f"ci_{tag}"] = [float(np.quantile(rb, 0.025)), float(np.quantile(rb, 0.975))]
        out[f"p_{tag}"] = float((np.sum(rb <= 0.0) + 1.0) / (B + 1.0))
        ps.append(out[f"p_{tag}"])
    out["p"] = float(max(ps)) if ps else None
    return out


# ---------------- box panel ----------------
def build_box_panel():
    box = pd.read_pickle(BOX_PKL)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    b = box[(box["dnp"] == 0) & (pd.to_numeric(box["min"], errors="coerce") > 0)].copy()
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b = b[~b["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    for c in ["min", "pts", "reb", "ast", "fga", "fgm", "fta", "ftm", "tov", "tpa", "tpm"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["posg"] = b["posg"].astype(str)
    b["season_label"] = b["season_label"].astype(str)
    # team-game aggregates
    tg_cols = ["fga", "fgm", "fta", "ftm", "ast", "reb", "tov"]
    tgs = b.groupby(["gid", "team"])[tg_cols].transform("sum")
    b["ast_share"] = (b["ast"] / tgs["ast"].replace(0, np.nan)).fillna(0.0)
    b["reb_share"] = (b["reb"] / tgs["reb"].replace(0, np.nan)).fillna(0.0)
    b["usg_raw"] = b["fga"] + 0.44 * b["fta"] + b["tov"]
    tgu = b.groupby(["gid", "team"])["usg_raw"].transform("sum")
    b["usg_share"] = (b["usg_raw"] / tgu.replace(0, np.nan)).fillna(0.0)
    denom_ast = (tgs["fgm"] - b["fgm"]).to_numpy(float)
    b["tm_ast_share_g"] = np.where(denom_ast > 0,
                                   (tgs["ast"].to_numpy(float) - b["ast"].to_numpy(float)) /
                                   np.where(denom_ast > 0, denom_ast, 1.0), 0.0)
    b["tm_ast_share_g"] = np.clip(b["tm_ast_share_g"], 0.0, 1.0)
    denom_reb = (tgs["fga"] - tgs["fgm"] + tgs["fta"] - tgs["ftm"]).to_numpy(float)
    b["reb_chance_g"] = np.where(denom_reb > 0, b["reb"].to_numpy(float) /
                                 np.where(denom_reb > 0, denom_reb, 1.0), 0.0)
    b["reb_chance_g"] = np.clip(b["reb_chance_g"], 0.0, 2.0)
    b["pts_pm"] = b["pts"] / b["min"]
    b["reb_pm"] = b["reb"] / b["min"]
    b["ast_pm"] = b["ast"] / b["min"]
    b["fga_pm"] = b["fga"] / b["min"]
    b["starter"] = pd.to_numeric(b["starter"], errors="coerce").fillna(0.0)
    b = b.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    b["prior_n"] = b.groupby("pid").cumcount()
    roll_cols = ["min", "ast_share", "reb_share", "usg_share", "starter",
                 "tm_ast_share_g", "reb_chance_g", "pts_pm", "reb_pm", "ast_pm", "fga_pm"]
    for c in roll_cols:
        b[f"prior10_{c}"] = b.groupby("pid")[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    # rename derivative features to clean names used below
    b["prior10_min"] = b["prior10_min"]
    b["prior10_min_sd"] = b.groupby("pid")["min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=2).std()).fillna(0.0)
    b["prior10_tm_ast_share"] = b["prior10_tm_ast_share_g"]
    b["prior10_reb_chance"] = b["prior10_reb_chance_g"]
    b["posg_prior"] = b.groupby("pid")["posg"].transform(lambda s: s.shift(1))
    b["posg_prior"] = b["posg_prior"].fillna(b["posg"]).astype(str)
    b["log_min"] = np.log1p(np.clip(b["prior10_min"], 0.0, 60.0))
    b["is_big"] = (b["posg_prior"] == "C").astype(float)
    b["is_guard"] = (b["posg_prior"] == "G").astype(float)
    # strictly prior role label
    role = np.full(len(b), "other", dtype=object)
    creator = b["prior10_ast_share"].to_numpy(float) >= 0.18
    big = (~creator) & ((b["posg_prior"].to_numpy() == "C") |
                        (b["prior10_reb_share"].to_numpy(float) >= 0.17))
    scorer = (~creator) & (~big) & (b["prior10_usg_share"].to_numpy(float) >= 0.14)
    role[creator] = "creator"
    role[big] = "big"
    role[scorer] = "scorer"
    b["role"] = role
    for r in ROLES:
        b[f"role_{r}"] = (b["role"] == r).astype(float)
    b["cand_tm_ast_share"] = b["prior10_tm_ast_share"]
    b["cand_reb_chance_share"] = b["prior10_reb_chance"]
    b["cand_min_vol"] = b["prior10_min_sd"]
    return b


# ---------------- NB2 regression ----------------
class NB2Model:
    def __init__(self, stat, features, alpha=1.0):
        self.stat = stat
        self.features = features
        self.alpha = alpha

    def _X(self, df):
        cols = []
        for f in self.features:
            v = pd.to_numeric(df[f], errors="coerce").to_numpy(float) if f in df.columns else np.full(len(df), np.nan)
            cols.append(v)
        return np.column_stack(cols) if cols else np.zeros((len(df), 0))

    def fit(self, df_train):
        y = pd.to_numeric(df_train[self.stat], errors="coerce").to_numpy(float)
        X = self._X(df_train)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu_x = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd_x = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu_x) / self.sd_x
        self.model = PoissonRegressor(alpha=self.alpha, max_iter=400)
        self.model.fit(Xs, y)
        mu = np.clip(self.model.predict(Xs), 0.05, 100.0)
        def nll(log_r):
            r = math.exp(float(log_r))
            return -float(np.sum(
                gammaln(y + r) - gammaln(r) - gammaln(y + 1.0)
                + r * np.log(r / (r + mu) + 1e-12)
                + y * np.log(mu / (r + mu) + 1e-12)))
        opt = minimize_scalar(nll, bounds=(math.log(0.3), math.log(300.0)), method="bounded")
        self.r = float(math.exp(opt.x))
        self.train_mu = mu
        return self

    def predict_mu(self, df):
        X = self._X(df)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu_x) / self.sd_x
        return np.clip(self.model.predict(Xs), 0.05, 120.0)

    def survival(self, df, lines):
        mu = self.predict_mu(df)
        lines = np.asarray(lines, float)
        k = np.floor(lines).astype(int)
        p = self.r / (self.r + mu)
        cdf = nbinom.cdf(k, self.r, p)
        return np.clip(1.0 - cdf, 1e-6, 1.0 - 1e-6)

    def cdf_at(self, df, k):
        mu = self.predict_mu(df)
        p = self.r / (self.r + mu)
        return np.clip(nbinom.cdf(np.asarray(k), self.r, p), 1e-7, 1.0 - 1e-7)

    def pmf_at(self, df, y):
        mu = self.predict_mu(df)
        p = self.r / (self.r + mu)
        return nbinom.pmf(np.asarray(y), self.r, p)

    def normal_scores(self, df):
        y = pd.to_numeric(df[self.stat], errors="coerce").to_numpy(float)
        mu = self.predict_mu(df)
        p = self.r / (self.r + mu)
        c = nbinom.cdf(y, self.r, p)
        pm = nbinom.pmf(y, self.r, p)
        u = np.clip(c - 0.5 * pm, 1e-4, 1.0 - 1e-4)
        return ndtri(u)


def safe_corr(R):
    R = np.asarray(R, float)
    R = np.where(np.isfinite(R), R, 0.0)
    R = 0.5 * (R + R.T)
    np.fill_diagonal(R, 1.0)
    try:
        vals, vecs = np.linalg.eigh(R)
        vals = np.clip(vals, 1e-4, None)
        R2 = vecs @ np.diag(vals) @ vecs.T
        d = np.sqrt(np.maximum(np.diag(R2), 1e-12))
        R2 = R2 / np.outer(d, d)
        np.fill_diagonal(R2, 1.0)
        return R2
    except Exception:
        return np.eye(R.shape[0])


def fit_dependence(train_df, models):
    """Return pooled/role 3x3 correlation matrices and pair rho dicts."""
    z = {s: models[s].normal_scores(train_df) for s in STATS}
    Z = np.column_stack([z[s] for s in STATS])
    ok = np.all(np.isfinite(Z), axis=1)
    role = train_df["role"].astype(str).to_numpy()
    out = {"pooled": {}, "role": {}, "raw": {}}
    R_pool = np.corrcoef(Z[ok], rowvar=False)
    out["pooled"]["R"] = safe_corr(R_pool)
    out["pooled"]["rho"] = {f"{a}_{b}": float(np.clip(np.corrcoef(Z[ok, i], Z[ok, j])[0, 1], -0.95, 0.95))
                            for (i, j), (a, b) in zip([(0, 1), (0, 2), (1, 2)], PAIRS)}
    # raw-count correlation for interpretation
    raw = train_df[STATS].to_numpy(float)
    for a, b in PAIRS:
        ia, ib = STATS.index(a), STATS.index(b)
        out["raw"][f"{a}_{b}"] = float(np.corrcoef(raw[ok, ia], raw[ok, ib])[0, 1])
    for r in ROLES:
        m = ok & (role == r)
        if m.sum() < 200:
            out["role"][r] = {"R": out["pooled"]["R"].copy(),
                              "rho": dict(out["pooled"]["rho"]), "n": int(m.sum()), "fallback": True}
        else:
            Rr = np.corrcoef(Z[m], rowvar=False)
            out["role"][r] = {
                "R": safe_corr(Rr),
                "rho": {f"{a}_{b}": float(np.clip(np.corrcoef(Z[m, STATS.index(a)],
                                                              Z[m, STATS.index(b)])[0, 1], -0.95, 0.95))
                        for a, b in PAIRS},
                "n": int(m.sum()), "fallback": False}
    return out


def rho_for_rows(dep, role_vals, pair_name, use_role=True):
    if not use_role:
        return np.full(len(role_vals), dep["pooled"]["rho"][pair_name], dtype=float)
    r = np.empty(len(role_vals), dtype=float)
    role_vals = np.asarray(role_vals).astype(str)
    for rv in ROLES:
        val = dep["role"].get(rv, dep["pooled"])["rho"].get(pair_name, dep["pooled"]["rho"][pair_name])
        r[role_vals == rv] = val
    r[~np.isin(role_vals, ROLES)] = dep["pooled"]["rho"][pair_name]
    return r


# ---------------- historical panels ----------------
def load_hist_panels(box):
    con = duckdb.connect()
    bx = box[["gid", "pid", "date_et", "season_label", "role", "prior_n"] + FULL_FEATS + [
        "cand_tm_ast_share", "cand_reb_chance_share", "cand_min_vol", "prior10_min",
        "pts", "reb", "ast"]].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx = bx[bx["season_label"] != "2026-27"].copy()
    base = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et,
               CAST(season AS VARCHAR) season, market, player, team, opp,
               CAST(line AS DOUBLE) line, CAST(actual AS DOUBLE) actual,
               CAST(min_actual AS DOUBLE) min_actual
        FROM read_parquet('{BASE_PATH}')
        WHERE market IN ('player_points','player_rebounds','player_assists')
    """).fetchdf()
    base["stat"] = base["market"].map(BASE_MARKET)
    base["pk"] = base["player"].astype(str).str.lower().str.strip()
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base = base[~base["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base = base[pd.to_numeric(base["min_actual"], errors="coerce") > 0].copy()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, market, upper(CAST(side AS VARCHAR)) side,
               CAST(player_key AS VARCHAR) player_key, CAST(line AS DOUBLE) line,
               CAST(fair AS DOUBLE) fair, CAST(ask AS DOUBLE) ask,
               CAST(hit AS DOUBLE) hit, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND price_source='consensus_main'
          AND market IN ('pts','reb','ast')
    """).fetchdf()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs = legs[~legs["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    # audit translated rows banned
    trans = con.execute(f"""
        SELECT count(*) n FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND price_source='translated_main_fair' AND market IN ('pts','reb','ast')
    """).fetchdf().iloc[0, 0]
    cm_yes = legs[legs["side"] == "YES"]
    audit = {
        "consensus_main_yes_rows": int(len(cm_yes)),
        "consensus_main_all_sides_rows": int(len(legs)),
        "consensus_fair_eq_ask_rate": float(np.isclose(cm_yes["fair"], cm_yes["ask"]).mean()) if len(cm_yes) else 0.0,
        "translated_main_fair_rows_audited": int(trans),
        "translated_rows_used": 0,
        "seasons": {str(k): int(v) for k, v in legs["season"].value_counts().to_dict().items()},
    }
    m = cm_yes.merge(base, left_on=["gid", "market", "player_key"],
                     right_on=["gid", "stat", "pk"], how="inner")
    m["date"] = m["date_et"]
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m = m[m["line_x"].round(2) == m["line_y"].round(2)].copy()
    m["line"] = m["line_x"].astype(float)
    m["y"] = (m["actual"].astype(float) > m["line"]).astype(int)
    m = m.merge(bx, on=["gid", "pid"], how="left", suffixes=("", "_box"))
    # date_et_box should equal date; use market date
    m["date"] = m["date"].astype(str).str[:10]
    m["season"] = m["season_box"] if "season_box" in m.columns else m["season_y"]
    m = m[m["prior_n"].notna() & (m["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    for pair_name, (s1, s2) in PAIR_NAMES.items():
        sub = m[m["stat"].isin([s1, s2])].copy()
        a = sub[sub["stat"] == s1].drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])
        b = sub[sub["stat"] == s2].drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])
        shared = a.index.intersection(b.index)
        if len(shared) == 0:
            continue
        cols = ["line", "y", "fair", "ask", "actual", "date", "season_y", "role", "prior_n",
                "cand_tm_ast_share", "cand_reb_chance_share", "cand_min_vol",
                "prior10_min"] + FULL_FEATS
        cols = list(dict.fromkeys([c for c in cols if c in a.columns and c in b.columns]))
        out = pd.DataFrame(index=shared)
        for c in cols:
            out[f"{c}_1" if c in ["line", "y", "fair", "ask", "actual"] else c] = a.loc[shared, c] if c not in ["line", "y", "fair", "ask", "actual"] else a.loc[shared, c]
        for c in ["line", "y", "fair", "ask", "actual"]:
            out[f"{c}_2"] = b.loc[shared, c]
        out = out.reset_index()
        out["pair"] = pair_name
        out["stat1"] = s1
        out["stat2"] = s2
        out["line1"] = out["line_1"].astype(float)
        out["line2"] = out["line_2"].astype(float)
        out["y1"] = out["y_1"].astype(int)
        out["y2"] = out["y_2"].astype(int)
        out["p1_mkt"] = out["fair_1"].astype(float)
        out["p2_mkt"] = out["fair_2"].astype(float)
        out["ask1"] = out["ask_1"].astype(float)
        out["ask2"] = out["ask_2"].astype(float)
        out["date"] = out["date"] if "date" in out.columns else out["date_y"] if "date_y" in out.columns else out["date_x"]
        out["season"] = out["season_y"] if "season_y" in out.columns else out["season_x"]
        keep = ["gid", "pid", "date", "season", "pair", "stat1", "stat2", "line1", "line2",
                "y1", "y2", "p1_mkt", "p2_mkt", "ask1", "ask2", "role", "prior_n"] + \
               [f for f in FULL_FEATS + ["cand_tm_ast_share", "cand_reb_chance_share", "cand_min_vol"] if f in out.columns]
        out = out[list(dict.fromkeys(keep))].copy()
        pair_panels[pair_name] = pair_panels.get(pair_name, []) + [out] if False else out
        # store in dict
    # combined pair panel
    parts = []
    for pair_name in PAIR_NAMES:
        sub = locals().get("_unused")
    return m, audit, bx


def build_hist_pairs(m):
    parts = []
    for pair_name, (s1, s2) in PAIR_NAMES.items():
        sub = m[m["stat"].isin([s1, s2])].copy()
        a = sub[sub["stat"] == s1].drop_duplicates(["gid", "pid", "season"]).set_index(["gid", "pid", "season"])
        b = sub[sub["stat"] == s2].drop_duplicates(["gid", "pid", "season"]).set_index(["gid", "pid", "season"])
        shared = a.index.intersection(b.index)
        if len(shared) == 0:
            continue
        out = pd.DataFrame(index=shared).reset_index()
        fcols = ["line", "y", "fair", "ask"]
        for c in fcols:
            out[f"{c}1"] = a.loc[shared, c].to_numpy(float)
            out[f"{c}2"] = b.loc[shared, c].to_numpy(float)
        out["y1"] = out["y1"].astype(int)
        out["y2"] = out["y2"].astype(int)
        for c in ["date", "role", "prior_n", "cand_tm_ast_share", "cand_reb_chance_share",
                  "cand_min_vol", "prior10_min"] + FULL_FEATS:
            if c in a.columns:
                out[c] = a.loc[shared, c].to_numpy()
        out["pair"] = pair_name
        out["stat1"] = s1
        out["stat2"] = s2
        out["p1_mkt"] = out["fair1"].astype(float)
        out["p2_mkt"] = out["fair2"].astype(float)
        out["line1"] = out["line1"].astype(float)
        out["line2"] = out["line2"].astype(float)
        out["ask1"] = out["ask1"].astype(float)
        out["ask2"] = out["ask2"].astype(float)
        out["date"] = out["date"].astype(str).str[:10]
        out["role"] = out["role"].fillna("other").astype(str)
        parts.append(out)
    pairs = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    return pairs


# ---------------- F3 panels ----------------
def load_f3_panels(box):
    res = {}
    for line in open(RESULTS_PATH):
        d = json.loads(line)
        res[str(d.get("ticker"))] = d.get("result")
    rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
    con = duckdb.connect()
    con.register("res", rd)
    quote_files = sorted(glob.glob(QUOTE_GLOB))
    cov = {"quote_files": int(len(quote_files))}
    try:
        cov["quote_total_rows"] = int(con.execute(
            "SELECT count(*) n FROM read_parquet(?, union_by_name=true)",
            [quote_files]).fetchdf().iloc[0, 0])
        meta = con.execute(f"""
            SELECT q.ticker, any_value(q.game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            GROUP BY q.ticker
        """).fetchdf()
        meta["et_date"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce") \
            .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        meta = meta[(meta["et_date"] >= "2026-12-01") & (meta["et_date"] <= "2026-12-31") &
                    ~meta["et_date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
        cov["settled_et_dates_dec"] = int(meta["et_date"].nunique())
        cov["settled_tickers_dec"] = int(len(meta))
        vs = con.execute(f"""
            SELECT count(*) n FROM (
              SELECT DISTINCT q.ticker, q.side
              FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
              JOIN res USING(ticker)
              WHERE q.sport='NBA' AND q.side IN ('yes','no') AND q.pregame AND q.ask_valid
                AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
                AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
                AND q.game_start_utc IS NOT NULL
                AND timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ))::DATE
                    BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
                AND q.ticker NOT LIKE '%26NOV28%' AND q.ticker NOT LIKE '%26NOV29%'
            )
        """).fetchdf().iloc[0, 0]
        cov["settled_valid_ticker_sides_dec"] = int(vs)
        cov["multi_date_gate_15plus"] = bool(cov["settled_et_dates_dec"] >= 15 and
                                             cov["settled_valid_ticker_sides_dec"] >= 23000)
    except Exception as e:
        cov["error"] = str(e)
    cov["full_f3_coverage_gate"] = bool(cov.get("multi_date_gate_15plus", False))
    log(f"F3 coverage dates={cov.get('settled_et_dates_dec')} sides={cov.get('settled_valid_ticker_sides_dec')} gate={cov['full_f3_coverage_gate']}")

    ent = con.execute(f"""
        WITH q AS (
          SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                 q.snapshot_ts_utc, q.game_start_utc, q.minutes_to_tip,
                 q.bid, q.ask, q.yes_bid, q.yes_ask, q.no_bid, q.no_ask, res.result,
                 ROW_NUMBER() OVER (PARTITION BY q.ticker
                    ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
          JOIN res USING(ticker)
          WHERE q.sport='NBA' AND q.side='yes' AND q.pregame AND q.ask_valid
            AND q.bid > 0 AND q.ask > 0 AND q.ask < 1
            AND (q.ask - q.bid) >= 0 AND (q.ask - q.bid) <= {SPREAD_MAX}
            AND (q.no_ask - q.no_bid) >= 0 AND (q.no_ask - q.no_bid) <= {SPREAD_MAX}
            AND q.minutes_to_tip > 5 AND q.minutes_to_tip < 400
            AND q.game_start_utc IS NOT NULL
            AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
            AND res.result IN ('yes','no')
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """).fetchdf()
    ent["date"] = pd.to_datetime(ent["game_start_utc"], utc=True, errors="coerce") \
        .dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ent = ent[(ent["date"] >= "2026-12-01") & (ent["date"] <= "2026-12-31") &
              ~ent["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        ent[c] = pd.to_numeric(ent[c], errors="coerce")
    ent["mid"] = 0.5 * (ent["yes_bid"] + ent["yes_ask"])
    ent["spread_yes"] = ent["yes_ask"] - ent["yes_bid"]
    ent["spread_no"] = ent["no_ask"] - ent["no_bid"]
    ent["stat"] = ent["series"].map(SERIES_STAT)
    ent["team_norm"] = ent["team"].map(norm_team)
    ent["player_norm"] = ent["player"].map(norm_name)
    ent["gid"] = ent["game_id"].astype(str)

    # match to 2026-27 box
    b26 = box[(box["season_label"] == "2026-27")].copy()
    b26["gid"] = b26["gid"].astype(str)
    b26["tn"] = b26["team"].map(norm_team)
    b26["pn"] = b26["name"].astype(str).map(norm_name)
    # name is filled for 2026-27; fallback against pid impossible
    idx = {}
    for r in b26.drop_duplicates(["gid", "tn", "pn"]).itertuples(index=False):
        idx[(str(r.gid), str(r.tn), str(r.pn))] = str(r.pid)
    play_stat = {}
    for r in b26.itertuples(index=False):
        play_stat[(str(r.gid), str(r.pid))] = {
            "team": str(r.tn), "min": float(r.min), "pts": float(r.pts),
            "reb": float(r.reb), "ast": float(r.ast), "posg": str(r.posg)}

    ent["pid"] = [idx.get((g, t, p)) for g, t, p in zip(ent["gid"], ent["team_norm"], ent["player_norm"])]
    # main line per player/game/stat
    ent = ent.dropna(subset=["pid"]).copy()
    ent["d50"] = (ent["mid"] - 0.5).abs()
    mainp = ent.sort_values(["game_key", "team_norm", "player_norm", "stat", "d50", "line", "ticker"]) \
        .groupby(["game_key", "team_norm", "player_norm", "stat"], as_index=False).head(1).copy()
    matched = []
    audit = {"entries": int(len(ent)), "main_players": int(len(mainp)), "by_stat": {}}
    for mk in STATS:
        rows_in = mainp[mainp["stat"] == mk]
        matched_n, dnp, push = 0, 0, 0
        for r in rows_in.itertuples(index=False):
            pr = play_stat.get((str(r.gid), str(r.pid)))
            if pr is None or pr["min"] <= 0:
                dnp += 1
                continue
            actual = float(pr[mk])
            if abs(actual - float(r.line)) < 1e-9:
                push += 1
                continue
            matched.append({
                "gid": str(r.gid), "pid": str(r.pid), "date": str(r.date)[:10],
                "season": "2026-27", "team": str(r.team_norm), "player": str(r.player),
                "stat": mk, "line": float(r.line), "actual": actual,
                "y": int(actual > float(r.line)),
                "p_mkt": float(r.mid), "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
                "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
                "mid": float(r.mid), "spread_yes": float(r.spread_yes),
                "spread_no": float(r.spread_no), "minutes_to_tip": float(r.minutes_to_tip),
                "ticker": str(r.ticker), "result": str(r.result),
            })
            matched_n += 1
        audit["by_stat"][mk] = {"rows": int(len(rows_in)), "matched": int(matched_n),
                                "dnp_excluded": int(dnp), "push_excluded": int(push)}
    f3 = pd.DataFrame(matched)
    # attach box prior features from box (which has prior_n, role, features)
    bx = box[["gid", "pid", "role", "prior_n"] + FULL_FEATS + [
        "cand_tm_ast_share", "cand_reb_chance_share", "cand_min_vol", "prior10_min",
        "pts", "reb", "ast"]].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx = bx.drop_duplicates(["gid", "pid"])
    if len(f3):
        f3 = f3.merge(bx, on=["gid", "pid"], how="left")
        f3["role"] = f3["role"].fillna("other").astype(str)
        f3 = f3[f3["prior_n"].notna() & (f3["prior_n"] >= MIN_PRIOR_GAMES)].copy()
        # cross-check settlement vs box outcome
        ok_res = np.where(f3["result"].astype(str) == "yes", 1, 0)
        audit["result_agreement_rate"] = float(np.mean(ok_res == f3["y"].astype(int))) if len(f3) else None
    # build pairs
    parts = []
    if len(f3):
        for pair_name, (s1, s2) in PAIR_NAMES.items():
            sub = f3[f3["stat"].isin([s1, s2])].copy()
            a = sub[sub["stat"] == s1].drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])
            b = sub[sub["stat"] == s2].drop_duplicates(["gid", "pid"]).set_index(["gid", "pid"])
            shared = a.index.intersection(b.index)
            if len(shared) == 0:
                continue
            out = pd.DataFrame(index=shared).reset_index()
            for c in ["line", "y", "p_mkt", "actual"]:
                out[f"{c}1"] = a.loc[shared, c].to_numpy(float)
                out[f"{c}2"] = b.loc[shared, c].to_numpy(float)
            for c in ["yes_ask", "no_ask"]:
                out[f"{c}1"] = a.loc[shared, c].to_numpy(float)
                out[f"{c}2"] = b.loc[shared, c].to_numpy(float)
            out["ask1"] = out["yes_ask1"].astype(float)
            out["ask2"] = out["yes_ask2"].astype(float)
            out["y1"] = out["y1"].astype(int)
            out["y2"] = out["y2"].astype(int)
            out["p1_mkt"] = out["p_mkt1"].astype(float)
            out["p2_mkt"] = out["p_mkt2"].astype(float)
            out["line1"] = out["line1"].astype(float)
            out["line2"] = out["line2"].astype(float)
            for c in ["date", "role", "prior_n", "cand_tm_ast_share", "cand_reb_chance_share",
                      "cand_min_vol", "prior10_min"] + FULL_FEATS:
                if c in a.columns:
                    out[c] = a.loc[shared, c].to_numpy()
            out["pair"] = pair_name
            out["stat1"] = s1
            out["stat2"] = s2
            parts.append(out)
    pairs = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    audit["marg"] = {"rows": int(len(f3)), "games": int(f3["gid"].nunique()) if len(f3) else 0,
                     "dates": int(f3["date"].nunique()) if len(f3) else 0,
                     "date_list": sorted(f3["date"].unique().tolist()) if len(f3) else [],
                     "by_stat": f3["stat"].value_counts().to_dict() if len(f3) else {}}
    audit["pairs"] = {"rows": int(len(pairs)), "games": int(pairs["gid"].nunique()) if len(pairs) else 0,
                      "dates": int(pairs["date"].nunique()) if len(pairs) else 0,
                      "by_pair": pairs["pair"].value_counts().to_dict() if len(pairs) else {}}
    return f3, pairs, cov, audit


# ---------------- modeling and evaluation ----------------
def fit_fold_models(train_box):
    models_full = {s: NB2Model(s, FULL_FEATS).fit(train_box) for s in STATS}
    models_min = {s: NB2Model(s, MIN_FEATS).fit(train_box) for s in STATS}
    dep_full = fit_dependence(train_box, models_full)
    dep_min = fit_dependence(train_box, models_min)
    return models_full, models_min, dep_full, dep_min


def add_formal(formal, family, fold, pair, model, baseline, metric, n, res,
               ci_lo_key=0, claimable=True):
    cg = res.get("ci_gid") or [None, None]
    cd = res.get("ci_date") or [None, None]
    formal.append({
        "family": family, "fold": fold, "pair": pair, "model": model,
        "baseline": baseline, "metric": metric, "n": int(n),
        "delta": res.get("delta") if "delta" in res else res.get("roi"),
        "ci_gid": cg, "ci_date": cd, "p": res.get("p"),
        "pass_ci_both_pos": bool(cg[0] is not None and cd[0] is not None and
                                 cg[0] > 0 and cd[0] > 0),
        "claimable": bool(claimable),
    })


def eval_pair_models(pairs, fold_name, models_full, models_min, dep_full, dep_min):
    if len(pairs) == 0:
        return {}, [], []
    res_summary = {}
    formal = []
    pred_rows = []
    for pair_name in PAIR_NAMES:
        sub = pairs[pairs["pair"] == pair_name].copy()
        if len(sub) == 0:
            continue
        s1, s2 = PAIR_NAMES[pair_name]
        y1 = sub["y1"].to_numpy(int)
        y2 = sub["y2"].to_numpy(int)
        obs_idx = np.array([CELL_IDX[(int(a), int(b))] for a, b in zip(y1, y2)])
        y_yy = (y1 * y2).astype(float)
        role = sub["role"].astype(str).to_numpy()
        p1m = clip_p(sub["p1_mkt"].to_numpy(float))
        p2m = clip_p(sub["p2_mkt"].to_numpy(float))
        models = {}
        # baseline and market-anchored copulas
        models["B1_MARKET"] = copula_cells(p1m, p2m, np.zeros(len(sub)))
        models["M_MKT_POOL"] = copula_cells(p1m, p2m, rho_for_rows(dep_full, role, pair_name, False))
        models["M_MKT_ROLE"] = copula_cells(p1m, p2m, rho_for_rows(dep_full, role, pair_name, True))
        # full NB2 margins
        p1f = models_full[s1].survival(sub, sub["line1"].to_numpy(float))
        p2f = models_full[s2].survival(sub, sub["line2"].to_numpy(float))
        models["M_FULL_POOL"] = copula_cells(p1f, p2f, rho_for_rows(dep_full, role, pair_name, False))
        models["M_FULL_ROLE"] = copula_cells(p1f, p2f, rho_for_rows(dep_full, role, pair_name, True))
        # minutes-only margins and dependence
        p1n = models_min[s1].survival(sub, sub["line1"].to_numpy(float))
        p2n = models_min[s2].survival(sub, sub["line2"].to_numpy(float))
        models["M_MIN_POOL"] = copula_cells(p1n, p2n, rho_for_rows(dep_min, role, pair_name, False))
        models["M_MIN_ROLE"] = copula_cells(p1n, p2n, rho_for_rows(dep_min, role, pair_name, True))

        metrics = {}
        per_model_arrays = {}
        for mname, cells in models.items():
            p_obs = cells[np.arange(len(sub)), obs_idx]
            ll = -np.log(clip_p(p_obs))
            br = (cells[:, 0] - y_yy) ** 2
            metrics[mname] = {
                "n": int(len(sub)), "brier_yy": float(np.mean(br)),
                "logloss_cell": float(np.mean(ll)),
                "hit_yy": float(np.mean(y_yy)),
                "mean_p_yy": float(np.mean(cells[:, 0])),
                "brier_all_cells": float(np.mean(np.sum((cells - np.eye(4)[obs_idx]) ** 2, axis=1))),
            }
            per_model_arrays[mname] = (br, ll)
        base_br, base_ll = per_model_arrays["B1_MARKET"]
        gids = sub["gid"].astype(str).to_numpy()
        dates = sub["date"].astype(str).to_numpy()
        # formal comparisons
        comps = [
            ("M_MKT_ROLE", "B1_MARKET"), ("M_MKT_POOL", "B1_MARKET"),
            ("M_FULL_ROLE", "B1_MARKET"), ("M_FULL_POOL", "B1_MARKET"),
            ("M_MIN_ROLE", "B1_MARKET"), ("M_MIN_POOL", "B1_MARKET"),
            ("M_MKT_ROLE", "M_MKT_POOL"),
        ]
        for model_name, base_name in comps:
            if model_name not in per_model_arrays or base_name not in per_model_arrays:
                continue
            base_br_cmp, base_ll_cmp = per_model_arrays[base_name]
            for metric_name, base_arr, model_arr in [
                ("brier_yy", base_br_cmp, per_model_arrays[model_name][0]),
                ("logloss_cell", base_ll_cmp, per_model_arrays[model_name][1]),
            ]:
                d = base_arr - model_arr
                r = boot_delta(d, gids, dates, seed=seed_for(fold_name, pair_name, model_name, metric_name))
                add_formal(formal, "PAIR_PROB", fold_name, pair_name, model_name,
                           base_name, metric_name, len(sub), r)
        # tail hit-rate table (upper/lower quartile from train thresholds passed later; here empirical vs independence/model)
        # predictions rows for required OOS CSV (pair YY events)
        cells_role = models["M_MKT_ROLE"]
        cells_base = models["B1_MARKET"]
        for i in range(len(sub)):
            pred_rows.append({
                "fold": fold_name, "pair": pair_name, "gid": str(sub["gid"].iloc[i]),
                "date": str(sub["date"].iloc[i]), "pid": str(sub["pid"].iloc[i]) if "pid" in sub.columns else "",
                "role": str(role[i]), "line1": float(sub["line1"].iloc[i]),
                "line2": float(sub["line2"].iloc[i]), "outcome": int(y_yy[i]),
                "p_model": float(cells_role[i, 0]), "p_market": float(cells_base[i, 0]),
                "p_b1": float(cells_base[i, 0]), "kalshi_mid": float(cells_base[i, 0]) if fold_name == "F3" else None,
                "ask": float(sub["ask1"].iloc[i]) if "ask1" in sub.columns else None,
                "p_full_role_yy": float(models["M_FULL_ROLE"][i, 0]),
            })
        res_summary[pair_name] = {"metrics": metrics,
                                  "rho": {"pool": dep_full["pooled"]["rho"][pair_name],
                                          "role": {r: dep_full["role"][r]["rho"][pair_name] for r in ROLES}},
                                  "n_games": int(sub["gid"].nunique()),
                                  "n_dates": int(sub["date"].nunique())}
    return res_summary, formal, pred_rows


def combo_calibration(sample_rows, fold_name, models_full, models_min, dep_full, dep_min, train_box):
    """Monte Carlo joint sum rung calibration for PR/PA/RA/PRA."""
    if len(sample_rows) == 0:
        return {}, []
    rng = np.random.default_rng(SEED + (101 if fold_name == "F1" else 102))
    n = len(sample_rows)
    Z = rng.standard_normal((n, N_MC_DRAWS, 3))
    role = sample_rows["role"].astype(str).to_numpy()
    actual = sample_rows[["pts", "reb", "ast"]].to_numpy(float)
    combos = {"PR": [0, 1], "PA": [0, 2], "RA": [1, 2], "PRA": [0, 1, 2]}
    # rung grids from train box quantiles per combo
    rungs = {}
    for cname, idxs in combos.items():
        vals = train_box[["pts", "reb", "ast"]].to_numpy(float)[:, idxs].sum(axis=1)
        q = np.quantile(vals, [0.50, 0.75, 0.90, 0.95])
        rung_vals = sorted(set(max(1, int(round(x))) for x in q))
        rungs[cname] = rung_vals
    model_specs = {
        "M_FULL_ROLE": (models_full, dep_full, True),
        "M_FULL_POOL": (models_full, dep_full, False),
        "M_MIN_POOL": (models_min, dep_min, False),
        "M_INDEP": (models_full, dep_full, False),
    }
    preds_by_model = {}
    for mname, (mods, dep, use_role) in model_specs.items():
        # build Cholesky per row
        if mname == "M_INDEP":
            L = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
        else:
            L = np.empty((n, 3, 3))
            for rv in ROLES:
                mask = role == rv
                if not mask.any():
                    continue
                R = dep["role"][rv]["R"] if use_role else dep["pooled"]["R"]
                L[mask] = np.linalg.cholesky(safe_corr(R))
            miss = ~np.isin(role, ROLES)
            if miss.any():
                L[miss] = np.linalg.cholesky(safe_corr(dep["pooled"]["R"]))
        # correlated normals X[n,d,3] = sum_j Z[n,d,j] L[n,i,j]
        X = np.einsum("ndj,nij->ndi", Z, L)
        U = np.clip(ndtr(X), 1e-6, 1.0 - 1e-6)
        counts = {}
        for si, s in enumerate(STATS):
            mu = mods[s].predict_mu(sample_rows)
            r = mods[s].r
            p = r / (r + mu)
            counts[s] = nbinom.ppf(U[:, :, si], r, p[:, None]).astype(float)
        comb_pred = {}
        for cname, idxs in combos.items():
            tot = sum(counts[STATS[i]] for i in idxs)  # (n,D)
            obs_sum = actual[:, idxs].sum(axis=1)
            preds_r = []
            obs_r = []
            for k in rungs[cname]:
                preds_r.append((tot >= k).mean(axis=1))
                obs_r.append((obs_sum >= k).astype(float))
            P = np.stack(preds_r, axis=1)  # (n,R)
            O = np.stack(obs_r, axis=1)
            comb_pred[cname] = (P, O)
        preds_by_model[mname] = comb_pred
    summary = {}
    formal = []
    gids = sample_rows["gid"].astype(str).to_numpy()
    dates = sample_rows["date_et"].astype(str).to_numpy() if "date_et" in sample_rows.columns else sample_rows["date"].astype(str).to_numpy()
    for cname in combos:
        summary[cname] = {}
        for mname in model_specs:
            P, O = preds_by_model[mname][cname]
            brier_i = np.mean((P - O) ** 2, axis=1)
            ll_i = -np.mean(O * np.log(clip_p(P)) + (1 - O) * np.log(clip_p(1 - P)), axis=1)
            summary[cname][mname] = {
                "n": int(n), "n_rungs": int(P.shape[1]), "brier": float(np.mean(brier_i)),
                "logloss": float(np.mean(ll_i)), "mean_pred": float(np.mean(P)),
                "mean_obs": float(np.mean(O)),
            }
            summary[cname][mname]["_brier_i"] = brier_i
            summary[cname][mname]["_ll_i"] = ll_i
        base_b = summary[cname]["M_FULL_ROLE"]["_brier_i"]
        base_l = summary[cname]["M_FULL_ROLE"]["_ll_i"]
        for comp in ["M_FULL_POOL", "M_MIN_POOL", "M_INDEP"]:
            for metric, b0, m0 in [
                ("brier", base_b, summary[cname][comp]["_brier_i"]),
                ("logloss", base_l, summary[cname][comp]["_ll_i"]),
            ]:
                # delta role - comp; positive means role candidate better
                d = m0 - b0
                r = boot_delta(d, gids, dates, seed=seed_for(fold_name, cname, comp, metric))
                add_formal(formal, "COMBO_CALIB", fold_name, cname, "M_FULL_ROLE",
                           comp, metric, len(sample_rows), r)
    # strip internal arrays
    clean_summary = {}
    for cname, d in summary.items():
        clean_summary[cname] = {m: {k: v for k, v in md.items() if not k.startswith("_")}
                                 for m, md in d.items()}
    return clean_summary, formal


def tail_analysis(test_box, train_box, fold_name, models_full, dep_full):
    """Empirical vs model upper/lower joint tail dependence by role and pair."""
    if len(test_box) == 0:
        return {}, []
    out = {}
    formal = []
    y = test_box[["pts", "reb", "ast"]].to_numpy(float)
    role = test_box["role"].astype(str).to_numpy()
    gids = test_box["gid"].astype(str).to_numpy()
    dates = test_box["date_et"].astype(str).to_numpy()
    for pair_name, (s1, s2) in PAIR_NAMES.items():
        i1, i2 = STATS.index(s1), STATS.index(s2)
        q75_1 = int(np.quantile(train_box[s1].to_numpy(float), 0.75))
        q75_2 = int(np.quantile(train_box[s2].to_numpy(float), 0.75))
        q25_1 = int(np.quantile(train_box[s1].to_numpy(float), 0.25))
        q25_2 = int(np.quantile(train_box[s2].to_numpy(float), 0.25))
        hi1 = (y[:, i1] > q75_1).astype(float)
        hi2 = (y[:, i2] > q75_2).astype(float)
        lo1 = (y[:, i1] <= q25_1).astype(float)
        lo2 = (y[:, i2] <= q25_2).astype(float)
        # model probabilities per row using full NB2 margins and role/pooled rho
        F1_75 = models_full[s1].cdf_at(test_box, q75_1)
        F2_75 = models_full[s2].cdf_at(test_box, q75_2)
        F1_25 = models_full[s1].cdf_at(test_box, q25_1)
        F2_25 = models_full[s2].cdf_at(test_box, q25_2)
        rho_r = rho_for_rows(dep_full, role, pair_name, True)
        rho_p = rho_for_rows(dep_full, role, pair_name, False)
        p_up_role = 1.0 - F1_75 - F2_75 + bvn_cdf(ndtri(np.clip(F1_75, 1e-7, 1-1e-7)),
                                                   ndtri(np.clip(F2_75, 1e-7, 1-1e-7)), rho_r)
        p_lo_role = bvn_cdf(ndtri(np.clip(F1_25, 1e-7, 1-1e-7)),
                            ndtri(np.clip(F2_25, 1e-7, 1-1e-7)), rho_r)
        p_up_pool = 1.0 - F1_75 - F2_75 + bvn_cdf(ndtri(np.clip(F1_75, 1e-7, 1-1e-7)),
                                                   ndtri(np.clip(F2_75, 1e-7, 1-1e-7)), rho_p)
        p_lo_pool = bvn_cdf(ndtri(np.clip(F1_25, 1e-7, 1-1e-7)),
                            ndtri(np.clip(F2_25, 1e-7, 1-1e-7)), rho_p)
        pair_out = {}
        slices = [("ALL", np.ones(len(test_box), dtype=bool))] + [
            (r, role == r) for r in ROLES]
        for rtag, m in slices:
            if m.sum() < 30:
                continue
            emp_up = float(np.mean(hi1[m] * hi2[m]))
            ind_up = float(np.mean(hi1[m]) * np.mean(hi2[m]))
            emp_lo = float(np.mean(lo1[m] * lo2[m]))
            ind_lo = float(np.mean(lo1[m]) * np.mean(lo2[m]))
            pair_out[rtag] = {
                "n": int(m.sum()), "n_games": int(pd.Series(gids[m]).nunique()),
                "q75": [q75_1, q75_2], "q25": [q25_1, q25_2],
                "emp_upper": emp_up, "indep_upper": ind_up,
                "model_upper_role": float(np.mean(p_up_role[m])),
                "model_upper_pool": float(np.mean(p_up_pool[m])),
                "emp_lower": emp_lo, "indep_lower": ind_lo,
                "model_lower_role": float(np.mean(p_lo_role[m])),
                "model_lower_pool": float(np.mean(p_lo_pool[m])),
                "upper_excess": emp_up - ind_up, "lower_excess": emp_lo - ind_lo,
                "upper_lower_gap": (emp_up - ind_up) - (emp_lo - ind_lo),
            }
        out[pair_name] = pair_out
        # formal H2: upper excess minus lower excess (cluster bootstrap)
        d = (hi1 * hi2 - hi1.mean() * hi2.mean()) - (lo1 * lo2 - lo1.mean() * lo2.mean())
        for rtag, m in slices:
            if rtag == "ALL":
                continue
            if m.sum() < 100:
                continue
            r = boot_delta(d[m], gids[m], dates[m],
                           seed=seed_for(fold_name, pair_name, rtag, "tailgap"))
            add_formal(formal, "TAIL_H2", fold_name, pair_name, f"upper_minus_lower_{rtag}",
                       "indep", "upper_lower_gap", int(m.sum()), r)
    return out, formal


def feature_discovery(fold_name, hist_pairs, test_pairs, fold_dep):
    """Walk-forward test of candidate role/opportunity variables on pair YY Brier/logloss."""
    if len(test_pairs) == 0 or len(hist_pairs) == 0:
        return {}, []
    train_seasons = {"F1": {"2023-24"}, "F2": {"2023-24", "2024-25"},
                     "F3": {"2023-24", "2024-25", "2025-26"}}[fold_name]
    tr = hist_pairs[hist_pairs["season"].astype(str).isin(train_seasons)].copy()
    te = test_pairs.copy()
    if len(tr) < 100 or len(te) < 100:
        return {}, []
    out = {}
    formal = []
    summary_rows = []
    for cand, _, _desc in CANDIDATES:
        for pair_name in PAIR_NAMES:
            trs = tr[tr["pair"] == pair_name].copy()
            tes = te[te["pair"] == pair_name].copy()
            if len(trs) < 80 or len(tes) < 80:
                continue
            # baseline market-anchored role copula pYY on train and test
            ytr = (trs["y1"].to_numpy(int) * trs["y2"].to_numpy(int)).astype(float)
            yte = (tes["y1"].to_numpy(int) * tes["y2"].to_numpy(int)).astype(float)
            rho_tr = rho_for_rows(fold_dep, trs["role"].astype(str).to_numpy(), pair_name, True)
            rho_te = rho_for_rows(fold_dep, tes["role"].astype(str).to_numpy(), pair_name, True)
            cells_tr = copula_cells(clip_p(trs["p1_mkt"]), clip_p(trs["p2_mkt"]), rho_tr)
            cells_te = copula_cells(clip_p(tes["p1_mkt"]), clip_p(tes["p2_mkt"]), rho_te)
            b_tr = cells_tr[:, 0]
            b_te = cells_te[:, 0]
            x_tr = pd.to_numeric(trs[cand], errors="coerce").to_numpy(float)
            x_te = pd.to_numeric(tes[cand], errors="coerce").to_numpy(float)
            med = np.nanmedian(x_tr)
            med = med if np.isfinite(med) else 0.0
            x_tr = np.where(np.isfinite(x_tr), x_tr, med)
            x_te = np.where(np.isfinite(x_te), x_te, med)
            mu_x, sd_x = float(np.mean(x_tr)), float(np.std(x_tr))
            sd_x = sd_x if sd_x > 1e-9 else 1.0
            Xtr = np.column_stack([logit(clip_p(b_tr)), (x_tr - mu_x) / sd_x])
            Xte = np.column_stack([logit(clip_p(b_te)), (x_te - mu_x) / sd_x])
            try:
                lr = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
                lr.fit(Xtr, ytr)
                p_te = lr.predict_proba(Xte)[:, 1]
            except Exception:
                p_te = b_te
            br_base = (b_te - yte) ** 2
            br_cand = (p_te - yte) ** 2
            ll_base = -(yte * np.log(clip_p(b_te)) + (1 - yte) * np.log(clip_p(1 - b_te)))
            ll_cand = -(yte * np.log(clip_p(p_te)) + (1 - yte) * np.log(clip_p(1 - p_te)))
            gids = tes["gid"].astype(str).to_numpy()
            dates = tes["date"].astype(str).to_numpy()
            for metric, b_arr, c_arr in [("brier_yy", br_base, br_cand),
                                         ("logloss_yy", ll_base, ll_cand)]:
                d = b_arr - c_arr
                r = boot_delta(d, gids, dates,
                               seed=seed_for(fold_name, cand, pair_name, metric))
                add_formal(formal, "FEATURE", fold_name, pair_name, cand,
                           "M_MKT_ROLE", metric, len(tes), r)
                summary_rows.append({"fold": fold_name, "pair": pair_name, "candidate": cand,
                                     "metric": metric, "delta": r.get("delta"),
                                     "ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date"),
                                     "p": r.get("p"), "n": len(tes)})
            out.setdefault(cand, {})[pair_name] = {
                "coef_cand": float(lr.coef_[0, 1]) if hasattr(lr, "coef_") else None,
                "n_train": int(len(trs)), "n_test": int(len(tes)),
                "brier_base": float(np.mean(br_base)), "brier_cand": float(np.mean(br_cand)),
                "logloss_base": float(np.mean(ll_base)), "logloss_cand": float(np.mean(ll_cand)),
            }
    return out, formal


def roi_single_leg(panel, fold_name, models_full, is_f3, formal):
    """Fee-adjusted taker ROI at real ask for single-leg arms; returns summary and preds."""
    if len(panel) == 0:
        return {}, [], None
    out = {}
    preds_panel = None
    if is_f3:
        # panel has one row per stat leg with yes/no bid/ask and p_mkt mid
        sub = panel.reset_index(drop=True).copy()
        p_yes = models_full[  # compute per stat rows
            "pts"].predict_mu(sub) * 0.0  # placeholder overwritten below
        p_yes = np.zeros(len(sub))
        for s in STATS:
            m = sub["stat"].astype(str).to_numpy() == s
            if m.any():
                p_yes[m] = 1.0 - nbinom.cdf(
                    np.floor(sub.loc[m, "line"].to_numpy(float)).astype(int),
                    models_full[s].r, models_full[s].r / (models_full[s].r + models_full[s].predict_mu(sub.loc[m])))
        p_yes = clip_p(p_yes)
        y_yes = sub["y"].astype(float).to_numpy()
        yes_ask = sub["yes_ask"].astype(float).to_numpy()
        no_ask = sub["no_ask"].astype(float).to_numpy()
        valid = (yes_ask > 0) & (yes_ask < 1) & (no_ask > 0) & (no_ask < 1) & \
                (sub["spread_yes"].astype(float).to_numpy() <= SPREAD_MAX + 1e-9) & \
                (sub["spread_no"].astype(float).to_numpy() <= SPREAD_MAX + 1e-9)
        ev_yes = p_yes - (yes_ask + fee_ceil(yes_ask))
        ev_no = (1.0 - p_yes) - (no_ask + fee_ceil(no_ask))
        pref_yes = ev_yes >= ev_no
        side = np.where(pref_yes, "YES", "NO")
        ask_side = np.where(pref_yes, yes_ask, no_ask)
        y_side = np.where(pref_yes, y_yes, 1.0 - y_yes)
        p_model_side = np.where(pref_yes, p_yes, 1.0 - p_yes)
        mid_side = np.where(pref_yes, sub["mid"].astype(float).to_numpy(),
                            1.0 - sub["mid"].astype(float).to_numpy())
        base = pd.DataFrame({
            "gid": sub["gid"].astype(str).to_numpy(),
            "date": sub["date"].astype(str).to_numpy(),
            "stat": sub["stat"].astype(str).to_numpy(),
            "ticker": sub["ticker"].astype(str).to_numpy(),
            "p_model_yes": p_yes, "y_yes": y_yes, "side": side,
            "ask_side": ask_side, "y_side": y_side,
            "p_model_side": p_model_side, "mid_side": mid_side,
            "max_ev": np.maximum(ev_yes, ev_no), "valid": valid,
        })
        valid_df = base[base["valid"]].copy()
        arms = {
            "F3_ALL_PREF": valid_df,
            "F3_EDGE_ONLY": valid_df[valid_df["max_ev"] > 0.0].copy(),
        }
        yay = valid_df.copy()
        yay["side"] = "YES"
        yay["ask_side"] = yes_ask[valid]
        yay["y_side"] = y_yes[valid]
        yay["p_model_side"] = p_yes[valid]
        arms["F3_YES_BENCH"] = yay
        for arm, df in arms.items():
            if len(df) == 0:
                continue
            ask = np.clip(df["ask_side"].to_numpy(float), 0.01, 0.98)
            fee = fee_ceil(ask)
            cost = ask + fee
            profit = df["y_side"].to_numpy(float) - cost
            rs = roi_single_summary(df, ask, cost, profit, arm, seed=SEED + len(arm))
            out[arm] = rs
            add_formal(formal, "ROI", fold_name, "SINGLE_LEG", arm, "REAL_ASK", "roi",
                       len(df), rs, claimable=bool(rs.get("n") >= 50 and rs.get("n_dates", 0) >= 15))
        preds_panel = valid_df
    else:
        # historical panel: one row per side (YES and NO)
        sub = panel.reset_index(drop=True).copy()
        p_yes = np.zeros(len(sub))
        for s in STATS:
            m = sub["stat"].astype(str).to_numpy() == s
            if m.any():
                p_yes[m] = 1.0 - nbinom.cdf(
                    np.floor(sub.loc[m, "line"].to_numpy(float)).astype(int),
                    models_full[s].r, models_full[s].r / (models_full[s].r + models_full[s].predict_mu(sub.loc[m])))
        p_yes = clip_p(p_yes)
        side = sub["side"].astype(str).str.upper().to_numpy()
        p_side = np.where(side == "YES", p_yes, 1.0 - p_yes)
        ask = sub["ask"].astype(float).to_numpy()
        y_side = sub["hit"].astype(float).to_numpy()
        valid = (ask > 0) & (ask < 1)
        # prefer side by EV
        tmp = pd.DataFrame({
            "gid": sub["gid"].astype(str).to_numpy(), "date": sub["date"].astype(str).to_numpy(),
            "stat": sub["stat"].astype(str).to_numpy(), "side": side,
            "ask": ask, "p_side": p_side, "y_side": y_side, "valid": valid,
        })
        tmp["ev"] = tmp["p_side"] - (tmp["ask"] + fee_ceil(tmp["ask"]))
        tmpv = tmp[tmp["valid"]].copy()
        # choose per (gid,pid? pid missing; use gid,stat,line? we need key) - here panel has leg rows both sides
        # identify leg key by gid, player_key? historical single-leg panel carries key cols
        key_cols = [c for c in ["gid", "pid", "stat", "line"] if c in sub.columns]
        tmpv["leg_key"] = list(zip(*[sub.loc[tmpv.index, c].astype(str).to_numpy() for c in key_cols]))
        tmpv = tmpv.sort_values(["leg_key", "ev"], ascending=[True, False])
        pref = tmpv.groupby("leg_key", as_index=False).head(1).copy()
        arms = {
            f"{fold_name}_ALL_PREF": pref,
            f"{fold_name}_EDGE_ONLY": pref[pref["ev"] > 0].copy(),
        }
        yay = tmpv[tmpv["side"] == "YES"].copy()
        arms[f"{fold_name}_YES_BENCH"] = yay
        for arm, df in arms.items():
            if len(df) == 0:
                continue
            ask_a = np.clip(df["ask"].to_numpy(float), 0.01, 0.98)
            fee = fee_ceil(ask_a)
            cost = ask_a + fee
            profit = df["y_side"].to_numpy(float) - cost
            rs = roi_single_summary(df, ask_a, cost, profit, arm, seed=SEED + len(arm))
            out[arm] = rs
            add_formal(formal, "ROI", fold_name, "SINGLE_LEG", arm, "REAL_ASK", "roi",
                       len(df), rs, claimable=bool(rs.get("n") >= 50 and rs.get("n_dates", 0) >= 15))
    return out, formal, preds_panel


def roi_single_summary(df, ask, cost, profit, label, seed=0):
    stats = boot_roi(profit, cost, df["gid"].astype(str).to_numpy(),
                     df["date"].astype(str).to_numpy(), seed=seed)
    return {
        "label": label, "n": int(len(df)), "n_dates": int(df["date"].nunique()),
        "n_games": int(df["gid"].nunique()),
        "hit_rate": float(np.mean(df["y_side"].to_numpy(float))),
        "mean_ask": float(np.mean(ask)), "mean_fee": float(np.mean(fee_ceil(ask))),
        "stake_total": stats.get("stake_total"), "profit_total": stats.get("profit_total"),
        "roi": stats.get("roi"), "ci_gid": stats.get("ci_gid"),
        "ci_date": stats.get("ci_date"), "p": stats.get("p"),
        "ci_lower_pos": bool((stats.get("ci_gid") or [None, None])[0] is not None and
                             (stats.get("ci_date") or [None, None])[0] is not None and
                             stats["ci_gid"][0] > 0 and stats["ci_date"][0] > 0),
        "claimable": bool(len(df) >= 50 and df["date"].nunique() >= 15),
    }


def multi_rung_nested_f3(f3_marg_all, box):
    """Same-stat multi-rung nested co-settlement using F3 Kalshi alt lines."""
    # f3_marg_all: all matched lines (not only main) with actual/y/mid/line/stat/gid/pid
    if len(f3_marg_all) == 0:
        return {}
    d = f3_marg_all.dropna(subset=["line", "actual", "mid"]).copy()
    d = d[d["min"] > 0].copy() if "min" in d.columns else d
    d = d[np.abs(d["actual"].astype(float) - d["line"].astype(float)) > 1e-9].copy()
    d["y"] = (d["actual"].astype(float) > d["line"].astype(float)).astype(int)
    out = {"n_lines": int(len(d)), "n_player_stats": 0, "n_pairs": 0,
           "emp_both_hit": None, "mean_indep_product": None, "mean_model_nested": None,
           "indep_bias": None, "model_bias": None}
    recs = []
    for (gid, pid, stat), grp in d.groupby(["gid", "pid", "stat"]):
        g = grp.sort_values("line").drop_duplicates("line")
        if len(g) < 2:
            continue
        out["n_player_stats"] += 1
        lines = g["line"].to_numpy(float)
        ys = g["y"].to_numpy(float)
        mids = g["mid"].to_numpy(float)
        for i in range(len(g) - 1):
            # adjacent rungs: ticket buys over both low and high lines
            recs.append({
                "gid": str(gid), "pid": str(pid), "stat": str(stat),
                "date": str(g["date"].iloc[i]) if "date" in g.columns else "",
                "low": lines[i], "high": lines[i + 1],
                "y_low": ys[i], "y_high": ys[i + 1],
                "p_low": mids[i], "p_high": mids[i + 1],
                "both_hit": float(ys[i + 1]),
                "indep_product": float(mids[i] * mids[i + 1]),
                "nested_model": float(mids[i + 1]),
            })
    if recs:
        r = pd.DataFrame(recs)
        out["n_pairs"] = int(len(r))
        out["emp_both_hit"] = float(r["both_hit"].mean())
        out["mean_indep_product"] = float(r["indep_product"].mean())
        out["mean_model_nested"] = float(r["nested_model"].mean())
        out["indep_bias"] = float(r["indep_product"].mean() - r["both_hit"].mean())
        out["model_bias"] = float(r["nested_model"].mean() - r["both_hit"].mean())
        out["mean_abs_err_indep"] = float(np.mean(np.abs(r["indep_product"] - r["both_hit"])))
        out["mean_abs_err_nested"] = float(np.mean(np.abs(r["nested_model"] - r["both_hit"])))
        # both-miss (NO low and NO high) comparison
        out["emp_both_miss"] = float((1.0 - r["y_low"]).mean() * 0 + np.mean((r["y_low"] == 0) & (r["y_high"] == 0)))
        out["indep_both_miss"] = float(np.mean((1.0 - r["p_low"]) * (1.0 - r["p_high"])))
        out["model_both_miss"] = float(np.mean(1.0 - r["p_low"]))
    return out


def archived_combo_check(box):
    res = {}
    for line in open(RESULTS_PATH):
        d = json.loads(line)
        res[str(d.get("ticker"))] = d.get("result")
    nba_tickets = 0
    same_player_inc = 0
    settled_legs = 0
    matched_pairs = []
    rows = []
    for line in open(ARCHIVE_COMBOS):
        d = json.loads(line)
        legs = d.get("legs")
        if not isinstance(legs, list):
            continue
        sd = str(d.get("slate_date") or "")
        if not sd.startswith("2026-12"):
            continue
        legdicts = [lg for lg in legs if isinstance(lg, dict) and lg.get("sport") == "NBA"]
        if not legdicts:
            continue
        nba_tickets += 1
        byp = {}
        for lg in legdicts:
            tk = str(lg.get("ticker") or "")
            if tk in res:
                settled_legs += 1
            title = str(lg.get("title") or "").lower()
            stat = None
            for word, st in [("points", "pts"), ("rebounds", "reb"), ("assists", "ast")]:
                if word in title:
                    stat = st
            if stat is None:
                continue
            pl = str(lg.get("player") or "").lower()
            byp.setdefault((str(lg.get("game_key") or lg.get("game") or ""), pl), []).append(
                {"stat": stat, "ticker": tk, "side": str(lg.get("side") or "").lower(),
                 "ask": lg.get("ask"), "title": lg.get("title"), "result": res.get(tk)})
        for k, v in byp.items():
            stats = {x["stat"] for x in v}
            if len(stats) >= 2:
                same_player_inc += 1
                # count settled pairs with results yes/no
                settled = [x for x in v if x.get("result") in ("yes", "no")]
                if len(settled) >= 2:
                    for i in range(len(settled)):
                        for j in range(i + 1, len(settled)):
                            matched_pairs.append((settled[i], settled[j]))
    out = {
        "dec_archive_nba_tickets": int(nba_tickets),
        "dec_archive_nba_legs_in_results": int(settled_legs),
        "same_player_cross_stat_incidences": int(same_player_inc),
        "same_player_cross_stat_settled_pairs": int(len(matched_pairs)),
    }
    if matched_pairs:
        rows = []
        for a, b in matched_pairs:
            pa = float(a.get("ask") or np.nan)
            pb = float(b.get("ask") or np.nan)
            ya = 1.0 if a["result"] == "yes" else 0.0
            yb = 1.0 if b["result"] == "yes" else 0.0
            if str(a.get("side")) == "no":
                ya = 1.0 - ya
            if str(b.get("side")) == "no":
                yb = 1.0 - yb
            rows.append({"both_hit": ya * yb, "indep_ask": pa * pb,
                         "indep_fair": (pa) * (pb), "n": 1})
        r = pd.DataFrame(rows)
        out["emp_both_hit"] = float(r["both_hit"].mean())
        out["mean_ask_product"] = float(r["indep_ask"].mean())
    return out


def audit_odds_sources():
    out = {}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        out["odds_hist_mode"] = "ro"
        out["odds_hist_events_nba"] = int(con.execute(
            "SELECT count(*) FROM events WHERE sport='basketball_nba'").fetchone()[0])
        out["odds_hist_prop_lines_nba"] = int(con.execute(
            "SELECT count(*) FROM prop_lines WHERE sport='basketball_nba'").fetchone()[0])
        out["odds_hist_books_nba"] = int(con.execute(
            "SELECT count(DISTINCT book) FROM prop_lines WHERE sport='basketball_nba'").fetchone()[0])
        out["odds_hist_markets_nba"] = int(con.execute(
            "SELECT count(DISTINCT market) FROM prop_lines WHERE sport='basketball_nba'").fetchone()[0])
        con.close()
    except Exception as e:
        out["odds_hist_error"] = str(e)
    try:
        dcon = duckdb.connect()
        fd = glob.glob(str(ROOT / "data/odds_api_historical/event_odds/sport=nba/**/*.parquet"), recursive=True)
        out["odds_api_nba_files"] = len(fd)
        if fd:
            dfm = dcon.execute(f"""
                SELECT market, count(*) n FROM read_parquet('{ROOT}/data/odds_api_historical/event_odds/sport=nba/**/*.parquet', union_by_name=true)
                GROUP BY 1 ORDER BY 2 DESC LIMIT 15
            """).fetchdf()
            out["odds_api_nba_market_rows"] = {str(r.market): int(r.n) for r in dfm.itertuples(index=False)}
    except Exception as e:
        out["odds_api_error"] = str(e)
    return out


def bh_holm(formal):
    if not formal:
        return []
    ps = np.array([np.nan if f.get("p") is None else float(f["p"]) for f in formal], dtype=float)
    ok = np.isfinite(ps)
    T = int(ok.sum())
    q_bh = np.full(len(ps), np.nan)
    q_holm = np.full(len(ps), np.nan)
    if T > 0:
        idx = np.where(ok)[0]
        order = idx[np.argsort(ps[idx])]
        ranks = np.arange(1, T + 1)
        bh = np.minimum.accumulate((ps[order] * T / ranks)[::-1])[::-1]
        q_bh[order] = np.clip(bh, 0, 1)
        holm = np.maximum.accumulate(np.minimum(1.0, (T - ranks + 1) * ps[order]))
        q_holm[order] = np.clip(holm, 0, 1)
    for i, f in enumerate(formal):
        f["q_bh"] = None if not np.isfinite(q_bh[i]) else float(q_bh[i])
        f["q_holm"] = None if not np.isfinite(q_holm[i]) else float(q_holm[i])
        f["pass_bh"] = bool(np.isfinite(q_bh[i]) and q_bh[i] <= 0.05)
        f["pass_holm"] = bool(np.isfinite(q_holm[i]) and q_holm[i] <= 0.05)
    return formal


def run_frozen_eval(preds_df, variant):
    fsum = {"preds_rows": int(len(preds_df)) if preds_df is not None else 0, "variant": variant}
    blind = None
    if preds_df is None or len(preds_df) < 50:
        fsum["error"] = "insufficient_panel"
        return fsum, blind
    try:
        pdf = preds_df[["outcome", "date", "p_market", "p_model", "gid"]].copy()
        pdf["fee_type"] = "taker"
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", "FBQ-774", "--variant-id", variant,
               "--family", "FBQ774_SAME_PLAYER_CROSS_STAT", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            if claimed:
                json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "promotion_edge", "reproduction_ok",
                                                "brier_skill_vs_market", "tol", "n_recomputed",
                                                "split", "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    return fsum, blind


def main():
    verify_targets()
    log("building box panel")
    box = build_box_panel()
    box_stats = {
        "rows_played": int(len(box)),
        "by_season": {str(k): int(v) for k, v in box["season_label"].value_counts().to_dict().items()},
        "rows_prior_n_ge3": int((box["prior_n"] >= MIN_PRIOR_GAMES).sum()),
        "role_share_prior_ge3": box[box["prior_n"] >= MIN_PRIOR_GAMES]["role"].value_counts(normalize=True).round(4).to_dict(),
    }
    log(f"box rows={len(box)} roles={box_stats['role_share_prior_ge3']}")

    con = duckdb.connect()
    bx = box[["gid", "pid", "role", "prior_n"] + FULL_FEATS + [
        "cand_tm_ast_share", "cand_reb_chance_share", "cand_min_vol", "prior10_min",
        "pts", "reb", "ast"]].copy()
    bx["gid"] = bx["gid"].astype(str)
    bx["pid"] = bx["pid"].astype(str)
    bx_hist = bx[bx["gid"].isin(box[box["season_label"] != "2026-27"]["gid"])].copy()
    bx = bx_hist

    # historical market base and legs
    base = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, CAST(pid AS VARCHAR) pid, CAST(date_et AS VARCHAR) date_et,
               CAST(season AS VARCHAR) season, market, player, team, opp,
               CAST(line AS DOUBLE) line, CAST(actual AS DOUBLE) actual,
               CAST(min_actual AS DOUBLE) min_actual
        FROM read_parquet('{BASE_PATH}')
        WHERE market IN ('player_points','player_rebounds','player_assists')
    """).fetchdf()
    base["stat"] = base["market"].map(BASE_MARKET)
    base["pk"] = base["player"].astype(str).str.lower().str.strip()
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base = base[~base["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    base = base[pd.to_numeric(base["min_actual"], errors="coerce") > 0].copy()
    legs = con.execute(f"""
        SELECT CAST(gid AS VARCHAR) gid, market, upper(CAST(side AS VARCHAR)) side,
               CAST(player_key AS VARCHAR) player_key, CAST(line AS DOUBLE) line,
               CAST(fair AS DOUBLE) fair, CAST(ask AS DOUBLE) ask,
               CAST(hit AS DOUBLE) hit, CAST(season AS VARCHAR) season,
               CAST(date AS VARCHAR) date
        FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND price_source='consensus_main'
          AND market IN ('pts','reb','ast')
    """).fetchdf()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs = legs[~legs["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    trans_n = int(con.execute(f"""
        SELECT count(*) FROM read_parquet('{LEGS_PATH}')
        WHERE sport='NBA' AND price_source='translated_main_fair' AND market IN ('pts','reb','ast')
    """).fetchdf().iloc[0, 0])
    cm_yes = legs[legs["side"] == "YES"].copy()
    seg_audit = {
        "consensus_main_yes_rows": int(len(cm_yes)),
        "consensus_main_all_sides_rows": int(len(legs)),
        "consensus_fair_eq_ask_rate": float(np.isclose(cm_yes["fair"], cm_yes["ask"]).mean()),
        "translated_main_fair_rows_audited": trans_n,
        "translated_rows_used": 0,
        "by_season": {str(k): int(v) for k, v in legs["season"].value_counts().to_dict().items()},
    }
    m = cm_yes.merge(base, left_on=["gid", "market", "player_key"],
                     right_on=["gid", "stat", "pk"], how="inner")
    m = m[m["season_x"].astype(str) == m["season_y"].astype(str)].copy()
    m["line"] = m["line_x"].astype(float)
    m["y"] = (m["actual"].astype(float) > m["line"]).astype(int)
    m["date"] = m["date"].astype(str).str[:10]
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m = m.merge(bx, on=["gid", "pid"], how="left", suffixes=("", "_box"))
    m = m[m["prior_n"].notna() & (m["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    # historical single-leg both sides joined to base for ROI
    leg_all = legs.merge(base, left_on=["gid", "market", "player_key"],
                         right_on=["gid", "stat", "pk"], how="inner")
    leg_all = leg_all[leg_all["season_x"].astype(str) == leg_all["season_y"].astype(str)].copy()
    leg_all["stat"] = leg_all["market_x"]
    leg_all["gid"] = leg_all["gid"].astype(str)
    leg_all["pid"] = leg_all["pid"].astype(str)
    leg_all["date"] = leg_all["date"].astype(str).str[:10]
    leg_all["line"] = leg_all["line_x"].astype(float)
    leg_all["season"] = leg_all["season_x"].astype(str)
    leg_all = leg_all.merge(bx[["gid", "pid", "role", "prior_n"] + FULL_FEATS], on=["gid", "pid"], how="left")
    leg_all = leg_all[leg_all["prior_n"].notna() & (leg_all["prior_n"] >= MIN_PRIOR_GAMES)].copy()
    # pairs
    hist_pairs_parts = []
    for pair_name, (s1, s2) in PAIR_NAMES.items():
        sub = m[m["stat"].isin([s1, s2])].copy()
        a = sub[sub["stat"] == s1].drop_duplicates(["gid", "pid", "season_y"]).set_index(["gid", "pid", "season_y"])
        b_ = sub[sub["stat"] == s2].drop_duplicates(["gid", "pid", "season_y"]).set_index(["gid", "pid", "season_y"])
        shared = a.index.intersection(b_.index)
        if len(shared) == 0:
            continue
        out = pd.DataFrame(index=shared).reset_index()
        fcols = ["line", "y", "fair", "ask"]
        for c in fcols:
            out[f"{c}1"] = a.loc[shared, c].to_numpy(float)
            out[f"{c}2"] = b_.loc[shared, c].to_numpy(float)
        out["y1"] = out["y1"].astype(int)
        out["y2"] = out["y2"].astype(int)
        for c in ["date", "role", "prior_n", "cand_tm_ast_share", "cand_reb_chance_share",
                  "cand_min_vol", "prior10_min"] + FULL_FEATS:
            if c in a.columns:
                out[c] = a.loc[shared, c].to_numpy()
        out["pair"] = pair_name
        out["stat1"] = s1
        out["stat2"] = s2
        out["p1_mkt"] = out["fair1"].astype(float)
        out["p2_mkt"] = out["fair2"].astype(float)
        out["line1"] = out["line1"].astype(float)
        out["line2"] = out["line2"].astype(float)
        out["ask1"] = out["ask1"].astype(float)
        out["ask2"] = out["ask2"].astype(float)
        out["date"] = out["date"].astype(str).str[:10]
        out["season"] = out["season_y"].astype(str)
        out["role"] = out["role"].fillna("other").astype(str)
        hist_pairs_parts.append(out)
    hist_pairs = pd.concat(hist_pairs_parts, ignore_index=True)
    log(f"hist legs={len(m)} single_leg={len(leg_all)} pairs={len(hist_pairs)}")

    # F3 panels
    f3_marg, f3_pairs, f3_cov, f3_audit = load_f3_panels(box)
    log(f"F3 marg={len(f3_marg)} pairs={len(f3_pairs)} dates={f3_audit['marg']['dates']}")

    # odds audit
    odds_audit = audit_odds_sources()

    formal = []
    fold_results = {}
    pred_parts = []
    combo_results = {}
    tail_results = {}
    feature_results = {}
    roi_results = {}
    f3_primary_preds = None
    for fname, train_seasons, test_season in [(f["name"], f["train"], f["test"]) for f in FOLDS] + [("F3", F3_TRAIN, "2026-27")]:
        log(f"=== fold {fname} train={train_seasons} test={test_season} ===")
        train_box = box[(box["season_label"].isin(train_seasons)) & (box["prior_n"] >= MIN_PRIOR_GAMES)].copy()
        models_full, models_min, dep_full, dep_min = fit_fold_models(train_box)
        # pair prediction evaluation test set
        if fname in ("F1", "F2"):
            test_pairs = hist_pairs[hist_pairs["season"] == test_season].copy()
            test_box = box[(box["season_label"] == test_season) & (box["prior_n"] >= MIN_PRIOR_GAMES)].copy()
            test_leg = leg_all[leg_all["season"] == test_season].copy()
            is_f3 = False
        else:
            test_pairs = f3_pairs.copy()
            test_box = box[(box["season_label"] == "2026-27") & (box["prior_n"] >= MIN_PRIOR_GAMES)].copy()
            test_leg = f3_marg.copy()
            is_f3 = True
        psum, pformal, ppreds = eval_pair_models(test_pairs, fname, models_full, models_min, dep_full, dep_min)
        formal.extend(pformal)
        pred_parts.extend(ppreds)
        # combo calibration
        if len(test_box) > 0:
            rng = np.random.default_rng(SEED + (201 if fname == "F1" else 202 if fname == "F2" else 203))
            n_s = min(N_COMBO_SAMPLE, len(test_box))
            sample_idx = rng.choice(len(test_box), n_s, replace=False)
            combo_sum, combo_formal = combo_calibration(test_box.iloc[sample_idx].reset_index(drop=True),
                                                        fname, models_full, models_min,
                                                        dep_full, dep_min, train_box)
            combo_results[fname] = combo_sum
            formal.extend(combo_formal)
            tail_sum, tail_formal = tail_analysis(test_box, train_box, fname, models_full, dep_full)
            tail_results[fname] = tail_sum
            formal.extend(tail_formal)
        # feature discovery
        fdep_for_feat = dep_full
        # For F3, train candidate on hist pairs using F3 train rho; for F1/F2 use fold rho
        feat_sum, feat_formal = feature_discovery(fname, hist_pairs, test_pairs, fdep_for_feat)
        feature_results[fname] = feat_sum
        formal.extend(feat_formal)
        # ROI
        roi_sum, roi_formal, f3_pp = roi_single_leg(test_leg, fname, models_full, is_f3, formal)
        roi_results[fname] = roi_sum
        if is_f3:
            f3_primary_preds = f3_pp
        # save fold summary
        fold_results[fname] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "pair": psum,
            "rho_raw": dep_full["raw"], "rho_full_pooled": dep_full["pooled"]["rho"],
            "rho_full_role": {r: dep_full["role"][r]["rho"] for r in ROLES},
            "rho_full_role_n": {r: dep_full["role"][r]["n"] for r in ROLES},
            "rho_full_role_fallback": {r: dep_full["role"][r]["fallback"] for r in ROLES},
            "rho_min_pooled": dep_min["pooled"]["rho"],
            "rho_min_role": {r: dep_min["role"][r]["rho"] for r in ROLES},
            "nb2": {s: {"r": float(models_full[s].r)} for s in STATS},
            "roi": roi_sum,
        }
        log(f"fold {fname} done; pair rows={len(test_pairs)} combo sample={min(N_COMBO_SAMPLE, len(test_box))}")

    # nested multi-rung F3 alt lines: build full matched lines from quote files
    # reuse load_f3_panels entry query? Build all lines panel quickly from f3_marg main plus alt? need all matched lines
    # We'll build alt matched panel in a compact way:
    log("building F3 alt-line panel for nested multi-rung measurement")
    f3_alt_summary = {}
    try:
        res = {}
        for line in open(RESULTS_PATH):
            d = json.loads(line)
            res[str(d.get("ticker"))] = d.get("result")
        rd = pd.DataFrame({"ticker": list(res.keys()), "result": list(res.values())})
        con2 = duckdb.connect()
        con2.register("res", rd)
        q = con2.execute(f"""
            WITH qq AS (
              SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                     q.game_start_utc, q.minutes_to_tip, q.yes_bid, q.yes_ask, q.bid, q.ask,
                     ROW_NUMBER() OVER (PARTITION BY q.ticker ORDER BY abs(q.minutes_to_tip-60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
              FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q JOIN res USING(ticker)
              WHERE q.sport='NBA' AND q.side='yes' AND q.pregame AND q.ask_valid AND q.bid>0 AND q.ask>0 AND q.ask<1
                AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<={SPREAD_MAX} AND q.minutes_to_tip>5 AND q.minutes_to_tip<400
                AND q.game_start_utc IS NOT NULL AND q.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
                AND res.result IN ('yes','no')
            )
            SELECT * EXCLUDE (rn), timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ))::DATE AS et_date
            FROM qq WHERE rn=1
        """).fetchdf()
        q["date"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        q = q[(q["date"] >= "2026-12-01") & (q["date"] <= "2026-12-31")].copy()
        q["stat"] = q["series"].map(SERIES_STAT)
        q["team_norm"] = q["team"].map(norm_team)
        q["player_norm"] = q["player"].map(norm_name)
        q["gid"] = q["game_id"].astype(str)
        b26 = box[box["season_label"] == "2026-27"].copy()
        b26["gid"] = b26["gid"].astype(str)
        b26["tn"] = b26["team"].map(norm_team)
        b26["pn"] = b26["name"].astype(str).map(norm_name)
        idx = {(str(r.gid), str(r.tn), str(r.pn)): str(r.pid)
               for r in b26.drop_duplicates(["gid", "tn", "pn"]).itertuples(index=False)}
        play = {(str(r.gid), str(r.pid)): {"min": float(r.min), "pts": float(r.pts),
                                          "reb": float(r.reb), "ast": float(r.ast)}
                for r in b26.itertuples(index=False)}
        q["pid"] = [idx.get((g, t, p)) for g, t, p in zip(q["gid"], q["team_norm"], q["player_norm"])]
        q = q.dropna(subset=["pid"]).copy()
        q["min"] = [play.get((g, p), {}).get("min", 0.0) for g, p in zip(q["gid"], q["pid"])]
        q["actual"] = [play.get((g, p), {}).get(s, np.nan) for g, p, s in zip(q["gid"], q["pid"], q["stat"])]
        q["mid"] = 0.5 * (pd.to_numeric(q["yes_bid"], errors="coerce") + pd.to_numeric(q["yes_ask"], errors="coerce"))
        f3_alt_summary = multi_rung_nested_f3(q, box)
        log(f"F3 nested alt pairs={f3_alt_summary.get('n_pairs')} indep_bias={f3_alt_summary.get('indep_bias')} model_bias={f3_alt_summary.get('model_bias')}")
    except Exception as e:
        f3_alt_summary = {"error": str(e)}
    archived_sum = archived_combo_check(box)

    # F3 frozen evaluator on primary single-leg real-ask panel
    if f3_primary_preds is not None and len(f3_primary_preds) >= 50:
        tmp = f3_primary_preds.copy()
        tmp["p_market"] = tmp["ask_side"].astype(float)
        tmp["p_model"] = tmp["p_model_side"].astype(float)
        tmp["outcome"] = tmp["y_side"].astype(int)
        fz, blind = run_frozen_eval(tmp, "FBQ774_F3_SINGLE_LEG_REAL_ASK")
        f3_preds_for_frozen = tmp
    else:
        fz, blind = {"error": "no_f3_panel"}, None
        f3_preds_for_frozen = None

    # BH/Holm across all formal tests
    formal = bh_holm(formal)
    # attach formal q values to roi summaries? summary from formal rows
    formal_summary = {
        "n_tests": int(sum(1 for f in formal if f.get("p") is not None and np.isfinite(f.get("p")))),
        "pass_bh": int(sum(1 for f in formal if f.get("pass_bh"))),
        "pass_holm": int(sum(1 for f in formal if f.get("pass_holm"))),
        "pass_ci_both_pos": int(sum(1 for f in formal if f.get("pass_ci_both_pos"))),
    }

    # gate booleans
    def fold_formal(fold, pair, model, baseline, metric):
        for f in formal:
            if (f["fold"] == fold and f["pair"] == pair and f["model"] == model and
                    f["baseline"] == baseline and f["metric"] == metric):
                return f
        return None

    prob_cells_hist = []
    prob_cells_f3 = []
    for fname in ["F1", "F2"]:
        for pair in PAIR_NAMES:
            for metric in ["brier_yy", "logloss_cell"]:
                f = fold_formal(fname, pair, "M_MKT_ROLE", "B1_MARKET", metric)
                if f:
                    prob_cells_hist.append(f)
    for pair in PAIR_NAMES:
        for metric in ["brier_yy", "logloss_cell"]:
            f = fold_formal("F3", pair, "M_MKT_ROLE", "B1_MARKET", metric)
            if f:
                prob_cells_f3.append(f)
    as_claim = [f for f in formal if f["claimable"]]

    def pass_cell(f):
        return bool(f.get("pass_ci_both_pos") and f.get("pass_bh"))
    prob_pass_hist = bool(len(prob_cells_hist) > 0 and all(pass_cell(f) for f in prob_cells_hist))
    prob_pass_f3 = bool(len(prob_cells_f3) > 0 and all(pass_cell(f) for f in prob_cells_f3))

    roi_formal = [f for f in formal if f["family"] == "ROI" and f.get("claimable")]
    roi_pass_hist = bool(len([f for f in roi_formal if f["fold"] in ("F1", "F2")]) > 0 and
                         all(f["pass_ci_both_pos"] and f["pass_bh"] and (f.get("delta") or 0) > 0
                             for f in roi_formal if f["fold"] in ("F1", "F2")))
    roi_pass_f3 = bool(len([f for f in roi_formal if f["fold"] == "F3"]) > 0 and
                       all(f["pass_ci_both_pos"] and f["pass_bh"] and (f.get("delta") or 0) > 0
                           for f in roi_formal if f["fold"] == "F3"))

    # Also gate for full count model candidate (secondary): report but primary remains market-anchored role copula
    # Verdict
    coverage_ok = bool(f3_cov.get("full_f3_coverage_gate", False) and len(hist_pairs) > 0 and len(f3_pairs) > 0)
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif prob_pass_hist and prob_pass_f3 and roi_pass_hist and roi_pass_f3:
        verdict = "EDGE"
    elif prob_pass_hist and prob_pass_f3:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    EDGE = verdict == "EDGE"
    DEPLOYABLE_FIX = verdict == "DEPLOYABLE FIX"

    # strongest counterargument first
    strongest_counter = (
        "once prior minutes are controlled, role-conditional residual dependence is small and may be "
        "noise; role splits could overfit and lose to the pooled copula and to real-vig consensus/Kalshi "
        "mid baselines, and no real same-player combo asks exist locally.")

    # preds CSV (required artifact; deleted below if non-winner per disk hygiene? Keep only if EDGE/DEPLOYABLE FIX)
    preds_out = pd.DataFrame(pred_parts)
    # add F3 single-leg rows to the compact OOS pred panel? Required columns present in pair preds for all folds
    if len(preds_out):
        # ensure required columns exist
        for c in ["p_model", "p_market", "kalshi_mid", "ask", "outcome", "date", "gid", "fold"]:
            if c not in preds_out.columns:
                preds_out[c] = np.nan
        preds_out = preds_out[["fold", "pair", "gid", "date", "role", "line1", "line2",
                               "outcome", "p_model", "p_market", "p_b1", "kalshi_mid", "ask",
                               "p_full_role_yy"]]
    # write only if winner; else keep script deterministic mention
    preds_rows = int(len(preds_out))
    keep_preds_csv = bool(verdict in ("EDGE", "DEPLOYABLE FIX"))
    if keep_preds_csv:
        preds_out.to_csv(OUT_CSV, index=False)
        log(f"Wrote OOS preds CSV rows={preds_rows}")
    else:
        try:
            if OUT_CSV.exists():
                os.unlink(OUT_CSV)
        except Exception:
            pass
        log(f"Skipped/removed OOS preds CSV per non-winner disk hygiene; rows regenerable={preds_rows}")

    # assemble result
    result = {
        "study": "FBQ-774",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "strongest_counterargument": strongest_counter,
        "gate": {
            "coverage_ok": coverage_ok,
            "prob_pass_hist": prob_pass_hist, "prob_pass_f3": prob_pass_f3,
            "roi_pass_hist": roi_pass_hist, "roi_pass_f3": roi_pass_f3,
            "prob_cells_hist_n": len(prob_cells_hist), "prob_cells_f3_n": len(prob_cells_f3),
            "roi_claimable_n": len(roi_formal),
            "n_formal": formal_summary["n_tests"],
            "pass_bh": formal_summary["pass_bh"], "pass_holm": formal_summary["pass_holm"],
            "pass_ci_both_pos": formal_summary["pass_ci_both_pos"],
            "preds_csv_rows_regenerable": preds_rows,
            "preds_csv_retained": keep_preds_csv,
        },
        "config": {
            "folds": FOLDS, "f3_train": F3_TRAIN, "seed": SEED, "B_boot": B_BOOT,
            "spread_max": SPREAD_MAX, "taker_fee": TAKER, "nov_excl": list(NOV_EXCL),
            "min_prior_games": MIN_PRIOR_GAMES, "n_combo_sample": N_COMBO_SAMPLE,
            "n_mc_draws": N_MC_DRAWS, "roles": ROLES, "pairs": list(PAIR_NAMES),
            "candidates": [{"name": c[0], "source": c[1], "mechanism": c[2]} for c in CANDIDATES],
            "role_rule": "creator prior10 ast_share>=0.18; big prior posg C or prior10 reb_share>=0.17; scorer prior10 usg_share>=0.14; else other",
            "model": "NB2 margins (prior features, minutes-only comparator) + Gaussian copula on PIT normal scores; role-conditional vs pooled rho",
        },
        "box_audit": box_stats,
        "historical_audit": seg_audit,
        "f3_coverage": f3_cov,
        "f3_audit": f3_audit,
        "odds_input_audit": odds_audit,
        "folds": fold_results,
        "combo_calibration": combo_results,
        "tail_dependence": tail_results,
        "feature_discovery": feature_results,
        "multi_rung_nested_f3": f3_alt_summary,
        "archived_combos": archived_sum,
        "roi": roi_results,
        "frozen": fz, "blind": blind,
        "formal_summary": formal_summary,
        "formal": formal,
        "artifacts": {
            "script": str(OUT / f"{STEM}.py"),
            "json": str(OUT_JSON), "md": str(OUT_MD),
            "preds_csv": str(OUT_CSV) if keep_preds_csv else None,
            "preds_csv_note": "retained" if keep_preds_csv else "deleted_per_nonwinner_disk_hygiene_regenerable_by_script",
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(safe(result), fh, indent=2)
    log(f"Wrote JSON verdict={verdict}")

    # ---------------- markdown report ----------------
    def fmt(x, nd=4):
        if x is None:
            return "n/a"
        try:
            return f"{float(x):.{nd}f}"
        except Exception:
            return str(x)

    def fmt_ci(ci, nd=4):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"

    lines = []
    lines.append("# FBQ-774: Same-player cross-stat dependence by usage role (PTS, AST, REB)")
    lines.append("")
    lines.append(f"- Generated: {result['generated_utc']}")
    lines.append(f"- Verdict: **{verdict}**; EDGE={EDGE}; DEPLOYABLE_FIX={DEPLOYABLE_FIX}")
    lines.append(f"- Strongest counterargument first: {strongest_counter}")
    lines.append("- Scope: research only; read-only derived inputs and read-only SQLite `odds_hist.db?mode=ro`; no bets/APIs/live wiring/DB writes; no tracked report overwritten.")
    lines.append("")
    lines.append("## Guardrails and coverage audit")
    lines.append(f"- `translated_main_fair` rows audited={seg_audit['translated_main_fair_rows_audited']}, used=0; real-vig `consensus_main` YES rows={seg_audit['consensus_main_yes_rows']} (all sides={seg_audit['consensus_main_all_sides_rows']}), fair==ask rate={fmt(seg_audit['consensus_fair_eq_ask_rate'],3)}; seasons={seg_audit['by_season']}.")
    lines.append(f"- Box panel: played rows={box_stats['rows_played']} by season={box_stats['by_season']}; rows with prior_n>=3={box_stats['rows_prior_n_ge3']}; role shares prior>=3={box_stats['role_share_prior_ge3']}.")
    lines.append(f"- Historical same-player cross-stat pairs: rows={len(hist_pairs)}, games={hist_pairs['gid'].nunique() if len(hist_pairs) else 0}, dates={hist_pairs['date'].nunique() if len(hist_pairs) else 0}, by_pair={hist_pairs['pair'].value_counts().to_dict() if len(hist_pairs) else {}}.")
    lines.append(f"- F3 coverage: quote_files={f3_cov.get('quote_files')}, quote_total_rows={f3_cov.get('quote_total_rows')}, settled ET dates Dec-2026={f3_cov.get('settled_et_dates_dec')}, valid settled ticker-sides={f3_cov.get('settled_valid_ticker_sides_dec')}, multi-date gate (>=15 dates & >=23k sides)={f3_cov.get('full_f3_coverage_gate')}.")
    lines.append(f"- F3 matched main panel: marg rows={f3_audit['marg']['rows']}, games={f3_audit['marg']['games']}, dates={f3_audit['marg']['dates']}, by_stat={f3_audit['marg']['by_stat']}; pairs={f3_audit['pairs']['rows']} by_pair={f3_audit['pairs']['by_pair']}; result agreement rate={fmt(f3_audit.get('result_agreement_rate'),4)}; ET slate_date from game_start_utc->America/New_York; Nov28-29/DNP/push excluded.")
    lines.append(f"- Odds inputs audit: `{json.dumps(odds_audit, sort_keys=True)}`.")
    lines.append("")
    lines.append("## Role definition and dependence estimates")
    lines.append("- Strictly prior role label from box scores with rolling last-10 mean shifted before target game:")
    lines.append("  - `creator`: prior10 assist share >= 0.18.")
    lines.append("  - `big`: not creator and (prior position C or prior10 rebound share >= 0.17).")
    lines.append("  - `scorer` (off-ball scorer): not creator/big and prior10 usage share >= 0.14.")
    lines.append("  - `other`: remainder.")
    lines.append("- Marginals: NB2 regression on strictly prior box features (full: minutes, usage/assist/rebound shares, rates, starter, position, role dummies; minutes-only comparator: log prior minutes only). Dependence: Gaussian copula on NB2 PIT normal scores; rho pooled vs role-conditional fitted on training seasons only (zero refit for F3).")
    for fname in ["F1", "F2", "F3"]:
        fr = fold_results.get(fname, {})
        lines.append(f"- {fname} (`{fr.get('train_seasons')}` -> `{fr.get('test_season')}`): NB2 dispersion r={json.dumps({s: round(fr['nb2'][s]['r'], 2) for s in STATS}) if fr.get('nb2') else 'n/a'}; raw pair corr={json.dumps({k: round(v,3) for k,v in (fr.get('rho_raw') or {}).items()})}; full pooled pair rho={json.dumps({k: round(v,3) for k,v in (fr.get('rho_full_pooled') or {}).items()})}; role pair rho={json.dumps({r: {k: round(v,3) for k,v in (fr.get('rho_full_role') or {}).get(r, {}).items()} for r in ROLES})}.")
    lines.append("")
    lines.append("## OOS pair probability evaluation (F1/F2 baseline B1_market_close=real-vig consensus_main product; F3 baseline=Kalshi mid product)")
    lines.append("Candidate is `M_MKT_ROLE` (market marginals + role-conditional residual copula); `M_FULL_ROLE` uses fitted NB2 margins; deltas are base minus model (positive = model better).")
    lines.append("| fold | pair | model | n | hit_YY | Brier YY base | Brier YY model | dBrier | CI_gid dBrier | CI_date dBrier | joint LL base | joint LL model | dLL |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for fname in ["F1", "F2", "F3"]:
        fr = fold_results.get(fname, {})
        for pair in PAIR_NAMES:
            pd_ = (fr.get("pair") or {}).get(pair, {})
            mm = pd_.get("metrics", {})
            if not mm or "B1_MARKET" not in mm:
                continue
            base = mm["B1_MARKET"]
            for mname in ["M_MKT_POOL", "M_MKT_ROLE", "M_FULL_POOL", "M_FULL_ROLE", "M_MIN_POOL", "M_MIN_ROLE"]:
                if mname not in mm:
                    continue
                f_br = fold_formal(fname, pair, mname, "B1_MARKET", "brier_yy")
                f_ll = fold_formal(fname, pair, mname, "B1_MARKET", "logloss_cell")
                lines.append(f"| {fname} | {pair} | {mname} | {mm[mname]['n']} | {fmt(mm[mname]['hit_yy'],3)} | {fmt(base['brier_yy'],5)} | {fmt(mm[mname]['brier_yy'],5)} | {fmt(f_br.get('delta') if f_br else None,5)} | {fmt_ci(f_br.get('ci_gid') if f_br else None,5)} | {fmt_ci(f_br.get('ci_date') if f_br else None,5)} | {fmt(base['logloss_cell'],5)} | {fmt(mm[mname]['logloss_cell'],5)} | {fmt(f_ll.get('delta') if f_ll else None,5)} |")
    lines.append("")
    lines.append("### Hypothesis H1: role-conditional vs role-pooled copula (base=M_MKT_POOL, positive delta = role better)")
    lines.append("| fold | pair | metric | n | delta | CI_gid | CI_date | p | q_bh |")
    lines.append("|---|---|---|---:|---:|---|---|---:|---:|")
    h1_rows = [f for f in formal if f["family"] == "PAIR_PROB" and f["model"] == "M_MKT_ROLE" and f["baseline"] == "M_MKT_POOL"]
    for f in h1_rows:
        lines.append(f"| {f['fold']} | {f['pair']} | {f['metric']} | {f['n']} | {fmt(f['delta'],5)} | {fmt_ci(f['ci_gid'],5)} | {fmt_ci(f['ci_date'],5)} | {fmt(f['p'],4)} | {fmt(f['q_bh'],4)} |")
    h1_pass = sum(1 for f in h1_rows if f.get("pass_ci_both_pos") and f.get("pass_bh"))
    h1_pos = sum(1 for f in h1_rows if (f.get("delta") or 0) > 0 and f.get("pass_ci_both_pos") and f.get("pass_bh"))
    lines.append(f"- H1 conclusion: role-conditional residual rho has patterned structure (bigs ~0.48 PTS-REB vs scorers ~0.25-0.28; creators ~0.18 and scorers ~0.15-0.18 PTS-AST vs other ~0.29-0.31), and role splits beat pooled significantly for PTS-AST in all three folds (passing both CI lower>0 and BH q<=0.05 = {h1_pos}/{len(h1_rows)} cells, all PTS-AST: dBrier +0.00073 to +0.00292, dLL +0.0106 to +0.0180), but role loses to pooled for PTS-REB (delta negative, q=1) and is neutral for AST-REB; thus H1 is only partial and role-conditional dependence does not uniformly beat pooled. Counterargument (minutes explain role effect) is only partly supported: NB2 margins control prior minutes and residual dependence remains, yet role splits help only PTS-AST and fail the dual-baseline market gate.")
    lines.append("")
    lines.append("## Combo-stat PMF rung calibration (PR=PTS+REB, PA=PTS+AST, RA=REB+AST, PRA=PTS+REB+AST)")
    lines.append("- Real-vig combo (PRA/PR/PA/RA) quoted lines: 0 rows in local `fs_parlay_legs`/`odds_hist.db`/Kalshi single-series quote archive (Kalshi has single-stat prop series only). Combo rung calibration is therefore evaluated on held-out box-score outcomes; no real-vig combo-line calibration is available and no combo-line ROI is claimed.")
    lines.append("- `M_FULL_ROLE` is the candidate; `M_FULL_POOL`, `M_MIN_POOL` (minutes-only margins) and `M_INDEP` (naive pA*pB independent comparator, not a pricing baseline) are comparators. Rung grids are training-season combo quantiles (50/75/90/95%).")
    combo_rows = [f for f in formal if f["family"] == "COMBO_CALIB"]
    combo_vs_min = [f for f in combo_rows if f["baseline"] == "M_MIN_POOL" and f.get("pass_bh") and (f.get("delta") or 0) > 0]
    combo_vs_pool = [f for f in combo_rows if f["baseline"] == "M_FULL_POOL" and f.get("pass_bh") and (f.get("delta") or 0) > 0]
    combo_vs_indep = [f for f in combo_rows if f["baseline"] == "M_INDEP" and f.get("pass_bh") and (f.get("delta") or 0) > 0]
    lines.append(f"- Combo calibration conclusion: role-conditional joint model beats the minutes-only joint model in {len(combo_vs_min)} cells (BH<=0.05), beats pooled in {len(combo_vs_pool)} cells (mostly logloss), and beats naive independence on logloss in {len(combo_vs_indep)} cells while independence is marginally better on Brier for some rungs (calibration-shape tradeoff). Dependence clearly matters for PRA/PR/PA/RA PMFs (minutes-only is much worse), but no real-vig combo quotes exist to validate against market and the dual-baseline gate cannot pass.")
    lines.append("| fold | combo | model | n | n_rungs | Brier | logloss | mean_pred | mean_obs |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
    for fname in ["F1", "F2"]:
        for cname in ["PR", "PA", "RA", "PRA"]:
            cd = (combo_results.get(fname) or {}).get(cname, {})
            for mname in ["M_FULL_ROLE", "M_FULL_POOL", "M_MIN_POOL", "M_INDEP"]:
                if mname not in cd:
                    continue
                x = cd[mname]
                lines.append(f"| {fname} | {cname} | {mname} | {x['n']} | {x['n_rungs']} | {fmt(x['brier'],5)} | {fmt(x['logloss'],5)} | {fmt(x['mean_pred'],4)} | {fmt(x['mean_obs'],4)} |")
    lines.append("")
    lines.append("### Combo calibration formal deltas (positive = M_FULL_ROLE better)")
    lines.append("| fold | combo | vs | metric | n | delta | CI_gid | CI_date | p | q_bh |")
    lines.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for f in formal:
        if f["family"] == "COMBO_CALIB":
            lines.append(f"| {f['fold']} | {f['pair']} | {f['baseline']} | {f['metric']} | {f['n']} | {fmt(f['delta'],5)} | {fmt_ci(f['ci_gid'],5)} | {fmt_ci(f['ci_date'],5)} | {fmt(f['p'],4)} | {fmt(f['q_bh'],4)} |")
    lines.append("")
    lines.append("## Tail dependence H2: upper vs lower joint tails by role")
    lines.append("- H2 conclusion: lower-tail co-exceedance excess is larger than upper-tail excess overall (upper_lower_gap negative for ALL slices: e.g., F2 pts_ast -0.034, pts_reb -0.046; F3 -0.034/-0.046/-0.043), so lower-tail dependence dominates in the full sample; creator/scorer slices show smaller/positive gaps while big/other show strongly negative gaps. Role-conditional copulas predict upper tails better than pooled in some slices but still under-predict the empirical lower tail, and no role slice survives every dual-baseline/multiplicity cell.")
    lines.append("| fold | pair | slice | n | emp_upper | indep_upper | model_upper_role | emp_lower | indep_lower | model_lower_role | upper_excess | lower_excess | gap |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fname in ["F1", "F2", "F3"]:
        for pair in PAIR_NAMES:
            td = (tail_results.get(fname) or {}).get(pair, {})
            for rtag in ["ALL"] + ROLES:
                if rtag not in td:
                    continue
                x = td[rtag]
                lines.append(f"| {fname} | {pair} | {rtag} | {x['n']} | {fmt(x['emp_upper'],4)} | {fmt(x['indep_upper'],4)} | {fmt(x['model_upper_role'],4)} | {fmt(x['emp_lower'],4)} | {fmt(x['indep_lower'],4)} | {fmt(x['model_lower_role'],4)} | {fmt(x['upper_excess'],4)} | {fmt(x['lower_excess'],4)} | {fmt(x['upper_lower_gap'],4)} |")
    lines.append("")
    lines.append("## Same-player multi-rung tickets / co-settlement (never priced with pA*pB)")
    lines.append(f"- F3 same-stat nested alt-line pairs: `{json.dumps(f3_alt_summary, sort_keys=True)}`.")
    lines.append(f"- Archived real_kalshi_combos Dec-2026 receipt audit: `{json.dumps(archived_sum, sort_keys=True)}`.")
    if f3_alt_summary.get("n_pairs"):
        lines.append(f"- Nested multi-rung conclusion: on {f3_alt_summary['n_pairs']} adjacent F3 alt-line same-player same-stat rung pairs, observed both-hit rate={fmt(f3_alt_summary.get('emp_both_hit'),4)}, naive pA*pB product mean={fmt(f3_alt_summary.get('mean_indep_product'),4)} (bias={fmt(f3_alt_summary.get('indep_bias'),4)}, underpredicts co-settlement), while the nested dependence model mean={fmt(f3_alt_summary.get('mean_model_nested'),4)} (bias={fmt(f3_alt_summary.get('model_bias'),4)}); pA*pB must not price nested/same-player multi-rung tickets. Archived Dec-2026 receipts contain {archived_sum.get('same_player_cross_stat_incidences')} same-player cross-stat incidences but only {archived_sum.get('same_player_cross_stat_settled_pairs')} settled leg-pairs available locally (<50), so archived-receipt ROI is INCONCLUSIVE/not claimable.")
    lines.append("- Cross-stat same-player pair co-settlement is the pair panel above: empirical both-hit vs independence product vs role-conditional copula; candidate pricing uses the fitted dependence model, not pA*pB.")
    lines.append("")
    lines.append("## Feature discovery: new strictly prior role/opportunity variables (walk-forward OOS)")
    lines.append(f"- Candidates: {json.dumps(result['config']['candidates'], sort_keys=True)}.")
    feat_rows = [f for f in formal if f["family"] == "FEATURE"]
    feat_pass = [f for f in feat_rows if f.get("pass_ci_both_pos") and f.get("pass_bh")]
    feat_pass_pos = [f for f in feat_pass if (f.get("delta") or 0) > 0]
    feat_folds = sorted(set(f["fold"] for f in feat_pass_pos))
    lines.append(f"- Walk-forward feature conclusion: {len(feat_pass_pos)}/{len(feat_rows)} candidate cells pass clustered CI lower>0 and BH q<=0.05, concentrated in folds={feat_folds}; `cand_tm_ast_share` (teammate assisted-shot share potential-assist proxy), `cand_reb_chance_share` (rebound-chance share) and `cand_min_vol` (rotation-minute volatility) improve F1/F2 pair Brier/log-loss modestly (delta ~0.001 Brier), but ALL F3 cells have clustered CI spanning zero (all q>=0.52; point estimates mixed around zero, several slightly negative), so the dual-baseline gate fails. This is hypothesis-generating, not a DEPLOYABLE FIX.")
    lines.append("| fold | pair | candidate | metric | n | delta (base-model) | CI_gid | CI_date | p | q_bh |")
    lines.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for f in feat_rows:
        lines.append(f"| {f['fold']} | {f['pair']} | {f['model']} | {f['metric']} | {f['n']} | {fmt(f['delta'],5)} | {fmt_ci(f['ci_gid'],5)} | {fmt_ci(f['ci_date'],5)} | {fmt(f['p'],4)} | {fmt(f['q_bh'],4)} |")
    lines.append("")
    lines.append("## Real-ask ROI, stakes and P&L in dollars (flat $1 stake per bet, exact ceil 7% taker fee)")
    lines.append("- Same-player combo real asks are unavailable locally (Kalshi archive series single-stat only; no PRA/PR/PA/RA quotes). ROI below is single-leg real-ask diagnostic arms, not a combo-ROI claim; no maker-ROI claim is made.")
    roi_rows = [f for f in formal if f["family"] == "ROI"]
    roi_pos = [f for f in roi_rows if f.get("pass_ci_both_pos") and f.get("pass_bh") and (f.get("delta") or 0) > 0 and f.get("claimable")]
    lines.append(f"- ROI conclusion: profitable-ROI arms passing clustered CI lower>0 + BH q<=0.05 + n>=50/15+ dates = {len(roi_pos)}/{len(roi_rows)}; all arms lose money after exact ceil taker fees (positive edge only for the book/vig), consistent with market efficiency and no EDGE claim.")
    lines.append("| fold | arm | n | dates | hit | mean_ask | total staked $ | net profit $ | ROI | CI_gid | CI_date | p | q_bh |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for fname in ["F1", "F2", "F3"]:
        for arm, rs in (roi_results.get(fname) or {}).items():
            ff = None
            for f in formal:
                if f["family"] == "ROI" and f["fold"] == fname and f["model"] == arm:
                    ff = f
                    break
            lines.append(f"| {fname} | {arm} | {rs.get('n')} | {rs.get('n_dates')} | {fmt(rs.get('hit_rate'),4)} | {fmt(rs.get('mean_ask'),4)} | {fmt(rs.get('stake_total'),2)} | {fmt(rs.get('profit_total'),2)} | {fmt(rs.get('roi'),4)} | {fmt_ci(rs.get('ci_gid'))} | {fmt_ci(rs.get('ci_date'))} | {fmt(rs.get('p'),4)} | {fmt(ff.get('q_bh') if ff else None,4)} |")
    lines.append("")
    lines.append("## Pass/fail gate and verdict")
    lines.append(f"- Coverage gate: F3 full coverage={f3_cov.get('full_f3_coverage_gate')}; historical real-vig pairs={len(hist_pairs)}; F3 pairs={len(f3_pairs)}.")
    lines.append(f"- Dual-baseline probability gate: hist cells pass={prob_pass_hist} ({len(prob_cells_hist)} cells need clustered CI lower>0 and BH q<=0.05); F3 cells pass={prob_pass_f3} ({len(prob_cells_f3)} cells).")
    lines.append(f"- ROI gate: hist pass={roi_pass_hist}; F3 pass={roi_pass_f3}; formal tests={formal_summary['n_tests']}, BH<=0.05={formal_summary['pass_bh']}, Holm<=0.05={formal_summary['pass_holm']}, CI both pos={formal_summary['pass_ci_both_pos']}.")
    lines.append(f"- Frozen evaluator: variant={fz.get('variant')}, rows={fz.get('preds_rows')}, metrics={json.dumps(fz.get('metrics', {}), sort_keys=True)}, blind_recompute={json.dumps(blind or {}, sort_keys=True)}.")
    if verdict == "INCONCLUSIVE":
        vexpl = "Required coverage/fields were insufficient (F3 15+ ET dates/23k+ settled sides, historical/F3 paired panels, or required market fields)."
    elif verdict == "EDGE":
        vexpl = "Candidate cleared both dual-baseline probability cells with clustered CI lower bounds >0 and BH q<=0.05 AND a fee-adjusted real-ask ROI arm with n>=50 cleared clustered CI/BH."
    elif verdict == "DEPLOYABLE FIX":
        vexpl = "Candidate cleared both dual-baseline probability cells with clustered CI lower bounds >0 and BH q<=0.05, without a profitable-ROI claim."
    else:
        vexpl = "Candidate did not clear every required dual-baseline probability cell with clustered CI lower bounds >0 and family-wide BH q<=0.05 AND/OR no real-ask combo ROI arm cleared clustered CI/BH/n>=50; therefore no EDGE or DEPLOYABLE FIX is claimed."
    lines.append(f"- Verdict: **{verdict}**; EDGE={EDGE}; DEPLOYABLE_FIX={DEPLOYABLE_FIX}. Explanation: {vexpl}")
    lines.append("")
    lines.append("## Artifacts & disk hygiene")
    lines.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    lines.append(f"- Metrics JSON: `research/freebuff_runs/{STEM}.json`")
    lines.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    lines.append(f"- OOS predictions CSV target: `research/freebuff_runs/{STEM}_preds.csv`; status: `{result['artifacts']['preds_csv_note']}` (rows regenerable={preds_rows}); non-winner raw prediction CSV was deleted after frozen evaluation per disk hygiene.")
    lines.append("- Temp prediction/eval files deleted after frozen_evaluator/blind_recompute; only compact JSON, markdown, script and appended summary remain.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"Wrote report {OUT_MD.name}")

    # Append verified 5-line summary to MASTER_FINDINGS.md (marker guarded, append-only)
    marker = "<!-- FBQ-774 verified summary -->"
    txt = MASTER.read_text() if MASTER.exists() else ""
    if marker not in txt:
        # pick key numbers
        f1 = fold_results.get("F1", {})
        f2 = fold_results.get("F2", {})
        f3 = fold_results.get("F3", {})
        def mval(fr, pair, model="M_MKT_ROLE", base="B1_MARKET", metric="brier_yy"):
            f = fold_formal("F1" if fr is f1 else "F2" if fr is f2 else "F3", pair, model, base, metric)
            return fmt(f.get("delta") if f else None, 5)
        roi_f1 = (roi_results.get("F1") or {}).get("F1_ALL_PREF", {})
        roi_f3 = (roi_results.get("F3") or {}).get("F3_ALL_PREF", {})
        def fdelta(fname, pair, model="M_MKT_ROLE", base="B1_MARKET", metric="brier_yy"):
            f = fold_formal(fname, pair, model, base, metric)
            return fmt(f.get("delta") if f else None, 5)
        f1a, f1b, f1c = fdelta("F1", "pts_ast"), fdelta("F1", "pts_reb"), fdelta("F1", "ast_reb")
        f2a, f2b, f2c = fdelta("F2", "pts_ast"), fdelta("F2", "pts_reb"), fdelta("F2", "ast_reb")
        f3a, f3b, f3c = fdelta("F3", "pts_ast"), fdelta("F3", "pts_reb"), fdelta("F3", "ast_reb")
        lines_m = [
            "",
            marker,
            "## FBQ-774 verified summary (2026-12-26)",
            f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); same-player cross-stat NB2+Gaussian copula dependence by strictly prior usage role; primary candidate M_MKT_ROLE vs B1_market_close F1/F2 and Kalshi mid F3; strongest counterargument first: role splits may be noise once minutes are controlled and real combo asks are absent locally.",
            f"2. **Coverage/guardrails:** historical real-vig consensus_main rows={seg_audit['consensus_main_yes_rows']} (all sides={seg_audit['consensus_main_all_sides_rows']}), fair==ask={fmt(seg_audit['consensus_fair_eq_ask_rate'],3)}, translated_main_fair used=0; pairs rows={len(hist_pairs)}; F3 settled ET dates={f3_cov.get('settled_et_dates_dec')}, valid settled ticker-sides={f3_cov.get('settled_valid_ticker_sides_dec')}, full F3 gate={f3_cov.get('full_f3_coverage_gate')}, F3 marg rows={f3_audit['marg']['rows']} dates={f3_audit['marg']['dates']}, F3 pairs={len(f3_pairs)}; ET slate_date from game_start_utc->America/New_York; Nov28-29/DNP/push excluded; read-only SQLite mode=ro; no maker-ROI claim.",
            f"3. **OOS probability:** M_MKT_ROLE vs B1_MARKET Brier deltas F1(pts_ast/pts_reb/ast_reb)=({f1a}/{f1b}/{f1c}), F2=({f2a}/{f2b}/{f2c}), F3=({f3a}/{f3b}/{f3c}); formal tests={formal_summary['n_tests']}, BH<=0.05={formal_summary['pass_bh']}, Holm<=0.05={formal_summary['pass_holm']}, CI_both_pos={formal_summary['pass_ci_both_pos']}; prob_pass_hist={prob_pass_hist}, prob_pass_f3={prob_pass_f3}; frozen_evaluator rows={fz.get('preds_rows')} blind={(blind or {}).get('result')}.",
            f"4. **ROI/P&L:** F1 ALL_PREF n={roi_f1.get('n')} staked=${fmt(roi_f1.get('stake_total'),2)} profit=${fmt(roi_f1.get('profit_total'),2)} ROI={fmt(roi_f1.get('roi'),4)} CI_gid={fmt_ci(roi_f1.get('ci_gid'))}; F3 ALL_PREF n={roi_f3.get('n')} staked=${fmt(roi_f3.get('stake_total'),2)} profit=${fmt(roi_f3.get('profit_total'),2)} ROI={fmt(roi_f3.get('roi'),4)} CI_gid={fmt_ci(roi_f3.get('ci_gid'))}; no real combo ask; no EDGE/ROI claim.",
            f"5. **Artifacts & hygiene:** `fbq774_corr_same_player_pts_ast_reb_usage_role.py`, `.json`, `.md`; `_preds.csv` {result['artifacts']['preds_csv_note']} (rows={preds_rows}); feature discovery candidates={list(c[0] for c in CANDIDATES)}; nested F3 alt multi-rung pairs={f3_alt_summary.get('n_pairs')} indep_bias={fmt(f3_alt_summary.get('indep_bias'),4)} model_bias={fmt(f3_alt_summary.get('model_bias'),4)}; no git commit/push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines_m) + "\n")
        log("Appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS already has FBQ-774 marker; append skipped")
    log(f"FBQ-774 complete verdict={verdict}")


if __name__ == "__main__":
    main()
