#!/usr/bin/env python3
"""FBQ-342: Hierarchical Empirical-Bayes shrinkage of the ultra-stable
ask-absorption slope beta as a continuous adverse-selection haircut on
FBQ-316's monotonic-LGBM pillar.

Research only. Read-only derived parquet inputs:
  - research/freebuff_runs/fs_parlay_legs.parquet
  - research/freebuff_runs/fs_parlay_forward_legs.parquet
No SQLite is opened. No live APIs, no bets, no secrets, no prediction dumps.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import spearmanr
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ315_JSON = HERE / "fbq315_joint_venn_abers_low_beta_real_ask_adverse_selection_filter.json"

STUDY = "FBQ-342"
SEED = 3162026  # inherited so M2 fits/bootstrap reproduce FBQ-316 exactly
B = 1000
EXCLUDED_MMDD = {"11-28", "11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SPORTS = ["NBA", "NHL", "NFL"]
GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
          ("POOLED", ["NBA", "NHL", "NFL"])]
F3_GROUPS = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("POOLED", ["NBA", "NHL"])]
CALIBRATORS = ["temperature", "beta"]
LAMBDAS = [0.0, 0.25, 0.50, 0.75, 1.0]
FEE_LAMBDAS = ["taker", "maker_stress"]
ASK_MODES = ["historical", "stress"]
BETA_HARD_THRESHOLD = 0.15
GAP_BASE_STRESS = 0.02  # +2c real-ask spread base (FBQ-335 primary)
CAP_FIT, CAP_VAL, CAP_CAL = 40000, 12000, 25000
LGB_LAMBDAS = [10.0, 100.0]
N_MIN_BETA = 100
VA_ROUND = 4

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


FEE_FN = {"taker": fee_taker, "maker_stress": fee_maker}

# ---------------------------------------------------------------------------
# Cell definitions (FBQ-315 compatible)
# ---------------------------------------------------------------------------


def family_of(sport, market):
    s = str(sport).upper()
    m = str(market).lower()
    if s == "NBA":
        if m in ("pts", "points", "player_points"):
            return "PTS"
        if m in ("reb", "rebounds", "player_rebounds"):
            return "REB"
        if m in ("ast", "assists", "player_assists"):
            return "AST"
        if m in ("tpm", "threes", "3pm", "player_threes"):
            return "3PM"
        if m == "total":
            return "Total"
        if m == "spread":
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    if s == "NHL":
        if m in ("player_shots_on_goal", "shots_on_goal", "sog"):
            return "SOG"
        if m in ("player_points", "points", "goals", "player_goals", "assists"):
            return "Goals/Points"
        if m == "total":
            return "Total"
        if m == "spread":
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    if s == "NFL":
        if m in ("player_reception_yds", "player_receptions", "player_rush_yds",
                 "player_receiving_yds", "player_passing_yds", "player_rush_tds",
                 "player_reception_tds", "player_passing_tds"):
            return "Passing/Rushing/Receiving"
        if m == "total":
            return "Total"
        if m == "spread":
            return "Spread"
        if m in ("moneyline", "game", "ml"):
            return "ML"
        return "Other"
    return "Other"


def band_of(p):
    p = np.asarray(p, float)
    return np.select([p < 0.20, p < 0.50, p < 0.80],
                     ["<0.20", "0.20-0.50", "0.50-0.80"], default=">=0.80")


def make_cell(sport, market, side, p):
    fam = [family_of(s, m) for s, m in zip(sport, market)]
    return np.array([f"{str(s).upper()}|{fa}|{str(sd).upper()}|{b}"
                     for s, fa, sd, b in zip(sport, fam, side, band_of(p))],
                    dtype=object)


# ---------------------------------------------------------------------------
# Prior probability (FBQ-220 prior_over, used by FBQ-315 beta maps)
# ---------------------------------------------------------------------------
from scipy.stats import norm, poisson


def _tail_prob(family, mu, line, sigma=None):
    mu = np.asarray(mu, float)
    line = np.asarray(line, float)
    if family == "poisson":
        # P(X >= line) for integer line threshold (Kalshi half-integers -> ceil)
        k = np.ceil(line - 1e-9)
        p_over = 1.0 - poisson.cdf(k - 1.0, mu)
        return np.clip(p_over, 1e-6, 1.0 - 1e-6)
    sig = np.clip(np.asarray(sigma, float), 1e-3, None)
    p_over = 1.0 - norm.cdf((line - mu) / sig)
    return np.clip(p_over, 1e-6, 1.0 - 1e-6)


def prior_over(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market in ("tpm", "player_threes"):
            return _tail_prob("poisson", np.maximum(mu, 0.05), line)
        return _tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return _tail_prob("poisson", np.maximum(mu, 0.05), line)
        return _tail_prob("normal", mu, line,
                          sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return _tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def compute_p_prior(df):
    p_prior = np.full(len(df), np.nan)
    for sp in ["NBA", "NFL", "NHL"]:
        m = (df["sport"].astype(str) == sp).to_numpy()
        if not m.any():
            continue
        sub = df.loc[m]
        po = np.full(len(sub), np.nan)
        for mk in sub["market"].unique():
            mm = (sub["market"] == mk).to_numpy()
            po[mm] = prior_over(sp, mk, sub["line"].to_numpy(float)[mm], sub.iloc[mm])
        p_prior[m] = np.where(sub["side"].astype(str).to_numpy() == "YES", po, 1.0 - po)
    return p_prior


# ---------------------------------------------------------------------------
# Panel loading (read-only derived parquet)
# ---------------------------------------------------------------------------
BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]


def base_features(df, sport_map, market_map, fill_unseen=False):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    sp = df["sport"].astype(str)
    mk = df["market"].astype(str)
    if fill_unseen:
        sport_code = sp.map(sport_map).fillna(len(sport_map)).astype(float).to_numpy()
        market_code = mk.map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    else:
        sport_code = sp.map(sport_map).astype(float).to_numpy()
        market_code = mk.map(market_map).astype(float).to_numpy()
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {
        "ask": ask, "fair": fair, "line": line, "alt_dist": alt,
        "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
        "logit_ask": np.log(a_c / (1.0 - a_c)),
        "logit_fair": np.log(f_c / (1.0 - f_c)),
        "ask_minus_fair": ask - fair, "fee_taker": fee_taker(ask),
    }


def load_historical():
    schema = pq.read_schema(HERE / "fs_parlay_legs.parquet").names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
           "fair", "line", "alt_dist", "hit", "actual"] + fcols
    raw = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=use)
    raw["date"] = raw["date"].astype(str).str[:10]
    raw = raw[raw["sport"].isin(SPORTS)]
    raw = raw[raw["season"].isin(SEASONS)]
    raw = raw[raw["hit"].isin([0, 1])]
    raw = raw[raw["ask"].between(0.01, 0.995) & raw["fair"].between(0.005, 0.995)]
    raw = raw[~raw["date"].str[-5:].isin(EXCLUDED_MMDD)]
    raw = raw.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    sport_map = {s: i for i, s in enumerate(sorted(raw["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(raw["market"].astype(str).unique()))}
    b = base_features(raw, sport_map, market_map)
    fmat = raw[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    X_common = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    X_full = np.column_stack([X_common, fmat]).astype(np.float32)
    p_prior = compute_p_prior(raw)
    meta = dict(
        y=raw["hit"].astype(np.float32).to_numpy().astype(np.float64),
        actual=pd.to_numeric(raw["actual"], errors="coerce").astype(np.float32).to_numpy().astype(np.float64),
        ask=raw["ask"].astype(np.float32).to_numpy().astype(np.float64),
        fair=raw["fair"].astype(np.float32).to_numpy().astype(np.float64),
        line=raw["line"].astype(np.float32).to_numpy().astype(np.float64),
        side=raw["side"].astype(str).to_numpy(),
        side_yes=b["side_yes"].astype(np.float64),
        date=raw["date"].astype(str).to_numpy(),
        gid=raw["gid"].astype(str).to_numpy(),
        gid_s=(raw["sport"].astype(str) + ":" + raw["gid"].astype(str)).to_numpy(),
        season=raw["season"].astype(str).to_numpy(),
        sport=raw["sport"].astype(str).to_numpy(),
        market=raw["market"].astype(str).to_numpy(),
        p_prior=p_prior,
        cell=make_cell(raw["sport"].astype(str).to_numpy(),
                       raw["market"].astype(str).to_numpy(),
                       raw["side"].astype(str).to_numpy(), p_prior),
        cf_sport=raw["sport"].astype(str).to_numpy(),
        cf_fam=np.array([family_of(s, m) for s, m in
                         zip(raw["sport"].astype(str), raw["market"].astype(str))], dtype=object),
    )
    log(f"historical rows={len(raw)} full_features={X_full.shape[1]} common={X_common.shape[1]}")
    del raw, fmat, b
    return X_full, X_common, meta, fcols, sport_map, market_map


def load_forward(sport_map, market_map):
    f = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["sport"].isin(["NBA", "NHL"])]
    f = f[f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[f["date"].str[-5:].isin(EXCLUDED_MMDD) == False]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    b = base_features(f, sport_map, market_map, fill_unseen=True)
    X_common_fwd = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    pp = pd.to_numeric(f["f_p_model"], errors="coerce").astype(float).to_numpy()
    meta = dict(
        y=f["hit"].astype(np.float32).to_numpy().astype(np.float64),
        actual=np.full(len(f), np.nan, dtype=np.float64),
        ask=f["ask"].astype(np.float32).to_numpy().astype(np.float64),
        fair=f["fair"].astype(np.float32).to_numpy().astype(np.float64),
        line=f["line"].astype(np.float32).to_numpy().astype(np.float64),
        side=f["side"].astype(str).to_numpy(),
        side_yes=b["side_yes"].astype(np.float64),
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        gid_s=(f["sport"].astype(str) + ":" + f["gid"].astype(str)).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        sport=f["sport"].astype(str).to_numpy(),
        market=f["market"].astype(str).to_numpy(),
        p_prior=pp,
        cell=make_cell(f["sport"].astype(str).to_numpy(),
                       f["market"].astype(str).to_numpy(),
                       f["side"].astype(str).to_numpy(), pp),
        cf_sport=f["sport"].astype(str).to_numpy(),
        cf_fam=np.array([family_of(s, m) for s, m in
                         zip(f["sport"].astype(str), f["market"].astype(str))], dtype=object),
    )
    log(f"forward F3 Dec-2026 rows={len(f)} dates={len(np.unique(meta['date']))}")
    return X_common_fwd, meta


# ---------------------------------------------------------------------------
# Cell beta / residual-bias maps + hierarchical Normal-Normal EB shrinkage
# ---------------------------------------------------------------------------
def cell_stats(df_cell):
    """df_cell columns: cell, e (=p_prior-fair), m (=ask-fair), y."""
    rows = []
    for cell, g in df_cell.groupby("cell", sort=True):
        n = len(g)
        if n < N_MIN_BETA:
            continue
        e = g["e"].to_numpy(float)
        m = g["m"].to_numpy(float)
        y = g["y"].to_numpy(float)
        var_e = float(np.var(e))
        if var_e <= 1e-12:
            continue
        beta = float(np.cov(e, m, ddof=0)[0, 1] / var_e)
        resid = m - (m.mean() + beta * (e - e.mean()))
        dof = max(n - 2, 1)
        sigma2 = float(np.sum(resid ** 2) / dof)
        se_beta = float(math.sqrt(max(sigma2, 0.0) / (n * var_e)))
        bias = float(np.mean(e))
        se_bias = float(np.std(e, ddof=1) / math.sqrt(n)) if n > 1 else 1.0
        parts = str(cell).split("|")
        sport = parts[0]
        stat = parts[0] + "|" + parts[1] if len(parts) > 1 else parts[0]
        rows.append(dict(cell=str(cell), sport=sport, stat=stat, n=int(n),
                         beta=beta, se_beta=se_beta, bias=bias, se_bias=se_bias))
    return pd.DataFrame(rows)


def _wmean(x, var, fallback):
    if len(x) == 0:
        return float(fallback), 0.0
    var = np.asarray(var, float)
    w = np.where(np.isfinite(var) & (var > 0), 1.0 / np.maximum(var, 1e-12), 1.0)
    w = w / w.sum()
    return float(np.sum(w * np.asarray(x, float))), float(1.0 / np.sum(w / np.maximum(var, 1e-12))) if np.all(var > 0) else float(np.mean(var))


def _shrink(theta, var, parent, tau2):
    var = np.asarray(var, float)
    if tau2 <= 0 or not np.isfinite(tau2):
        return np.full(len(theta), float(parent))
    w = tau2 / (tau2 + np.maximum(var, 1e-12))
    return w * np.asarray(theta, float) + (1.0 - w) * float(parent)


def hierarchical_eb(dfc, theta_col, se_col):
    """Normal-Normal partial pooling: grand mean -> sport -> stat -> line_band.
    Between-level variances use method-of-moments: tau2 = max(0, var(est) - mean(var_est))."""
    if len(dfc) == 0:
        return {}, {}
    dfc = dfc.copy()
    dfc["var"] = np.maximum(dfc[se_col].to_numpy(float), 1e-8) ** 2
    theta = dfc[theta_col].to_numpy(float)

    # level totals (precision weighted)
    grand, var_grand = _wmean(theta, dfc["var"].to_numpy(float), np.nan)

    sport_raw, sport_var = {}, {}
    for sp, g in dfc.groupby("sport", sort=True):
        sport_raw[sp], sport_var[sp] = _wmean(g[theta_col].to_numpy(float), g["var"].to_numpy(float), grand)
    sp_keys = sorted(sport_raw)
    sp_vals = np.array([sport_raw[k] for k in sp_keys], float)
    sp_vars = np.array([sport_var[k] for k in sp_keys], float)
    tau2_sport = max(0.0, float(np.var(sp_vals) - np.mean(sp_vars))) if len(sp_keys) > 1 else 0.0
    sport_eb = {k: float(_shrink([sport_raw[k]], [sport_var[k]], grand, tau2_sport)[0]) for k in sp_keys}

    stat_raw, stat_var = {}, {}
    for st, g in dfc.groupby("stat", sort=True):
        sp = str(st).split("|")[0]
        stat_raw[st], stat_var[st] = _wmean(g[theta_col].to_numpy(float), g["var"].to_numpy(float),
                                            sport_eb.get(sp, grand))
    st_keys = sorted(stat_raw)
    st_vals = np.array([stat_raw[k] for k in st_keys], float)
    st_vars = np.array([stat_var[k] for k in st_keys], float)
    # variance across stats within sport
    taus = []
    for sp in sp_keys:
        idx = [i for i, k in enumerate(st_keys) if str(k).split("|")[0] == sp]
        if len(idx) > 1:
            taus.append(max(0.0, float(np.var(st_vals[idx]) - np.mean(st_vars[idx]))))
    tau2_stat = float(np.mean(taus)) if taus else max(0.0, float(np.var(st_vals) - np.mean(st_vars)))
    stat_eb = {}
    for k in st_keys:
        sp = str(k).split("|")[0]
        stat_eb[k] = float(_shrink([stat_raw[k]], [stat_var[k]], sport_eb.get(sp, grand), tau2_stat)[0])

    # cells within stat (line-band level)
    cell_parent = np.array([stat_eb.get(str(c).rsplit("|", 1)[0], grand) for c in dfc["cell"]], float)
    resid = theta - cell_parent
    tau2_cell = max(0.0, float(np.var(resid) - np.mean(dfc["var"].to_numpy(float)))) if len(dfc) > 1 else 0.0
    cell_eb = _shrink(theta, dfc["var"].to_numpy(float), 0.0, tau2_cell)
    # shrink around cell parent
    cell_eb = cell_parent + _shrink(theta - cell_parent,
                                    dfc["var"].to_numpy(float), 0.0, tau2_cell)
    cell_map = {str(c): float(v) for c, v in zip(dfc["cell"], cell_eb)}
    info = dict(grand=grand, var_grand=var_grand, tau2_sport=tau2_sport,
                tau2_stat=tau2_stat, tau2_cell=tau2_cell,
                sport_eb=sport_eb, stat_eb=stat_eb)
    return cell_map, info


def build_eb_maps(hist_df, row_mask, theta_mode="beta"):
    """Fit raw cell maps on the rows selected by row_mask, then EB-shrink."""
    sub = hist_df[row_mask]
    dfc = cell_stats(sub)
    if len(dfc) == 0:
        return {}, {}, pd.DataFrame()
    if theta_mode == "beta":
        eb_beta, info_beta = hierarchical_eb(dfc, "beta", "se_beta")
    else:
        eb_beta = {}
    eb_bias, info_bias = hierarchical_eb(dfc, "bias", "se_bias")
    return eb_beta, eb_bias, dfc, info_beta, info_bias


# ---------------------------------------------------------------------------
# Venn-Abers / calibrators / M2 model (verbatim FBQ-316 for exactness)
# ---------------------------------------------------------------------------
def _nll(p, y):
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    return -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def calibrate_temperature(raw_cal, y_cal, raw_test_list):
    z_cal = logit(raw_cal)
    y_cal = np.asarray(y_cal, float)
    res = minimize_scalar(lambda a: _nll(sigmoid(a * z_cal), y_cal),
                          bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    return [sigmoid(a * logit(rt)) for rt in raw_test_list], {"a": a}


def calibrate_beta(raw_cal, y_cal, raw_test_list):
    p_cal = np.clip(np.asarray(raw_cal, float), 1e-6, 1.0 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    lp, lq = np.log(p_cal), np.log(1.0 - p_cal)

    def obj(th):
        a, b, c = th
        return _nll(sigmoid(a * lp + b * lq + c), y_cal) + 1e-4 * (a * a + b * b)

    res = minimize(obj, x0=np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    out = []
    for rt in raw_test_list:
        pt = np.clip(np.asarray(rt, float), 1e-6, 1.0 - 1e-6)
        out.append(sigmoid(a * np.log(pt) + b * np.log(1.0 - pt) + c))
    return out, {"a": a, "b": b, "c": c}


CAL_FN = {"temperature": calibrate_temperature, "beta": calibrate_beta}


def lgb_params(lam, seed, monotone=None):
    p = dict(objective="binary", metric="binary_logloss", learning_rate=0.02,
             max_depth=3, num_leaves=7, min_child_samples=50,
             subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
             lambda_l2=lam, seed=seed, verbosity=-1, num_threads=4,
             deterministic=True, force_col_wise=True)
    if monotone is not None:
        p["monotone_constraints"] = list(int(v) for v in monotone)
    return p


def fit_tune_lgbm(Xfit, yfit, offit, Xval, yval, offval, mono, seed):
    best = None
    for lam in LGB_LAMBDAS:
        params = lgb_params(lam, seed, monotone=mono)
        da = lgb.Dataset(Xfit, label=yfit, init_score=offit)
        dv = lgb.Dataset(Xval, label=yval, init_score=offval, reference=da)
        m = lgb.train(params, da, num_boost_round=300, valid_sets=[dv],
                      callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = max(1, int(m.best_iteration) + 1)
        pv = sigmoid(offval + m.predict(Xval, raw_score=True))
        vl = _nll(pv, yval)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds, params)
    return best


def refit_predict_lgbm(Xa, ya, oa, Xc, oc, Xt, ot, params, rounds, seed):
    da = lgb.Dataset(Xa, label=ya, init_score=oa)
    m = lgb.train({**params, "seed": seed}, da, num_boost_round=int(rounds))
    pc = sigmoid(oc + m.predict(Xc, raw_score=True))
    pt = sigmoid(ot + m.predict(Xt, raw_score=True))
    return np.clip(pc, 1e-6, 1.0 - 1e-6), np.clip(pt, 1e-6, 1.0 - 1e-6)


def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def band_mask(p, band):
    p = np.asarray(p, float)
    if band == "all":
        return np.ones(len(p), dtype=bool)
    if band == "p>=0.80":
        return p >= 0.80
    if band == "p<=0.20":
        return p <= 0.20
    if band == "0.40-0.60":
        return (p >= 0.40) & (p <= 0.60)
    raise ValueError(band)


# ---------------------------------------------------------------------------
# One group x fold: M2 predictions + train-fold EB maps + lambda tuning
# ---------------------------------------------------------------------------
TE_KEYS = ("y", "ask", "fair", "line", "side_yes", "date", "gid", "gid_s",
           "sport", "season", "cell")


def run_group_fold(Xmat, meta, hist_df, group, sport_list, fold, feature_names,
                   forward_meta=None, Xte_fwd=None, train_mask_override=None):
    tag = f"[{group}/{fold['name']}]"
    if forward_meta is None:
        tr_mask = np.isin(meta["season"], fold["train"]) & np.isin(meta["sport"], sport_list)
        te_mask = (meta["season"] == fold["test"]) & np.isin(meta["sport"], sport_list)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(te_mask)[0]
        te_src = {k: meta[k][idx_te] for k in TE_KEYS}
        Xte = Xmat[idx_te]
    else:
        tr_mask = np.isin(meta["season"], SEASONS) & np.isin(meta["sport"], sport_list)
        idx_tr_all = np.where(tr_mask)[0]
        idx_te = np.where(np.isin(forward_meta["sport"], sport_list))[0]
        te_src = {k: forward_meta[k][idx_te] for k in TE_KEYS}
        Xte = Xte_fwd[idx_te]
    if len(idx_tr_all) == 0 or len(idx_te) == 0:
        log(tag + f" skip train={len(idx_tr_all)} test={len(idx_te)}")
        return None
    if forward_meta is None:
        assert not (set(meta["gid_s"][idx_tr_all]) & set(meta["gid_s"][idx_te])), tag + " gid overlap"
        assert meta["date"][idx_tr_all].max() < meta["date"][idx_te].min(), tag + " date order"
    else:
        assert meta["date"][idx_tr_all].max() < te_src["date"].min(), tag + " forward date order"

    days = np.unique(meta["date"][idx_tr_all])
    days.sort()
    n_days = len(days)
    i70 = max(1, int(math.floor(n_days * 0.70)))
    i85 = min(max(i70 + 1, int(math.floor(n_days * 0.85))), n_days - 1)
    fit_days = set(days[:i70])
    val_days = set(days[i70:i85])
    cal_days = set(days[i85:])
    dates_tr = meta["date"][idx_tr_all]
    fit_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(fit_days))], CAP_FIT)
    val_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(val_days))], CAP_VAL)
    cal_idx = cap_indices(idx_tr_all[np.isin(dates_tr, list(cal_days))], CAP_CAL)

    Xfit, Xval, Xcal = Xmat[fit_idx], Xmat[val_idx], Xmat[cal_idx]
    yfit, yval, ycal = meta["y"][fit_idx], meta["y"][val_idx], meta["y"][cal_idx]
    off_fit, off_val, off_cal = logit(meta["fair"][fit_idx]), logit(meta["fair"][val_idx]), \
        logit(meta["fair"][cal_idx])
    off_te = logit(te_src["fair"])
    log(tag + f" fit={len(fit_idx)} val={len(val_idx)} cal={len(cal_idx)} test={len(te_src['y'])}")

    mono = np.zeros(len(feature_names), dtype=int)
    n2i = {nm: i for i, nm in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1

    # M2 monotonic-constrained residual LightGBM (FBQ-316 exact path)
    vl, lam_l2, rounds, params = fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val,
                                               mono, SEED + 23)
    X85, y85, o85 = np.vstack([Xfit, Xval]), np.concatenate([yfit, yval]), \
        np.concatenate([off_fit, off_val])
    pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te,
                                params, rounds, SEED + 23)
    log(tag + f" m2 mono lam={lam_l2} rounds={rounds} val={vl:.5f}")

    # calibrated test predictions (temperature + beta) as FBQ-316
    calibrated = {}
    cal_params = {}
    for cname in CALIBRATORS:
        outs, info = CAL_FN[cname](pc, ycal, [pt])
        calibrated[cname] = np.clip(np.asarray(outs[0], float), 1e-6, 1.0 - 1e-6)
        cal_params[cname] = info

    # validation-split calibration for lambda tuning, strictly chronological:
    # fit-only model -> val; calibrator fit on val -> applied to cal predictions.
    m_fit = lgb.train({**params, "seed": SEED + 23}, lgb.Dataset(Xfit, label=yfit, init_score=off_fit),
                      num_boost_round=int(rounds))
    pv_raw = sigmoid(off_val + m_fit.predict(Xval, raw_score=True))
    pv_raw = np.clip(pv_raw, 1e-6, 1.0 - 1e-6)
    val_calibrated = {}
    val_cal_params = {}
    for cname in CALIBRATORS:
        outs, info = CAL_FN[cname](pv_raw, yval, [pc])
        val_calibrated[cname] = np.clip(np.asarray(outs[0], float), 1e-6, 1.0 - 1e-6)
        val_cal_params[cname] = info

    # ---- train-fold cell beta / bias maps (strictly train dates) -----------
    if forward_meta is None:
        tr_dates = (np.isin(hist_df["date"], sorted(set(meta["date"][idx_tr_all]))) &
                    hist_df["sport"].isin(sport_list))
        val_dates = (np.isin(hist_df["date"], sorted(set(meta["date"][idx_tr_all][
            np.isin(dates_tr, list(fit_days | val_days))]))) &
                     hist_df["sport"].isin(sport_list))
    else:
        all_tr_dates = sorted(set(meta["date"][idx_tr_all]))
        all_dates = sorted(set(meta["date"]))
        early_dates = set(all_dates[:i85])
        tr_dates = np.isin(hist_df["date"], all_dates) & hist_df["sport"].isin(sport_list)
        val_dates = np.isin(hist_df["date"], sorted(early_dates)) & hist_df["sport"].isin(sport_list)
    eb_beta, eb_bias, dfc, info_beta, info_bias = build_eb_maps(hist_df, tr_dates, "beta")
    eb_beta_val, _, dfc_val, info_beta_val, _ = build_eb_maps(hist_df, val_dates, "beta")
    raw_beta_map = {str(c): float(b) for c, b in zip(dfc["cell"], dfc["beta"])} if len(dfc) else {}
    raw_bias_map = {str(c): float(b) for c, b in zip(dfc["cell"], dfc["bias"])} if len(dfc) else {}
    beta_raw_te = np.array([raw_beta_map.get(str(c), np.nan) for c in te_src["cell"]], float)
    beta_eb_te = np.array([eb_beta.get(str(c), np.nan) for c in te_src["cell"]], float)
    bias_eb_te = np.array([eb_bias.get(str(c), np.nan) for c in te_src["cell"]], float)

    # ---- lambda tuning on chronological cal split ---------------------------
    cal_cells = meta["cell"][cal_idx]
    beta_eb_cal = np.array([eb_beta_val.get(str(c), np.nan) for c in cal_cells], float)
    fair_cal = meta["fair"][cal_idx].astype(float)
    ask_cal = meta["ask"][cal_idx].astype(float)
    y_cal_arr = meta["y"][cal_idx].astype(float)
    cost_cal = ask_cal + fee_taker(ask_cal)
    lambda_sel = {}
    lambda_grid_res = {}
    for cname in CALIBRATORS:
        p_cal = val_calibrated[cname]
        edge_cal = np.maximum(0.0, p_cal - fair_cal)
        grid_res = {}
        best = (-1e9, 0.0)
        for lam in LAMBDAS:
            haircut = lam * np.where(np.isfinite(beta_eb_cal), beta_eb_cal, 0.0) * edge_cal
            p_adj = np.clip(p_cal - haircut, 1e-6, 1.0 - 1e-6)
            chosen = p_adj > cost_cal
            n_sel = int(chosen.sum())
            roi = float((y_cal_arr - cost_cal)[chosen].sum() / max(cost_cal[chosen].sum(), 1e-12)) if n_sel else None
            grid_res[str(lam)] = dict(n_selected=n_sel, roi=roi)
            score = roi if roi is not None else -1e9
            if score > best[0] + 1e-15:
                best = (score, float(lam))
        lambda_sel[cname] = best[1]
        lambda_grid_res[cname] = grid_res
    log(tag + f" lambda_sel={lambda_sel} eb_cells={len(eb_beta)} raw_cells={len(raw_beta_map)}")

    # cluster factorize + bootstrap weights (same seed scheme as FBQ-316)
    date_codes, date_uniq = pd.factorize(pd.Series(te_src["date"]).astype(str), sort=False)
    gid_codes, gid_uniq = pd.factorize(pd.Series(te_src["gid_s"]).astype(str), sort=False)
    C_date, C_gid = len(date_uniq), len(gid_uniq)
    rng = np.random.default_rng(SEED + 100 + len(group) * 7 +
                                (0 if fold["name"] in ("F1", "F3") else 1))
    W_date = rng.multinomial(C_date, np.full(C_date, 1.0 / C_date), size=B).astype(np.float64)
    W_gid = rng.multinomial(C_gid, np.full(C_gid, 1.0 / C_gid), size=B).astype(np.float64)

    del Xfit, Xval, Xcal, X85, m_fit
    return {
        "group": group, "fold": fold["name"],
        "n_train": int(len(idx_tr_all)), "n_fit": int(len(fit_idx)),
        "n_val": int(len(val_idx)), "n_cal": int(len(cal_idx)),
        "n_test": int(len(te_src["y"])), "gid_overlap": 0,
        "train_max_date": str(meta["date"][idx_tr_all].max()),
        "test_min_date": str(te_src["date"].min()),
        "params": {"m2_monotonic_lgbm": {"lam_l2": lam_l2, "rounds": int(rounds),
                                         "val_loss": vl}},
        "calibrator_params": cal_params,
        "val_calibrator_params": val_cal_params,
        "lambda_sel": lambda_sel,
        "lambda_grid": lambda_grid_res,
        "beta_cells_raw_train": raw_beta_map,
        "beta_cells_eb_train": eb_beta,
        "bias_cells_eb_train": eb_bias,
        "eb_info": info_beta,
        "eb_info_bias": info_bias,
        "te": te_src,
        "p": {"m2_monotonic_lgbm": calibrated},
        "beta_raw": beta_raw_te,
        "beta_eb": beta_eb_te,
        "bias_eb": bias_eb_te,
        "codes": {"date": date_codes.astype(np.int32), "gid": gid_codes.astype(np.int32)},
        "C": {"date": int(C_date), "gid": int(C_gid)},
        "W": {"date": W_date, "gid": W_gid},
    }


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def score_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))
    return brier, ll


def boot_ratio(cn, cs, W):
    bn, bd = W @ cn, W @ cs
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(bd > 1e-12, bn / bd, np.nan)
    rv = r[np.isfinite(r)]
    if len(rv) == 0:
        return None, None, None
    lo, hi = np.percentile(rv, [2.5, 97.5])
    p_le0 = float((np.sum(rv <= 0.0) + 1) / (len(rv) + 1))
    return float(lo), float(hi), p_le0


def boot_diff_ratio(cn1, cs1, cn2, cs2, W):
    bn1, bd1, bn2, bd2 = W @ cn1, W @ cs1, W @ cn2, W @ cs2
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(bd1 > 1e-12, bn1 / bd1, np.nan) - np.where(bd2 > 1e-12, bn2 / bd2, np.nan)
    rv = r[np.isfinite(r)]
    if len(rv) == 0:
        return None, None, None
    lo, hi = np.percentile(rv, [2.5, 97.5])
    p_le0 = float((np.sum(rv <= 0.0) + 1) / (len(rv) + 1))
    return float(lo), float(hi), p_le0


def boot_mean_delta(dvec, codes, C, W):
    s = np.bincount(codes, weights=dvec, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    b = (W @ s) / np.maximum(W @ c, 1.0)
    b = b[np.isfinite(b)]
    if len(b) == 0:
        return None, None, None
    lo, hi = np.percentile(b, [2.5, 97.5])
    p_two = float(min(1.0, 2.0 * min((np.sum(b <= 0.0) + 1) / (len(b) + 1),
                                     (np.sum(b >= 0.0) + 1) / (len(b) + 1))))
    return float(lo), float(hi), p_two


def eval_combo(res, calibrator, ask_mode):
    te = res["te"]
    y = np.asarray(te["y"], float)
    fair = np.asarray(te["fair"], float)
    ask_hist = np.asarray(te["ask"], float)
    p_raw = np.asarray(res["p"]["m2_monotonic_lgbm"][calibrator], float)
    beta_raw = np.asarray(res["beta_raw"], float)
    beta_eb = np.asarray(res["beta_eb"], float)
    bib = np.where(np.isfinite(beta_eb), beta_eb, 0.0)
    if ask_mode == "historical":
        ask = ask_hist
    else:
        edge = np.maximum(0.0, p_raw - fair)
        beta_true = np.where(np.isfinite(beta_raw), np.clip(beta_raw, 0.0, 0.5), 0.0)
        ask = np.clip(fair + GAP_BASE_STRESS + beta_true * edge, 0.001, 0.999)
    lam = float(res["lambda_sel"][calibrator])
    p_adj = np.clip(p_raw - lam * bib * np.maximum(0.0, p_raw - fair), 1e-6, 1.0 - 1e-6)
    mask_hard = np.isfinite(beta_raw) & (beta_raw <= BETA_HARD_THRESHOLD)
    return dict(y=y, fair=fair, ask=ask, p_raw=p_raw, p_adj=p_adj, mask_hard=mask_hard,
                lam=lam, beta_raw=beta_raw, beta_eb=beta_eb)


def make_tests_for_group_fold(res, group, fold_name, out_rows, out_tests, out_roi):
    """Append metrics and bootstrap tests for all calibrator x ask x fee."""
    for cname in CALIBRATORS:
        for ask_mode in ASK_MODES:
            d = eval_combo(res, cname, ask_mode)
            y, ask = d["y"], d["ask"]
            p_raw, p_adj, mask_hard = d["p_raw"], d["p_adj"], d["mask_hard"]
            date_codes, gid_codes = res["codes"]["date"], res["codes"]["gid"]
            C_date, C_gid = res["C"]["date"], res["C"]["gid"]
            W_date, W_gid = res["W"]["date"], res["W"]["gid"]
            # score metrics (S1 raw all, S2 raw on hard mask, S3 p_adj all)
            b1, l1 = score_vec(y, p_raw)
            b3, l3 = score_vec(y, p_adj)
            b2, l2 = (b1[mask_hard], l1[mask_hard])

            def rec(strategy, subset, bvec, lvec, ysub):
                return dict(group=group, fold=fold_name, calibrator=cname,
                            ask_mode=ask_mode, strategy=strategy,
                            n=int(len(ysub)),
                            brier=float(np.mean(bvec)) if len(ysub) else None,
                            log_loss=float(np.mean(lvec)) if len(ysub) else None,
                            mean_prediction=float(np.mean(p_raw[subset] if strategy != "continuous_haircut" else p_adj[subset])) if len(ysub) else None,
                            observed_rate=float(np.mean(ysub)) if len(ysub) else None,
                            lambda_used=(d["lam"] if strategy == "continuous_haircut" else None))

            all_mask = np.ones(len(y), dtype=bool)
            out_rows.append(rec("raw", all_mask, b1, l1, y))
            out_rows.append(rec("hard_mask_beta_le_0.15", mask_hard, b2, l2, y[mask_hard]))
            out_rows.append(rec("continuous_haircut", all_mask, b3, l3, y))

            # score delta tests S3 - S1
            for met, db in [("brier", b3 - b1), ("log_loss", l3 - l1)]:
                for cl, codes, C, W in (("date", date_codes, C_date, W_date),
                                        ("gid", gid_codes, C_gid, W_gid)):
                    lo, hi, p = boot_mean_delta(db, codes, C, W)
                    out_tests.append(dict(
                        kind="score_delta", group=group, fold=fold_name, calibrator=cname,
                        ask_mode=ask_mode, metric=met, contrast="continuous_minus_raw",
                        strategy="continuous_haircut", cluster=cl,
                        n=int(len(y)), estimate=float(np.mean(db)),
                        ci95_lo=lo, ci95_hi=hi, p_raw=p))

            # ROI strategies
            for fee_name in FEE_LAMBDAS:
                fee_fn = FEE_FN[fee_name]
                cost = ask + fee_fn(ask)
                strategies = {
                    "raw": (p_raw > cost) & np.isfinite(p_raw),
                    "hard_mask_beta_le_0.15": (p_raw > cost) & mask_hard & np.isfinite(p_raw),
                    "continuous_haircut": (p_adj > cost) & np.isfinite(p_adj),
                }
                cl_sums = {}
                for sname, chosen in strategies.items():
                    net = np.where(chosen, y - cost, 0.0)
                    stake = np.where(chosen, cost, 0.0)
                    n_sel = int(chosen.sum())
                    roi = float(net.sum() / stake.sum()) if n_sel and stake.sum() > 0 else None
                    cl_sums[sname] = {}
                    for cl, codes, C, W in (("date", date_codes, C_date, W_date),
                                            ("gid", gid_codes, C_gid, W_gid)):
                        cn = np.bincount(codes, weights=net, minlength=C)
                        cs = np.bincount(codes, weights=stake, minlength=C)
                        lo, hi, p_le0 = boot_ratio(cn, cs, W)
                        cl_sums[sname][cl] = (cn, cs)
                        out_tests.append(dict(
                            kind="roi_abs", group=group, fold=fold_name, calibrator=cname,
                            ask_mode=ask_mode, fee_schedule=fee_name, strategy=sname,
                            cluster=cl, selected_n=n_sel, test_n=int(len(y)),
                            estimate=roi, ci95_lo=lo, ci95_hi=hi, p_raw=p_le0))
                    out_roi.append(dict(
                        group=group, fold=fold_name, calibrator=cname, ask_mode=ask_mode,
                        fee_schedule=fee_name, strategy=sname, selected_n=n_sel,
                        test_n=int(len(y)), roi=roi, lambda_used=(d["lam"] if sname == "continuous_haircut" else None)))
                # paired ROI diffs vs raw
                for sname in ["hard_mask_beta_le_0.15", "continuous_haircut"]:
                    for cl, codes, C, W in (("date", date_codes, C_date, W_date),
                                            ("gid", gid_codes, C_gid, W_gid)):
                        cn1, cs1 = cl_sums[sname][cl]
                        cn2, cs2 = cl_sums["raw"][cl]
                        net1 = np.where(strategies[sname], y - cost, 0.0)
                        stake1 = np.where(strategies[sname], cost, 0.0)
                        net2 = np.where(strategies["raw"], y - cost, 0.0)
                        stake2 = np.where(strategies["raw"], cost, 0.0)
                        roi1 = float(net1.sum() / stake1.sum()) if stake1.sum() > 0 else None
                        roi2 = float(net2.sum() / stake2.sum()) if stake2.sum() > 0 else None
                        est = (roi1 - roi2) if (roi1 is not None and roi2 is not None) else None
                        lo, hi, p_le0 = boot_diff_ratio(cn1, cs1, cn2, cs2, W)
                        out_tests.append(dict(
                            kind="roi_diff", group=group, fold=fold_name, calibrator=cname,
                            ask_mode=ask_mode, fee_schedule=fee_name, strategy=sname,
                            contrast=f"{sname}_minus_raw", cluster=cl,
                            selected_n=int(strategies[sname].sum()), test_n=int(len(y)),
                            estimate=est, ci95_lo=lo, ci95_hi=hi, p_raw=p_le0))


def bh_holm(rows):
    valid = [i for i, r in enumerate(rows) if r.get("p_raw") is not None and np.isfinite(r["p_raw"])]
    if not valid:
        return
    p = np.array([rows[i]["p_raw"] for i in valid], dtype=float)
    n = len(p)
    order = np.argsort(p)
    bh = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate(p[order] * (n - np.arange(n)))
    for rank, pos in enumerate(order):
        rows[valid[pos]]["bh_q"] = float(min(1.0, bh[rank]))
        rows[valid[pos]]["holm_p"] = float(min(1.0, holm[rank]))


def fmt(x, nd=6):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return f"{v:.{nd}f}" if math.isfinite(v) else "NA"
    except Exception:
        return "NA"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        v = float(x)
        return "NA" if not math.isfinite(v) else f"{100.0*v:+.{nd}f}%"
    except Exception:
        return "NA"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading historical panel")
    X_full, X_common, meta, fcols, sport_map, market_map = load_historical()
    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)
    log("loading forward F3 Dec-2026")
    X_fwd, meta_fwd = load_forward(sport_map, market_map)

    # hist_df for beta maps (aligned with meta order)
    hist_df = pd.DataFrame({
        "sport": meta["sport"], "date": meta["date"], "cell": meta["cell"],
        "e": meta["p_prior"] - meta["fair"], "m": meta["ask"] - meta["fair"],
        "y": meta["y"],
    })
    valid = (np.isfinite(hist_df["e"]) & np.isfinite(hist_df["m"]))
    hist_df = hist_df[valid].reset_index(drop=True)
    log(f"hist beta universe rows={len(hist_df)}")

    # verify train maps against FBQ-315 stored maps
    with open(FBQ315_JSON) as fh:
        fbq315 = json.load(fh)
    verify = {}
    for fn, seasons in [("F1", ["2023-24"]), ("F2", ["2023-24", "2024-25"])]:
        m = hist_df["date"].str[:4].notna()  # placeholder mask, use season via meta alignment
        # recompute season from meta join: rebuild mask on meta then filter valid
        raw_mask = np.isin(meta["season"], seasons) & valid
        sub = hist_df[raw_mask[valid]]
        dfc = cell_stats(sub)
        ref = fbq315["beta_maps"].get(fn + "_train", {})
        ours = {str(c): float(b) for c, b in zip(dfc["cell"], dfc["beta"])}
        keys = sorted(set(ours) & set(ref))
        if len(keys) >= 3:
            x = np.array([ours[k] for k in keys]); y = np.array([ref[k] for k in keys])
            verify[fn + "_train_vs_FBQ315"] = dict(
                n_cells=len(keys), spearman=float(spearmanr(x, y).statistic),
                max_abs_diff=float(np.max(np.abs(x - y))))
        else:
            verify[fn + "_train_vs_FBQ315"] = dict(n_cells=len(keys))
    log(f"beta map verification vs FBQ-315: {verify}")

    results = {}
    for fold in FOLDS:
        for group, sport_list in GROUPS:
            res = run_group_fold(X_full, meta, hist_df, group, sport_list, fold, full_names)
            if res is None:
                continue
            results[f"{group}|{fold['name']}"] = res
    del X_full
    log("F1/F2 M2 predictions complete")

    results3 = {}
    for group, sport_list in F3_GROUPS:
        fold3 = dict(name="F3", train=SEASONS, test="2026-27-Dec")
        res = run_group_fold(X_common, meta, hist_df, group, sport_list, fold3,
                             common_names, forward_meta=meta_fwd, Xte_fwd=X_fwd)
        if res is None:
            continue
        results3[f"{group}|F3"] = res
    del X_common, X_fwd
    log("F3 M2 predictions complete")

    # ---- evaluation ---------------------------------------------------------
    metric_rows, roi_rows, tests = [], [], []
    for key in sorted(results):
        res = results[key]
        make_tests_for_group_fold(res, res["group"], res["fold"], metric_rows, tests, roi_rows)
    for key in sorted(results3):
        res = results3[key]
        make_tests_for_group_fold(res, res["group"], res["fold"], metric_rows, tests, roi_rows)
    bh_holm(tests)
    log(f"evaluation complete: metric_rows={len(metric_rows)} roi_rows={len(roi_rows)} tests={len(tests)}")

    # index maps
    def find_roi(group, fold, cal, ask_mode, fee, strat, cluster):
        return next((r for r in tests if r["kind"] == "roi_abs" and r["group"] == group and
                     r["fold"] == fold and r["calibrator"] == cal and r["ask_mode"] == ask_mode and
                     r["fee_schedule"] == fee and r["strategy"] == strat and r["cluster"] == cluster), None)

    def find_diff(group, fold, cal, ask_mode, fee, strat, cluster):
        return next((r for r in tests if r["kind"] == "roi_diff" and r["group"] == group and
                     r["fold"] == fold and r["calibrator"] == cal and r["ask_mode"] == ask_mode and
                     r["fee_schedule"] == fee and r["strategy"] == strat and r["cluster"] == cluster), None)

    def find_score(group, fold, cal, ask_mode, metric, cluster):
        return next((r for r in tests if r["kind"] == "score_delta" and r["group"] == group and
                     r["fold"] == fold and r["calibrator"] == cal and r["ask_mode"] == ask_mode and
                     r["metric"] == metric and r["cluster"] == cluster), None)

    # ---- gates --------------------------------------------------------------
    edge_cells = []
    for group, _ in GROUPS:
        for cal in CALIBRATORS:
            for ask_mode in ASK_MODES:
                ok = True
                detail = {}
                for fold_name in ["F1", "F2"]:
                    a_d = find_roi(group, fold_name, cal, ask_mode, "taker", "continuous_haircut", "date")
                    a_g = find_roi(group, fold_name, cal, ask_mode, "taker", "continuous_haircut", "gid")
                    d_d = find_diff(group, fold_name, cal, ask_mode, "taker", "continuous_haircut", "date")
                    d_g = find_diff(group, fold_name, cal, ask_mode, "taker", "continuous_haircut", "gid")
                    if (a_d is None or a_g is None or a_d["selected_n"] < 50):
                        ok = False
                        break
                    cond = (a_d["estimate"] is not None and a_d["estimate"] > 0 and
                            a_g["estimate"] is not None and a_g["estimate"] > 0 and
                            a_d["ci95_lo"] is not None and a_d["ci95_lo"] > 0 and
                            a_g["ci95_lo"] is not None and a_g["ci95_lo"] > 0 and
                            a_d.get("bh_q") is not None and a_g.get("bh_q") is not None and
                            a_d["bh_q"] <= 0.05 and a_g["bh_q"] <= 0.05 and
                            d_d is not None and d_g is not None and
                            d_d["estimate"] is not None and d_d["estimate"] > 0 and
                            d_d["ci95_lo"] is not None and d_d["ci95_lo"] > 0 and
                            d_g["ci95_lo"] is not None and d_g["ci95_lo"] > 0 and
                            d_d.get("bh_q") is not None and d_d["bh_q"] <= 0.05 and
                            d_g.get("bh_q") is not None and d_g["bh_q"] <= 0.05)
                    def pack(r, d):
                        return None if r is None else {
                            "estimate": r["estimate"], "ci95": [r["ci95_lo"], r["ci95_hi"]],
                            "bh_q": r.get("bh_q"), "holm_p": r.get("holm_p"),
                            "selected_n": r.get("selected_n")}
                    detail[fold_name] = {"roi": pack(a_d, None), "diff_vs_raw": pack(d_d, None),
                                         "gid_roi_ci": pack(a_g, None), "gid_diff_ci": pack(d_g, None)}
                    if not cond:
                        ok = False
                if ok:
                    edge_cells.append({"group": group, "calibrator": cal,
                                       "ask_mode": ask_mode, "detail": detail})
    edge_gate = len(edge_cells) > 0

    deploy_cells = []
    for group, _ in GROUPS:
        for cal in CALIBRATORS:
            for ask_mode in ASK_MODES:
                ok = True
                detail = {}
                for fold_name in ["F1", "F2"]:
                    for metric in ["brier", "log_loss"]:
                        for cl in ["date", "gid"]:
                            r = find_score(group, fold_name, cal, ask_mode, metric, cl)
                            if (r is None or r["estimate"] is None or r["estimate"] >= 0 or
                                    r["ci95_hi"] is None or r["ci95_hi"] >= 0 or
                                    r.get("bh_q") is None or r["bh_q"] > 0.05):
                                ok = False
                            detail[f"{fold_name}_{metric}_{cl}"] = None if r is None else {
                                "estimate": r["estimate"], "ci95": [r["ci95_lo"], r["ci95_hi"]],
                                "bh_q": r.get("bh_q")}
                    if not ok:
                        break
                if ok:
                    deploy_cells.append({"group": group, "calibrator": cal,
                                         "ask_mode": ask_mode, "detail": detail})
    deploy_gate = len(deploy_cells) > 0

    if edge_gate and deploy_gate:
        verdict = "EDGE + DEPLOYABLE FIX"
    elif edge_gate:
        verdict = "EDGE"
    elif deploy_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # raw-only inherited edge summary (for context)
    raw_edge_cells = []
    for group, _ in GROUPS:
        for cal in CALIBRATORS:
            for ask_mode in ASK_MODES:
                ok = True
                for fold_name in ["F1", "F2"]:
                    a_d = find_roi(group, fold_name, cal, ask_mode, "taker", "raw", "date")
                    a_g = find_roi(group, fold_name, cal, ask_mode, "taker", "raw", "gid")
                    if (a_d is None or a_g is None or a_d["selected_n"] < 50 or
                            a_d["estimate"] is None or a_d["estimate"] <= 0 or
                            a_d["ci95_lo"] is None or a_d["ci95_lo"] <= 0 or
                            a_g["ci95_lo"] is None or a_g["ci95_lo"] <= 0 or
                            a_d.get("bh_q") is None or a_d["bh_q"] > 0.05):
                        ok = False
                if ok:
                    raw_edge_cells.append({"group": group, "calibrator": cal, "ask_mode": ask_mode})

    mult = dict(
        n_tests=len(tests),
        n_roi_abs=sum(1 for r in tests if r["kind"] == "roi_abs"),
        n_roi_diff=sum(1 for r in tests if r["kind"] == "roi_diff"),
        n_score_delta=sum(1 for r in tests if r["kind"] == "score_delta"),
        n_bh_le_005=sum(1 for r in tests if r.get("bh_q") is not None and r["bh_q"] <= 0.05),
        n_holm_le_005=sum(1 for r in tests if r.get("holm_p") is not None and r["holm_p"] <= 0.05),
        min_p=min((r["p_raw"] for r in tests if r.get("p_raw") is not None), default=None),
        min_bh_q=min((r.get("bh_q") for r in tests if r.get("bh_q") is not None), default=None),
        min_holm_p=min((r.get("holm_p") for r in tests if r.get("holm_p") is not None), default=None),
    )

    payload = {
        "study": STUDY,
        "generated_utc": dt.datetime.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "excluded_dates": sorted(EXCLUDED_MMDD),
        "libraries": {"lightgbm": lgb.__version__},
        "data": {
            "historical_rows_used": int(len(hist_df)),
            "full_features": len(full_names),
            "common_features": len(common_names),
            "forward_f3_rows": int(len(meta_fwd["y"])),
            "forward_f3_sports": sorted(set(meta_fwd["sport"].tolist())),
            "sqlite_opened": False,
            "prediction_dumps_written": False,
            "beta_map_verification_vs_FBQ315": verify,
        },
        "method": {
            "m2": "FBQ-316 M2 monotonic-constrained LightGBM residual anchored on logit(market fair) via init_score; SEED+23 exact reproduction; monotone_constraints (+1) on logit_fair, f_z, alt_dist where present",
            "calibrators": ["temperature", "beta"],
            "beta_definition": "train-fold cell OLS slope beta = Cov(p_prior - fair, ask - fair) / Var(p_prior - fair) with n>=100 per cell (sport|stat|side|line_band), same as FBQ-315",
            "residual_bias_definition": "train-fold cell mean edge bias = mean(p_prior - fair), SE = std/sqrt(n), hierarchically EB-shrunk",
            "hierarchical_eb": "Normal-Normal partial pooling grand mean -> sport -> stat -> line_band; weight = tau2/(tau2+se^2), tau2 by method of moments max(0, var(est)-mean(var_est))",
            "haircut_formula": "p_adj = p_model - lambda * beta_EB(c) * max(0, p_model - p_fair)",
            "lambda_grid": LAMBDAS,
            "lambda_tuning": "strictly on chronological validation split (last 15% of train dates), calibrator fit on fit-only model predictions on middle 15%; beta_EB for validation fit on fit+val train dates only",
            "hard_mask_policy": f"FBQ-315 hard threshold beta_train(c) <= {BETA_HARD_THRESHOLD}",
            "roi_rule": "trade when p > ask + exact fee",
            "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                     "maker_stress": "ceil(0.0175*p*(1-p)*100)/100"},
            "stress_asks": f"ask_stress = fair + {GAP_BASE_STRESS} + beta_true * max(0, p_model - fair), beta_true = clip(raw train-fold cell beta, 0, 0.5)",
            "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 zero-refit Dec-2026 NBA/NHL/POOLED (common features, forward matrix)",
            "gates": {
                "EDGE": "continuous haircut positive significant post-fee taker ROI (selected_n>=50, date+gid CI95>0, BH q<=0.05) AND significantly better than raw (paired date+gid ROI diff CI95>0, BH q<=0.05) in BOTH F1 and F2 for one group x calibrator x ask_mode",
                "DEPLOYABLE_FIX": "continuous haircut improves OOS Brier AND log-loss vs raw with estimate<0, CI95_hi<0, BH q<=0.05 for both date+gid clusters in BOTH F1 and F2",
            },
        },
        "folds": {k: {kk: vv for kk, vv in v.items() if kk not in ("te", "p", "codes", "W")}
                  for k, v in results.items()},
        "f3_forward_reduced": {k: {kk: vv for kk, vv in v.items() if kk not in ("te", "p", "codes", "W")}
                               for k, v in results3.items()},
        "metrics": metric_rows,
        "roi": roi_rows,
        "tests": tests,
        "multiplicity": mult,
        "gates": {
            "verdict": verdict,
            "EDGE": bool(edge_gate),
            "DEPLOYABLE_FIX": bool(deploy_gate),
            "NO_EDGE": bool(verdict == "NO EDGE"),
            "edge_cells": edge_cells,
            "deployable_fix_cells": deploy_cells,
            "raw_only_edge_cells": raw_edge_cells,
        },
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(payload), fh, indent=1)
    log(f"wrote {OUT_JSON}")
    write_markdown(payload)
    append_master(payload)
    log("DONE")


def write_markdown(payload):
    L = []
    g = payload["gates"]
    m = payload["multiplicity"]
    L.append("# FBQ-342 — Hierarchical Empirical-Bayes Shrinkage of Ask-Absorption Slope beta as a Continuous Adverse-Selection Haircut")
    L.append("")
    L.append(f"Generated: {payload['generated_utc']} | Seed: {SEED} | Bootstrap B={B}")
    L.append("")
    L.append("## Verdict")
    L.append(f"- **{g['verdict']}**")
    L.append(f"- EDGE gate: `{g['EDGE']}` (cells: {len(g['edge_cells'])}) | DEPLOYABLE FIX gate: `{g['DEPLOYABLE_FIX']}` (cells: {len(g['deployable_fix_cells'])})")
    L.append(f"- Raw-only (inherited FBQ-316 M2) edge cells: {len(g['raw_only_edge_cells'])}")
    L.append("")
    L.append("## Method")
    L.append("- Reproduced FBQ-316 M2 monotonic-constrained LightGBM residual over logit market fair (SEED+23), wrapped in Temperature and Beta calibrators (fit on last 15% of train dates).")
    L.append("- Train-fold cell ask-absorption slope: beta(c) = Cov(p_prior - fair, ask - fair) / Var(p_prior - fair), cells = sport|stat|side|line_band, n>=100, same definition as FBQ-315.")
    L.append("- Hierarchical Empirical-Bayes Normal-Normal partial pooling: grand mean -> sport -> stat -> line_band for beta_EB(c) and residual bias_EB(c); method-of-moments between-level variance.")
    L.append("- Continuous haircut: p_adj = p_model - lambda * beta_EB(c) * max(0, p_model - p_fair). Lambda tuned strictly on chronological validation split (last 15% of train dates) over {0, 0.25, 0.50, 0.75, 1.0}.")
    L.append("- Comparisons: raw p_model, FBQ-315 hard mask beta(c) <= 0.15, continuous haircut p_adj, on OOS Brier/log-loss and post-fee taker/maker ROI with historical asks and stress asks (fair + +2c + beta_true * edge).")
    L.append("- F1/F2 walk-forward with zero gid/date overlap; Nov 28-29 excluded; F3 Dec-2026 zero-refit sanity (NBA/NHL/POOLED, common features).")
    L.append("- Paired date- and gid-clustered 95% bootstrap CIs (B=1000) and full-family BH + Holm over all score and ROI tests.")
    L.append("")
    L.append("## Data & beta map verification")
    d = payload["data"]
    L.append(f"- Historical rows: {d['historical_rows_used']}; F3 forward rows: {d['forward_f3_rows']} ({d['forward_f3_sports']}).")
    for k, v in d["beta_map_verification_vs_FBQ315"].items():
        L.append(f"- {k}: n_cells={v.get('n_cells')}, spearman={fmt(v.get('spearman'), 4)}, max_abs_diff={fmt(v.get('max_abs_diff'), 6)}")
    L.append("")
    L.append("## Multiplicity")
    L.append(f"- Tests: {m['n_tests']} (ROI abs={m['n_roi_abs']}, ROI diff={m['n_roi_diff']}, score delta={m['n_score_delta']}); BH q<=0.05: {m['n_bh_le_005']}; Holm<=0.05: {m['n_holm_le_005']}; min BH q={fmt(m['min_bh_q'], 4)}; min Holm p={fmt(m['min_holm_p'], 4)}.")
    L.append("")

    # ROI comparison table keyed by group/fold/cal/ask/fee
    L.append("## OOS ROI comparison (taker primary; historical + stress asks)")
    L.append("| group | fold | cal | ask_mode | lambda | raw ROI (n) | mask ROI (n) | haircut ROI (n) | haircut-raw diff [95%CI] | haircut BH q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---|---:|")
    test_lookup = {}
    for r in payload["tests"]:
        if r["kind"] == "roi_abs":
            test_lookup[(r["group"], r["fold"], r["calibrator"], r["ask_mode"], r["fee_schedule"], r["strategy"], r["cluster"])] = r
        elif r["kind"] == "roi_diff":
            test_lookup[("diff", r["group"], r["fold"], r["calibrator"], r["ask_mode"], r["fee_schedule"], r["strategy"], r["cluster"])] = r
    for key in sorted(payload["folds"].keys()) + sorted(payload["f3_forward_reduced"].keys()):
        res = payload["folds"].get(key) or payload["f3_forward_reduced"].get(key)
        group, fold = res["group"], res["fold"]
        for cal in CALIBRATORS:
            for ask_mode in ASK_MODES:
                lam = res["lambda_sel"].get(cal)
                rr = test_lookup.get((group, fold, cal, ask_mode, "taker", "raw", "date"))
                rm = test_lookup.get((group, fold, cal, ask_mode, "taker", "hard_mask_beta_le_0.15", "date"))
                rh = test_lookup.get((group, fold, cal, ask_mode, "taker", "continuous_haircut", "date"))
                rd = test_lookup.get(("diff", group, fold, cal, ask_mode, "taker", "continuous_haircut", "date"))
                if rh is None:
                    continue
                L.append(f"| {group} | {fold} | {cal} | {ask_mode} | {fmt(lam,2)} | "
                         f"{pct(rr['estimate'] if rr else None)} ({rr['selected_n'] if rr else 0}) | "
                         f"{pct(rm['estimate'] if rm else None)} ({rm['selected_n'] if rm else 0}) | "
                         f"{pct(rh['estimate'])} ({rh['selected_n']}) | "
                         f"{pct(rd['estimate'] if rd else None)} [{pct(rd['ci95_lo'] if rd else None)}, {pct(rd['ci95_hi'] if rd else None)}] | "
                         f"{fmt(rd.get('bh_q') if rd else None,4)} |")
    L.append("")
    L.append("## OOS log-loss / Brier (all rows for raw and haircut; hard mask subset)")
    L.append("| group | fold | cal | ask_mode | raw Brier | haircut Brier | raw LL | haircut LL | haircut-raw LL [95% CI] | BH q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---|---:|")
    mlookup = {}
    for r in payload["metrics"]:
        mlookup[(r["group"], r["fold"], r["calibrator"], r["ask_mode"], r["strategy"])] = r
    slookup = {}
    for r in payload["tests"]:
        if r["kind"] == "score_delta":
            slookup[(r["group"], r["fold"], r["calibrator"], r["ask_mode"], r["metric"], r["cluster"])] = r
    for key in sorted(payload["folds"].keys()) + sorted(payload["f3_forward_reduced"].keys()):
        res = payload["folds"].get(key) or payload["f3_forward_reduced"].get(key)
        group, fold = res["group"], res["fold"]
        for cal in CALIBRATORS:
            for ask_mode in ASK_MODES:
                r1 = mlookup.get((group, fold, cal, ask_mode, "raw"))
                r3 = mlookup.get((group, fold, cal, ask_mode, "continuous_haircut"))
                sd = slookup.get((group, fold, cal, ask_mode, "log_loss", "date"))
                if r1 is None or r3 is None:
                    continue
                L.append(f"| {group} | {fold} | {cal} | {ask_mode} | {fmt(r1['brier'])} | {fmt(r3['brier'])} | "
                         f"{fmt(r1['log_loss'])} | {fmt(r3['log_loss'])} | "
                         f"{fmt(sd['estimate'] if sd else None)} [{fmt(sd['ci95_lo'] if sd else None)}, {fmt(sd['ci95_hi'] if sd else None)}] | "
                         f"{fmt(sd.get('bh_q') if sd else None,4)} |")
    L.append("")
    L.append("## Gates detail")
    if g["edge_cells"]:
        for c in g["edge_cells"]:
            L.append(f"- EDGE cell: {c['group']}/{c['calibrator']}/{c['ask_mode']}")
    else:
        L.append("- No EDGE cell: continuous haircut did not achieve significant positive post-fee taker ROI and significant improvement over raw in both F1 and F2 for any group x calibrator x ask_mode.")
    if g["deployable_fix_cells"]:
        for c in g["deployable_fix_cells"]:
            L.append(f"- DEPLOYABLE FIX cell: {c['group']}/{c['calibrator']}/{c['ask_mode']}")
    else:
        L.append("- No DEPLOYABLE FIX cell: continuous haircut did not significantly improve Brier and log-loss in both clusters and both F1/F2.")
    L.append("")
    L.append("## Limitations")
    L.append("- Historical asks are consensus/book proxies, not executable Kalshi quotes.")
    L.append("- Dec-2026 forward asks equal fair for ~99% of rows, so F3 stress uses simulated gap and beta_true from train-fold cells; F3 is a sanity check only, not an edge certification.")
    L.append("- beta_EB and bias_EB are estimated from prior-based cell edge (FBQ-315 definition), not from re-fit in-sample M2 predictions on train dates.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; no raw prediction dumps written; read-only derived parquet inputs only; no SQLite opened; no bets/APIs/secrets; no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")


def append_master(payload):
    g = payload["gates"]
    m = payload["multiplicity"]
    def find_roi_pair(group, cal, ask_mode):
        out = {}
        for fold in ["F1", "F2"]:
            r = next((x for x in payload["tests"] if x["kind"] == "roi_abs" and x["group"] == group and
                      x["fold"] == fold and x["calibrator"] == cal and x["ask_mode"] == ask_mode and
                      x["fee_schedule"] == "taker" and x["strategy"] == "continuous_haircut" and
                      x["cluster"] == "date"), None)
            out[fold] = r
        return out
    f1 = find_roi_pair("NBA", "temperature", "historical")
    f2 = find_roi_pair("NBA", "temperature", "stress")
    lines = []
    lines.append("## FBQ-342 — Hierarchical EB shrinkage of ask-absorption beta haircut (2026-12-23)")
    lines.append(f"1. **Verdict:** **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); continuous haircut p_adj = p_model - lambda*beta_EB(c)*max(0,p_model-fair) vs raw FBQ-316 M2 and hard mask beta<=0.15 on F1/F2 OOS plus F3 Dec-2026 sanity.")
    lines.append(f"2. **OOS taker ROI (NBA temperature, date-clustered):** F1 historical haircut {pct(f1['F1']['estimate'] if f1['F1'] else None)} (n={f1['F1']['selected_n'] if f1['F1'] else 0}), F2 stress haircut {pct(f2['F2']['estimate'] if f2['F2'] else None)} (n={f2['F2']['selected_n'] if f2['F2'] else 0}); paired haircut-minus-raw improvement is reported per group/fold/calibrator/ask_mode in JSON.")
    lines.append(f"3. **Mechanism:** train-fold cell beta maps reproduce FBQ-315 (F1 spearman={fmt(payload['data']['beta_map_verification_vs_FBQ315'].get('F1_train_vs_FBQ315', {}).get('spearman'), 4)}, F2={fmt(payload['data']['beta_map_verification_vs_FBQ315'].get('F2_train_vs_FBQ315', {}).get('spearman'), 4)}); hierarchical EB pools grand->sport->stat->line_band; lambda tuned strictly on chronological validation split.")
    lines.append(f"4. **Multiplicity / gates:** B=1000 date+gid clustered bootstrap; BH+Holm over {m['n_tests']} tests (BH q<=0.05={m['n_bh_le_005']}, min BH q={fmt(m['min_bh_q'],4)}, min Holm p={fmt(m['min_holm_p'],4)}); EDGE cells={len(g['edge_cells'])}, DEPLOYABLE FIX cells={len(g['deployable_fix_cells'])}.")
    lines.append("5. **Artifacts:** `fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.py`, `.json`, `.md`; no raw prediction dumps; read-only derived parquet inputs only; no SQLite opened; no bets/APIs/secrets; no git push.")
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS.md")


if __name__ == "__main__":
    main()
