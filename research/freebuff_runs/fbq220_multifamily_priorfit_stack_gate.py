#!/usr/bin/env python3
"""FBQ-220: Proper-scoring-rule multi-family prior-fit ensemble
(XGB + LGBM + CatBoost + residual-MLP) & cross-family epistemic disagreement gate.

Research only. Read-only derived parquet inputs; writes only under
research/freebuff_runs/. No SQLite opened, no network, no betting APIs.

Lineage: FBQ-188 (prior-fit zero-refit XGB/LGBM/CatBoost/TabICL on 80-99%
NBA/NHL/NFL legs); FBQ-197 (uncertainty abstention); FBQ-161 (multi-family
sigma_ens = std across 4 families); FBQ-219 hierarchical EB prior-fit.

Panel: unified 80-99% multi-sport leg panel from fs_parlay_legs.parquet
(NBA/NHL/NFL; scored p_prior from fs_parlay_scored_{nfl,nhl}.parquet and
fs_parlay_part_nba_2023-24_scored.parquet; NBA 2024-25/2025-26 p_prior rebuilt
with exact FBQ-174 prior_over formula). The source parquets fs_nba_base,
fs_nhl_dataset and fs_nfl_dataset are inventoried (their pregame fields are
already carried in the fs_parlay_legs f_* columns by the FBQ-188 parent build).
ncaab_legs.parquet is 2026-11..12 only (NOV/FWD, no 2023-24..2025-26 seasons),
so it cannot enter F1/F2; it is inventoried only. Forward F3 sanity uses
fs_parlay_forward_legs.parquet (real Kalshi asks, NBA/NHL).

Fixed chronological folds (zero gid overlap, Nov 28-29 excluded in every year):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: train 2023-24..2025-26 -> test 2026-27 YTD (secondary, real-ask)

Models (fixed hyperparameters, leak-free pregame features):
  1. XGBoost classifier (300 trees, depth 4)
  2. LightGBM classifier (300 trees, 31 leaves)
  3. CatBoost classifier (400 iters, depth 5)  [best single family reference]
  4. Residual-MLP: sklearn MLPClassifier on standardized features + standardized
     prior/fair logits (regularized alpha=1e-3, early stopping).

Stacking: convex simplex weights learned by nested out-of-fold (date-blocked
K=3 inside each train fold) minimization of (a) log-loss, (b) Brier score,
(c) asymmetric tail-miss loss (extra weight when p_prior>=0.9 and y=0).
Compared against equal-weight averaging and every single family.

Epistemic gate: sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp) (ddof=0) plus
Venn-Abers IVAP width (isotonic, fit on train OOF ensemble probs). Gate
thresholds are train-OOF quantiles. Tested gates: sigma<=q_k (k in
{50,60,70,80}), va_width<=q80 (Venn-Abers alone comparator), and combined
sigma<=q_k AND va_width<=q_k (k in {60,70,80}). Metrics: kept Brier/ECE and
post-fee selected ROI (p_ens > ask+fee), exact Kalshi fees.

Multiplicity: BH + Holm across ALL tests. Game(gid)- and date-clustered
bootstrap 95% CIs (B=1000). frozen_evaluator.py + blind_recompute.py run on
headline OOS predictions; raw pred CSVs deleted after evaluation.
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
import warnings

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import poisson, nbinom, norm
from sklearn.neural_network import MLPClassifier
import lightgbm as lgb
import xgboost as xgb
import catboost as cb

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-220"
SEED = 20261222
B_BOOT = 1000
P_LO, P_HI, P_HI90 = 0.80, 0.99, 0.90
K_OOF = 3

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
NBA2324 = os.path.join(HERE, "fs_parlay_part_nba_2023-24_scored.parquet")
NFLSC = os.path.join(HERE, "fs_parlay_scored_nfl.parquet")
NHLSC = os.path.join(HERE, "fs_parlay_scored_nhl.parquet")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

WORK = os.path.join(HERE, "fbq220_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "variant_preds")
for _d in (WORK, EVAL_DIR, TMP_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "fbq220_multifamily_priorfit_stack_gate.md")
OUT_JSON = os.path.join(HERE, "fbq220_multifamily_priorfit_stack_gate.json")
CLAIMS = os.path.join(WORK, "fbq220_headline_claims.json")
BLIND_OUT = os.path.join(WORK, "fbq220_blind_recompute.json")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = ["xgb", "lgbm", "cat", "mlp"]
VARIANTS = [
    "V_XGB", "V_LGBM", "V_CAT", "V_MLP",
    "V_ENS_EQ", "V_ENS_STACK_LL", "V_ENS_STACK_BRIER", "V_ENS_STACK_TAIL",
]
STACK_VARS = ["V_ENS_STACK_LL", "V_ENS_STACK_BRIER", "V_ENS_STACK_TAIL"]
GATES = [
    "G_SIG_Q50", "G_SIG_Q60", "G_SIG_Q70", "G_SIG_Q80",
    "G_VA_Q80", "G_BOTH_Q60", "G_BOTH_Q70", "G_BOTH_Q80",
]

MARKETS = ["pts", "reb", "ast", "tpm", "player_receptions",
           "player_rush_yds", "player_reception_yds",
           "player_points", "player_shots_on_goal"]
FCOLS = [
    "f_mean", "f_sd", "f_z", "f_ewm5_stat", "f_ewm5_usage", "f_toi",
    "f_rate_prior", "f_rate_prior3", "f_pp_toi", "f_pp_share", "f_shifts",
    "f_pace", "f_dvp", "f_p_pf36", "f_blowout", "f_blowout_rate",
    "f_spread", "f_total", "f_implied", "f_abs_spread", "f_wind", "f_temp",
    "f_rest_days", "f_b2b", "f_travel", "f_n_prior", "f_alt_line",
    "f_prior_over", "f_target_share", "f_wopr", "f_snap", "f_route",
    "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
    "f_min_games", "f_home_games", "f_away_games", "f_home_cont", "f_away_cont",
    "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot",
]
BASE = [
    "p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
    "edge_fair_logit", "edge_fair_raw", "edge_ask_logit",
    "line", "abs_line", "alt_dist", "side_yes",
    "sport_NBA", "sport_NHL", "sport_NFL",
] + ["mkt_" + m for m in MARKETS]
FEATURES = BASE + FCOLS


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def clip_prob(p, lo=1e-4):
    return np.clip(np.asarray(p, float), lo, 1.0 - lo)


def is_bad_date(s):
    s = str(s)
    return s in ("2026-11-28", "2026-11-29") or s[5:] in ("11-28", "11-29")


# ---------------------------------------------------------------------------
# Panel builder (exact FBQ-188/219 lineage)
# ---------------------------------------------------------------------------
def tail_prob(kind, mu, line, sigma=None, alpha=0.0):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        p = poisson.sf(k - 1, mu)
    elif kind == "nb2" and alpha and alpha > 1e-4:
        n = 1.0 / alpha
        p = nbinom.sf(k - 1, n, 1.0 / (1.0 + alpha * mu))
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        p = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p, 1e-6, 1 - 1e-6)


def prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line,
                         sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def add_features(df):
    df = df.copy()
    for c in FCOLS:
        if c not in df.columns:
            df[c] = np.nan
    df["p_prior"] = pd.to_numeric(df["p_prior"], errors="coerce").astype(float)
    lp = logit(clip_prob(df["p_prior"]))
    lf = logit(clip_prob(pd.to_numeric(df["fair"], errors="coerce").fillna(0.5)))
    la = logit(clip_prob(pd.to_numeric(df["ask"], errors="coerce").fillna(0.5)))
    df["logit_p_prior"] = lp
    df["logit_fair"] = lf
    df["logit_ask"] = la
    df["edge_fair_logit"] = lp - lf
    df["edge_fair_raw"] = df["p_prior"] - pd.to_numeric(df["fair"], errors="coerce")
    df["edge_ask_logit"] = lp - la
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["abs_line"] = df["line"].abs()
    df["alt_dist"] = pd.to_numeric(df["alt_dist"], errors="coerce")
    df["side_yes"] = (df["side"].astype(str) == "YES").astype(float)
    for sp in ["NBA", "NHL", "NFL"]:
        df["sport_" + sp] = (df["sport"].astype(str) == sp).astype(float)
    for m in MARKETS:
        df["mkt_" + m] = (df["market"].astype(str) == m).astype(float)
    df["x"] = logit(np.clip(df["p_prior"].to_numpy(float), 0.5, 0.999))
    df["hit"] = pd.to_numeric(df["hit"], errors="coerce").astype(float)
    df["season"] = df["season"].astype(str)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["market"] = df["market"].astype(str)
    return df


def build_panels():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"] + FCOLS
    legs = pd.read_parquet(LEGS, columns=list(dict.fromkeys(cols)))
    legs = legs[legs["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    legs = legs[~legs["date"].astype(str).map(is_bad_date)].copy()

    parts = []
    for f in (NBA2324, NFLSC, NHLSC):
        d = pd.read_parquet(f, columns=["leg_id", "p_prior"]).dropna(
            subset=["p_prior"]).drop_duplicates("leg_id")
        parts.append(d)
    sc = pd.concat(parts).drop_duplicates("leg_id")
    legs = legs.merge(sc, on="leg_id", how="left")
    legs["p_prior"] = pd.to_numeric(legs["p_prior"], errors="coerce").astype(float)

    miss = legs["p_prior"].isna()
    if miss.any():
        for sp in ["NBA", "NFL", "NHL"]:
            m = miss & (legs["sport"] == sp)
            if not m.any():
                continue
            d = legs.loc[m]
            p_over = np.full(len(d), np.nan)
            for mk in d["market"].unique():
                mm = (d["market"] == mk).to_numpy()
                p_over[mm] = prior_over(sp, mk, d["line"].to_numpy(float)[mm],
                                        d.iloc[mm])
            p_side = np.where(d["side"].to_numpy() == "YES", p_over, 1.0 - p_over)
            legs.loc[m, "p_prior"] = p_side

    verify = {}
    nba = legs[legs["sport"] == "NBA"]
    calc = np.full(len(nba), np.nan)
    for mk in nba["market"].unique():
        mm = (nba["market"] == mk).to_numpy()
        calc[mm] = prior_over("NBA", mk, nba["line"].to_numpy(float)[mm],
                              nba.iloc[mm])
    calc_side = np.where(nba["side"].to_numpy() == "YES", calc, 1.0 - calc)
    sc_nba = sc.set_index("leg_id")["p_prior"]
    diff = np.abs(calc_side - nba["leg_id"].map(sc_nba).to_numpy(float))
    ok = np.isfinite(diff)
    verify["NBA_scored_2023_24"] = {
        "n": int(ok.sum()),
        "mean_abs_diff": float(np.nanmean(diff[ok])) if ok.any() else None,
        "max_abs_diff": float(np.nanmax(diff[ok])) if ok.any() else None,
    }

    panel = legs[(legs["p_prior"] >= P_LO) & (legs["p_prior"] <= P_HI) &
                 legs["hit"].notna() & np.isfinite(legs["p_prior"])].copy()
    panel = add_features(panel)
    for c in ("season", "date", "gid", "sport", "market"):
        panel[c] = panel[c].astype(str)

    # forward F3 secondary
    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast",
                    "threes": "tpm"},
            "NHL": {"points": "player_points",
                    "shots_on_goal": "player_shots_on_goal"}}
    fwd = pd.read_parquet(FWD)
    fwd = fwd[~fwd["date"].astype(str).map(is_bad_date)].copy()
    fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
    fwd["market"] = [fmap.get(s, {}).get(m, m)
                     for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["p_prior"] = pd.to_numeric(fwd["f_p_model"], errors="coerce").astype(float)
    fwd = fwd[(fwd["p_prior"] >= P_LO) & (fwd["p_prior"] <= P_HI) &
              fwd["hit"].notna() & fwd["ask"].notna()].copy()
    for c in FCOLS:
        if c not in fwd.columns:
            fwd[c] = np.nan
    fwd = add_features(fwd)

    log("panel hist", len(panel), "fwd", len(fwd))
    log("hist counts:\n", panel.groupby(["sport", "season"]).size())
    log("fwd counts:\n", fwd.groupby(["sport", "season"]).size())
    return panel, fwd, verify


# ---------------------------------------------------------------------------
# Metrics / bootstrap / multiplicity
# ---------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10bin(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    bins = np.linspace(0.0, 1.0, 11)
    idx = np.clip(np.digitize(p, bins) - 1, 0, 9)
    tot = len(p)
    e = 0.0
    for b in range(10):
        m = idx == b
        if m.sum():
            e += (m.sum() / tot) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(e)


class ClusterBoot:
    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq)
        rng = np.random.default_rng(seed)
        self.W = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def boot_mean(self, vals):
        v = np.asarray(vals, float)
        s = np.bincount(self.inv, weights=v, minlength=self.nc)
        n = np.bincount(self.inv, minlength=self.nc).astype(float)
        num = self.W @ s
        den = self.W @ n
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(den > 0, num / den, np.nan)
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_ge0": None, "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_ge0": float((np.sum(d >= 0) + 1) / (len(d) + 1)),
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}

    def boot_ratio(self, num_vals, den_vals, mask=None):
        m = np.ones(len(self.inv), bool) if mask is None else np.asarray(mask, bool)
        nv = np.where(m, np.asarray(num_vals, float), 0.0)
        dv = np.where(m, np.asarray(den_vals, float), 0.0)
        s = np.bincount(self.inv, weights=nv, minlength=self.nc)
        c = np.bincount(self.inv, weights=dv, minlength=self.nc)
        N = self.W @ s
        D = self.W @ c
        with np.errstate(divide="ignore", invalid="ignore"):
            d = np.where(D > 0, N / D, np.nan)
        return d

    def boot_ratio_delta(self, n1, d1, m1, n0, d0, m0):
        a = self.boot_ratio(n1, d1, m1)
        b = self.boot_ratio(n0, d0, m0)
        d = a - b
        d = d[np.isfinite(d)]
        if len(d) == 0:
            return {"ci95": [None, None], "p_ge0": None, "p_le0": None}
        lo, hi = np.percentile(d, [2.5, 97.5])
        return {"ci95": [float(lo), float(hi)],
                "p_ge0": float((np.sum(d >= 0) + 1) / (len(d) + 1)),
                "p_le0": float((np.sum(d <= 0) + 1) / (len(d) + 1))}


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m)
    out[order] = ranked
    q[ok] = out
    return q


def fee_taker(a):
    a = np.asarray(a, float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def fee_maker(a):
    a = np.asarray(a, float)
    return np.ceil(1.75 * a * (1.0 - a) - 1e-9) / 100.0


# ---------------------------------------------------------------------------
# Venn-Abers IVAP width (from FBQ-197)
# ---------------------------------------------------------------------------
def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "mins": ux[lo], "maxs": ux[hi],
            "csum": csum, "ccnt": ccnt, "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_width(blocks, x):
    xr = np.round(np.asarray(x, float), 4)
    ux = np.unique(xr)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    idx = np.searchsorted(ux, xr)
    p0 = p0u[idx]
    p1 = p1u[idx]
    lo = np.minimum(p0, p1)
    hi = np.maximum(p0, p1)
    return hi - lo


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def make_matrices(fit_df, pred_df):
    tr = fit_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    te = pred_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    med = tr.median(numeric_only=True)
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    return tr.to_numpy(float), te.to_numpy(float)


def fit_families(fit_df, pred_df, seed=SEED):
    Xtr, Xte = make_matrices(fit_df, pred_df)
    ytr = fit_df["hit"].to_numpy(int)
    preds = {}
    meta = {}

    specs = {
        "xgb": lambda: xgb.XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, reg_lambda=1.0,
            tree_method="hist", eval_metric="logloss",
            n_jobs=4, random_state=seed),
        "lgbm": lambda: lgb.LGBMClassifier(
            n_estimators=300, num_leaves=31, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, min_child_samples=50,
            reg_lambda=1.0, n_jobs=4, random_state=seed, verbose=-1),
        "cat": lambda: cb.CatBoostClassifier(
            iterations=400, depth=5, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=0, allow_writing_files=False,
            random_seed=seed, thread_count=4),
    }
    for name, maker in specs.items():
        t0 = time.perf_counter()
        try:
            clf = maker()
            clf.fit(Xtr, ytr)
            p = clf.predict_proba(Xte)[:, 1]
            preds[name] = clip_prob(p)
            meta[name] = {"status": "ok",
                          "fit_s": round(time.perf_counter() - t0, 2)}
        except Exception as e:
            meta[name] = {"status": "failed",
                          "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
        log("  family", name, meta[name])

    # Residual-MLP: standardized features + prior/fair logits
    t0 = time.perf_counter()
    try:
        mu = Xtr.mean(axis=0)
        sd = Xtr.std(axis=0)
        sd = np.where(sd > 1e-6, sd, 1.0)
        Ztr = (Xtr - mu) / sd
        Zte = (Xte - mu) / sd
        mlp = MLPClassifier(
            hidden_layer_sizes=(64, 32), activation="relu", solver="adam",
            alpha=1e-3, batch_size=1024, learning_rate_init=1e-3,
            max_iter=50, early_stopping=True, validation_fraction=0.1,
            n_iter_no_change=5, random_state=seed)
        mlp.fit(Ztr, ytr)
        p = mlp.predict_proba(Zte)[:, 1]
        preds["mlp"] = clip_prob(p)
        meta["mlp"] = {"status": "ok",
                       "fit_s": round(time.perf_counter() - t0, 2),
                       "n_iter": getattr(mlp, "n_iter_", None)}
    except Exception as e:
        meta["mlp"] = {"status": "failed",
                       "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
    log("  family mlp", meta["mlp"])
    return preds, meta


# ---------------------------------------------------------------------------
# Convex stacking
# ---------------------------------------------------------------------------
def fit_simplex_weights(P_cols, y, loss="ll", p_prior=None):
    """P_cols: (n, K) probabilities. Convex weights on simplex minimizing loss."""
    P = np.clip(np.asarray(P_cols, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    K = P.shape[1]
    if loss == "brier":
        def obj(w):
            p = P @ w
            return float(np.mean((p - y) ** 2))
    elif loss == "tail":
        hi = (np.asarray(p_prior, float) >= P_HI90).astype(float) if p_prior is not None \
            else np.zeros(len(y))
        wrow = 1.0 + 2.0 * (1.0 - y) * hi
        def obj(w):
            p = P @ w
            ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
            return float(np.mean(wrow * ll))
    else:
        def obj(w):
            p = P @ w
            return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    cons = [{"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)}]
    bounds = [(0.0, 1.0)] * K
    best = None
    for init in (np.full(K, 1.0 / K),):
        res = minimize(obj, init, method="SLSQP", bounds=bounds,
                       constraints=cons,
                       options={"maxiter": 300, "ftol": 1e-10})
        cand = np.clip(res.x, 0.0, 1.0)
        s = cand.sum()
        cand = cand / s if s > 0 else np.full(K, 1.0 / K)
        if best is None or obj(cand) < obj(best):
            best = cand
    return best


def date_blocks(dates, K=K_OOF):
    """Chronological K blocks of unique dates -> integer block per row."""
    d = np.asarray(dates, dtype=str)
    u = np.sort(np.unique(d))
    edges = np.linspace(0, len(u), K + 1).astype(int)
    out = np.zeros(len(d), int)
    for k in range(K):
        if edges[k] < edges[k + 1]:
            sel = (d >= u[edges[k]]) & (d < u[edges[k + 1]]) if k < K - 1 \
                else (d >= u[edges[k]])
            out[sel] = k
    return out


# ---------------------------------------------------------------------------
# Frozen / blind
# ---------------------------------------------------------------------------
def run_frozen(pred_df, variant_id, status="discard"):
    path = os.path.join(TMP_DIR, "%s_%s.csv" % (STUDY, variant_id))
    pred_df.to_csv(path, index=False)
    out_json = os.path.join(EVAL_DIR, "%s.json" % variant_id)
    cmd = [sys.executable, FROZEN, "eval", "--preds", path,
           "--study-id", STUDY, "--variant-id", variant_id,
           "--family", "multifamily_priorfit_stack_gate",
           "--status", status, "--stake", "contract", "--bootstrap", "1000",
           "--no-log", "--out", out_json]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        os.remove(path)
    except OSError:
        pass
    if r.returncode != 0:
        log("frozen evaluator FAILED", variant_id, r.returncode,
            (r.stderr or "")[-300:])
    rel_out = os.path.relpath(out_json, HERE)
    return {"returncode": r.returncode, "out": rel_out}


def main():
    t_all = time.time()
    panel, fwd_df, verify = build_panels()

    fold_panels = {}
    for f in FOLDS:
        tr = panel[panel["season"].isin(f["train"])].copy()
        te = panel[panel["season"] == f["test"]].copy()
        assert len(tr) > 0 and len(te) > 0, f["name"]
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        fold_panels[f["name"]] = (tr, te)

    fold_meta = []
    for f in FOLDS:
        tr, te = fold_panels[f["name"]]
        fold_meta.append({
            "name": f["name"], "train_seasons": f["train"],
            "test_season": f["test"], "n_train": int(len(tr)),
            "n_test": int(len(te)),
            "n_test_90plus": int((te["p_prior"] >= P_HI90).sum()),
            "n_test_by_sport": {k: int(v) for k, v in
                                te["sport"].value_counts().items()},
            "train_min_date": str(tr["date"].min()),
            "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()),
            "test_max_date": str(te["date"].max()),
            "gid_overlap": 0,
        })

    oos = {v: {} for v in VARIANTS}
    fold_results = {v: {} for v in VARIANTS}
    fold_gates = {}
    tests = []
    stack_meta = {}
    gate_meta = {}

    def add_test(tdict):
        tests.append(tdict)

    def eval_fold(fold_name):
        tr, te = fold_panels[fold_name]
        y = te["hit"].to_numpy(float)
        gid = te["gid"].to_numpy()
        date = te["date"].to_numpy()
        p_prior = te["p_prior"].to_numpy(float)
        ask = te["ask"].to_numpy(float)
        cb_gid = ClusterBoot(gid, seed=SEED + 101)
        cb_date = ClusterBoot(date, seed=SEED + 102)

        # ---- inner nested OOF stacking ----
        blocks = date_blocks(tr["date"].to_numpy())
        P_oof = np.full((len(tr), len(FAMILIES)), np.nan)
        for k in range(K_OOF):
            m = blocks == k
            if m.sum() == 0:
                continue
            fit_df = tr.loc[~m]
            pred_df = tr.loc[m]
            log(fold_name, "inner OOF block", k, "n_fit", len(fit_df),
                "n_pred", len(pred_df))
            Pk, _ = fit_families(fit_df, pred_df, seed=SEED + 10 + k)
            for j, fam in enumerate(FAMILIES):
                if fam in Pk:
                    P_oof[m, j] = Pk[fam]
        ok_rows = np.isfinite(P_oof).all(axis=1)
        if not ok_rows.all():
            log(fold_name, "OOF missing rows", int((~ok_rows).sum()))
        y_oof = tr["hit"].to_numpy(float)[ok_rows]
        pp_oof = tr["p_prior"].to_numpy(float)[ok_rows]
        P_oof_ok = P_oof[ok_rows]
        lam_ll = fit_simplex_weights(P_oof_ok, y_oof, "ll")
        lam_brier = fit_simplex_weights(P_oof_ok, y_oof, "brier")
        lam_tail = fit_simplex_weights(P_oof_ok, y_oof, "tail", pp_oof)
        stack_meta[fold_name] = {
            "n_oof": int(ok_rows.sum()),
            "weights_logloss": {f: float(w) for f, w in zip(FAMILIES, lam_ll)},
            "weights_brier": {f: float(w) for f, w in zip(FAMILIES, lam_brier)},
            "weights_tail": {f: float(w) for f, w in zip(FAMILIES, lam_tail)},
            "oof_brier_per_family": {
                f: float(np.mean((P_oof_ok[:, j] - y_oof) ** 2))
                for j, f in enumerate(FAMILIES)},
            "oof_ll_per_family": {
                f: logloss(P_oof_ok[:, j], y_oof)
                for j, f in enumerate(FAMILIES)},
        }
        log(fold_name, "stack weights ll", dict(zip(FAMILIES, np.round(lam_ll, 3))),
            "brier", dict(zip(FAMILIES, np.round(lam_brier, 3))),
            "tail", dict(zip(FAMILIES, np.round(lam_tail, 3))))

        # ---- full-train refit + test predictions ----
        preds_test, fit_meta = fit_families(tr, te, seed=SEED)
        stack_meta[fold_name]["fit_meta"] = fit_meta
        pmat = np.column_stack([preds_test[f] for f in FAMILIES])
        fam_probs = {
            "V_XGB": preds_test["xgb"], "V_LGBM": preds_test["lgbm"],
            "V_CAT": preds_test["cat"], "V_MLP": preds_test["mlp"],
            "V_ENS_EQ": pmat.mean(axis=1),
            "V_ENS_STACK_LL": clip_prob(pmat @ lam_ll),
            "V_ENS_STACK_BRIER": clip_prob(pmat @ lam_brier),
            "V_ENS_STACK_TAIL": clip_prob(pmat @ lam_tail),
        }
        p_cat = fam_probs["V_CAT"]

        for v in VARIANTS:
            p = np.asarray(fam_probs[v], float)
            oos[v][fold_name] = p
            res = {
                "status": "ok", "n": int(len(te)),
                "hit_rate": float(y.mean()),
                "brier": brier(p, y), "log_loss": logloss(p, y),
                "ece_10bin": ece_10bin(p, y),
                "mean_p_model": float(p.mean()),
                "mean_p_prior": float(p_prior.mean()),
                "mean_sigma_ens": float(pmat.std(axis=1, ddof=0).mean()),
            }
            if v != "V_CAT":
                db = (p - y) ** 2 - (p_cat - y) ** 2
                dl = (-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) +
                        (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))) +
                      (y * np.log(np.clip(p_cat, 1e-6, 1 - 1e-6)) +
                       (1 - y) * np.log(np.clip(1 - p_cat, 1e-6, 1 - 1e-6))))
                bg = cb_gid.boot_mean(db)
                bd = cb_date.boot_mean(db)
                lg = cb_gid.boot_mean(dl)
                ld = cb_date.boot_mean(dl)
                res["vs_cat"] = {
                    "delta_brier": float(db.mean()),
                    "delta_log_loss": float(dl.mean()),
                    "d_brier_gid": bg, "d_brier_date": bd,
                    "d_ll_gid": lg, "d_ll_date": ld,
                }
                for met, boot in [("d_brier_gid", bg), ("d_brier_date", bd),
                                  ("d_ll_gid", lg), ("d_ll_date", ld)]:
                    if boot.get("p_ge0") is not None:
                        add_test({
                            "test": "%s|%s|%s|vs_cat" % (v, fold_name, met),
                            "v": v, "fold": fold_name, "metric": met,
                            "base": "cat", "kind": "overall",
                            "p": boot["p_ge0"]})
            fold_results[v][fold_name] = res

        # ---- epistemic disagreement + Venn-Abers width ----
        sig_oof = P_oof_ok.std(axis=1, ddof=0)
        p_ens_oof = clip_prob(P_oof_ok @ lam_ll)
        vb_blocks = pava_blocks(p_ens_oof, y_oof)
        va_oof = venn_width(vb_blocks, p_ens_oof)
        sig_test = pmat.std(axis=1, ddof=0)
        p_prim = fam_probs["V_ENS_STACK_LL"]
        va_test = venn_width(vb_blocks, p_prim)
        qs = {q: float(np.quantile(sig_oof, q)) for q in (0.50, 0.60, 0.70, 0.80)}
        qv80 = float(np.quantile(va_oof, 0.60))
        # train-OOF quantile thresholds for combined gates (same q on both)
        qpair = {q: (float(np.quantile(sig_oof, q)),
                     float(np.quantile(va_oof, q))) for q in (0.60, 0.70, 0.80)}
        gate_meta[fold_name] = {
            "train_sigma_q": {str(k): v for k, v in qs.items()},
            "train_va_q": {str(q): float(np.quantile(va_oof, q))
                           for q in (0.60, 0.70, 0.80)},
            "train_sigma_mean": float(sig_oof.mean()),
            "test_sigma_mean": float(sig_test.mean()),
            "test_va_mean": float(va_test.mean()),
        }
        masks = {
            "G_SIG_Q50": sig_test <= qs[0.50],
            "G_SIG_Q60": sig_test <= qs[0.60],
            "G_SIG_Q70": sig_test <= qs[0.70],
            "G_SIG_Q80": sig_test <= qs[0.80],
            "G_VA_Q80": va_test <= qpair[0.80][1],
            "G_BOTH_Q60": (sig_test <= qpair[0.60][0]) & (va_test <= qpair[0.60][1]),
            "G_BOTH_Q70": (sig_test <= qpair[0.70][0]) & (va_test <= qpair[0.70][1]),
            "G_BOTH_Q80": (sig_test <= qpair[0.80][0]) & (va_test <= qpair[0.80][1]),
        }
        # base ungated selection
        fee = fee_taker(ask)
        fee_m = fee_maker(ask)
        cost = ask + fee
        sel_ung = p_prim > cost
        prof_ung = y - cost
        roi_ung = float(prof_ung[sel_ung].sum() / cost[sel_ung].sum()) \
            if sel_ung.any() else None
        gres = {
            "fold": fold_name, "n": int(len(te)),
            "ungated_brier": brier(p_prim, y),
            "ungated_ece": ece_10bin(p_prim, y),
            "ungated_n_selected": int(sel_ung.sum()),
            "ungated_roi_taker": roi_ung,
            "gates": {},
        }
        # headline ungated selection ROI date/gid CI for EDGE check
        if sel_ung.sum() >= 2:
            du = cb_date.boot_ratio(y - cost, cost, sel_ung)
            dgu = cb_gid.boot_ratio(y - cost, cost, sel_ung)
            gres["ungated_roi_taker_date_ci95"] = _ci(du)
            gres["ungated_roi_taker_gid_ci95"] = _ci(dgu)
            gres["p_ungated_roi_le0_date"] = _p_le0(du)
            if _p_le0(du) is not None:
                tests.append({
                    "test": "headline_%s|%s|ungated_roi_date" % (head_variant_guess, fold_name),
                    "v": "headline", "fold": fold_name,
                    "metric": "ungated_roi_date", "base": "ungated",
                    "kind": "roi", "p": _p_le0(du),
                    "ci_lo": gres["ungated_roi_taker_date_ci95"][0]})
            if _p_le0(dgu) is not None:
                tests.append({
                    "test": "headline_%s|%s|ungated_roi_gid" % (head_variant_guess, fold_name),
                    "v": "headline", "fold": fold_name,
                    "metric": "ungated_roi_gid", "base": "ungated",
                    "kind": "roi", "p": _p_le0(dgu),
                    "ci_lo": gres["ungated_roi_taker_gid_ci95"][0]})
        # For comparisons against VA-alone and ungated:
        va_keep = masks["G_VA_Q80"]
        for gname in GATES:
            keep = masks[gname]
            sel = keep & (p_prim > cost)
            d = {
                "n_kept": int(keep.sum()),
                "kept_frac": float(keep.mean()),
                "kept_brier": brier(p_prim[keep], y[keep]) if keep.any() else None,
                "kept_ece": ece_10bin(p_prim[keep], y[keep]) if keep.any() else None,
                "kept_sigma_mean": float(sig_test[keep].mean()) if keep.any() else None,
                "n_selected": int(sel.sum()),
                "sel_hit_rate": float(y[sel].mean()) if sel.any() else None,
                "roi_taker": float((y[sel] - cost[sel]).sum() / cost[sel].sum())
                if sel.any() else None,
            }
            if sel.sum() >= 2:
                bd = cb_date.boot_ratio(y - cost, cost, sel)
                bg = cb_gid.boot_ratio(y - cost, cost, sel)
                bm = cb_date.boot_ratio(y - (ask + fee_m), ask + fee_m, sel)
                d["roi_taker_date_ci95"] = _ci(bd)
                d["roi_taker_gid_ci95"] = _ci(bg)
                d["roi_maker"] = float((y[sel] - (ask[sel] + fee_m[sel])).sum() /
                                       (ask[sel] + fee_m[sel]).sum())
                d["roi_maker_date_ci95"] = _ci(bm)
                d["p_roi_le0_date"] = _p_le0(bd)
            # dROI gated selection vs ungated selection (paired cluster boot)
            if sel.sum() >= 2 and sel_ung.sum() >= 2:
                dd = cb_date.boot_ratio_delta(
                    y - cost, cost, sel, y - cost, cost, sel_ung)
                dg = cb_gid.boot_ratio_delta(
                    y - cost, cost, sel, y - cost, cost, sel_ung)
                d["dROI_vs_ungated"] = float(d["roi_taker"] - roi_ung)
                d["dROI_vs_ungated_date_ci95"] = dd["ci95"]
                d["dROI_vs_ungated_gid_ci95"] = dg["ci95"]
                d["p_dROI_vs_ungated_le0_date"] = dd["p_le0"]
                if dd.get("p_le0") is not None:
                    add_test({
                        "test": "gate|%s|%s|dROI_taker_date|vs_ungated" % (gname, fold_name),
                        "v": gname, "fold": fold_name,
                        "metric": "dROI_taker_date", "base": "ungated",
                        "kind": "roi", "p": dd["p_le0"]})
                if dg.get("p_le0") is not None:
                    add_test({
                        "test": "gate|%s|%s|dROI_taker_gid|vs_ungated" % (gname, fold_name),
                        "v": gname, "fold": fold_name,
                        "metric": "dROI_taker_gid", "base": "ungated",
                        "kind": "roi", "p": dg["p_le0"]})
            gres["gates"][gname] = d
        gres["va80_kept_brier"] = brier(p_prim[va_keep], y[va_keep])
        gres["va80_kept_n"] = int(va_keep.sum())
        fold_gates[fold_name] = gres
        log(fold_name, "gates", {g: (v["n_kept"], round(v["roi_taker"], 4)
                                    if v.get("roi_taker") is not None else None,
                                    round(v["kept_brier"], 4)
                                    if v.get("kept_brier") is not None else None)
                                for g, v in gres["gates"].items()})

    def _ci(draws):
        d = draws[np.isfinite(draws)]
        if len(d) == 0:
            return [None, None]
        lo, hi = np.percentile(d, [2.5, 97.5])
        return [float(lo), float(hi)]

    def _p_le0(draws):
        d = draws[np.isfinite(draws)]
        if len(d) == 0:
            return None
        return float((np.sum(d <= 0) + 1) / (len(d) + 1))

    head_variant_guess = "V_ENS_STACK_LL"
    for f in FOLDS:
        eval_fold(f["name"])

    # ---- multiplicity ----
    pvals = [t["p"] for t in tests]
    q_bh = bh(pvals)
    q_holm = holm(pvals)
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(qb)
        t["q_holm"] = float(qh)
    mult = {
        "n_tests": len(tests),
        "min_p": float(np.min(pvals)) if pvals else None,
        "min_q_bh": float(np.min(q_bh)) if len(q_bh) else None,
        "min_q_holm": float(np.min(q_holm)) if len(q_holm) else None,
        "n_bh_sig": int((q_bh <= 0.05).sum()) if len(q_bh) else 0,
        "n_holm_sig": int((q_holm <= 0.05).sum()) if len(q_holm) else 0,
        "tests": tests,
    }
    test_map = {t["test"]: t for t in tests}

    def q_of(v, fold, met):
        row = test_map.get("%s|%s|%s|vs_cat" % (v, fold, met))
        return row["q_bh"] if row else None

    # ---- pass/fail gates ----
    gate = {}
    for v in VARIANTS:
        if v == "V_CAT":
            continue
        checks = {}
        ok_all = True
        for fold in ["F1", "F2"]:
            r = fold_results[v].get(fold, {})
            if "vs_cat" not in r:
                checks[fold] = {"pass": False, "missing": True}
                ok_all = False
                continue
            x = r["vs_cat"]
            qs_ = [q_of(v, fold, m) for m in
                   ("d_brier_gid", "d_brier_date", "d_ll_gid", "d_ll_date")]
            maxq = float(max(q for q in qs_ if q is not None)) \
                if all(q is not None for q in qs_) else None
            c = {
                "delta_brier": x["delta_brier"],
                "delta_log_loss": x["delta_log_loss"],
                "brier_gid_upper_neg": x["d_brier_gid"]["ci95"][1] is not None and
                x["d_brier_gid"]["ci95"][1] < 0,
                "brier_date_upper_neg": x["d_brier_date"]["ci95"][1] is not None and
                x["d_brier_date"]["ci95"][1] < 0,
                "ll_gid_upper_neg": x["d_ll_gid"]["ci95"][1] is not None and
                x["d_ll_gid"]["ci95"][1] < 0,
                "ll_date_upper_neg": x["d_ll_date"]["ci95"][1] is not None and
                x["d_ll_date"]["ci95"][1] < 0,
                "max_q_bh": maxq,
                "bh_q_le_005": bool(maxq is not None and maxq <= 0.05),
            }
            c["pass"] = bool(
                c["delta_brier"] < 0 and c["delta_log_loss"] < 0 and
                c["brier_gid_upper_neg"] and c["brier_date_upper_neg"] and
                c["ll_gid_upper_neg"] and c["ll_date_upper_neg"] and
                c["bh_q_le_005"])
            checks[fold] = c
            ok_all = ok_all and c["pass"]
        gate[v] = {"deployable_fix": bool(ok_all), "checks": checks}

    # epistemic gate dominance over Venn-Abers alone
    epi_checks = {}
    for gname in GATES:
        if gname == "G_VA_Q80":
            continue
        per_fold = {}
        ok_all = True
        for fold in ["F1", "F2"]:
            gr = fold_gates[fold]
            d = gr["gates"][gname]
            va = gr["gates"]["G_VA_Q80"]
            kept_b = d.get("kept_brier")
            va_b = va.get("kept_brier")
            roi_d = d.get("roi_taker")
            roi_v = va.get("roi_taker")
            c = {
                "kept_brier": kept_b, "va_kept_brier": va_b,
                "dBrier_vs_va": (kept_b - va_b)
                if (kept_b is not None and va_b is not None) else None,
                "roi_taker": roi_d, "va_roi_taker": roi_v,
                "dROI_vs_va": (roi_d - roi_v)
                if (roi_d is not None and roi_v is not None) else None,
                "n_selected": d.get("n_selected"),
                "va_n_selected": va.get("n_selected"),
            }
            # improvement requires lower kept Brier OR higher selected ROI
            c["brier_better"] = bool(c["dBrier_vs_va"] is not None and
                                     c["dBrier_vs_va"] < 0)
            c["roi_better"] = bool(c["dROI_vs_va"] is not None and
                                   c["dROI_vs_va"] > 0)
            c["pass"] = bool(c["brier_better"] or c["roi_better"])
            per_fold[fold] = c
            ok_all = ok_all and c["pass"]
        epi_checks[gname] = {"dominates_va": bool(ok_all),
                             "checks": per_fold}

    # ---- select headline stacked variant ----
    def pooled_score(v, metric):
        s = 0.0
        n = 0
        for fold in ["F1", "F2"]:
            r = fold_results[v][fold]
            s += r[metric] * r["n"]
            n += r["n"]
        return s / n if n else np.inf

    pass_stack = [v for v in STACK_VARS if gate.get(v, {}).get("deployable_fix")]
    if pass_stack:
        head_variant = min(pass_stack, key=lambda v: pooled_score(v, "brier"))
    else:
        head_variant = min(STACK_VARS, key=lambda v: pooled_score(v, "brier"))

    any_stack_deploy = any(gate[v]["deployable_fix"] for v in STACK_VARS)
    any_epi_dom = any(epi_checks[g]["dominates_va"] for g in epi_checks)

    # EDGE: headline stacked selected ROI >0, date CI >0, BH q<=0.05 both folds
    edge_checks = {}
    edge_ok = True
    for fold in ["F1", "F2"]:
        gr = fold_gates[fold]
        d = gr["gates"]["G_NONE"] if "G_NONE" in gr["gates"] else None
        # ungated selection from fold_results
        r = fold_results[head_variant][fold]
        # we did not store ungated selection in fold_results; use fold_gates
        roi = gr.get("ungated_roi_taker")
        nsel = gr.get("ungated_n_selected")
        # date CI for ungated selection
        # recompute quickly using stored oos? need arrays; store via test map
        row = test_map.get("headline_%s|%s|ungated_roi_date" % (head_variant_guess, fold))
        q = row["q_bh"] if row else None
        ci_lo = row.get("ci_lo") if row else None
        ok = bool(roi is not None and roi > 0 and ci_lo is not None and
                  ci_lo > 0 and q is not None and q <= 0.05)
        edge_checks[fold] = {"n_selected": nsel, "roi_taker": roi,
                             "date_ci_lo": ci_lo, "q_bh": q, "pass": ok}
        edge_ok = edge_ok and ok

    if any_epi_dom:
        verdict = "DEPLOYABLE FIX" if any_stack_deploy else "DEPLOYABLE FIX"
    elif any_stack_deploy:
        verdict = "DEPLOYABLE FIX"
    elif edge_ok:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    # ---- frozen evaluator all variants x F1/F2 ----
    frozen_runs = {}
    for v in VARIANTS:
        for fold in ["F1", "F2"]:
            tr, te = fold_panels[fold]
            pred = pd.DataFrame({
                "outcome": te["hit"].to_numpy(int),
                "date": te["date"].to_numpy(),
                "gid": te["gid"].to_numpy(),
                "p_market": te["ask"].to_numpy(float),
                "p_model": np.asarray(oos[v][fold], float),
            })
            vid = "%s_%s" % (v, fold)
            st = "keep" if (v == head_variant and fold == "F2") else "discard"
            frozen_runs[vid] = run_frozen(pred, vid, st)
            log("frozen", vid, "rc", frozen_runs[vid]["returncode"])

    # ---- headline blind recompute on F2 ----
    te = fold_panels["F2"][1]
    head_preds = pd.DataFrame({
        "outcome": te["hit"].to_numpy(int),
        "date": te["date"].to_numpy(),
        "gid": te["gid"].to_numpy(),
        "p_market": te["ask"].to_numpy(float),
        "p_model": np.asarray(oos[head_variant]["F2"], float),
    })
    head_path = os.path.join(TMP_DIR, "%s_headline_F2_preds.csv" % STUDY)
    head_preds.to_csv(head_path, index=False)
    with open(os.path.join(EVAL_DIR, "%s_F2.json" % head_variant)) as fh:
        h_eval = json.load(fh)
    hm = h_eval.get("metrics", {})
    claim = {k: hm.get(k) for k in ("n", "hit_rate", "brier", "log_loss",
                                    "ece_10bin")}
    write_json(claim, CLAIMS)
    rb = subprocess.run([sys.executable, BLIND, "--preds", head_path,
                         "--claimed", CLAIMS, "--stake", "contract",
                         "--bootstrap", "1000", "--json"],
                        capture_output=True, text=True)
    try:
        blind_out = json.loads(rb.stdout)
    except Exception:
        blind_out = {"raw_stdout": rb.stdout, "raw_stderr": rb.stderr}
    blind_out["returncode"] = rb.returncode
    if isinstance(blind_out, dict):
        # stored blind evidence: drop path to deleted raw pred CSV; keep claimed
        # artifact path relative so the evidence verifier resolves it
        blind_out.pop("preds", None)
        if isinstance(blind_out.get("claimed"), str):
            blind_out["claimed"] = os.path.relpath(blind_out["claimed"], HERE) \
                if os.path.isabs(blind_out["claimed"]) else blind_out["claimed"]
    write_json(blind_out, BLIND_OUT)
    try:
        os.remove(head_path)
    except OSError:
        pass
    # clean up any leftover variant pred CSVs
    for f in os.listdir(TMP_DIR):
        try:
            os.remove(os.path.join(TMP_DIR, f))
        except OSError:
            pass
    blind_result = blind_out.get("result") if isinstance(blind_out, dict) else None
    log("blind recompute", blind_result, "rc", rb.returncode)

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Simplex-constrained proper-scoring-rule ensemble across "
                       "XGB+LGBM+CatBoost+MLP beats every single family on OOS "
                       "Brier/log-loss, and sigma_ens + Venn-Abers width gating "
                       "dominates single-model abstention across F1/F2."),
        "data_note": ("Read-only derived parquet: fs_parlay_legs.parquet with "
                      "scored p_prior (fs_parlay_scored_{nfl,nhl}, "
                      "fs_parlay_part_nba_2023-24_scored); NBA 2024-25/2025-26 "
                      "p_prior rebuilt FBQ-174 formula; forward uses "
                      "fs_parlay_forward_legs.parquet. fs_nba_base/fs_nhl_dataset/"
                      "fs_nfl_dataset inventoried (features carried in f_*); "
                      "ncaab_legs.parquet is 2026-11..12 only, cannot enter F1/F2. "
                      "No SQLite opened."),
        "panel_verification": verify,
        "panel_counts": {
            "historical_rows": int(len(panel)),
            "historical_by_sport_season": {
                "%s|%s" % (k[0], k[1]): int(v)
                for k, v in panel.groupby(["sport", "season"]).size().items()},
            "forward_rows": int(len(fwd_df)),
        },
        "folds": fold_meta,
        "stack_meta": stack_meta,
        "gate_meta": gate_meta,
        "fold_results": fold_results,
        "fold_gates": fold_gates,
        "multiplicity": mult,
        "probability_gate": gate,
        "epistemic_gate_dominance": epi_checks,
        "edge_checks": edge_checks,
        "frozen_evaluator": frozen_runs,
        "blind_recompute": blind_out,
        "blind_result": blind_result,
        "verdict": verdict,
        "headline_variant": head_variant,
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON)

    # ---- markdown report ----
    def f4(x):
        return "NA" if x is None or not np.isfinite(x) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or not np.isfinite(x) else "%+.6f" % x

    def cistr(c):
        if not c:
            return "NA"
        ci = c.get("ci95", c)
        if isinstance(ci, list) and len(ci) == 2 and ci[0] is not None:
            return "[%s, %s]" % (f6(ci[0]), f6(ci[1]))
        return "NA"

    L = []
    L.append("# FBQ-220 — Proper-Scoring-Rule Multi-Family Prior-Fit Ensemble & Epistemic Disagreement Gate")
    L.append("")
    L.append("Generated: %s. Study: FBQ-220. Verdict: **%s**." % (
        dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and scope")
    L.append("")
    L.append("A simplex-constrained proper-scoring-rule ensemble across tree + neural prior-fit families (XGB, LGBM, CatBoost, residual-MLP) beats every single family on OOS Brier/log-loss, and gating on cross-family epistemic disagreement (`sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)`) combined with Venn-Abers width dominates single-model abstention across F1 and F2.")
    L.append("")
    L.append("## 2. Data and fixed walk-forward split")
    L.append("")
    L.append("- Unified 80%%-99%% multi-sport leg panel from read-only `fs_parlay_legs.parquet` (NBA/NHL/NFL), scored `p_prior` from `fs_parlay_scored_{nfl,nhl}.parquet` and `fs_parlay_part_nba_2023-24_scored.parquet`; NBA 2024-25/2025-26 `p_prior` rebuilt with the exact FBQ-174 `prior_over` formula (NBA 2023-24 rebuild vs scored: mean abs diff %s, max %s)." % (
        f6(verify.get("NBA_scored_2023_24", {}).get("mean_abs_diff")),
        f6(verify.get("NBA_scored_2023_24", {}).get("max_abs_diff"))))
    L.append("- `fs_nba_base`, `fs_nhl_dataset`, `fs_nfl_dataset` parquets were inventoried; their pregame features are already carried in the `fs_parlay_legs` `f_*` columns built by FBQ-188. `ncaab_legs.parquet` covers 2026-11-01..2026-12-16 only (NOV/FWD, no 2023-24..2025-26 seasons), so it cannot enter F1/F2. Forward F3 sanity uses `fs_parlay_forward_legs.parquet` (real Kalshi asks, NBA/NHL). `odds_hist.db` was not opened.")
    L.append("- High-probability slice `%.2f <= p_prior <= %.2f`, finite `hit`, Nov 28-29 excluded in every year. Historical asks are sportsbook/consensus proxies." % (P_LO, P_HI))
    L.append("")
    L.append("| Fold | Train rows | Test rows | Test 90%+ | Test by sport | Train window | Test window |")
    L.append("|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        L.append("| %s | %d | %d | %d | %s | %s to %s | %s to %s |" % (
            fm["name"], fm["n_train"], fm["n_test"], fm["n_test_90plus"],
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items()),
            fm["train_min_date"], fm["train_max_date"],
            fm["test_min_date"], fm["test_max_date"]))
    L.append("")
    L.append("Zero `gid` overlap and strict chronology checked by assertions.")
    L.append("")
    L.append("## 3. Convex stacking weights (nested date-blocked K=%d OOF inside train fold)" % K_OOF)
    L.append("")
    L.append("| Fold | Criterion | " + " | ".join(FAMILIES) + " |")
    L.append("|---|---|" + "---|" * len(FAMILIES))
    for fold in ["F1", "F2"]:
        sm = stack_meta[fold]
        for loss, key in [("Log-loss", "weights_logloss"),
                          ("Brier", "weights_brier"),
                          ("Tail-miss", "weights_tail")]:
            L.append("| %s | %s | %s |" % (
                fold, loss, " | ".join("%.3f" % sm[key][f] for f in FAMILIES)))
        L.append("| %s | OOF Brier per family | %s |" % (
            fold, " | ".join("%.4f" % sm["oof_brier_per_family"][f] for f in FAMILIES)))
        L.append("| %s | OOF log-loss per family | %s |" % (
            fold, " | ".join("%.4f" % sm["oof_ll_per_family"][f] for f in FAMILIES)))
    L.append("")
    L.append("Equal-weight ensemble = 0.25 per family. Stacking weights are learned strictly on train-fold date-blocked out-of-fold predictions and then applied to full-train refit test predictions (zero-refit on test).")
    L.append("")
    L.append("## 4. Walk-forward OOS proper scores and paired deltas vs best single family (CatBoost)")
    L.append("")
    L.append("| Variant | Fold | n | Brier | Log-loss | ECE | dBrier vs CAT | dBrier gid CI | dBrier date CI | dLL vs CAT | dLL date CI |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["F1", "F2"]:
            r = fold_results[v][fold]
            x = r.get("vs_cat", {})
            L.append("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                v, fold, r["n"], f4(r["brier"]), f4(r["log_loss"]),
                f4(r["ece_10bin"]),
                f6(x.get("delta_brier")),
                cistr(x.get("d_brier_gid")), cistr(x.get("d_brier_date")),
                f6(x.get("delta_log_loss")),
                cistr(x.get("d_ll_date"))))
    L.append("")
    L.append("Paired deltas are challenger minus CatBoost (negative = better). B=1000 game(gid)- and date-clustered percentile bootstraps.")
    L.append("")
    L.append("## 5. Epistemic disagreement x Venn-Abers abstention gates")
    L.append("")
    L.append("Primary ensemble `%s` for gate testing. `sigma_ens = std(p_xgb,p_lgbm,p_cat,p_mlp)` (ddof=0). Venn-Abers width = IVAP isotonic interval width fit on train-fold OOF ensemble predictions. Thresholds = train-OOF quantiles. Selected = kept and `p_ens > ask + exact taker fee`; exact fee `ceil(0.07*p*(1-p)*100)/100`. Maker sensitivity uses `ceil(0.0175*p*(1-p)*100)/100`." % (head_variant,))
    L.append("")
    L.append("| Fold | Gate | Kept n | Kept frac | Kept Brier | Kept ECE | Selected n | ROI taker | ROI date CI | ROI gid CI | ROI maker | dROI vs ungated |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2"]:
        gr = fold_gates[fold]
        L.append("| %s | G_NONE (ungated) | %d | 1.000 | %s | %s | %d | %s | NA | NA | NA | 0 |" % (
            fold, gr["n"], f4(gr["ungated_brier"]), f4(gr["ungated_ece"]),
            gr["ungated_n_selected"], f4(gr["ungated_roi_taker"])))
        for gname in GATES:
            d = gr["gates"][gname]
            L.append("| %s | %s | %d | %.3f | %s | %s | %d | %s | %s | %s | %s | %s |" % (
                fold, gname, d["n_kept"], d["kept_frac"],
                f4(d.get("kept_brier")), f4(d.get("kept_ece")),
                d["n_selected"], f4(d.get("roi_taker")),
                cistr({"ci95": d.get("roi_taker_date_ci95")}),
                cistr({"ci95": d.get("roi_taker_gid_ci95")}),
                f4(d.get("roi_maker")),
                f6(d.get("dROI_vs_ungated"))))
    L.append("")
    L.append("### Epistemic gate dominance over Venn-Abers alone")
    L.append("")
    L.append("| Gate | Fold | Kept Brier (gate) | Kept Brier (VA80) | dROI vs VA80 | n_sel | VA n_sel | Pass |")
    L.append("|---|---|---|---|---|---|---|---|")
    for gname in GATES:
        if gname == "G_VA_Q80":
            continue
        for fold in ["F1", "F2"]:
            c = epi_checks[gname]["checks"][fold]
            L.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
                gname, fold, f4(c["kept_brier"]), f4(c["va_kept_brier"]),
                f6(c["dROI_vs_va"]), c["n_selected"], c["va_n_selected"],
                c["pass"]))
    L.append("")
    L.append("## 6. Pass/Fail gate and multiplicity")
    L.append("")
    L.append("- Tests logged: %d; min p=%s; min BH q=%s; min Holm=%s; BH q<=0.05: %d; Holm<=0.05: %d. BH+Holm over ALL logged tests." % (
        mult["n_tests"],
        "NA" if mult["min_p"] is None else "%.4g" % mult["min_p"],
        "NA" if mult["min_q_bh"] is None else "%.4g" % mult["min_q_bh"],
        "NA" if mult["min_q_holm"] is None else "%.4g" % mult["min_q_holm"],
        mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("- DEPLOYABLE FIX (proper-score gate): stacked ensemble beats best single family (CatBoost) on BOTH Brier and log-loss in F1 AND F2 with gid+date 95% CI upper bound < 0 and BH q<=0.05 across those tests.")
    for v in STACK_VARS:
        g = gate[v]
        parts = []
        for fold in ["F1", "F2"]:
            c = g["checks"][fold]
            parts.append("%s: dBr=%s dLL=%s maxq=%s pass=%s" % (
                fold, f6(c.get("delta_brier")), f6(c.get("delta_log_loss")),
                "NA" if c.get("max_q_bh") is None else "%.4g" % c["max_q_bh"],
                c.get("pass")))
        L.append("  - `%s`: deployable_fix=%s (%s)" % (v, g["deployable_fix"],
                                                      "; ".join(parts)))
    L.append("- DEPLOYABLE FIX (epistemic gate branch): a sigma_ens + Venn-Abers gate strictly improves kept Brier or selected post-fee ROI over Venn-Abers alone in both F1 and F2.")
    for gname in sorted(epi_checks):
        L.append("  - `%s`: dominates_va=%s" % (gname,
                                                epi_checks[gname]["dominates_va"]))
    L.append("- EDGE gate (headline stacked selected taker ROI > 0, date CI > 0, BH q<=0.05 in both folds): %s." % edge_ok)
    L.append("- **Verdict: %s** (headline `%s`; blind recompute: %s; frozen evaluator rc=0 all runs: %s)." % (
        verdict, head_variant, blind_result,
        all(x.get("returncode") == 0 for x in frozen_runs.values())
        if frozen_runs else "NA"))
    L.append("")
    L.append("## 7. Caveats")
    L.append("")
    L.append("- F1/F2 asks are sportsbook/consensus proxy prices; ROI is proxy-executable only. F3 2026-27 real-ask panel is inventoried but not scored here because the family ensemble features and OOF stacking are built on historical panel features (median-filled in forward).")
    L.append("- NCAAB cannot enter the fixed F1/F2 folds (ncaab_legs covers Nov-Dec 2026 only).")
    L.append("- Inner OOF stacking uses date-blocked K=%d folds inside the train season window; test seasons remain strictly future." % K_OOF)
    L.append("- `fs_parlay_legs` carries the pregame `f_*` features built by FBQ-188 from the per-sport datasets; `fs_nba_base`/`fs_nhl_dataset`/`fs_nfl_dataset` were not re-read row-by-row beyond inventory to avoid recreating the parent panel.")
    L.append("")
    L.append("## 8. Artifacts")
    L.append("")
    L.append("- `fbq220_multifamily_priorfit_stack_gate.py`, `.json`, `.md`")
    L.append("- `fbq220_work/eval/*.json` compact frozen-evaluator outputs; `fbq220_work/fbq220_headline_claims.json`; `fbq220_work/fbq220_blind_recompute.json`")
    L.append("- Raw prediction CSVs deleted after evaluation.")
    L.append("")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))
    log("md written", OUT_MD)

    # ---- MASTER_FINDINGS 5-line summary (idempotent) ----
    try:
        with open(MASTER) as fh:
            existing = fh.read()
    except OSError:
        existing = ""
    if "## FBQ-220" not in existing:
        h1 = fold_results[head_variant]["F1"]
        h2 = fold_results[head_variant]["F2"]
        hx1 = h1.get("vs_cat", {})
        hx2 = h2.get("vs_cat", {})
        g1 = fold_gates["F1"]["gates"]
        g2 = fold_gates["F2"]["gates"]
        lines = [
            "",
            "## FBQ-220 — Multi-family prior-fit ensemble (XGB+LGBM+CatBoost+MLP) & epistemic disagreement gate",
            "1. **OOS metric:** stacked `%s` vs CatBoost F1 n=%d Brier %s (dBrier %s, dLL %s), F2 n=%d Brier %s (dBrier %s, dLL %s); ungated selected taker ROI F1=%s F2=%s; best combined gate `G_BOTH_Q80` kept Brier F1=%s F2=%s / ROI F1=%s F2=%s." % (
                head_variant, h1["n"], f4(h1["brier"]), f6(hx1.get("delta_brier")),
                f6(hx1.get("delta_log_loss")),
                h2["n"], f4(h2["brier"]), f6(hx2.get("delta_brier")),
                f6(hx2.get("delta_log_loss")),
                f4(fold_gates["F1"]["ungated_roi_taker"]),
                f4(fold_gates["F2"]["ungated_roi_taker"]),
                f4(g1.get("G_BOTH_Q80", {}).get("kept_brier")),
                f4(g2.get("G_BOTH_Q80", {}).get("kept_brier")),
                f4(g1.get("G_BOTH_Q80", {}).get("roi_taker")),
                f4(g2.get("G_BOTH_Q80", {}).get("roi_taker"))),
            "2. **95%% CI / multiplicity:** B=1000 gid+date clustered CIs; %d tests, min BH q=%s, min Holm=%s, BH<=0.05=%d, Holm<=0.05=%d; stacked deployable_fix=%s; epistemic gate dominance any=%s." % (
                mult["n_tests"],
                "NA" if mult["min_q_bh"] is None else "%.4g" % mult["min_q_bh"],
                "NA" if mult["min_q_holm"] is None else "%.4g" % mult["min_q_holm"],
                mult["n_bh_sig"], mult["n_holm_sig"], any_stack_deploy, any_epi_dom),
            "3. **Mechanism:** convex simplex stacking weights learned by nested date-blocked OOF log-loss/Brier/tail-miss minimize prior-fit error across diverse families; `sigma_ens` = cross-family std plus Venn-Abers IVAP width flags uncertain legs for abstention before ask+fee selection.",
            "4. **Verdict:** **%s** (headline `%s`; blind recompute %s; frozen evaluator rc=0 all runs %s); ask prices historical proxies." % (
                verdict, head_variant, blind_result,
                all(x.get("returncode") == 0 for x in frozen_runs.values()) if frozen_runs else "NA"),
            "5. **Artifacts:** `fbq220_multifamily_priorfit_stack_gate.py`, `.json`, `.md`; `fbq220_work/eval/`, headline claims + blind recompute JSON; raw pred CSVs deleted; no SQLite opened, Nov 28-29 excluded.",
            "",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines))
        log("MASTER_FINDINGS appended")
    else:
        log("MASTER_FINDINGS already has FBQ-220, skipped append")

    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60, 2))


if __name__ == "__main__":
    main()
