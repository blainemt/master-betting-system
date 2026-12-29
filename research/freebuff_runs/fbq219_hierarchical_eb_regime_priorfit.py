#!/usr/bin/env python3
"""FBQ-219: Hierarchical Empirical-Bayes regime-conditioned prior-fit calibration.

Research only. Read-only derived parquet inputs; writes only under
research/freebuff_runs/. No SQLite opened, no network, no betting APIs.

Lineage: FBQ-188 zero-refit CatBoost/XGB/LGBM prior-fit transfer (NBA/NHL/NFL
80-99% legs); FBQ-202 showed frozen CAT Late-season bias -0.004668 in F2 while
a global online scalar intercept failed (+0.000016 dBrier).

Hypothesis: a hierarchical Empirical-Bayes (partial-pooling) logistic
recalibrator estimating shrunk (slope, intercept) offsets conditioned on
(season_phase x stat_type x price_bucket x spread_regime), fitted strictly on
train-fold out-of-fold (date-blocked cross-fitted) prior-fit logits, beats the
frozen FBQ-188 prior-fit on pooled AND Late-season Brier/log-loss in F1 and F2.

Panels: fs_parlay_legs.parquet + scored p_prior (NBA 2023-24 / NFL / NHL),
NBA 2024-25/2025-26 p_prior rebuilt with the FBQ-174 prior_over formula
(same as FBQ-188/FBQ-202). Sports NBA/NHL/NFL only (FBQ-188 scope; the listed
fs_nba_base/fs_nhl_dataset/fs_nfl_dataset parquets were inventoried but the
FBQ-188 leg panel already carries their pregame features f_*).
F3 2026-27 uses fs_parlay_forward_legs.parquet real Kalshi asks (secondary).

Fixed folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 ->
test 2025-26; F3 train 2023-24..2025-26 -> test 2026-27 YTD. Zero gid overlap;
Nov 28-29 excluded (BAD_DATES only has 2026-11-28/29 as in parents; no
2024/2025-11-28/29 dates exist in panel by construction of parents - we also
drop month-day 11-28/11-29 in every year to honor the rule literally).

EB recalibration details:
  z = logit(p_frozen). Per cell c: Platt logit = a_c*z + b_c.
  Cells: phase(3) x stat_type(sport|market) x price_bucket(ask) x
  spread_regime(sport-calibrated pregame |spread|).
  Hierarchy: global -> stat -> {stat x price, phase x stat}
             -> phase x stat x price -> full cell.
  Per-cell (a,b) sampling cov = inverse Fisher information at the cell MLE.
  Between-cell variances tau_a^2, tau_b^2 per level by DerSimonian-Laird
  moment estimator. EB posterior mean combines cell MLE precision with a
  Gaussian prior centred on the parent-level EB estimate (partial pooling).
  Fallback chain at apply time uses the deepest level with train n>=100 and
  >=15 per class. Recalibrators are fit on date-blocked 5-fold CROSS-FITTED
  (out-of-fold) prior-fit logits inside the train fold only (in-sample train
  logits would overstate prior-fit sharpness); the final frozen model trained
  on all train rows is then recalibrated zero-refit on the test season.
Baselines: (a) frozen CAT/XGB/LGBM/ENS, (b) global Platt on OOF logits,
(c) unregularized per-cell Platt (same fallback chain, no shrinkage),
(d) FBQ-202 online exponential-decay scalar intercept (HL30/HL60, per sport,
strictly causal, warm-started on train+past test frozen logits as in FBQ-202).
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
from scipy.special import expit, logit
from scipy.stats import poisson, nbinom, norm

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-219"
SEED = 20261222
B_BOOT = 1000
P_LO, P_HI, P_HI90 = 0.80, 0.99, 0.90
MIN_CELL = 100
MIN_CLASS = 15
K_OOF = 5

LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
NBA2324 = os.path.join(HERE, "fs_parlay_part_nba_2023-24_scored.parquet")
NFLSC = os.path.join(HERE, "fs_parlay_scored_nfl.parquet")
NHLSC = os.path.join(HERE, "fs_parlay_scored_nhl.parquet")
FROZEN = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

WORK = os.path.join(HERE, "fbq219_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "variant_preds")
for _d in (WORK, EVAL_DIR, TMP_DIR):
    os.makedirs(_d, exist_ok=True)

OUT_MD = os.path.join(HERE, "fbq219_hierarchical_eb_regime_priorfit.md")
OUT_JSON = os.path.join(HERE, "fbq219_hierarchical_eb_regime_priorfit.json")
CLAIMS = os.path.join(WORK, "fbq219_headline_claims.json")
BLIND_OUT = os.path.join(WORK, "fbq219_blind_recompute.json")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27"},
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

VARIANTS = [
    "V0_RAW_PRIOR",
    "V1_FROZEN_CAT", "V1b_FROZEN_XGB", "V1c_FROZEN_LGBM", "V1d_FROZEN_ENS",
    "V2_GLOBAL_PLATT_CAT",
    "V3_CELL_PLATT_CAT",
    "V4_HIER_EB_CAT",
    "V5_HIER_EB_CAT_COARSE",
    "V6_HIER_EB_ENS",
    "V7_ONLINE_CAT_HL30", "V8_ONLINE_CAT_HL60",
]
# challengers vs frozen CAT (paired tests)
CH_vsCAT = ["V2_GLOBAL_PLATT_CAT", "V3_CELL_PLATT_CAT", "V4_HIER_EB_CAT",
            "V5_HIER_EB_CAT_COARSE", "V7_ONLINE_CAT_HL30", "V8_ONLINE_CAT_HL60"]
FROZEN_MODELS = ["CAT", "XGB", "LGBM"]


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
# Prior rebuild (exact FBQ-174 formula, as FBQ-188/202)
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
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    df["season"] = df["season"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["market"] = df["market"].astype(str)
    return df


def assign_phase(panel):
    """Early/Mid/Late = first 25% / 25-75% / last 25% of each sport-season span."""
    panel = panel.copy()
    panel["phase"] = "Mid"
    dtv = pd.to_datetime(panel["date"])
    panel["_dt"] = dtv
    for (sp, ss), idx in panel.groupby(["sport", "season"]).groups.items():
        d = panel.loc[idx, "_dt"]
        s, e = d.min(), d.max()
        span = max((e - s).days, 1)
        frac = ((d - s).dt.days / span).clip(0, 1)
        ph = np.where(frac <= 0.25, "Early", np.where(frac <= 0.75, "Mid", "Late"))
        panel.loc[idx, "phase"] = ph
    return panel.drop(columns=["_dt"])


def assign_phase_fwd(fwd, panel):
    """Map 2026-27 YTD onto the prior (2025-26) sport-season span shifted +1y."""
    fwd = fwd.copy()
    fwd["phase"] = "Mid"
    fwd["_dt"] = pd.to_datetime(fwd["date"])
    for sp, idx in fwd.groupby("sport").groups.items():
        hist = panel[(panel["sport"] == sp) & (panel["season"] == "2025-26")]
        if len(hist) == 0:
            hist = panel[panel["sport"] == sp]
        d = fwd.loc[idx, "_dt"]
        if len(hist) > 0:
            hd = pd.to_datetime(hist["date"])
            s = hd.min() + pd.DateOffset(years=1)
            e = hd.max() + pd.DateOffset(years=1)
        else:
            s, e = d.min(), d.max()
        span = max((e - s).days, 1)
        frac = ((d - s).dt.days / span).clip(0, 1)
        ph = np.where(frac <= 0.25, "Early", np.where(frac <= 0.75, "Mid", "Late"))
        fwd.loc[idx, "phase"] = ph
    return fwd.drop(columns=["_dt"])


def spread_regime(df):
    """Sport-calibrated pregame spread regime from pregame features only.

    NBA: |spread proxy| = f_blowout (== |spread_proxy_home| in fs_nba_base);
         Close <5, Mod 5-10, Blowout >=10.
    NFL: f_abs_spread; Close <3.5, Mod 3.5-7, Blowout >=7.
    NHL: |logit(close moneyline)|; Close <0.3, Mod 0.3-0.7, Blowout >=0.7.
    """
    out = np.full(len(df), "Missing", dtype=object)
    sp = df["sport"].astype(str).to_numpy()
    def bucket(vals, t1, t2):
        v = pd.to_numeric(pd.Series(vals), errors="coerce").to_numpy(float)
        r = np.full(len(v), "Missing", dtype=object)
        ok = np.isfinite(v)
        r[ok & (v < t1)] = "Close"
        r[ok & (v >= t1) & (v < t2)] = "Mod"
        r[ok & (v >= t2)] = "Blowout"
        return r
    m = sp == "NBA"
    if m.any():
        out[m] = bucket(df["f_blowout"].to_numpy()[m], 5.0, 10.0)
    m = sp == "NFL"
    if m.any():
        out[m] = bucket(df["f_abs_spread"].to_numpy()[m], 3.5, 7.0)
    m = sp == "NHL"
    if m.any():
        ml = pd.to_numeric(df["f_close_ml"], errors="coerce").to_numpy(float)[m]
        out[m] = bucket(np.abs(logit(clip_prob(ml))), 0.3, 0.7)
    return out


def add_regime_cols(df):
    df = df.copy()
    df["stat_type"] = df["sport"].astype(str) + "|" + df["market"].astype(str)
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    df["price_bucket"] = pd.cut(
        ask, bins=[-1e-9, 0.70, 0.80, 0.85, 0.90, 0.95, 1.0001],
        labels=["<70", "70-80", "80-85", "85-90", "90-95", "95+"], right=True)
    df["price_bucket"] = df["price_bucket"].astype(str).replace("nan", "Missing")
    df["spread_regime"] = spread_regime(df)
    return df


def build_panels():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source"] + FCOLS
    legs = pd.read_parquet(LEGS, columns=list(dict.fromkeys(cols)))
    legs = legs[legs["sport"].isin(["NBA", "NHL", "NFL"])].copy()
    legs = legs[~legs["date"].astype(str).map(is_bad_date)].copy()

    parts = []
    for f in [NBA2324, NFLSC, NHLSC]:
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
                p_over[mm] = prior_over(sp, mk, d["line"].to_numpy(float)[mm], d.iloc[mm])
            p_side = np.where(d["side"].to_numpy() == "YES", p_over, 1.0 - p_over)
            legs.loc[m, "p_prior"] = p_side

    nba = legs[legs["sport"] == "NBA"]
    calc = np.full(len(nba), np.nan)
    for mk in nba["market"].unique():
        mm = (nba["market"] == mk).to_numpy()
        calc[mm] = prior_over("NBA", mk, nba["line"].to_numpy(float)[mm], nba.iloc[mm])
    calc_side = np.where(nba["side"].to_numpy() == "YES", calc, 1.0 - calc)
    sc_nba = sc.set_index("leg_id")["p_prior"]
    diff = np.abs(calc_side - nba["leg_id"].map(sc_nba).to_numpy(float))
    ok = np.isfinite(diff)
    verify = {"NBA_scored_2023_24": {
        "n": int(ok.sum()),
        "mean_abs_diff": float(np.nanmean(diff[ok])) if ok.any() else None,
        "max_abs_diff": float(np.nanmax(diff[ok])) if ok.any() else None}}

    panel = legs[(legs["p_prior"] >= P_LO) & (legs["p_prior"] <= P_HI) &
                 legs["hit"].notna() & np.isfinite(legs["p_prior"])].copy()
    panel = add_features(panel)
    panel = add_regime_cols(panel)  # stat/price/spread before phase (phase independent)
    panel = assign_phase(panel)

    fmap = {"NBA": {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"},
            "NHL": {"points": "player_points", "shots_on_goal": "player_shots_on_goal"}}
    fwd = pd.read_parquet(FWD)
    fwd = fwd[~fwd["date"].astype(str).map(is_bad_date)].copy()
    fwd = fwd[fwd["sport"].isin(["NBA", "NHL"])].copy()
    fwd["market"] = [fmap.get(s, {}).get(m, m) for s, m in zip(fwd["sport"], fwd["market"])]
    fwd["p_prior"] = pd.to_numeric(fwd["f_p_model"], errors="coerce").astype(float)
    fwd = fwd[(fwd["p_prior"] >= P_LO) & (fwd["p_prior"] <= P_HI) &
              fwd["hit"].notna() & fwd["ask"].notna()].copy()
    for c in FCOLS:
        if c not in fwd.columns:
            fwd[c] = np.nan
    fwd = add_features(fwd)
    fwd = add_regime_cols(fwd)
    fwd = assign_phase_fwd(fwd, panel)

    log("panel hist", len(panel), "fwd", len(fwd))
    log("hist counts:\n", panel.groupby(["sport", "season"]).size())
    log("fwd counts:\n", fwd.groupby(["sport", "season"]).size())
    log("phase x sport (hist):\n", panel.groupby(["sport", "phase"]).size())
    log("spread coverage:\n", panel.groupby(["sport", "spread_regime"]).size())
    log("price_bucket:\n", panel["price_bucket"].value_counts(dropna=False))
    return panel, fwd, verify


# ---------------------------------------------------------------------------
# Metrics / bootstrap / multiplicity / ROI (FBQ-188/202 conventions)
# ---------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10bin(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    bins = np.linspace(0.0, 1.0, 11)
    idx = np.clip(np.digitize(p, bins) - 1, 0, 9)
    tot = len(p); e = 0.0
    for b in range(10):
        m = idx == b
        if m.sum():
            e += (m.sum() / tot) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(e)


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"ci95": [None, None], "p_delta_ge0": None, "n_clusters": int(C)}
    sums = np.bincount(codes, weights=np.asarray(delta, float), minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        den = cnts[ii].sum()
        stats[b] = sums[ii].sum() / den if den > 0 else np.nan
    stats = stats[np.isfinite(stats)]
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_ge0 = float((np.sum(stats >= 0) + 1) / (len(stats) + 1))
    return {"ci95": [float(lo), float(hi)], "p_delta_ge0": p_ge0, "n_clusters": int(C)}


def ece_cluster_boot(p_ch, p_base, y, clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    if C < 2:
        return {"ci95": [None, None], "p_delta_ge0": None, "n_clusters": int(C)}
    bins = np.linspace(0.0, 1.0, 11)
    y = np.asarray(y, float)

    def stats_for(p):
        p = np.asarray(p, float)
        idx = np.clip(np.digitize(p, bins) - 1, 0, 9)
        cnt = np.zeros((C, 10)); sp_ = np.zeros((C, 10)); sy = np.zeros((C, 10))
        np.add.at(cnt, (codes, idx), 1.0)
        np.add.at(sp_, (codes, idx), p)
        np.add.at(sy, (codes, idx), y)
        return cnt, sp_, sy

    cntc, spc, syc = stats_for(p_ch)
    cnt0, sp0, sy0 = stats_for(p_base)
    rng = np.random.default_rng(seed)
    W = np.zeros((B, C))
    for b in range(B):
        W[b] = np.bincount(rng.integers(0, C, C), minlength=C)

    def ece_from(cnt, sp_, sy):
        N = np.where(cnt.sum(axis=1) > 0, cnt.sum(axis=1), 1.0)
        my = np.divide(sy, cnt, out=np.zeros_like(sy), where=cnt > 0)
        mp = np.divide(sp_, cnt, out=np.zeros_like(sp_), where=cnt > 0)
        return np.sum((cnt / N[:, None]) * np.abs(my - mp), axis=1)

    d = ece_from(W @ cntc, W @ spc, W @ syc) - ece_from(W @ cnt0, W @ sp0, W @ sy0)
    d = d[np.isfinite(d)]
    lo, hi = np.percentile(d, [2.5, 97.5])
    p_ge0 = float((np.sum(d >= 0) + 1) / (len(d) + 1))
    return {"ci95": [float(lo), float(hi)], "p_delta_ge0": p_ge0, "n_clusters": int(C)}


def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]; order = np.argsort(pv); m = len(pv)
    ranked = pv[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    ranked = np.clip(ranked, 0, 1)
    out = np.empty(m); out[order] = ranked; q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]; m = len(pv); order = np.argsort(pv)
    ranked = np.minimum(1.0, pv[order] * (m - np.arange(m)))
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(m); out[order] = ranked; q[ok] = out
    return q


def fee_taker(a):
    a = np.asarray(a, float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0


def fee_maker(a):
    a = np.asarray(a, float)
    return np.ceil(1.75 * a * (1.0 - a) - 1e-9) / 100.0


def roi_stats(hit, ask, clusters, fee_fn=fee_taker, B=B_BOOT, seed=SEED):
    y = np.asarray(hit, float); a = np.asarray(ask, float)
    fee = fee_fn(a); cost = a + fee; prof = y - cost
    roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    out = {}
    for name, cl in clusters.items():
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        C = len(uniq)
        if C < 2:
            out[name] = {"ci95": [None, None], "p_roi_le0": None, "n_clusters": int(C)}
            continue
        ps = np.bincount(codes, weights=prof, minlength=C)
        cs = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(seed)
        stats = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            den = cs[ii].sum()
            stats[b] = ps[ii].sum() / den if den > 0 else np.nan
        stats = stats[np.isfinite(stats)]
        lo, hi = np.percentile(stats, [2.5, 97.5])
        p_le0 = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
        out[name] = {"ci95": [float(lo), float(hi)], "p_roi_le0": p_le0, "n_clusters": int(C)}
    return {"n": int(len(y)), "hit_rate": float(y.mean()), "mean_ask": float(a.mean()),
            "mean_fee": float(fee.mean()), "roi_post_fee": roi, "boot": out}


def paired_delta(p_ch, p_base, y):
    pv = np.asarray(p_ch, float); p0 = np.asarray(p_base, float); yv = np.asarray(y, float)
    db = (pv - yv) ** 2 - (p0 - yv) ** 2
    dl = (-(yv * np.log(np.clip(pv, 1e-6, 1 - 1e-6)) +
            (1 - yv) * np.log(np.clip(1 - pv, 1e-6, 1 - 1e-6))) +
          (yv * np.log(np.clip(p0, 1e-6, 1 - 1e-6)) +
           (1 - yv) * np.log(np.clip(1 - p0, 1e-6, 1 - 1e-6))))
    return db, dl


# ---------------------------------------------------------------------------
# 2-parameter logistic (Platt) MLE + Fisher cov (Newton)
# ---------------------------------------------------------------------------
def fit_platt2(z, y):
    z = np.asarray(z, float); y = np.asarray(y, float)
    beta = np.array([1.0, 0.0])
    X = np.column_stack([z, np.ones_like(z)])
    for _ in range(50):
        eta = X @ beta
        p = expit(np.clip(eta, -30, 30))
        W = p * (1.0 - p)
        g = X.T @ (y - p)
        H = (X * W[:, None]).T @ X
        try:
            step = np.linalg.solve(H + 1e-8 * np.eye(2), g)
        except np.linalg.LinAlgError:
            break
        beta = beta + step
        beta[0] = float(np.clip(beta[0], -2.0, 5.0))
        beta[1] = float(np.clip(beta[1], -6.0, 6.0))
        if np.max(np.abs(step)) < 1e-7:
            break
    p = expit(np.clip(X @ beta, -30, 30))
    W = p * (1.0 - p)
    H = (X * W[:, None]).T @ X
    try:
        cov = np.linalg.inv(H + 1e-8 * np.eye(2))
    except np.linalg.LinAlgError:
        cov = np.diag([1e6, 1e6])
    return beta, cov


def dl_tau2(theta_hat, var):
    """DerSimonian-Laird between-cell variance for one parameter."""
    th = np.asarray(theta_hat, float); v = np.asarray(var, float)
    ok = np.isfinite(th) & np.isfinite(v) & (v > 0)
    if ok.sum() < 3:
        return 0.0
    th = th[ok]; v = v[ok]
    w = 1.0 / v
    mu = float(np.sum(w * th) / np.sum(w))
    Q = float(np.sum(w * (th - mu) ** 2))
    denom = float(np.sum(w) - np.sum(w ** 2) / np.sum(w))
    if denom <= 0:
        return 0.0
    return float(np.clip((Q - (len(th) - 1)) / denom, 0.0, 4.0))


LEVELS = [
    ("global", []),
    ("stat", ["stat_type"]),
    ("stat_price", ["stat_type", "price_bucket"]),
    ("phase_stat", ["phase", "stat_type"]),
    ("phase_stat_price", ["phase", "stat_type", "price_bucket"]),
    ("full", ["phase", "stat_type", "price_bucket", "spread_regime"]),
]
PARENT = {"global": None, "stat": "global", "stat_price": "stat",
          "phase_stat": "stat", "phase_stat_price": "phase_stat", "full": "phase_stat_price"}
LEVEL_ORDER = [n for n, _ in LEVELS]
LEVEL_COLS = dict(LEVELS)


KEY_SEP = "\x1f"  # unit separator: stat_type values themselves contain "|"


def cell_key(df, cols):
    if not cols:
        return np.full(len(df), "", dtype=object)
    parts = [df[c].astype(str).to_numpy() for c in cols]
    out = parts[0].copy()
    for p in parts[1:]:
        out = np.array([a + KEY_SEP + b for a, b in zip(out, p)], dtype=object)
    return out


def parent_key(key, from_level, to_level):
    """Map a cell key at from_level to its parent key at to_level."""
    if to_level == "global":
        return ""
    cols_from = LEVEL_COLS[from_level]
    cols_to = LEVEL_COLS[to_level]
    parts = key.split(KEY_SEP) if key != "" else []
    assert len(parts) == len(cols_from), (key, from_level, parts)
    d = dict(zip(cols_from, parts))
    return KEY_SEP.join(d[c] for c in cols_to)


def fit_hierarchy(df, z, y, max_level="full"):
    """Fit EB hierarchy on train OOF logits. Returns dict with per-level EB/MLE."""
    z = np.asarray(z, float); y = np.asarray(y, float)
    levels = LEVEL_ORDER[:LEVEL_ORDER.index(max_level) + 1]
    store = {}   # level -> {key: {theta_eb, theta_mle, cov, n}}
    taus = {}
    for lvl in levels:
        cols = LEVEL_COLS[lvl]
        keys = cell_key(df, cols)
        mle = {}
        for k in pd.unique(keys):
            m = keys == k
            yy = y[m]
            if len(yy) < MIN_CELL or min(yy.sum(), len(yy) - yy.sum()) < MIN_CLASS:
                continue
            beta, cov = fit_platt2(z[m], yy)
            mle[k] = {"theta": beta, "cov": cov, "n": int(m.sum())}
        if lvl == "global":
            if "" not in mle:  # degenerate fallback
                mle[""] = {"theta": np.array([1.0, 0.0]), "cov": np.diag([1e6, 1e6]), "n": 0}
            store[lvl] = {k: {"theta_eb": v["theta"], "theta_mle": v["theta"],
                               "cov": v["cov"], "n": v["n"]} for k, v in mle.items()}
            taus[lvl] = {"tau2_slope": None, "tau2_intercept": None, "n_cells": len(mle)}
            continue
        par_lvl = PARENT[lvl]
        par_store = store[par_lvl]
        th_a = [v["theta"][0] for v in mle.values()]
        th_b = [v["theta"][1] for v in mle.values()]
        va = [v["cov"][0, 0] for v in mle.values()]
        vb = [v["cov"][1, 1] for v in mle.values()]
        tau2a = dl_tau2(th_a, va)
        tau2b = dl_tau2(th_b, vb)
        taus[lvl] = {"tau2_slope": float(tau2a), "tau2_intercept": float(tau2b),
                     "n_cells": int(len(mle))}
        Tinv = np.diag([1.0 / max(tau2a, 1e-4), 1.0 / max(tau2b, 1e-4)])
        eb = {}
        for k, v in mle.items():
            pk = parent_key(k, lvl, par_lvl)
            if pk in par_store:
                mu_par = par_store[pk]["theta_eb"]
            else:
                mu_par = store["global"][""]["theta_eb"]
            if tau2a <= 0 and tau2b <= 0:
                theta_eb = np.array(mu_par, float)
            else:
                try:
                    Prec = np.linalg.inv(v["cov"]) + Tinv
                    theta_eb = np.linalg.solve(
                        Prec, np.linalg.inv(v["cov"]) @ v["theta"] + Tinv @ mu_par)
                except np.linalg.LinAlgError:
                    theta_eb = np.array(mu_par, float)
            eb[k] = {"theta_eb": theta_eb, "theta_mle": v["theta"],
                     "cov": v["cov"], "n": v["n"]}
        store[lvl] = eb
    return {"store": store, "taus": taus, "levels": levels}


def apply_hierarchy(hier, df, z, use_eb=True, max_level="full"):
    """Apply deepest-available (level, key) theta. Returns (p, level_used array)."""
    z = np.asarray(z, float)
    levels = hier["levels"]
    chain = [l for l in levels if LEVEL_ORDER.index(l) <= LEVEL_ORDER.index(max_level)]
    # deepest first, but prefer phase_stat_price branch over stat_price
    pref = []
    for l in ["full", "phase_stat_price", "phase_stat", "stat_price", "stat", "global"]:
        if l in chain:
            pref.append(l)
    keymap = {l: cell_key(df, LEVEL_COLS[l]) for l in pref}
    out_p = np.empty(len(df), float)
    used = np.full(len(df), "global", dtype=object)
    theta_used = np.zeros((len(df), 2))
    theta_used[:] = hier["store"]["global"][""]["theta_eb" if use_eb else "theta_mle"]
    for lvl in reversed(pref):  # global first, then progressively deeper overrides
        store_l = hier["store"][lvl]
        kk = keymap[lvl]
        for k, v in store_l.items():
            m = kk == k
            if m.any():
                theta_used[m] = v["theta_eb" if use_eb else "theta_mle"]
                used[m] = lvl
    eta = theta_used[:, 0] * z + theta_used[:, 1]
    out_p = np.clip(expit(np.clip(eta, -30, 30)), 1e-6, 1 - 1e-6)
    return out_p, used


# ---------------------------------------------------------------------------
# Prior-fit ML models (FBQ-188 specs; TabICL omitted as in FBQ-202)
# ---------------------------------------------------------------------------
def make_matrices(train_df, pred_df):
    tr = train_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    te = pred_df[FEATURES].apply(pd.to_numeric, errors="coerce")
    med = tr.median(numeric_only=True)
    tr = tr.fillna(med).fillna(0.0)
    te = te.fillna(med).fillna(0.0)
    return tr.to_numpy(float), te.to_numpy(float)


def fit_predict_models(train_df, pred_df, models=("CAT", "XGB", "LGBM")):
    Xtr, Xte = make_matrices(train_df, pred_df)
    ytr = train_df["hit"].to_numpy(int)
    preds, meta = {}, {}
    import xgboost as xgb
    import lightgbm as lgb
    from catboost import CatBoostClassifier
    makers = {
        "XGB": lambda: xgb.XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8,
            colsample_bytree=0.8, reg_lambda=1.0, tree_method="hist",
            eval_metric="logloss", n_jobs=4, random_state=SEED),
        "LGBM": lambda: lgb.LGBMClassifier(
            n_estimators=300, num_leaves=31, learning_rate=0.05, subsample=0.8,
            colsample_bytree=0.8, min_child_samples=50, reg_lambda=1.0,
            n_jobs=4, random_state=SEED, verbose=-1),
        "CAT": lambda: CatBoostClassifier(
            iterations=400, depth=5, learning_rate=0.05, l2_leaf_reg=3.0,
            loss_function="Logloss", verbose=0, allow_writing_files=False,
            random_seed=SEED, thread_count=4),
    }
    for name in models:
        t0 = time.perf_counter()
        try:
            clf = makers[name]()
            clf.fit(Xtr, ytr)
            fit_s = time.perf_counter() - t0
            t1 = time.perf_counter()
            p = clf.predict_proba(Xte)[:, 1]
            preds[name] = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
            meta[name] = {"status": "ok", "fit_s": round(fit_s, 2),
                          "predict_s": round(time.perf_counter() - t1, 2),
                          "n_train": int(len(train_df)), "n_pred": int(len(pred_df))}
        except Exception as e:
            meta[name] = {"status": "failed",
                          "error": "%s: %s" % (type(e).__name__, str(e)[:200])}
        log("fit_predict", name, meta[name])
    return preds, meta


def ens_logit(pred_dict, models):
    zs = [logit(clip_prob(pred_dict[m])) for m in models if m in pred_dict]
    return np.mean(zs, axis=0) if zs else None


# ---------------------------------------------------------------------------
# FBQ-202 online exponential-decay scalar intercept (strictly causal)
# ---------------------------------------------------------------------------
def online_intercept(z_all, y_all, day_all, test_unique_days, hl):
    order = np.argsort(day_all, kind="mergesort")
    d_sorted = day_all[order]; z_sorted = z_all[order]; y_sorted = y_all[order]
    lookback = int(8 * hl)
    out = {}; b = 0.0
    for d in np.sort(np.asarray(test_unique_days, dtype=int)):
        end = np.searchsorted(d_sorted, d, side="left")
        start = np.searchsorted(d_sorted, d - lookback, side="left")
        if end - start < 1:
            out[int(d)] = 0.0; b = 0.0; continue
        zz = z_sorted[start:end]; yy = y_sorted[start:end]
        dtv = (d - d_sorted[start:end]).astype(float)
        w = np.exp2(-dtv / float(hl))
        if float(w.sum()) < 1e-6:
            out[int(d)] = 0.0; b = 0.0; continue
        bb = b
        for _ in range(5):
            p = expit(zz + bb)
            g = float(np.sum(w * (p - yy))); h = float(np.sum(w * p * (1.0 - p)))
            if h <= 1e-9:
                break
            step = g / h; bb -= step
            if abs(step) < 1e-6:
                break
        bb = float(np.clip(bb, -2.5, 2.5))
        out[int(d)] = bb; b = bb
    return out


def day_ints(dates):
    return pd.to_datetime(pd.Series(dates)).values.astype("datetime64[D]").astype(int)


# ---------------------------------------------------------------------------
# Frozen evaluator (compact: headline variants only, CSV deleted per run)
# ---------------------------------------------------------------------------
def run_frozen(pred_df, variant_id, status="discard"):
    path = os.path.join(TMP_DIR, "%s_%s.csv" % (STUDY, variant_id))
    pred_df.to_csv(path, index=False)
    out_json = os.path.join(EVAL_DIR, "%s.json" % variant_id)
    cmd = [sys.executable, FROZEN, "eval", "--preds", path,
           "--study-id", STUDY, "--variant-id", variant_id,
           "--family", "hierarchical_eb_regime_priorfit",
           "--status", status, "--stake", "contract", "--bootstrap", "1000",
           "--no-log", "--out", out_json]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        os.remove(path)
    except OSError:
        pass
    if r.returncode != 0:
        log("frozen evaluator FAILED", variant_id, r.returncode, (r.stderr or "")[-300:])
    return {"returncode": r.returncode, "out": out_json,
            "stdout_tail": (r.stdout or "").strip().splitlines()[-2:]}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    t_all = time.time()
    panel, fwd_df, verify = build_panels()

    fold_panels = {}
    for f in FOLDS[:2]:
        tr = panel[panel["season"].isin(f["train"])].copy()
        te = panel[panel["season"] == f["test"]].copy()
        assert len(tr) > 0 and len(te) > 0, f["name"]
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), "gid overlap " + f["name"]
        assert str(tr["date"].max()) < str(te["date"].min()), "lookahead " + f["name"]
        fold_panels[f["name"]] = (tr, te)
    tr3, te3 = panel.copy(), fwd_df.copy()
    assert str(tr3["date"].max()) < str(te3["date"].min()), "lookahead F3"
    assert set(tr3["gid"]).isdisjoint(set(te3["gid"])), "gid overlap F3"
    fold_panels["F3"] = (tr3, te3)

    fold_meta = []
    for f in FOLDS:
        tr, te = fold_panels[f["name"]]
        fold_meta.append({
            "name": f["name"], "train_seasons": f["train"], "test_season": f["test"],
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "n_test_90plus_prior": int((te["p_prior"] >= P_HI90).sum()),
            "n_test_by_sport": {k: int(v) for k, v in te["sport"].value_counts().items()},
            "train_min_date": str(tr["date"].min()), "train_max_date": str(tr["date"].max()),
            "test_min_date": str(te["date"].min()), "test_max_date": str(te["date"].max()),
            "gid_overlap": 0})

    oos = {v: {} for v in VARIANTS}
    fold_results = {v: {} for v in VARIANTS}
    tests = []
    priorfit_meta = {}
    eb_diag = {}
    phase_tables = {}
    seed_ctr = [SEED]

    def next_seed():
        seed_ctr[0] += 7
        return seed_ctr[0]

    def add_test(d):
        if d.get("p") is not None and np.isfinite(d["p"]):
            tests.append(d)

    def slice_stats(p, p_base, y, mask, gid, date_, label, v, fold, with_gid=True):
        """Point + paired boot deltas for a slice vs p_base."""
        out = {"n": int(mask.sum())}
        if mask.sum() < 50:
            return out
        yy = y[mask]; pp = p[mask]; pb = p_base[mask]
        out.update({"brier": brier(pp, yy), "brier_base": brier(pb, yy),
                    "log_loss": logloss(pp, yy), "log_loss_base": logloss(pb, yy),
                    "ece": ece_10bin(pp, yy), "ece_base": ece_10bin(pb, yy),
                    "bias": float(pp.mean() - yy.mean()), "bias_base": float(pb.mean() - yy.mean()),
                    "delta_brier": float(brier(pp, yy) - brier(pb, yy)),
                    "delta_log_loss": float(logloss(pp, yy) - logloss(pb, yy)),
                    "delta_ece": float(ece_10bin(pp, yy) - ece_10bin(pb, yy))})
        db, dl = paired_delta(pp, pb, yy)
        out["d_brier_date"] = cluster_boot(db, date_[mask], seed=next_seed())
        out["d_ll_date"] = cluster_boot(dl, date_[mask], seed=next_seed())
        if with_gid:
            out["d_brier_gid"] = cluster_boot(db, gid[mask], seed=next_seed())
            out["d_ll_gid"] = cluster_boot(dl, gid[mask], seed=next_seed())
        for met in ["d_brier_date", "d_ll_date", "d_brier_gid", "d_ll_gid"]:
            if met in out:
                add_test({"test": "%s|%s|%s|%s|vs_frozenCAT" % (v, fold, label, met),
                          "v": v, "fold": fold, "slice": label, "metric": met,
                          "base": "frozenCAT", "p": out[met]["p_delta_ge0"]})
        return out

    def eval_fold(fold_name):
        tr, te = fold_panels[fold_name]
        tr = tr.reset_index(drop=True); te = te.reset_index(drop=True)
        y = te["hit"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy()
        date_ = te["date"].astype(str).to_numpy()
        phase = te["phase"].astype(str).to_numpy()
        p_raw = np.clip(te["p_prior"].to_numpy(float), 1e-6, 1 - 1e-6)
        ask = te["ask"].to_numpy(float)
        ytr = tr["hit"].to_numpy(float)

        # ---- OOF (date-blocked, within train only) ----
        oof_models = FROZEN_MODELS if fold_name in ("F1", "F2") else ["CAT"]
        uniq_dates = np.sort(tr["date"].astype(str).unique())
        date_rank = {d: i for i, d in enumerate(uniq_dates)}
        block = tr["date"].astype(str).map(date_rank).to_numpy(float)
        block = np.floor(block / max(len(uniq_dates), 1) * K_OOF).astype(int)
        block = np.clip(block, 0, K_OOF - 1)
        oof = {m: np.full(len(tr), np.nan) for m in oof_models}
        oof_meta = {}
        for b in range(K_OOF):
            m_te = block == b; m_tr = ~m_te
            pr, mt = fit_predict_models(tr[m_tr], tr[m_te], models=tuple(oof_models))
            oof_meta["block%d" % b] = mt
            for m in oof_models:
                if m in pr:
                    oof[m][m_te] = pr[m]
            log(fold_name, "OOF block", b, "n_te", int(m_te.sum()))
        assert all(np.isfinite(oof[m]).all() for m in oof_models), "OOF incomplete"
        z_oof_cat = logit(clip_prob(oof["CAT"]))
        z_oof_ens = ens_logit(oof, FROZEN_MODELS) if fold_name in ("F1", "F2") else None

        # ---- Final frozen models on full train -> test (+ train for online) ----
        all_df = pd.concat([tr.assign(_is_test=0), te.assign(_is_test=1)], ignore_index=True)
        is_test_all = all_df["_is_test"].to_numpy() == 1
        final_models = FROZEN_MODELS
        fpred, fmeta = fit_predict_models(tr, all_df, models=tuple(final_models))
        priorfit_meta[fold_name] = {"oof": oof_meta, "final": fmeta}
        preds = {}
        preds["V0_RAW_PRIOR"] = p_raw.copy()
        vmap = {"CAT": "V1_FROZEN_CAT", "XGB": "V1b_FROZEN_XGB", "LGBM": "V1c_FROZEN_LGBM"}
        for m, v in vmap.items():
            if m in fpred:
                preds[v] = np.clip(fpred[m][is_test_all], 1e-6, 1 - 1e-6)
        z_te = {}
        for m in final_models:
            if m in fpred:
                z_te[m] = logit(clip_prob(fpred[m][is_test_all]))
        if all(m in z_te for m in FROZEN_MODELS):
            z_ens_te = np.mean([z_te[m] for m in FROZEN_MODELS], axis=0)
            preds["V1d_FROZEN_ENS"] = np.clip(expit(z_ens_te), 1e-6, 1 - 1e-6)
        else:
            z_ens_te = None

        # ---- Recalibrators fitted on OOF (train only) ----
        diag = {}
        hier_cat = fit_hierarchy(tr, z_oof_cat, ytr, max_level="full")
        p_glob, used_glob = apply_hierarchy(hier_cat, te, z_te["CAT"], use_eb=True, max_level="global")
        preds["V2_GLOBAL_PLATT_CAT"] = p_glob
        p_cell, used_cell = apply_hierarchy(hier_cat, te, z_te["CAT"], use_eb=False, max_level="full")
        preds["V3_CELL_PLATT_CAT"] = p_cell
        p_eb, used_eb = apply_hierarchy(hier_cat, te, z_te["CAT"], use_eb=True, max_level="full")
        preds["V4_HIER_EB_CAT"] = p_eb
        p_coarse, used_coarse = apply_hierarchy(hier_cat, te, z_te["CAT"], use_eb=True, max_level="phase_stat")
        preds["V5_HIER_EB_CAT_COARSE"] = p_coarse
        diag["CAT"] = {
            "taus": hier_cat["taus"],
            "global_theta": [float(x) for x in hier_cat["store"]["global"][""]["theta_mle"]],
            "level_used_EB": {k: int(v) for k, v in pd.Series(used_eb).value_counts().items()},
            "level_used_CELL": {k: int(v) for k, v in pd.Series(used_cell).value_counts().items()},
            "n_cells_full_eb": int(len(hier_cat["store"]["full"])),
        }
        if z_oof_ens is not None and z_ens_te is not None:
            hier_ens = fit_hierarchy(tr, z_oof_ens, ytr, max_level="full")
            p_eb_ens, used_ens = apply_hierarchy(hier_ens, te, z_ens_te, use_eb=True, max_level="full")
            preds["V6_HIER_EB_ENS"] = p_eb_ens
            diag["ENS"] = {"taus": hier_ens["taus"],
                           "global_theta": [float(x) for x in hier_ens["store"]["global"][""]["theta_mle"]],
                           "level_used_EB": {k: int(v) for k, v in pd.Series(used_ens).value_counts().items()},
                           "n_cells_full_eb": int(len(hier_ens["store"]["full"]))}

        # ---- FBQ-202 online scalar intercept on CAT (HL30/HL60) ----
        if "CAT" in fpred:
            z_all_cat = logit(clip_prob(fpred["CAT"]))
            sp_all = all_df["sport"].astype(str).to_numpy()
            day_all = day_ints(all_df["date"].astype(str).to_numpy())
            y_all = all_df["hit"].to_numpy(float)
            sp_te = te["sport"].astype(str).to_numpy()
            day_te = day_ints(date_)
            z_cat_te = z_te["CAT"]
            for hl, vname in [(30, "V7_ONLINE_CAT_HL30"), (60, "V8_ONLINE_CAT_HL60")]:
                p_on = preds["V1_FROZEN_CAT"].copy()
                for sp in np.unique(sp_te):
                    mt = sp_te == sp; ma = sp_all == sp
                    bmap = online_intercept(z_all_cat[ma], y_all[ma], day_all[ma],
                                            np.unique(day_te[mt]), hl)
                    bvec = np.array([bmap.get(int(d), 0.0) for d in day_te[mt]])
                    p_on[mt] = np.clip(expit(z_cat_te[mt] + bvec), 1e-6, 1 - 1e-6)
                preds[vname] = p_on

        eb_diag[fold_name] = diag
        log(fold_name, "eval n", len(te), "vars", sorted(preds.keys()))
        log(fold_name, "EB diag:", json.dumps(diag)[:800])

        p_cat = preds["V1_FROZEN_CAT"]
        p_raw_slice_mask = p_raw >= P_HI90
        late_mask = phase == "Late"

        # phase bias table for raw + frozen CAT (FBQ-202 reproduction)
        for pv, pp in [("V0_RAW_PRIOR", p_raw), ("V1_FROZEN_CAT", p_cat)]:
            tab = {}
            for ph in ["Early", "Mid", "Late"]:
                mm = phase == ph
                if mm.sum() == 0:
                    continue
                tab[ph] = {"n": int(mm.sum()), "mean_p": float(pp[mm].mean()),
                           "mean_y": float(y[mm].mean()),
                           "bias": float(pp[mm].mean() - y[mm].mean()),
                           "brier": brier(pp[mm], y[mm]), "log_loss": logloss(pp[mm], y[mm]),
                           "ece": ece_10bin(pp[mm], y[mm])}
            phase_tables["%s|%s" % (fold_name, pv)] = tab

        for v in VARIANTS:
            if v not in preds:
                fold_results[v][fold_name] = {"status": "failed"}
                continue
            p = np.asarray(preds[v], float)
            oos[v][fold_name] = p
            res = {"status": "ok", "n": int(len(te)), "hit_rate": float(y.mean()),
                   "brier": brier(p, y), "log_loss": logloss(p, y), "ece": ece_10bin(p, y),
                   "bias": float(p.mean() - y.mean()),
                   "delta_brier_vs_raw": float(brier(p, y) - brier(p_raw, y)),
                   "delta_log_loss_vs_raw": float(logloss(p, y) - logloss(p_raw, y))}
            # slices with point metrics (all variants)
            res["slice_late"] = {"n": int(late_mask.sum()),
                                 "brier": brier(p[late_mask], y[late_mask]),
                                 "log_loss": logloss(p[late_mask], y[late_mask]),
                                 "ece": ece_10bin(p[late_mask], y[late_mask]),
                                 "bias": float(p[late_mask].mean() - y[late_mask].mean()),
                                 "brier_frozenCAT": brier(p_cat[late_mask], y[late_mask])}
            if p_raw_slice_mask.sum() >= 50:
                res["slice_90plus"] = {
                    "n": int(p_raw_slice_mask.sum()),
                    "brier": brier(p[p_raw_slice_mask], y[p_raw_slice_mask]),
                    "log_loss": logloss(p[p_raw_slice_mask], y[p_raw_slice_mask]),
                    "ece": ece_10bin(p[p_raw_slice_mask], y[p_raw_slice_mask]),
                    "bias": float(p[p_raw_slice_mask].mean() - y[p_raw_slice_mask].mean()),
                    "ece_frozenCAT": ece_10bin(p_cat[p_raw_slice_mask], y[p_raw_slice_mask])}
            # paired vs frozen CAT (challengers) / vs raw (frozen models)
            if v in CH_vsCAT:
                res["vs_frozenCAT_pooled"] = slice_stats(
                    p, p_cat, y, np.ones(len(y), bool), gid, date_, "pooled", v, fold_name)
                res["vs_frozenCAT_late"] = slice_stats(
                    p, p_cat, y, late_mask, gid, date_, "late", v, fold_name)
                if v in ("V2_GLOBAL_PLATT_CAT", "V3_CELL_PLATT_CAT", "V4_HIER_EB_CAT", "V8_ONLINE_CAT_HL60"):
                    res["vs_frozenCAT_90plus"] = slice_stats(
                        p, p_cat, y, p_raw_slice_mask, gid, date_, "90plus", v, fold_name, with_gid=False)
                # ECE date boot for primary EB
                if v == "V4_HIER_EB_CAT":
                    for lab, mm in [("pooled", np.ones(len(y), bool)),
                                    ("late", late_mask), ("90plus", p_raw_slice_mask)]:
                        if mm.sum() >= 50:
                            eb_ = ece_cluster_boot(p[mm], p_cat[mm], y[mm], date_[mm], seed=next_seed())
                            res["d_ece_%s_date" % lab] = eb_
                            add_test({"test": "%s|%s|%s|d_ece_date|vs_frozenCAT" % (v, fold_name, lab),
                                      "v": v, "fold": fold_name, "slice": lab,
                                      "metric": "d_ece_date", "base": "frozenCAT",
                                      "p": eb_["p_delta_ge0"]})
            if v == "V6_HIER_EB_ENS" and "V1d_FROZEN_ENS" in preds:
                p_ens = preds["V1d_FROZEN_ENS"]
                res["vs_frozenENS_pooled"] = slice_stats(
                    p, p_ens, y, np.ones(len(y), bool), gid, date_, "pooled_ens", v, fold_name)
                res["vs_frozenENS_late"] = slice_stats(
                    p, p_ens, y, late_mask, gid, date_, "late_ens", v, fold_name)
                res["vs_frozenCAT_pooled"] = slice_stats(
                    p, p_cat, y, np.ones(len(y), bool), gid, date_, "pooled", v, fold_name)
                res["vs_frozenCAT_late"] = slice_stats(
                    p, p_cat, y, late_mask, gid, date_, "late", v, fold_name)
            if v in ("V1b_FROZEN_XGB", "V1c_FROZEN_LGBM", "V1d_FROZEN_ENS", "V1_FROZEN_CAT"):
                db, dl = paired_delta(p, p_raw, y)
                res["vs_raw"] = {
                    "delta_brier": float(db.mean()), "delta_log_loss": float(dl.mean()),
                    "d_brier_date": cluster_boot(db, date_, seed=next_seed()),
                    "d_ll_date": cluster_boot(dl, date_, seed=next_seed())}
                for met in ["d_brier_date", "d_ll_date"]:
                    add_test({"test": "%s|%s|pooled|%s|vs_raw" % (v, fold_name, met),
                              "v": v, "fold": fold_name, "slice": "pooled", "metric": met,
                              "base": "raw", "p": res["vs_raw"][met]["p_delta_ge0"]})
            # ROI taker selected (all variants) + maker sensitivity for frozenCAT/EB
            fee = fee_taker(ask)
            sel = p > ask + fee
            res["n_selected_taker"] = int(sel.sum())
            if sel.sum() >= 50:
                rr = roi_stats(y[sel], ask[sel], {"gid": gid[sel], "date": date_[sel]},
                               seed=next_seed())
                res["selected_taker"] = rr
                if v in CH_vsCAT or v == "V6_HIER_EB_ENS" or v in ("V1_FROZEN_CAT",):
                    for c in ("gid", "date"):
                        add_test({"test": "%s|%s|roi_%s|selected_taker" % (v, fold_name, c),
                                  "v": v, "fold": fold_name, "slice": "selected",
                                  "metric": "roi_" + c, "base": "exec",
                                  "p": rr["boot"][c].get("p_roi_le0")})
            if v in ("V1_FROZEN_CAT", "V4_HIER_EB_CAT"):
                selm = p > ask + fee_maker(ask)
                res["n_selected_maker"] = int(selm.sum())
                if selm.sum() >= 50:
                    res["selected_maker"] = roi_stats(
                        y[selm], ask[selm], {"date": date_[selm]},
                        fee_fn=fee_maker, seed=next_seed())
            fold_results[v][fold_name] = res

    for f in FOLDS:
        eval_fold(f["name"])
        log("fold done", f["name"], "elapsed_min", round((time.time() - t_all) / 60, 2))

    # ---- Multiplicity ----
    pvals = [t["p"] for t in tests]
    q_bh = bh(pvals) if pvals else np.array([])
    q_holm = holm(pvals) if pvals else np.array([])
    for t, qb, qh in zip(tests, q_bh, q_holm):
        t["q_bh"] = float(qb); t["q_holm"] = float(qh)
    mult = {"n_tests": len(tests),
            "min_p": float(np.min(pvals)) if pvals else None,
            "min_q_bh": float(q_bh.min()) if len(q_bh) else None,
            "min_q_holm": float(q_holm.min()) if len(q_holm) else None,
            "n_bh_sig": int((q_bh <= 0.05).sum()) if len(q_bh) else 0,
            "n_holm_sig": int((q_holm <= 0.05).sum()) if len(q_holm) else 0,
            "tests": tests}
    test_map = {t["test"]: t for t in tests}

    def q_of(test_name):
        r = test_map.get(test_name)
        return r["q_bh"] if r else None

    def ci_upper(boot):
        if not boot:
            return None
        v = boot.get("ci95", [None, None])[1]
        return v

    # ---- Gate: EB_CAT vs frozen CAT, pooled+late, Brier+LL, date CI<0, BH<=0.05, F1&F2 ----
    gate = {}
    for v in CH_vsCAT + ["V6_HIER_EB_ENS"]:
        checks = {}
        deploy_all = True
        for fold in ["F1", "F2"]:
            fc = {}
            for sl, key in [("pooled", "vs_frozenCAT_pooled"), ("late", "vs_frozenCAT_late")]:
                r = fold_results[v].get(fold, {}).get(key)
                if not r or "d_brier_date" not in r:
                    fc[sl] = {"pass": False, "missing": True}; deploy_all = False; continue
                qs = []
                for met in ["d_brier_date", "d_ll_date", "d_brier_gid", "d_ll_gid"]:
                    if met in r:
                        qs.append(q_of("%s|%s|%s|%s|vs_frozenCAT" % (v, fold, sl, met)))
                maxq = float(max(x for x in qs if x is not None)) if qs and all(x is not None for x in qs) else None
                ok = bool(r["delta_brier"] < 0 and r["delta_log_loss"] < 0
                          and (ci_upper(r.get("d_brier_date")) is not None and ci_upper(r["d_brier_date"]) < 0)
                          and (ci_upper(r.get("d_ll_date")) is not None and ci_upper(r["d_ll_date"]) < 0)
                          and maxq is not None and maxq <= 0.05)
                fc[sl] = {"delta_brier": r["delta_brier"], "delta_log_loss": r["delta_log_loss"],
                          "d_brier_date_ci": r["d_brier_date"]["ci95"],
                          "d_ll_date_ci": r["d_ll_date"]["ci95"],
                          "max_q_bh": maxq, "pass": ok}
                if not ok:
                    deploy_all = False
            checks[fold] = fc
        # EDGE: also taker ROI positive (date CI>0, BH) and >= frozen CAT point ROI, both folds
        edge_all = deploy_all
        edge_checks = {}
        for fold in ["F1", "F2"]:
            rr = fold_results[v].get(fold, {}).get("selected_taker")
            rf = fold_results["V1_FROZEN_CAT"].get(fold, {}).get("selected_taker")
            if not rr or not rf:
                edge_checks[fold] = {"pass": False, "missing": True}; edge_all = False; continue
            dci = rr["boot"]["date"]["ci95"]
            qv = q_of("%s|%s|roi_date|selected_taker" % (v, fold))
            ok = bool(rr["roi_post_fee"] > 0 and dci[0] is not None and dci[0] > 0
                      and qv is not None and qv <= 0.05
                      and rr["roi_post_fee"] >= rf["roi_post_fee"])
            edge_checks[fold] = {"roi": rr["roi_post_fee"], "roi_frozenCAT": rf["roi_post_fee"],
                                 "date_ci": dci, "q_bh_date": qv, "pass": ok}
            edge_all = edge_all and ok
        gate[v] = {"deployable_fix": bool(deploy_all), "edge": bool(edge_all),
                   "checks": checks, "edge_checks": edge_checks}

    eb_gate = gate.get("V4_HIER_EB_CAT", {})
    if eb_gate.get("edge"):
        verdict = "EDGE"
    elif eb_gate.get("deployable_fix"):
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # ---- Frozen evaluator: headline variants x folds (CSV deleted per run) ----
    frozen_runs = {}
    for v in ["V1_FROZEN_CAT", "V2_GLOBAL_PLATT_CAT", "V3_CELL_PLATT_CAT", "V4_HIER_EB_CAT"]:
        for fold in ["F1", "F2", "F3"]:
            if fold not in oos[v]:
                continue
            te = fold_panels[fold][1]
            pred = pd.DataFrame({
                "outcome": te["hit"].to_numpy(int), "date": te["date"].to_numpy(),
                "gid": te["gid"].to_numpy(), "p_market": te["ask"].to_numpy(float),
                "p_model": np.asarray(oos[v][fold], float)})
            vid = "%s_%s" % (v, fold)
            st = "keep" if (v == "V4_HIER_EB_CAT" and fold == "F2") else "discard"
            frozen_runs[vid] = run_frozen(pred, vid, st)
            log("frozen", vid, "rc", frozen_runs[vid]["returncode"])

    # ---- Blind recompute on headline EB_CAT F2 ----
    te2 = fold_panels["F2"][1]
    head_preds = pd.DataFrame({
        "outcome": te2["hit"].to_numpy(int), "date": te2["date"].to_numpy(),
        "gid": te2["gid"].to_numpy(), "p_market": te2["ask"].to_numpy(float),
        "p_model": np.asarray(oos["V4_HIER_EB_CAT"]["F2"], float),
        "p_baseline": te2["p_prior"].to_numpy(float),
        "season": te2["season"].to_numpy(), "sport": te2["sport"].to_numpy(),
        "market": te2["market"].to_numpy(), "side": te2["side"].to_numpy(),
        "alt_dist": te2["alt_dist"].to_numpy(float)})
    head_path = os.path.join(TMP_DIR, "%s_headline_F2_preds.csv" % STUDY)
    head_preds.to_csv(head_path, index=False)
    blind_out = {"status": "not_run"}
    try:
        with open(os.path.join(EVAL_DIR, "V4_HIER_EB_CAT_F2.json")) as fh:
            h_eval = json.load(fh)
        hm = h_eval.get("metrics", {})
        claim = {"n": hm.get("n"), "hit_rate": hm.get("hit_rate"), "brier": hm.get("brier"),
                 "log_loss": hm.get("log_loss"), "ece_10bin": hm.get("ece_10bin")}
        write_json(claim, CLAIMS)
        rb = subprocess.run([sys.executable, BLIND, "--preds", head_path, "--claimed", CLAIMS,
                             "--stake", "contract", "--bootstrap", "1000", "--json"],
                            capture_output=True, text=True)
        try:
            blind_out = json.loads(rb.stdout)
        except Exception:
            blind_out = {"raw_stdout": rb.stdout, "raw_stderr": rb.stderr, "returncode": rb.returncode}
        blind_out["returncode"] = rb.returncode
    except Exception as e:
        blind_out = {"status": "failed", "error": "%s: %s" % (type(e).__name__, str(e)[:300])}
    write_json(blind_out, BLIND_OUT)
    try:
        os.remove(head_path)
    except OSError:
        pass
    blind_result = blind_out.get("result") if isinstance(blind_out, dict) else None
    log("blind recompute", blind_result)

    payload = {
        "study_id": STUDY,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "hypothesis": ("Hierarchical Empirical-Bayes partial-pooling recalibration "
                       "conditioned on (season_phase x stat_type x price_bucket x "
                       "spread_regime), fit on train-fold OOF prior-fit logits, beats "
                       "frozen FBQ-188 CAT prior-fit on pooled and Late-season OOS "
                       "Brier/log-loss in F1 and F2."),
        "data_note": ("Read-only derived parquets: fs_parlay_legs.parquet with scored "
                      "p_prior (fs_parlay_scored_{nfl,nhl}, fs_parlay_part_nba_2023-24_"
                      "scored), NBA 2024-25/2025-26 p_prior rebuilt FBQ-174 formula; "
                      "F3 fs_parlay_forward_legs.parquet real asks. fs_nba_base / "
                      "fs_nhl_dataset / fs_nfl_dataset inventoried (their pregame "
                      "features are carried in fs_parlay_legs f_*). No SQLite opened."),
        "panel_verification": verify,
        "folds": fold_meta,
        "priorfit_models": priorfit_meta,
        "eb_diagnostics": eb_diag,
        "phase_bias_table": phase_tables,
        "fold_results": fold_results,
        "multiplicity": mult,
        "probability_gate": gate,
        "frozen_evaluator": frozen_runs,
        "blind_recompute": blind_out,
        "blind_result": blind_result,
        "verdict": verdict,
        "headline_variant": "V4_HIER_EB_CAT",
        "runtime_s": round(time.time() - t_all, 1),
    }
    write_json(payload, OUT_JSON)
    log("json written", OUT_JSON)

    # ---------------- Markdown report ----------------
    def f4(x):
        return "NA" if x is None or (isinstance(x, float) and not np.isfinite(x)) else "%.4f" % x

    def f6(x):
        return "NA" if x is None or (isinstance(x, float) and not np.isfinite(x)) else "%+.6f" % x

    def ci(b):
        if not b:
            return "[NA, NA]"
        return "[%s, %s]" % (f6(b.get("ci95", [None, None])[0]), f6(b.get("ci95", [None, None])[1]))

    def roi_ci(b):
        if not b:
            return "[NA, NA]"
        return "[%+.4f, %+.4f]" % (b["ci95"][0] if b["ci95"][0] is not None else np.nan,
                                    b["ci95"][1] if b["ci95"][1] is not None else np.nan)

    L = []
    L.append("# FBQ-219 — Hierarchical Empirical-Bayes regime-conditioned prior-fit calibration (fixing Late-season drift)")
    L.append("")
    L.append("Generated: %s. Study: FBQ-219. Verdict: **%s**." % (dt.datetime.now().isoformat(timespec="seconds"), verdict))
    L.append("")
    L.append("## 1. Hypothesis and scope")
    L.append("")
    L.append("FBQ-188 established zero-refit CatBoost/XGB/LGBM prior-fit transfer as a large win (F2 CatBoost dBrier -0.006745 vs raw, 90%+ ECE 0.0019). FBQ-202 showed frozen CatBoost bias shifting to -0.004668 in Late season (F2) while a global online exponential-decay scalar intercept failed (dBrier +0.000016, HL60). This study tests whether a hierarchical Empirical-Bayes partial-pooling recalibrator conditioned on (season_phase x stat_type x price_bucket x spread_regime) isolates the late-season regime and beats frozen prior-fit pooled and Late in both F1 and F2.")
    L.append("")
    L.append("## 2. Data and fixed walk-forward split")
    L.append("")
    L.append("- Panel: `fs_parlay_legs.parquet` (NBA/NHL/NFL, FBQ-188 scope) with scored `p_prior`; NBA 2024-25/2025-26 rebuilt FBQ-174 `prior_over` (2023-24 rebuild vs scored mean abs diff %s). `fs_nba_base.parquet`/`fs_nhl_dataset.parquet`/`fs_nfl_dataset.parquet` inventoried; their pregame features are carried in the leg panel `f_*` columns, so no join was needed. No SQLite opened." % f6(verify.get("NBA_scored_2023_24", {}).get("mean_abs_diff")))
    L.append("- Slice: `0.80 <= p_prior <= 0.99`, finite hit. Month-day Nov 28-29 excluded in every year. Historical asks are sportsbook/consensus proxies; F3 forward asks are real Kalshi asks.")
    L.append("- Regime cells: `season_phase` = Early/Mid/Late by sport-season date span quartiles (FBQ-202 convention; F3 mapped onto prior-season span shifted +1y). `stat_type` = sport|market. `price_bucket` = ask bucket (<70, 70-80, 80-85, 85-90, 90-95, 95+). `spread_regime` = sport-calibrated pregame |spread|: NBA `f_blowout` Close<5/Mod<10/Blowout>=10; NFL `f_abs_spread` <3.5/<7/>=7; NHL |logit(f_close_ml)| <0.3/<0.7/>=0.7.")
    L.append("- Recalibrators are fit on **date-blocked 5-fold cross-fitted (OOF) prior-fit logits inside the train fold only** (leak-free: each OOF block's prior-fit model never saw that block's dates/games). Final frozen models are trained on all train rows and applied zero-refit to the test season, then recalibrated. Fitting recalibration on in-sample train logits would overstate frozen sharpness and is avoided.")
    L.append("")
    L.append("| Fold | Train rows | Test rows | Test 90%+ (p_prior) | Test by sport | Train window | Test window |")
    L.append("|---|---|---|---|---|---|---|")
    for fm in fold_meta:
        L.append("| %s | %d | %d | %d | %s | %s to %s | %s to %s |" % (
            fm["name"], fm["n_train"], fm["n_test"], fm["n_test_90plus_prior"],
            ", ".join("%s=%d" % (k, v) for k, v in fm["n_test_by_sport"].items()),
            fm["train_min_date"], fm["train_max_date"], fm["test_min_date"], fm["test_max_date"]))
    L.append("")
    L.append("## 3. Frozen prior-fit reproduction and Early/Mid/Late bias (FBQ-188/202 check)")
    L.append("")
    L.append("| Fold | Variant | n | Brier | LogLoss | ECE | bias (mean p - y) | dBrier vs raw |")
    L.append("|---|---|---|---|---|---|---|---|")
    for v in ["V0_RAW_PRIOR", "V1_FROZEN_CAT", "V1b_FROZEN_XGB", "V1c_FROZEN_LGBM", "V1d_FROZEN_ENS"]:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            if r.get("status") != "ok":
                L.append("| %s | %s | failed | | | | | |" % (fold, v)); continue
            L.append("| %s | %s | %d | %s | %s | %s | %s | %s |" % (
                fold, v, r["n"], f4(r["brier"]), f4(r["log_loss"]), f4(r["ece"]),
                f6(r["bias"]), f6(r.get("delta_brier_vs_raw"))))
    L.append("")
    L.append("Phase bias of raw prior and frozen CatBoost (mean p - mean y):")
    L.append("")
    L.append("| Fold | Variant | Early bias (n) | Mid bias (n) | Late bias (n) | Late Brier |")
    L.append("|---|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        for pv in ["V0_RAW_PRIOR", "V1_FROZEN_CAT"]:
            tab = phase_tables.get("%s|%s" % (fold, pv), {})
            def pb(ph):
                e = tab.get(ph)
                return "NA" if not e else "%s (%d)" % (f6(e["bias"]), e["n"])
            L.append("| %s | %s | %s | %s | %s | %s |" % (
                fold, pv, pb("Early"), pb("Mid"), pb("Late"),
                f4(tab.get("Late", {}).get("brier"))))
    L.append("")
    L.append("FBQ-202 (incl. small NCAAB slice, different feature set) reported frozen CAT F2 bias +0.001562 Early / +0.001661 Mid / -0.004668 Late; this NBA/NHL/NFL-only reproduction is the comparable FBQ-188-scope number.")
    L.append("")
    L.append("## 4. Hierarchical EB design and diagnostics")
    L.append("")
    L.append("Per cell c, Platt on frozen logit z: `logit(p_cal) = a_c*z + b_c`. Cell sampling covariance = inverse Fisher information at the cell MLE. Between-cell variances (tau_a^2, tau_b^2) per hierarchy level by DerSimonian-Laird moments. EB posterior combines cell precision with a Gaussian prior centred on the parent-level EB estimate: global -> stat -> {stat x price, phase x stat} -> phase x stat x price -> full. Test rows use the deepest level with train n>=100 and >=15 per class. `V3_CELL_PLATT_CAT` is the same chain with no shrinkage; `V2_GLOBAL_PLATT_CAT` is level-0 only; `V5_HIER_EB_CAT_COARSE` stops at phase x stat.")
    L.append("")
    L.append("| Fold | Base | Global (a,b) on OOF | Level | tau2 slope | tau2 intercept | n cells (level) | n full cells | Test rows by deepest level used |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for fold in ["F1", "F2", "F3"]:
        d = eb_diag.get(fold, {})
        for base in ["CAT", "ENS"]:
            if base not in d:
                continue
            gt = d[base]["global_theta"]
            for lvl, tv in d[base]["taus"].items():
                if lvl == "global":
                    continue
                L.append("| %s | %s | %.3f, %.3f | %s | %s | %s | %d | %d | %s |" % (
                    fold, base, gt[0], gt[1], lvl,
                    ("%.4f" % tv["tau2_slope"]) if tv["tau2_slope"] is not None else "NA",
                    ("%.4f" % tv["tau2_intercept"]) if tv["tau2_intercept"] is not None else "NA",
                    tv["n_cells"], d[base]["n_cells_full_eb"],
                    ", ".join("%s=%d" % (k, v) for k, v in d[base]["level_used_EB"].items()) if lvl == "full" else ""))
    L.append("")
    L.append("## 5. OOS proper scores vs frozen CatBoost (primary gate: pooled + Late, F1 & F2)")
    L.append("")
    L.append("Paired deltas are challenger minus frozen CAT (negative better). Date-clustered 95% CI (B=1000); gid CIs in JSON.")
    L.append("")
    L.append("| Variant | Fold | Slice | n | Brier (frozen) | dBrier | dBrier date CI | dLL | dLL date CI | ECE (frozen) | bias |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for v in CH_vsCAT + ["V6_HIER_EB_ENS"]:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            for sl, key in [("pooled", "vs_frozenCAT_pooled"), ("Late", "vs_frozenCAT_late")]:
                s = r.get(key)
                if not s or "delta_brier" not in s:
                    L.append("| %s | %s | %s | failed | | | | | | | |" % (v, fold, sl)); continue
                base_b = s.get("brier_base"); base_e = s.get("ece_base")
                L.append("| %s | %s | %s | %d | %s (%s) | %s | %s | %s | %s | %s (%s) | %s |" % (
                    v, fold, sl, s["n"], f4(s["brier"]), f4(base_b), f6(s["delta_brier"]),
                    ci(s.get("d_brier_date")), f6(s["delta_log_loss"]), ci(s.get("d_ll_date")),
                    f4(s["ece"]), f4(base_e), f6(s.get("bias"))))
    L.append("")
    L.append("## 6. 90%+ tail slice (p_prior>=0.90, FBQ-188 definition)")
    L.append("")
    L.append("| Variant | Fold | n | Brier | dBrier vs frozenCAT | dBrier date CI | tail ECE (frozen) |")
    L.append("|---|---|---|---|---|---|---|")
    for v in ["V1_FROZEN_CAT", "V2_GLOBAL_PLATT_CAT", "V3_CELL_PLATT_CAT", "V4_HIER_EB_CAT", "V5_HIER_EB_CAT_COARSE", "V8_ONLINE_CAT_HL60"]:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            sl = r.get("slice_90plus") or {}
            vs = r.get("vs_frozenCAT_90plus") or {}
            if not sl:
                continue
            L.append("| %s | %s | %d | %s | %s | %s | %s (%s) |" % (
                v, fold, sl.get("n", 0), f4(sl.get("brier")), f6(vs.get("delta_brier")),
                ci(vs.get("d_brier_date")), f4(sl.get("ece")), f4(sl.get("ece_frozenCAT"))))
    L.append("")
    L.append("## 7. Selected-leg post-fee ROI (taker primary; selection p > ask + fee)")
    L.append("")
    L.append("Exact Kalshi taker fee `ceil(0.07*a*(1-a)*100)/100`. Maker sensitivity (selection with maker fee `ceil(0.0175*a*(1-a)*100)/100`) in JSON for frozen CAT and EB CAT. F1/F2 asks are historical proxies; F3 asks are real Kalshi asks.")
    L.append("")
    L.append("| Variant | Fold | n selected (taker) | ROI post-fee taker | Date CI | Gid CI |")
    L.append("|---|---|---|---|---|---|")
    for v in VARIANTS:
        for fold in ["F1", "F2", "F3"]:
            r = fold_results[v].get(fold, {})
            rr = r.get("selected_taker")
            if not rr:
                if r.get("status") == "ok":
                    L.append("| %s | %s | %d | <50 selected | | |" % (v, fold, r.get("n_selected_taker", 0)))
                continue
            L.append("| %s | %s | %d | %+.4f | %s | %s |" % (
                v, fold, rr["n"], rr["roi_post_fee"],
                roi_ci(rr["boot"]["date"]), roi_ci(rr["boot"]["gid"])))
    L.append("")
    L.append("## 8. Multiplicity and gate")
    L.append("")
    L.append("- Tests logged: %d; min p=%s; min BH q=%s; min Holm=%s; BH q<=0.05: %d; Holm<=0.05: %d. BH+Holm over ALL logged tests (pooled/Late/90+ Brier+LL gid+date, ECE date for EB, vs-raw frozen tests, taker-ROI gid/date)." % (
        mult["n_tests"], f6(mult["min_p"]), f6(mult["min_q_bh"]), f6(mult["min_q_holm"]),
        mult["n_bh_sig"], mult["n_holm_sig"]))
    L.append("- DEPLOYABLE FIX gate (pre-registered): hierarchical EB beats frozen FBQ-188 CAT on pooled AND Late Brier/log-loss in both F1 and F2 with date-clustered 95% CI < 0 and BH q<=0.05 (max q over Brier/LL date+gid in slice). EDGE additionally requires taker-selected ROI >0 with date CI>0, BH q<=0.05, and >= frozen CAT point ROI, in both folds.")
    L.append("")
    L.append("| Variant | F1 pooled | F1 Late | F2 pooled | F2 Late | DEPLOYABLE FIX | EDGE |")
    L.append("|---|---|---|---|---|---|---|")
    for v in CH_vsCAT + ["V6_HIER_EB_ENS"]:
        g = gate.get(v, {})
        def gp(fold, sl):
            c = g.get("checks", {}).get(fold, {}).get(sl, {})
            return "PASS" if c.get("pass") else "fail"
        L.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            v, gp("F1", "pooled"), gp("F1", "late"), gp("F2", "pooled"), gp("F2", "late"),
            g.get("deployable_fix"), g.get("edge")))
    L.append("")
    L.append("## 9. Verdict and caveats")
    L.append("")
    L.append("**%s** — headline variant `V4_HIER_EB_CAT`. Blind recompute: %s; frozen evaluator rc=0 for all runs: %s. Runtime %.0fs." % (
        verdict, blind_result,
        all(x.get("returncode") == 0 for x in frozen_runs.values()) if frozen_runs else "NA",
        payload["runtime_s"]))
    L.append("")
    L.append("Caveats: (i) F1/F2 asks are sportsbook/consensus proxies, so ROI is proxy-executable only; F3 uses real Kalshi asks and is secondary (no ENS OOF for F3, CAT-only OOF). (ii) Recalibrators are fit on cross-fitted OOF logits within train (date-blocked; blocks span seasons so a block's training set includes later train dates — test season remains strictly future). (iii) Phase uses ex-post sport-season date span (schedule-known in practice, FBQ-202 convention). (iv) Spread regime is sport-calibrated from pregame proxies (NBA f_blowout is a rating-based spread proxy, NFL f_abs_spread, NHL moneyline-implied); measurement error attenuates regime signals. (v) NCAAB excluded (FBQ-188 scope), so F2 Late bias differs slightly from FBQ-202's -0.004668. (vi) Online HL baselines warm-start on in-sample train frozen logits exactly as FBQ-202.")
    L.append("")
    L.append("## 10. Artifacts")
    L.append("")
    L.append("- `fbq219_hierarchical_eb_regime_priorfit.py`, `.json`, `.md`")
    L.append("- `fbq219_work/eval/*.json` compact frozen-evaluator outputs; `fbq219_work/fbq219_headline_claims.json`; `fbq219_work/fbq219_blind_recompute.json`. Intermediate prediction CSVs deleted after evaluation.")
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
    if "## FBQ-219" not in existing:
        r1 = fold_results["V4_HIER_EB_CAT"].get("F1", {})
        r2 = fold_results["V4_HIER_EB_CAT"].get("F2", {})
        def gstr(v, fold, sl):
            c = gate.get(v, {}).get("checks", {}).get(fold, {}).get(sl, {})
            return "dBrier=%s dLL=%s maxBHq=%s" % (
                f6(c.get("delta_brier")), f6(c.get("delta_log_loss")),
                ("%.4f" % c["max_q_bh"]) if c.get("max_q_bh") is not None else "NA")
        roi1 = (r1.get("selected_taker") or {}).get("roi_post_fee")
        roi2 = (r2.get("selected_taker") or {}).get("roi_post_fee")
        lines = [
            "",
            "## FBQ-219 — Hierarchical EB regime-conditioned prior-fit calibration (Late drift fix)",
            "1. **OOS metric:** HierEB-CAT vs frozen CAT pooled F1 %s; pooled F2 %s; Late F1 %s; Late F2 %s (Brier/log-loss deltas); taker ROI EB F1=%s F2=%s (initiates with frozen CAT ROI in JSON); EB diagnostics tau/levels in report S4." % (
                gstr("V4_HIER_EB_CAT", "F1", "pooled"), gstr("V4_HIER_EB_CAT", "F2", "pooled"),
                gstr("V4_HIER_EB_CAT", "F1", "late"), gstr("V4_HIER_EB_CAT", "F2", "late"),
                ("%.4f" % roi1) if roi1 is not None else "NA", ("%.4f" % roi2) if roi2 is not None else "NA"),
            "2. **95%% CI / multiplicity:** date+gid clustered B=1000 CIs in report S5/S7; %d tests, min BH q=%s, min Holm=%s, BH<=0.05: %d (all logged tests, BH+Holm)." % (
                mult["n_tests"], f6(mult["min_q_bh"]), f6(mult["min_q_holm"]), mult["n_bh_sig"]),
            "3. **Mechanism:** partial pooling shrinks per-cell (slope,intercept) Platt offsets toward parent regimes (phase x stat x price x spread hierarchy, DL tau2, Fisher cov) fit on train-fold date-blocked OOF prior-fit logits; isolates Late-season regime instead of FBQ-202 global scalar shift. See report S3-S5 for frozen bias reproduction and EB level usage.",
            "4. **Verdict:** **%s** (DEPLOYABLE FIX=%s, EDGE=%s for V4_HIER_EB_CAT; blind=%s). F3 2026-27 real-ask secondary in report S5-S7." % (
                verdict, eb_gate.get("deployable_fix"), eb_gate.get("edge"), blind_result),
            "5. **Artifacts:** `fbq219_hierarchical_eb_regime_priorfit.py`, `.json`, `.md`; `fbq219_work/eval/`, headline claims + blind recompute JSON; raw pred CSVs deleted; no SQLite/live calls, Nov28-29 excluded.",
            "",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(lines))
        log("MASTER_FINDINGS appended")
    else:
        log("MASTER_FINDINGS already has FBQ-219, skipped append")

    log("DONE verdict", verdict, "elapsed_min", round((time.time() - t_all) / 60, 2))


if __name__ == "__main__":
    main()
