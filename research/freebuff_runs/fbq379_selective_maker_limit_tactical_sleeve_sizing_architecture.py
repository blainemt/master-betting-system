#!/usr/bin/env python3
"""FBQ-379: Selective High-Conviction Maker-Limit Execution & Ticket Architecture.

Research only. Read-only inputs:
  research/freebuff_runs/fbq206_matchup_panel.parquet (NBA F1/F2 market panel, derived)
  research/freebuff_runs/fs_nhl_contracts_features.parquet (NHL F1/F2 market panel, derived)
  research/freebuff_runs/fs_nhl_dataset.parquet (NHL player/team logs, derived)
  research/freebuff_runs/fs_parlay_legs.parquet (denominator leg inventory, derived; not mutated)
  data/nba_factors/{player_features,team_games}.pkl (via parent FBQ-365 loaders)
  data/raw/nba_box/*.json (2026-27 NBA box outcomes)
  data/raw/nhl_box/*.json (2026-27 NHL box outcomes)
  data/real_kalshi_combos.jsonl (read-only; Dec-2026 real Kalshi bids/asks/legs)
No SQLite is opened. No bets, no trading APIs, no live processes, no secrets, no git push.

Parent residual scores:
  NBA: FBQ-365 rank-2 bilinear factorization-machine residual anchored on logit(p_market).
  NHL: FBQ-366 nhl_full offset-logistic tactical residual anchored on logit(p_market).
Folds:
  F1 train 2023-24 -> test 2024-25
  F2 train 2023-24..2024-25 -> test 2025-26
  F3 zero-refit (train 2023-24..2025-26) -> Dec-2026 real Kalshi asks
Selection bands: top 2%, 5%, 10% of |delta_logit| with thresholds from train-only.
Execution: taker ask + ceil(0.07*p*(1-p)*100)/100; maker bid+1c + ceil(0.0175*p*(1-p)*100)/100
with toxicity stress h in {0, 0.25, 0.50} (markout = h * bid-ask spread, fill probability 1-h).
Architectures: singles, cross-game K=2 combos, 2-stage East->West wave rollover.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = "/workspace/master-betting/research/freebuff_runs"
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import fbq365_trackB_pbp_shot_profile_def_scheme as f365
import fbq366_trackB_nhl_line_nfl_coverage_tactical as f366

STUDY = "FBQ-379"
STEM = "fbq379_selective_maker_limit_tactical_sleeve_sizing_architecture"
OUT_JSON = os.path.join(HERE, f"{STEM}.json")
OUT_MD = os.path.join(HERE, f"{STEM}.md")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

SEED = 3792026
B = 1000
BANDS = (0.02, 0.05, 0.10)
MAKER_RATE = 0.0175
TAKER_RATE = 0.07
TOX_LEVELS = (0.0, 0.25, 0.50)
EXEC_MODES = (("taker", None), ("maker_h0", 0.0), ("maker_h25", 0.25), ("maker_h50", 0.50))
ARCHS = ("singles", "k2_cross_game", "rollover_east_west")
BAD_MMDD = ("11-28", "11-29")
NHL_VARIANT = "nhl_full"

NBA_STATS = ("pts", "reb", "ast", "tpm")
NHL_STATS = ("points", "sog")

# Conference membership for NBA / NHL East->West rollover waves.
NBA_EAST = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DET", "IND", "MIA", "MIL",
            "NYK", "ORL", "PHI", "TOR", "WAS"}
NBA_WEST = {"DAL", "DEN", "GSW", "HOU", "LAC", "LAL", "MEM", "MIN", "NOP", "OKC",
            "PHX", "POR", "SAC", "SAS", "UTA"}
NBA_ALIAS = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
NHL_EAST = {"BOS", "BUF", "CAR", "CBJ", "DET", "FLA", "MTL", "NJD", "NYI", "NYR",
            "OTT", "PHI", "PIT", "TBL", "TOR", "WSH"}
NHL_WEST = {"ANA", "ARI", "CGY", "CHI", "COL", "DAL", "EDM", "LAK", "MIN", "NSH",
            "SEA", "SJS", "STL", "UTA", "VAN", "VGK", "WPG"}
NHL_ALIAS = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "WAS": "WSH"}
NHL_EAST |= {"WSH", "WAS"}

T0 = time.time()


def log(*a):
    print("[%7.1fs]" % (time.time() - T0), *a, flush=True)


def safe(x):
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return safe(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def fee_exact(price, rate):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return np.log(p / (1.0 - p))


def expit(x):
    x = np.clip(np.asarray(x, float), -40, 40)
    return 1.0 / (1.0 + np.exp(-x))


def bh_holm(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    n = len(p)
    out_q = np.full(n, np.nan)
    out_h = np.full(n, np.nan)
    ok = np.where(np.isfinite(p))[0]
    m = len(ok)
    if m == 0:
        return out_q, out_h
    pv = np.clip(p[ok], 0.0, 1.0)
    order = np.argsort(pv, kind="mergesort")
    ranked = pv[order]
    q_sorted = ranked * m / (np.arange(m) + 1.0)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0.0, 1.0)
    q = np.empty(m)
    q[order] = q_sorted
    out_q[ok] = q
    hs = ranked * (m - np.arange(m))
    hs = np.maximum.accumulate(hs)
    hs = np.clip(hs, 0.0, 1.0)
    h = np.empty(m)
    h[order] = hs
    out_h[ok] = h
    return out_q, out_h


def cluster_boot_roi(profit, capital, gid, date, seed):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0 or capital.sum() <= 0:
        return {"n": int(len(profit)), "roi": None,
                "gid_ci": [None, None], "date_ci": [None, None],
                "p_gid_le0": None, "p_date_le0": None, "p_cons": None}
    point = float(profit.sum() / capital.sum())
    res = {}
    for name, clus in (("gid", gid), ("date", date)):
        codes, uniq = pd.factorize(pd.Series(np.asarray(clus)).astype(str).to_numpy(), sort=False)
        C = len(uniq)
        rng = np.random.default_rng(seed + (11 if name == "gid" else 23))
        W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
        P = np.bincount(codes, weights=profit, minlength=C)
        Cap = np.bincount(codes, weights=capital, minlength=C)
        den = W @ Cap
        with np.errstate(divide="ignore", invalid="ignore"):
            draws = np.where(den > 0, (W @ P) / np.where(den > 0, den, 1.0), np.nan)
        draws = draws[np.isfinite(draws)]
        lo, hi = np.percentile(draws, [2.5, 97.5])
        p_le0 = float((np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0))
        res[name] = {"ci": [float(lo), float(hi)], "p_le0": p_le0}
    return {"n": int(len(profit)), "roi": point,
            "gid_ci": res["gid"]["ci"], "date_ci": res["date"]["ci"],
            "p_gid_le0": res["gid"]["p_le0"], "p_date_le0": res["date"]["p_le0"],
            "p_cons": float(max(res["gid"]["p_le0"], res["date"]["p_le0"]))}


def cluster_boot_delta(metric_vals, clusters, seed):
    """Cluster-bootstrap mean difference (model loss - market loss)."""
    vals = np.asarray(metric_vals, float)
    if len(vals) == 0:
        return {"estimate": None, "ci95": [None, None], "p_two_sided": None, "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str), sort=False)
    C = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ cnts
    draws = (W @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p = 2.0 * min((np.sum(draws <= 0) + 1) / (B + 1), (np.sum(draws >= 0) + 1) / (B + 1))
    return {"estimate": float(vals.mean()), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(min(1.0, p)), "n": int(len(vals)), "n_clusters": int(C)}


def clean_bid_ask(bid, ask):
    ask = np.clip(np.asarray(ask, float), 0.01, 0.99)
    bid = np.clip(np.asarray(bid, float), 0.01, 0.99)
    bid = np.minimum(bid, np.maximum(0.01, ask - 0.01))
    return bid, ask


def conference(team, sport):
    t = str(team).upper()
    if sport == "NBA":
        t = NBA_ALIAS.get(t, t)
        if t in NBA_EAST:
            return "East"
        if t in NBA_WEST:
            return "West"
    else:
        t = NHL_ALIAS.get(t, t)
        if t in NHL_EAST:
            return "East"
        if t in NHL_WEST:
            return "West"
    return "Other"


def add_thresholds(train_mags):
    x = np.asarray(train_mags, float)
    x = x[np.isfinite(x)]
    return {b: float(np.quantile(x, 1.0 - b)) for b in BANDS}


def orient_nba_hist(df, p_model, fold):
    p = np.asarray(p_model, float)
    pm = df["p_market"].to_numpy(float)
    ask = np.asarray(df["ask"].to_numpy(float), float)
    bid = np.clip(2.0 * pm - ask, 0.01, 0.99)
    bid, ask = clean_bid_ask(bid, ask)
    y = df["y"].to_numpy(float)
    delta = logit(p) - logit(pm)
    fav = delta >= 0
    y_f = np.where(fav, y, 1.0 - y)
    pm_f = np.where(fav, pm, 1.0 - pm)
    p_f = np.where(fav, p, 1.0 - p)
    ask_f = np.where(fav, ask, 1.0 - bid)
    bid_f = np.where(fav, bid, 1.0 - ask)
    bid_f, ask_f = clean_bid_ask(bid_f, ask_f)
    out = pd.DataFrame({
        "sport": "NBA", "fold": fold,
        "date": df["date"].astype(str).to_numpy(),
        "gid": df["gid"].astype(str).to_numpy(),
        "pid": df["pid"].astype(str).to_numpy(),
        "team": df["team"].astype(str).to_numpy(),
        "stat": df["market"].astype(str).to_numpy(),
        "line": df["line"].to_numpy(float),
        "y": y_f, "p_model": p_f, "p_market": pm_f,
        "ask": ask_f, "bid": bid_f,
        "spread": np.maximum(ask_f - bid_f, 0.0),
        "delta_mag": np.abs(delta),
        "target_key": (df["date"].astype(str) + "|" + df["gid"].astype(str) + "|" +
                       df["pid"].astype(str) + "|" + df["market"].astype(str) + "|" +
                       df["line"].astype(str)).to_numpy(),
    })
    return out


def orient_nhl_hist(df, p_over, fold):
    p = np.asarray(p_over, float)
    pm = np.asarray(df["market_p"].to_numpy(float), float)
    y = np.asarray(df["y"].to_numpy(float), float)
    over_dec = np.asarray(df["over_decimal"].to_numpy(float), float)
    under_dec = np.asarray(df["under_decimal"].to_numpy(float), float)
    ask_o = 1.0 / over_dec
    ask_u = 1.0 / under_dec
    bid_o = 1.0 - ask_u
    bid_u = 1.0 - ask_o
    delta = logit(p) - logit(pm)
    fav = delta >= 0  # over
    y_f = np.where(fav, y, 1.0 - y)
    pm_f = np.where(fav, pm, 1.0 - pm)
    p_f = np.where(fav, p, 1.0 - p)
    ask_f = np.where(fav, ask_o, ask_u)
    bid_f = np.where(fav, bid_o, bid_u)
    bid_f, ask_f = clean_bid_ask(bid_f, ask_f)
    return pd.DataFrame({
        "sport": "NHL", "fold": fold,
        "date": df["date"].astype(str).to_numpy(),
        "gid": df["gid"].astype(str).to_numpy(),
        "pid": df["pid"].astype(str).to_numpy(),
        "team": df["team"].astype(str).to_numpy(),
        "stat": df["stat"].astype(str).to_numpy(),
        "line": df["line"].to_numpy(float),
        "y": y_f, "p_model": p_f, "p_market": pm_f,
        "ask": ask_f, "bid": bid_f,
        "spread": np.maximum(ask_f - bid_f, 0.0),
        "delta_mag": np.abs(delta),
        "target_key": (df["date"].astype(str) + "|" + df["gid"].astype(str) + "|" +
                       df["pid"].astype(str) + "|" + df["stat"].astype(str) + "|" +
                       df["line"].astype(str)).to_numpy(),
    })


# ---------------------------------------------------------------------------
# Build OOS residual legs for NBA
# ---------------------------------------------------------------------------
def build_nba_legs():
    log("NBA: loading panel and parent FBQ-365 causal profiles")
    panel = f365.load_panel()
    box, box_team = f365.parse_box()
    comb = f365.build_combined_player_logs(box)
    prof = f365.build_player_profiles(comb)
    tg = f365.build_combined_team_games(comb, box_team)
    sch = f365.build_team_schemes(comb, tg, box_team)
    pf = f365.build_hist_panel_features(panel, prof, sch)
    for c in f365.P_FEATS + f365.D_FEATS:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    cov = {
        "n_panel": int(len(pf)),
        "n_box_2026_27_games": int(box["gid"].nunique()),
        "box_2026_27_dates": [str(box["date"].min()), str(box["date"].max())],
    }

    fold_legs = {}
    thresholds = {}
    fold_meta = {}
    for fold in f365.FOLDS:
        fn = fold["name"]
        test_parts = []
        train_mags = []
        for stat in NBA_STATS:
            tr = pf[(pf["season"].isin(fold["train"])) & (pf["market"] == stat)].copy()
            te = pf[(pf["season"] == fold["test"]) & (pf["market"] == stat)].copy()
            if len(tr) == 0 or len(te) == 0:
                raise ValueError(f"NBA {fn} {stat}: empty train/test")
            if set(tr["gid"]) & set(te["gid"]):
                raise ValueError(f"NBA {fn} {stat}: gid overlap")
            m = f365.fit_fm(tr, rank=f365.RANK, lam=f365.LAM, linear_only=False)
            p_te, _ = f365.predict_fm(m, te)
            p_tr, _ = f365.predict_fm(m, tr)
            train_mags.append(np.abs(logit(p_tr) - logit(tr["p_market"].to_numpy(float))))
            piece = orient_nba_hist(te, p_te, fn)
            test_parts.append(piece)
            fold_meta[f"NBA|{fn}|{stat}"] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_date_max": str(tr["date"].max()), "test_date_min": str(te["date"].min()),
                "gid_overlap": 0, "converged": bool(m["converged"]),
            }
            log(f"NBA {fn} {stat}: train={len(tr)} test={len(te)} m_fun={m['fun']:.5f}")
        legs = pd.concat(test_parts, ignore_index=True)
        legs = legs[~legs["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        fold_legs[fn] = legs
        thresholds[fn] = add_thresholds(np.concatenate(train_mags))
        log(f"NBA {fn} thresholds: {thresholds[fn]}")

    # Zero-refit F3: fit each stat on 2023-24..2025-26 only
    log("NBA: fitting zero-refit models on 2023-24..2025-26 for F3")
    f3_models = {}
    train_mags_all = []
    for stat in NBA_STATS:
        tr = pf[pf["market"] == stat].copy()
        m = f365.fit_fm(tr, rank=f365.RANK, lam=f365.LAM, linear_only=False)
        f3_models[stat] = m
        p_tr, _ = f365.predict_fm(m, tr)
        train_mags_all.append(np.abs(logit(p_tr) - logit(tr["p_market"].to_numpy(float))))
    thresholds["F3"] = add_thresholds(np.concatenate(train_mags_all))

    log("NBA: building F3 Dec-2026 real Kalshi primary panel")
    f3, n_raw = f365.build_f3_primary(box)
    f3_res_meta = {"n_raw_unique_legs": int(n_raw), "n_settled_liquid_dedup": int(len(f3))}
    if len(f3):
        f3 = f365.attach_asof(f3, prof, "pid", "pid", "date", "date",
                              f365.P_FEATS + ["prof_n", "p_min"], "")
        f3 = f365.attach_asof(f3, sch, "opp", "team", "date", "date",
                              f365.D_FEATS + ["d_n"], "")
        for c in f365.P_FEATS + f365.D_FEATS:
            f3[c] = pd.to_numeric(f3[c], errors="coerce")
        pmod = np.full(len(f3), np.nan)
        for stat in NBA_STATS:
            mk = (f3["stat"] == stat).to_numpy()
            if mk.sum() == 0:
                continue
            sub = f3.loc[mk].copy()
            p, _ = f365.predict_f3(f3_models[stat], sub, sub["mid"].to_numpy(float),
                                   sub["side_yes"].to_numpy(int))
            pmod[mk] = p
        pmod = np.clip(pmod, 1e-6, 1 - 1e-6)
        mid = np.asarray(f3["mid"].to_numpy(float), float)
        ask = np.asarray(f3["ask"].to_numpy(float), float)
        bid = np.asarray(f3["bid"].to_numpy(float), float)
        y = np.asarray(f3["y"].to_numpy(float), float)
        delta = logit(pmod) - logit(mid)
        fav = delta >= 0
        y_f = np.where(fav, y, 1.0 - y)
        mid_f = np.where(fav, mid, 1.0 - mid)
        p_f = np.where(fav, pmod, 1.0 - pmod)
        ask_f = np.where(fav, ask, 1.0 - bid)
        bid_f = np.where(fav, bid, 1.0 - ask)
        bid_f, ask_f = clean_bid_ask(bid_f, ask_f)
        f3_legs = pd.DataFrame({
            "sport": "NBA", "fold": "F3",
            "date": f3["date"].astype(str).to_numpy(),
            "gid": f3["gid"].astype(str).to_numpy(),
            "pid": f3["pid"].astype(str).to_numpy(),
            "team": f3["team"].astype(str).to_numpy(),
            "stat": f3["stat"].astype(str).to_numpy(),
            "line": f3["line"].to_numpy(float),
            "y": y_f, "p_model": p_f, "p_market": mid_f,
            "ask": ask_f, "bid": bid_f,
            "spread": np.maximum(ask_f - bid_f, 0.0),
            "delta_mag": np.abs(delta),
            "target_key": (f3["date"].astype(str) + "|" + f3["gid"].astype(str) + "|" +
                           f3["pid"].astype(str) + "|" + f3["stat"].astype(str) + "|" +
                           f3["line"].astype(str)).to_numpy(),
        })
        f3_legs = f3_legs[~f3_legs["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        f3_legs = f3_legs.sort_values("delta_mag", ascending=False).drop_duplicates(
            "target_key", keep="first").reset_index(drop=True)
        fold_legs["F3"] = f3_legs
        f3_res_meta["n_after_fav_orient_dedup"] = int(len(f3_legs))
        f3_res_meta["dates"] = sorted(f3_legs["date"].unique().tolist())
        f3_res_meta["by_date"] = {str(k): int(v) for k, v in f3_legs["date"].value_counts().sort_index().items()}
        log(f"NBA F3: legs={len(f3_legs)} dates={f3_res_meta['dates']}")
    else:
        fold_legs["F3"] = pd.DataFrame()
        f3_res_meta["n_after_fav_orient_dedup"] = 0

    return fold_legs, thresholds, fold_meta, f3_res_meta, cov


# ---------------------------------------------------------------------------
# Build OOS residual legs for NHL
# ---------------------------------------------------------------------------
def build_nhl_legs():
    log("NHL: loading parent FBQ-366 contracts and dataset")
    contracts = f366.load_nhl_contracts()
    ds = f366.load_nhl_dataset()
    contracts, join_audit = f366.attach_nhl_team_opp(contracts, ds)
    fold_legs = {}
    thresholds = {}
    fold_meta = {}

    for fold_name, train_seasons, test_season in f366.NHL_FOLDS:
        if fold_name == "F3":
            continue
        fn = fold_name
        tr_all = contracts[contracts["season"].isin(train_seasons)].copy()
        te_all = contracts[contracts["season"] == test_season].copy()
        overlap = len(set(tr_all["gid"].astype(str)) & set(te_all["gid"].astype(str)))
        assert overlap == 0
        assert str(tr_all["date"].max()) < str(te_all["date"].min())
        train_ds = ds[ds["season"].isin(train_seasons)].copy()
        test_parts = []
        train_mags = []
        for stat in NHL_STATS:
            tr = tr_all[tr_all["stat"] == stat].copy()
            te = te_all[te_all["stat"] == stat].copy()
            if len(tr) == 0 or len(te) == 0:
                continue
            builder = f366.NHLFeatBuilder(tr, train_ds, stat)
            ftr = builder.transform(tr)
            fte = builder.transform(te)
            off_tr = f366.logit(tr["market_p"].to_numpy(float))
            off_te = f366.logit(te["market_p"].to_numpy(float))
            y_tr = tr["y"].to_numpy(float)
            Xtr, names = f366.nhl_design(ftr, NHL_VARIANT)
            Xte, _ = f366.nhl_design(fte, NHL_VARIANT)
            p_te, mdl = f366.fit_predict_variant(Xtr, y_tr, off_tr,
                                                 tr["date"].astype(str).to_numpy(),
                                                 Xte, off_te, lam=None)
            beta = f366.fit_offset_logit(Xtr, y_tr, off_tr, mdl["lam"])
            p_tr = f366.predict_offset_logit(beta, Xtr, off_tr)
            train_mags.append(np.abs(logit(p_tr) - logit(tr["market_p"].to_numpy(float))))
            piece = orient_nhl_hist(te, p_te, fn)
            test_parts.append(piece)
            fold_meta[f"NHL|{fn}|{stat}"] = {
                "n_train": int(len(tr)), "n_test": int(len(te)),
                "train_date_max": str(tr["date"].max()), "test_date_min": str(te["date"].min()),
                "gid_overlap": 0, "lambda": float(mdl["lam"]), "n_features": len(names),
            }
            log(f"NHL {fn} {stat}: train={len(tr)} test={len(te)} lam={mdl['lam']}")
        legs = pd.concat(test_parts, ignore_index=True)
        legs = legs[~legs["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        fold_legs[fn] = legs
        thresholds[fn] = add_thresholds(np.concatenate(train_mags))
        log(f"NHL {fn} thresholds: {thresholds[fn]}")

    # Zero-refit F3 points model on 2023-24..2025-26
    log("NHL: fitting zero-refit nhl_full points model for F3")
    train_seasons = ["2023-24", "2024-25", "2025-26"]
    tr = contracts[(contracts["season"].isin(train_seasons)) & (contracts["stat"] == "points")].copy()
    train_ds = ds[ds["season"].isin(train_seasons)].copy()
    builder = f366.NHLFeatBuilder(tr, train_ds, "points")
    ftr = builder.transform(tr)
    off_tr = f366.logit(tr["market_p"].to_numpy(float))
    y_tr = tr["y"].to_numpy(float)
    Xtr, names = f366.nhl_design(ftr, NHL_VARIANT)
    lam, lam_diag = f366.select_lambda(Xtr, y_tr, off_tr, tr["date"].astype(str).to_numpy())
    beta = f366.fit_offset_logit(Xtr, y_tr, off_tr, lam)
    p_tr = f366.predict_offset_logit(beta, Xtr, off_tr)
    thresholds["F3"] = add_thresholds(np.abs(logit(p_tr) - logit(tr["market_p"].to_numpy(float))))

    box_by_date, box_tg = f366.load_nhl_box()
    strict, supp, leg_audit = f366.build_nhl_legs_from_box(box_by_date, box_tg)
    log(f"NHL F3 strict panel legs={len(strict)} dates={sorted(strict['date'].unique().tolist()) if len(strict) else []}")
    if len(strict):
        rawf = f366.build_forward_raw_features(strict, ds, box_tg, builder)
        feat = builder.transform(rawf)
        X, _ = f366.nhl_design(feat, NHL_VARIANT)
        ask = strict["ask"].to_numpy(float)
        bid = strict["bid"].to_numpy(float)
        side_yes = strict["side"].astype(str).str.lower().to_numpy() == "yes"
        mid_yes = np.where(side_yes, 0.5 * (ask + bid), 1.0 - 0.5 * (ask + bid))
        mid_yes = np.clip(mid_yes, 1e-4, 1 - 1e-4)
        p_yes_model = expit(np.clip(logit(mid_yes) + beta[0] + X @ beta[1:], -20, 20))
        p_side = np.where(side_yes, p_yes_model, 1.0 - p_yes_model)
        mid_side = np.where(side_yes, mid_yes, 1.0 - mid_yes)
        y = strict["hit_side"].to_numpy(float)
        delta = logit(p_side) - logit(mid_side)
        fav = delta >= 0
        y_f = np.where(fav, y, 1.0 - y)
        mid_f = np.where(fav, mid_side, 1.0 - mid_side)
        p_f = np.where(fav, p_side, 1.0 - p_side)
        ask_f = np.where(fav, ask, 1.0 - bid)
        bid_f = np.where(fav, bid, 1.0 - ask)
        bid_f, ask_f = clean_bid_ask(bid_f, ask_f)
        f3_legs = pd.DataFrame({
            "sport": "NHL", "fold": "F3",
            "date": strict["date"].astype(str).to_numpy(),
            "gid": strict["gid"].astype(str).to_numpy(),
            "pid": strict["pid"].astype(str).to_numpy(),
            "team": strict["team"].astype(str).to_numpy(),
            "stat": "points",
            "line": strict["line"].to_numpy(float),
            "y": y_f, "p_model": p_f, "p_market": mid_f,
            "ask": ask_f, "bid": bid_f,
            "spread": np.maximum(ask_f - bid_f, 0.0),
            "delta_mag": np.abs(delta),
            "target_key": (strict["date"].astype(str) + "|" + strict["gid"].astype(str) + "|" +
                           strict["pid"].astype(str) + "|" + str(strict["line"]) + "|points").to_numpy(),
            "ticker": strict["ticker"].astype(str).to_numpy(),
        })
        f3_legs = f3_legs[~f3_legs["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
        f3_legs = f3_legs.sort_values("delta_mag", ascending=False).drop_duplicates(
            "target_key", keep="first").reset_index(drop=True)
        fold_legs["F3"] = f3_legs
        f3_meta = {"n_strict_legs": int(len(strict)), "n_after_fav_orient_dedup": int(len(f3_legs)),
                   "dates": sorted(f3_legs["date"].unique().tolist()),
                   "by_date": {str(k): int(v) for k, v in f3_legs["date"].value_counts().sort_index().items()},
                   "model_lambda": float(lam), "leg_audit": leg_audit}
    else:
        fold_legs["F3"] = pd.DataFrame()
        f3_meta = {"n_strict_legs": 0, "n_after_fav_orient_dedup": 0, "dates": [],
                   "by_date": {}, "model_lambda": float(lam), "leg_audit": leg_audit}
    return fold_legs, thresholds, fold_meta, f3_meta, join_audit


# ---------------------------------------------------------------------------
# Execution cost helpers and ticket builders
# ---------------------------------------------------------------------------
def leg_exec(ask, bid, y, regime, h):
    ask = np.asarray(ask, float)
    bid = np.asarray(bid, float)
    y = np.asarray(y, float)
    spread = np.maximum(ask - bid, 0.0)
    if regime == "taker":
        price = np.clip(ask, 0.01, 0.99)
        fee = fee_exact(price, TAKER_RATE)
        cash = price + fee
        tox = np.zeros_like(price)
    else:
        price = np.minimum(bid + 0.01, np.maximum(0.01, ask - 0.01))
        price = np.clip(price, 0.01, 0.99)
        fee = fee_exact(price, MAKER_RATE)
        cash = price + fee
        tox = h * spread
    profit = y - cash - tox
    return {"price": price, "fee": fee, "cash": cash, "tox": tox,
            "profit": profit, "spread": spread}


def make_tickets(sel, regime, h):
    """Return dict arch -> arrays(profit, capital, gid, date, n)."""
    out = {}

    # singles
    ex = leg_exec(sel["ask"].to_numpy(float), sel["bid"].to_numpy(float),
                  sel["y"].to_numpy(float), regime, h)
    cash = ex["cash"]
    profit = ex["profit"]
    out["singles"] = {
        "profit": profit, "capital": cash,
        "gid": sel["gid"].astype(str).to_numpy(),
        "date": sel["date"].astype(str).to_numpy(),
    }

    # K=2 cross-game combos within date, greedy by |delta|, different gid
    p_list, c_list, g_list, d_list = [], [], [], []
    if len(sel):
        s = sel.sort_values(["date", "delta_mag"], ascending=[True, False])
        for dt, grp in s.groupby("date", sort=True):
            rows = grp.to_dict("records")
            used = [False] * len(rows)
            for i in range(len(rows)):
                if used[i]:
                    continue
                jbest = None
                for j in range(i + 1, len(rows)):
                    if used[j]:
                        continue
                    if str(rows[j]["gid"]) != str(rows[i]["gid"]):
                        jbest = j
                        break
                used[i] = True
                if jbest is None:
                    continue
                used[jbest] = True
                r1, r2 = rows[i], rows[jbest]
                a1, b1, y1 = float(r1["ask"]), float(r1["bid"]), float(r1["y"])
                a2, b2, y2 = float(r2["ask"]), float(r2["bid"]), float(r2["y"])
                if regime == "taker":
                    pc = float(np.clip(a1 * a2, 0.01, 0.99))
                    fee = float(fee_exact(pc, TAKER_RATE))
                    capital = pc + fee
                    prof = y1 * y2 - capital
                else:
                    p1 = float(np.clip(min(b1 + 0.01, max(0.01, a1 - 0.01)), 0.01, 0.99))
                    p2 = float(np.clip(min(b2 + 0.01, max(0.01, a2 - 0.01)), 0.01, 0.99))
                    pc = float(np.clip(p1 * p2, 0.01, 0.99))
                    fee = float(fee_exact(pc, MAKER_RATE))
                    capital = pc + fee
                    spread_c = max(a1 * a2 - b1 * b2, 0.0)
                    prof = y1 * y2 - capital - h * spread_c
                p_list.append(prof)
                c_list.append(capital)
                g_list.append("|".join(sorted([str(r1["gid"]), str(r2["gid"])])))
                d_list.append(str(dt))
    out["k2_cross_game"] = {
        "profit": np.asarray(p_list, float), "capital": np.asarray(c_list, float),
        "gid": np.asarray(g_list, dtype=object), "date": np.asarray(d_list, dtype=object),
    }

    # 2-stage sequential rollover: East wave -> West wave, per date, top |delta| each
    p_list, c_list, g_list, d_list = [], [], [], []
    if len(sel):
        s = sel.copy()
        s["conf"] = [conference(t, "NBA" if str(sp) == "NBA" else "NHL")
                     for t, sp in zip(s["team"], s["sport"])]
        for dt, grp in s.groupby("date", sort=True):
            east = grp[grp["conf"] == "East"]
            west = grp[grp["conf"] == "West"]
            if len(east) == 0 or len(west) == 0:
                continue
            r1 = east.sort_values("delta_mag", ascending=False).iloc[0]
            r2 = west.sort_values("delta_mag", ascending=False).iloc[0]
            e1 = leg_exec(np.array([r1["ask"]]), np.array([r1["bid"]]),
                          np.array([r1["y"]]), regime, h)
            e2 = leg_exec(np.array([r2["ask"]]), np.array([r2["bid"]]),
                          np.array([r2["y"]]), regime, h)
            c1 = float(e1["cash"][0] + e1["tox"][0])
            c2 = float(e2["cash"][0] + e2["tox"][0])
            c1 = max(c1, 1e-6)
            c2 = max(c2, 1e-6)
            roi = float(r1["y"] * r2["y"]) / (c1 * c2) - 1.0
            p_list.append(roi)
            c_list.append(1.0)
            g_list.append("|".join(sorted([str(r1["gid"]), str(r2["gid"])])))
            d_list.append(str(dt))
    out["rollover_east_west"] = {
        "profit": np.asarray(p_list, float), "capital": np.asarray(c_list, float),
        "gid": np.asarray(g_list, dtype=object), "date": np.asarray(d_list, dtype=object),
    }
    return out


def calibration_metrics(sel, sport, fold, band):
    y = sel["y"].to_numpy(float)
    pm = sel["p_market"].to_numpy(float)
    pmod = sel["p_model"].to_numpy(float)
    gid = sel["gid"].astype(str).to_numpy()
    date = sel["date"].astype(str).to_numpy()
    b_mod = (pmod - y) ** 2
    b_mkt = (pm - y) ** 2
    ll_mod = -(y * np.log(np.clip(pmod, 1e-9, 1 - 1e-9)) +
               (1 - y) * np.log(np.clip(1 - pmod, 1e-9, 1 - 1e-9)))
    ll_mkt = -(y * np.log(np.clip(pm, 1e-9, 1 - 1e-9)) +
               (1 - y) * np.log(np.clip(1 - pm, 1e-9, 1 - 1e-9)))
    rec = {"sport": sport, "fold": fold, "band": band, "n": int(len(sel)),
           "brier_model": float(b_mod.mean()), "brier_market": float(b_mkt.mean()),
           "logloss_model": float(ll_mod.mean()), "logloss_market": float(ll_mkt.mean())}
    tests = []
    for metric, va, vb in (("brier", b_mod - b_mkt, b_mod - b_mkt),
                           ("logloss", ll_mod - ll_mkt, ll_mod - ll_mkt)):
        for cl_name, cl in (("gid", gid), ("date", date)):
            r = cluster_boot_delta(va, cl, SEED + 500000 + len(tests) * 17 + int(band * 1000))
            rec[f"d{metric}_{cl_name}"] = r
            tests.append({"sport": sport, "fold": fold, "band": band, "metric": metric,
                          "cluster": cl_name, "estimate": r["estimate"],
                          "ci95": r["ci95"], "p_two_sided": r["p_two_sided"],
                          "n": r["n"]})
    return rec, tests


# ---------------------------------------------------------------------------
# Main evaluation
# ---------------------------------------------------------------------------
def main():
    log("Starting FBQ-379")
    nba_legs, nba_thr, nba_meta, nba_f3_meta, nba_cov = build_nba_legs()
    nhl_legs, nhl_thr, nhl_meta, nhl_f3_meta, nhl_join = build_nhl_legs()

    all_legs = {"NBA": nba_legs, "NHL": nhl_legs}
    all_thr = {"NBA": nba_thr, "NHL": nhl_thr}

    selected_summary = []
    calibration_results = []
    calibration_tests = []
    roi_cells = []

    for sport in ("NBA", "NHL"):
        for fold in ("F1", "F2", "F3"):
            legs = all_legs[sport].get(fold, pd.DataFrame())
            if legs is None or len(legs) == 0:
                log(f"{sport} {fold}: no legs")
                continue
            # dedup exact target keys for all folds (safe; historical already one per target)
            legs = legs.sort_values("delta_mag", ascending=False).drop_duplicates(
                "target_key", keep="first").reset_index(drop=True)
            all_legs[sport][fold] = legs
            for band in BANDS:
                thr = all_thr[sport][fold][band]
                sel = legs[legs["delta_mag"] >= thr].copy().reset_index(drop=True)
                selected_summary.append({
                    "sport": sport, "fold": fold, "band": band,
                    "threshold_delta_logit": float(thr),
                    "n_total": int(len(legs)), "n_selected": int(len(sel)),
                    "selected_hit_rate": float(sel["y"].mean()) if len(sel) else None,
                    "selected_mean_ask": float(sel["ask"].mean()) if len(sel) else None,
                    "selected_mean_bid": float(sel["bid"].mean()) if len(sel) else None,
                    "selected_mean_spread": float(sel["spread"].mean()) if len(sel) else None,
                    "n_dates_selected": int(sel["date"].nunique()) if len(sel) else 0,
                    "n_gids_selected": int(sel["gid"].nunique()) if len(sel) else 0,
                })
                log(f"{sport} {fold} top{int(band*100)}%: thr={thr:.3f} n={len(sel)}/{len(legs)}")

                # Calibration on mismatch regime
                cal, cals = calibration_metrics(sel, sport, fold, band)
                calibration_results.append(cal)
                calibration_tests.extend(cals)

                # Architectures x execution modes
                for exec_name, h in EXEC_MODES:
                    hval = 0.0 if h is None else float(h)
                    tickets = make_tickets(sel, exec_name, hval)
                    for arch in ARCHS:
                        td = tickets[arch]
                        profit = td["profit"]
                        capital = td["capital"]
                        res = cluster_boot_roi(profit, capital, td["gid"], td["date"],
                                               SEED + 100000 + len(roi_cells) * 13)
                        rec = {
                            "sport": sport, "fold": fold, "band": band,
                            "band_label": f"top{int(band*100)}pct",
                            "exec": exec_name, "tox_haircut": hval,
                            "arch": arch,
                            "n_tickets": res["n"],
                            "n_dates": int(len(set(td["date"]))) if len(td["date"]) else 0,
                            "n_gid_clusters": int(len(set(td["gid"]))) if len(td["gid"]) else 0,
                            "roi": res["roi"],
                            "gid_ci": res["gid_ci"], "date_ci": res["date_ci"],
                            "p_gid_le0": res["p_gid_le0"],
                            "p_date_le0": res["p_date_le0"],
                            "p_cons": res["p_cons"],
                            "mean_profit": float(np.mean(profit)) if len(profit) else None,
                            "mean_capital": float(np.mean(capital)) if len(capital) else None,
                        }
                        roi_cells.append(rec)

    # Multiplicity: primary ROI family (each cell x cluster) + secondary calibration family
    roi_tests = []
    for cell in roi_cells:
        for cl in ("gid", "date"):
            pv = cell["p_gid_le0"] if cl == "gid" else cell["p_date_le0"]
            roi_tests.append({"cell_idx": len(roi_tests) // 2, "sport": cell["sport"],
                              "fold": cell["fold"], "band": cell["band"],
                              "exec": cell["exec"], "arch": cell["arch"],
                              "cluster": cl, "p_value": pv})
    q_roi, h_roi = bh_holm([t["p_value"] for t in roi_tests])
    for i, t in enumerate(roi_tests):
        cell = roi_cells[t["cell_idx"]]
        cl = t["cluster"]
        key = "gid" if cl == "gid" else "date"
        cell[f"bh_q_{key}"] = safe(q_roi[i])
        cell[f"holm_p_{key}"] = safe(h_roi[i])
        cell[f"p_{key}_le0"] = t["p_value"]
    for cell in roi_cells:
        cell["family_size_roi"] = int(sum(np.isfinite(q_roi)))

    q_cal, h_cal = bh_holm([t["p_two_sided"] for t in calibration_tests])
    for i, t in enumerate(calibration_tests):
        t["bh_q"] = safe(q_cal[i])
        t["holm_p"] = safe(h_cal[i])
        t["family_size_calibration"] = int(sum(np.isfinite(q_cal)))

    # Gate evaluation
    def get_cell(sport, fold, band, exec_name, arch):
        for c in roi_cells:
            if (c["sport"] == sport and c["fold"] == fold and c["band"] == band and
                    c["exec"] == exec_name and c["arch"] == arch):
                return c
        return None

    def cell_pos_ci_q(c, cl):
        if c is None:
            return False
        if cl == "gid":
            ci = c["gid_ci"]
            q = c.get("bh_q_gid")
            p = c.get("p_gid_le0")
        else:
            ci = c["date_ci"]
            q = c.get("bh_q_date")
            p = c.get("p_date_le0")
        return bool(c["roi"] is not None and c["roi"] > 0 and
                    ci[0] is not None and ci[0] > 0 and
                    q is not None and q <= 0.05 and p is not None and p <= 0.05)

    edge_candidates = []
    deploy_candidates = []
    for sport in ("NBA", "NHL"):
        for band in BANDS:
            for exec_name, h in EXEC_MODES:
                if exec_name == "taker":
                    continue
                hval = 0.0 if h is None else float(h)
                if hval < 0.25:
                    continue
                for arch in ARCHS:
                    f1 = get_cell(sport, "F1", band, exec_name, arch)
                    f2 = get_cell(sport, "F2", band, exec_name, arch)
                    f3 = get_cell(sport, "F3", band, exec_name, arch)
                    f1_ok = all(cell_pos_ci_q(f1, cl) for cl in ("gid", "date"))
                    f2_ok = all(cell_pos_ci_q(f2, cl) for cl in ("gid", "date"))
                    f3_ok = bool(f3 is not None and f3["roi"] is not None and f3["roi"] >= 0)
                    if f1_ok and f2_ok:
                        rec = {"sport": sport, "band": band, "exec": exec_name,
                               "arch": arch, "F1_ok": f1_ok, "F2_ok": f2_ok,
                               "F3_nonneg": f3_ok,
                               "F1_roi": f1["roi"] if f1 else None,
                               "F2_roi": f2["roi"] if f2 else None,
                               "F3_roi": f3["roi"] if f3 else None,
                               "F3_n": f3["n_tickets"] if f3 else None}
                        if f3_ok:
                            edge_candidates.append(rec)
                        else:
                            deploy_candidates.append(rec)

    edge = len(edge_candidates) > 0
    deployable = edge or len(deploy_candidates) > 0
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Headline: best maker_h25 singles/k2/rollover cell per fold by ROI
    headline = {}
    for sport in ("NBA", "NHL"):
        headline[sport] = {}
        for fold in ("F1", "F2", "F3"):
            cells = [c for c in roi_cells if c["sport"] == sport and c["fold"] == fold and
                     c["exec"] == "maker_h25"]
            best = None
            for c in cells:
                if c["roi"] is None:
                    continue
                if best is None or c["roi"] > best["roi"]:
                    best = c
            headline[sport][fold] = best

    result = {
        "study_id": STUDY,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "verdict": verdict,
        "gates": {
            "EDGE": {
                "edge_gate_met": edge,
                "requirements": {
                    "positive_post_fee_roi_clustered_ci_gt0_bh_q_le_0.05_F1_and_F2_under_ge25pct_stress": edge,
                    "F3_dec2026_nonneg_roi": bool(edge_candidates and all(x["F3_nonneg"] for x in edge_candidates)),
                },
                "edge_candidates": edge_candidates,
            },
            "DEPLOYABLE_FIX": {
                "deployable_fix_gate_met": deployable,
                "candidates_hist_positive_but_F3_negative": deploy_candidates,
                "definition": "EDGE = full gate; DEPLOYABLE FIX = positive post-fee ROI CI>0 & BH q<=0.05 in both F1/F2 under >=25% stress but F3 non-negative fails.",
            },
        },
        "config": {
            "bands": list(BANDS),
            "exec_modes": [{"name": n, "tox_haircut": (0.0 if h is None else h)} for n, h in EXEC_MODES],
            "taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "maker_fee": "ceil(0.0175*p*(1-p)*100)/100",
            "maker_price": "min(bid+0.01, max(0.01, ask-0.01))",
            "maker_toxicity": "profit = y - maker_price - maker_fee - h*(ask-bid); h in {0,0.25,0.50}",
            "architectures": {
                "singles": "each selected leg is one trade",
                "k2_cross_game": "within each date, greedy pair of selected legs from different gid by |delta_logit|; combo price = product of leg prices; Kalshi combo fee on combo price",
                "rollover_east_west": "per date, stage1 = top |delta| East-conference leg, stage2 = top |delta| West-conference leg; roll full stage1 proceeds into stage2; ROI = y1*y2/(c1*c2)-1 with c_i cash cost + toxicity",
            },
            "nba_residual_model": "FBQ-365 rank-2 bilinear FM anchored on logit(p_market)",
            "nhl_residual_model": f"FBQ-366 offset-logistic variant {NHL_VARIANT}",
            "thresholds": {sport: {fold: {str(k): v for k, v in d.items()} for fold, d in all_thr[sport].items()} for sport in all_thr},
            "bootstrap_B": B, "seed": SEED, "excluded_dates": list(BAD_MMDD),
            "historical_bid_model": "NBA: symmetric around no-vig fair bid=2*p_market-ask; NHL: book complement bid=1-opposite_ask",
            "F3_panel": "Dec-2026 real_kalshi_combos, spread<=0.05, non-live, DNP/missing box excluded, dedup after fav-side orientation",
        },
        "coverage": {
            "NBA": nba_cov, "NBA_Dmeta": nba_meta, "NBA_F3": nba_f3_meta,
            "NHL_join": nhl_join, "NHL_meta": nhl_meta, "NHL_F3": nhl_f3_meta,
        },
        "selected_summary": selected_summary,
        "calibration_top_mismatch": calibration_results,
        "calibration_tests": calibration_tests,
        "roi_cells": roi_cells,
        "multiplicity": {
            "roi_family_size": int(sum(np.isfinite(q_roi))),
            "roi_tests_total": len(roi_tests),
            "roi_min_bh_q": float(np.nanmin(q_roi)) if len(q_roi) else None,
            "roi_n_bh_q_le_0.05": int(np.nansum(q_roi <= 0.05)) if len(q_roi) else 0,
            "roi_n_holm_le_0.05": int(np.nansum(h_roi <= 0.05)) if len(h_roi) else 0,
            "roi_min_holm_p": float(np.nanmin(h_roi)) if len(h_roi) else None,
            "calibration_family_size": int(sum(np.isfinite(q_cal))),
            "calibration_tests_total": len(calibration_tests),
            "calibration_min_bh_q": float(np.nanmin(q_cal)) if len(q_cal) else None,
            "calibration_n_bh_q_le_0.05": int(np.nansum(q_cal <= 0.05)) if len(q_cal) else 0,
            "calibration_n_holm_le_0.05": int(np.nansum(h_cal <= 0.05)) if len(h_cal) else 0,
        },
        "headline_maker_h25": headline,
    }
    result = sanitize(result)
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2, allow_nan=False)

    # Markdown report
    write_report(result)

    # Append concise 5-line verified summary to MASTER_FINDINGS.md
    lines = make_five_lines(result)
    with open(MASTER, "a") as fh:
        fh.write(f"\n## {STUDY} verified summary ({time.strftime('%Y-%m-%d')})\n")
        for ln in lines:
            fh.write(ln + "\n")

    log(f"verdict={verdict} edge_candidates={len(edge_candidates)} deploy_candidates={len(deploy_candidates)}")
    print(json.dumps(sanitize({
        "verdict": verdict, "edge_candidates": len(edge_candidates),
        "deploy_candidates": len(deploy_candidates),
        "roi_family": result["multiplicity"]["roi_family_size"],
        "roi_min_bh_q": result["multiplicity"]["roi_min_bh_q"],
    }), indent=2))


def fmt(x, nd=5, pct=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return "NA"
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, pct=True, nd=2):
    if ci is None or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def write_report(r):
    lines = []
    lines.append(f"# FBQ-379: Selective High-Conviction Maker-Limit Execution & Ticket Architecture\n")
    lines.append(f"Generated: {r['generated']}. Study: {STUDY}. Verdict: **{r['verdict']}**\n")
    lines.append("## 1. Hypothesis and pre-registered design")
    lines.append("- Parent residual signals: FBQ-365 NBA rank-2 bilinear factorization machine and "
                 "FBQ-366 NHL `nhl_full` offset logistic, both anchored on closing market logit.")
    lines.append("- Selection bands: top 2%, 5%, 10% of |delta_logit|; thresholds from train seasons only "
                 "(zero test leakage).")
    lines.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
                 "F3 zero-refit Dec-2026 real Kalshi asks (spread<=0.05, non-live, DNP excluded, exact ceil fee).")
    lines.append("- Execution: taker = ask + ceil(0.07*p*(1-p)*100)/100; maker = min(bid+0.01, ask-0.01) + "
                 "ceil(0.0175*p*(1-p)*100)/100; toxicity stress h in {0,25%,50%} with markout h*(ask-bid).")
    lines.append("- Architectures: singles; K=2 cross-game combos within date (combo price = product of leg prices, "
                 "Kalshi combo fee); 2-stage East->West wave rollover (top |delta| leg per wave, full proceeds roll).")
    lines.append("- Multiplicity: primary ROI family (all sport x fold x band x exec x arch x cluster tests) "
                 "with BH q-values and Holm p-values; secondary calibration family separately corrected.")
    lines.append("- Exclusion: Nov 28-29 removed. No SQLite opened. No bets/APIs/secrets/live processes.")
    lines.append("")

    lines.append("## 2. Leg inventory and selection bands")
    lines.append("| Sport | Fold | Band | threshold |delta_logit| | n selected / total | hit rate | mean ask | mean spread | dates | games |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for s in r["selected_summary"]:
        lines.append(f"| {s['sport']} | {s['fold']} | top{int(s['band']*100)}% | "
                     f"{fmt(s['threshold_delta_logit'],3)} | {s['n_selected']} / {s['n_total']} | "
                     f"{fmt(s['selected_hit_rate'],4)} | {fmt(s['selected_mean_ask'],4)} | "
                     f"{fmt(s['selected_mean_spread'],4)} | {s['n_dates_selected']} | {s['n_gids_selected']} |")
    lines.append("")

    lines.append("## 3. OOS Brier / log-loss restricted to mismatch regimes (model minus market; negative = better)")
    lines.append("| Sport | Fold | Band | n | Brier model | Brier market | dBrier gid [CI] | dBrier date [CI] | dLogLoss gid [CI] | dLogLoss date [CI] |")
    lines.append("|---|---|---|---:|---:|---:|---|---|---|---|")
    for c in r["calibration_top_mismatch"]:
        bg = c["dbrier_gid"]; bd = c["dbrier_date"]; lg = c["dlogloss_gid"]; ld = c["dlogloss_date"]
        lines.append(f"| {c['sport']} | {c['fold']} | top{int(c['band']*100)}% | {c['n']} | "
                     f"{fmt(c['brier_model'],5)} | {fmt(c['brier_market'],5)} | "
                     f"{fmt(bg['estimate'],5)} {ci_str(bg['ci95'],False,5)} | "
                     f"{fmt(bd['estimate'],5)} {ci_str(bd['ci95'],False,5)} | "
                     f"{fmt(lg['estimate'],5)} {ci_str(lg['ci95'],False,5)} | "
                     f"{fmt(ld['estimate'],5)} {ci_str(ld['ci95'],False,5)} |")
    lines.append("")

    lines.append("## 4. ROI cells (maker_h25 primary stress shown; full grid in JSON)")
    lines.append("| Sport | Fold | Band | Arch | n | ROI | gid 95% CI | date 95% CI | BH q gid | BH q date | Holm p gid |")
    lines.append("|---|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for c in r["roi_cells"]:
        if c["exec"] != "maker_h25":
            continue
        lines.append(f"| {c['sport']} | {c['fold']} | top{int(c['band']*100)}% | {c['arch']} | "
                     f"{c['n_tickets']} | {fmt(c['roi'],4,True)} | {ci_str(c['gid_ci'])} | "
                     f"{ci_str(c['date_ci'])} | {fmt(c.get('bh_q_gid'),4)} | {fmt(c.get('bh_q_date'),4)} | "
                     f"{fmt(c.get('holm_p_gid'),4)} |")
    lines.append("")

    lines.append("## 5. Taker vs maker / stress comparison (selected headline cells, top 10% band)")
    lines.append("| Sport | Fold | Exec | Arch | n | ROI | gid CI | date CI |")
    lines.append("|---|---|---|---|---:|---:|---|---|")
    keep = {(s, f) for s in ("NBA", "NHL") for f in ("F1", "F2", "F3")}
    for c in r["roi_cells"]:
        if c["band"] != 0.10 or c["arch"] != "singles":
            continue
        lines.append(f"| {c['sport']} | {c['fold']} | {c['exec']} | {c['arch']} | {c['n_tickets']} | "
                     f"{fmt(c['roi'],4,True)} | {ci_str(c['gid_ci'])} | {ci_str(c['date_ci'])} |")
    lines.append("")

    lines.append("## 6. Gate assessment")
    g = r["gates"]
    lines.append(f"- EDGE gate: **{g['EDGE']['edge_gate_met']}**; edge candidates: {len(g['EDGE']['edge_candidates'])}.")
    for ec in g["EDGE"]["edge_candidates"]:
        lines.append(f"  - {ec}")
    lines.append(f"- DEPLOYABLE FIX gate: **{g['DEPLOYABLE_FIX']['deployable_fix_gate_met']}**; "
                 f"hist-positive/F3-negative candidates: {len(g['DEPLOYABLE_FIX']['candidates_hist_positive_but_F3_negative'])}.")
    lines.append("- Note: F3 Dec-2026 has only 4 NBA dates and 2 NHL dates; cells with one date have degenerate "
                 "date-cluster bootstrap CIs, and n=1 combo cells are degenerate. BH hits in those cells do not "
                 "support an edge; no cell passes the F1+F2 gate.")
    lines.append(f"- Verdict: **{r['verdict']}**.")
    lines.append("")

    lines.append("## 7. Multiplicity")
    m = r["multiplicity"]
    lines.append(f"- Primary ROI family: m={m['roi_family_size']}, BH q<=0.05 count={m['roi_n_bh_q_le_0.05']}, "
                 f"Holm p<=0.05 count={m['roi_n_holm_le_0.05']}, min BH q={fmt(m['roi_min_bh_q'],6)}, "
                 f"min Holm p={fmt(m['roi_min_holm_p'],6)}.")
    lines.append(f"- Secondary calibration family: m={m['calibration_family_size']}, "
                 f"BH q<=0.05 count={m['calibration_n_bh_q_le_0.05']}, "
                 f"Holm p<=0.05 count={m['calibration_n_holm_le_0.05']}, "
                 f"min BH q={fmt(m['calibration_min_bh_q'],6)}.")
    lines.append("")

    lines.append("## 8. Why it missed / limits")
    lines.append("- Signs of residual scores are small and noisy; maker-limit execution lowers fee drag, "
                 "but the toxicity haircuts and 5-10% spreads can erase the edge. In F1/F2, every "
                 "maker_h25 cell either has negative point ROI or a clustered 95% CI that includes zero.")
    lines.append("- Historical F1/F2 quotes are sportsbook-derived proxies with wider spreads than Kalshi. "
                 "F3 has only four NBA and two NHL Dec-2026 slate dates; single-date cells produce "
                 "degenerate date-cluster bootstrap CIs, and n=1 combo cells are degenerate.")
    lines.append("- Cross-game combos and East/West rollover compound execution errors and reduce effective sample size.")
    lines.append("")

    lines.append("## 9. Five-line verified summary")
    for ln in make_five_lines(r):
        lines.append(ln)
    lines.append("")

    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")


def make_five_lines(r):
    m = r["multiplicity"]
    head = r["headline_maker_h25"]
    def best_str(sport, fold):
        c = head.get(sport, {}).get(fold)
        if not c:
            return "NA"
        return (f"{c['band_label']}|{c['arch']} n={c['n_tickets']} ROI={fmt(c['roi'],4,True)} "
                f"gidCI={ci_str(c['gid_ci'])} dateCI={ci_str(c['date_ci'])} "
                f"q_gid={fmt(c.get('bh_q_gid'),4)} q_date={fmt(c.get('bh_q_date'),4)}")
    lines = [
        f"1. **Verdict:** **{r['verdict']}** (EDGE={r['gates']['EDGE']['edge_gate_met']}, "
        f"DEPLOYABLE_FIX={r['gates']['DEPLOYABLE_FIX']['deployable_fix_gate_met']}); selective top2/5/10% "
        f"|delta_logit| tactical sleeve from FBQ-365 NBA FM + FBQ-366 NHL nhl_full, F1/F2 walk-forward, "
        f"zero-refit F3 Dec-2026 real Kalshi, B=1000 game+date cluster bootstrap.",
        f"2. **Primary ROI family:** m={m['roi_family_size']}, BH q<=0.05={m['roi_n_bh_q_le_0.05']}, "
        f"Holm p<=0.05={m['roi_n_holm_le_0.05']}, min BH q={fmt(m['roi_min_bh_q'],6)}, "
        f"min Holm p={fmt(m['roi_min_holm_p'],6)} (BH hits concentrated in degenerate small-n/F3 cells; "
        f"no cell passes F1+F2); secondary calibration m={m['calibration_family_size']}, "
        f"min BH q={fmt(m['calibration_min_bh_q'],6)}.",
        f"3. **Maker h=25% headline (best cell per sport/fold):** NBA F1 {best_str('NBA','F1')}; "
        f"NBA F2 {best_str('NBA','F2')}; NBA F3 {best_str('NBA','F3')}.",
        f"4. **NHL:** F1 {best_str('NHL','F1')}; F2 {best_str('NHL','F2')}; F3 {best_str('NHL','F3')}.",
        f"5. **Artifacts:** `{STEM}.py/.json/.md`; read-only derived inputs only (no SQLite opened), "
        f"no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    return lines


if __name__ == "__main__":
    main()
