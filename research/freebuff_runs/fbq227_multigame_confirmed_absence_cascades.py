#!/usr/bin/env python3
"""FBQ-227: Multi-game confirmed-absence injury cascades vs closing-book prop redistribution.

Research only. READ-ONLY inputs:
  research/freebuff_runs/fs_nba_base.parquet        NBA main-line prop panel (one row per line, over side);
                                                    closing no-vig nv_over, best executable prices best_po/best_pu.
  data/nba_factors/player_features.pkl              team-game player box participation (who logged minutes).
data/odds_hist.db is NOT opened by this script (closing prices are already in fs_nba_base).
No SQLite, no live Kalshi/quote/order endpoints, no master.db / pm.db / snapshots.db.

Absence definition (pregame-known only, per team T and game index k in T's schedule):
  core(T,k)  : player appeared in >=7 of the 10 team games k-12..k-3 AND averaged >=24 min in those appearances
               (baseline window ends at k-3, so it is strictly before the two-game absence test).
  miss(p,k)  : count of {k-1, k-2} team games the core player did NOT appear in (same-season only).
  M2 = core with miss==2 (confirmed two-game absence), M1 = core with miss==1 (ambiguous one-game absence).

Regimes (pregame labels, precedence d > c > b > a), evaluated on prop row (player q, team T, game k):
  d : q itself is core and missed k-2 and k-1, and q plays k (first game back from multi-game absence).
  c : some OTHER core teammate is in M2 (confirmed multi-game absence on the team at k).
  b : not c/d, and (another core teammate in M1, or q is core with miss==1).
  a : healthy baseline (no core absence in k-2..k-1).
Evaluation-only diagnostic (ex-post, NOT usable as a feature and NOT EDGE-eligible):
  c_out : regime c AND at least one M2 teammate also did not appear in game k (the literal "misses t" wording).

Pregame model features: stat, regime, n_M2_other, n_M1_other, own_core, own_miss, vacated per-game stat and minutes
  of M2 teammates (per-game averages over the window, absences counted as 0), own window average stat/minutes,
  closing nv logit and line. The model NEVER sees game-k participation.

Models (all trained on train folds only, predict test folds):
  MKT        : closing no-vig nv_over (the book; reference).
  EB         : empirical-Bayes shrunken additive shift in probability space per (stat x regime x vacated-minute tercile),
               shrink factor B_g = tau^2/(tau^2+se^2) with method-of-moments tau^2.
  GBDT       : LightGBM binary, init_score = logit(nv), fixed a priori params (200 rounds, lr .03, 31 leaves,
               min_child 200), full pregame feature set.
  GBDT_base  : same GBDT, no absence/cascade features (control; isolates the value of the cascade features).

Folds (zero gid overlap, Nov 28-29 excluded from fit and eval):
  F1: train 2023-24 -> test 2024-25;  F2: train 2023-24..2024-25 -> test 2025-26.
  F3: 2026-27 real-ask forward check is NOT estimable (box data has 2 team games of 2026-27; prop panel ends 2026-04-12).

Economics: bet side chosen per row by model EV vs the closing best price (best_po for over, best_pu for under)
  plus exact Kalshi fee ceil(rate*P*(1-P)*100)/100 per contract (taker rate .07; maker rate .0175).
  PROXY: sportsbook best prices are used as stand-in asks (no Kalshi asks available for these historical rows).
  Clustered 95% bootstrap CIs (B=1000) by game (gid) and by date; BH and Holm across all tests.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")
warnings.filterwarnings("ignore")

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
BASE = HERE / "fs_nba_base.parquet"
PF = Path("/workspace/master-betting/data/nba_factors/player_features.pkl")
WORK = HERE / "fbq227_work"
EVAL = WORK / "eval"
OUT_JSON = HERE / "fbq227_multigame_confirmed_absence_cascades.json"
OUT_MD = HERE / "fbq227_multigame_confirmed_absence_cascades.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

B_BOOT = 1000
SEED = 227
STATS = ["pts", "reb", "ast", "tpm"]
REG_CODE = {"a": 0, "b": 1, "c": 2, "d": 3}
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
}
STRATA = ["all", "a", "b", "c_pre", "c_out", "d"]
MODELS = ["MKT", "EB", "GBDT", "GBDT_base"]
MODELS_FIT = ["EB", "GBDT", "GBDT_base"]
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
WIN = 12  # team games of window before the absence test (k-12..k-3)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Fee (exact Kalshi formula, 1 contract) -- cross-checked against frozen_evaluator below
# ---------------------------------------------------------------------------
def fee(price: np.ndarray, rate: float) -> np.ndarray:
    p = np.clip(price, 0.0, 1.0)
    raw = rate * p * (1.0 - p) * 100.0
    # ceil to the cent; round first to kill float noise (e.g. 1.0000000002 -> 1)
    return np.ceil(np.round(raw, 9)) / 100.0


# ---------------------------------------------------------------------------
# Structures from team-game participation (read-only pickle)
# ---------------------------------------------------------------------------
def load_pf():
    cols = ["gid", "pid", "team", "min", "pts", "reb", "ast", "tpm", "date", "season"]
    pf = pd.read_pickle(PF)[cols]
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].astype(str)
    pf["date"] = pf["date"].astype(str).str.slice(0, 10)
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0).clip(lower=0.0)
    pf["season"] = pf["season"].astype(int).map(SEASON_LABEL)
    n0 = len(pf)
    pf = pf.drop_duplicates(["gid", "team", "pid"]).reset_index(drop=True)
    log("pf rows", n0, "after dedup", len(pf))
    return pf


def build_structures(pf):
    tg = (pf.groupby(["team", "gid"], sort=False)
            .agg(date=("date", "first"), season=("season", "first")).reset_index())
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg["k"] = tg.groupby("team").cumcount()
    pos = {(t, g): k for t, g, k in zip(tg.team, tg.gid, tg.k)}
    season_of = {(t, g): s for t, g, s in zip(tg.team, tg.gid, tg.season)}
    sched = {t: grp.sort_values("k").gid.tolist() for t, grp in tg.groupby("team")}
    P, S = {}, {}
    for (t, g), grp in pf.groupby(["team", "gid"], sort=False):
        P[(t, g)] = frozenset(grp.pid.values)
        S[(t, g)] = {p: (m, a, b, c, d) for p, m, a, b, c, d in
                     zip(grp.pid, grp["min"], grp.pts, grp.reb, grp.ast, grp.tpm)}
    team_of = {(g, p): t for g, p, t in zip(pf.gid, pf.pid, pf.team)}
    return tg, pos, season_of, sched, P, S, team_of


def baseline(t, k, sched, S):
    """Window team games k-12..k-3 (10 games). Per-game averages (absence = 0)."""
    agg = {}
    for g in sched[t][k - WIN:k - 2]:
        for p, (m, a, b, c, d) in S[(t, g)].items():
            v = agg.get(p)
            if v is None:
                v = agg[p] = [0, 0.0, 0.0, 0.0, 0.0, 0.0]
            v[0] += 1
            v[1] += m
            v[2] += a
            v[3] += b
            v[4] += c
            v[5] += d
    base = {}
    for p, v in agg.items():
        napp = v[0]
        core = (napp >= 7) and (v[1] / napp >= 24.0)
        base[p] = {"core": bool(core), "min": v[1] / 10.0, "pts": v[2] / 10.0,
                   "reb": v[3] / 10.0, "ast": v[4] / 10.0, "tpm": v[5] / 10.0}
    return base


def build_row_features(fs, pf_struct):
    tg, pos, season_of, sched, P, S, team_of = pf_struct
    cache = {}
    recs = []
    drop = {"no_pos": 0, "k_lt_12": 0, "cross_season": 0}
    for r in fs.itertuples(index=True):
        T = team_of.get((r.gid, r.pid))
        if T is None or (T, r.gid) not in pos:
            drop["no_pos"] += 1
            continue
        k = pos[(T, r.gid)]
        if k < WIN:
            drop["k_lt_12"] += 1
            continue
        g1, g2 = sched[T][k - 1], sched[T][k - 2]
        if not (season_of[(T, g1)] == season_of[(T, r.gid)] == season_of[(T, g2)]):
            drop["cross_season"] += 1
            continue
        key = (T, k)
        if key not in cache:
            cache[key] = baseline(T, k, sched, S)
        base = cache[key]
        P1, P2, Pt = P[(T, g1)], P[(T, g2)], P[(T, r.gid)]
        core = {p for p, v in base.items() if v["core"]}

        def miss(p):
            return int(p not in P1) + int(p not in P2)

        M2 = {p for p in core if miss(p) == 2}
        M1 = {p for p in core if miss(p) == 1}
        own_core = r.pid in core
        own_miss = miss(r.pid) if own_core else -1
        M2o = M2 - {r.pid}
        M1o = M1 - {r.pid}
        d_flag = own_core and own_miss == 2
        c_pre = (len(M2o) > 0) and not d_flag
        c_out = c_pre and any(p not in Pt for p in M2o)
        b_flag = (not c_pre) and (not d_flag) and (len(M1o) > 0 or (own_core and own_miss == 1))
        reg = "d" if d_flag else ("c" if c_pre else ("b" if b_flag else "a"))

        stat = r.stat
        own = base.get(r.pid, {"min": 0.0, stat: 0.0})
        recs.append((
            r.Index, reg, int(c_out), len(M2o), len(M1o), int(own_core), own_miss,
            sum(base[p][stat] for p in M2o), sum(base[p]["min"] for p in M2o),
            own[stat], own["min"], int(k),
        ))
    cols = ["row_idx", "reg", "c_out", "n_M2o", "n_M1o", "own_core", "own_miss",
            "vac_stat", "vac_min", "own_stat_avg", "own_min_avg", "team_k"]
    feat = pd.DataFrame.from_records(recs, columns=cols).set_index("row_idx")
    log("row feature drops", drop, "kept", len(feat), "of", len(fs))
    return feat, drop


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
def vac_bin(df, edges):
    b = np.zeros(len(df), dtype=int)
    m = (df["reg"].values == "c")
    if m.any():
        b[m] = np.digitize(df["vac_min"].values[m], edges) + 1  # 1..3
    return b


def eb_fit(tr: pd.DataFrame):
    cvals = tr.loc[tr["reg"] == "c", "vac_min"].values
    edges = np.quantile(cvals, [1 / 3, 2 / 3]) if len(cvals) else np.array([0.0, 0.0])
    tr = tr.assign(vb=vac_bin(tr, edges))
    g = tr.groupby(["stat", "reg", "vb"]).resid.agg(["mean", "var", "count"])
    g = g[g["count"] >= 30]
    se2 = g["var"] / g["count"]
    tau2 = max(0.0, float(g["mean"].var(ddof=1)) - float(se2.mean()))
    shrink = tau2 / (tau2 + se2)
    shift = (shrink * g["mean"]).to_dict()
    return edges, shift, {"tau2": tau2, "n_groups": int(len(g)),
                          "mean_shrink": float(shrink.mean()) if len(shrink) else 0.0}


def eb_predict(te: pd.DataFrame, edges, shift):
    vb = vac_bin(te, edges)
    keys = list(zip(te["stat"].values, te["reg"].values, vb))
    s = np.array([shift.get(k, 0.0) for k in keys])
    return np.clip(te["nv"].values + s, 0.001, 0.999)


GB_PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=31, min_data_in_leaf=200,
                 feature_fraction=1.0, bagging_fraction=1.0, bagging_freq=0, verbose=-1,
                 seed=SEED, num_threads=4, deterministic=True, force_row_wise=True)
GB_FULL = ["stat_code", "reg_code", "n_M2o", "n_M1o", "own_core", "own_miss",
           "vac_stat", "vac_min", "own_stat_avg", "own_min_avg", "nv_logit", "line"]
GB_BASE = ["stat_code", "own_stat_avg", "own_min_avg", "nv_logit", "line"]


def design(df):
    X = pd.DataFrame({
        "stat_code": df["stat"].map({s: i for i, s in enumerate(STATS)}).values,
        "reg_code": df["reg"].map(REG_CODE).values,
        "n_M2o": df["n_M2o"].values, "n_M1o": df["n_M1o"].values,
        "own_core": df["own_core"].values, "own_miss": df["own_miss"].values,
        "vac_stat": df["vac_stat"].values, "vac_min": df["vac_min"].values,
        "own_stat_avg": df["own_stat_avg"].values, "own_min_avg": df["own_min_avg"].values,
        "nv_logit": logit(np.clip(df["nv"].values, 0.005, 0.995)),
        "line": df["line"].values,
    })
    return X


def gb_fit_predict(tr, te, cols, rounds=200):
    Xtr, Xte = design(tr)[cols], design(te)[cols]
    init_tr = Xtr["nv_logit"].values
    ds = lgb.Dataset(Xtr.values, label=tr["y"].values, init_score=init_tr,
                     feature_name=cols, free_raw_data=False)
    booster = lgb.train(GB_PARAMS, ds, num_boost_round=rounds)
    raw = booster.predict(Xte.values, raw_score=True) + Xte["nv_logit"].values
    return expit(raw)


# ---------------------------------------------------------------------------
# Metrics, bets, clustered bootstrap
# ---------------------------------------------------------------------------
def bet_table(df: pd.DataFrame, p: np.ndarray, rate: float):
    """Per-row bet on the side with positive EV after exact fee; returns profit, cost, bet flag."""
    ask_o = np.clip(df["ask_o"].values, 0.01, 0.99)
    ask_u = np.clip(df["ask_u"].values, 0.01, 0.99)
    cost_o = ask_o + fee(ask_o, rate)
    cost_u = ask_u + fee(ask_u, rate)
    ev_o = p - cost_o
    ev_u = (1.0 - p) - cost_u
    side_o = (ev_o > 0) & (ev_o >= ev_u)
    side_u = (ev_u > 0) & (ev_u > ev_o)
    y = df["y"].values
    win = np.where(side_o, y, np.where(side_u, 1 - y, 0))
    cost = np.where(side_o, cost_o, np.where(side_u, cost_u, 0.0))
    profit = np.where(side_o | side_u, win - cost, 0.0)
    return profit, cost, side_o, side_u


def row_metrics(df, p):
    y = df["y"].values.astype(float)
    nv = df["nv"].values
    dB = (p - y) ** 2 - (nv - y) ** 2
    ll = lambda q: -(y * np.log(q) + (1 - y) * np.log(1 - q))
    dLL = ll(p) - ll(nv)
    prof_t, cost_t, _, _ = bet_table(df, p, TAKER_RATE)
    prof_m, cost_m, _, _ = bet_table(df, p, MAKER_RATE)
    return {"dB": dB, "dLL": dLL, "pt": prof_t, "ct": cost_t, "pm": prof_m, "cm": cost_m,
            "bp": (p - y) ** 2, "bm": (nv - y) ** 2}


def cluster_index(cl):
    codes, uniq = pd.factorize(cl)
    return codes, len(uniq)


def boot_cell(vals: dict, codes: np.ndarray, G: int, rng, B: int):
    """Return bootstrap draws for the statistics over resampled clusters."""
    S = {k: np.bincount(codes, weights=v, minlength=G) for k, v in vals.items()}
    cnt = np.bincount(codes, minlength=G).astype(float)
    idx = rng.integers(0, G, size=(B, G))
    Sb = {k: v[idx].sum(axis=1) for k, v in S.items()}
    Nb = cnt[idx].sum(axis=1)
    return Sb, Nb, S, cnt


def stat_from_sums(sums: dict, N, kind: str):
    if kind == "mean_dB":
        return sums["dB"] / N
    if kind == "mean_dLL":
        return sums["dLL"] / N
    if kind == "roi_t":
        return sums["pt"] / sums["ct"]
    if kind == "roi_m":
        return sums["pm"] / sums["cm"]
    raise ValueError(kind)


def pval_two_sided(draws: np.ndarray, B: int):
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return float("nan")
    lo = (draws <= 0).mean()
    hi = (draws >= 0).mean()
    return float(min(1.0, max(2 * min(lo, hi), 1.0 / (B + 1))))


def ci_pct(draws):
    draws = draws[np.isfinite(draws)]
    if len(draws) == 0:
        return [float("nan"), float("nan")]
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def cell_stats(rowvals: dict, gid_codes, Gg, date_codes, Gd, rng):
    """rowvals: dict of per-row arrays already masked to the cell."""
    out = {}
    n = len(rowvals["dB"])
    out["n"] = int(n)
    out["n_bets_taker"] = int((rowvals["ct"] > 0).sum())
    out["n_bets_maker"] = int((rowvals["cm"] > 0).sum())
    if n == 0:
        return out
    out["brier_model"] = float(rowvals["bp"].mean())
    out["brier_market"] = float(rowvals["bm"].mean())
    res = {}
    for label, codes, G in (("gid", gid_codes, Gg), ("date", date_codes, Gd)):
        Sb, Nb, S, cnt = boot_cell(rowvals, codes, G, rng, B_BOOT)
        Ntot = cnt.sum()
        point = {
            "mean_dB": S["dB"].sum() / Ntot,
            "mean_dLL": S["dLL"].sum() / Ntot,
            "roi_t": S["pt"].sum() / S["ct"].sum() if S["ct"].sum() > 0 else float("nan"),
            "roi_m": S["pm"].sum() / S["cm"].sum() if S["cm"].sum() > 0 else float("nan"),
        }
        res[label] = {"point": point, "boot": {}}
        for kind in ["mean_dB", "mean_dLL", "roi_t", "roi_m"]:
            with np.errstate(divide="ignore", invalid="ignore"):
                res[label]["boot"][kind] = stat_from_sums(
                    {"dB": Sb["dB"], "dLL": Sb["dLL"], "pt": Sb["pt"], "ct": Sb["ct"],
                     "pm": Sb["pm"], "cm": Sb["cm"]}, Nb, kind)
    for kind in ["mean_dB", "mean_dLL", "roi_t", "roi_m"]:
        point = res["date"]["point"][kind]
        dd = res["date"]["boot"][kind]
        gg = res["gid"]["boot"][kind]
        out[kind] = {
            "point": float(point) if np.isfinite(point) else None,
            "ci_date": ci_pct(dd),
            "ci_gid": ci_pct(gg),
            "p_date": pval_two_sided(dd, B_BOOT),
            "p_gid": pval_two_sided(gg, B_BOOT),
        }
    return out


def bh(p: np.ndarray):
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        q[i] = val
        prev = val
    return q


def holm(p: np.ndarray):
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for rank, i in enumerate(order):
        v = min(1.0, (m - rank) * p[i])
        running = max(running, v)
        adj[i] = running
    return adj


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def clean_json(o):
    """Replace NaN/Inf with None so the artifact is strict JSON (no NaN tokens)."""
    if isinstance(o, dict):
        return {k: clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(v) for v in o]
    if isinstance(o, (float, np.floating)):
        return float(o) if math.isfinite(float(o)) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def main():
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    EVAL.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    # 1. Prop panel (read-only parquet)
    fs = pd.read_parquet(BASE, columns=[
        "gid", "pid", "date_et", "season", "stat", "player", "team", "line",
        "nv_over", "best_po", "best_pu", "over", "min", "actual"])
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["y"] = fs["over"].astype(int)
    fs["nv"] = fs["nv_over"].astype(float)
    fs["ask_o"] = fs["best_po"].astype(float)
    fs["ask_u"] = fs["best_pu"].astype(float)
    fs = fs.rename(columns={"date_et": "date"})
    n_raw = len(fs)
    md = fs["date"].str.slice(5, 10)
    excl_nov = md.isin(["11-28", "11-29"])
    log("prop rows", n_raw, "Nov28-29 excluded", int(excl_nov.sum()))
    fs = fs[~excl_nov].copy()
    fs = fs.loc[fs.stat.isin(STATS)].copy()
    log("rows after Nov28-29 + stat filter", len(fs))

    # 2. Box-participation structures
    pf = load_pf()
    pf_struct = build_structures(pf)
    feat, drop = build_row_features(fs, pf_struct)
    df = fs.join(feat, how="inner")
    df["line"] = df["line"].astype(float)
    df["nv"] = df["nv"].clip(0.005, 0.995)
    df["ask_o"] = df["ask_o"].clip(0.01, 0.99)
    df["ask_u"] = df["ask_u"].clip(0.01, 0.99)
    df = df.loc[np.isfinite(df[["ask_o", "ask_u", "nv", "line"]]).all(axis=1)].copy()
    log("modelled rows", len(df), "regimes", df["reg"].value_counts().to_dict())
    assert df.index.is_unique

    # 3. Walk-forward folds
    results = {"folds": {}, "regime_counts": {}, "drops": drop, "rows_total": int(n_raw)}
    cells = []  # all tests for multiplicity
    headline_claims = {}
    pred_files = []

    for fname, spec in FOLDS.items():
        tr = df.loc[df["season"].isin(spec["train"])].copy()
        te = df.loc[df["season"] == spec["test"]].copy()
        overlap = set(tr.gid) & set(te.gid)
        assert len(overlap) == 0, f"gid overlap {fname}: {len(overlap)}"
        assert tr.date.max() < te.date.min(), f"chronology {fname}"
        log(fname, "train rows", len(tr), "test rows", len(te), "gid overlap", len(overlap))

        tr["resid"] = tr["y"] - tr["nv"]
        results["regime_counts"][fname] = {
            "train": tr["reg"].value_counts().to_dict(),
            "test": te["reg"].value_counts().to_dict(),
            "test_c_out": int(te["c_out"].sum()),
        }

        # models
        edges, shift, eb_info = eb_fit(tr)
        preds = {"MKT": te["nv"].values}
        preds["EB"] = eb_predict(te, edges, shift)
        preds["GBDT"] = gb_fit_predict(tr, te, GB_FULL)
        preds["GBDT_base"] = gb_fit_predict(tr, te, GB_BASE)
        log(fname, "EB info", eb_info)

        te = te.assign(**{f"p_{m}": preds[m] for m in MODELS})
        keep_cols = ["gid", "date", "season", "stat", "reg", "c_out", "y", "nv", "ask_o", "ask_u", "line",
                     "player", "team", "n_M2o", "vac_min", "own_core", "own_miss"]
        te_keep = te[keep_cols + [f"p_{m}" for m in MODELS]].copy()
        te_keep["fold"] = fname
        te_keep.to_parquet(WORK / f"{fname}_test_preds.parquet", index=False)
        pred_files.append(WORK / f"{fname}_test_preds.parquet")

        gid_codes, Gg = cluster_index(te["gid"].values)
        date_codes, Gd = cluster_index(te["date"].values)

        fold_out = {"train_seasons": spec["train"], "test_season": spec["test"],
                    "n_train": int(len(tr)), "n_test": int(len(te)), "gid_overlap": 0,
                    "eb": eb_info, "cells": {}}
        for m in MODELS:
            p = preds[m]
            full = row_metrics(te, p)
            for st in STRATA:
                if st == "all":
                    mask = np.ones(len(te), bool)
                elif st == "c_pre":
                    mask = (te["reg"].values == "c")
                elif st == "c_out":
                    mask = (te["reg"].values == "c") & (te["c_out"].values == 1)
                else:
                    mask = (te["reg"].values == st)
                for sname in ["all"] + STATS:
                    smask = mask & ((te["stat"].values == sname) if sname != "all" else True)
                    if smask.sum() == 0:
                        continue
                    vals = {k: v[smask] for k, v in full.items()}
                    cs = cell_stats(vals, gid_codes[smask], Gg, date_codes[smask], Gd, rng)
                    key = f"{m}|{st}|{sname}"
                    fold_out["cells"][key] = cs
                    cells.append({"fold": fname, "model": m, "stratum": st, "stat": sname,
                                  "stats": cs})
        results["folds"][fname] = fold_out

        # frozen-evaluator tables for headline cells (MKT excluded: reference only)
        for m in MODELS_FIT:
            for st in ["c_pre", "d", "all"]:
                mask = {"all": np.ones(len(te), bool), "c_pre": te["reg"].values == "c",
                        "d": te["reg"].values == "d"}[st]
                sub = te.loc[mask]
                if len(sub) < 50:
                    continue
                pm_ = preds[m][mask]
                tag = f"{fname}_{m}_{st}"
                # probability table: side = over; p_market = closing nv; p_model = model P(over)
                pt = pd.DataFrame({"outcome": sub["y"].values, "date": sub["date"].values,
                                   "gid": sub["gid"].values, "split": "test",
                                   "p_market": sub["nv"].values, "p_model": pm_})
                pt_path = EVAL / f"{tag}_prob.csv"
                pt.to_csv(pt_path, index=False)
                pred_files.append(pt_path)
                # bet tables, taker and maker (side bought = EV-positive side at closing best ask)
                for liq, rate_label, fser in [("taker", "taker", "standard"), ("maker", "maker", "maker_fee")]:
                    prof, cost, so, su = bet_table(sub, pm_, TAKER_RATE if liq == "taker" else MAKER_RATE)
                    sel = so | su
                    bt = pd.DataFrame({
                        "outcome": np.where(so, sub["y"].values, 1 - sub["y"].values)[sel],
                        "date": sub["date"].values[sel], "gid": sub["gid"].values[sel],
                        "split": "test",
                        "p_market": np.where(so, sub["ask_o"].values, sub["ask_u"].values)[sel],
                        "p_model": np.where(so, pm_, 1 - pm_)[sel],
                        "fee_type": liq, "fee_series": fser,
                    })
                    bt_path = EVAL / f"{tag}_bets_{rate_label}.csv"
                    bt.to_csv(bt_path, index=False)
                    pred_files.append(bt_path)

    # 4. Multiplicity across all cells (fold x model x stratum x stat x metric)
    rows = []
    for c in cells:
        if c["model"] == "MKT":
            continue  # reference only (dBrier == 0 by construction); not a tested hypothesis
        for metric in ["mean_dB", "mean_dLL", "roi_t", "roi_m"]:
            info = c["stats"].get(metric)
            if info is None:
                continue
            n_eff = c["stats"]["n"] if metric.startswith("mean") else (
                c["stats"]["n_bets_taker"] if metric == "roi_t" else c["stats"]["n_bets_maker"])
            if n_eff < 30:
                continue  # too few rows/bets to test; not counted
            rows.append({"fold": c["fold"], "model": c["model"], "stratum": c["stratum"],
                         "stat": c["stat"], "metric": metric,
                         "point": info["point"], "ci_date": info["ci_date"], "ci_gid": info["ci_gid"],
                         "p_date": info["p_date"], "p_gid": info["p_gid"], "n": n_eff})
    tests = pd.DataFrame(rows)
    tests["q_bh"] = bh(tests["p_date"].values)
    tests["holm"] = holm(tests["p_date"].values)
    n_tests = len(tests)
    log("tests", n_tests, "BH<=0.05", int((tests.q_bh <= 0.05).sum()),
        "Holm<=0.05", int((tests.holm <= 0.05).sum()))

    # 5. Verdicts (literal gate), using pregame strata only for eligibility
    def get(fold, model, st, stat, metric):
        r = tests[(tests.fold == fold) & (tests.model == model) & (tests.stratum == st) &
                  (tests.stat == stat) & (tests.metric == metric)]
        return r.iloc[0] if len(r) else None

    verdict_rows = []
    for m in MODELS_FIT:
        for st in ["c_pre", "d"]:
            row = {"model": m, "stratum": st}
            for fold in FOLDS:
                db = get(fold, m, st, "all", "mean_dB")
                rt = get(fold, m, st, "all", "roi_t")
                rm = get(fold, m, st, "all", "roi_m")
                row[fold] = {
                    "dB": None if db is None else db["point"],
                    "dB_ci_date": None if db is None else db["ci_date"],
                    "dB_q": None if db is None else float(tests.loc[db.name, "q_bh"]),
                    "roi_t": None if rt is None else rt["point"],
                    "roi_t_ci_date": None if rt is None else rt["ci_date"],
                    "roi_t_q": None if rt is None else float(tests.loc[rt.name, "q_bh"]),
                    "roi_m": None if rm is None else rm["point"],
                    "roi_m_ci_date": None if rm is None else rm["ci_date"],
                    "roi_m_q": None if rm is None else float(tests.loc[rm.name, "q_bh"]),
                }
            verdict_rows.append(row)

    def is_edge(row):
        ok = []
        for fold in FOLDS:
            f = row[fold]
            t_ok = (f["roi_t"] is not None and f["roi_t"] > 0 and f["roi_t_ci_date"][0] > 0
                    and f["roi_t_q"] is not None and f["roi_t_q"] <= 0.05)
            ok.append(bool(t_ok))
        return all(ok)

    def is_fix_literal(row):
        # literal gate from the brief: dBrier < 0 (point estimate) in both folds
        return all(row[f]["dB"] is not None and row[f]["dB"] < 0 for f in FOLDS)

    def is_fix_strict(row):
        # strict reading used for promotion: dBrier < 0 in both folds AND BH q <= 0.05 in both folds
        # AND date-clustered 95% CI upper bound < 0 in both folds
        return all(row[f]["dB"] is not None and row[f]["dB"] < 0
                   and row[f]["dB_q"] is not None and row[f]["dB_q"] <= 0.05
                   and row[f]["dB_ci_date"][1] < 0 for f in FOLDS)

    edge_rows = [r for r in verdict_rows if r["stratum"] in ("c_pre", "d") and is_edge(r)
                 and r["model"] in ("EB", "GBDT")]
    fix_literal_rows = [r for r in verdict_rows if is_fix_literal(r) and r["model"] in ("EB", "GBDT")]
    fix_strict_rows = [r for r in verdict_rows if is_fix_strict(r) and r["model"] in ("EB", "GBDT")]
    edge_flag = len(edge_rows) > 0
    fix_flag = len(fix_strict_rows) > 0
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if fix_flag else "NO EDGE")
    results.update({
        "tests_total": n_tests,
        "tests_bh_le_0_05": int((tests.q_bh <= 0.05).sum()),
        "tests_holm_le_0_05": int((tests.holm <= 0.05).sum()),
        "min_bh_q": float(tests.q_bh.min()),
        "min_holm": float(tests.holm.min()),
        "verdict_rows": verdict_rows,
        "edge_gate_pass": bool(edge_flag),
        "deployable_fix_gate_pass_strict": bool(fix_flag),
        "deployable_fix_literal_point_rows": [f"{r['model']}|{r['stratum']}" for r in fix_literal_rows],
        "deployable_fix_strict_rows": [f"{r['model']}|{r['stratum']}" for r in fix_strict_rows],
        "verdict": verdict,
        "eb_tau2_by_fold": {f: results["folds"][f]["eb"]["tau2"] for f in FOLDS},
    })
    results["tests_table"] = tests.to_dict(orient="records")

    # 6. Frozen evaluator + blind recompute on headline cells (claims derived from my own computation)
    eval_summary = []
    for fname in FOLDS:
        for m in MODELS_FIT:
            for st in ["c_pre", "d", "all"]:
                tag = f"{fname}_{m}_{st}"
                prob = EVAL / f"{tag}_prob.csv"
                if not prob.exists():
                    continue
                for kind, extra in [("prob", []), ("bets_taker", ["--liquidity", "taker"]),
                                    ("bets_maker", ["--liquidity", "maker", "--fee-series", "maker_fee"])]:
                    src = prob if kind == "prob" else EVAL / f"{tag}_{kind}.csv"
                    if not src.exists():
                        continue
                    out = EVAL / f"{tag}_{kind}_frozen.json"
                    cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(src),
                           "--study-id", "FBQ-227", "--variant-id", f"FBQ227-{tag}-{kind}",
                           "--family", "multigame_cascade", "--out", str(out)] + extra
                    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
                    ok = r.returncode == 0
                    eval_summary.append({"tag": tag, "kind": kind, "rc": r.returncode,
                                         "ok": ok, "stderr_tail": (r.stderr or "")[-300:]})
                    if ok and kind == "prob" and st == "c_pre":
                        headline_claims.setdefault(fname, {})[m] = json.loads(out.read_text())
    results["frozen_evaluator_runs"] = eval_summary
    results["frozen_evaluator_all_rc0"] = all(e["ok"] for e in eval_summary)
    log("frozen runs", len(eval_summary), "all rc0", results["frozen_evaluator_all_rc0"])

    # blind recompute: claims = my numbers for FBQ-227 headline (GBDT c_pre prob table)
    blind_results = {}
    for fname, spec in FOLDS.items():
        tr_rows = df.loc[df["season"].isin(spec["train"]), ["date", "gid", "y", "nv"]].copy()
        tr_rows = tr_rows.rename(columns={"y": "outcome", "nv": "p_market"})
        tr_rows["p_model"] = tr_rows["p_market"]
        tr_path = EVAL / f"{fname}_train_rows.csv"
        tr_rows.to_csv(tr_path, index=False)
        pred_files.append(tr_path)
        for m in MODELS_FIT:
            for st in ["c_pre", "d", "all"]:
                tag = f"{fname}_{m}_{st}"
                prob = EVAL / f"{tag}_prob.csv"
                if not prob.exists():
                    continue
                cell = results["folds"][fname]["cells"][f"{m}|{st}|all"]
                claimed = {
                    "n": cell["n"],
                    "fold": {"train_seasons": spec["train"], "test_season": spec["test"],
                             "n_test": cell["n"]},
                    "brier_model": cell["brier_model"],
                    "brier_market": cell["brier_market"],
                }
                cl = EVAL / f"{tag}_claimed.json"
                cl.write_text(json.dumps(claimed, indent=2))
                out_b = EVAL / f"{tag}_blind.json"
                r = subprocess.run([sys.executable, str(BLIND), "--preds", str(prob), "--claimed", str(cl),
                                    "--train", str(tr_path), "--tol", "0.005", "--min-n", "50", "--json"],
                                   capture_output=True, text=True, cwd=str(HERE))
                blind_results[tag] = {"rc": r.returncode, "result": (json.loads(r.stdout).get("result")
                                      if r.stdout.strip().startswith("{") else r.stdout[-300:])}
                out_b.write_text(r.stdout or "")
    results["blind_recompute"] = blind_results

    # 7. Cleanup raw dumps (keep only JSON metrics and small parquet of test preds removed as well)
    for p in pred_files:
        try:
            if p.suffix == ".csv" and p.exists():
                p.unlink()
        except OSError:
            pass
    for p in WORK.glob("*_test_preds.parquet"):
        try:
            p.unlink()
        except OSError:
            pass

    results["runtime_sec"] = round(time.time() - t0, 1)
    results["data_sha256"] = {
        "fs_nba_base_sha256": sha(BASE),
        "player_features_sha256": sha(PF),
    }
    OUT_JSON.write_text(json.dumps(clean_json(results), indent=2, allow_nan=False,
                                   default=lambda o: float(o) if np.isscalar(o) else str(o)))
    log("wrote", OUT_JSON, "verdict", verdict, "runtime", results["runtime_sec"])


if __name__ == "__main__":
    main()
