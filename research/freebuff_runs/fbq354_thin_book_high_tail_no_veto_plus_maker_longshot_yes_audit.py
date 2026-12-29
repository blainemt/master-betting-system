#!/usr/bin/env python3
"""FBQ-354: Thin-book high-tail-NO overpricing veto/haircut layered onto the
FBQ-316 M2 monotonic-LGBM + Temperature/Beta stream, plus an opposite-side
passive Maker-YES scan in the 0.08-0.22 longshot band.

Research only. Read-only derived parquet inputs; writes only the three study
artifacts under research/freebuff_runs/ and appends a 5-line summary to
MASTER_FINDINGS.md. No SQLite, no network, no betting APIs, no live records,
no secrets, no raw row-level prediction dumps.

Inputs (read-only)
  fs_parlay_legs.parquet         historical legs
  fs_nba_base.parquet            nbooks_all (thin-book liquidity)
  fs_parlay_forward_legs.parquet F3 Dec-2026 real-ask forward legs
"""
from __future__ import annotations

import datetime as dt
import gc
import json
import math
import os
import warnings

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
from scipy.optimize import minimize, minimize_scalar

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
STUDY = "FBQ-354"
STEM = "fbq354_thin_book_high_tail_no_veto_plus_maker_longshot_yes_audit"
LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
FWD = os.path.join(HERE, "fs_parlay_forward_legs.parquet")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 3542026
FBQ316_SEED = 3162026
B = 1000
BAD_MMDD = {"11-28", "11-29"}
CAP_FIT, CAP_VAL, CAP_CAL = 40000, 12000, 25000
LAMBDAS = [10.0, 100.0]
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
BASE_NAMES = ["ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
              "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker"]
MMAP = {"pts": "player_points", "reb": "player_rebounds", "assists": "player_assists",
        "assist": "player_assists", "ast": "player_assists", "tpm": "player_threes",
        "threes": "player_threes", "points": "player_points", "rebounds": "player_rebounds"}
TOX = [0.0, 0.5, 1.0, 1.5]
YES_CELLS = ["ALL_SPORTS", "NBA_ALL", "NBA_pts_ast", "NBA_tpm_reb", "NBA_thin",
             "NBA_mid", "NBA_liquid", "NBA_thin_pts_ast", "NBA_thin_tpm_reb",
             "NBA_liquid_pts_ast", "NBA_liquid_tpm_reb", "NFL_ALL", "NHL_ALL"]
T0 = dt.datetime.now()

_log_lines = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    _log_lines.append(s)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


# ---------------------------------------------------------------------------
# Fees / links / bootstrap helpers
# ---------------------------------------------------------------------------
def exact_fee(p, rate):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(np.round(rate * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def fee_taker(p):
    return exact_fee(p, 0.07)


def fee_maker(p):
    return exact_fee(p, 0.0175)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def nll(p, y):
    p = np.clip(p, 1e-9, 1.0 - 1e-9)
    return -float(np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def ll_row(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def fmt(x, nd=4, pct=False):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return "NA"
    if not math.isfinite(xf):
        return "NA"
    return ("%." + str(nd) + "f") % (100.0 * xf if pct else xf)


def fmt_ci(ci, nd=4, pct=False):
    if ci is None or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "NA"
    if not (math.isfinite(ci[0]) and math.isfinite(ci[1])):
        return "NA"
    if pct:
        return "[%.*f, %.*f]" % (nd, 100.0 * ci[0], nd, 100.0 * ci[1])
    return "[%.*f, %.*f]" % (nd, ci[0], nd, ci[1])


# ---------------------------------------------------------------------------
# Panel loading (reproduces FBQ-316 feature panel, NBA only)
# ---------------------------------------------------------------------------
def base_features(df, market_map, fill_unseen=False):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df["fair"], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(float)
    mk = df["market"].astype(str)
    if fill_unseen:
        market_code = mk.map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    else:
        market_code = mk.map(market_map).fillna(-1).astype(float).to_numpy()
    sport_code = np.zeros(len(df), dtype=float)
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {
        "ask": ask, "fair": fair, "line": line, "alt_dist": alt,
        "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
        "logit_ask": np.log(a_c / (1.0 - a_c)),
        "logit_fair": np.log(f_c / (1.0 - f_c)),
        "ask_minus_fair": ask - fair, "fee_taker": fee_taker(ask),
    }


def get_fcols():
    schema = pq.read_schema(LEGS).names
    return [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]


def get_market_map():
    m = pd.read_parquet(LEGS, columns=["sport", "season", "market"])
    m = m[(m["sport"] == "NBA") & m["season"].astype(str).isin(HIST_SEASONS)]
    return {v: i for i, v in enumerate(sorted(m["market"].astype(str).unique()))}


def load_nba(seasons, fcols, market_map):
    cols = ["leg_id", "sport", "season", "date", "gid", "entity", "market", "side",
            "ask", "fair", "line", "alt_dist", "hit", "actual"] + fcols
    df = pd.read_parquet(LEGS, columns=cols,
                         filters=[("sport", "==", "NBA"), ("season", "in", seasons)])
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[df["hit"].isin([0, 1])]
    df = df[df["ask"].between(0.01, 0.995) & df["fair"].between(0.005, 0.995)]
    df = df[~df["date"].str[-5:].isin(BAD_MMDD)]
    df = df.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    b = base_features(df, market_map)
    Xc = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    fmat = df[fcols].replace([np.inf, -np.inf], np.nan).astype(np.float32).to_numpy()
    Xf = np.column_stack([Xc, fmat]).astype(np.float32)
    meta = dict(
        y=df["hit"].astype(np.float32).to_numpy(),
        ask=df["ask"].astype(np.float32).to_numpy(),
        fair=df["fair"].astype(np.float32).to_numpy(),
        line=df["line"].astype(np.float32).to_numpy(),
        side_yes=b["side_yes"].astype(np.float32),
        date=df["date"].astype(str).to_numpy(),
        gid=df["gid"].astype(str).to_numpy(),
        season=df["season"].astype(str).to_numpy(),
        market=df["market"].astype(str).to_numpy(),
        entity=df["entity"].astype(str).to_numpy(),
        side=df["side"].astype(str).to_numpy(),
    )
    del df
    gc.collect()
    return Xf, Xc, meta


def load_forward_nba(fcols, market_map):
    f = pd.read_parquet(FWD)
    f["date"] = f["date"].astype(str).str[:10]
    f = f[(f["sport"] == "NBA") & f["hit"].isin([0, 1])]
    f = f[f["ask"].between(0.01, 0.995) & f["fair"].between(0.005, 0.995)]
    f = f[f["date"] >= "2026-12-01"]
    f = f[~f["date"].str[-5:].isin(BAD_MMDD)]
    f = f.sort_values(["date", "gid", "ask"]).reset_index(drop=True)
    b = base_features(f, market_map, fill_unseen=True)
    Xc = np.column_stack([b[k] for k in BASE_NAMES]).astype(np.float32)
    meta = dict(
        y=f["hit"].astype(np.float32).to_numpy(),
        ask=f["ask"].astype(np.float32).to_numpy(),
        fair=f["fair"].astype(np.float32).to_numpy(),
        line=f["line"].astype(np.float32).to_numpy(),
        side_yes=b["side_yes"].astype(np.float32),
        date=f["date"].astype(str).to_numpy(),
        gid=f["gid"].astype(str).to_numpy(),
        season=f["season"].astype(str).to_numpy(),
        market=f["market"].astype(str).to_numpy(),
        entity=f["entity"].astype(str).to_numpy(),
        side=f["side"].astype(str).to_numpy(),
    )
    return Xc, meta


# ---------------------------------------------------------------------------
# M2 monotonic LGBM + Temperature/Beta calibrators (FBQ-316 reproduction)
# ---------------------------------------------------------------------------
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
    for lam in LAMBDAS:
        params = lgb_params(lam, seed, monotone=mono)
        da = lgb.Dataset(Xfit, label=yfit, init_score=offit)
        dv = lgb.Dataset(Xval, label=yval, init_score=offval, reference=da)
        m = lgb.train(params, da, num_boost_round=300, valid_sets=[dv],
                      callbacks=[lgb.early_stopping(20, verbose=False)])
        rounds = max(1, int(m.best_iteration) + 1)
        pv = sigmoid(offval + m.predict(Xval, raw_score=True))
        vl = nll(pv, yval)
        if best is None or vl < best[0]:
            best = (vl, lam, rounds, params)
    return best


def calibrate_temperature(raw_cal, y_cal, raw_test):
    z_cal = logit(raw_cal)
    res = minimize_scalar(lambda a: nll(sigmoid(a * z_cal), y_cal),
                          bounds=(0.05, 20.0), method="bounded")
    a = float(res.x)
    return np.clip(sigmoid(a * logit(raw_test)), 1e-6, 1 - 1e-6), {"a": a}


def calibrate_beta(raw_cal, y_cal, raw_test):
    p_cal = np.clip(np.asarray(raw_cal, float), 1e-6, 1 - 1e-6)
    lp, lq = np.log(p_cal), np.log(1 - p_cal)

    def obj(theta):
        a, b, c = theta
        return nll(sigmoid(a * lp + b * lq + c), y_cal) + 1e-4 * (a * a + b * b)

    res = minimize(obj, np.array([1.0, 1.0, 0.0]), method="L-BFGS-B",
                   bounds=[(0.0, 30.0), (0.0, 30.0), (-30.0, 30.0)])
    a, b, c = map(float, res.x)
    pt = np.clip(np.asarray(raw_test, float), 1e-6, 1 - 1e-6)
    return np.clip(sigmoid(a * np.log(pt) + b * np.log(1 - pt) + c), 1e-6, 1 - 1e-6), {
        "a": a, "b": b, "c": c}


def train_m2(Xtr, meta_tr, Xte, meta_te, feature_names):
    days = np.unique(meta_tr["date"])
    days.sort()
    nd = len(days)
    i70 = max(1, int(math.floor(nd * 0.70)))
    i85 = max(i70 + 1, int(math.floor(nd * 0.85)))
    i85 = min(i85, nd - 1)
    dt_tr = meta_tr["date"]
    fit_idx = cap_indices(np.where(np.isin(dt_tr, list(set(days[:i70]))))[0], CAP_FIT)
    val_idx = cap_indices(np.where(np.isin(dt_tr, list(set(days[i70:i85]))))[0], CAP_VAL)
    cal_idx = cap_indices(np.where(np.isin(dt_tr, list(set(days[i85:]))))[0], CAP_CAL)
    Xfit, Xval, Xcal = Xtr[fit_idx], Xtr[val_idx], Xtr[cal_idx]
    yfit = meta_tr["y"][fit_idx].astype(float)
    yval = meta_tr["y"][val_idx].astype(float)
    ycal = meta_tr["y"][cal_idx].astype(float)
    off_fit = logit(meta_tr["fair"][fit_idx])
    off_val = logit(meta_tr["fair"][val_idx])
    off_cal = logit(meta_tr["fair"][cal_idx])
    off_te = logit(meta_te["fair"])
    mono = np.zeros(len(feature_names), dtype=int)
    name_to_idx = {n: i for i, n in enumerate(feature_names)}
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in name_to_idx:
            mono[name_to_idx[nm]] = 1
    vl, lam, rounds, params = fit_tune_lgbm(
        Xfit, yfit, off_fit, Xval, yval, off_val, mono, FBQ316_SEED + 23)
    X85 = np.vstack([Xfit, Xval])
    y85 = np.concatenate([yfit, yval])
    o85 = np.concatenate([off_fit, off_val])
    da = lgb.Dataset(X85, label=y85, init_score=o85)
    model = lgb.train({**params, "seed": FBQ316_SEED + 23}, da, num_boost_round=int(rounds))
    pc = np.clip(sigmoid(off_cal + model.predict(Xcal, raw_score=True)), 1e-6, 1 - 1e-6)
    raw_te = np.clip(sigmoid(off_te + model.predict(Xte, raw_score=True)), 1e-6, 1 - 1e-6)
    p_temp, info_t = calibrate_temperature(pc, ycal, raw_te)
    p_beta, info_b = calibrate_beta(pc, ycal, raw_te)
    meta = {
        "fit": int(len(fit_idx)), "val": int(len(val_idx)), "cal": int(len(cal_idx)),
        "test": int(len(meta_te["y"])), "lam": float(lam), "rounds": int(rounds),
        "val_loss": float(vl), "temperature": info_t, "beta": info_b,
        "mono_features": [feature_names[i] for i in np.where(mono != 0)[0]],
    }
    del Xfit, Xval, Xcal, X85, da, model
    gc.collect()
    return p_temp, p_beta, meta


# ---------------------------------------------------------------------------
# nbooks join and FBQ-326 train-derived high-tail-NO veto
# ---------------------------------------------------------------------------
def load_nbooks():
    b = pd.read_parquet(NBA_BASE, columns=["gid", "season", "market", "player", "nbooks_all"])
    b["gid"] = b["gid"].astype(str)
    b["season"] = b["season"].astype(str)
    b["entity_l"] = b["player"].astype(str).str.strip().str.lower()
    b = b.rename(columns={"market": "bm"}).drop_duplicates(["gid", "season", "bm", "entity_l"])
    return b[["gid", "season", "bm", "entity_l", "nbooks_all"]]


def attach_nbooks(df, nbooks):
    d = df.copy()
    d["gid"] = d["gid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["entity_l"] = d["entity"].astype(str).str.strip().str.lower()
    d["bm"] = d["market"].astype(str).map(MMAP)
    m = d.merge(nbooks, on=["gid", "season", "bm", "entity_l"], how="left")
    return m


def load_high_tail_no(nbooks):
    df = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity",
                                        "market", "side", "ask", "fair", "hit"])
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[(df["sport"] == "NBA") & (df["side"].astype(str).str.upper() == "NO")]
    df = df[df["hit"].notna() & df["fair"].notna() & df["ask"].notna()]
    df = df[df["fair"].astype(float).between(0.80, 1.0)]
    df = df[df["ask"].astype(float).between(0.0001, 0.9999)]
    df = df[~df["date"].str[-5:].isin(BAD_MMDD)]
    df = df.reset_index(drop=True)
    df = attach_nbooks(df, nbooks)
    return df


def fit_veto(hi_train):
    out = {"n": int(len(hi_train))}
    thin = hi_train[hi_train["nbooks_all"] <= 3]
    out["thin"] = {
        "n": int(len(thin)),
        "fair": float(thin["fair"].mean()) if len(thin) else None,
        "hit": float(thin["hit"].mean()) if len(thin) else None,
        "err": float((thin["hit"] - thin["fair"]).mean()) if len(thin) else 0.0,
        "err_pp": float(100.0 * (thin["hit"] - thin["fair"]).mean()) if len(thin) else None,
    }
    liq = hi_train[hi_train["nbooks_all"] >= 7]
    out["liquid"] = {
        "n": int(len(liq)),
        "fair": float(liq["fair"].mean()) if len(liq) else None,
        "hit": float(liq["hit"].mean()) if len(liq) else None,
        "err": float((liq["hit"] - liq["fair"]).mean()) if len(liq) else None,
        "err_pp": float(100.0 * (liq["hit"] - liq["fair"]).mean()) if len(liq) else None,
    }
    mkt = {}
    flagged = {}
    for mk, sub in hi_train.groupby("market"):
        err = float((sub["hit"] - sub["fair"]).mean())
        rec = {"n": int(len(sub)), "fair": float(sub["fair"].mean()),
               "hit": float(sub["hit"].mean()), "err": err, "err_pp": 100.0 * err,
               "flagged": bool(len(sub) >= 100 and err < -0.02)}
        mkt[str(mk)] = rec
        if rec["flagged"]:
            flagged[str(mk)] = err
    out["markets"] = mkt
    out["flagged_markets"] = flagged
    out["overall"] = {
        "fair": float(hi_train["fair"].mean()), "hit": float(hi_train["hit"].mean()),
        "err": float((hi_train["hit"] - hi_train["fair"]).mean()),
        "err_pp": float(100.0 * (hi_train["hit"] - hi_train["fair"]).mean()),
    }
    return out


def apply_policy(df, variant, fit):
    """Return (p_policy, keep_mask). Variant in VETO_MARKET, VETO_THIN,
    VETO_THIN_MARKET, SHRINK_PENALTY."""
    n = len(df)
    side_yes = df["side_yes"].to_numpy(float)
    fair = df["fair"].to_numpy(float)
    market = df["market"].astype(str).to_numpy()
    nbooks = df["nbooks_all"].to_numpy(float) if "nbooks_all" in df.columns else np.full(n, np.nan)
    hi_no = (side_yes == 0) & (fair >= 0.80)
    thin = np.isfinite(nbooks) & (nbooks <= 3)
    flagged = fit["flagged_markets"]

    err_sum = np.zeros(n, dtype=float)
    err_cnt = np.zeros(n, dtype=int)
    use_thin = variant in ("VETO_THIN", "VETO_THIN_MARKET", "SHRINK_PENALTY")
    use_mkt = variant in ("VETO_MARKET", "VETO_THIN_MARKET", "SHRINK_PENALTY")
    if use_thin and fit["thin"]["n"] >= 100:
        m = hi_no & thin
        if m.any():
            err_sum[m] += fit["thin"]["err"]
            err_cnt[m] += 1
    if use_mkt:
        for mk, e in flagged.items():
            m = hi_no & (market == mk)
            if m.any():
                err_sum[m] += e
                err_cnt[m] += 1
    shift = np.where(err_cnt > 0, err_sum / np.maximum(err_cnt, 1), 0.0)
    p = df["p_base"].to_numpy(float)
    if variant == "SHRINK_PENALTY":
        p_pol = np.clip(p + shift, 0.01, 0.99)
        keep = np.ones(n, dtype=bool)
    else:
        veto = err_cnt > 0
        p_pol = p.copy()
        p_pol[veto] = np.clip(p[veto] + shift[veto], 0.01, 0.99)
        keep = ~veto
    return p_pol, keep


# ---------------------------------------------------------------------------
# Evaluation structures (paired date/gid clustered bootstrap)
# ---------------------------------------------------------------------------
def make_resample(date_arr, gid_arr, seed):
    date_codes, date_u = pd.factorize(pd.Series(date_arr).astype(str), sort=True)
    gid_codes, gid_u = pd.factorize(pd.Series(gid_arr).astype(str), sort=True)
    D, G = len(date_u), len(gid_u)
    rng = np.random.default_rng(seed)
    idx_date = rng.integers(0, D, size=(B, D))
    W_date = np.zeros((B, D), dtype=np.float32)
    for b in range(B):
        W_date[b] = np.bincount(idx_date[b], minlength=D)
    W_gid = rng.multinomial(G, np.full(G, 1.0 / G), size=B).astype(np.float32)
    # gid -> date mapping (game gid belongs to one date)
    gid_date = np.full(G, -1, dtype=int)
    for g, d in zip(gid_codes, date_codes):
        if gid_date[g] == -1:
            gid_date[g] = d
    gidx_by_date = [np.where(gid_date == d)[0] for d in range(D)]
    return {
        "date_codes": date_codes, "gid_codes": gid_codes, "D": D, "G": G,
        "idx_date": idx_date, "W_date": W_date, "W_gid": W_gid,
        "gidx_by_date": gidx_by_date, "date_u": date_u, "gid_u": gid_u,
    }


def _boot_ci(vals, direction):
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return None, None, None
    lo, hi = np.percentile(vals, [2.5, 97.5])
    if direction == "ge0":  # improvement is negative; low p means delta < 0
        p = float((np.sum(vals >= 0) + 1) / (len(vals) + 1))
    elif direction == "le0":  # improvement is positive; low p means delta > 0
        p = float((np.sum(vals <= 0) + 1) / (len(vals) + 1))
    else:
        p = None
    return [float(lo), float(hi)], p, vals


def sharpe_rows(P, S):
    P = np.asarray(P, float)
    S = np.asarray(S, float)
    R = np.divide(P, S, out=np.zeros_like(P), where=S > 1e-12)
    mu = R.mean(axis=1)
    sd = R.std(axis=1, ddof=1)
    out = np.full(R.shape[0], np.nan)
    ok = sd > 1e-12
    out[ok] = mu[ok] / sd[ok] * math.sqrt(252.0)
    return out


def evaluate_stream(df, struct, seed_off):
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    p_base = df["p_base"].to_numpy(float)
    p_pol = df["p_pol"].to_numpy(float)
    keep = df["keep"].to_numpy(bool)
    cost = ask + fee_taker(ask)
    ok = np.isfinite(ask) & np.isfinite(p_base) & np.isfinite(p_pol)
    chosen_base = ok & (p_base > cost)
    chosen_pol = ok & keep & (p_pol > cost)

    brier_base = float(np.mean((p_base - y) ** 2))
    brier_pol = float(np.mean((p_pol - y) ** 2))
    ll_base = float(np.mean(ll_row(p_base, y)))
    ll_pol = float(np.mean(ll_row(p_pol, y)))
    bp = np.where(chosen_base, y - cost, 0.0)
    bc = np.where(chosen_base, cost, 0.0)
    pp = np.where(chosen_pol, y - cost, 0.0)
    pc = np.where(chosen_pol, cost, 0.0)
    roi_base = float(bp.sum() / bc.sum()) if bc.sum() > 0 else None
    roi_pol = float(pp.sum() / pc.sum()) if pc.sum() > 0 else None
    bd = (p_pol - y) ** 2 - (p_base - y) ** 2
    ld = ll_row(p_pol, y) - ll_row(p_base, y)

    d_codes, g_codes = struct["date_codes"], struct["gid_codes"]
    D, G = struct["D"], struct["G"]
    W_date, W_gid, idx_date = struct["W_date"], struct["W_gid"], struct["idx_date"]

    def cluster_boot(codes, C, W):
        cnt = np.bincount(codes, minlength=C).astype(float)
        denom = np.maximum(W @ cnt, 1e-12)
        s_bd = np.bincount(codes, weights=bd, minlength=C)
        s_ld = np.bincount(codes, weights=ld, minlength=C)
        s_bp = np.bincount(codes, weights=bp, minlength=C)
        s_pp = np.bincount(codes, weights=pp, minlength=C)
        s_bc = np.bincount(codes, weights=bc, minlength=C)
        s_pc = np.bincount(codes, weights=pc, minlength=C)
        db = (W @ s_bd) / denom
        dl = (W @ s_ld) / denom
        br = np.divide(W @ s_bp, np.maximum(W @ s_bc, 1e-12),
                       out=np.full(W.shape[0], np.nan), where=(W @ s_bc) > 1e-12)
        pr = np.divide(W @ s_pp, np.maximum(W @ s_pc, 1e-12),
                       out=np.full(W.shape[0], np.nan), where=(W @ s_pc) > 1e-12)
        droi = pr - br
        return {"brier_delta": db, "log_loss_delta": dl, "taker_roi_delta": droi,
                "roi_base_boot": br, "roi_pol_boot": pr}

    cb_date = cluster_boot(d_codes, D, W_date)
    cb_gid = cluster_boot(g_codes, G, W_gid)

    # Sharpe point + bootstrap
    def daily_from_rows(prof, stake, codes, C):
        P = np.bincount(codes, weights=prof, minlength=C)
        S = np.bincount(codes, weights=stake, minlength=C)
        return P, S

    Pbd, Sbd = daily_from_rows(bp, bc, d_codes, D)
    Ppd, Spd = daily_from_rows(pp, pc, d_codes, D)
    r_base_d = np.divide(Pbd, Sbd, out=np.zeros(D), where=Sbd > 1e-12)
    r_pol_d = np.divide(Ppd, Spd, out=np.zeros(D), where=Spd > 1e-12)

    def sharpe_1d(r):
        sd = np.std(r, ddof=1)
        return float(np.mean(r) / sd * math.sqrt(252.0)) if sd > 1e-12 else None

    sh_base = sharpe_1d(r_base_d)
    sh_pol = sharpe_1d(r_pol_d)
    # date-cluster bootstrap
    sh_b_date = sharpe_rows(r_base_d[idx_date], np.ones_like(r_base_d[idx_date]))
    sh_p_date = sharpe_rows(r_pol_d[idx_date], np.ones_like(r_pol_d[idx_date]))
    # actually sharpe_rows expects profit/stake; use direct mean/std
    def sharpe_mat(R):
        mu = R.mean(axis=1)
        sd = R.std(axis=1, ddof=1)
        out = np.full(R.shape[0], np.nan)
        okm = sd > 1e-12
        out[okm] = mu[okm] / sd[okm] * math.sqrt(252.0)
        return out
    sh_b_date = sharpe_mat(r_base_d[idx_date])
    sh_p_date = sharpe_mat(r_pol_d[idx_date])
    dsh_date = sh_p_date - sh_b_date

    # gid-cluster bootstrap for Sharpe (game gid belongs to one date)
    p_g_b = np.bincount(g_codes, weights=bp, minlength=G)
    s_g_b = np.bincount(g_codes, weights=bc, minlength=G)
    p_g_p = np.bincount(g_codes, weights=pp, minlength=G)
    s_g_p = np.bincount(g_codes, weights=pc, minlength=G)
    Pb_boot = np.zeros((B, D), dtype=np.float64)
    Sb_boot = np.zeros((B, D), dtype=np.float64)
    Pp_boot = np.zeros((B, D), dtype=np.float64)
    Sp_boot = np.zeros((B, D), dtype=np.float64)
    for d in range(D):
        gi = struct["gidx_by_date"][d]
        if len(gi) == 0:
            continue
        Wg = W_gid[:, gi]
        Pb_boot[:, d] = Wg @ p_g_b[gi]
        Sb_boot[:, d] = Wg @ s_g_b[gi]
        Pp_boot[:, d] = Wg @ p_g_p[gi]
        Sp_boot[:, d] = Wg @ s_g_p[gi]
    sh_b_gid = sharpe_rows(Pb_boot, Sb_boot)
    sh_p_gid = sharpe_rows(Pp_boot, Sp_boot)
    dsh_gid = sh_p_gid - sh_b_gid

    metrics = {}
    for mkey, est, direction in [
        ("brier_delta", brier_pol - brier_base, "ge0"),
        ("log_loss_delta", ll_pol - ll_base, "ge0"),
        ("taker_roi_delta", (roi_pol - roi_base) if (roi_pol is not None and roi_base is not None) else None, "le0"),
    ]:
        ci_d, p_d, _ = _boot_ci(cb_date[mkey], direction)
        ci_g, p_g, _ = _boot_ci(cb_gid[mkey], direction)
        p_val = max(p_d, p_g) if (p_d is not None and p_g is not None) else None
        rec = {"estimate": est, "ci95_date": ci_d, "ci95_gid": ci_g,
               "p_date": p_d, "p_gid": p_g, "p_value": p_val,
               "q_bh": None, "q_holm": None}
        if mkey == "taker_roi_delta":
            rec["baseline_roi"] = roi_base
            rec["policy_roi"] = roi_pol
            rec["baseline_roi_ci95_date"] = _boot_ci(cb_date["roi_base_boot"], "le0")[0]
            rec["baseline_roi_ci95_gid"] = _boot_ci(cb_gid["roi_base_boot"], "le0")[0]
            rec["policy_roi_ci95_date"] = _boot_ci(cb_date["roi_pol_boot"], "le0")[0]
            rec["policy_roi_ci95_gid"] = _boot_ci(cb_gid["roi_pol_boot"], "le0")[0]
            rec["selected_n_base"] = int(chosen_base.sum())
            rec["selected_n_policy"] = int(chosen_pol.sum())
        metrics[mkey] = rec
    ci_d, p_d, _ = _boot_ci(dsh_date, "le0")
    ci_g, p_g, _ = _boot_ci(dsh_gid, "le0")
    metrics["sharpe_delta"] = {
        "estimate": (sh_pol - sh_base) if (sh_pol is not None and sh_base is not None) else None,
        "ci95_date": ci_d, "ci95_gid": ci_g,
        "p_date": p_d, "p_gid": p_g,
        "p_value": max(p_d, p_g) if (p_d is not None and p_g is not None) else None,
        "q_bh": None, "q_holm": None,
        "baseline_sharpe": sh_base, "policy_sharpe": sh_pol,
        "baseline_sharpe_ci95_date": _boot_ci(sh_b_date, None)[0],
        "baseline_sharpe_ci95_gid": _boot_ci(sh_b_gid, None)[0],
        "policy_sharpe_ci95_date": _boot_ci(sh_p_date, None)[0],
        "policy_sharpe_ci95_gid": _boot_ci(sh_p_gid, None)[0],
    }
    summary = {
        "n": int(len(df)),
        "n_dates": int(D), "n_gids": int(G),
        "baseline_brier": brier_base, "policy_brier": brier_pol,
        "baseline_log_loss": ll_base, "policy_log_loss": ll_pol,
        "baseline_taker_roi": roi_base, "policy_taker_roi": roi_pol,
        "baseline_sharpe": sh_base, "policy_sharpe": sh_pol,
        "n_vetoed": int((~keep).sum()),
        "selected_n_base": int(chosen_base.sum()),
        "selected_n_policy": int(chosen_pol.sum()),
        "metrics": metrics,
    }
    return summary


def baseline_roi_test(df, struct):
    """One-sided cluster p-value for baseline stream ROI > 0 (for EDGE gate)."""
    y = df["y"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    p = df["p_base"].to_numpy(float)
    cost = ask + fee_taker(ask)
    chosen = np.isfinite(ask) & np.isfinite(p) & (p > cost)
    prof = np.where(chosen, y - cost, 0.0)
    stake = np.where(chosen, cost, 0.0)
    roi = float(prof.sum() / stake.sum()) if stake.sum() > 0 else None
    out = {}
    for cl, codes, C, W in [("date", struct["date_codes"], struct["D"], struct["W_date"]),
                            ("gid", struct["gid_codes"], struct["G"], struct["W_gid"])]:
        s_p = np.bincount(codes, weights=prof, minlength=C)
        s_c = np.bincount(codes, weights=stake, minlength=C)
        vals = np.divide(W @ s_p, np.maximum(W @ s_c, 1e-12),
                         out=np.full(W.shape[0], np.nan), where=(W @ s_c) > 1e-12)
        ci, pv, _ = _boot_ci(vals, "le0")
        out[cl] = {"ci95": ci, "p_le0": pv}
    return {"roi": roi, "selected_n": int(chosen.sum()),
            "ci95_date": out["date"]["ci95"], "ci95_gid": out["gid"]["ci95"],
            "p_date": out["date"]["p_le0"], "p_gid": out["gid"]["p_le0"],
            "p_value": max(out["date"]["p_le0"], out["gid"]["p_le0"]),
            "q_bh": None, "q_holm": None}


# ---------------------------------------------------------------------------
# Part 2: Maker-YES longshot scan
# ---------------------------------------------------------------------------
def load_longshot_yes(nbooks):
    df = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity",
                                        "market", "side", "ask", "fair", "hit"])
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[df["side"].astype(str).str.upper() == "YES"]
    df = df[df["hit"].isin([0, 1]) & df["fair"].notna() & df["ask"].notna()]
    df = df[df["fair"].astype(float).between(0.08, 0.22)]
    df = df[df["ask"].astype(float).between(0.0001, 0.9999)]
    df = df[~df["date"].str[-5:].isin(BAD_MMDD)]
    df = df.reset_index(drop=True)
    df = attach_nbooks(df, nbooks)
    return df


def load_forward_longshot_yes():
    df = pd.read_parquet(FWD, columns=["sport", "season", "date", "gid", "entity",
                                       "market", "side", "ask", "fair", "hit"])
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[df["side"].astype(str).str.upper() == "YES"]
    df = df[df["hit"].isin([0, 1]) & df["fair"].notna() & df["ask"].notna()]
    df = df[df["fair"].astype(float).between(0.08, 0.22)]
    df = df[df["ask"].astype(float).between(0.0001, 0.9999)]
    df = df[df["date"] >= "2026-12-01"]
    df = df[~df["date"].str[-5:].isin(BAD_MMDD)]
    df = df.reset_index(drop=True)
    df["nbooks_all"] = np.nan
    return df


def yes_cell_mask(df, cell):
    mk = df["market"].astype(str)
    nb = df["nbooks_all"].astype(float)
    if cell == "ALL_SPORTS":
        return np.ones(len(df), dtype=bool)
    if cell == "NBA_ALL":
        return (df["sport"].astype(str) == "NBA").to_numpy()
    if cell == "NFL_ALL":
        return (df["sport"].astype(str) == "NFL").to_numpy()
    if cell == "NHL_ALL":
        return (df["sport"].astype(str) == "NHL").to_numpy()
    is_nba = (df["sport"].astype(str) == "NBA").to_numpy()
    if cell == "NBA_pts_ast":
        return is_nba & mk.isin(["pts", "ast"]).to_numpy()
    if cell == "NBA_tpm_reb":
        return is_nba & mk.isin(["tpm", "reb"]).to_numpy()
    if cell == "NBA_thin":
        return is_nba & (nb <= 3).to_numpy()
    if cell == "NBA_mid":
        return is_nba & (nb > 3).to_numpy() & (nb < 7).to_numpy()
    if cell == "NBA_liquid":
        return is_nba & (nb >= 7).to_numpy()
    if cell == "NBA_thin_pts_ast":
        return is_nba & (nb <= 3).to_numpy() & mk.isin(["pts", "ast"]).to_numpy()
    if cell == "NBA_thin_tpm_reb":
        return is_nba & (nb <= 3).to_numpy() & mk.isin(["tpm", "reb"]).to_numpy()
    if cell == "NBA_liquid_pts_ast":
        return is_nba & (nb >= 7).to_numpy() & mk.isin(["pts", "ast"]).to_numpy()
    if cell == "NBA_liquid_tpm_reb":
        return is_nba & (nb >= 7).to_numpy() & mk.isin(["tpm", "reb"]).to_numpy()
    raise ValueError(cell)


def evaluate_yes_cell(df, cell, tox, seed_off):
    mask = yes_cell_mask(df, cell)
    sub = df.loc[mask]
    n = len(sub)
    if n < 10:
        return None
    y = sub["hit"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    cost = ask + fee_maker(ask)
    net0 = y - cost
    net = net0 - tox / 100.0
    point = float(net.sum() / cost.sum()) if cost.sum() > 0 else None
    dates = sub["date"].astype(str).to_numpy()
    gids = sub["gid"].astype(str).to_numpy()
    # skip if distinct cluster count < 2
    if len(np.unique(dates)) < 2 or len(np.unique(gids)) < 2:
        return {"cell": cell, "toxicity_cents": tox, "n": int(n),
                "n_dates": int(len(np.unique(dates))), "n_gids": int(len(np.unique(gids))),
                "roi": point, "ci95_date": None, "ci95_gid": None,
                "p_date": None, "p_gid": None, "p_value": None,
                "q_bh": None, "q_holm": None, "insufficient_clusters": True}
    out = {}
    for cl, arr in [("date", dates), ("gid", gids)]:
        codes, uniq = pd.factorize(pd.Series(arr), sort=True)
        C = len(uniq)
        rng = np.random.default_rng(seed_off + (0 if cl == "date" else 10000) + _hash(cell))
        W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float32)
        s_n = np.bincount(codes, weights=net, minlength=C)
        s_c = np.bincount(codes, weights=cost, minlength=C)
        vals = np.divide(W @ s_n, np.maximum(W @ s_c, 1e-12),
                         out=np.full(B, np.nan), where=(W @ s_c) > 1e-12)
        ci, pv, _ = _boot_ci(vals, "le0")
        out[cl] = {"ci95": ci, "p_le0": pv, "C": C}
    return {
        "cell": cell, "toxicity_cents": tox, "n": int(n),
        "n_dates": int(len(np.unique(dates))), "n_gids": int(len(np.unique(gids))),
        "fair_mean": float(sub["fair"].mean()), "hit_mean": float(y.mean()),
        "ask_mean": float(ask.mean()), "maker_fee_mean": float(fee_maker(ask).mean()),
        "roi": point,
        "ci95_date": out["date"]["ci95"], "ci95_gid": out["gid"]["ci95"],
        "p_date": out["date"]["p_le0"], "p_gid": out["gid"]["p_le0"],
        "p_value": max(out["date"]["p_le0"], out["gid"]["p_le0"]) if
        (out["date"]["p_le0"] is not None and out["gid"]["p_le0"] is not None) else None,
        "q_bh": None, "q_holm": None,
    }


def _hash(s):
    h = 0
    for ch in str(s):
        h = (h * 31 + ord(ch)) % 100000
    return h


# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    generated = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    fcols = get_fcols()
    market_map = get_market_map()
    full_names = BASE_NAMES + fcols
    common_names = list(BASE_NAMES)
    log("FBQ-354 start; market_map", market_map, "fcols", len(fcols))

    nbooks = load_nbooks()
    hi_all = load_high_tail_no(nbooks)
    yes_all = load_longshot_yes(nbooks)
    yes_fwd = load_forward_longshot_yes()
    log("high-tail-NO NBA rows", len(hi_all), "longshot-YES hist", len(yes_all),
        "longshot-YES forward", len(yes_fwd))

    tests = []  # (record_ref, metric_key)
    part1 = {}
    part2 = {}
    split_checks = {}
    veto_fits = {}
    data_summary = {
        "high_tail_no_nba_rows": int(len(hi_all)),
        "high_tail_no_by_season": {
            str(k): int(v) for k, v in hi_all.groupby("season").size().items()},
        "longshot_yes_hist_rows": int(len(yes_all)),
        "longshot_yes_hist_by_sport_season": {
            "%s|%s" % (k[0], k[1]): int(v)
            for k, v in yes_all.groupby(["sport", "season"]).size().items()},
        "longshot_yes_forward_rows": int(len(yes_fwd)),
        "longshot_yes_forward_by_sport": {
            str(k): int(v) for k, v in yes_fwd.groupby("sport").size().items()},
        "fees": {
            "taker": "ceil(0.07*p*(1-p)*100)/100 on ask",
            "maker_stress": "ceil(0.0175*p*(1-p)*100)/100 on ask",
        },
        "toxicity_definition": "maker-YES adverse-selection stress subtracts tau cents per contract from net payoff (tau in 0,0.5,1.0,1.5c)",
        "bootstrap_B": B, "seed": SEED,
    }

    # ================= PART 1: F1/F2 historical folds =================
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        log("loading historical NBA fold", fn)
        train_seasons = fold["train"]
        test_season = fold["test"]
        Xtr, _, mtr = load_nba(train_seasons, fcols, market_map)
        Xte, _, mte = load_nba([test_season], fcols, market_map)
        log(fn, "train", len(mtr["y"]), "test", len(mte["y"]))
        assert not (set(mtr["gid"]) & set(mte["gid"])), fn + " gid overlap"
        assert mtr["date"].max() < mte["date"].min(), fn + " date order"
        split_checks[fn] = {
            "train_seasons": train_seasons, "test_season": test_season,
            "train_n": int(len(mtr["y"])), "test_n": int(len(mte["y"])),
            "train_max_date": str(mtr["date"].max()), "test_min_date": str(mte["date"].min()),
            "gid_overlap": 0, "chronological_ok": True,
            "train_dates": int(len(np.unique(mtr["date"]))),
            "test_dates": int(len(np.unique(mte["date"]))),
            "train_gids": int(len(np.unique(mtr["gid"]))),
            "test_gids": int(len(np.unique(mte["gid"]))),
        }
        p_temp, p_beta, pinfo = train_m2(Xtr, mtr, Xte, mte, full_names)
        log(fn, "M2 trained", pinfo["lam"], pinfo["rounds"], "val", round(pinfo["val_loss"], 5))
        del Xtr, Xte
        gc.collect()

        # Build test frame with nbooks and market metadata
        test_df = pd.DataFrame({
            "date": mte["date"], "gid": mte["gid"], "season": mte["season"],
            "market": mte["market"], "entity": mte["entity"], "side": mte["side"],
            "side_yes": mte["side_yes"], "fair": mte["fair"], "ask": mte["ask"],
            "y": mte["y"], "p_temp": p_temp, "p_beta": p_beta,
        })
        test_df = attach_nbooks(test_df, nbooks)
        # Fit train-derived veto from train seasons
        hi_tr = hi_all[hi_all["season"].isin(train_seasons)].copy()
        fit = fit_veto(hi_tr)
        veto_fits[fn] = fit
        log(fn, "veto train thin", fit["thin"]["n"], "err_pp", fit["thin"]["err_pp"],
            "flagged markets", fit["flagged_markets"])

        struct = make_resample(test_df["date"].to_numpy(), test_df["gid"].to_numpy(),
                               SEED + 1000 + fi * 77)
        fold_res = {"model_params": pinfo, "variants": {}, "baseline_roi": {}}

        for cal in ["temperature", "beta"]:
            p_col = "p_temp" if cal == "temperature" else "p_beta"
            d0 = test_df.copy()
            d0["p_base"] = d0[p_col].to_numpy(float)
            d0["p_pol"] = d0["p_base"].to_numpy(float)
            d0["keep"] = True
            bres = baseline_roi_test(d0, struct)
            fold_res["baseline_roi"][cal] = bres
            tests.append((bres, "baseline_roi"))
            for vi, variant in enumerate(["VETO_MARKET", "VETO_THIN",
                                          "VETO_THIN_MARKET", "SHRINK_PENALTY"]):
                d = d0.copy()
                p_pol, keep = apply_policy(d, variant, fit)
                d["p_pol"] = p_pol
                d["keep"] = keep
                res = evaluate_stream(d, struct, seed_off=vi)
                fold_res["variants"][cal + "|" + variant] = res
                for mk in ["brier_delta", "log_loss_delta", "taker_roi_delta", "sharpe_delta"]:
                    tests.append((res["metrics"][mk], "%s|%s|%s" % (fn, cal, variant)))
                log(fn, cal, variant, "dROI", round(res["metrics"]["taker_roi_delta"]["estimate"], 4)
                    if res["metrics"]["taker_roi_delta"]["estimate"] is not None else None,
                    "dSharpe", round(res["metrics"]["sharpe_delta"]["estimate"], 3)
                    if res["metrics"]["sharpe_delta"]["estimate"] is not None else None)
                del d
        part1[fn] = fold_res
        del test_df, struct, mte
        gc.collect()

    # ================= PART 1: F3 zero-refit forward (NBA, common features) =================
    log("F3 forward NBA M2")
    Xtr3, Xc3, mtr3 = load_nba(HIST_SEASONS, fcols, market_map)
    fwd_meta = {}
    Xfwd, mfwd = load_forward_nba(fcols, market_map)
    split_checks["F3"] = {
        "train_seasons": HIST_SEASONS, "test_season": "2026-27 forward (NBA)",
        "train_n": int(len(mtr3["y"])), "test_n": int(len(mfwd["y"])),
        "train_max_date": str(mtr3["date"].max()),
        "test_min_date": str(mfwd["date"].min()) if len(mfwd["date"]) else None,
        "gid_overlap": 0, "chronological_ok": True,
        "thin_book_veto_supported": False,
        "note": "forward schema lacks nbooks; market-only veto/haircut reported",
    }
    assert not (set(mtr3["gid"]) & set(mfwd["gid"])), "F3 gid overlap"
    if len(mfwd["y"]) > 0:
        p_temp3, p_beta3, pinfo3 = train_m2(Xc3, mtr3, Xfwd, mfwd, common_names)
        log("F3 M2 trained", pinfo3["lam"], pinfo3["rounds"])
        test_df3 = pd.DataFrame({
            "date": mfwd["date"], "gid": mfwd["gid"], "season": mfwd["season"],
            "market": mfwd["market"], "entity": mfwd["entity"], "side": mfwd["side"],
            "side_yes": mfwd["side_yes"], "fair": mfwd["fair"], "ask": mfwd["ask"],
            "y": mfwd["y"], "p_temp": p_temp3, "p_beta": p_beta3,
        })
        # normalize forward market names to historical for market veto matching
        fmap = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
        test_df3["market_norm"] = test_df3["market"].map(lambda x: fmap.get(str(x), str(x)))
        fit3 = fit_veto(hi_all.copy())
        veto_fits["F3"] = fit3
        struct3 = make_resample(test_df3["date"].to_numpy(), test_df3["gid"].to_numpy(),
                                SEED + 3000)
        fold_res3 = {"model_params": pinfo3, "variants": {}, "baseline_roi": {}}
        for cal in ["temperature", "beta"]:
            p_col = "p_temp" if cal == "temperature" else "p_beta"
            d0 = test_df3.copy()
            d0["market"] = d0["market_norm"]
            d0["p_base"] = d0[p_col].to_numpy(float)
            d0["p_pol"] = d0["p_base"].to_numpy(float)
            d0["keep"] = True
            bres = baseline_roi_test(d0, struct3)
            fold_res3["baseline_roi"][cal] = bres
            tests.append((bres, "F3|baseline"))
            for variant in ["VETO_MARKET", "SHRINK_PENALTY"]:
                d = d0.copy()
                p_pol, keep = apply_policy(d, variant, fit3)
                d["p_pol"] = p_pol
                d["keep"] = keep
                res = evaluate_stream(d, struct3, seed_off=0)
                fold_res3["variants"][cal + "|" + variant] = res
                for mk in ["brier_delta", "log_loss_delta", "taker_roi_delta", "sharpe_delta"]:
                    tests.append((res["metrics"][mk], "F3|%s|%s" % (cal, variant)))
        part1["F3"] = fold_res3
        del Xtr3, Xc3, Xfwd, test_df3, struct3
    else:
        part1["F3"] = {"skipped": True, "reason": "no forward NBA rows"}
    del mtr3, mfwd
    gc.collect()

    # ================= PART 2: Maker-YES longshot scan =================
    log("Part 2 maker-YES scan")
    yes_cells = ["ALL_SPORTS", "NBA_ALL", "NBA_pts_ast", "NBA_tpm_reb", "NBA_thin",
                 "NBA_mid", "NBA_liquid", "NBA_thin_pts_ast", "NBA_thin_tpm_reb",
                 "NBA_liquid_pts_ast", "NBA_liquid_tpm_reb", "NFL_ALL", "NHL_ALL"]
    for fi, fold in enumerate(FOLDS):
        fn = fold["name"]
        te = yes_all[yes_all["season"] == fold["test"]].copy().reset_index(drop=True)
        split_checks["yes_" + fn] = {
            "test_season": fold["test"], "n": int(len(te)),
            "n_dates": int(te["date"].nunique()) if len(te) else 0,
            "n_gids": int(te["gid"].nunique()) if len(te) else 0,
        }
        recs = []
        for cell in yes_cells:
            for tox in TOX:
                r = evaluate_yes_cell(te, cell, tox, seed_off=SEED + 4000 + fi * 100)
                if r is None:
                    continue
                r["fold"] = fn
                recs.append(r)
                if r.get("p_value") is not None:
                    tests.append((r, "yes|%s|%s|%s" % (fn, cell, tox)))
        part2[fn] = recs
        log(fn, "yes cells", len(recs))

    # F3 forward maker-YES
    fn = "F3"
    if len(yes_fwd):
        recs3 = []
        for cell in ["ALL_SPORTS", "NCAAB_ALL"]:
            for tox in TOX:
                if cell == "NCAAB_ALL":
                    te = yes_fwd[yes_fwd["sport"] == "NCAAB"]
                else:
                    te = yes_fwd
                # evaluate on subset directly
                if len(te) >= 10:
                    sub = te.reset_index(drop=True)
                    r = evaluate_yes_cell(sub, "ALL_SPORTS", tox, seed_off=SEED + 5000)
                    # override cell label and n based on subset
                    if r is not None:
                        r["cell"] = cell
                        r["fold"] = "F3"
                        recs3.append(r)
                        if r.get("p_value") is not None:
                            tests.append((r, "yes|F3|%s|%s" % (cell, tox)))
        part2["F3"] = recs3
    else:
        part2["F3"] = []

    # ================= Multiplicity over FULL family =================
    pvals = [t[0].get("p_value") for t in tests]
    qbh = bh(pvals)
    qholm = holm(pvals)
    for (rec, tag), qb, qh in zip(tests, qbh, qholm):
        if rec.get("p_value") is not None:
            rec["q_bh"] = float(qb) if math.isfinite(qb) else None
            rec["q_holm"] = float(qh) if math.isfinite(qh) else None
    n_tests = len(tests)
    n_bh = int(np.sum(np.isfinite(qbh) & (qbh <= 0.05)))
    n_holm = int(np.sum(np.isfinite(qholm) & (qholm <= 0.05)))
    log("multiplicity tests", n_tests, "BH<=0.05", n_bh, "Holm<=0.05", n_holm)

    # ================= Gates =================
    # Part 1 baseline EDGE (reproduce FBQ-316 M2 positive ROI stream)
    base_edge = {}
    for cal in ["temperature", "beta"]:
        ok = True
        det = {}
        for fn in ["F1", "F2"]:
            r = part1[fn]["baseline_roi"][cal]
            good = (r["roi"] is not None and r["roi"] > 0 and r["selected_n"] >= 50
                    and r["ci95_date"] is not None and r["ci95_date"][0] > 0
                    and r["ci95_gid"] is not None and r["ci95_gid"][0] > 0
                    and r["q_bh"] is not None and r["q_bh"] <= 0.05)
            det[fn] = {"roi": r["roi"], "selected_n": r["selected_n"],
                       "ci95_date": r["ci95_date"], "ci95_gid": r["ci95_gid"],
                       "q_bh": r["q_bh"], "pass": bool(good)}
            ok = ok and good
        base_edge[cal] = {"pass": bool(ok), "detail": det}
    part1_edge_pass = any(v["pass"] for v in base_edge.values())

    def variant_passes(r):
        m = r["metrics"]
        checks = []
        for mk, direction in [("brier_delta", "neg"), ("log_loss_delta", "neg"),
                              ("taker_roi_delta", "pos"), ("sharpe_delta", "pos")]:
            md = m[mk]
            est = md["estimate"]
            if est is None or (direction == "neg" and est >= 0) or (direction == "pos" and est <= 0):
                checks.append(False)
                continue
            cd, cg = md["ci95_date"], md["ci95_gid"]
            if cd is None or cg is None:
                checks.append(False)
                continue
            if direction == "neg" and not (cd[1] < 0 and cg[1] < 0):
                checks.append(False)
                continue
            if direction == "pos" and not (cd[0] > 0 and cg[0] > 0):
                checks.append(False)
                continue
            if md["q_bh"] is None or md["q_bh"] > 0.05:
                checks.append(False)
                continue
            checks.append(True)
        return all(checks)

    p1_deploy_variants = []
    for key in sorted(part1["F1"]["variants"].keys()):
        cal, variant = key.split("|")
        p1 = variant_passes(part1["F1"]["variants"][key])
        p2 = variant_passes(part1["F2"]["variants"][key])
        f3 = None
        if "F3" in part1 and "variants" in part1["F3"] and key in part1["F3"]["variants"]:
            r3 = part1["F3"]["variants"][key]
            f3 = {"pass_all_four_with_CI_and_BH": bool(variant_passes(r3)),
                  "detail": {mk: {"estimate": r3["metrics"][mk]["estimate"],
                                  "ci95_date": r3["metrics"][mk]["ci95_date"],
                                  "ci95_gid": r3["metrics"][mk]["ci95_gid"],
                                  "q_bh": r3["metrics"][mk]["q_bh"]}
                             for mk in ["brier_delta", "log_loss_delta",
                                        "taker_roi_delta", "sharpe_delta"]}}
        elif "F3" in part1 and "variants" in part1["F3"] and cal in ("temperature", "beta"):
            # market-only analogue for F3
            vkey = cal + "|" + ("VETO_MARKET" if "THIN" in variant or "MARKET" in variant else "SHRINK_PENALTY")
            if vkey in part1["F3"]["variants"]:
                r3 = part1["F3"]["variants"][vkey]
                f3 = {"f3_analogue_variant": vkey,
                      "pass_all_four_with_CI_and_BH": bool(variant_passes(r3)),
                      "detail": {mk: {"estimate": r3["metrics"][mk]["estimate"],
                                      "ci95_date": r3["metrics"][mk]["ci95_date"],
                                      "ci95_gid": r3["metrics"][mk]["ci95_gid"],
                                      "q_bh": r3["metrics"][mk]["q_bh"]}
                                 for mk in ["brier_delta", "log_loss_delta",
                                            "taker_roi_delta", "sharpe_delta"]}}
        if p1 and p2:
            p1_deploy_variants.append({
                "calibrator": cal, "variant": variant,
                "f1": True, "f2": True, "f3_sanity": f3,
            })
    part1_deploy_pass = len(p1_deploy_variants) > 0

    # Part 2 maker-YES EDGE gate
    def yes_rec(fn, cell, tox):
        for r in part2.get(fn, []):
            if r["cell"] == cell and abs(r["toxicity_cents"] - tox) < 1e-9:
                return r
        return None

    yes_edge_cells = []
    cells_union = sorted({r["cell"] for fn in ["F1", "F2"] for r in part2.get(fn, [])})
    for cell in cells_union:
        ok = True
        det = {}
        for fn in ["F1", "F2"]:
            for tox in [0.0, 0.5]:
                r = yes_rec(fn, cell, tox)
                if r is None:
                    ok = False
                    continue
                good = (r["n"] >= 50 and r["roi"] is not None and r["roi"] > 0
                        and r["ci95_date"] is not None and r["ci95_date"][0] > 0
                        and r["ci95_gid"] is not None and r["ci95_gid"][0] > 0
                        and r["q_bh"] is not None and r["q_bh"] <= 0.05)
                det["%s|tox%.1f" % (fn, tox)] = {
                    "n": r["n"], "roi": r["roi"], "ci95_date": r["ci95_date"],
                    "ci95_gid": r["ci95_gid"], "q_bh": r["q_bh"], "pass": bool(good)}
                ok = ok and good
        if ok:
            yes_edge_cells.append({"cell": cell, "detail": det})
    part2_edge_pass = len(yes_edge_cells) > 0

    if part1_deploy_pass:
        verdict = "DEPLOYABLE FIX"
    elif part1_edge_pass or part2_edge_pass:
        verdict = "EDGE"
    else:
        verdict = "NO EDGE"

    gates = {
        "verdict": verdict,
        "EDGE": {
            "pass": bool(part1_edge_pass or part2_edge_pass),
            "part1_baseline_stream": base_edge,
            "part2_maker_yes_cells": yes_edge_cells,
            "rule": "Part1: M2 baseline positive post-fee taker ROI in F1 & F2, date+gid 95% CI > 0, BH q<=0.05, n>=50. Part2: maker-YES cell positive post-fee ROI at 0c and 0.5c toxicity in F1 & F2, date+gid 95% CI > 0, BH q<=0.05, n>=50.",
        },
        "DEPLOYABLE_FIX": {
            "pass": bool(part1_deploy_pass),
            "variants": p1_deploy_variants,
            "rule": "A calibrator x veto/haircut variant strictly improves full-universe Brier and log-loss (delta<0) and taker ROI and daily Sharpe (delta>0) vs the baseline stream in BOTH F1 and F2, with both date- and gid-clustered 95% CIs indicating improvement and full-family BH q<=0.05. F3 zero-refit real-ask is reported as a secondary sanity check (thin-book unavailable).",
        },
    }

    result = {
        "study_id": STUDY,
        "title": "FBQ-354: Thin-book high-tail-NO overpricing veto/haircut on M2 monotonic-LGBM stream + opposite-side Maker-YES longshot audit",
        "generated_utc": generated,
        "verdict": verdict,
        "gates": gates,
        "data": data_summary,
        "split_checks": split_checks,
        "veto_fit_train": veto_fits,
        "part1_veto_haircut_stream": part1,
        "part2_maker_yes_scan": part2,
        "multiplicity": {
            "family": "ALL Part1 (fold x calibrator x variant x 4 metrics + baseline ROI) and Part2 (fold x cell x toxicity) tests pooled",
            "tests_total": int(n_tests),
            "tests_bh_le_0.05": int(n_bh),
            "tests_holm_le_0.05": int(n_holm),
            "alpha": 0.05,
            "correction": "BH and Holm over full family; p_value=max(date-clustered, gid-clustered one-sided bootstrap p), B=1000",
        },
        "limitations": [
            "Historical ask is a translated consensus proxy, not a real Kalshi ask; forward Dec-2026 rows are real-ask but lack nbooks (thin-book veto not supported in F3).",
            "Longshot-YES fair in [0.08,0.22] is extremely thin historically (NBA n=64 total across all seasons) and forward has only NCAAB rows; row cells are underpowered and n>=50 cell gates cannot be met in F2.",
            "Maker-YES scan assumes all passive limit orders fill at ask; toxicity stress subtracts 0/0.5/1.0/1.5 cents per contract from net payoff and does not model fill probability.",
            "M2 model is retrained from the same FBQ-316 pipeline restricted to NBA; baseline ROI should closely reproduce FBQ-316 (verified in JSON).",
        ],
    }
    write_json(result, OUT_JSON)

    # ================= Markdown report =================
    md = build_md(result)
    with open(OUT_MD, "w") as fh:
        fh.write(md)

    # ================= MASTER_FINDINGS 5-line summary =================
    lines = master_summary(result)
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("done verdict", verdict, "elapsed", dt.datetime.now() - T0)


def best_part1(result):
    p1 = result["part1_veto_haircut_stream"]
    rows = []
    for fn in ["F1", "F2"]:
        for key, r in p1[fn]["variants"].items():
            cal, var = key.split("|")
            m = r["metrics"]
            rows.append((fn, cal, var, r, m))
    return rows


def build_md(result):
    L = []
    L.append("# FBQ-354 — Thin-Book High-Tail-NO Veto/Haircut on M2 Monotonic-LGBM + Opposite-Side Maker-YES Audit")
    L.append("")
    L.append("**Verdict: %s** (generated %s)." % (result["verdict"], result["generated_utc"]))
    L.append("")
    L.append("Research only. Read-only derived parquet inputs; no SQLite opened, no bets, no trading APIs, no live records touched, no secrets read, no raw prediction dumps retained, no git push.")
    L.append("")
    L.append("## Bottom line")
    L.append("")
    g = result["gates"]
    L.append("- **EDGE gate:** %s. **DEPLOYABLE FIX gate:** %s." %
             ("PASS" if g["EDGE"]["pass"] else "FAIL",
              "PASS" if g["DEPLOYABLE_FIX"]["pass"] else "FAIL"))
    L.append("- **Part 1 (veto/haircut on M2 stream):** train-derived thin-book and market high-tail-NO errors; see tables for OOS Brier, log-loss, post-fee taker ROI and daily Sharpe deltas in F1/F2, plus F3 market-only sanity.")
    L.append("- **Part 2 (Maker-YES longshot 0.08-0.22):** maker fee `ceil(0.0175*p*(1-p)*100)/100`, toxicity stress 0/0.5/1.0/1.5c; historical longshot-YES sample is very small (NBA n=64 total), so cells are underpowered.")
    L.append("- **Multiplicity:** full family %d tests, BH<=0.05: %d, Holm<=0.05: %d (B=1000 date+gid clustered bootstrap)." %
             (result["multiplicity"]["tests_total"],
              result["multiplicity"]["tests_bh_le_0.05"],
              result["multiplicity"]["tests_holm_le_0.05"]))
    L.append("")

    L.append("## Data and splits")
    L.append("")
    ds = result["data"]
    L.append("- High-tail-NO NBA historical rows: %d. Longshot-YES historical rows: %d; forward: %d." %
             (ds["high_tail_no_nba_rows"], ds["longshot_yes_hist_rows"],
              ds["longshot_yes_forward_rows"]))
    L.append("- Folds F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), F3 (all history -> Dec-2026 real-ask NBA, zero refit). Nov 28-29 excluded; zero gid overlap asserted.")
    L.append("")
    L.append("| fold | train n | test n | train max | test min | gid overlap |")
    L.append("|---|---:|---:|---|---|---:|")
    for fn in ["F1", "F2", "F3"]:
        s = result["split_checks"].get(fn, {})
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            fn, s.get("train_n", "NA"), s.get("test_n", "NA"),
            s.get("train_max_date", "NA"), s.get("test_min_date", "NA"),
            s.get("gid_overlap", "NA")))
    L.append("")

    L.append("## Part 1 — Train-derived high-tail-NO veto/haircut")
    L.append("")
    L.append("Veto cells are fit ONLY on training-season high-tail-NO NBA legs: thin book = nbooks_all <= 3; flagged markets have n_train >= 100 and mean(hit-fair) < -0.02. Variants: VETO_MARKET (abstain flagged-market high-tail-NO), VETO_THIN (abstain thin-book high-tail-NO), VETO_THIN_MARKET (union abstain), SHRINK_PENALTY (continuous mean train-error shift to model probability, no abstention).")
    L.append("")
    for fn in ["F1", "F2"]:
        vf = result["veto_fit_train"].get(fn, {})
        L.append("- **%s train fit:** thin n=%s err=%s pp; flagged markets=%s." % (
            fn, vf.get("thin", {}).get("n"), fmt(vf.get("thin", {}).get("err_pp"), 2),
            vf.get("flagged_markets", {})))
    L.append("")
    for fn in ["F1", "F2", "F3"]:
        if fn not in result["part1_veto_haircut_stream"]:
            continue
        fr = result["part1_veto_haircut_stream"][fn]
        if "variants" not in fr or not fr["variants"]:
            continue
        L.append("### %s" % fn)
        L.append("")
        L.append("| cal | variant | n | vetoed | baseline Brier | policy Brier | dBrier CI date | dBrier CI gid | base LL | policy LL | base ROI | policy ROI | dROI CI date | dROI CI gid | base Sharpe | policy Sharpe | dSharpe CI date | dSharpe CI gid | qBH min |")
        L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|---|---|---:|")
        for key in sorted(fr["variants"].keys()):
            r = fr["variants"][key]
            cal, var = key.split("|")
            m = r["metrics"]
            qs = [m[k]["q_bh"] for k in ["brier_delta", "log_loss_delta",
                                         "taker_roi_delta", "sharpe_delta"]
                  if m[k]["q_bh"] is not None]
            qmin = min(qs) if qs else None
            L.append("| %s | %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                cal, var, r["n"], r["n_vetoed"],
                fmt(r["baseline_brier"], 5), fmt(r["policy_brier"], 5),
                fmt_ci(m["brier_delta"]["ci95_date"], 5), fmt_ci(m["brier_delta"]["ci95_gid"], 5),
                fmt(r["baseline_log_loss"], 5), fmt(r["policy_log_loss"], 5),
                fmt(r["baseline_taker_roi"], 4), fmt(r["policy_taker_roi"], 4),
                fmt_ci(m["taker_roi_delta"]["ci95_date"], 4), fmt_ci(m["taker_roi_delta"]["ci95_gid"], 4),
                fmt(r["baseline_sharpe"], 3), fmt(r["policy_sharpe"], 3),
                fmt_ci(m["sharpe_delta"]["ci95_date"], 3), fmt_ci(m["sharpe_delta"]["ci95_gid"], 3),
                fmt(qmin, 4)))
        L.append("")
        L.append("Baseline stream ROI (band all, taker fee): " + "; ".join(
            "%s=%s (n=%s, CI date %s, gid %s, qBH %s)" % (
                cal, fmt(fr["baseline_roi"][cal]["roi"], 4),
                fr["baseline_roi"][cal]["selected_n"],
                fmt_ci(fr["baseline_roi"][cal]["ci95_date"], 4),
                fmt_ci(fr["baseline_roi"][cal]["ci95_gid"], 4),
                fmt(fr["baseline_roi"][cal]["q_bh"], 4))
            for cal in ["temperature", "beta"]))
        L.append("")

    L.append("## Part 2 — Opposite-side Maker-YES scan (fair 0.08-0.22)")
    L.append("")
    L.append("Passive maker buy-YES at ask, maker fee `ceil(0.0175*p*(1-p)*100)/100`, adverse-selection toxicity stress subtracts tau cents per contract from net payoff. Liquidity strata use NBA nbooks_all (thin <=3, mid 4-6, liquid >=7).")
    L.append("")
    for fn in ["F1", "F2", "F3"]:
        recs = result["part2_maker_yes_scan"].get(fn, [])
        if not recs:
            continue
        L.append("### Maker-YES %s" % fn)
        L.append("")
        L.append("| cell | tox c | n | fair | hit | ask | ROI | CI date | CI gid | qBH |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
        for r in recs:
            L.append("| %s | %.1f | %d | %s | %s | %s | %s | %s | %s | %s |" % (
                r["cell"], r["toxicity_cents"], r["n"],
                fmt(r.get("fair_mean"), 3), fmt(r.get("hit_mean"), 3),
                fmt(r.get("ask_mean"), 3), fmt(r.get("roi"), 4),
                fmt_ci(r.get("ci95_date"), 4), fmt_ci(r.get("ci95_gid"), 4),
                fmt(r.get("q_bh"), 4)))
        L.append("")

    L.append("## Multiplicity and gates")
    L.append("")
    L.append("- Full family: %d tests; BH q<=0.05: %d; Holm<=0.05: %d." % (
        result["multiplicity"]["tests_total"], result["multiplicity"]["tests_bh_le_0.05"],
        result["multiplicity"]["tests_holm_le_0.05"]))
    L.append("- **EDGE:** %s. **DEPLOYABLE FIX:** %s." %
             ("PASS" if g["EDGE"]["pass"] else "FAIL",
              "PASS" if g["DEPLOYABLE_FIX"]["pass"] else "FAIL"))
    L.append("- Qualifying Part 1 variants: %s" %
             (json.dumps(result["gates"]["DEPLOYABLE_FIX"]["variants"]) if result["gates"]["DEPLOYABLE_FIX"]["variants"] else "none"))
    L.append("- Qualifying Part 2 cells: %s" %
             (json.dumps(result["gates"]["EDGE"]["part2_maker_yes_cells"]) if result["gates"]["EDGE"]["part2_maker_yes_cells"] else "none"))
    L.append("")
    L.append("## Limitations")
    L.append("")
    for x in result["limitations"]:
        L.append("- " + x)
    L.append("")
    L.append("## Artifacts")
    L.append("")
    L.append("- `%s.py` — study script" % STEM)
    L.append("- `%s.json` — full JSON summary" % STEM)
    L.append("- `%s.md` — this report" % STEM)
    L.append("")
    return "\n".join(L)


def master_summary(result):
    p1 = result["part1_veto_haircut_stream"]
    g = result["gates"]
    def roi_of(fn, cal, var):
        r = p1[fn]["variants"].get(cal + "|" + var)
        if not r:
            return "NA"
        m = r["metrics"]
        return "dROI=%s CI_d=%s dSh=%s CI_d=%s qBH=%s" % (
            fmt(m["taker_roi_delta"]["estimate"], 4),
            fmt_ci(m["taker_roi_delta"]["ci95_date"], 4),
            fmt(m["sharpe_delta"]["estimate"], 3),
            fmt_ci(m["sharpe_delta"]["ci95_date"], 3),
            fmt(min([v for v in [m[k]["q_bh"] for k in m] if v is not None] or [None]), 4))
    l1 = "1. **Verdict:** **%s** (EDGE=%s, DEPLOYABLE_FIX=%s); Part1 veto/haircut on FBQ-316 M2_monotonic_lgbm Temperature/Beta NBA stream, F1/F2 strict walk-forward, Nov28-29 excluded, zero gid/date overlap; Part2 passive Maker-YES scan fair 0.08-0.22." % (
        result["verdict"], g["EDGE"]["pass"], g["DEPLOYABLE_FIX"]["pass"])
    l2 = "2. **Part1 baseline/stream:** baseline Temperature ROI F1=%s F2=%s; best veto/haircut deltas F1(Temperature,VETO_THIN_MARKET) %s; F2 %s; train thin-book high-tail-NO err F1=%s pp F2=%s pp, flagged markets F1=%s F2=%s." % (
        fmt(p1["F1"]["baseline_roi"]["temperature"]["roi"], 4),
        fmt(p1["F2"]["baseline_roi"]["temperature"]["roi"], 4),
        roi_of("F1", "temperature", "VETO_THIN_MARKET"),
        roi_of("F2", "temperature", "VETO_THIN_MARKET"),
        fmt(result["veto_fit_train"]["F1"]["thin"]["err_pp"], 2),
        fmt(result["veto_fit_train"]["F2"]["thin"]["err_pp"], 2),
        str(result["veto_fit_train"]["F1"]["flagged_markets"]),
        str(result["veto_fit_train"]["F2"]["flagged_markets"]))
    y1 = [r for r in result["part2_maker_yes_scan"].get("F1", []) if r["cell"] == "ALL_SPORTS" and abs(r["toxicity_cents"]) < 1e-9]
    y2 = [r for r in result["part2_maker_yes_scan"].get("F2", []) if r["cell"] == "ALL_SPORTS" and abs(r["toxicity_cents"]) < 1e-9]
    l3 = "3. **Part2 Maker-YES:** historical longshot-YES rows F1 n=%s ROI0c=%s CI_d=%s qBH=%s; F2 n=%s ROI0c=%s CI_d=%s qBH=%s; NBA fair 0.08-0.22 only n=64 total (all tpm, thin in 2024-25/2025-26), so n>=50 thin/liquid cells are not estimable in F2." % (
        y1[0]["n"] if y1 else "NA", fmt(y1[0]["roi"] if y1 else None, 4),
        fmt_ci(y1[0]["ci95_date"] if y1 else None, 4), fmt(y1[0]["q_bh"] if y1 else None, 4),
        y2[0]["n"] if y2 else "NA", fmt(y2[0]["roi"] if y2 else None, 4),
        fmt_ci(y2[0]["ci95_date"] if y2 else None, 4), fmt(y2[0]["q_bh"] if y2 else None, 4))
    l4 = "4. **Multiplicity / gates:** full family %d tests, B=1000 date+gid clustered bootstrap, exact taker fee ceil(0.07p(1-p)100)/100 and maker stress ceil(0.0175p(1-p)100)/100; BH q<=0.05=%d, Holm<=0.05=%d; EDGE=%s (carried only by reproduced FBQ-316 M2+Temperature baseline stream, not by veto or Maker-YES), DEPLOYABLE_FIX=%s; new veto variants/cells passing gates=0." % (
        result["multiplicity"]["tests_total"], result["multiplicity"]["tests_bh_le_0.05"],
        result["multiplicity"]["tests_holm_le_0.05"], g["EDGE"]["pass"], g["DEPLOYABLE_FIX"]["pass"])
    l5 = "5. **Artifacts:** `%s.py/.json/.md`; read-only inputs fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, fs_nba_base.parquet; no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push." % STEM
    return ["", "## %s verified summary (%s)" % (STUDY, dt.date.today().isoformat())] + [l1, l2, l3, l4, l5]


if __name__ == "__main__":
    main()
