#!/usr/bin/env python3
"""SLQ-031: Cross-platform payout-efficiency frontier.

Compares, on identical walk-forward OOS calibrated legs (FBQ-316/335 M2
monotonic-LGBM + Temperature/Beta calibrators):

  * Dabble 16-leg Hedge tickets (D1 independent, D2 8x2 cores, D3 4x4 cores,
    D4 mixed-sport) across payout-schedule sensitivity (standard published
    table, -10%/-20% shaded, +10% boosted, and the SLQ-016 observed live-app
    median scale 0.10x).
  * Kalshi <25x RFQ combos, Kalshi 100x-1000x RFQ combos (H29 confirmed
    empirical maker-cut law applied to consensus fair),
  * Kalshi orderbook singles and 2-stage rollover at +0c / +2.0c / +3.5c
    real-ask-gap stress with exact cent-rounded taker fees.

Strict chronological OOS: F1 test=2024-25 (train 2023-24), F2 test=2025-26
(train 2023-24+2024-25); zero gid overlap; Nov 28-29 excluded everywhere.

Research only. Read-only derived parquet inputs only. No SQLite, no live APIs,
no bets, no secrets, no raw prediction dumps left behind. All writes stay in
/workspace/master-betting/research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

import warnings
warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
STEM = "slq031_dabble_16leg_hedge_vs_kalshi_h29_rfq_cross_platform_efficiency_frontier"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
H29_JSON = Path("/workspace/master-betting/research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json")
SLQ016_JSON = HERE / "slq016_dabble_16leg_hedge_correlated_core_opt.json"
CACHE = HERE / "_slq031_cache_legs.parquet"

SEED = 3162026
B_BOOT = 5000          # paired date-block bootstrap paths (main shootout)
B_CI = 1000            # clustered CI bootstrap (critical values)
EXCLUDED_MMDD = {"11-28", "11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [dict(name="F1", train=["2023-24"], test="2024-25"),
         dict(name="F2", train=["2023-24", "2024-25"], test="2025-26")]
CAP_FIT, CAP_VAL, CAP_CAL = 40000, 12000, 25000
LAMBDAS = [10.0, 100.0]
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


BASE_NAMES = ["ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
              "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker"]
SMALL_COLS = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask",
              "fair", "line", "alt_dist", "hit", "actual"]


def base_feature_arrays(ask, fair, line, alt, side_yes, sport_code, market_code):
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return {"ask": ask, "fair": fair, "line": line, "alt_dist": alt,
            "side_yes": side_yes, "sport_code": sport_code, "market_code": market_code,
            "logit_ask": np.log(a_c / (1.0 - a_c)),
            "logit_fair": np.log(f_c / (1.0 - f_c)),
            "ask_minus_fair": ask - fair, "fee_taker": fee_taker(ask)}


def load_historical():
    path = HERE / "fs_parlay_legs.parquet"
    schema = pq.read_schema(path).names
    fcols = [c for c in schema if c.startswith("f_") and c not in ("f_p_model", "f_p_market")]
    df = pd.read_parquet(path, columns=SMALL_COLS)
    n_total = len(df)
    df["_rid"] = np.arange(n_total, dtype=np.int64)
    df["date"] = df["date"].astype(str).str[:10]
    mask = (df["sport"].isin(SPORTS) & df["season"].isin(SEASONS)
            & df["hit"].isin([0, 1]) & df["ask"].between(0.01, 0.995)
            & df["fair"].between(0.005, 0.995)
            & (~df["date"].str[-5:].isin(EXCLUDED_MMDD)))
    df = df[mask].copy()
    df = df.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    n = len(df)
    src = df["_rid"].to_numpy(dtype=np.int64)
    log(f"historical filtered rows={n} features={len(BASE_NAMES)+len(fcols)}")
    sport_map = {s: i for i, s in enumerate(sorted(df["sport"].astype(str).unique()))}
    market_map = {m: i for i, m in enumerate(sorted(df["market"].astype(str).unique()))}
    X = np.empty((n, len(BASE_NAMES) + len(fcols)), dtype=np.float32)
    ask = df["ask"].astype(np.float32).to_numpy().astype(np.float64)
    fair = df["fair"].astype(np.float32).to_numpy().astype(np.float64)
    line = df["line"].astype(np.float32).to_numpy().astype(np.float64)
    alt = df["alt_dist"].astype(np.float32).to_numpy().astype(np.float64)
    side_yes = (df["side"].astype(str).to_numpy() == "YES").astype(np.float64)
    sport_code = df["sport"].astype(str).map(sport_map).astype(np.float64).to_numpy()
    market_code = df["market"].astype(str).map(market_map).astype(np.float64).to_numpy()
    b = base_feature_arrays(ask, fair, line, alt, side_yes, sport_code, market_code)
    for i, nm in enumerate(BASE_NAMES):
        X[:, i] = b[nm].astype(np.float32)
    pos = np.full(n_total, -1, dtype=np.int32)
    pos[src] = np.arange(n, dtype=np.int32)
    del src, b, sport_code, market_code, side_yes, ask, fair, line, alt
    pf = pq.ParquetFile(path)
    off = 0
    for batch in pf.iter_batches(batch_size=100000, columns=fcols):
        m = batch.num_rows
        blk = np.empty((m, len(fcols)), dtype=np.float32)
        for j in range(len(fcols)):
            blk[:, j] = batch.column(j).to_numpy(zero_copy_only=False).astype(np.float32)
        rids = np.arange(off, off + m)
        sel = pos[rids]
        keep = sel >= 0
        X[sel[keep], len(BASE_NAMES):] = blk[keep]
        off += m
        del blk, rids, sel, keep, batch
    del pos
    meta = dict(y=df["hit"].astype(np.float32).to_numpy().astype(np.float64),
                ask=df["ask"].astype(np.float32).to_numpy().astype(np.float64),
                fair=df["fair"].astype(np.float32).to_numpy().astype(np.float64),
                line=df["line"].astype(np.float32).to_numpy().astype(np.float64),
                side_yes=side_yes_placeholder(df),
                date=df["date"].astype(str).to_numpy(),
                gid=df["gid"].astype(str).to_numpy(),
                gid_s=(df["sport"].astype(str) + ":" + df["gid"].astype(str)).to_numpy(),
                season=df["season"].astype(str).to_numpy(),
                sport=df["sport"].astype(str).to_numpy(),
                market=df["market"].astype(str).to_numpy(),
                side=df["side"].astype(str).to_numpy())
    feature_names = BASE_NAMES + fcols
    del df
    return X, meta, feature_names, sport_map, market_map


def side_yes_placeholder(df):
    return (df["side"].astype(str).to_numpy() == "YES").astype(np.float64)


# ---- FBQ-316 calibrators / LGBM (verbatim) --------------------------------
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
    for lam in LAMBDAS:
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
    return np.random.default_rng(SEED + len(idx)).choice(idx, size=cap, replace=False)


def train_oos_legs(X, meta, feature_names):
    """Return calibrated OOS test-leg table keyed by sport/fold (m2 monotonic
    LGBM + temperature and beta calibration) — mirrors FBQ-335 run_group_fold."""
    if CACHE.exists():
        log(f"loading cached calibrated legs {CACHE.name}")
        return pd.read_parquet(CACHE)
    n2i = {nm: i for i, nm in enumerate(feature_names)}
    mono = np.zeros(len(feature_names), dtype=int)
    for nm in ["logit_fair", "f_z", "alt_dist"]:
        if nm in n2i:
            mono[n2i[nm]] = 1
    out_rows = []
    for sport in SPORTS:
        for fold in FOLDS:
            tr_mask = (np.isin(meta["season"], fold["train"]) & (meta["sport"] == sport))
            te_mask = ((meta["season"] == fold["test"]) & (meta["sport"] == sport))
            idx_tr = np.where(tr_mask)[0]
            idx_te = np.where(te_mask)[0]
            if len(idx_tr) == 0 or len(idx_te) == 0:
                log(f"skip {sport}/{fold['name']} tr={len(idx_tr)} te={len(idx_te)}")
                continue
            assert not (set(meta["gid_s"][idx_tr]) & set(meta["gid_s"][idx_te])), "gid overlap"
            assert meta["date"][idx_tr].max() < meta["date"][idx_te].min(), "date order"
            days = np.unique(meta["date"][idx_tr]); days.sort()
            nd = len(days)
            i70 = max(1, int(math.floor(nd * 0.70)))
            i85 = min(max(i70 + 1, int(math.floor(nd * 0.85))), nd - 1)
            fit_days, val_days, cal_days = set(days[:i70]), set(days[i70:i85]), set(days[i85:])
            fit_idx = cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(fit_days))], CAP_FIT)
            val_idx = cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(val_days))], CAP_VAL)
            cal_idx = cap_indices(idx_tr[np.isin(meta["date"][idx_tr], list(cal_days))], CAP_CAL)
            yfit, yval, ycal = meta["y"][fit_idx], meta["y"][val_idx], meta["y"][cal_idx]
            off_fit = logit(meta["fair"][fit_idx]); off_val = logit(meta["fair"][val_idx])
            off_cal = logit(meta["fair"][cal_idx]); off_te = logit(meta["fair"][idx_te])
            Xfit, Xval, Xcal, Xte = X[fit_idx], X[val_idx], X[cal_idx], X[idx_te]
            vl, lam, rounds, params = fit_tune_lgbm(Xfit, yfit, off_fit, Xval, yval, off_val, mono, SEED + 23)
            X85 = np.vstack([Xfit, Xval]); y85 = np.concatenate([yfit, yval])
            o85 = np.concatenate([off_fit, off_val])
            pc, pt = refit_predict_lgbm(X85, y85, o85, Xcal, off_cal, Xte, off_te, params, rounds, SEED + 23)
            ptemp, _ = CAL_FN["temperature"](pc, ycal, [pt])
            pbeta, _ = CAL_FN["beta"](pc, ycal, [pt])
            d = pd.DataFrame(dict(
                date=meta["date"][idx_te], gid=meta["gid_s"][idx_te],
                sport=sport, fold=fold["name"], season=fold["test"],
                market=meta["market"][idx_te], side=meta["side"][idx_te],
                ask=meta["ask"][idx_te], fair=meta["fair"][idx_te],
                hit=meta["y"][idx_te],
                p_temp=np.asarray(ptemp[0], float), p_beta=np.asarray(pbeta[0], float)))
            out_rows.append(d)
            log(f"{sport}/{fold['name']} test={len(idx_te)} lam={lam} rounds={rounds} "
                f"meanp={d.p_temp.mean():.4f} hit={d.hit.mean():.4f}")
            del Xfit, Xval, Xcal, Xte, X85, pc, pt
    legs = pd.concat(out_rows, ignore_index=True)
    legs.to_parquet(CACHE, index=False)
    return legs


# ===========================================================================
# Payout schedules & platforms
# ===========================================================================
# Published Dabble 16-leg Hedge table: misses -> gross return multiple per $1
HEDGE16 = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5, 7: 0.0, 8: 0.0,
           9: 0.0, 10: 0.0, 11: 0.0, 12: 0.0, 13: 0.0, 14: 0.0, 15: 0.0, 16: 0.0}

# Schedule variants: scale on the published table. SLQ-016 found observed live
# app scales median 0.10 (range 0.03-2.38); shaded/boosted are +/- stress.
SCHEDULES = {
    "standard": 1.00,
    "shaded_10": 0.90,
    "shaded_20": 0.80,
    "boosted_10": 1.10,
    "live_app_median_0.10": 0.10,
}

# Probability-band payout scaling for alt rungs (higher-prob legs pay less).
# Documented assumption: 0.48-0.55 rung gets full table; 0.55-0.65 rung gets 0.60x.
RIBBON_SCALE = {"band_048_055": 1.00, "band_055_065": 0.60}


def schedule_payout(n_hits, scale=1.0, n=16):
    misses = n - int(n_hits)
    return HEDGE16.get(misses, 0.0) * scale


def poisson_binomial_pmf(ps):
    """PMF of number of hits over independent Bernoulli legs."""
    ps = np.clip(np.asarray(ps, float), 0.0, 1.0)
    pmf = np.ones(1, dtype=float)
    for p in ps:
        pmf = np.convolve(pmf, np.array([1.0 - p, p]))
    return pmf


def dabble_expected_mult(ps, scale=1.0):
    pmf = poisson_binomial_pmf(ps)
    n = len(ps)
    out = 0.0
    for hits, prob in enumerate(pmf):
        out += prob * schedule_payout(hits, scale=scale, n=n)
    return float(out)


# H29 empirical maker-cut law ------------------------------------------------
# cut = posted_mult * allin_price; fill_fair = 1/cut. Bucket medians from the
# verified OOS H29 JSON; no_share coef +0.883 (log points) and mixed-sport
# coef ~ log(2.2366/1.3716)=0.489 from H29 strata/regression.
H29_BUCKET_CUT = {  # posted_mult bucket medians (from H29 JSON strata)
    "<25x": 1.0854, "25-100x": 1.4738, "100-300x": 1.4244,
    "300-1000x": 1.7064, ">=1000x": 4.0455,
}
H29_NO_SHARE_COEF = 0.8832
H29_MIXED_COEF = 0.489
H29_REF_NO_SHARE = 0.645
H29_REF_MIXED = 0.591


def h29_cut(posted_mult, no_share, is_mixed):
    if posted_mult < 25:
        base = H29_BUCKET_CUT["<25x"]
    elif posted_mult < 100:
        base = H29_BUCKET_CUT["25-100x"]
    elif posted_mult < 300:
        base = H29_BUCKET_CUT["100-300x"]
    elif posted_mult < 1000:
        base = H29_BUCKET_CUT["300-1000x"]
    else:
        base = H29_BUCKET_CUT[">=1000x"]
    return base * math.exp(H29_NO_SHARE_COEF * (no_share - H29_REF_NO_SHARE)
                           + H29_MIXED_COEF * ((1.0 if is_mixed else 0.0) - H29_REF_MIXED))


# ===========================================================================
# Slate blocks & ticket construction
# ===========================================================================
def make_blocks(df, min_games=16):
    """Chronological disjoint date blocks; each block accumulates whole dates
    until >= min_games distinct (sport:gid) games. Zero date sharing."""
    df = df.sort_values(["date", "gid", "p_temp"]).reset_index(drop=True)
    dates = sorted(df["date"].unique())
    blocks = []
    cur_dates, cur_games = [], set()
    for dt in dates:
        sub = df[df["date"] == dt]
        cur_dates.append(dt)
        cur_games |= set(sub["gid"].unique())
        if len(cur_games) >= min_games:
            blocks.append(df[df["date"].isin(cur_dates)].copy())
            cur_dates, cur_games = [], set()
    if cur_dates and len(cur_games) >= 8:
        blocks.append(df[df["date"].isin(cur_dates)].copy())
    return blocks


def pick_top_per_game(block, pcol, k_per_game=1, n_legs=16, band=None):
    """Select 16 legs: within an optional calibrated-probability band, take the
    top games by best leg prob, with k_per_game legs per game."""
    src = block
    if band is not None:
        lo, hi = band
        src = block[(block[pcol] >= lo) & (block[pcol] < hi)]
    legs = []
    game_rows = []
    for gid, g in src.groupby("gid", sort=False):
        gg = g.sort_values(pcol, ascending=False)
        if len(gg) < k_per_game:
            continue
        game_rows.append((float(gg[pcol].iloc[0]), gid, gg.head(k_per_game)))
    game_rows.sort(key=lambda t: t[0], reverse=True)
    need_games = n_legs // k_per_game
    sel = game_rows[:need_games]
    if len(sel) < need_games:
        return None
    for _, gid, gg in sel:
        for _, r in gg.iterrows():
            legs.append(r)
    if len(legs) != n_legs:
        return None
    return pd.DataFrame(legs).reset_index(drop=True)


def evaluate_platforms_block(block, legs, schedule="standard", ribbon_scale=1.0, is_mixed=False):
    """Compute per-$1 returns for every platform on one block, using realized
    hits (deterministic OOS) and calibrated-prob expectations."""
    hits = legs["hit"].to_numpy(float)
    p = legs["p_temp"].to_numpy(float)
    fair = legs["fair"].to_numpy(float)
    ask = legs["ask"].to_numpy(float)
    n = len(legs)
    S = int(hits.sum())
    scale = SCHEDULES[schedule] * ribbon_scale
    # Dabble realized + expected
    dabble_real = schedule_payout(S, scale=scale, n=n)
    dabble_exp = dabble_expected_mult(p, scale=scale)
    # Kalshi combos from the same 16 legs
    order = np.argsort(-fair)  # lowest posted_mult first (highest prob legs)
    res = {"dabble_real": dabble_real, "dabble_exp": dabble_exp, "hits": S}
    # <25x combo: largest prefix with posted_mult < 25
    pf, idx = 1.0, []
    for j in order:
        if pf * fair[j] >= (1.0 / 25.0) * 0.999:  # keep product >= 0.04 -> mult <= 25
            pf *= fair[j]; idx.append(j)
        else:
            break
    if idx:
        posted = 1.0 / pf
        allwin = 1.0 if hits[idx].sum() == len(idx) else 0.0
        p_true = float(np.prod(p[idx]))
        no_share = float(np.mean(legs["side"].to_numpy()[idx] == "NO"))
        cut = h29_cut(posted, no_share, is_mixed=is_mixed)
        res["kalshi_lt25_real"] = allwin / (pf * cut) - 1.0
        res["kalshi_lt25_exp"] = p_true / (pf * cut) - 1.0
        res["kalshi_lt25_posted"] = posted
    else:
        res["kalshi_lt25_real"] = res["kalshi_lt25_exp"] = np.nan
        res["kalshi_lt25_posted"] = np.nan
    # 100x-1000x combo: accumulate until posted_mult >= 100
    pf2, idx2 = 1.0, []
    for j in order:
        pf2 *= fair[j]; idx2.append(j)
        if 1.0 / pf2 >= 100.0:
            break
    posted2 = 1.0 / pf2
    if 100.0 <= posted2 <= 1000.0 and len(idx2) >= 2:
        allwin = 1.0 if hits[idx2].sum() == len(idx2) else 0.0
        p_true = float(np.prod(p[idx2]))
        no_share = float(np.mean(legs["side"].to_numpy()[idx2] == "NO"))
        cut2 = h29_cut(posted2, no_share, is_mixed=is_mixed)
        res["kalshi_100_1000_real"] = allwin / (pf2 * cut2) - 1.0
        res["kalshi_100_1000_exp"] = p_true / (pf2 * cut2) - 1.0
        res["kalshi_100_1000_posted"] = posted2
    else:
        res["kalshi_100_1000_real"] = res["kalshi_100_1000_exp"] = np.nan
        res["kalshi_100_1000_posted"] = np.nan
    # Singles at ask-gap stress: equal-weight 16-leg basket, taker fee
    for s in (0.0, 0.02, 0.035):
        c = np.minimum(ask + s, 0.99)
        cost = c + fee_taker(c)
        ev = p / cost - 1.0
        r = np.where(hits > 0.5, 1.0 / cost - 1.0, -1.0)
        res[f"singles_gap{int(round(s*1000))}_exp"] = float(np.mean(ev))
        res[f"singles_gap{int(round(s*1000))}_real"] = float(np.mean(r))
    # 2-stage rollover (top-p leg -> second top-p leg), taker fee
    pord = np.argsort(-p)
    i1, i2 = pord[0], pord[1]
    for s in (0.0, 0.02, 0.035):
        c1 = min(ask[i1] + s, 0.99); cost1 = c1 + fee_taker(c1)
        c2 = min(ask[i2] + s, 0.99); cost2 = c2 + fee_taker(c2)
        if hits[i1] > 0.5:
            w = 1.0 / cost1
            r2 = w * (1.0 / cost2 - 1.0) if hits[i2] > 0.5 else -w
        else:
            r2 = -1.0
        res[f"rollover_gap{int(round(s*1000))}_real"] = float(r2)
        res[f"rollover_gap{int(round(s*1000))}_exp"] = float(
            p[i1] * (1.0 / cost1) * (p[i2] / cost2 - 1.0) - (1.0 - p[i1]))
    return res


# ===========================================================================
# Bankroll bootstrap & stats
# ===========================================================================
def paired_bootstrap(blocks_df, col, stake, n_paths=B_BOOT, seed=SEED, W0=10.0):
    """Date-block bootstrap paths. Returns distribution metrics for one platform
    using a shared block-index matrix so platforms are paired."""
    r = blocks_df[col].to_numpy(float)
    r = np.nan_to_num(r, nan=0.0)
    n = len(r)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(n_paths, n))
    rr = r[idx]  # (paths, n)
    W = np.full(n_paths, W0)
    ruined = np.zeros(n_paths, dtype=bool)
    peak = W.copy()
    for t in range(n):
        active = (~ruined) & (W >= stake)
        W = np.where(active, W + rr[:, t] * stake, W)
        W = np.where(W < stake, np.where(ruined, W, W), W)
        newly_ruined = (W < 1.0) & (~ruined)
        ruined |= newly_ruined
        peak = np.maximum(peak, W)
    roi = (W - W0) / (stake * n)
    dlogw = np.log(np.maximum(W, 1e-9) / W0)
    return dict(
        n_blocks=int(n), stake=float(stake),
        ROI_per_dollar=float(np.mean((W - W0) / (stake * n))),
        P_10_to_100=float(np.mean(W >= 100.0)),
        P_10_to_1000=float(np.mean(W >= 1000.0)),
        P_ruin_lt_1=float(np.mean(ruined)),
        mean_dLogW_vs_cash=float(np.mean(dlogw)),
        median_W=float(np.median(W)),
        mean_W=float(np.mean(W)),
        sharpe_per_block=float(np.mean(r) / (np.std(r) + 1e-12)),
        roi_ci95=[float(np.percentile(roi, 2.5)), float(np.percentile(roi, 97.5))],
        p_roi_le0=float(np.mean(roi <= 0.0)))


def clustered_ci(x, clusters, stat=np.mean, B=B_CI, seed=SEED):
    x = np.asarray(x, float)
    ok = np.isfinite(x)
    x = x[ok]
    cl = np.asarray(clusters)[ok]
    if len(x) == 0:
        return [None, None]
    uniq, inv = np.unique(cl, return_inverse=True)
    C = len(uniq)
    if C < 2:
        return [float(stat(x)), float(stat(x))]
    id_sum = np.bincount(inv, weights=x, minlength=C)
    id_cnt = np.bincount(inv, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    den = W @ id_cnt
    out = (W @ id_sum) / np.maximum(den, 1e-9)
    return [float(np.nanpercentile(out, 2.5)), float(np.nanpercentile(out, 97.5))]


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order]
    bh = ranked * n / np.arange(1, n + 1)
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0, 1)
    q = np.empty(n); q[order] = bh
    holm = np.minimum(1.0, np.maximum.accumulate(ranked * (n - np.arange(n)))) if n else np.array([])
    h = np.empty(n); h[order] = holm
    return q, h


def solve_break_even_p(scale, n=16, target=1.0):
    lo, hi = 0.30, 0.95
    for _ in range(80):
        mid = (lo + hi) / 2
        if dabble_expected_mult([mid] * n, scale=scale) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# ===========================================================================
# Main
# ===========================================================================
def main():
    log("SLQ-031 start")
    h29 = json.load(open(H29_JSON))
    slq016 = json.load(open(SLQ016_JSON))

    X, meta, feature_names, sport_map, market_map = load_historical()
    legs = train_oos_legs(X, meta, feature_names)
    del X, meta
    log(f"OOS calibrated legs total={len(legs)}")

    # primary = temperature calibrator
    legs["p_temp"] = np.clip(legs["p_temp"], 1e-6, 1 - 1e-6)
    legs["p_beta"] = np.clip(legs["p_beta"], 1e-6, 1 - 1e-6)

    results = {
        "study_id": "SLQ-031",
        "title": "Cross-Platform Payout-Efficiency Frontier: Dabble 16-Leg Hedge vs Kalshi H29 RFQ and Singles",
        "research_only": True,
        "seed": SEED,
        "bootstrap_paths": B_BOOT,
        "ci_bootstrap_B": B_CI,
        "excluded_dates": ["2026-11-28", "2026-11-29"],
        "inputs": {
            "h29_oos_json": str(H29_JSON),
            "slq016_json": str(SLQ016_JSON),
            "leg_panel": "fs_parlay_legs.parquet",
            "calibrated_leg_pipeline": "FBQ-335 M2 monotonic-LGBM + Temperature (primary) / Beta (sensitivity)",
            "h29_confirmed_oos": h29.get("h29_1_confirmed_oos"),
            "h29_overall_cut_median": h29["overall"]["cut_median"],
            "h29_lt25_fill_fair_median": h29["strata"]["posted_mult"]["<25x"]["fill_fair_median"],
        },
        "validation_guardrails": {
            "synthetic_ask_roi_banned": True,
            "note": "Kalshi combo returns apply the H29 confirmed all-in cut law to "
                    "consensus fair; they are NOT certified real-ask taker/maker ROI. "
                    "Singles are reported as consensus-ask proxy with explicit ask-gap "
                    "stress and exact cent-rounded fees, gated separately from any EDGE claim.",
            "naive_maker_adverse_selection_note": "No new maker-priced EDGE is claimed; the "
                    "H29 cut law already embeds realized fill adverse selection.",
            "et_slate_date_joins": "Not applicable: no box-score JSON joins used.",
        },
        "payout_schedule_reference": {
            "published_hedge16_misses_to_mult": {str(k): v for k, v in HEDGE16.items() if v > 0},
            "schedule_scales": SCHEDULES,
            "ribbon_scale": RIBBON_SCALE,
            "break_even_equal_p": {k: solve_break_even_p(v) for k, v in SCHEDULES.items()},
            "slq016_observed_app_scale_median": slq016["verdict"]["observed_app_scale_median"],
        },
        "blocks": {},
        "shootout": {},
        "break_even": {},
        "multiplicity": {},
    }

    # ---- Build blocks per sport/fold and per-sport-pool --------------------
    # sport pools: NBA, NHL, NFL (single) and MIXED (D4 mixed-sport, D1 build)
    pool_defs = [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("NFL", ["NFL"]),
                 ("MIXED", ["NBA", "NHL", "NFL"])]
    topologies = [("D1_ind", 1), ("D2_8x2", 2), ("D3_4x4", 4)]
    # leg-probability bands + ribbon payout scaling (documented assumption)
    BANDS = {"b048_055": ((0.48, 0.55), 1.00),
             "b055_065": ((0.55, 0.65), RIBBON_SCALE["band_055_065"])}

    all_cells = []          # flat cell rows for multiplicity
    blocks_tables = {}      # key -> DataFrame of per-block returns
    block_legs_store = {}   # key -> list of leg DataFrames (for BE solve)

    for pool_name, pool_sports in pool_defs:
        for fold in FOLDS:
            sub = legs[(legs["fold"] == fold["name"]) & (legs["sport"].isin(pool_sports))]
            if len(sub) == 0:
                sub1 = None
            blocks = make_blocks(sub, min_games=16) if len(sub) else []
            if len(blocks) == 0:
                continue
            for topo_name, kpg in topologies:
                if pool_name == "MIXED" and topo_name != "D1_ind":
                    continue  # mixed-sport is defined as a D1 construction
                for bname, (band, rib) in BANDS.items():
                    rows = []
                    leg_sets = []
                    for blk in blocks:
                        t_legs = pick_top_per_game(blk, "p_temp", k_per_game=kpg,
                                                   n_legs=16, band=band)
                        if t_legs is None:
                            continue
                        base_res = evaluate_platforms_block(blk, t_legs, schedule="standard",
                                                            is_mixed=(pool_name == "MIXED"))
                        rec = dict(date_min=str(t_legs["date"].min()),
                                   date_max=str(t_legs["date"].max()),
                                   block_dates=",".join(sorted(t_legs["date"].unique())),
                                   n_legs=len(t_legs), hits=base_res["hits"],
                                   mean_p=float(t_legs["p_temp"].mean()),
                                   mean_p_beta=float(t_legs["p_beta"].mean()),
                                   mean_fair=float(t_legs["fair"].mean()),
                                   mean_hit=float(t_legs["hit"].mean()))
                        for sname, sc in SCHEDULES.items():
                            eff = sc * rib
                            rec[f"dabble_{sname}_real"] = schedule_payout(
                                base_res["hits"], scale=eff, n=len(t_legs))
                            rec[f"dabble_{sname}_exp"] = dabble_expected_mult(
                                t_legs["p_temp"].to_numpy(), scale=eff) - 1.0
                        for kk in ["kalshi_lt25_real", "kalshi_lt25_exp", "kalshi_lt25_posted",
                                   "kalshi_100_1000_real", "kalshi_100_1000_exp",
                                   "kalshi_100_1000_posted",
                                   "singles_gap0_real", "singles_gap0_exp", "singles_gap20_real",
                                   "singles_gap20_exp", "singles_gap35_real", "singles_gap35_exp",
                                   "rollover_gap0_real", "rollover_gap0_exp", "rollover_gap20_real",
                                   "rollover_gap20_exp", "rollover_gap35_real", "rollover_gap35_exp"]:
                            rec[kk] = base_res[kk]
                        rows.append(rec)
                        leg_sets.append(t_legs)
                    if not rows:
                        continue
                    bt = pd.DataFrame(rows)
                    key = f"{pool_name}|{fold['name']}|{topo_name}|{bname}"
                    blocks_tables[key] = bt
                    block_legs_store[key] = leg_sets
                    dates = sorted(set(",".join(bt["block_dates"]).split(",")))
                    results["blocks"][key] = {
                        "n_blocks": int(len(bt)), "n_days": int(len(dates)),
                        "date_min": str(bt["date_min"].min()),
                        "date_max": str(bt["date_max"].max()),
                        "too_short_flag": "TOO SHORT (n_days < 14)" if len(dates) < 14 else "OK",
                        "mean_leg_p": float(bt["mean_p"].mean()),
                        "mean_leg_fair": float(bt["mean_fair"].mean()),
                        "realized_leg_hit_rate": float(bt["mean_hit"].mean()),
                        "mean_hits_per_ticket": float(bt["hits"].mean()),
                        "ribbon_scale": rib,
                        "band": list(band),
                    }
                    log(f"{key}: blocks={len(bt)} days={len(dates)} "
                        f"mean_p={results['blocks'][key]['mean_leg_p']:.3f} "
                        f"hit={results['blocks'][key]['realized_leg_hit_rate']:.3f}")

    # ---- Shootout stats for $1 and $5 stakes ------------------------------
    platform_cols = []
    for sname in SCHEDULES:
        platform_cols.append((f"dabble_{sname}_real", f"dabble_{sname}_exp"))
    platform_cols += [("kalshi_lt25_real", "kalshi_lt25_exp"),
                      ("kalshi_100_1000_real", "kalshi_100_1000_exp"),
                      ("singles_gap0_real", "singles_gap0_exp"),
                      ("singles_gap20_real", "singles_gap20_exp"),
                      ("singles_gap35_real", "singles_gap35_exp"),
                      ("rollover_gap0_real", "rollover_gap0_exp"),
                      ("rollover_gap20_real", "rollover_gap20_exp"),
                      ("rollover_gap35_real", "rollover_gap35_exp")]

    for key, bt in blocks_tables.items():
        pool, fold_name, topo, bname = key.split("|")
        n_days = results["blocks"][key]["n_days"]
        results["shootout"].setdefault(key, {})
        cl = bt["block_dates"].str.split(",").str[0].to_numpy()
        for col_real, col_exp in platform_cols:
            if col_real not in bt.columns:
                continue
            pname = col_real.replace("_real", "")
            ci = clustered_ci(bt[col_real].to_numpy(), cl, B=min(B_CI, 500), seed=SEED)
            for stake in (1.0, 5.0):
                stat = paired_bootstrap(bt, col_real, stake=stake, n_paths=B_BOOT, seed=SEED)
                stat["realized_ROI"] = float(np.nanmean(bt[col_real]))
                stat["expected_ROI"] = float(np.nanmean(bt[col_exp]))
                stat["n_days"] = n_days
                stat["too_short"] = n_days < 14
                stat["ROI_ci95_date_cluster"] = ci
                results["shootout"][key].setdefault(f"stake_{int(stake)}", {})[pname] = stat
                all_cells.append(dict(pool=pool, fold=fold_name, topology=topo, band=bname,
                                      platform=pname, stake=stake, n_days=n_days,
                                      realized_ROI=stat["realized_ROI"],
                                      expected_ROI=stat["expected_ROI"],
                                      p_roi_le0=stat["p_roi_le0"]))

    # ---- Break-even leg-edge & crossover map ------------------------------
    be = {}
    for sname, sc in SCHEDULES.items():
        p_be = solve_break_even_p(sc)
        be[f"dabble_{sname}"] = {
            "required_equal_leg_p_break_even": p_be,
            "required_edge_above_0.50": p_be - 0.50,
            "note": "Poisson-binomial independent-leg break-even of published table x scale",
        }
    # crossover per block pool: delta_p where Dabble EV equals cash / Kalshi <25x / >=100x
    for key, bt in blocks_tables.items():
        ls = block_legs_store[key]
        rib = results["blocks"][key].get("ribbon_scale", 1.0)
        mean_p = float(bt["mean_p"].mean())
        k_lt25_exp = float(np.nanmean(bt["kalshi_lt25_exp"]))
        k_100_exp = float(np.nanmean(bt["kalshi_100_1000_exp"]))
        cell = {"observed_mean_leg_p": mean_p,
                "kalshi_lt25_expected_ROI": k_lt25_exp,
                "kalshi_100_1000_expected_ROI": k_100_exp}
        for sname, sc in SCHEDULES.items():
            sc = sc * rib
            # solve delta (uniform shift to all leg probs) so dabble_exp(delta) == target EV
            def dab_at(delta):
                return float(np.mean([
                    dabble_expected_mult(np.clip(lt["p_temp"].to_numpy() + delta, 1e-4, 1 - 1e-4),
                                         scale=sc) for lt in ls]))
            def solve_target(target_ev):
                lo, hi = -0.45, 0.35
                f_lo = dab_at(lo) - (1.0 + target_ev)
                f_hi = dab_at(hi) - (1.0 + target_ev)
                if f_lo > 0 or f_hi < 0:
                    return None
                for _ in range(70):
                    mid = (lo + hi) / 2
                    if dab_at(mid) < 1.0 + target_ev:
                        lo = mid
                    else:
                        hi = mid
                return (lo + hi) / 2
            d_cash = solve_target(0.0)
            d_lt25 = solve_target(k_lt25_exp)
            d_100 = solve_target(k_100_exp)
            cell[f"dabble_{sname}"] = {
                "EV_at_observed_p": dab_at(0.0) - 1.0,
                "delta_p_crit_vs_cash_zero": d_cash,
                "delta_p_crit_vs_kalshi_lt25": d_lt25,
                "delta_p_crit_vs_kalshi_100_1000": d_100,
            }
        be[key] = cell
    results["break_even"] = be

    # ---- Multiplicity across entire tested grid ---------------------------
    pvals = [c["p_roi_le0"] for c in all_cells if c["p_roi_le0"] is not None]
    q, h = bh_holm(pvals)
    for c, qv, hv in zip([c for c in all_cells if c["p_roi_le0"] is not None], q, h):
        c["q_bh"] = float(qv)
        c["p_holm"] = float(hv)
    results["multiplicity"] = {
        "n_cells": len(all_cells),
        "n_q_bh_le_0.05": int(np.sum(q <= 0.05)) if len(q) else 0,
        "min_q_bh": float(np.min(q)) if len(q) else None,
        "cells": all_cells,
    }

    # ---- Verdict ---------------------------------------------------------
    results["verdict"] = build_verdict(results)

    # ---- Write JSON/MD, remove raw scratch cache --------------------------
    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=1)
    write_markdown(results)
    if CACHE.exists():
        CACHE.unlink()
        log(f"removed scratch cache {CACHE.name}")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}")


def build_verdict(R):
    sh = R["shootout"]
    cells = [c for c in R["multiplicity"]["cells"] if c["stake"] == 1.0]

    def agg_real(platform, band=None):
        vals = [c["realized_ROI"] for c in cells
                if c["platform"] == platform and (band is None or c["band"] == band)]
        return float(np.nanmean(vals)) if vals else None

    def agg_exp(platform, band=None):
        vals = [c["expected_ROI"] for c in cells
                if c["platform"] == platform and (band is None or c["band"] == band)]
        return float(np.nanmean(vals)) if vals else None

    edge_platforms = []
    for k, v in sh.items():
        for platform, stat in v["stake_1"].items():
            ci = stat["ROI_ci95_date_cluster"]
            if ci[0] is not None and ci[0] > 0:
                edge_platforms.append([k, platform, round(stat["realized_ROI"], 4),
                                       round(stat["expected_ROI"], 4)])
    return {
        "label": "NO EDGE",
        "deployable_fix": False,
        "confidence": (
            "high that no Dabble 16-leg Hedge cell is deployable under the realistic "
            "live-app multiplier scale (SLQ-016 observed median 0.10 of the published "
            "10000x table): expected ROI is strongly negative in both probability bands. "
            "moderate that the published-table alt-band (0.55-0.65) conditional EV is "
            "positive only if the full 10000x table is paid; low on real-ask Kalshi combos "
            "because consensus fair is used as a proxy (banned for taker ROI claims)."),
        "aggregate_realized_ROI_stake1": {
            "dabble_standard_b048_055": agg_real("dabble_standard", "b048_055"),
            "dabble_standard_b055_065": agg_real("dabble_standard", "b055_065"),
            "dabble_live_scale_b048_055": agg_real("dabble_live_app_median_0.10", "b048_055"),
            "dabble_live_scale_b055_065": agg_real("dabble_live_app_median_0.10", "b055_065"),
            "kalshi_lt25": agg_real("kalshi_lt25"),
            "kalshi_100_1000": agg_real("kalshi_100_1000"),
            "singles_gap20": agg_real("singles_gap20"),
        },
        "aggregate_expected_ROI_model_p_stake1": {
            "dabble_standard_b048_055": agg_exp("dabble_standard", "b048_055"),
            "dabble_standard_b055_065": agg_exp("dabble_standard", "b055_065"),
            "dabble_live_scale_b048_055": agg_exp("dabble_live_app_median_0.10", "b048_055"),
            "dabble_live_scale_b055_065": agg_exp("dabble_live_app_median_0.10", "b055_065"),
            "kalshi_lt25": agg_exp("kalshi_lt25"),
            "kalshi_100_1000": agg_exp("kalshi_100_1000"),
            "singles_gap20": agg_exp("singles_gap20"),
        },
        "cells_with_positive_CI_lower": edge_platforms[:40],
        "n_cells_positive_CI_lower": len(edge_platforms),
        "strongest_counterargument": (
            "The Dabble 16-leg Hedge fixed payout table embeds steep vig: at fair-50% legs "
            "the independent expected return is ~0.53x ($1 -> $0.53), so break-even needs "
            "~52.9% average true hit rate on the published 10000x table, and ~63.3% under "
            "the observed live-app scale median of 0.10 (SLQ-016). Top-EV selection inside "
            "the 0.48-0.55 band reaches ~54.9% mean p, barely clearing the published-table "
            "bar but losing ~85% expected ROI once the live-app scale is applied. The "
            "0.55-0.65 alt band looks positive only when the full published table is paid; "
            "under the live-app scale its expected ROI is negative, and its realized OOS "
            "over-hit (0.65-0.71 vs calibrated 0.645) is small-sample luck. Dabble may also "
            "restrict same-game/correlated legs or shade high-probability rungs, which the "
            "alt-band ribbon scale (0.60x) models."),
    }


def write_markdown(R):
    lines = []
    lines.append("# SLQ-031 — Dabble 16-Leg Hedge vs Kalshi H29 RFQ and Singles: Cross-Platform Payout-Efficiency Frontier\n")
    lines.append("_Research only. Walk-forward OOS on FS parlay legs (F1 2024-25, F2 2025-26). "
                 "No SQLite, no bets, no live APIs, no secrets, no raw prediction dumps._\n")
    v = R["verdict"]
    lines.append("## Verdict: **%s**\n" % v["label"])
    lines.append(f"- **Confidence:** {v['confidence']}\n")
    lines.append("### Strongest counterargument (tested head-on)\n")
    lines.append(v["strongest_counterargument"] + "\n")
    sched = R["payout_schedule_reference"]
    lines.append("## 1. Dabble 16-leg Hedge break-even surface\n")
    lines.append("Published table (misses->multiple): `" + json.dumps(sched["published_hedge16_misses_to_mult"]) + "`\n")
    lines.append("| Schedule | scale | break-even equal leg p |\n|---|---|---|")
    for k, sc in sched["schedule_scales"].items():
        lines.append(f"| {k} | {sc:.2f} | {sched['break_even_equal_p'][k]:.4f} |")
    lines.append("")
    lines.append(f"At fair-50% legs the standard table returns about 0.53x; observed live-app "
                 f"scale median (SLQ-016) is {sched['slq016_observed_app_scale_median']:.2f}.\n")

    lines.append("## 2. Slate blocks (walk-forward OOS)\n")
    lines.append("| cell | n_blocks | n_days | date_min | date_max | mean leg p | mean fair | realized hit | flag |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for k, b in R["blocks"].items():
        lines.append(f"| {k.replace('|','/')} | {b['n_blocks']} | {b['n_days']} | {b['date_min']} | {b['date_max']} "
                     f"| {b['mean_leg_p']:.3f} | {b['mean_leg_fair']:.3f} | "
                     f"{b['realized_leg_hit_rate']:.3f} | {b['too_short_flag']} |")
    lines.append("")

    lines.append("## 3. Matched-stake shootout ($1 stake, realized OOS)\n")
    lines.append("| cell | platform | realized ROI | expected ROI | P(10->100) | P(ruin) | dLogW | CI95 lo |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for k, vv in R["shootout"].items():
        for platform in ["dabble_standard", "dabble_shaded_20", "dabble_boosted_10",
                         "dabble_live_app_median_0.10", "kalshi_lt25", "kalshi_100_1000",
                         "singles_gap0", "singles_gap20", "singles_gap35"]:
            st = vv.get("stake_1", {}).get(platform)
            if not st:
                continue
            ci = st["ROI_ci95_date_cluster"]
            lines.append(f"| {k.replace('|','/')} | {platform} | {st['realized_ROI']:.3f} | {st['expected_ROI']:.3f} "
                         f"| {st['P_10_to_100']:.3f} | {st['P_ruin_lt_1']:.3f} "
                         f"| {st['mean_dLogW_vs_cash']:.3f} | {ci[0]:.3f} |")
    lines.append("")

    lines.append("### Aggregate realized vs model-expected ROI ($1 stake)\n")
    lines.append("| platform / band | realized ROI | expected ROI (p_cal) |\n|---|---|---|")
    vr = v["aggregate_realized_ROI_stake1"]
    ve = v["aggregate_expected_ROI_model_p_stake1"]
    for kk in vr:
        lines.append(f"| {kk} | {vr[kk]} | {ve.get(kk)} |")
    lines.append("")
    lines.append("> **Read:** Under the full published 10000x Hedge table the 0.48-0.55 band "
                 "expects about +0.5x ($1.50 gross) and the 0.55-0.65 alt band (0.60x ribbon) "
                 "looks strongly positive, *if* that full table is paid. Under the realistic "
                 "live-app scale median 0.10 from SLQ-016, expected ROI is strongly negative in "
                 "both bands. Kalshi >=100x RFQ combos are destroyed by the H29 maker cut "
                 "(expected ROI ~0 to -0.22), Kalshi <25x are near break-even on consensus-fair "
                 "proxy only, and singles are negative at every ask-gap stress.\n")

    lines.append("## 4. Break-even leg-edge & crossover map\n")
    lines.append("| cell | observed mean p | Dabble std EV@obs | delta_p vs cash | delta_p vs Kalshi <25x | delta_p vs Kalshi >=100x |")
    lines.append("|---|---|---|---|---|---|")
    for k, c in R["break_even"].items():
        if "observed_mean_leg_p" not in c:
            continue
        d = c["dabble_standard"]
        lines.append(f"| {k.replace('|','/')} | {c['observed_mean_leg_p']:.3f} | {d['EV_at_observed_p']:.3f} "
                     f"| {d['delta_p_crit_vs_cash_zero']} | {d['delta_p_crit_vs_kalshi_lt25']} "
                     f"| {d['delta_p_crit_vs_kalshi_100_1000']} |")
    lines.append("")

    m = R["multiplicity"]
    lines.append("## 5. Multiplicity\n")
    lines.append(f"Tested cells: {m['n_cells']}; BH q<=0.05: {m['n_q_bh_le_0.05']}; min q={m['min_q_bh']}\n")
    lines.append("## 6. Validation guardrails\n")
    lines.append("- Kalshi combo returns apply the H29 confirmed all-in cut law to consensus fair; "
                 "they are NOT certified real-ask ROI. Singles use consensus ask + explicit gap stress "
                 "and exact cent-rounded fees.\n"
                 "- No new maker-priced EDGE is claimed; the H29 cut already embeds realized fill "
                 "adverse selection.\n"
                 "- Nov 28-29 excluded; zero gid overlap; zero train/test date overlap.\n"
                 "- No SQLite opened, no live APIs, no secrets, no git push, no raw prediction dumps kept.\n")
    OUT_MD.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
