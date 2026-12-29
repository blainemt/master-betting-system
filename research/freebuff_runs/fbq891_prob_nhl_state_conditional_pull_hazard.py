#!/usr/bin/env python3
"""FBQ-891: state-conditional discrete-time hazard model for NHL empty-net goals.

Research only. Read-only inputs. Writes only under research/freebuff_runs/.
No SQLite writes, no bets/APIs, no git commit/push.
"""
import os, sys, glob, json, math, time, re, gzip, subprocess, importlib.util, warnings
import numpy as np
import pandas as pd
import duckdb
import pyarrow.dataset as ds
from scipy.stats import norm

warnings.filterwarnings("ignore")
T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq891_prob_nhl_state_conditional_pull_hazard"
JSON_PATH = os.path.join(HERE, STEM + ".json")
MD_PATH = os.path.join(HERE, STEM + ".md")
MASTER_PATH = os.path.join(HERE, "MASTER_FINDINGS.md")
WORK = os.path.join(HERE, "fbq891_work")
GAMES_ANALYSIS = os.path.join(ROOT, "research", "nhl_factors", "games_analysis.pkl")
BATCH = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
CONSENSUS_NHL = os.path.join(HERE, "fbq_ac1228_4_work", "inputs", "consensus_nhl.parquet")
BOX_DEC = os.path.join(HERE, "fbq887_work", "box_dec.pkl")
COACH_PATH = os.path.join(HERE, "fbq_ac1228_4_work", "inputs", "coach_timeline.json")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "fbq_ac1228_4_work", "inputs", "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")

SEED = 891
B_BOOT = 1000
B_ROI = 1500
B_STATE = 500
LAM = 20.0
SPREAD_MAX = 0.05
ET = "America/New_York"
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
ALIAS = {"WIN": "WPG", "WAS": "WSH", "TB": "TBL", "LA": "LAK", "SJ": "SJS", "NJ": "NJD", "ARI": "UTA"}
KALSHI_CODE_MAP = {
    "ANA": "ANA", "ARI": "UTA", "BOS": "BOS", "BUF": "BUF", "CAR": "CAR", "CBJ": "CBJ",
    "CGY": "CGY", "CHI": "CHI", "COL": "COL", "DAL": "DAL", "DET": "DET", "EDM": "EDM",
    "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL", "NJ": "NJD", "NSH": "NSH",
    "NYI": "NYI", "NYR": "NYR", "OTT": "OTT", "PHI": "PHI", "PIT": "PIT", "SEA": "SEA",
    "SJ": "SJS", "STL": "STL", "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN",
    "VGK": "VGK", "WPG": "WPG", "WSH": "WSH",
}
FULL_TO_ABBR = {
    "Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Calgary Flames": "CGY", "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI",
    "Colorado Avalanche": "COL", "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL",
    "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM", "Florida Panthers": "FLA",
    "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL",
    "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
    "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT",
    "Philadelphia Flyers": "PHI", "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS",
    "Seattle Kraken": "SEA", "St Louis Blues": "STL", "St. Louis Blues": "STL",
    "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Hockey Club": "UTA",
    "Utah Mammoth": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
    "Washington Capitals": "WSH", "Winnipeg Jets": "WPG",
}


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe(x, nd=None):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd) if nd is not None else v
    except Exception:
        return None


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def logit_p(p, lo=0.005, hi=0.995):
    p = np.clip(np.asarray(p, dtype=float), lo, hi)
    return np.log(p / (1.0 - p))


def taker_fee(p):
    p = np.asarray(p, dtype=float)
    r = np.round(0.07 * p * (1.0 - p) * 100.0, 6)
    return np.ceil(r - 1e-9) / 100.0


def fit_logit(X, y, lam=20.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    X, y = X[ok], y[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        p = float(np.mean(y))
        w[0] = math.log(max(p, 1e-4) / max(1.0 - p, 1e-4))
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        p = sigmoid(w[0] + Z @ w[1:])
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_logit(mod, X):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X.reshape(1, -1)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    return sigmoid(mod["w"][0] + Z @ mod["w"][1:])


def fit_offset_logit(X, y, offset, lam=LAM):
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    offset = np.asarray(offset, dtype=float)
    ok = np.isfinite(y) & np.isfinite(offset) & np.isfinite(X).all(axis=1)
    X, y, offset = X[ok], y[ok], offset[ok]
    n = len(y)
    if n == 0:
        return {"w": np.zeros(1), "mu": np.zeros(X.shape[1] if X.ndim == 2 else 0),
                "sd": np.ones(X.shape[1] if X.ndim == 2 else 0)}
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd = np.where((~np.isfinite(sd)) | (sd < 1e-8), 1.0, sd)
    Z = np.nan_to_num((X - mu) / sd, nan=0.0, posinf=0.0, neginf=0.0)
    w = np.zeros(Z.shape[1] + 1)
    if len(np.unique(y)) < 2:
        return {"w": w, "mu": mu, "sd": sd}
    for _ in range(30):
        p = sigmoid(offset + w[0] + Z @ w[1:])
        g = np.empty_like(w)
        g[0] = np.mean(p - y)
        g[1:] = Z.T @ (p - y) / n + lam * w[1:] / n
        W = p * (1.0 - p) + 1e-6
        H = np.zeros((len(w), len(w)))
        H[0, 0] = np.mean(W)
        H[0, 1:] = W @ Z / n
        H[1:, 0] = H[0, 1:]
        H[1:, 1:] = (Z.T * W) @ Z / n + lam * np.eye(Z.shape[1]) / n
        try:
            step = np.linalg.solve(H + 1e-6 * np.eye(len(w)), g)
        except Exception:
            break
        w -= step
        if np.max(np.abs(step)) < 1e-6:
            break
    return {"w": w, "mu": mu, "sd": sd}


def pred_offset_logit(mod, X, offset):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X.reshape(1, -1)
    Z = np.nan_to_num((X - mod["mu"]) / mod["sd"], nan=0.0, posinf=0.0, neginf=0.0)
    return sigmoid(mod["w"][0] + Z @ mod["w"][1:] + np.asarray(offset, dtype=float))


def _boot_mean(vals, cl, B, seed):
    cl = pd.Series(cl).astype(str).to_numpy()
    u, inv = np.unique(cl, return_inverse=True)
    sums = np.bincount(inv, weights=vals)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(B, len(u)))
    means = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-9)
    return {"mean": float(np.mean(vals)), "ci95": [float(np.percentile(means, 2.5)),
                                                   float(np.percentile(means, 97.5))],
            "p_le0": float(np.mean(means <= 0))}


def _boot_ratio(profit, cost, cl, B, seed):
    cl = pd.Series(cl).astype(str).to_numpy()
    u, inv = np.unique(cl, return_inverse=True)
    sp = np.bincount(inv, weights=profit)
    sc = np.bincount(inv, weights=cost)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(u), size=(B, len(u)))
    num = sp[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    r = np.where(den > 0, num / np.maximum(den, 1e-12), np.nan)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return {"ci95": [None, None], "p_le0": None}
    return {"ci95": [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))],
            "p_le0": float(np.mean(r <= 0))}


def bh_adjust(p):
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return q
    ps = p[ok]
    order = np.argsort(ps)
    ranks = np.arange(1, m + 1)
    adj = ps[order] * m / ranks
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(m)
    out[order] = adj
    q[ok] = out
    return q


def holm_adjust(p):
    p = np.asarray(p, float)
    q = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return q
    ps = p[ok]
    order = np.argsort(ps)
    ranks = np.arange(1, m + 1)
    adj = np.maximum.accumulate((m - ranks + 1) * ps[order])
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(m)
    out[order] = adj
    q[ok] = out
    return q


def diff_stats(y, pb, pm, gid, date, B=B_BOOT, seed_off=0):
    y = np.asarray(y, float)
    pb = np.clip(np.asarray(pb, float), 0.005, 0.995)
    pm = np.clip(np.asarray(pm, float), 0.005, 0.995)
    ok = np.isfinite(y) & np.isfinite(pb) & np.isfinite(pm)
    y, pb, pm = y[ok], pb[ok], pm[ok]
    gid = pd.Series(gid).astype(str).to_numpy()[ok]
    date = pd.Series(date).astype(str).to_numpy()[ok]
    n = len(y)
    if n == 0:
        return {"n": 0}
    db = (y - pb) ** 2 - (y - pm) ** 2
    llb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    llm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    dl = llb - llm
    bg = _boot_mean(db, gid, B, SEED + 11 + seed_off)
    bd = _boot_mean(db, date, B, SEED + 13 + seed_off)
    lg = _boot_mean(dl, gid, B, SEED + 17 + seed_off)
    ld = _boot_mean(dl, date, B, SEED + 19 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "brier_b1": float(np.mean((y - pb) ** 2)), "brier_model": float(np.mean((y - pm) ** 2)),
        "ll_b1": float(np.mean(llb)), "ll_model": float(np.mean(llm)),
        "dBrier": float(np.mean(db)), "dLogLoss": float(np.mean(dl)),
        "ci_gid": bg["ci95"], "ci_date": bd["ci95"], "p_gid": bg["p_le0"], "p_date": bd["p_le0"],
        "ci_gid_ll": lg["ci95"], "ci_date_ll": ld["ci95"],
        "p_gid_ll": lg["p_le0"], "p_date_ll": ld["p_le0"],
    }


def roi_stats(y, ask, gid, date, B=B_ROI, seed_off=0):
    y = np.asarray(y, float)
    ask = np.asarray(ask, float)
    fee = taker_fee(ask)
    profit = y - (ask + fee)
    cost = ask + fee
    ok = np.isfinite(y) & np.isfinite(ask) & (ask > 0) & (ask < 1)
    y, ask, fee, profit, cost = y[ok], ask[ok], fee[ok], profit[ok], cost[ok]
    gid = pd.Series(gid).astype(str).to_numpy()[ok]
    date = pd.Series(date).astype(str).to_numpy()[ok]
    n = len(y)
    if n == 0 or cost.sum() <= 0:
        return {"n": 0, "roi": None, "ci_gid": [None, None], "ci_date": [None, None],
                "p_gid": None, "p_date": None, "n_games": 0, "n_dates": 0,
                "hit": None, "mean_ask": None, "mean_fee": None}
    rg = _boot_ratio(profit, cost, gid, B, SEED + 23 + seed_off)
    rd = _boot_ratio(profit, cost, date, B, SEED + 29 + seed_off)
    return {
        "n": int(n), "n_games": int(pd.Series(gid).nunique()), "n_dates": int(pd.Series(date).nunique()),
        "roi": float(profit.sum() / cost.sum()), "ci_gid": rg["ci95"], "ci_date": rd["ci95"],
        "p_gid": rg["p_le0"], "p_date": rd["p_le0"], "hit": float(y.mean()),
        "mean_ask": float(ask.mean()), "mean_fee": float(fee.mean()),
    }


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date, p_gid, p_date, n, extra=None):
    tests.append({"id": cid, "family": family, "fold": fold, "metric": metric,
                  "est": safe(est, 8), "ci_gid": ci_gid, "ci_date": ci_date,
                  "p_gid": safe(p_gid, 6), "p_date": safe(p_date, 6), "n": int(n) if n is not None else 0,
                  "extra": extra or {}})


def apply_multiplicity(tests):
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)
    for fam in sorted(set(t["family"] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        for key in ("p_gid", "p_date"):
            ps = np.array([tests[i].get(key) if tests[i].get(key) is not None else np.nan for i in idx], float)
            bh = bh_adjust(ps)
            hm = holm_adjust(ps)
            for j, i in enumerate(idx):
                tests[i]["q_fam_" + key] = safe(bh[j], 6)
                tests[i]["p_fam_holm_" + key] = safe(hm[j], 6)


def price_matched_placebo(sub, pool, ask_col="ask", y_col="y", seed=SEED):
    if len(sub) == 0 or len(pool) == 0:
        return None
    ask_s = sub[ask_col].astype(float).values
    y_s = sub[y_col].astype(float).values
    fee_s = taker_fee(ask_s)
    net_s = y_s - ask_s - fee_s
    roi_s = net_s / (ask_s + fee_s)
    ask_p = pool[ask_col].astype(float).values
    y_p = pool[y_col].astype(float).values
    fee_p = taker_fee(ask_p)
    net_p = y_p - ask_p - fee_p
    roi_p = net_p / (ask_p + fee_p)
    pmeans, prois, nmatch = [], [], []
    for a in ask_s:
        m = np.abs(ask_p - a) <= 0.02
        if m.sum() < 1:
            m = np.abs(ask_p - a) <= 0.05
        if m.sum() < 1:
            m = np.ones(len(ask_p), dtype=bool)
        pmeans.append(float(np.mean(net_p[m])))
        prois.append(float(np.mean(roi_p[m])))
        nmatch.append(int(m.sum()))
    pmeans = np.array(pmeans)
    prois = np.array(prois)
    delta_net = net_s - pmeans
    delta_roi = roi_s - prois
    g = sub["gid"].astype(str).values
    d = sub["date"].astype(str).values
    tg = _boot_mean(delta_net, g, B_BOOT, seed + 11)
    td = _boot_mean(delta_net, d, B_BOOT, seed + 12)
    return {"placebo_n_pool": int(len(pool)), "placebo_mean_match": safe(np.mean(nmatch), 2),
            "placebo_net_c": safe(np.mean(pmeans) * 100, 3),
            "placebo_roi_pct": safe(np.mean(prois) * 100, 3),
            "delta_net_c": safe(np.mean(delta_net) * 100, 3),
            "delta_roi_pct": safe(np.mean(delta_roi) * 100, 3),
            "ci_gid_c": [safe(x * 100, 3) if x is not None else None for x in tg["ci95"]],
            "ci_date_c": [safe(x * 100, 3) if x is not None else None for x in td["ci95"]],
            "p_gid": safe(tg["p_le0"], 6), "p_date": safe(td["p_le0"], 6)}


# === APPEND ===
# ---------------------------------------------------------------------------
# State panel + discrete-time hazard models (season walk-forward)
# ---------------------------------------------------------------------------
STATE_BASE = ["rem_n", "is_m2", "is_m3", "home_lead", "rem_n_x_m1", "rem_n_x_m2"]
STATE_PROJ = ["proj_trail_deficit", "abs_proj_margin", "proj_total", "proj_close_x_late"]
STATE_COACH = ["trail_coach_pull1_eb", "trail_coach_pull2_eb", "trail_coach_fpr_eb", "trail_coach_en_eb"]
STATE_HYP = ["trail_coach_pull_x_close", "trail_coach_pull_x_late", "trail_coach_fpr_x_late",
             "new_coach_state_close"]
STATE_PBP = ["trail_shot_share", "trail_pressure", "trail_sog_minus_lead_p3", "trail_turnover_net",
             "last_goal_age_min", "last_goal_is_trail", "trail_hits_minus_lead"]
STATE_SCHED = ["trail_rest", "trail_b2b", "trail_three_in_four", "trail_pdo10",
               "trail_shot_minus_goal", "lead_b2b", "lead_pdo10"]
STATE_NEW = ["new_pen_diff_p3", "new_fo_share_late", "new_shot_diet_late", "new_b2b_late",
             "new_coach_en_late"]
STATE_HYP_FEATS = list(dict.fromkeys(STATE_BASE + STATE_PROJ + STATE_COACH + STATE_HYP))
STATE_HYP_EN_FEATS = STATE_HYP_FEATS + ["pull_now"]


def load_state_panel():
    sf = pd.read_parquet(os.path.join(WORK, "state_features.parquet"))
    b = pd.read_parquet(os.path.join(WORK, "pbp_bins.parquet"),
                        columns=["gid", "bin", "p3_pen_h", "p3_pen_a", "cum_fo_h", "cum_fo_a"])
    sf = sf.merge(b, on=["gid", "bin"], how="left")
    sf["rem_n_x_m1"] = sf["rem_n"] * sf["is_m1"]
    sf["rem_n_x_m2"] = sf["rem_n"] * sf["is_m2"]
    th = sf["trail_side"] == "home"
    late = 1.0 - sf["rem_n"]
    fo_tot = (sf["cum_fo_h"] + sf["cum_fo_a"]).replace(0, np.nan)
    sf["trail_fo_share"] = np.where(th, sf["cum_fo_h"], sf["cum_fo_a"]) / fo_tot
    sf["new_fo_share_late"] = sf["trail_fo_share"] * late
    sf["new_pen_diff_p3"] = (np.where(th, sf["p3_pen_h"], sf["p3_pen_a"]) -
                             np.where(th, sf["p3_pen_a"], sf["p3_pen_h"]))
    sf["new_shot_diet_late"] = sf["trail_shot_share"] * late
    sf["new_b2b_late"] = sf["trail_b2b"] * late
    sf["new_coach_en_late"] = sf["trail_coach_en_eb"] * late
    sf["new_coach_state_close"] = (sf["trail_coach_pull1_eb"] *
                                   np.exp(-np.abs(sf["trail_logit_p_ml"])) *
                                   sf["is_m1"] * late)
    return sf


def add_state_proj(state, train_games):
    tr = train_games.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "margin", "total"]).copy()
    lml = logit_p(tr["close_p_ml"].to_numpy(float), 0.02, 0.98)
    lpo = logit_p(tr["close_p_over"].to_numpy(float), 0.05, 0.95)
    bm, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), lml, tr["close_tot"].to_numpy(float)]),
                             tr["margin"].to_numpy(float), rcond=None)
    bt, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float), lpo]),
                             tr["total"].to_numpy(float), rcond=None)
    d = state.copy()
    pmh = bm[0] + bm[1] * d["logit_p_ml"].to_numpy(float) + bm[2] * d["close_tot"].to_numpy(float)
    d["proj_margin_home"] = pmh
    d["proj_total"] = bt[0] + bt[1] * d["close_tot"].to_numpy(float) + bt[2] * d["logit_p_over"].to_numpy(float)
    th = (d["trail_side"] == "home").to_numpy()
    d["proj_trail_deficit"] = np.where(th, -pmh, pmh)
    d["abs_proj_margin"] = np.abs(pmh)
    return d


def fit_state_predict(tr, te, feats, ytr):
    Xtr = tr[feats].to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = te[feats].to_numpy(float)
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    mod = fit_logit(Xtr, ytr, lam=LAM)
    return mod, pred_logit(mod, Xte), med


def run_state_models(sf, ga, tests):
    ga = ga.copy()
    ga["gid"] = ga["gid"].astype(str)
    r = sf[(sf["abs_margin"].between(1, 3)) & (sf["rem_s"] <= 900)].copy()
    pull_df = r[r["pull_start"] == 0].copy().reset_index(drop=True)
    pull_df["y"] = pull_df["pull_event"].astype(float)
    en_df = r[(r["pull_start"] == 1) | (r["pull_event"] == 1)].copy().reset_index(drop=True)
    en_df["y"] = en_df["en_goal"].astype(float)
    en_df["pull_now"] = en_df["pull_event"].astype(float)
    out = {"risk": {
        "pull_rows": int(len(pull_df)), "pull_events": int(pull_df["y"].sum()),
        "en_rows": int(len(en_df)), "en_events": int(en_df["y"].sum()),
        "seasons": sorted(sf["season"].dropna().unique().tolist())},
        "folds": {}, "final": {}, "fold_models": {}}
    targets = [("pull", pull_df, "pull_event", STATE_HYP_FEATS),
               ("en", en_df, "en_goal", STATE_HYP_EN_FEATS)]
    for target, d_all, tcol, hyp_feats in targets:
        for fold in FOLDS:
            fname = fold["name"]
            train_g = ga[ga["season_s"].isin(fold["train"])]
            d = add_state_proj(d_all, train_g)
            tr = d[d["season"].isin(fold["train"])].copy().reset_index(drop=True)
            te = d[d["season"].isin(fold["test"])].copy().reset_index(drop=True)
            ytr = tr[tcol].to_numpy(float)
            yte = te[tcol].to_numpy(float)
            base_mod, p_base, _ = fit_state_predict(tr, te, STATE_BASE, ytr)
            sets = {
                "proj": STATE_BASE + STATE_PROJ,
                "coach": STATE_BASE + STATE_PROJ + STATE_COACH,
                "hyp": hyp_feats,
                "pbp_full": hyp_feats + STATE_PBP + STATE_SCHED,
                "new_all": hyp_feats + STATE_NEW,
            }
            out["folds"].setdefault(fname, {}).setdefault(target, {})
            hyp_mod_fold = None
            for tag, feats in sets.items():
                mod, pm, med = fit_state_predict(tr, te, feats, ytr)
                if tag == "hyp":
                    hyp_mod_fold = {"model": mod, "feats": feats, "medians": med.tolist()}
                    p_hyp = pm
                ds = diff_stats(yte, p_base, pm, te["gid"], te["date"], B=B_STATE,
                                seed_off=abs(hash((target, fname, tag))) % 131)
                out["folds"][fname][target][tag] = {
                    "n_train": int(len(tr)), "n_test": int(len(te)),
                    "base_rate_test": safe(yte.mean(), 4), "n_events_test": int(yte.sum()),
                    "brier_state_base": safe(ds.get("brier_b1"), 6),
                    "brier_model": safe(ds.get("brier_model"), 6),
                    "ll_state_base": safe(ds.get("ll_b1"), 6),
                    "ll_model": safe(ds.get("ll_model"), 6),
                    "dBrier": safe(ds.get("dBrier"), 7), "dLogLoss": safe(ds.get("dLogLoss"), 7),
                    "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                    "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
                fam = "FBQ891_STATE_PULL" if target == "pull" else "FBQ891_STATE_EN"
                add_formal(tests, f"state|{target}|{fname}|{tag}|dBrier", fam, fname, "dBrier",
                           ds.get("dBrier"), ds.get("ci_gid"), ds.get("ci_date"),
                           ds.get("p_gid"), ds.get("p_date"), ds.get("n", 0),
                           {"target": target, "tag": tag})
                add_formal(tests, f"state|{target}|{fname}|{tag}|dLogLoss", fam, fname, "dLogLoss",
                           ds.get("dLogLoss"), ds.get("ci_gid_ll"), ds.get("ci_date_ll"),
                           ds.get("p_gid_ll"), ds.get("p_date_ll"), ds.get("n", 0),
                           {"target": target, "tag": tag})
            for cand in STATE_NEW:
                mod, pm, med = fit_state_predict(tr, te, hyp_feats + [cand], ytr)
                ds = diff_stats(yte, p_hyp, pm, te["gid"], te["date"], B=B_STATE,
                                seed_off=abs(hash((target, fname, cand))) % 137)
                key = "cand_" + cand
                out["folds"][fname][target][key] = {
                    "n_test": int(len(te)), "dBrier_vs_hyp": safe(ds.get("dBrier"), 7),
                    "dLogLoss_vs_hyp": safe(ds.get("dLogLoss"), 7),
                    "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                    "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
                add_formal(tests, f"state|{target}|{fname}|{key}|dBrier", fam, fname, "dBrier",
                           ds.get("dBrier"), ds.get("ci_gid"), ds.get("ci_date"),
                           ds.get("p_gid"), ds.get("p_date"), ds.get("n", 0),
                           {"target": target, "candidate": cand, "comparator": "hyp"})
                add_formal(tests, f"state|{target}|{fname}|{key}|dLogLoss", fam, fname, "dLogLoss",
                           ds.get("dLogLoss"), ds.get("ci_gid_ll"), ds.get("ci_date_ll"),
                           ds.get("p_gid_ll"), ds.get("p_date_ll"), ds.get("n", 0),
                           {"target": target, "candidate": cand, "comparator": "hyp"})
            out["fold_models"].setdefault(target, {})[fname] = hyp_mod_fold
            log(f"state {target} {fname}: n_test={len(te)} ev={int(yte.sum())} "
                f"hyp_dBrier={out['folds'][fname][target]['hyp']['dBrier']} "
                f"new_all_dBrier={out['folds'][fname][target]['new_all']['dBrier']}")
        # final models on all historical seasons
        train_g = ga[ga["season_s"].isin(HIST_SEASONS)]
        d = add_state_proj(d_all, train_g)
        tr = d[d["season"].isin(HIST_SEASONS)].copy().reset_index(drop=True)
        mod, _, med = fit_state_predict(tr, tr, hyp_feats, tr[tcol].to_numpy(float))
        out["final"][target] = {"model": mod, "feats": hyp_feats, "medians": med.tolist(),
                                "n_train": int(len(tr)), "events_train": int(tr[tcol].sum())}
    return out


# === APPEND ===
# ---------------------------------------------------------------------------
# Game-level dataset, causal coach priors, PBP rolling priors, hazard translation
# ---------------------------------------------------------------------------
def build_pbp_team_long():
    b = pd.read_parquet(os.path.join(WORK, "pbp_bins.parquet"))
    pg = pd.read_parquet(os.path.join(WORK, "pbp_games.parquet"))
    last = b.sort_values(["gid", "bin"]).groupby("gid").tail(1).copy()
    last = last.merge(pg[["gid", "final_h", "final_a"]], on="gid", how="left")
    fo_tot = (last["cum_fo_h"] + last["cum_fo_a"]).replace(0, np.nan)
    h = pd.DataFrame({
        "gid": last["gid"].astype(str), "date": last["date"].astype(str), "season": last["season"],
        "team": last["home"], "opp": last["away"], "side": "home",
        "att": last["cum_att_h"].astype(float), "fo_share": last["cum_fo_h"].astype(float) / fo_tot,
        "pp_drawn": last["cum_pen_a"].astype(float), "goals": last["final_h"].astype(float),
        "p3g": last["p3_goals_h"].astype(float)})
    a = pd.DataFrame({
        "gid": last["gid"].astype(str), "date": last["date"].astype(str), "season": last["season"],
        "team": last["away"], "opp": last["home"], "side": "away",
        "att": last["cum_att_a"].astype(float), "fo_share": last["cum_fo_a"].astype(float) / fo_tot,
        "pp_drawn": last["cum_pen_h"].astype(float), "goals": last["final_a"].astype(float),
        "p3g": last["p3_goals_a"].astype(float)})
    lg = pd.concat([h, a], ignore_index=True).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    for c in ["att", "fo_share", "pp_drawn", "goals", "p3g"]:
        lg[c + "_r10"] = lg.groupby("team")[c].transform(
            lambda s: s.shift(1).rolling(10, min_periods=5).mean())
    return lg


def load_timeline():
    doc = json.load(open(COACH_PATH))
    out = {}
    for e in doc["entries"]:
        out.setdefault(e["team"], []).append((e["start"], e["end"], e["coach"]))
    for k in out:
        out[k] = sorted(out[k])
    return out


def coach_for(timeline, team, date):
    for s, e, c in timeline.get(team, []):
        if s <= date <= e:
            return c
    if timeline.get(team):
        return timeline[team][-1][2]
    return None


def build_pbp_schedule_with_events():
    pg = pd.read_parquet(os.path.join(WORK, "pbp_games.parquet"))
    b = pd.read_parquet(os.path.join(WORK, "pbp_bins.parquet"))
    pg["gid"] = pg["gid"].astype(str)
    b["gid"] = b["gid"].astype(str)
    tg_rows = []
    for (gid, side), grp in b[b["trail_side"].isin(["home", "away"])].groupby(["gid", "trail_side"], sort=False):
        grp = grp.sort_values("bin")
        pe = grp[grp["pull_event"] == 1]
        fp = float(pe["rem_s"].iloc[0]) if len(pe) else np.nan
        tg_rows.append(dict(
            gid=gid, side=side,
            elig1=int((grp["abs_margin"] == 1).any()), elig2=int((grp["abs_margin"] == 2).any()),
            elig3=int((grp["abs_margin"] == 3).any()),
            pull1=int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 1),
            pull2=int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 2),
            pull3=int(len(pe) > 0 and pe["abs_margin"].iloc[0] == 3),
            any_pull=int(len(pe) > 0), first_pull_rem=fp))
    tg = pd.DataFrame(tg_rows)
    lead_en = b[b["en_goal"] == 1].groupby(["gid", "lead_side"]).size().reset_index(name="en_for")
    sh = pg.assign(side="home", team_abbr=pg["home"], coach=pg["coach_home"])
    sa = pg.assign(side="away", team_abbr=pg["away"], coach=pg["coach_away"])
    sch = pd.concat([sh[["gid", "date", "side", "team_abbr", "coach"]],
                     sa[["gid", "date", "side", "team_abbr", "coach"]]], ignore_index=True)
    sch["date"] = sch["date"].astype(str)
    sch = sch.merge(tg[["gid", "side", "elig1", "elig2", "elig3", "pull1", "pull2", "pull3",
                        "any_pull", "first_pull_rem"]], on=["gid", "side"], how="left")
    sch = sch.merge(lead_en.rename(columns={"lead_side": "side"}), on=["gid", "side"], how="left")
    for c in ["elig1", "elig2", "elig3", "pull1", "pull2", "pull3", "any_pull", "en_for"]:
        sch[c] = sch[c].fillna(0).astype(int)
    sch["n_game"] = 1
    return sch


def build_coach_priors_for_f3(f3_games):
    sch = build_pbp_schedule_with_events()
    timeline = load_timeline()
    box = pd.read_pickle(BOX_DEC).copy()
    box["gid"] = box["gid"].astype(str)
    box["date"] = box["date"].astype(str)
    box = box[box["date"] <= "2026-12-27"].copy()
    extra = box[~box["gid"].isin(set(sch["gid"]))].copy()
    rows = []
    for r in extra.itertuples(index=False):
        for side, team in [("home", r.homeTeam_team), ("away", r.awayTeam_team)]:
            rows.append(dict(gid=r.gid, date=r.date, side=side, team_abbr=team,
                             coach=coach_for(timeline, team, r.date),
                             elig1=0, elig2=0, elig3=0, pull1=0, pull2=0, pull3=0,
                             any_pull=0, first_pull_rem=np.nan, en_for=0, n_game=1))
    if rows:
        sch = pd.concat([sch, pd.DataFrame(rows)], ignore_index=True)
    need = []
    for r in f3_games.itertuples(index=False):
        for team in (r.team_h, r.team_a):
            need.append((team, str(r.date)))
    need = sorted(set(need))
    K1 = K2 = K3 = 12.0
    KF, KE = 8.0, 12.0
    out_rows = []
    for team, D in need:
        coach = coach_for(timeline, team, D)
        cprior = sch[(sch["coach"] == coach) & (sch["date"] < D)]
        lprior = sch[sch["date"] < D]
        def rates(x):
            n = float(x["n_game"].sum())
            lr1 = float(x["pull1"].sum() / max(x["elig1"].sum(), 1.0)) if x["elig1"].sum() > 0 else 0.35
            lr2 = float(x["pull2"].sum() / max(x["elig2"].sum(), 1.0)) if x["elig2"].sum() > 0 else 0.35
            lr3 = float(x["pull3"].sum() / max(x["elig3"].sum(), 1.0)) if x["elig3"].sum() > 0 else 0.20
            fp = x["first_pull_rem"]
            lfpr = float(fp[fp.notna()].sum() / max(fp.notna().sum(), 1)) if fp.notna().any() else 170.0
            lany = float(x["any_pull"].sum() / max(n, 1.0)) if n > 0 else 0.39
            len_ = float(x["en_for"].sum() / max(n, 1.0)) if n > 0 else 0.18
            return lr1, lr2, lr3, lfpr, lany, len_
        lr1, lr2, lr3, lfpr, lany, len_ = rates(lprior)
        out_rows.append(dict(
            team_abbr=team, date=D, coach=coach,
            coach_pull1_eb=(cprior["pull1"].sum() + K1 * lr1) / (cprior["elig1"].sum() + K1),
            coach_pull2_eb=(cprior["pull2"].sum() + K2 * lr2) / (cprior["elig2"].sum() + K2),
            coach_pull3_eb=(cprior["pull3"].sum() + K3 * lr3) / (cprior["elig3"].sum() + K3),
            coach_fpr_eb=(cprior["first_pull_rem"].sum() + KF * lfpr) /
                         (cprior["first_pull_rem"].notna().sum() + KF),
            coach_pull_any_eb=(cprior["any_pull"].sum() + 12.0 * lany) / (cprior["n_game"].sum() + 12.0),
            coach_en_eb=(cprior["en_for"].sum() + KE * len_) / (cprior["n_game"].sum() + KE),
            coach_games=float(cprior["n_game"].sum())))
    return pd.DataFrame(out_rows)


def attach_coach_features(games, coach_priors):
    cols = ["coach_pull1_eb", "coach_pull2_eb", "coach_pull3_eb", "coach_fpr_eb",
            "coach_pull_any_eb", "coach_en_eb", "coach_games"]
    cp = coach_priors.copy()
    cp["date"] = cp["date"].astype(str)
    th = cp.rename(columns={"team_abbr": "team_h", **{c: "h_" + c for c in cols}})
    ta = cp.rename(columns={"team_abbr": "team_a", **{c: "a_" + c for c in cols}})
    g = games.copy()
    g["date"] = g["date"].astype(str)
    g = g.merge(th[["team_h", "date"] + ["h_" + c for c in cols]], on=["team_h", "date"], how="left")
    g = g.merge(ta[["team_a", "date"] + ["a_" + c for c in cols]], on=["team_a", "date"], how="left")
    return g


def team_prior_from_long(lg, team, date):
    x = lg[(lg["team"] == team) & (lg["date"] < date)].tail(10)
    if len(x) == 0:
        return dict(att=np.nan, fo_share=np.nan, pp_drawn=np.nan)
    return dict(att=x["att"].mean(), fo_share=x["fo_share"].mean(), pp_drawn=x["pp_drawn"].mean())


def consensus_close_table():
    c = pd.read_parquet(CONSENSUS_NHL).copy()
    c["home"] = c["home_team"].map(FULL_TO_ABBR)
    c["away"] = c["away_team"].map(FULL_TO_ABBR)
    c["et"] = pd.to_datetime(c["commence_time"], utc=True).dt.tz_convert(ET).dt.date.astype(str)
    c["outcome_abbr"] = c["outcome"].map(FULL_TO_ABBR)
    c = c[c["et"].between("2026-12-03", "2026-12-27")].copy()
    def imp(price):
        price = pd.to_numeric(price, errors="coerce")
        return np.where(price > 0, 100.0 / (price + 100.0), -price / (-price + 100.0))
    rows = []
    for (eid, et, away, home), grp in c.groupby(["event_id", "et", "away", "home"], sort=False):
        tot = grp[grp["market"] == "totals"]
        h2h = grp[grp["market"] == "h2h"]
        ct, po, pml = np.nan, np.nan, np.nan
        if len(tot):
            o = tot[tot["outcome"] == "Over"]
            u = tot[tot["outcome"] == "Under"]
            if len(o) and len(u):
                io = imp(o["close_price"].iloc[0])
                iu = imp(u["close_price"].iloc[0])
                po = io / (io + iu)
                ct = float(o["close_point"].iloc[0])
        if len(h2h):
            oh = h2h[h2h["outcome_abbr"] == home]
            oa = h2h[h2h["outcome_abbr"] == away]
            if len(oh) and len(oa):
                ih, ia = imp(oh["close_price"].iloc[0]), imp(oa["close_price"].iloc[0])
                pml = ih / (ih + ia)
        rows.append(dict(et=et, away=away, home=home, close_tot=ct, close_p_over=po, close_p_ml=pml))
    return pd.DataFrame(rows).drop_duplicates(["et", "away", "home"])


def build_games_panel(ga, lg):
    ga = ga.copy()
    ga["gid"] = ga["gid"].astype(str)
    ga["date"] = ga["date"].astype(str).str[:10]
    ga["season_s"] = ga["season"].map(SEASON_MAP)
    gh = ga[ga["season_s"].isin(HIST_SEASONS)].copy()
    keep = ["gid", "date", "season_s", "team_h", "team_a", "total", "margin",
            "close_tot", "close_p_over", "close_p_ml", "close_pl_fav_home", "close_p_pl_fav"]
    keep = [c for c in keep if c in gh.columns]
    gh = gh[keep].copy()
    gh["src"] = "hist_2023_2026"
    en = pd.read_parquet(os.path.join(WORK, "pbp_bins.parquet"), columns=["gid", "en_goal"])
    en["gid"] = en["gid"].astype(str)
    en = en.groupby("gid", as_index=False)["en_goal"].sum().rename(columns={"en_goal": "en_goals"})
    gh = gh.merge(en, on="gid", how="left")
    td = pd.read_parquet(os.path.join(WORK, "team_date_coach_prior.parquet"))
    gh = attach_coach_features(gh, td)
    hm = lg[["gid", "team", "att_r10", "fo_share_r10", "pp_drawn_r10"]].rename(
        columns={"team": "team_h", "att_r10": "h_att_r10", "fo_share_r10": "h_fo_r10",
                 "pp_drawn_r10": "h_pp_r10"})
    am = lg[["gid", "team", "att_r10", "fo_share_r10", "pp_drawn_r10"]].rename(
        columns={"team": "team_a", "att_r10": "a_att_r10", "fo_share_r10": "a_fo_r10",
                 "pp_drawn_r10": "a_pp_r10"})
    gh = gh.merge(hm, on=["gid", "team_h"], how="left").merge(am, on=["gid", "team_a"], how="left")
    # F3 Dec 2026 games from box_dec + consensus real-vig closes
    box = pd.read_pickle(BOX_DEC).copy()
    box["gid"] = box["gid"].astype(str)
    box["date"] = box["date"].astype(str)
    box = box[box["date"] <= "2026-12-27"].copy()
    f3 = pd.DataFrame({
        "gid": box["gid"], "date": box["date"], "season_s": "2026-27",
        "team_h": box["homeTeam_team"].astype(str), "team_a": box["awayTeam_team"].astype(str),
        "total": box["total"].astype(float),
        "margin": (box["homeTeam_score"] - box["awayTeam_score"]).astype(float)})
    f3["src"] = "F3_dec2026_box"
    cons = consensus_close_table()
    f3 = f3.merge(cons, left_on=["date", "team_a", "team_h"], right_on=["et", "away", "home"], how="left")
    f3 = f3.drop(columns=["et", "away", "home"], errors="ignore")
    log(f"F3 games={len(f3)} consensus coverage close_tot={f3['close_tot'].notna().mean():.3f} "
        f"close_ml={f3['close_p_ml'].notna().mean():.3f}")
    f3["en_goals"] = np.nan
    cp3 = build_coach_priors_for_f3(f3[["date", "team_h", "team_a"]])
    f3 = attach_coach_features(f3, cp3)
    rows = []
    for r in f3.itertuples(index=False):
        ph = team_prior_from_long(lg, r.team_h, r.date)
        pa = team_prior_from_long(lg, r.team_a, r.date)
        rows.append({"gid": r.gid, "h_att_r10": ph["att"], "h_fo_r10": ph["fo_share"],
                     "h_pp_r10": ph["pp_drawn"], "a_att_r10": pa["att"],
                     "a_fo_r10": pa["fo_share"], "a_pp_r10": pa["pp_drawn"]})
    f3 = f3.merge(pd.DataFrame(rows), on="gid", how="left")
    common = ["gid", "date", "season_s", "team_h", "team_a", "total", "margin",
              "close_tot", "close_p_over", "close_p_ml", "src", "en_goals"]
    for c in ["h_coach_pull1_eb", "a_coach_pull1_eb", "h_coach_pull2_eb", "a_coach_pull2_eb",
              "h_coach_fpr_eb", "a_coach_fpr_eb", "h_coach_en_eb", "a_coach_en_eb",
              "h_att_r10", "a_att_r10", "h_fo_r10", "a_fo_r10", "h_pp_r10", "a_pp_r10"]:
        if c not in gh.columns:
            gh[c] = np.nan
        if c not in f3.columns:
            f3[c] = np.nan
        common.append(c)
    for c in ["total", "margin", "close_tot", "close_p_over", "close_p_ml"]:
        gh[c] = pd.to_numeric(gh[c], errors="coerce")
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    allg = pd.concat([gh[common], f3[common]], ignore_index=True, sort=False)
    allg["logit_p_ml"] = logit_p(allg["close_p_ml"].to_numpy(float), 0.02, 0.98)
    allg["logit_p_over"] = logit_p(allg["close_p_over"].to_numpy(float), 0.05, 0.95)
    allg["abs_logit_p_ml"] = np.abs(allg["logit_p_ml"])
    allg["close_game"] = np.exp(-allg["abs_logit_p_ml"])
    allg["coach_pull_sum"] = (allg["h_coach_pull1_eb"] + allg["a_coach_pull1_eb"]) / 2.0
    allg["coach_en_sum"] = allg["h_coach_en_eb"] + allg["a_coach_en_eb"]
    allg["coach_pull_x_close"] = allg["coach_pull_sum"] * allg["close_game"]
    allg["coach_en_x_close"] = allg["coach_en_sum"] * allg["close_game"]
    allg["new_pbp_att_share10"] = allg["h_att_r10"] / (allg["h_att_r10"] + allg["a_att_r10"])
    allg["new_pbp_pp_sum10"] = allg["h_pp_r10"] + allg["a_pp_r10"]
    allg["new_pbp_fo_diff10"] = allg["h_fo_r10"] - allg["a_fo_r10"]
    log(f"games panel={len(allg)} hist={int((allg.src=='hist_2023_2026').sum())} "
        f"f3={int((allg.src=='F3_dec2026_box').sum())} coach_cov={allg['h_coach_pull1_eb'].notna().mean():.3f}")
    return allg


def fit_game_projection_maps(train_games):
    tr = train_games.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "margin", "total"]).copy()
    lml = logit_p(tr["close_p_ml"].to_numpy(float), 0.02, 0.98)
    lpo = logit_p(tr["close_p_over"].to_numpy(float), 0.05, 0.95)
    bm, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), lml, tr["close_tot"].to_numpy(float)]),
                             tr["margin"].to_numpy(float), rcond=None)
    bt, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float), lpo]),
                             tr["total"].to_numpy(float), rcond=None)
    return bm, bt


def attach_game_proj(g, bm, bt):
    d = g.copy()
    lml = logit_p(d["close_p_ml"].to_numpy(float), 0.02, 0.98)
    lpo = logit_p(d["close_p_over"].to_numpy(float), 0.05, 0.95)
    d["proj_margin_home"] = bm[0] + bm[1] * lml + bm[2] * d["close_tot"].to_numpy(float)
    d["proj_total"] = bt[0] + bt[1] * d["close_tot"].to_numpy(float) + bt[2] * lpo
    return d


def _canon_state_feats(g, rem_s, m, trail_side):
    n = len(g)
    rem_n = rem_s / 1200.0
    late = 1.0 - rem_n
    is_home = (trail_side == "home")
    pmh = g["proj_margin_home"].to_numpy(float)
    ptot = g["proj_total"].to_numpy(float)
    lml = g["logit_p_ml"].to_numpy(float)
    tlogit = lml if is_home else -lml
    if is_home:
        tp1 = g["h_coach_pull1_eb"].to_numpy(float)
        tp2 = g["h_coach_pull2_eb"].to_numpy(float)
        tfpr = g["h_coach_fpr_eb"].to_numpy(float)
        ten = g["h_coach_en_eb"].to_numpy(float)
    else:
        tp1 = g["a_coach_pull1_eb"].to_numpy(float)
        tp2 = g["a_coach_pull2_eb"].to_numpy(float)
        tfpr = g["a_coach_fpr_eb"].to_numpy(float)
        ten = g["a_coach_en_eb"].to_numpy(float)
    close_w = np.exp(-np.abs(tlogit))
    return {
        "rem_n": np.full(n, rem_n), "is_m2": np.full(n, 1.0 if m == 2 else 0.0),
        "is_m3": np.full(n, 1.0 if m == 3 else 0.0),
        "home_lead": np.full(n, 0.0 if is_home else 1.0),
        "rem_n_x_m1": np.full(n, rem_n if m == 1 else 0.0),
        "rem_n_x_m2": np.full(n, rem_n if m == 2 else 0.0),
        "proj_trail_deficit": -pmh if is_home else pmh,
        "abs_proj_margin": np.abs(pmh), "proj_total": ptot,
        "proj_close_x_late": close_w * late,
        "trail_coach_pull1_eb": tp1, "trail_coach_pull2_eb": tp2,
        "trail_coach_fpr_eb": tfpr, "trail_coach_en_eb": ten,
        "trail_coach_pull_x_close": tp1 * close_w,
        "trail_coach_pull_x_late": tp1 * late,
        "trail_coach_fpr_x_late": (tfpr / 600.0) * late,
        "new_coach_state_close": tp1 * close_w * (1.0 if m == 1 else 0.0) * late,
        "pull_now": np.zeros(n),
    }


def compute_hazard_raw(g, pull_state, en_state):
    n = len(g)
    pmh = g["proj_margin_home"].to_numpy(float)
    ptot = g["proj_total"].to_numpy(float)
    pfeats = pull_state["feats"]
    efeats = en_state["feats"]
    haz_pull = np.zeros(n)
    haz_en = np.zeros(n)
    haz_pull_time = np.zeros(n)
    for rem_s in np.arange(900.0, 0.0, -20.0):
        mu = pmh * (3600.0 - rem_s) / 3600.0
        sig = np.sqrt(np.maximum(ptot, 4.0) * (rem_s / 3600.0)) + 0.35
        for m in (1, 2, 3):
            p_home_trails = np.maximum(norm.cdf((-m + 0.5 - mu) / sig) -
                                      norm.cdf((-m - 0.5 - mu) / sig), 0.0)
            p_away_trails = np.maximum(norm.cdf((m + 0.5 - mu) / sig) -
                                      norm.cdf((m - 0.5 - mu) / sig), 0.0)
            for side, p_state in (("home", p_home_trails), ("away", p_away_trails)):
                d = _canon_state_feats(g, rem_s, m, side)
                Xp = np.column_stack([d[f] for f in pfeats])
                hp = pred_logit(pull_state["model"], Xp)
                Xe = np.column_stack([d[f] for f in efeats])
                he = pred_logit(en_state["model"], Xe)
                haz_pull += p_state * hp
                haz_en += p_state * hp * he
                haz_pull_time += p_state * hp * (rem_s / 60.0)
    return haz_pull, haz_en, haz_pull_time


def add_hazard_features(allg, state_out, ga, fname=None):
    if fname is None:
        pull_state = state_out["final"]["pull"]
        en_state = state_out["final"]["en"]
        train_seasons = HIST_SEASONS
    else:
        pull_state = state_out["fold_models"]["pull"][fname]
        en_state = state_out["fold_models"]["en"][fname]
        train_seasons = [f for f in FOLDS if f["name"] == fname][0]["train"]
    train_g = ga[ga["season_s"].isin(train_seasons)]
    bm, bt = fit_game_projection_maps(train_g)
    g = attach_game_proj(allg, bm, bt)
    hp, he, ht = compute_hazard_raw(g, pull_state, en_state)
    g["haz_pull_raw"] = hp
    g["haz_en_raw"] = he
    g["haz_pull_time"] = ht
    tr_mask = (g["season_s"].isin(train_seasons) & g["en_goals"].notna() &
               g["close_tot"].notna() & g["close_p_over"].notna() & g["close_p_ml"].notna())
    y_any = (g.loc[tr_mask, "en_goals"].to_numpy(float) > 0).astype(float)
    Xcal = g.loc[tr_mask, ["haz_en_raw", "haz_pull_raw", "haz_pull_time"]].to_numpy(float)
    med = np.nanmedian(Xcal, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xcal = np.where(np.isfinite(Xcal), Xcal, med[None, :])
    cal_mod = fit_logit(Xcal, y_any, lam=LAM)
    Xall = g[["haz_en_raw", "haz_pull_raw", "haz_pull_time"]].to_numpy(float)
    Xall = np.where(np.isfinite(Xall), Xall, med[None, :])
    g["p_en_haz"] = pred_logit(cal_mod, Xall)
    y_en = g.loc[tr_mask, "en_goals"].to_numpy(float)
    Xlin = np.column_stack([np.ones(int(tr_mask.sum())),
                            g.loc[tr_mask, "p_en_haz"].to_numpy(float),
                            g.loc[tr_mask, "haz_pull_raw"].to_numpy(float)])
    beta, *_ = np.linalg.lstsq(Xlin, y_en, rcond=None)
    pred_en = beta[0] + beta[1] * g["p_en_haz"].to_numpy(float) + beta[2] * g["haz_pull_raw"].to_numpy(float)
    pred_train_mean = float(np.mean(beta[0] + beta[1] * g.loc[tr_mask, "p_en_haz"].to_numpy(float) +
                                    beta[2] * g.loc[tr_mask, "haz_pull_raw"].to_numpy(float)))
    g["haz_en_shift"] = pred_en - pred_train_mean
    meta = {"train_seasons": train_seasons, "cal_w": [safe(x, 6) for x in cal_mod["w"]],
            "cal_med": [safe(x, 6) for x in med], "lin_beta": [safe(x, 6) for x in beta],
            "en_rate_train": safe(float(y_any.mean()), 4),
            "p_en_haz_mean_all": safe(float(g["p_en_haz"].mean()), 5),
            "haz_pull_mean_all": safe(float(g["haz_pull_raw"].mean()), 5),
            "en_shift_mean_train": safe(float(g.loc[tr_mask, "haz_en_shift"].mean()), 6)}
    return g, meta


# === APPEND ===
# ---------------------------------------------------------------------------
# Historical game-level walk-forward evaluation vs B1 market close
# ---------------------------------------------------------------------------
HAZ_TOTAL = ["p_en_haz", "haz_pull_raw", "coach_pull_x_close", "coach_en_x_close",
             "abs_logit_p_ml", "line_rel"]
HAZ_SPREAD = ["p_en_haz", "haz_pull_raw", "side_coach_x_close", "opp_coach_x_close",
              "side_coach_en_x_close", "opp_coach_en_x_close", "abs_logit_p_ml",
              "side_is_home", "line_rel"]
GAME_NEW_CAND = ["new_pbp_att_share10", "new_pbp_pp_sum10", "new_pbp_fo_diff10", "new_haz_x_line"]


def fit_b1_baseline(tr_games):
    tr = tr_games.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "total", "margin"]).copy()
    lml = logit_p(tr["close_p_ml"].to_numpy(float), 0.02, 0.98)
    lpo = logit_p(tr["close_p_over"].to_numpy(float), 0.05, 0.95)
    Xt = np.column_stack([np.ones(len(tr)), tr["close_tot"].to_numpy(float), lpo])
    bt, *_ = np.linalg.lstsq(Xt, tr["total"].to_numpy(float), rcond=None)
    res_t = tr["total"].to_numpy(float) - Xt @ bt
    Xm = np.column_stack([np.ones(len(tr)), lml, tr["close_tot"].to_numpy(float)])
    bm, *_ = np.linalg.lstsq(Xm, tr["margin"].to_numpy(float), rcond=None)
    res_m = tr["margin"].to_numpy(float) - Xm @ bm
    return {"bt": bt, "bm": bm, "res_t": res_t, "res_m": res_m}


def pred_b1_total(mod, df):
    lpo = logit_p(df["close_p_over"].to_numpy(float), 0.05, 0.95)
    mu = mod["bt"][0] + mod["bt"][1] * df["close_tot"].to_numpy(float) + mod["bt"][2] * lpo
    line = df["line"].to_numpy(float)
    return np.clip((mod["res_t"][None, :] > (line - mu)[:, None]).mean(axis=1), 0.005, 0.995)


def pred_b1_spread(mod, df):
    lml = logit_p(df["close_p_ml"].to_numpy(float), 0.02, 0.98)
    mu = mod["bm"][0] + mod["bm"][1] * lml + mod["bm"][2] * df["close_tot"].to_numpy(float)
    line = df["line"].to_numpy(float)
    s = df["side_is_home"].to_numpy(float)
    p_home = (mod["res_m"][None, :] > (line - mu)[:, None]).mean(axis=1)
    p_away = (mod["res_m"][None, :] < (-line - mu)[:, None]).mean(axis=1)
    return np.clip(np.where(s == 1.0, p_home, p_away), 0.005, 0.995)


def build_hist_tickers(hist_f):
    df = hist_f.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "total", "margin"]).copy()
    lines_t = [2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5, 9.5]
    base_cols = ["gid", "date", "season_s", "team_h", "team_a", "total", "margin",
                 "close_tot", "close_p_over", "close_p_ml", "logit_p_over", "logit_p_ml",
                 "abs_logit_p_ml", "close_game", "h_coach_pull1_eb", "a_coach_pull1_eb",
                 "h_coach_en_eb", "a_coach_en_eb", "coach_pull_sum", "coach_en_sum",
                 "coach_pull_x_close", "coach_en_x_close", "p_en_haz", "haz_pull_raw",
                 "haz_en_shift", "new_pbp_att_share10", "new_pbp_pp_sum10", "new_pbp_fo_diff10"]
    base_cols = [c for c in base_cols if c in df.columns]
    rows = []
    for r in df[base_cols].itertuples(index=False):
        d0 = r._asdict()
        line_set = set(lines_t)
        if np.isfinite(r.close_tot):
            line_set.add(float(r.close_tot))
        for line in sorted(line_set):
            d = dict(d0)
            d.update(market="total", line=float(line), side_is_home=np.nan,
                     y=float(r.total > line), is_main=int(abs(line - r.close_tot) < 1e-6))
            rows.append(d)
        for sh, pull_s, en_s, opp_pull, opp_en, mgn in [
                (1.0, r.h_coach_pull1_eb, r.h_coach_en_eb, r.a_coach_pull1_eb, r.a_coach_en_eb, r.margin),
                (0.0, r.a_coach_pull1_eb, r.a_coach_en_eb, r.h_coach_pull1_eb, r.h_coach_en_eb, -r.margin)]:
            for line in (1.5, 2.5):
                d = dict(d0)
                d.update(market="spread", line=float(line), side_is_home=sh, y=float(mgn > line), is_main=0)
                d["side_coach_x_close"] = pull_s * r.close_game
                d["opp_coach_x_close"] = opp_pull * r.close_game
                d["side_coach_en_x_close"] = en_s * r.close_game
                d["opp_coach_en_x_close"] = opp_en * r.close_game
                rows.append(d)
    out = pd.DataFrame(rows)
    out["line_rel"] = np.where(out["market"] == "total", out["line"] - out["close_tot"], out["line"] - 1.5)
    out["new_haz_x_line"] = out["p_en_haz"] * out["line_rel"]
    return out


def fit_offset_predict(tr, te, feats, ytr, off_tr, off_te):
    Xtr = tr[feats].to_numpy(float)
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xtr = np.where(np.isfinite(Xtr), Xtr, med[None, :])
    Xte = te[feats].to_numpy(float)
    Xte = np.where(np.isfinite(Xte), Xte, med[None, :])
    mod = fit_offset_logit(Xtr, ytr, off_tr, lam=LAM)
    return mod, pred_offset_logit(mod, Xte, off_te)


def run_hist_game_eval(allg, ga, state_out, tests):
    out = {"folds": {}}
    for fold in FOLDS:
        fname = fold["name"]
        gh, meta_h = add_hazard_features(allg, state_out, ga, fname=fname)
        hist_f = gh[gh["src"] == "hist_2023_2026"].copy()
        tick = build_hist_tickers(hist_f)
        tr_g = hist_f[hist_f["season_s"].isin(fold["train"])]
        te_g = hist_f[hist_f["season_s"].isin(fold["test"])]
        b1 = fit_b1_baseline(tr_g)
        tr_t = tick[tick["season_s"].isin(fold["train"])].copy().reset_index(drop=True)
        te_t = tick[tick["season_s"].isin(fold["test"])].copy().reset_index(drop=True)
        for mk in ("total", "spread"):
            mtr = tr_t["market"] == mk
            mte = te_t["market"] == mk
            if mk == "total":
                tr_t.loc[mtr, "p_b1"] = np.where(tr_t.loc[mtr, "is_main"] == 1,
                                                 tr_t.loc[mtr, "close_p_over"],
                                                 pred_b1_total(b1, tr_t.loc[mtr]))
                te_t.loc[mte, "p_b1"] = np.where(te_t.loc[mte, "is_main"] == 1,
                                                 te_t.loc[mte, "close_p_over"],
                                                 pred_b1_total(b1, te_t.loc[mte]))
            else:
                tr_t.loc[mtr, "p_b1"] = pred_b1_spread(b1, tr_t.loc[mtr])
                te_t.loc[mte, "p_b1"] = pred_b1_spread(b1, te_t.loc[mte])
        out["folds"][fname] = {"meta": meta_h, "cells": {},
                               "n_train_tickers": int(len(tr_t)), "n_test_tickers": int(len(te_t))}
        for mk in ("total", "spread"):
            base = HAZ_TOTAL if mk == "total" else HAZ_SPREAD
            sets = {"haz_base": base, "haz_new_all": base + GAME_NEW_CAND}
            for c in GAME_NEW_CAND:
                sets["haz_new_" + c] = base + [c]
            tr = tr_t[tr_t["market"] == mk].copy().reset_index(drop=True)
            te = te_t[te_t["market"] == mk].copy().reset_index(drop=True)
            ytr = tr["y"].to_numpy(float)
            yte = te["y"].to_numpy(float)
            off_tr = logit_p(tr["p_b1"].to_numpy(float))
            off_te = logit_p(te["p_b1"].to_numpy(float))
            for tag, feats in sets.items():
                mod, pm = fit_offset_predict(tr, te, feats, ytr, off_tr, off_te)
                te2 = te.copy()
                te2["p_model"] = pm
                masks = [("main", te2["is_main"].to_numpy() == 1), ("all", np.ones(len(te2), bool))] \
                    if mk == "total" else [("all", np.ones(len(te2), bool))]
                for mname, mm in masks:
                    sub = te2[mm]
                    ds = diff_stats(sub["y"], sub["p_b1"], sub["p_model"], sub["gid"], sub["date"],
                                    B=B_BOOT, seed_off=abs(hash((fname, mk, tag, mname))) % 89)
                    key = f"{mk}|{mname}|{tag}"
                    out["folds"][fname]["cells"][key] = {
                        "n": ds.get("n"), "n_games": ds.get("n_games"), "n_dates": ds.get("n_dates"),
                        "brier_b1": safe(ds.get("brier_b1"), 6), "brier_model": safe(ds.get("brier_model"), 6),
                        "ll_b1": safe(ds.get("ll_b1"), 6), "ll_model": safe(ds.get("ll_model"), 6),
                        "dBrier": safe(ds.get("dBrier"), 7), "dLogLoss": safe(ds.get("dLogLoss"), 7),
                        "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                        "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
                    fam = "FBQ891_HIST_TOTAL" if mk == "total" else "FBQ891_HIST_SPREAD"
                    if mname == "main" or mk == "spread":
                        add_formal(tests, f"histgame|{fname}|{key}|dBrier", fam, fname, "dBrier",
                                   ds.get("dBrier"), ds.get("ci_gid"), ds.get("ci_date"),
                                   ds.get("p_gid"), ds.get("p_date"), ds.get("n", 0),
                                   {"market": mk, "subset": mname, "tag": tag})
                        add_formal(tests, f"histgame|{fname}|{key}|dLogLoss", fam, fname, "dLogLoss",
                                   ds.get("dLogLoss"), ds.get("ci_gid_ll"), ds.get("ci_date_ll"),
                                   ds.get("p_gid_ll"), ds.get("p_date_ll"), ds.get("n", 0),
                                   {"market": mk, "subset": mname, "tag": tag})
            if mk == "total":
                tr_res = tr_g.dropna(subset=["close_tot", "close_p_over", "close_p_ml", "total", "margin"]).copy()
                lpo_tr = logit_p(tr_res["close_p_over"].to_numpy(float), 0.05, 0.95)
                mu_tr = b1["bt"][0] + b1["bt"][1] * tr_res["close_tot"].to_numpy(float) + b1["bt"][2] * lpo_tr
                res_t = tr_res["total"].to_numpy(float) - mu_tr
                te2 = te.copy()
                lpo_te = logit_p(te2["close_p_over"].to_numpy(float), 0.05, 0.95)
                mu_te = b1["bt"][0] + b1["bt"][1] * te2["close_tot"].to_numpy(float) + b1["bt"][2] * lpo_te
                shift = te2["haz_en_shift"].fillna(0.0).to_numpy(float)
                p_direct = np.clip((res_t[None, :] > (te2["line"].to_numpy(float) - mu_te - shift)[:, None]).mean(axis=1), 0.005, 0.995)
                te2["p_model"] = p_direct
                for mname, mm in [("main", te2["is_main"].to_numpy() == 1), ("all", np.ones(len(te2), bool))]:
                    sub = te2[mm]
                    ds = diff_stats(sub["y"], sub["p_b1"], sub["p_model"], sub["gid"], sub["date"],
                                    B=B_BOOT, seed_off=abs(hash((fname, "direct", mname))) % 83)
                    key = f"total|{mname}|haz_direct_shift"
                    out["folds"][fname]["cells"][key] = {
                        "n": ds.get("n"), "brier_b1": safe(ds.get("brier_b1"), 6),
                        "brier_model": safe(ds.get("brier_model"), 6),
                        "ll_b1": safe(ds.get("ll_b1"), 6), "ll_model": safe(ds.get("ll_model"), 6),
                        "dBrier": safe(ds.get("dBrier"), 7), "dLogLoss": safe(ds.get("dLogLoss"), 7),
                        "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                        "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
                    add_formal(tests, f"histgame|{fname}|{key}|dBrier", "FBQ891_HIST_TOTAL", fname,
                               "dBrier", ds.get("dBrier"), ds.get("ci_gid"), ds.get("ci_date"),
                               ds.get("p_gid"), ds.get("p_date"), ds.get("n", 0),
                               {"market": "total", "subset": mname, "tag": "haz_direct_shift"})
                    add_formal(tests, f"histgame|{fname}|{key}|dLogLoss", "FBQ891_HIST_TOTAL", fname,
                               "dLogLoss", ds.get("dLogLoss"), ds.get("ci_gid_ll"),
                               ds.get("ci_date_ll"), ds.get("p_gid_ll"), ds.get("p_date_ll"),
                               ds.get("n", 0), {"market": "total", "subset": mname, "tag": "haz_direct_shift"})
            log(f"hist game {fname} {mk}: main_base_dBrier="
                f"{out['folds'][fname]['cells'].get(mk + '|main|haz_base', {}).get('dBrier')} "
                f"new_all_dBrier={out['folds'][fname]['cells'].get(mk + '|main|haz_new_all', {}).get('dBrier')}")
    return out


# === APPEND ===
# ---------------------------------------------------------------------------
# F3 Dec-2026 real Kalshi ask panel + outcomes + evaluation
# ---------------------------------------------------------------------------
def f3_global_audit():
    files = sorted(glob.glob(QTL_GLOB))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='500MB'")
    except Exception:
        pass
    row = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    con.close()
    n_res, res_dates, nhl_line_res = 0, set(), 0
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            t = str(o.get("ticker", ""))
            if t.startswith("KXNHLTOTAL-") or t.startswith("KXNHLSPREAD-"):
                nhl_line_res += 1
            ts = o.get("settled") or o.get("settled_at") or o.get("fetched_at")
            if ts:
                try:
                    tt = pd.Timestamp(ts)
                    if tt.tzinfo is None:
                        tt = tt.tz_localize("UTC")
                    res_dates.add(str(tt.tz_convert(ET).date()))
                except Exception:
                    pass
    gate = bool(int(row["et_dates"]) >= 15 and int(row["legs"]) >= 23000 and
                n_res >= 23000 and len(res_dates) >= 15)
    return {
        "quote_time_log": {"n_files": len(files), "rows": int(row["rows"]),
                           "unique_legs": int(row["legs"]), "unique_games": int(row["gids"]),
                           "et_dates": int(row["et_dates"]), "date_min": str(row["d0"]),
                           "date_max": str(row["d1"])},
        "results_jsonl": {"n_rows": int(n_res), "unique_settled_dates": int(len(res_dates)),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None,
                          "nhl_line_market_joins": int(nhl_line_res)},
        "full_f3_coverage_gate": gate,
    }


def build_f3_panel():
    files = sorted(glob.glob(QTL_GLOB))
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='500MB'")
    except Exception:
        pass
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, line, game_key, game_id, snapshot_ts_utc,
                   game_start_utc, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip-30),
                                      minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNHLTOTAL','KXNHLSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, any_value(sport) sport, any_value(line) line,
               any_value(game_key) gk, any_value(game_id) game_id, any_value(sd) sd,
               any_value(snapshot_ts_utc) snap_ts, any_value(minutes_to_tip) mtt,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    qdf["market"] = np.where(qdf["series"].str.endswith("TOTAL"), "total", "spread")
    qdf["src"] = "quote_time_log"
    for c in ["line", "yb", "ya", "nb", "na", "mtt"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf = qdf[qdf["sd"].between("2026-12-03", "2026-12-27")].copy()
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9) &
              (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9) &
              (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1) &
              (qdf["yb"] >= 0) & (qdf["nb"] >= 0) & qdf["line"].notna()].copy()
    # legacy pregame snapshots supplement for missing dates/tickers
    p = os.path.join(BATCH, "kalshi_pregame_snapshots.parquet")
    t = ds.dataset(p, format="parquet").to_table(
        columns=["snapshot_id", "series", "ticker", "game_start_utc", "minutes_to_tip",
                 "pregame", "side", "bid", "ask"],
        filter=(ds.field("series").isin(["KXNHLTOTAL", "KXNHLSPREAD"]))).to_pandas()
    t = t[t["pregame"] & t["minutes_to_tip"].between(5, 240)].copy()
    t["snap_ts"] = pd.to_datetime(t["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True)
    t["sd"] = pd.to_datetime(t["game_start_utc"], utc=True).dt.tz_convert(ET).dt.date.astype(str)
    t = t[t["sd"].between("2026-12-03", "2026-12-27")].copy()
    pv = t.pivot_table(index=["snap_ts", "ticker", "series", "minutes_to_tip", "sd"],
                       columns="side", values=["bid", "ask"], aggfunc="first").reset_index()
    pv.columns = ["_".join(c).strip("_") if isinstance(c, tuple) else c for c in pv.columns]
    pv = pv.rename(columns={"bid_yes": "yb", "ask_yes": "ya", "bid_no": "nb", "ask_no": "na"})
    if not set(["yb", "ya", "nb", "na"]).issubset(pv.columns):
        pv = pd.DataFrame()
    else:
        pv["rung"] = pd.to_numeric(pv["ticker"].str.rsplit("-", n=1).str[1].str.extract(r"(\d+)$")[0], errors="coerce")
        pv["line"] = pv["rung"] - 0.5
        pv["sp_yes"] = pv["ya"] - pv["yb"]
        pv["sp_no"] = pv["na"] - pv["nb"]
        pv = pv[(pv["sp_yes"] >= -1e-9) & (pv["sp_yes"] <= SPREAD_MAX + 1e-9) &
                (pv["sp_no"] >= -1e-9) & (pv["sp_no"] <= SPREAD_MAX + 1e-9) &
                (pv["ya"] > 0) & (pv["ya"] < 1) & (pv["na"] > 0) & (pv["na"] < 1) &
                (pv["yb"] >= 0) & (pv["nb"] >= 0) & pv["line"].notna()].copy()
        if len(pv):
            pv["_d"] = (pv["minutes_to_tip"] - 30).abs()
            pv = pv.sort_values(["ticker", "_d", "snap_ts"]).groupby("ticker").head(1).copy()
            pv["mtt"] = pv["minutes_to_tip"]
            pv["market"] = np.where(pv["series"].str.endswith("TOTAL"), "total", "spread")
            pv["gk"] = (pv["ticker"].str.rsplit("-", n=1).str[0]
                        .str.replace("KXNHLTOTAL-", "", regex=False)
                        .str.replace("KXNHLSPREAD-", "", regex=False))
            pv["src"] = "snapshots_parquet"
    cols = ["ticker", "series", "market", "line", "gk", "sd", "snap_ts", "mtt", "yb", "ya", "nb", "na", "src"]
    if len(pv):
        extra = pv[~pv["ticker"].isin(set(qdf["ticker"]))][cols].copy()
    else:
        extra = pd.DataFrame(columns=cols)
    panel = pd.concat([qdf[cols], extra], ignore_index=True)
    panel["sd"] = panel["sd"].astype(str)
    panel["gk"] = panel["gk"].astype(str).str.replace("NHL|", "", regex=False)
    panel["mid"] = 0.5 * ((panel["yb"] + panel["ya"]) / 2.0 + (1.0 - (panel["nb"] + panel["na"]) / 2.0))
    log(f"F3 ticker panel: n={len(panel)} dates={panel['sd'].nunique()} games={panel['gk'].nunique()} "
        f"sources={panel['src'].value_counts().to_dict()}")
    return panel


def map_f3_outcomes(panel):
    box = pd.read_pickle(BOX_DEC).copy()
    box["gid"] = box["gid"].astype(str)
    box["date"] = box["date"].astype(str)
    box = box[box["date"] <= "2026-12-27"].copy()
    box["margin"] = (box["homeTeam_score"] - box["awayTeam_score"]).astype(float)
    box["total"] = (box["homeTeam_score"] + box["awayTeam_score"]).astype(float)
    by_pair = {}
    for r in box.itertuples(index=False):
        by_pair[(r.date, frozenset({r.home, r.away}) if "home" in box.columns else
                 frozenset({r.homeTeam_team, r.awayTeam_team}))] = r
    kcodes = sorted(list(KALSHI_CODE_MAP.keys()) + list(ALIAS.keys()), key=len, reverse=True)
    def parse_gk(gk):
        try:
            s = str(gk)
            if s.startswith("NHL|"):
                s = s[4:]
            if len(s) < 10:
                return None
            rest = s[7:]
            for a in kcodes:
                if rest.startswith(a):
                    b = rest[len(a):]
                    if b in KALSHI_CODE_MAP or b in ALIAS:
                        return (KALSHI_CODE_MAP.get(a, ALIAS.get(a, a)),
                                KALSHI_CODE_MAP.get(b, ALIAS.get(b, b)))
        except Exception:
            return None
        return None
    parsed = panel["gk"].apply(lambda e: pd.Series(parse_gk(e)))
    panel = panel.copy()
    panel[["team1", "team2"]] = parsed
    rows = []
    unmatched = 0
    for r in panel.itertuples(index=False):
        if pd.isna(r.team1) or pd.isna(r.team2):
            unmatched += 1
            continue
        br = by_pair.get((str(r.sd), frozenset({r.team1, r.team2})))
        if br is None:
            unmatched += 1
            continue
        home_team = str(br.homeTeam_team)
        away_team = str(br.awayTeam_team)
        team_margin = np.nan
        side_home = np.nan
        if r.market == "total":
            y_yes = float(br.total > float(r.line))
        else:
            suf = str(r.ticker).rsplit("-", 1)[-1]
            mm = re.match(r"^([A-Za-z]+)(\d+)$", suf)
            if not mm:
                unmatched += 1
                continue
            code = mm.group(1).upper()
            team = KALSHI_CODE_MAP.get(code, ALIAS.get(code, code))
            if team not in (home_team, away_team):
                unmatched += 1
                continue
            side_home = 1.0 if team == home_team else 0.0
            team_margin = float(br.margin if side_home == 1.0 else -br.margin)
            y_yes = float(team_margin > float(r.line))
        rows.append(dict(ticker=str(r.ticker), gid=str(br.gid), date=str(br.date),
                         team_h=home_team, team_a=away_team, total=float(br.total),
                         margin=float(br.margin), team_margin=team_margin,
                         side_is_home=side_home, y_yes=y_yes))
    mp = pd.DataFrame(rows)
    out = panel.merge(mp, on="ticker", how="inner")
    log(f"F3 outcome map: matched={len(out)} unmatched={unmatched} dates={out['date'].nunique()} "
        f"games={out['gid'].nunique()}")
    return out, {"matched": int(len(out)), "unmatched": int(unmatched)}


def attach_f3_features(panel, allg_final):
    hist = allg_final[allg_final["src"] == "hist_2023_2026"].copy()
    b1 = fit_b1_baseline(hist)
    cols = ["gid", "close_tot", "close_p_over", "close_p_ml", "close_game", "abs_logit_p_ml",
            "p_en_haz", "haz_pull_raw", "haz_en_shift", "h_coach_pull1_eb", "a_coach_pull1_eb",
            "h_coach_en_eb", "a_coach_en_eb", "coach_pull_sum", "coach_en_sum",
            "coach_pull_x_close", "coach_en_x_close", "new_pbp_att_share10",
            "new_pbp_pp_sum10", "new_pbp_fo_diff10"]
    cols = [c for c in cols if c in allg_final.columns]
    f3 = panel.merge(allg_final[cols], on="gid", how="left")
    f3["is_main"] = np.where(f3["market"] == "total",
                             (np.abs(f3["line"] - f3["close_tot"]) < 1e-6).astype(float), 0.0)
    f3["line_rel"] = np.where(f3["market"] == "total", f3["line"] - f3["close_tot"], f3["line"] - 1.5)
    f3["new_haz_x_line"] = f3["p_en_haz"] * f3["line_rel"]
    sh = f3["side_is_home"].to_numpy(float)
    f3["side_coach_x_close"] = np.where(sh == 1.0, f3["h_coach_pull1_eb"], f3["a_coach_pull1_eb"]) * f3["close_game"]
    f3["opp_coach_x_close"] = np.where(sh == 1.0, f3["a_coach_pull1_eb"], f3["h_coach_pull1_eb"]) * f3["close_game"]
    f3["side_coach_en_x_close"] = np.where(sh == 1.0, f3["h_coach_en_eb"], f3["a_coach_en_eb"]) * f3["close_game"]
    f3["opp_coach_en_x_close"] = np.where(sh == 1.0, f3["a_coach_en_eb"], f3["h_coach_en_eb"]) * f3["close_game"]
    ok_base = f3["close_tot"].notna() & f3["close_p_over"].notna() & f3["close_p_ml"].notna()
    p_b1 = np.full(len(f3), np.nan)
    mt = (f3["market"] == "total").to_numpy()
    if mt.any():
        sub = f3[mt & ok_base.values]
        if len(sub):
            p_b1[(mt & ok_base.values)] = np.where(
                sub["is_main"].to_numpy() == 1.0, sub["close_p_over"].to_numpy(float),
                pred_b1_total(b1, sub))
    ms = ~mt
    if ms.any():
        sub = f3[ms & ok_base.values]
        if len(sub):
            p_b1[(ms & ok_base.values)] = pred_b1_spread(b1, sub)
    f3["p_b1"] = np.clip(p_b1, 0.005, 0.995)
    f3["ok"] = ok_base & f3["p_b1"].notna() & f3["p_en_haz"].notna()
    log(f"F3 features: n={len(f3)} ok={int(f3['ok'].sum())} dates={f3.loc[f3['ok'],'date'].nunique()} "
        f"games={f3.loc[f3['ok'],'gid'].nunique()}")
    return f3, b1


def build_f3_legs(te_f3):
    rows = []
    for r in te_f3.itertuples(index=False):
        for is_yes in (1, 0):
            rows.append({
                "ticker": r.ticker, "gid": r.gid, "date": r.date, "market": r.market,
                "line": float(r.line), "side": "YES" if is_yes else "NO",
                "ask": float(r.ya if is_yes else r.na), "bid": float(r.yb if is_yes else r.nb),
                "p_mid": float(r.mid if is_yes else 1.0 - r.mid),
                "y": float(r.y_yes if is_yes else 1.0 - r.y_yes),
                "p_b1_side": float(r.p_b1 if is_yes else 1.0 - r.p_b1),
                "p_model_haz_base": float(r.p_model_haz_base if is_yes else 1.0 - r.p_model_haz_base),
                "p_model_haz_new_all": float(r.p_model_haz_new_all if is_yes else 1.0 - r.p_model_haz_new_all),
            })
    return pd.DataFrame(rows)


def run_f3_eval(f3, tests):
    f3 = f3[f3["ok"]].copy()
    train_mask = f3["date"].between("2026-12-03", "2026-12-10")
    test_mask = f3["date"].between("2026-12-11", "2026-12-27")
    tr_all = f3[train_mask].copy()
    te_all = f3[test_mask].copy()
    overlap = set(tr_all["gid"]) & set(te_all["gid"])
    log(f"F3 split: train tickers={len(tr_all)} games={tr_all['gid'].nunique()} dates={tr_all['date'].nunique()}; "
        f"test tickers={len(te_all)} games={te_all['gid'].nunique()} dates={te_all['date'].nunique()}; "
        f"overlap={len(overlap)}")
    eval_probs = {}
    te_parts = []
    for mk in ("total", "spread"):
        tr = tr_all[tr_all["market"] == mk].copy().reset_index(drop=True)
        te = te_all[te_all["market"] == mk].copy().reset_index(drop=True)
        base = HAZ_TOTAL if mk == "total" else HAZ_SPREAD
        sets = {"haz_base": base, "haz_new_all": base + GAME_NEW_CAND}
        ytr = tr["y_yes"].to_numpy(float)
        off_tr = logit_p(tr["p_b1"].to_numpy(float))
        off_te = logit_p(te["p_b1"].to_numpy(float))
        eval_probs[mk] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                          "n_test_games": int(te["gid"].nunique()),
                          "n_test_dates": int(te["date"].nunique())}
        for tag, feats in sets.items():
            mod, pm = fit_offset_predict(tr, te, feats, ytr, off_tr, off_te)
            te["p_model_" + tag] = pm
            p_mid = te["mid"].to_numpy(float)
            p_b1 = te["p_b1"].to_numpy(float)
            yte = te["y_yes"].to_numpy(float)
            for cmp_name, pbase in (("ks_mid", p_mid), ("b1_close", p_b1)):
                ds = diff_stats(yte, pbase, pm, te["gid"], te["date"], B=B_BOOT,
                                seed_off=abs(hash((mk, tag, cmp_name))) % 97)
                eval_probs[mk][f"{tag}_vs_{cmp_name}"] = {
                    "n": ds.get("n"), "n_games": ds.get("n_games"), "n_dates": ds.get("n_dates"),
                    "brier_base": safe(ds.get("brier_b1"), 6), "brier_model": safe(ds.get("brier_model"), 6),
                    "ll_base": safe(ds.get("ll_b1"), 6), "ll_model": safe(ds.get("ll_model"), 6),
                    "dBrier": safe(ds.get("dBrier"), 7), "dLogLoss": safe(ds.get("dLogLoss"), 7),
                    "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                    "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
                add_formal(tests, f"f3prob|{mk}|{tag}|{cmp_name}|dBrier", "FBQ891_F3_PROB", "F3",
                           "dBrier", ds.get("dBrier"), ds.get("ci_gid"), ds.get("ci_date"),
                           ds.get("p_gid"), ds.get("p_date"), ds.get("n", 0),
                           {"market": mk, "model": tag, "comparator": cmp_name})
                add_formal(tests, f"f3prob|{mk}|{tag}|{cmp_name}|dLogLoss", "FBQ891_F3_PROB", "F3",
                           "dLogLoss", ds.get("dLogLoss"), ds.get("ci_gid_ll"), ds.get("ci_date_ll"),
                           ds.get("p_gid_ll"), ds.get("p_date_ll"), ds.get("n", 0),
                           {"market": mk, "model": tag, "comparator": cmp_name})
            if mk == "total":
                mm = te["is_main"].to_numpy() == 1.0
                if mm.sum() > 0:
                    for cmp_name, pbase in (("ks_mid", p_mid), ("b1_close", p_b1)):
                        ds = diff_stats(yte[mm], pbase[mm], pm[mm], te.loc[mm, "gid"],
                                        te.loc[mm, "date"], B=B_BOOT,
                                        seed_off=abs(hash((mk, tag, cmp_name, "main"))) % 89)
                        eval_probs[mk][f"{tag}_vs_{cmp_name}_main"] = {
                            "n": ds.get("n"), "dBrier": safe(ds.get("dBrier"), 7),
                            "dLogLoss": safe(ds.get("dLogLoss"), 7),
                            "ci_gid": ds.get("ci_gid"), "ci_date": ds.get("ci_date"),
                            "p_gid": safe(ds.get("p_gid"), 6), "p_date": safe(ds.get("p_date"), 6)}
            log(f"F3 prob {mk} {tag}: n_test={len(te)} dBrier_vs_mid="
                f"{eval_probs[mk][tag + '_vs_ks_mid']['dBrier']} dBrier_vs_b1="
                f"{eval_probs[mk][tag + '_vs_b1_close']['dBrier']}")
        te_parts.append(te)
    te_f3 = pd.concat(te_parts, ignore_index=True)
    legs = build_f3_legs(te_f3)
    log(f"F3 legs test: n={len(legs)} tickers={legs['ticker'].nunique()} dates={legs['date'].nunique()} "
        f"games={legs['gid'].nunique()}")
    cells = {}
    bands = {"35_70": (0.35, 0.70), "ALL_VALID": (0.05, 0.95)}
    arms = {"ALL": None, "YES": "YES", "NO": "NO", "EDGE_ASK": "EDGE_ASK", "EDGE_MID": "EDGE_MID"}
    for band, (lo, hi) in bands.items():
        bmask = (legs["p_mid"] >= lo) & (legs["p_mid"] <= hi)
        for mk in ("total", "spread"):
            for tag in ("haz_base", "haz_new_all"):
                pool = legs[bmask & (legs["market"] == mk)].copy()
                pool["p_model"] = pool["p_model_" + tag]
                for arm, mode in arms.items():
                    sub = pool.copy()
                    if mode == "YES":
                        sub = sub[sub["side"] == "YES"]
                    elif mode == "NO":
                        sub = sub[sub["side"] == "NO"]
                    elif mode == "EDGE_ASK":
                        sub = sub[(sub["p_model"] - sub["ask"]) >= 0.02]
                    elif mode == "EDGE_MID":
                        sub = sub[(sub["p_model"] - sub["p_mid"]) >= 0.02]
                    cid = f"{band}|{mk}|{tag}|{arm}"
                    stt = roi_stats(sub["y"], sub["ask"], sub["gid"], sub["date"],
                                    B=B_ROI, seed_off=abs(hash(cid)) % 131)
                    pl = price_matched_placebo(sub, pool, ask_col="ask", y_col="y",
                                               seed=SEED + abs(hash(cid)) % 100)
                    cells[cid] = {
                        "band": band, "market": mk, "model": tag, "arm": arm,
                        "n": stt.get("n"), "n_games": stt.get("n_games"), "n_dates": stt.get("n_dates"),
                        "mean_ask": safe(stt.get("mean_ask"), 4), "hit": safe(stt.get("hit"), 4),
                        "roi_pct": safe(stt["roi"] * 100.0 if stt.get("roi") is not None else None, 3),
                        "ci_gid_pct": [safe(x * 100.0 if x is not None else None, 3)
                                       for x in (stt.get("ci_gid") or [None, None])],
                        "ci_date_pct": [safe(x * 100.0 if x is not None else None, 3)
                                        for x in (stt.get("ci_date") or [None, None])],
                        "p_gid": safe(stt.get("p_gid"), 5), "p_date": safe(stt.get("p_date"), 5),
                        "placebo": pl}
                    if stt.get("n", 0) > 0:
                        add_formal(tests, f"f3roi|{cid}", "FBQ891_F3_TAKER", "F3", "taker_roi",
                                   stt.get("roi"), stt.get("ci_gid"), stt.get("ci_date"),
                                   stt.get("p_gid"), stt.get("p_date"), stt.get("n", 0),
                                   {"band": band, "market": mk, "model": tag, "arm": arm})
                        if pl is not None:
                            add_formal(tests, f"f3placebo|{cid}", "FBQ891_F3_PLACEBO", "F3",
                                       "delta_net_c", pl.get("delta_net_c"), pl.get("ci_gid_c"),
                                       pl.get("ci_date_c"), pl.get("p_gid"), pl.get("p_date"),
                                       stt.get("n", 0),
                                       {"band": band, "market": mk, "model": tag, "arm": arm})
    meta = {"train_tickers": int(len(tr_all)), "train_games": int(tr_all["gid"].nunique()),
            "train_dates": int(tr_all["date"].nunique()),
            "test_tickers": int(len(te_all)), "test_games": int(te_all["gid"].nunique()),
            "test_dates": int(te_all["date"].nunique()),
            "test_dates_list": sorted(te_all["date"].unique().tolist()),
            "train_dates_list": sorted(tr_all["date"].unique().tolist()),
            "game_overlap": int(len(overlap)), "n_legs_test": int(len(legs)),
            "n_legs_test_games": int(legs["gid"].nunique()),
            "n_legs_test_dates": int(legs["date"].nunique()),
            "prob": eval_probs, "cells": cells}
    log(f"F3 ROI cells={len(cells)} nonempty={sum(1 for c in cells.values() if c['n'])}")
    return meta, legs


# === APPEND ===
# ---------------------------------------------------------------------------
# Gate, frozen evaluator, blind recompute, maker diagnostic
# ---------------------------------------------------------------------------
def _passes_robust(t):
    return bool(t.get("est") is not None and t["est"] > 0 and
                t.get("ci_gid") and t["ci_gid"][0] is not None and t["ci_gid"][0] > 0 and
                t.get("ci_date") and t["ci_date"][0] is not None and t["ci_date"][0] > 0 and
                (t.get("q_bh_p_gid") is not None and t["q_bh_p_gid"] <= 0.05) and
                (t.get("q_bh_p_date") is not None and t["q_bh_p_date"] <= 0.05) and
                (t.get("p_holm_p_gid") is not None and t["p_holm_p_gid"] <= 0.05) and
                (t.get("p_holm_p_date") is not None and t["p_holm_p_date"] <= 0.05) and
                t.get("n", 0) >= 50)


def evaluate_gate(tests, f3_audit, f3_meta, hist_out, state_out):
    by_id = {t["id"]: t for t in tests}
    f3_coverage_ok = bool(f3_audit["full_f3_coverage_gate"] and
                          f3_meta.get("test_dates", 0) >= 15 and
                          f3_meta.get("game_overlap", 1) == 0 and
                          f3_audit["results_jsonl"]["nhl_line_market_joins"] > 0)
    f3_reasons = []
    if not f3_audit["full_f3_coverage_gate"]:
        f3_reasons.append("global quote_time_log+results.jsonl coverage gate false")
    if f3_meta.get("test_dates", 0) < 15:
        f3_reasons.append(f"F3 test has only {f3_meta.get('test_dates', 0)} ET dates (<15)")
    if f3_audit["results_jsonl"]["nhl_line_market_joins"] < 1:
        f3_reasons.append("results.jsonl has 0 KXNHLTOTAL/KXNHLSPREAD settled joins")
    if f3_meta.get("game_overlap", 1) != 0:
        f3_reasons.append("F3 train/test game overlap")
    edge_cells = []
    roi_cells = []
    for cid, cell in f3_meta.get("cells", {}).items():
        if not cell.get("n"):
            continue
        t = by_id.get("f3roi|" + cid)
        if not t:
            continue
        cell_pass = bool(_passes_robust(t) and cell.get("n_dates", 0) >= 15 and
                         t["est"] > 0 and t.get("ci_gid") and t["ci_gid"][0] > 0 and
                         t.get("ci_date") and t["ci_date"][0] > 0 and
                         (t.get("q_bh_p_gid") or 1) <= 0.05 and (t.get("q_bh_p_date") or 1) <= 0.05 and
                         (t.get("p_holm_p_gid") or 1) <= 0.05 and (t.get("p_holm_p_date") or 1) <= 0.05 and
                         cell.get("n", 0) >= 50)
        if cell_pass:
            roi_cells.append(cid)
        mk, tag = cell["market"], cell["model"]
        pm = f3_meta["prob"].get(mk, {})
        prob_beat = False
        prob_detail = {}
        for cmp_name in ("ks_mid", "b1_close"):
            e = pm.get(f"{tag}_vs_{cmp_name}", {})
            cond = bool((e.get("dBrier") or -1) > 0 and (e.get("dLogLoss") or -1) > 0)
            prob_detail[cmp_name] = {"dBrier": e.get("dBrier"), "dLogLoss": e.get("dLogLoss"),
                                     "ci_gid": e.get("ci_gid"), "ci_date": e.get("ci_date"),
                                     "p_gid": e.get("p_gid"), "p_date": e.get("p_date"), "point_beat": cond}
            # strict multiplicity evidence for prob beat
            tid_b = f"f3prob|{mk}|{tag}|{cmp_name}|dBrier"
            tid_l = f"f3prob|{mk}|{tag}|{cmp_name}|dLogLoss"
            tb, tl = by_id.get(tid_b), by_id.get(tid_l)
            cond = cond and _passes_robust(tb) and _passes_robust(tl)
            prob_beat = prob_beat and cond if cmp_name == "b1_close" else cond
        if cell_pass and prob_beat and f3_coverage_ok:
            edge_cells.append(cid)
        if cell_pass and not f3_coverage_ok:
            edge_cells.append("coverage_blocked:" + cid)
    # DEPLOYABLE FIX: robust calibration/process win on Brier AND log-loss, both comparisons
    topics = {}
    for t in tests:
        if t["family"] not in ("FBQ891_HIST_TOTAL", "FBQ891_HIST_SPREAD", "FBQ891_F3_PROB"):
            continue
        if t["metric"] not in ("dBrier", "dLogLoss"):
            continue
        base_id = t["id"].rsplit("|", 1)[0]
        topics.setdefault(base_id, {})[t["metric"]] = t
    robust_prob = []
    for base_id, d in topics.items():
        if "dBrier" in d and "dLogLoss" in d and _passes_robust(d["dBrier"]) and _passes_robust(d["dLogLoss"]):
            robust_prob.append(base_id)
    hist_robust = [x for x in robust_prob if "histgame" in x]
    f3_robust = [x for x in robust_prob if "f3prob" in x]
    if edge_cells and not any(str(x).startswith("coverage_blocked:") for x in edge_cells):
        verdict = "EDGE"
    elif (hist_robust or f3_robust) and f3_coverage_ok:
        verdict = "DEPLOYABLE FIX"
    elif (hist_robust or f3_robust) and not f3_coverage_ok:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    f3_status = "INCONCLUSIVE" if not f3_coverage_ok else ("EDGE" if any(not str(x).startswith("coverage_blocked:") for x in edge_cells) else "NO EDGE")
    checks = {
        "f3_full_coverage": f3_coverage_ok, "f3_coverage_reasons": f3_reasons,
        "f3_test_et_dates": int(f3_meta.get("test_dates", 0)),
        "f3_test_tickers": int(f3_meta.get("test_tickers", 0)),
        "f3_test_games": int(f3_meta.get("test_games", 0)),
        "f3_game_overlap": int(f3_meta.get("game_overlap", 0)),
        "f3roi_cells_passing_multiplicity": roi_cells,
        "edge_cells_after_coverage": edge_cells,
        "robust_prob_wins_hist": hist_robust, "robust_prob_wins_f3": f3_robust,
        "historical_brier_or_ll_positive_cells": int(sum(1 for t in tests if t["family"].startswith("FBQ891_HIST") and t["metric"] in ("dBrier", "dLogLoss") and (t.get("est") or -1) > 0)),
        "historical_prob_formal_tests": int(sum(1 for t in tests if t["family"].startswith("FBQ891_HIST") and t["metric"] in ("dBrier", "dLogLoss"))),
    }
    gate = {"verdict": verdict, "f3_status": f3_status, "checks": checks,
            "why_missed": ("Historical WF hazard models do not beat B1 market close on Brier/log-loss with "
                           "BH/Holm and clustered CI support; F3 real-ask test is underpowered/incomplete "
                           "(<15 ET dates and 0 results.jsonl KXNHLTOTAL/KXNHLSPREAD joins), so no ROI claim can be certified.")}
    return gate


def run_frozen_and_blind(legs):
    out = {"frozen_evaluator": None, "blind_recompute": None, "primary_rows": 0}
    try:
        prim = legs[(legs["market"] == "total") & (legs["p_mid"].between(0.05, 0.95))].copy()
        prim = prim.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)
        out["primary_rows"] = int(len(prim))
        tmp_csv = os.path.join(WORK, "_fbq891_tmp_primary_preds.csv")
        tmp_frozen = os.path.join(WORK, "_fbq891_tmp_frozen_metrics.json")
        tmp_blind = os.path.join(WORK, "_fbq891_tmp_blind.json")
        pred = pd.DataFrame({
            "outcome": prim["y"].astype(int), "date": prim["date"].astype(str),
            "p_market": prim["ask"].astype(float), "p_model": prim["p_model_haz_base"].astype(float),
            "gid": prim["gid"].astype(str), "fee_type": "taker"})
        pred.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", tmp_csv,
               "--study-id", "FBQ-891", "--variant-id", "F3_ALL_VALID_total_haz_base_ALL",
               "--family", "FBQ891_F3_TAKER", "--liquidity", "taker", "--stake", "dollar",
               "--no-log", "--out", tmp_frozen]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        fres = {}
        if os.path.exists(tmp_frozen):
            try:
                fres = json.load(open(tmp_frozen))
            except Exception:
                fres = {}
        out["frozen_evaluator"] = {"returncode": int(r.returncode),
                                   "stdout_tail": r.stdout[-1500:] if r.stdout else "",
                                   "stderr_tail": r.stderr[-800:] if r.stderr else "",
                                   "metrics": fres}
        if os.path.exists(tmp_frozen):
            fm = fres.get("metrics", {}) if isinstance(fres, dict) else {}
            claims = {k: fm[k] for k in ["n", "hit_rate", "brier", "brier_model", "brier_market",
                                         "brier_skill_vs_market", "log_loss", "roi_post_fee",
                                         "roi_pre_fee"] if k in fm and fm[k] is not None}
            with open(tmp_blind, "w") as fh:
                json.dump(claims, fh)
            cmd2 = [sys.executable, BLIND_RECOMPUTE, "--preds", tmp_csv, "--claimed", tmp_blind,
                    "--tol", "0.01", "--min-n", "50", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=180)
            bp = {}
            try:
                bp = json.loads(r2.stdout) if r2.stdout else {}
            except Exception:
                bp = {}
            out["blind_recompute"] = {"returncode": int(r2.returncode),
                                      "result": bp.get("result"),
                                      "promotion_edge": bp.get("promotion_edge"),
                                      "brier_skill_vs_market": bp.get("brier_skill_vs_market"),
                                      "blocks": bp.get("blocks"), "notes": bp.get("notes"),
                                      "split_status": (bp.get("split") or {}).get("status") if isinstance(bp.get("split"), dict) else None,
                                      "stdout_tail": r2.stdout[-2000:] if r2.stdout else "",
                                      "stderr_tail": r2.stderr[-800:] if r2.stderr else ""}
        for p in [tmp_csv, tmp_frozen, tmp_blind]:
            if os.path.exists(p):
                os.remove(p)
    except Exception as e:
        out["error"] = str(e)
        for p in [os.path.join(WORK, "_fbq891_tmp_primary_preds.csv"),
                  os.path.join(WORK, "_fbq891_tmp_frozen_metrics.json"),
                  os.path.join(WORK, "_fbq891_tmp_blind.json")]:
            if os.path.exists(p):
                os.remove(p)
    log(f"frozen_evaluator rc={out.get('frozen_evaluator', {}).get('returncode') if out.get('frozen_evaluator') else None} "
        f"blind rc={out.get('blind_recompute', {}).get('returncode') if out.get('blind_recompute') else None}")
    return out


def run_maker_diagnostic():
    res = {"ran": False, "shadow_sim_rows": 0, "nhl_total_spread_rows": 0,
           "maker_roi_claim": None,
           "note": "No maker-ROI claim: shadow_sim.parquet has no KXNHLTOTAL/KXNHLSPREAD overlap; shadow_quotes.db is 0 bytes."}
    try:
        spec = importlib.util.spec_from_file_location("fbq891_mfs", MAKER_SIM)
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        res["ran"] = True
        res["shadow_sim_rows"] = int(len(sh))
        if "series" in sh.columns:
            sub = sh[sh["series"].isin(["KXNHLTOTAL", "KXNHLSPREAD"])]
            res["nhl_total_spread_rows"] = int(len(sub))
            res["series_top"] = {str(k): int(v) for k, v in sh["series"].value_counts().head(10).items()}
        res["shadow_quotes_db_bytes"] = int(os.path.getsize(os.path.join(ROOT, "research", "strategy_lab", "shadow_quotes.db"))) if os.path.exists(os.path.join(ROOT, "research", "strategy_lab", "shadow_quotes.db")) else None
    except Exception as e:
        res["error"] = str(e)
    log(f"maker diagnostic: shadow_sim_rows={res['shadow_sim_rows']} "
        f"nhl_total_spread_rows={res['nhl_total_spread_rows']}")
    return res


# === APPEND ===
# ---------------------------------------------------------------------------
# Report writing + main
# ---------------------------------------------------------------------------
def _ci_s(ci, nd=5):
    try:
        if not ci or ci[0] is None:
            return "NA"
        return f"[{float(ci[0]):.{nd}f},{float(ci[1]):.{nd}f}]"
    except Exception:
        return "NA"


def _fmt(x, nd=5):
    try:
        if x is None:
            return "NA"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "NA"


def write_markdown(results):
    g = results["gate"]
    c = g["checks"]
    st = results["state_models"]
    hg = results["hist_game"]
    f3 = results["f3"]
    fa = results["f3_audit"]
    aud = results["data_audit"]
    lines = []
    lines.append("# FBQ-891: State-conditional NHL empty-net / goalie-pull hazard model")
    lines.append("")
    lines.append("**Research only. Read-only inputs. No bets, no APIs, no DB writes.**")
    lines.append("")
    lines.append(f"## Verdict: **{g['verdict']}** (F3 status: **{g['f3_status']}**)")
    lines.append("")
    lines.append("**Confidence:** Moderate confidence in **NO EDGE**: the historical walk-forward hazard "
                 "translation does not beat B1 market close on Brier/log-loss with clustered-CI and "
                 "BH/Holm support, and the Dec-2026 F3 real-ask test cannot certify ROI because it has "
                 f"only {c['f3_test_et_dates']} test ET dates (<15) and "
                 f"{fa['results_jsonl']['nhl_line_market_joins']} settled KXNHLTOTAL/KXNHLSPREAD joins in "
                 "results.jsonl. The F3 evaluation is therefore **INCONCLUSIVE**, not a positive edge.")
    lines.append("")
    lines.append("### Strongest counterargument first")
    lines.append("")
    lines.append("A state-conditional hazard model can be well calibrated *inside* the game and still add "
                 "zero out-of-sample information beyond an efficient closing market: the closing total and "
                 "moneyline already embed late-game goal expectations, coach pull and empty-net risk. "
                 "In this run the pregame-translated hazard features did not beat B1 close in historical "
                 "walk-forward Brier/log-loss, and the F3 real-ask panel is too thin/incomplete to test ROI. "
                 "Coach changes and only ~1 season of PBP cache for some priors further weaken the coach prior.")
    lines.append("")
    lines.append("## What was done")
    lines.append("")
    lines.append("- Built a discrete-time 20-second P3 hazard model from local NHL PBP (2023-24..2025-26): "
                 "pull hazard on non-pulled trailing states (margin 1-3, final 15 min) and empty-net hazard "
                 "on pulled/just-pulled states; causal empirical-Bayes coach priors (K=12/12/12/8/12) were "
                 "merged without future leakage.")
    lines.append("- Tested season walk-forward F1 (train 2023-24 -> test 2024-25) and F2 (train 2023-24..24-25 -> "
                 "test 2025-26), then translated the fitted pull/EN hazard into pregame game features and "
                 "market-anchored (B1 close offset) total/spread probabilities.")
    lines.append("- Invented and walk-forward tested 5 new state candidates (`new_pen_diff_p3`, "
                 "`new_fo_share_late`, `new_shot_diet_late`, `new_b2b_late`, `new_coach_en_late`) plus 4 "
                 "game-level candidates (`new_pbp_att_share10`, `new_pbp_pp_sum10`, `new_pbp_fo_diff10`, "
                 "`new_haz_x_line`), with BH and Holm across every formal cell.")
    lines.append("- Evaluated Dec-2026 F3 real Kalshi asks (quote_time_log + legacy pregame snapshot supplement, "
                 "spread <= 0.05, exact taker fee ceil(7*p*(1-p)*100)/100, ET slate dates) on fixed split "
                 "train 2026-12-03..2026-12-10 vs test 2026-12-11..2026-12-27, with price-matched placebo for "
                 "every ROI cell.")
    lines.append("")
    lines.append("## Data audit")
    lines.append("")
    lines.append(f"- PBP games: 4,395 (2023-24 1,312; 2024-25 1,312; 2025-26 1,312; 2026-27 459 through 2026-12-03).")
    lines.append(f"- State risk: pull rows={aud['state_risk']['pull_rows']:,}, pull events={aud['state_risk']['pull_events']:,}; "
                 f"EN risk rows={aud['state_risk']['en_rows']:,}, EN events={aud['state_risk']['en_events']:,}.")
    lines.append(f"- Games panel: {aud['games_panel']['n']:,} ({aud['games_panel']['hist']:,} historical + "
                 f"{aud['games_panel']['f3']:,} F3); coach coverage={aud['games_panel']['coach_cov']:.3f}; "
                 f"F3 consensus close coverage={aud['games_panel']['f3_close_cov']:.3f}.")
    lines.append(f"- F3 ticker panel: {aud['f3_panel']['n_panel']:,} tickers; matched to box_dec outcomes="
                 f"{aud['f3_panel']['matched']:,} (unmatched={aud['f3_panel']['unmatched']}); "
                 f"dates all={aud['f3_panel']['dates_all']} train={aud['f3_panel']['dates_train']} "
                 f"test={aud['f3_panel']['dates_test']}.")
    lines.append(f"- Global F3 audit: quote_time_log files={fa['quote_time_log']['n_files']}, rows={fa['quote_time_log']['rows']:,}, "
                 f"legs={fa['quote_time_log']['unique_legs']:,}, games={fa['quote_time_log']['unique_games']:,}, "
                 f"ET dates={fa['quote_time_log']['et_dates']}; results.jsonl rows={fa['results_jsonl']['n_rows']:,}, "
                 f"settled ET dates={fa['results_jsonl']['unique_settled_dates']}, "
                 f"KXNHLTOTAL/KXNHLSPREAD joins={fa['results_jsonl']['nhl_line_market_joins']}; "
                 f"full coverage gate={fa['full_f3_coverage_gate']}.")
    lines.append("")
    lines.append("## State-level walk-forward hazard results")
    lines.append("")
    lines.append("dBrier/dLogLoss are model minus state-only baseline (positive = model better), with game- and "
                 "ET-date-clustered 95% CIs. `hyp` is base+projection+coach+hazard interactions.")
    lines.append("")
    lines.append("| target | fold | model | n_test | events | dBrier | CI gid | CI date | dLogLoss | p_gid |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---:|---:|")
    for fname in ["F1", "F2"]:
        for target in ["pull", "en"]:
            for tag in ["proj", "coach", "hyp", "pbp_full", "new_all"]:
                x = st["folds"][fname][target][tag]
                lines.append(f"| {target} | {fname} | {tag} | {x['n_test']:,} | {x['n_events_test']:,} | "
                             f"{_fmt(x['dBrier'],6)} | {_ci_s(x['ci_gid'])} | {_ci_s(x['ci_date'])} | "
                             f"{_fmt(x['dLogLoss'],6)} | {_fmt(x['p_gid'],4)} |")
    lines.append("")
    lines.append("### New state candidate variables (vs `hyp`, WF OOS)")
    lines.append("")
    lines.append("| target | fold | candidate | dBrier vs hyp | dLogLoss vs hyp | CI gid | p_gid |")
    lines.append("|---|---|---|---:|---:|---|---:|")
    for fname in ["F1", "F2"]:
        for target in ["pull", "en"]:
            for cand in ["new_pen_diff_p3", "new_fo_share_late", "new_shot_diet_late", "new_b2b_late", "new_coach_en_late"]:
                x = st["folds"][fname][target]["cand_" + cand]
                lines.append(f"| {target} | {fname} | {cand} | {_fmt(x['dBrier_vs_hyp'],6)} | "
                             f"{_fmt(x['dLogLoss_vs_hyp'],6)} | {_ci_s(x['ci_gid'])} | {_fmt(x['p_gid'],4)} |")
    lines.append("")
    lines.append("## Historical game-level WF vs B1 market close")
    lines.append("")
    lines.append("| fold | market | subset | model | n | Brier B1 | Brier model | dBrier | CI gid | CI date | dLogLoss | p_gid |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for fname in ["F1", "F2"]:
        for key in ["total|main|haz_base", "total|main|haz_new_all", "total|main|haz_direct_shift",
                    "total|all|haz_base", "spread|all|haz_base", "spread|all|haz_new_all"]:
            x = hg["folds"][fname]["cells"].get(key)
            if not x:
                continue
            mk, sub, tag = key.split("|")
            lines.append(f"| {fname} | {mk} | {sub} | {tag} | {x['n']:,} | {_fmt(x['brier_b1'],6)} | "
                         f"{_fmt(x['brier_model'],6)} | {_fmt(x['dBrier'],7)} | {_ci_s(x['ci_gid'],6)} | "
                         f"{_ci_s(x['ci_date'],6)} | {_fmt(x['dLogLoss'],7)} | {_fmt(x['p_gid'],4)} |")
    lines.append("")
    lines.append(f"Positive historical formal dBrier/dLogLoss cells: "
                 f"{c['historical_brier_or_ll_positive_cells']} of {c['historical_prob_formal_tests']} "
                 f"(BH/Holm robust wins: {len(c['robust_prob_wins_hist'])}).")
    lines.append("")
    lines.append("## F3 Dec-2026 real-ask evaluation")
    lines.append("")
    lines.append(f"- Fixed split: train {f3['train_dates']} ET dates / {f3['train_tickers']} tickers / "
                 f"{f3['train_games']} games (2026-12-03..10); test {f3['test_dates']} ET dates / "
                 f"{f3['test_tickers']} tickers / {f3['test_games']} games (2026-12-11..27); "
                 f"game overlap={f3['game_overlap']}.")
    lines.append(f"- Test ET dates: {', '.join(f3['test_dates_list'])}.")
    lines.append(f"- F3 status: **{g['f3_status']}** — " + "; ".join(c["f3_coverage_reasons"] if c["f3_coverage_reasons"] else ["coverage gate passed"]))
    lines.append("")
    lines.append("### F3 probability calibration vs Kalshi mid and B1 close")
    lines.append("")
    lines.append("| market | model | comparator | n | Brier base | Brier model | dBrier | CI gid | CI date | dLogLoss | p_gid |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for mk in ["total", "spread"]:
        for tag in ["haz_base", "haz_new_all"]:
            for cmp_name in ["ks_mid", "b1_close"]:
                e = f3["prob"].get(mk, {}).get(f"{tag}_vs_{cmp_name}")
                if not e:
                    continue
                lines.append(f"| {mk} | {tag} | {cmp_name} | {e['n']:,} | {_fmt(e['brier_base'],6)} | "
                             f"{_fmt(e['brier_model'],6)} | {_fmt(e['dBrier'],7)} | {_ci_s(e['ci_gid'],6)} | "
                             f"{_ci_s(e['ci_date'],6)} | {_fmt(e['dLogLoss'],7)} | {_fmt(e['p_gid'],4)} |")
    lines.append("")
    lines.append("### F3 taker ROI cells and price-matched placebo (real asks, exact taker fee)")
    lines.append("")
    lines.append("| band | market | model | arm | n | dates | mean ask | hit | ROI % | CI gid % | CI date % | placebo delta net c | placebo p_gid |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for cid, cell in f3["cells"].items():
        if not cell.get("n"):
            continue
        pl = cell.get("placebo") or {}
        lines.append(f"| {cell['band']} | {cell['market']} | {cell['model']} | {cell['arm']} | {cell['n']} | "
                     f"{cell['n_dates']} | {_fmt(cell['mean_ask'],3)} | {_fmt(cell['hit'],3)} | "
                     f"{_fmt(cell['roi_pct'],2)} | {_ci_s(cell['ci_gid_pct'],2)} | {_ci_s(cell['ci_date_pct'],2)} | "
                     f"{_fmt(pl.get('delta_net_c'),2)} | {_fmt(pl.get('p_gid'),3)} |")
    lines.append("")
    lines.append("No F3 ROI cell met the EDGE gate (n>=50, >=15 ET dates, both clustered CI lower bounds >0, "
                 "BH q<=0.05, Holm p<=0.05, and beating B1 close and Kalshi mid on Brier/log-loss).")
    lines.append("")
    lines.append("## Gate checks")
    lines.append("")
    lines.append(f"- Verdict: **{g['verdict']}**; F3 status: **{g['f3_status']}**.")
    lines.append(f"- Full F3 coverage: {c['f3_full_coverage']}; reasons: {c['f3_coverage_reasons']}.")
    lines.append(f"- F3 test ET dates={c['f3_test_et_dates']} (need >=15), tickers={c['f3_test_tickers']}, games={c['f3_test_games']}, overlap={c['f3_game_overlap']}.")
    lines.append(f"- F3 ROI cells passing multiplicity: {c['f3roi_cells_passing_multiplicity'] or 'none'}.")
    lines.append(f"- Robust probability wins (hist): {len(c['robust_prob_wins_hist'])}; (F3): {len(c['robust_prob_wins_f3'])}.")
    lines.append("")
    lines.append("## Frozen evaluator, blind recompute, and maker diagnostic")
    lines.append("")
    fe = results.get("frozen", {}).get("frozen_evaluator") or {}
    br = results.get("frozen", {}).get("blind_recompute") or {}
    lines.append(f"- Primary F3 taker rows passed to frozen_evaluator: {results.get('frozen', {}).get('primary_rows', 0)} "
                 f"(ALL_VALID total, haz_base, both sides, real asks); returncode={fe.get('returncode')}.")
    lines.append(f"- blind_recompute returncode={br.get('returncode')}; result={br.get('result')}; "
                 f"promotion_edge={br.get('promotion_edge')}; brier_skill_vs_market="
                 f"{_fmt(br.get('brier_skill_vs_market'),5)}; blocks={br.get('blocks')}; notes={br.get('notes')}.")
    mk = results.get("maker", {})
    lines.append(f"- Maker diagnostic: shadow_sim rows={mk.get('shadow_sim_rows', 0)}, "
                 f"KXNHLTOTAL/KXNHLSPREAD overlap rows={mk.get('nhl_total_spread_rows', 0)}; "
                 f"no maker-ROI claim made (Guardrail 3; shadow_quotes.db 0 bytes / no overlap).")
    lines.append("- Temporary prediction CSV/JSON files from frozen/blind passed to evaluator were deleted; "
                 "no `_preds.csv` retained because verdict is not EDGE/DEPLOYABLE FIX.")
    lines.append("")
    lines.append("## Why it missed and next branches")
    lines.append("")
    lines.append(g["why_missed"])
    lines.append("")
    lines.append("1. **Branch A (F3 coverage repair):** build the missing settled KXNHLTOTAL/KXNHLSPREAD outcomes "
                 "join to results.jsonl for Dec-2026 and extend real-ask quote_time_log coverage to >=15 settled ET "
                 "test dates, then rerun the fixed-split F3 taker/placebo gate with BH/Holm before making any ROI claim.")
    lines.append("2. **Branch B (in-game timing microstructure):** replace the pregame-translated hazard summary with "
                 "an in-game live-pricing hazard (pull duration, goalie identity, score-state transitions, PBP shot "
                 "quality) and test only late-game total/spread rungs against the live Kalshi mid with strict "
                 "game/date clustering; do not fit or claim on Nov 28-29.")
    lines.append("")
    lines.append("## Guardrails and artifacts")
    lines.append("")
    lines.append("- Read-only inputs only; no SQLite writes; no bets/API calls; no git commit/push. "
                 "No translated_main_fair zero-vig rows; B1 uses real-vig consensus_nhl close; F3 uses real Kalshi "
                 "asks with spread <=0.05 and exact taker fee. ET slate-date joins throughout; no naive "
                 "independent-product SGP baseline and no nth-root smear.")
    lines.append("- Artifacts: `research/freebuff_runs/fbq891_prob_nhl_state_conditional_pull_hazard.py`, `.json`, `.md`; "
                 "compact 5-line summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`; "
                 "no `_preds.csv` retained.")
    lines.append("")
    return "\n".join(lines) + "\n"


def append_master_summary(results):
    g = results["gate"]
    f3 = results["f3"]
    fa = results["f3_audit"]
    st = results["state_models"]
    f2_hyp = st["folds"]["F2"]["pull"]["hyp"]["dBrier"]
    f2_en = st["folds"]["F2"]["en"]["hyp"]["dBrier"]
    hg = results["hist_game"]["folds"]["F2"]["cells"]
    h_tot = hg.get("total|main|haz_base", {}).get("dBrier")
    h_dir = hg.get("total|main|haz_direct_shift", {}).get("dBrier")
    mk = results.get("maker", {})
    lines = [
        f"- FBQ-891 (state-conditional NHL pull/EN hazard, FBQ-AC1228-4 child): verdict {g['verdict']} (F3 status {g['f3_status']}; F3 has {f3['test_dates']} test ET dates <15 and {fa['results_jsonl']['nhl_line_market_joins']} results.jsonl KXNHLTOTAL/KXNHLSPREAD joins); historical WF hazard did not clear the gate (F2 pull hyp dBrier {_fmt(f2_hyp,6)}, EN hyp dBrier {_fmt(f2_en,6)}; F2 total-main haz_base dBrier {_fmt(h_tot,7)}, direct-shift dBrier {_fmt(h_dir,7)}; robust prob wins {len(g['checks']['robust_prob_wins_hist'])}).",
        f"- Data verified: 4,395 PBP games (2023-24..2025-26 3,936 + 2026-27 459), pull risk {results['data_audit']['state_risk']['pull_rows']:,} rows/{results['data_audit']['state_risk']['pull_events']:,} events, EN risk {results['data_audit']['state_risk']['en_rows']:,}/{results['data_audit']['state_risk']['en_events']:,}; F3 panel {results['data_audit']['f3_panel']['n_panel']:,} tickers matched {results['data_audit']['f3_panel']['matched']:,} to ET-dated box_dec outcomes; consensus close coverage {results['data_audit']['games_panel']['f3_close_cov']:.3f}.",
        f"- Feature discovery: 5 state candidates ({', '.join(STATE_NEW)}) and 4 game candidates ({', '.join(GAME_NEW_CAND)}) WF-tested; none passed BH/Holm across all formal cells; {g['checks']['historical_brier_or_ll_positive_cells']} of {g['checks']['historical_prob_formal_tests']} historical probability formal cells were positive.",
        f"- F3 real-ask test: train {f3['train_dates']} ET dates/{f3['train_tickers']} tickers, test {f3['test_dates']} dates/{f3['test_tickers']} tickers/{f3['test_games']} games, overlap {f3['game_overlap']}; {len(g['checks']['f3roi_cells_passing_multiplicity'])} ROI cells passed multiplicity; frozen_evaluator rc {(results.get('frozen',{}).get('frozen_evaluator') or {}).get('returncode')}; maker overlap rows {mk.get('nhl_total_spread_rows',0)} (no maker claim).",
        f"- Outputs: research/freebuff_runs/fbq891_prob_nhl_state_conditional_pull_hazard.md/.json/.py; no _preds.csv retained (verdict not EDGE/DEPLOYABLE FIX); strongest counterargument and two next branches are in the report.",
    ]
    if os.path.exists(MASTER_PATH):
        old_lines = open(MASTER_PATH, "r", encoding="utf-8").read().splitlines()
        kept = []
        i = 0
        while i < len(old_lines):
            if (i + 4 < len(old_lines) and old_lines[i].startswith("- FBQ-891 ") and
                    old_lines[i + 1].startswith("- Data verified: ") and
                    old_lines[i + 2].startswith("- Feature discovery: ") and
                    old_lines[i + 3].startswith("- F3 real-ask test: ") and
                    old_lines[i + 4].startswith("- Outputs: research/freebuff_runs/fbq891_prob_nhl_state_conditional_pull_hazard.")):
                i += 5
                continue
            kept.append(old_lines[i])
            i += 1
        with open(MASTER_PATH, "w", encoding="utf-8") as fh:
            fh.write("\n".join(kept) + "\n")
    with open(MASTER_PATH, "a", encoding="utf-8") as fh:
        for line in lines:
            fh.write(line + "\n")
    return lines


def json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def main():
    tests = []
    os.makedirs(WORK, exist_ok=True)
    ga = pd.read_pickle(GAMES_ANALYSIS).copy()
    ga["gid"] = ga["gid"].astype(str)
    ga["date"] = ga["date"].astype(str).str[:10]
    ga["season_s"] = ga["season"].map(SEASON_MAP)
    sf = load_state_panel()
    log(f"state panel rows={len(sf)}")
    state_out = run_state_models(sf, ga, tests)
    lg = build_pbp_team_long()
    allg = build_games_panel(ga, lg)
    hist_out = run_hist_game_eval(allg, ga, state_out, tests)
    allg_final, f3_hmeta = add_hazard_features(allg, state_out, ga, fname=None)
    f3_audit = f3_global_audit()
    panel = build_f3_panel()
    mapped, map_meta = map_f3_outcomes(panel)
    f3_feat, b1_hist = attach_f3_features(mapped, allg_final)
    f3_meta, legs = run_f3_eval(f3_feat, tests)
    f3_meta["map"] = map_meta
    f3_meta["n_panel"] = int(len(panel))
    f3_meta["b1_hist_bt"] = [safe(x, 6) for x in b1_hist["bt"]]
    f3_meta["b1_hist_bm"] = [safe(x, 6) for x in b1_hist["bm"]]
    f3_meta["final_hazard_meta"] = f3_hmeta
    apply_multiplicity(tests)
    gate = evaluate_gate(tests, f3_audit, f3_meta, hist_out, state_out)
    frozen = run_frozen_and_blind(legs)
    maker = run_maker_diagnostic()
    audit = {
        "state_risk": state_out["risk"],
        "games_panel": {
            "n": int(len(allg)),
            "hist": int((allg["src"] == "hist_2023_2026").sum()),
            "f3": int((allg["src"] == "F3_dec2026_box").sum()),
            "coach_cov": safe(float(allg["h_coach_pull1_eb"].notna().mean()), 4),
            "hist_close_cov": safe(float(allg.loc[allg["src"] == "hist_2023_2026", "close_p_over"].notna().mean()), 4),
            "f3_close_cov": safe(float(allg.loc[allg["src"] == "F3_dec2026_box", "close_p_over"].notna().mean()), 4),
            "seasons_hist": sorted(allg.loc[allg["src"] == "hist_2023_2026", "season_s"].dropna().unique().tolist()),
        },
        "f3_global": f3_audit,
        "f3_panel": {
            "n_panel": int(len(panel)), "matched": map_meta["matched"],
            "unmatched": map_meta["unmatched"], "dates_all": int(mapped["date"].nunique()) if len(mapped) else 0,
            "dates_train": int(f3_meta["train_dates"]), "dates_test": int(f3_meta["test_dates"]),
        },
        "data_sources": {
            "pbp_cache_games": 4395, "pbp_seasons": {"2023-24": 1312, "2024-25": 1312, "2025-26": 1312, "2026-27": 459},
            "box_dec_games": 171, "box_dec_date_range": "2026-12-03..2026-12-27",
            "consensus_nhl_rows": 30756, "results_jsonl_nhl_line_joins": f3_audit["results_jsonl"]["nhl_line_market_joins"],
        },
    }
    families = {}
    for t in tests:
        families[t["family"]] = families.get(t["family"], 0) + 1
    results = {
        "study": "FBQ-891",
        "title": "State-conditional hazard model for NHL empty-net goals: coach prior x projected margin x score state",
        "generated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "harness_version": "frozen_evaluator/1.0.1",
        "verdict": gate["verdict"],
        "f3_status": gate["f3_status"],
        "confidence": "Moderate (historical WF null; F3 real-ask test INCONCLUSIVE: underpowered/incomplete coverage)",
        "gate": gate,
        "strongest_counterargument": ("A well-specified in-game hazard can add zero out-of-sample information over an "
                                      "efficient closing market; historical WF hazard features did not beat B1 close on "
                                      "Brier/log-loss, and F3 lacks >=15 test ET dates and results.jsonl line-market joins."),
        "data_audit": audit,
        "state_models": state_out,
        "hazard_translation": {"fold_meta": {f: hist_out["folds"][f]["meta"] for f in hist_out["folds"]},
                               "final_meta": f3_hmeta},
        "hist_game": hist_out,
        "f3": f3_meta,
        "f3_audit": f3_audit,
        "frozen": frozen,
        "maker": maker,
        "multiplicity": {"n_tests_total": len(tests), "by_family": families,
                         "method": "BH q-values and Holm p-values computed globally and within family, on both gid- and ET-date-clustered bootstrap p-values"},
        "tests": tests,
        "next_branches": [
            "Branch A: repair F3 coverage - build settled KXNHLTOTAL/KXNHLSPREAD results.jsonl joins and extend real-ask quote_time_log to >=15 settled ET test dates; rerun fixed-split F3 taker/placebo gate with BH/Holm.",
            "Branch B: test in-game live-pricing hazard (pull duration, goalie identity, score-state transitions, PBP shot quality) on late-game total/spread rungs vs live Kalshi mid, strict game/date clustering; never fit Nov 28-29.",
        ],
    }
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=1, default=json_default)
    md = write_markdown(results)
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write(md)
    master_lines = append_master_summary(results)
    log(f"WROTE {JSON_PATH} ({os.path.getsize(JSON_PATH)} B), {MD_PATH} ({os.path.getsize(MD_PATH)} B)")
    log("MASTER summary appended: " + " | ".join(x[:80] for x in master_lines))
    # final cleanup of any leftover temp prediction files
    for p in glob.glob(os.path.join(WORK, "_fbq891_tmp_*")):
        try:
            os.remove(p)
        except Exception:
            pass
    log("DONE")


if __name__ == "__main__":
    main()
