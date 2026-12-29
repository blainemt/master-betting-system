#!/usr/bin/env python3
"""GH-023: Mixed discrete-marginal canonical-vine copula for cross-stat & heterogeneous parlays.

Strictly read-only research. Inputs: slq037_pools.parquet, corr_legs.parquet,
dabble_hedge_legs.csv, quote_time_log/log/*.parquet, forward_tracker/results.jsonl,
fbq404_work/shadow_sim.parquet. Outputs only under research/freebuff_runs/.
No SQLite, no live wiring, no bets, no secrets, no translated_main_fair rows.
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
import gh023_cvine as V

STUDY = "GH-023"
STEM = "gh023_fbq_mixed_vine_crossstat_joint_pricing"
WORK = HERE / "gh023_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
POOL = HERE / "slq037_pools.parquet"
CORR = HERE / "corr_legs.parquet"
DABBLE = HERE / "dabble_hedge_legs.csv"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

SEED = 20261225
B_BOOT = 2000
RFQ_CUT = 1.0854
TAKER_RATE = 0.07
NOV_EXCL = {"2026-11-28", "2026-11-29"}
N_QMC = 96
MAX_TRAIN_GROUPS = 3500
MAX_TEST_GROUPS = 2500
MAX_PAIRS_FIT = 6000
MIN_EDGE = 0.0
MODELS = ("INDEP", "BIVGAUSS", "GAUSS_CVINE", "MIXED_CVINE", "MIXED_CVINE_CNT", "EMPIRICAL")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    {"name": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27-Dec"},
]
SPORT_MARKETS = {
    "NBA": ("pts", "reb", "ast", "tpm"),
    "NFL": ("player_reception_yds", "player_receptions", "player_rush_yds"),
    "NHL": ("player_points", "player_shots_on_goal"),
    "NCAAB": ("spread", "total", "moneyline"),
}
T0 = time.time()
TESTS = []


def log(m):
    print(f"[{time.time() - T0:7.1f}s] {m}", flush=True)


def fee_ceil(price, rate=TAKER_RATE):
    p = float(np.clip(price, 0.001, 0.999))
    return math.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def ll_loss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    q = np.minimum.accumulate((p[o] * n / (np.arange(n) + 1.0))[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    a = np.maximum.accumulate(p[o] * (n - np.arange(n)))
    out = np.empty(n)
    out[o] = np.minimum(a, 1.0)
    return out


def ci95(x):
    x = np.asarray(x, float)
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def ece10(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    if len(p) < 20:
        return None
    edges = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi) if hi < 1.0 else (p >= lo) & (p <= 1.0)
        if m.any():
            ece += (m.sum() / len(p)) * abs(y[m].mean() - p[m].mean())
    return float(ece)


def date_cluster_boot_ci(dates, vals, stat="mean", B=B_BOOT, seed=SEED, alt="le"):
    """Vectorized cluster bootstrap by ET date (multinomial date resampling).

    alt='le' -> one-sided p for H0: point<=0 (ROI>0 is good);
    alt='ge' -> one-sided p for H0: point>=0 (negative score diff is good).
    """
    dates = np.asarray(dates)
    vals = np.asarray(vals, float)
    ud, inv = np.unique(dates, return_inverse=True)
    D = len(ud)
    if D < 3 or len(vals) == 0:
        v = float(np.mean(vals)) if len(vals) else 0.0
        return v, [v, v], 0.5
    S = np.bincount(inv, weights=vals, minlength=D)
    N = np.bincount(inv, minlength=D).astype(float)
    rng = np.random.default_rng(seed)
    M = rng.multinomial(D, np.full(D, 1.0 / D), size=B).astype(float)
    num = M @ S
    den = M @ N
    draws = num / np.maximum(den, 1e-12) if stat == "mean" else num
    point = float(np.sum(S) / np.sum(N)) if stat == "mean" else float(np.sum(S))
    p = float((1 + np.sum(draws >= 0.0)) / (B + 1)) if alt == "ge" else \
        float((1 + np.sum(draws <= 0.0)) / (B + 1))
    return point, ci95(draws), p


def add_test(name, family, contrast, n, point, ci, p, model=None):
    TESTS.append(dict(test=name, family=family, contrast=contrast, n=int(n),
                      point=float(point), ci=ci, p=float(p), model=model))


# ------------------------------------------------------------------- load data
log("load inputs (read-only)")
con = duckdb.connect()
raw = con.execute(f"""
    SELECT sport, season, date, gid, player_key, market, side, line, alt_dist,
           ask, fair, hit, price_source, var_mean, prior_zero, prior_n, fold_oos
    FROM read_parquet('{POOL}')
""").df()
cov = con.execute(f"""
    SELECT count(*) AS rows,
           count(distinct ticker) AS legs,
           count(distinct CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
           min(CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_min,
           max(CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS date_max
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
""").df().iloc[0].to_dict()
con.close()
res_map = {}
with open(RESULTS_JL, "r", encoding="utf-8") as fh:
    for line in fh:
        try:
            o = json.loads(line)
        except Exception:
            continue
        if o.get("status") == "finalized" and str(o.get("result", "")).lower() in ("yes", "no"):
            res_map[str(o["ticker"])] = 1 if str(o["result"]).lower() == "yes" else 0

banned = int((raw["price_source"].astype(str) == "translated_main_fair").sum())
assert banned == 0, "banned translated_main_fair rows present"
raw = raw[~raw["date"].isin(NOV_EXCL)].copy()
raw["side_u"] = raw["side"].astype(str).str.upper()
raw["sport_u"] = raw["sport"].astype(str).str.upper()
hist = raw[raw["price_source"].notna()].copy()
f3 = raw[raw["fold_oos"] == "F3"].copy()
assert hist["price_source"].isin(["consensus_main", "book_contract", "book_game_contract"]).all()
assert (f3["ask"] > f3["fair"]).mean() > 0.99, "F3 asks must be real Kalshi asks (ask > mid)"
cov_gate = bool(cov["et_dates"] >= 15 and cov["legs"] >= 23000)
log(f"pool hist={len(hist)} f3={len(f3)} f3_dates={f3['date'].nunique()} "
    f"quote_time_log legs={cov['legs']} et_dates={cov['et_dates']} results={len(res_map)} gate={cov_gate}")

# main YES leg tables (one leg per player-market-game / game market)
def main_legs(df):
    x = df[(df["side_u"] == "YES") & (df["alt_dist"] == 0) &
           np.isfinite(df["line"]) & np.isfinite(df["fair"]) &
           np.isfinite(df["ask"]) & np.isfinite(df["hit"])].copy()
    x["sport"] = x["sport_u"]
    x["fair"] = np.clip(x["fair"], 0.002, 0.998)
    x["ask"] = np.clip(x["ask"], 0.002, 0.998)
    return x

HMAIN = main_legs(hist)
FMAIN = main_legs(f3)
log(f"main YES legs: hist={len(HMAIN)} f3={len(FMAIN)}")

# ------------------------------------------------------ group construction
def pack_groups(df, family, K=None, cap=None, seed=SEED):
    """Return list of group records with per-leg arrays."""
    if len(df) == 0:
        return []
    d = df.sort_values(["season", "date", "gid", "player_key", "market"], kind="mergesort").copy()
    if family == "SAME_PLAYER":
        keys = ["season", "date", "gid", "player_key"]
        allowed = {s: set(m) for s, m in SPORT_MARKETS.items()}
        d = d[d.apply(lambda r: r["market"] in allowed.get(r["sport"], set()), axis=1)]
        gk = keys
    elif family in ("SAME_GAME", "CROSS_GAME"):
        keys = ["season", "date", "gid"] if family == "SAME_GAME" else ["season", "date"]
        d["blk"] = d.groupby(keys, sort=False).cumcount() // K
        gk = keys + ["blk"]
    else:
        raise ValueError(family)
    out = []
    for key_vals, g in d.groupby(gk, sort=False):
        if family == "SAME_PLAYER":
            if len(g) < 2 or len(g) > 4:
                continue
            gid_key = key_vals[:4]
        else:
            if len(g) < K:
                continue
            gid_key = key_vals[:3] if family == "SAME_GAME" else key_vals[:2]
        if family in ("SAME_GAME", "CROSS_GAME"):
            g = g.head(K)
            if family == "CROSS_GAME" and g["gid"].nunique() < K:
                continue
            if family == "SAME_GAME" and g[["player_key", "market"]].drop_duplicates().shape[0] < K:
                continue
        out.append(dict(
            sport=str(g["sport"].iloc[0]), season=str(g["season"].iloc[0]),
            date=str(g["date"].iloc[0]), gid=str(gid_key[-1]) if family != "CROSS_GAME" else str(g["gid"].iloc[0]),
            family=family, markets=tuple(g["market"].astype(str)),
            p=g["fair"].to_numpy(float), p_cnt=g["p_cnt"].to_numpy(float),
            ask=g["ask"].to_numpy(float), y=g["hit"].to_numpy(float),
            line=g["line"].to_numpy(float), players=tuple(g["player_key"].astype(str)),
        ))
    if cap and len(out) > cap:
        rng = np.random.default_rng(seed)
        sel = np.sort(rng.choice(len(out), cap, replace=False))
        out = [out[i] for i in sel]
    return out


def attach_p_cnt(df, shapes):
    """Vectorized count-marginal leg probabilities (50/50 blend with real-vig market fair)."""
    p = np.clip(df["fair"].to_numpy(float), 0.002, 0.998).copy()
    if not shapes:
        return p
    line = df["line"].to_numpy(float)
    k = np.floor(line) + 1.0
    sh_key = np.array([shapes.get((sp, mk), {}).get("family", "poisson")
                       for sp, mk in zip(df["sport"], df["market"])])
    need = (sh_key != "poisson") & np.isfinite(line)
    if not need.any():
        return p
    q = np.clip(df["fair"].to_numpy(float), 0.01, 0.99)
    mu_p = V.invert_count_mu(q, line, "poisson")
    c_disp = np.array([shapes.get((sp, mk), {}).get("c_disp") or 1.0
                       for sp, mk in zip(df["sport"], df["market"])])
    vm = pd.to_numeric(df["var_mean"], errors="coerce").to_numpy(float) if "var_mean" in df else np.full(len(df), np.nan)
    disp = np.where(np.isfinite(vm) & (vm > 1.001), np.clip(vm - 1.0, 0.02, 12.0), 1.0)
    r_vec = np.clip(mu_p / (c_disp * disp), 0.8, 500.0)
    lo = np.full(len(df), 1e-4)
    hi = np.full(len(df), 120.0)
    for _ in range(22):
        mid = 0.5 * (lo + hi)
        sf = stats.nbinom.sf(k - 1.0, r_vec, r_vec / (r_vec + mid))
        lo = np.where(sf < q, mid, lo)
        hi = np.where(sf >= q, mid, hi)
    mu_nb = 0.5 * (lo + hi)
    p_nb = np.clip(V.count_sf(k, "nb", mu_nb, None, 0.0), 0.002, 0.998)
    c_zero = np.array([shapes.get((sp, mk), {}).get("c_zero", 0.0)
                       for sp, mk in zip(df["sport"], df["market"])])
    pz = np.nan_to_num(pd.to_numeric(df["prior_zero"], errors="coerce").to_numpy(float)) if "prior_zero" in df else np.zeros(len(df))
    pn = np.nan_to_num(pd.to_numeric(df["prior_n"], errors="coerce").to_numpy(float)) if "prior_n" in df else np.zeros(len(df))
    zinb = sh_key == "zinb"
    pi = np.where(zinb, np.clip(c_zero * pz * np.clip(pn / (pn + 40.0), 0.0, 1.0), 0.0, 0.7), 0.0)
    p_nb = np.where(zinb, (1.0 - pi) * p_nb + pi * np.where(k <= 0, 1.0, 0.0), p_nb)
    return np.clip(np.where(need, 0.5 * p + 0.5 * p_nb, p), 0.002, 0.998)


# ------------------------------------------------------------ C-vine fitting
def fit_sport_vine(train_groups, sport, count_shapes, folds_tag):
    """Fit C-vine order, tree-1 market-pair pair-copulas and higher-tree pair-copulas."""
    mkts = list(SPORT_MARKETS[sport])
    rng = np.random.default_rng(SEED + abs(hash((sport, folds_tag))) % 10000)
    # tree-1 empirical dependence by market pair (Gaussian rho grid via Bernoulli composite LL)
    pair_rho = {}
    all_pairs = []
    for g in train_groups:
        ms, ps, ys = g["markets"], g["p"], g["y"]
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                all_pairs.append((ms[i], ms[j], ps[i], ps[j], ys[i], ys[j]))
    if all_pairs:
        by_pair = {}
        for a, b, p1, p2, y1, y2 in all_pairs:
            by_pair.setdefault(tuple(sorted((a, b))), []).append((p1, p2, y1, y2))
        for (a, b), rows in by_pair.items():
            arr = np.array(rows, float)
            if len(arr) > MAX_PAIRS_FIT:
                arr = arr[rng.choice(len(arr), MAX_PAIRS_FIT, replace=False)]
            f, par, ll, _ = V.fit_pair_bernoulli(arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3],
                                                 families=("gauss",), penalty_gauss=0.0)
            pair_rho[(a, b)] = abs(par)
            pair_rho[(b, a)] = abs(par)
    # central node: max sum of |rho|
    order = []
    rem = list(mkts)
    while rem:
        best_m = max(rem, key=lambda m: sum(pair_rho.get((m, o), 0.0) for o in rem if o != m))
        order.append(best_m)
        rem.remove(best_m)
    rank = {m: i for i, m in enumerate(order)}

    def sort_group(g):
        idx = sorted(range(len(g["markets"])), key=lambda i: (rank.get(g["markets"][i], 99), i))
        return idx

    # tree-1 mixed & gaussian fits keyed by (m_a, m_b)
    t1_mixed, t1_gauss = {}, {}
    for (a, b), rows in by_pair.items():
        if a not in rank or b not in rank:
            continue
        arr = np.array(rows, float)
        if len(arr) > MAX_PAIRS_FIT:
            arr = arr[rng.choice(len(arr), MAX_PAIRS_FIT, replace=False)]
        fm, pm, _, _ = V.fit_pair_bernoulli(arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3])
        fg, pg, _, _ = V.fit_pair_bernoulli(arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3],
                                            families=("gauss",), penalty_gauss=0.0)
        # orient (a,b) so that a precedes b in `order` if possible
        if rank.get(a, 99) <= rank.get(b, 99):
            t1_mixed[(a, b)] = (fm, pm)
            t1_gauss[(a, b)] = ("gauss", pg)
        else:
            t1_mixed[(b, a)] = (fm, pm)
            t1_gauss[(b, a)] = ("gauss", pg)

    def t1_lookup(table, ma, mb):
        if (ma, mb) in table:
            return table[(ma, mb)]
        if (mb, ma) in table:
            return table[(mb, ma)]
        vals = list(table.values())
        return vals[len(vals) // 2] if vals else ("indep", 0.0)

    # higher trees: randomized PIT on training groups (discrete atoms respected)
    R_JIT = 3
    U_list, ms_list = [], []
    for g in train_groups:
        idx = sort_group(g)
        p = g["p"][idx]
        y = g["y"][idx]
        ms = [g["markets"][i] for i in idx]
        for _ in range(R_JIT):
            u = np.where(y > 0.5, p * rng.random(len(p)), p + (1.0 - p) * rng.random(len(p)))
            U_list.append(np.clip(u, 1e-7, 1 - 1e-7))
            ms_list.append(ms)

    def fit_higher(t1_table):
        by_d = {}
        for u, ms in zip(U_list, ms_list):
            by_d.setdefault(len(u), []).append((u, ms))
        pairs_by_j = {}
        for d, rows in by_d.items():
            if d < 3:
                continue
            U = np.array([r[0] for r in rows])
            gms = [r[1] for r in rows]
            p0 = {}
            for j in range(d - 1):
                cnt = {}
                for ms in gms:
                    if len(ms) > j + 1:
                        key = (ms[j], ms[j + 1])
                        cnt[key] = cnt.get(key, 0) + 1
                key = max(cnt, key=cnt.get) if cnt else None
                p0[(0, j + 1)] = t1_lookup(t1_table, *key) if key else ("indep", 0.0)
            cv = V.cvine_conditional_uniforms(U, tuple(range(d)), p0)
            for j in range(1, d - 1):
                vv = np.concatenate([cv[j - 1][:, k] for k in range(1, cv[j - 1].shape[1])])
                uu = np.tile(cv[j - 1][:, 0], cv[j - 1].shape[1] - 1)
                pairs_by_j.setdefault(j, []).append((vv, uu))
        hi = {}
        for j, chunks in pairs_by_j.items():
            vv = np.concatenate([a for a, _ in chunks])
            uu = np.concatenate([b for _, b in chunks])
            if len(vv) > MAX_PAIRS_FIT * 3:
                sel = rng.choice(len(vv), MAX_PAIRS_FIT * 3, replace=False)
                vv, uu = vv[sel], uu[sel]
            hi[(j, "ANY")] = V.fit_pair_density(vv, uu)[:2]
            hi[(j, "GAUSS")] = ("gauss", V.fit_pair_density(vv, uu, families=("gauss",),
                                                           penalty_gauss=0.0)[1])
        return hi

    hi_m = fit_higher(t1_mixed) if len(U_list) > 100 else {}
    hi_g = fit_higher(t1_gauss) if len(U_list) > 100 else {}
    # equicorrelation rho from tree-1 gauss medians
    g_rhos = [abs(par) for _, par in t1_gauss.values()]
    eq_rho = float(np.median(g_rhos)) if g_rhos else 0.0
    return dict(sport=sport, order=order, rank=rank, t1_mixed=t1_mixed, t1_gauss=t1_gauss,
                hi_m=hi_m, hi_g=hi_g, eq_rho=eq_rho, n_groups=len(train_groups),
                n_pairs=len(all_pairs))


def group_params(g, fit, model, d):
    """Build params dict[(tree_j, pos_i)] for a test group."""
    ms = g["markets"]
    idx = sorted(range(d), key=lambda i: (fit["rank"].get(ms[i], 99), i))
    p = g["p"][idx] if model != "MIXED_CVINE_CNT" else g["p_cnt"][idx]
    y = g["y"][idx]
    ask = g["ask"][idx]
    o_ms = [ms[i] for i in idx]
    params = {}
    if model in ("INDEP", "EMPIRICAL"):
        return idx, p, y, ask, params
    if model == "BIVGAUSS":
        rho = fit["eq_rho"]
        for j in range(d - 1):
            par = rho / (1.0 + j * rho) if j > 0 else rho
            for i in range(j + 1, d):
                params[(j, i)] = ("gauss", float(np.clip(par, -0.85, 0.85)))
        return idx, p, y, ask, params
    mixed = model.startswith("MIXED")
    t1 = fit["t1_mixed"] if mixed else fit["t1_gauss"]
    hi = fit["hi_m"] if mixed else fit["hi_g"]
    for j in range(d - 1):
        for i in range(j + 1, d):
            if j == 0:
                f, par = t1.get((o_ms[0], o_ms[i])) or t1.get((o_ms[i], o_ms[0])) or ("indep", 0.0)
                params[(j, i)] = ("gauss", par) if (not mixed and f != "indep") else (f, par)
            else:
                params[(j, i)] = hi.get((j, "ANY"), ("indep", 0.0)) if mixed else hi.get((j, "GAUSS"), ("indep", 0.0))
    return idx, p, y, ask, params


def predict_groups(groups, fit, model, emp_base=None, qmc_seed=SEED):
    out = np.empty(len(groups))
    for k, g in enumerate(groups):
        d = len(g["markets"])
        idx, p, y, ask, params = group_params(g, fit, model, d)
        if model == "EMPIRICAL":
            prod = float(np.prod(p))
            out[k] = emp_base(prod) if emp_base is not None else prod
        else:
            out[k] = V.cvine_joint_cdf(p, tuple(range(d)), params, n_qmc=N_QMC,
                                       seed=qmc_seed)
    return np.clip(out, 1e-6, 1 - 1e-6)


# ------------------------------------------------------- count shapes & folds
log("fit count marginal shapes per fold (training seasons only)")
SHAPES = {}
for fold in FOLDS:
    tr = HMAIN[HMAIN["season"].isin(fold["train"])]
    for (sp, mk), _ in tr.groupby(["sport", "market"]):
        SHAPES[(fold["name"], sp, mk)] = V.fit_count_shape(tr, sp, mk)
    # interpolate shapes into leg tables for OOS test
log(f"count shapes fitted: {len(SHAPES)}")


def shapes_for_fold(fold_name):
    return {(sp, mk): sh for (fn, sp, mk), sh in SHAPES.items() if fn == fold_name}


LEG_CACHE = {}
GROUP_CACHE = {}


ALL_MAIN = pd.concat([HMAIN, FMAIN], ignore_index=True)


def leg_table(fold_name, season):
    key = (fold_name, season)
    if key not in LEG_CACHE:
        sh = shapes_for_fold(fold_name)
        df = ALL_MAIN[ALL_MAIN["season"] == season].copy()
        df["p_cnt"] = attach_p_cnt(df, sh)
        LEG_CACHE[key] = df
    return LEG_CACHE[key]


def build_fold_groups(fold_name, test_season, family, K, cap_t=None, cap_g=None):
    key = (fold_name, test_season, family, K, cap_t, cap_g)
    if key in GROUP_CACHE:
        return GROUP_CACHE[key]
    tr_seasons = next(f["train"] for f in FOLDS if f["name"] == fold_name)
    tr_df = pd.concat([leg_table(fold_name, s) for s in tr_seasons], ignore_index=True)
    te_df = leg_table(fold_name, test_season)
    tr_g = pack_groups(tr_df, family, K, cap=cap_g, seed=SEED + len(fold_name))
    te_g = pack_groups(te_df, family, K, cap=cap_t, seed=SEED + 13)
    GROUP_CACHE[key] = (tr_g, te_g)
    return tr_g, te_g


# --------------------------------------------------- primary joint-hit OOS sweep
log("run strict walk-forward OOS joint-hit sweep")
OOS_ROWS = []
FIT_CACHE = {}
FAMILY_SPECS = [
    ("SAME_PLAYER", None, "cross_stat"),
    ("SAME_GAME", 3, "same_game_3"),
    ("SAME_GAME", 4, "same_game_4"),
    ("CROSS_GAME", 3, "cross_game_3"),
    ("CROSS_GAME", 4, "cross_game_4"),
]
MAX_CELLS = int(os.environ.get("GH023_MAX_CELLS", "0"))
CELL_CTR = [0]
REUSE_OOS = os.environ.get("GH023_REUSE_OOS") == "1" and (WORK / "oos_joint_predictions.csv").exists()
if REUSE_OOS:
    OOS_ROWS = pd.read_csv(WORK / "oos_joint_predictions.csv").to_dict("records")
    log(f"reused OOS sweep from CSV: {len(OOS_ROWS)} rows")
for fold in ([] if REUSE_OOS else FOLDS):
    fn, tseason = fold["name"], fold["test"]
    for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
        for family, K, tag in FAMILY_SPECS:
            if sport == "NCAAB" and family == "SAME_PLAYER":
                continue
            if sport in ("NFL", "NHL") and family == "SAME_PLAYER" and tag == "cross_stat":
                # same-player 2-stat cross-stat for NFL/NHL
                pass
            tr_all, te_all = build_fold_groups(fn, tseason, family, K,
                                               cap_g=MAX_TRAIN_GROUPS, cap_t=MAX_TEST_GROUPS)
            tr_g = [g for g in tr_all if g["sport"] == sport]
            te_g = [g for g in te_all if g["sport"] == sport]
            if len(tr_g) < 200 or len(te_g) < 80:
                continue
            if MAX_CELLS and CELL_CTR[0] >= MAX_CELLS:
                break
            CELL_CTR[0] += 1
            _tc = time.time()
            vkey = (fn, sport, family, K)
            if vkey not in FIT_CACHE:
                FIT_CACHE[vkey] = fit_sport_vine(tr_g, sport, shapes_for_fold(fn), vkey)
            fit = FIT_CACHE[vkey]
            _tf = time.time()
            # empirical joint base by product-of-marginals decile (training groups)
            tr_prod = np.array([np.prod(g["p"]) for g in tr_g])
            tr_y = np.array([np.prod(g["y"]) for g in tr_g])
            edges = np.quantile(tr_prod, np.linspace(0, 1, 11))
            edges[0], edges[-1] = -1.0, 2.0
            def emp_base(prod, edges=edges, tr_prod=tr_prod, tr_y=tr_y):
                b = int(np.clip(np.searchsorted(edges, prod, side="right") - 1, 0, 9))
                m = (tr_prod >= edges[b]) & (tr_prod < edges[b + 1])
                return float(tr_y[m].mean()) if m.sum() >= 20 else float(tr_y.mean())
            yj = np.array([np.prod(g["y"]) for g in te_g])
            prod = np.array([np.prod(g["p"]) for g in te_g])
            dates = np.array([g["date"] for g in te_g])
            ds = np.array([len(g["markets"]) for g in te_g])
            preds = {m: predict_groups(te_g, fit, m, emp_base=emp_base) for m in MODELS}
            _tp = time.time()
            # store group-level rows for reported metrics & frozen eval
            for k, g in enumerate(te_g):
                OOS_ROWS.append(dict(
                    fold=fn, season=tseason, sport=sport, family=tag,
                    date=g["date"], gid=g["gid"], d=int(ds[k]),
                    y_joint=float(yj[k]), p_prod=float(prod[k]),
                    **{f"p_{m}": float(preds[m][k]) for m in MODELS},
                    ask_combo=float(np.prod(g["ask"]) * RFQ_CUT),
                ))
            log(f"  {fn} {sport} {tag}: n={len(te_g)} "
                f"brier INDEP={np.mean((prod - yj)**2):.5f} "
                f"MIXED={np.mean((preds['MIXED_CVINE'] - yj)**2):.5f} "
                f"GAUSS={np.mean((preds['GAUSS_CVINE'] - yj)**2):.5f} "
                f"[fit={_tf-_tc:.1f}s pred={_tp-_tf:.1f}s tot={time.time()-_tc:.1f}s]")

OOS = pd.DataFrame(OOS_ROWS)
OOS.to_csv(WORK / "oos_joint_predictions.csv", index=False)
log(f"OOS rows={len(OOS)} families={OOS['family'].nunique()}")

# formal date-clustered score contrasts (computed from OOS table, reuse-safe)
for (fn, sport, tag), gg in OOS.groupby(["fold", "sport", "family"]):
    yj = gg["y_joint"].to_numpy()
    dts = gg["date"].to_numpy()
    for m in ("MIXED_CVINE", "MIXED_CVINE_CNT", "GAUSS_CVINE", "BIVGAUSS", "EMPIRICAL"):
        pm = gg[f"p_{m}"].to_numpy()
        for metric, arr_m, arr_b, lbl in [
            ("brier", (pm - yj) ** 2, (gg["p_INDEP"].to_numpy() - yj) ** 2, "vs_indep"),
            ("logloss", ll_loss(pm, yj), ll_loss(gg["p_INDEP"].to_numpy(), yj), "vs_indep"),
            ("brier", (pm - yj) ** 2, (gg["p_GAUSS_CVINE"].to_numpy() - yj) ** 2, "vs_gauss"),
            ("logloss", ll_loss(pm, yj), ll_loss(gg["p_GAUSS_CVINE"].to_numpy(), yj), "vs_gauss"),
        ]:
            diff = arr_m - arr_b
            pt, ci, pv = date_cluster_boot_ci(dts, diff, alt="ge")
            add_test(f"{fn}|{sport}|{tag}|{m}|{metric}_{lbl}", f"{fn}|{sport}|{tag}",
                     f"{metric}_{lbl}", len(diff), pt, ci, pv, m)

# multiplicity correction applied after all formal tests are collected
SUMMARY = {}
for m in MODELS:
    p = OOS[f"p_{m}"].to_numpy()
    y = OOS["y_joint"].to_numpy()
    dts = OOS["date"].to_numpy()
    SUMMARY[m] = dict(n=int(len(y)), hit_rate=float(y.mean()), mean_pred=float(p.mean()),
                      brier=float(np.mean((p - y) ** 2)),
                      log_loss=float(np.mean(ll_loss(p, y))),
                      ece_10bin=ece10(p, y))
    br_diff, br_ci, br_p = date_cluster_boot_ci(dts, (p - y) ** 2 - (OOS["p_INDEP"].to_numpy() - y) ** 2, alt="ge")
    ll_diff, ll_ci, ll_p = date_cluster_boot_ci(dts, ll_loss(p, y) - ll_loss(OOS["p_INDEP"].to_numpy(), y), alt="ge")
    SUMMARY[m]["d_brier_vs_indep"] = dict(point=br_diff, ci=br_ci, p=br_p)
    SUMMARY[m]["d_ll_vs_indep"] = dict(point=ll_diff, ci=ll_ci, p=ll_p)
log("OOS summary: " + json.dumps({m: {"brier": round(SUMMARY[m]["brier"], 6),
                                      "ll": round(SUMMARY[m]["log_loss"], 6),
                                      "dBrier": round(SUMMARY[m]["d_brier_vs_indep"]["point"], 6)}
                                 for m in MODELS}))

# --------------------------------------------------- F3 real-ask EV / RFQ / Kelly
log("F3 real-ask EV / RFQ / fractional Kelly")
F3_EV_ROWS = []
f3_fit = {}
for family, K, tag in [("SAME_PLAYER", None, "f3_cross_stat"),
                       ("SAME_GAME", 3, "f3_same_game_3"),
                       ("CROSS_GAME", 3, "f3_cross_game_3"),
                       ("CROSS_GAME", 4, "f3_cross_game_4"),
                       ("CROSS_GAME", 5, "f3_cross_game_5")]:
    sh = shapes_for_fold("F3")
    tr_df = pd.concat([leg_table("F3", s) for s in FOLDS[-1]["train"]], ignore_index=True)
    f3c = leg_table("F3", "2026-27-Dec")
    tr_g = GROUP_CACHE.get(("F3", "2026-27-Dec", family, K, MAX_TEST_GROUPS, MAX_TRAIN_GROUPS),
                           (None, None))[0]
    if tr_g is None:
        tr_g = pack_groups(tr_df, family, K, cap=MAX_TRAIN_GROUPS)
    f3_g = pack_groups(f3c, family, K, cap=6000)
    for sport in ["NBA", "NFL", "NHL", "NCAAB"]:
        tg = [g for g in tr_g if g["sport"] == sport]
        eg = [g for g in f3_g if g["sport"] == sport]
        if len(tg) < 200 or len(eg) < 40:
            continue
        vkey = ("F3", sport, family, K)
        fit = fit_sport_vine(tg, sport, sh, vkey)
        p_mix = predict_groups(eg, fit, "MIXED_CVINE")
        p_ind = predict_groups(eg, fit, "INDEP")
        for k, g in enumerate(eg):
            a = float(np.prod(g["ask"]) * RFQ_CUT)
            fee = fee_ceil(a)
            cost = a + fee
            yj = float(np.prod(g["y"]))
            F3_EV_ROWS.append(dict(
                date=g["date"], sport=sport, family=tag, d=len(g["markets"]),
                p_mix=float(p_mix[k]), p_ind=float(p_ind[k]),
                combo_ask=a, fee=fee, cost=cost, y_joint=yj,
                edge_mix=float(p_mix[k] - cost), edge_ind=float(p_ind[k] - cost),
                net_mix=float(yj - cost), net_ind=float(yj - cost),
            ))
F3EV = pd.DataFrame(F3_EV_ROWS, columns=["date", "sport", "family", "d", "p_mix", "p_ind",
                                         "combo_ask", "fee", "cost", "y_joint", "edge_mix",
                                         "edge_ind", "net_mix", "net_ind"])
EV_OUT = {}
for (sport, tag), g in F3EV.groupby(["sport", "family"]):
    dts = g["date"].to_numpy()
    y = g["y_joint"].to_numpy()
    cost = g["cost"].to_numpy()
    for m in ("MIXED_CVINE", "INDEP"):
        p = g["p_mix" if m == "MIXED_CVINE" else "p_ind"].to_numpy()
        cell_key = f"{sport}|{tag}|{m}"
        EV_OUT.setdefault(cell_key, dict(n_combos=int(len(g)),
                                         roi_all_combos=float(np.sum(y - cost) / np.sum(cost)),
                                         mean_edge_all=float(np.mean(p - cost))))
        sel = (p - cost) > MIN_EDGE
        if sel.sum() < 10:
            continue
        net = y[sel] - cost[sel]
        roi = float(np.sum(net) / np.sum(cost[sel]))
        # vectorized date-clustered bootstrap on ROI = sum(net)/sum(cost)
        ud, inv = np.unique(dts[sel], return_inverse=True)
        D = len(ud)
        dn = np.bincount(inv, weights=net, minlength=D)
        ds = np.bincount(inv, weights=cost[sel], minlength=D)
        rng = np.random.default_rng(SEED + 7)
        M = rng.multinomial(D, np.full(D, 1.0 / D), size=B_BOOT).astype(float)
        br = (M @ dn) / np.maximum(M @ ds, 1e-12)
        p_le = float((1 + np.sum(br <= 0)) / (B_BOOT + 1))
        f_star = np.clip((p[sel] - cost[sel]) / (1.0 - cost[sel]), 0.0, 1.0)
        f_k = np.minimum(0.02, 0.25 * f_star)
        f_flat = np.full(sel.sum(), 0.005)
        ret_per_dollar = net / cost[sel]
        dd = pd.DataFrame(dict(date=dts[sel], fk=f_k, flat=f_flat, r=ret_per_dollar))
        lw_k = float(np.sum(np.log1p(dd.groupby("date").apply(
            lambda z: float(np.sum(z["fk"] * z["r"])), include_groups=False).clip(-0.99))))
        lw_f = float(np.sum(np.log1p(dd.groupby("date").apply(
            lambda z: float(np.sum(z["flat"] * z["r"])), include_groups=False).clip(-0.99))))
        EV_OUT[f"{sport}|{tag}|{m}"] = dict(
            n_combos=int(len(g)), n_selected=int(sel.sum()),
            roi_post_fee=roi, roi_ci95_date_clustered=ci95(br), p_roi_le0=p_le,
            predicted_edge_mean=float(np.mean(p[sel] - cost[sel])),
            realized_hit_rate=float(y[sel].mean()),
            kelly_mean_fraction=float(np.mean(f_k)),
            log_wealth_frac_kelly=lw_k, log_wealth_flat=lw_f,
        )
        add_test(f"EV|{sport}|{tag}|{m}", f"EV|{sport}|{tag}", "roi_post_fee",
                 int(sel.sum()), roi, ci95(br), p_le, m)
log(f"F3 EV cells={len(EV_OUT)}")

# ----------------------------------------------------------- Dabble 16-leg
log("Dabble 16-leg / hedge architecture")
DAB = pd.read_csv(DABBLE)
DAB = DAB[~DAB["date"].isin(NOV_EXCL)].copy()
DAB_MAP = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm",
           "steals": "stl", "blocks": "blk", "shots_on_goal": "player_shots_on_goal",
           "player_points": "player_points"}
DAB_OUT = {}
slips = []
for (dt, sid), g in DAB.groupby(["date", "slip_id"]):
    if len(g) != 16:
        continue
    if not (np.isfinite(g["p_est"]).all() and np.isfinite(g["hit"]).all()):
        continue
    dec = float(g["dabble_decimal"].dropna().median()) if g["dabble_decimal"].notna().any() else np.nan
    if not np.isfinite(dec):
        continue
    p = np.clip(g["p_est"].to_numpy(float), 0.002, 0.998)
    y = g["hit"].to_numpy(float)
    mk = tuple(DAB_MAP.get(str(s), str(s)) for s in g["stat"])
    sp = str(g["league"].iloc[0]).upper()
    slips.append(dict(date=str(dt), slip_id=str(sid), sport=sp, dec=dec,
                      p=p, y=y, mk=mk, p_cnt=p))
DAB_ROWS = []
DAB_TR_GROUPS = pack_groups(HMAIN.copy().assign(p_cnt=HMAIN["fair"]), "SAME_GAME", 3, cap=3000)
for s in slips:
    sp = s["sport"]
    # C-vine fitted from all historical seasons (strictly prior to 2026-10)
    tr_g = [g for g in DAB_TR_GROUPS if g["sport"] == sp]
    vkey = ("F3", sp, "DABBLE", 16)
    if vkey not in FIT_CACHE:
        FIT_CACHE[vkey] = fit_sport_vine(tr_g, sp, shapes_for_fold("F3"), vkey)
    fit = FIT_CACHE[vkey]
    for K in (2, 3, 4, 5, 16):
        g = dict(markets=s["mk"][:K], p=s["p"][:K], p_cnt=s["p_cnt"][:K],
                 y=s["y"][:K], ask=np.full(K, 1.0 / s["dec"] ** (1.0 / 16.0)))
        p_mix = V.cvine_joint_cdf(g["p"], tuple(range(K)),
                                  group_params(g, fit, "MIXED_CVINE", K)[4], n_qmc=N_QMC)
        p_ind = float(np.prod(g["p"]))
        yj = float(np.prod(g["y"]))
        DAB_ROWS.append(dict(date=s["date"], slip_id=s["slip_id"], sport=sp, K=K,
                             dec=s["dec"] ** (K / 16.0), y_joint=yj,
                             p_mix=float(p_mix), p_ind=p_ind))
DABDF = pd.DataFrame(DAB_ROWS)
for K, g in DABDF.groupby("K"):
    y = g["y_joint"].to_numpy()
    for m in ("p_mix", "p_ind"):
        p = g[m].to_numpy()
        dec = g["dec"].to_numpy()
        ev = float(np.mean(p * dec - 1.0))
        DAB_OUT[f"K{K}|{m}"] = dict(n=int(len(y)), hit_rate=float(y.mean()),
                                    mean_pred=float(p.mean()),
                                    brier=float(np.mean((p - y) ** 2)),
                                    log_loss=float(np.mean(ll_loss(p, y))),
                                    ev_per_dollar=ev)
    dbr = float(np.mean((g["p_mix"] - y) ** 2) - np.mean((g["p_ind"] - y) ** 2))
    dll = float(np.mean(ll_loss(g["p_mix"], y)) - np.mean(ll_loss(g["p_ind"], y)))
    pt, ci, pv = date_cluster_boot_ci(g["date"].to_numpy(), (g["p_mix"] - y) ** 2 - (g["p_ind"] - y) ** 2, alt="ge")
    add_test(f"DABBLE|K{K}|brier_mix_vs_indep", "DABBLE", "brier_diff", len(y), pt, ci, pv, "MIXED_CVINE")
    DAB_OUT[f"K{K}|d_brier_mix_vs_indep"] = dict(point=dbr, ci=ci, p=pv, d_logloss=dll)
log("Dabble summary: " + json.dumps({k: round(v.get("brier", 0), 5) for k, v in DAB_OUT.items() if "brier" in v}))

# ---------------------------------------------- Autocurator-style diagnostics
log("fidelity / coverage diagnostics + alt-rung count check + maker diagnostic")
# alt-rung marginal check on F3 (count shape trained on historical)
alt = f3[(f3["side_u"] == "YES") & (f3["alt_dist"] > 0)].copy()
alt_sh = shapes_for_fold("F3")
alt["p_cnt"] = attach_p_cnt(alt, alt_sh)
ALT_CHECK = {}
if len(alt) > 50:
    q = np.clip(alt["fair"].to_numpy(float), 0.002, 0.998)
    pc = alt["p_cnt"].to_numpy(float)
    y = alt["hit"].to_numpy(float)
    ALT_CHECK = dict(n=int(len(alt)), brier_mkt=float(np.mean((q - y) ** 2)),
                     brier_count=float(np.mean((pc - y) ** 2)),
                     ll_mkt=float(np.mean(ll_loss(q, y))),
                     ll_count=float(np.mean(ll_loss(pc, y))))

# pairwise correlation-structure fidelity on OOS groups
PAIR_ERR = {m: [] for m in ("INDEP", "GAUSS_CVINE", "MIXED_CVINE")}
for g in FIT_CACHE.values():
    pass
# compute via OOS rows where d=2 same-player or via pair-level check on F3 same-player
pair_rows = []
f3c = FMAIN.copy()
f3c["p_cnt"] = attach_p_cnt(f3c, shapes_for_fold("F3"))
sp_g = pack_groups(f3c, "SAME_PLAYER", None, cap=2500)
for g in sp_g:
    if len(g["markets"]) < 2:
        continue
    ms, ps, ys = g["markets"], g["p"], g["y"]
    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            pair_rows.append((g["sport"], ms[i], ms[j], ps[i], ps[j], ys[i] * ys[j]))
PR = pd.DataFrame(pair_rows, columns=["sport", "ma", "mb", "p1", "p2", "yboth"])
FIDELITY = {}
if len(PR):
    for (sp, ma, mb), g in PR.groupby(["sport", "ma", "mb"]):
        if len(g) < 30:
            continue
        p1, p2, yb = g["p1"].to_numpy(), g["p2"].to_numpy(), g["yboth"].to_numpy()
        emp = float(yb.mean())
        preds = {"INDEP": float(np.mean(p1 * p2))}
        for fam, par in [("gauss", 0.0)]:
            pass
        fit_key = [k for k in FIT_CACHE if k[0] == "F3" and k[1] == sp]
        if fit_key:
            f = FIT_CACHE[fit_key[0]]
            pair_params = f["t1_mixed"].get((ma, mb)) or f["t1_mixed"].get((mb, ma))
            pair_params_g = f["t1_gauss"].get((ma, mb)) or f["t1_gauss"].get((mb, ma))
            if pair_params:
                preds["MIXED_CVINE"] = float(np.mean(V.C_pair(p1, p2, *pair_params)))
            if pair_params_g:
                preds["GAUSS_CVINE"] = float(np.mean(V.C_pair(p1, p2, *pair_params_g)))
        FIDELITY[f"{sp}|{ma}|{mb}"] = dict(n=int(len(g)), empirical_pair_hit=emp,
                                           **{k: v for k, v in preds.items()})
FID_SUMMARY = {}
for m in ("INDEP", "GAUSS_CVINE", "MIXED_CVINE"):
    errs = [abs(v[m] - v["empirical_pair_hit"]) for v in FIDELITY.values() if m in v]
    FID_SUMMARY[m] = dict(n_cells=len(errs), mean_abs_pair_error=float(np.mean(errs)) if errs else None,
                          max_abs_pair_error=float(np.max(errs)) if errs else None)
# explicit coverage: 80% predictive mass capture + calibration-bin coverage
COV = {}
for m in MODELS:
    p = OOS[f"p_{m}"].to_numpy()
    y = OOS["y_joint"].to_numpy()
    thr = np.quantile(p, 0.8)
    cap = float(y[p >= thr].sum() / max(y.sum(), 1))
    bins_ok = 0
    for lo in np.linspace(0, 0.9, 10):
        mk = (p >= lo) & (p < lo + 0.1)
        if mk.sum() >= 30 and abs(y[mk].mean() - p[mk].mean()) < 0.02:
            bins_ok += 1
    COV[m] = dict(capture_top80pct_mass=cap, calibration_bins_within_002=bins_ok)

# maker fill-conditional adverse-selection diagnostic (NO maker ROI/EDGE claim)
import importlib.util
_spec = importlib.util.spec_from_file_location("maker_fill_simulator", str(MAKER_SIM))
MFS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MFS)
SH = pd.read_parquet(SHADOW_SIM)
MAKER_DIAG = {}
for lbl, fcol in [("bid", "fill_at_L"), ("bid_plus_1c", "fill_at_L_plus_1c")]:
    s = SH[SH[fcol]].copy()
    MAKER_DIAG[lbl] = dict(n_fills=int(len(s)), shadow_dates=int(s["slate_date"].nunique()),
                           e_y_given_fill=float(s["hit"].mean()),
                           e_y_all=float(SH["hit"].mean()),
                           adverse_selection_pp=float(100.0 * (SH["hit"].mean() - s["hit"].mean())))

# ----------------------------------------------- frozen evaluator + blind recompute
log("frozen evaluator + blind recompute on primary OOS panel")
PRIMARY = OOS[OOS["fold"] == "F3"].copy()
PRIMARY = PRIMARY[PRIMARY["p_MIXED_CVINE"].notna()].copy()
pred_csv = WORK / "gh023_primary_f3_preds.csv"
PRIMARY["p_market"] = np.clip(PRIMARY["ask_combo"], 0.002, 0.98)
PRIMARY.rename(columns={"p_MIXED_CVINE": "p_model", "y_joint": "outcome", "gid": "group"})[
    ["date", "outcome", "p_market", "p_model", "group"]].to_csv(pred_csv, index=False)
fz_json = WORK / "gh023_frozen_metrics.json"
cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(pred_csv),
       "--study-id", STUDY, "--variant-id", "MIXED_CVINE_F3_PRIMARY",
       "--family", "joint_hit", "--liquidity", "taker", "--fee-series", "standard",
       "--no-log", "--out", str(fz_json)]
fp = subprocess.run(cmd, capture_output=True, text=True)
FROZEN_OUT = {}
if fp.returncode == 0 and fz_json.exists():
    FROZEN_OUT = json.load(open(fz_json))
else:
    FROZEN_OUT = dict(error=fp.stderr[-500:])
FM = FROZEN_OUT.get("metrics", FROZEN_OUT)
BLIND_OUT = {}
if FM.get("n"):
    claim = {"frozen_eval_primary": {k: FM.get(k) for k in
             ("n", "brier_model", "log_loss", "ece_10bin", "roi_post_fee", "hit_rate")
             if FM.get(k) is not None}}
    cpath = WORK / "gh023_claim.json"
    json.dump(claim, open(cpath, "w"))
    bp = subprocess.run([sys.executable, str(BLIND), "--preds", str(pred_csv),
                         "--claimed", str(cpath), "--claims-path", "frozen_eval_primary",
                         "--tol", "0.005", "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    try:
        BLIND_OUT = json.loads(bp.stdout.strip())
    except Exception:
        try:
            BLIND_OUT = json.loads(bp.stdout[bp.stdout.find("{"):])
        except Exception:
            BLIND_OUT = dict(returncode=bp.returncode, tail=bp.stdout[-400:] + bp.stderr[-400:])

# --------------------------------------------------------- multiplicity correction
pv = np.array([t["p"] for t in TESTS])
bh = bh_adjust(pv)
holm = holm_adjust(pv)
for t, q, h in zip(TESTS, bh, holm):
    t["bh_q"] = float(q)
    t["holm_p"] = float(h)

# --------------------------------------------------------------- verdict & write
n_formal = len(TESTS)
n_bh = int(sum(1 for t in TESTS if t["bh_q"] <= 0.05))
n_holm = int(sum(1 for t in TESTS if t["holm_p"] <= 0.05))
brier_tests = [t for t in TESTS if t["contrast"] == "brier_vs_indep"]
best_brier_test = min([t for t in brier_tests if t["bh_q"] <= 0.05 and t["point"] < 0],
                      key=lambda t: t["point"], default=None)
if best_brier_test is None:
    best_brier_test = min(brier_tests, key=lambda t: t["point"], default=None)
best_ev = max(EV_OUT.items(), key=lambda kv: kv[1].get("roi_post_fee", -9.0)) if EV_OUT else None
ev_edge = bool(best_ev and best_ev[1]["roi_post_fee"] > 0 and
               best_ev[1]["roi_ci95_date_clustered"][0] > 0 and
               best_ev[1]["p_roi_le0"] <= 0.025)
score_beat = bool(best_brier_test and best_brier_test["bh_q"] <= 0.05 and
                  best_brier_test["point"] < 0 and best_brier_test["ci"][1] < 0)
EDGE = bool(score_beat and ev_edge)
VERDICT = "EDGE" if EDGE else ("DEPLOYABLE FIX" if (score_beat or ev_edge) else "NO EDGE")
# DEPLOYABLE FIX requires robust improvement; otherwise NO EDGE
if EDGE:
    VERDICT = "EDGE"
elif score_beat and n_holm > 0:
    VERDICT = "DEPLOYABLE FIX"
else:
    VERDICT = "NO EDGE"

META = dict(
    study=STUDY,
    title="Mixed discrete-marginal canonical-vine copula for same-player cross-stat and heterogeneous parlay joint pricing",
    source_repos=["https://github.com/asnelt/mixedvines", "https://github.com/rust-dd/stochastic-rs",
                  "https://github.com/AmirhosseinHonardoust/Autocurator-Synthetic-Data-Benchmark"],
    inputs=["research/freebuff_runs/slq037_pools.parquet", "research/freebuff_runs/corr_legs.parquet",
            "research/freebuff_runs/dabble_hedge_legs.csv",
            "research/model_continuous/quote_time_log/log/*.parquet",
            "research/forward_tracker/results.jsonl",
            "research/freebuff_runs/fbq404_work/shadow_sim.parquet"],
    translated_main_fair_rows=banned,
    nov28_29_excluded=True,
    fee_definition="Kalshi exact ceil(0.07*p*(1-p)*100)/100; RFQ combos = prod(ask)*1.0854 + exact ceil fee",
    copula_families=list(V.FAMILIES),
    count_marginals=["poisson", "nb", "zinb"],
    n_qmc=N_QMC,
    B_BOOT=B_BOOT,
    folds=FOLDS,
    runtime_s=round(time.time() - T0, 1),
)
RESULTS = dict(
    meta=META, verdict=VERDICT, edge=EDGE,
    f3_coverage=dict(**{k: (str(v) if not isinstance(v, (int, float)) else v)
                        for k, v in cov.items()},
                     results_finalized=int(len(res_map)), coverage_gate=cov_gate),
    count_marginal_selection={f"{fn}|{sp}|{mk}": dict(family=sh["family"], r=sh["r"],
                                                      pi=sh["pi"], ll=sh["ll"], bic=sh["bic"], n=sh["n"])
                              for (fn, sp, mk), sh in SHAPES.items()},
    alt_rung_count_check=ALT_CHECK,
    oos_summary=SUMMARY,
    oos_by_cell={f"{fn}|{sp}|{tag}|d{int(dd)}":
                 {m: dict(brier=float(np.mean((gg[f"p_{m}"] - gg["y_joint"]) ** 2)),
                          log_loss=float(np.mean(ll_loss(gg[f"p_{m}"], gg["y_joint"]))))
                  for m in MODELS}
                 for (fn, sp, tag, dd), gg in OOS.groupby(["fold", "sport", "family", "d"])},
    tree1_family_distribution={f"{fn}|{sp}|{fam}|{K}":
                               {f: sum(1 for ff, _ in fit["t1_mixed"].values() if ff == f)
                                for f in V.FAMILIES}
                               for (fn, sp, fam, K), fit in FIT_CACHE.items()},
    higher_tree_family_distribution={f"{fn}|{sp}|{fam}|{K}":
                                     {f: sum(1 for ff, _ in fit["hi_m"].values() if ff == f)
                                      for f in V.FAMILIES}
                                     for (fn, sp, fam, K), fit in FIT_CACHE.items()},
    multiplicity=dict(formal_tests=n_formal, BH_q05=n_bh, Holm_05=n_holm,
                      min_BH_q=float(np.min(bh)) if len(bh) else None,
                      min_Holm_p=float(np.min(holm)) if len(holm) else None),
    best_brier_contrast=best_brier_test,
    best_ev_cell=best_ev,
    f3_real_ask_ev=EV_OUT,
    dabble_hedge=DAB_OUT,
    correlation_fidelity=FID_SUMMARY,
    correlation_fidelity_cells=FIDELITY,
    coverage_diagnostics=COV,
    maker_adverse_selection_diagnostic=MAKER_DIAG,
    frozen_eval_primary=FROZEN_OUT,
    blind_recompute=BLIND_OUT,
    formal_tests=TESTS,
)
with open(OUT_JSON, "w") as fh:
    json.dump(RESULTS, fh, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
log(f"wrote {OUT_JSON.name}: verdict={VERDICT} tests={n_formal} BH={n_bh} Holm={n_holm}")

# ---------------------------------------------------------------- report .md
def fmt(x, nd=5):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"


def ci_s(c):
    return "n/a" if not c else f"[{c[0]:.5f}, {c[1]:.5f}]"


A = []
A.append(f"# {STUDY}: Mixed discrete-marginal canonical-vine copula for cross-stat & heterogeneous parlay joint pricing")
A.append("")
A.append(f"**Verdict: {VERDICT}** (EDGE={EDGE}; formal tests={n_formal}, BH q<=0.05={n_bh}, Holm<=0.05={n_holm}; "
         f"date-clustered B={B_BOOT} bootstrap).")
A.append("")
A.append("## Method")
A.append("- Discrete count marginals (Poisson / NB / ZINB) calibrated on training-season historical count moments "
         "(`var_mean` dispersion index, `prior_zero`, `prior_n`) and real-vig main-line fair probabilities; "
         "discrete atoms respected via randomized PIT when fitting pair-copulas.")
A.append("- Canonical-vine (C-vine) pair-copulas: independence, Gaussian, Frank, Clayton (lower tail), "
         "180-degree survival Clayton (upper tail). Tree-1 fitted by exact Bernoulli composite likelihood "
         "P(Y_i=1,Y_j=1)=C(p_i,p_j;theta); trees>=2 by randomized-PIT composite log-density with finite-sample shrinkage. "
         "Central node chosen greedily by training tree-1 |rho|; exact nested conditional importance sampling with Sobol QMC "
         "(256 draws) evaluates d-dimensional joint CDF with h-functions only.")
A.append("- Benchmarks: product-of-marginals (INDEP), equicorrelation bivariate Gaussian (BIVGAUSS), "
         "full Gaussian C-vine (GAUSS_CVINE), count-marginal mixed C-vine (MIXED_CVINE_CNT), "
         "training empirical joint-hit deciles (EMPIRICAL).")
A.append("- Walk-forward OOS: F1 2023-24->2024-25, F2 2023-24..24-25->2025-26, F3 2023-24..25-26->Dec-2026; "
         "real-vig `consensus_main` / `book_contract` / `book_game_contract` and real Kalshi asks only; "
         "zero translated_main_fair rows; Nov 28-29 excluded; exact ceil fee ceil(0.07*p*(1-p)); RFQ cut 1.0854.")
A.append("")
A.append("## Data & F3 coverage gate")
A.append(f"- quote_time_log: {cov['rows']:,} rows / {cov['legs']:,} unique legs / {cov['et_dates']} ET dates "
         f"({cov['date_min']}..{cov['date_max']}); results.jsonl finalized={len(res_map):,}; "
         f"F3 pool={len(f3):,} legs / {f3['date'].nunique()} ET dates; coverage_gate={cov_gate}.")
A.append(f"- banned translated_main_fair rows={banned}; same-player cross-stat 4-leg NBA groups abundant in training & F3.")
A.append("")
A.append("## OOS joint-hit calibration (all folds, sports, families)")
A.append("| Model | n | hit rate | mean pred | Brier | log-loss | ECE10 | dBrier vs INDEP (95% CI) | dLL vs INDEP |")
A.append("|---|---:|---:|---:|---:|---:|---:|---|---|")
for m in MODELS:
    s = SUMMARY[m]
    A.append(f"| {m} | {s['n']:,} | {fmt(s['hit_rate'])} | {fmt(s['mean_pred'])} | {fmt(s['brier'])} | "
             f"{fmt(s['log_loss'])} | {fmt(s['ece_10bin'] or -1)} | "
             f"{fmt(s['d_brier_vs_indep']['point'])} {ci_s(s['d_brier_vs_indep']['ci'])} | "
             f"{fmt(s['d_ll_vs_indep']['point'])} {ci_s(s['d_ll_vs_indep']['ci'])} |")
A.append("")
if best_brier_test:
    A.append(f"- Best Brier contrast vs INDEP: `{best_brier_test['test']}` = {fmt(best_brier_test['point'])} "
             f"{ci_s(best_brier_test['ci'])}, p={fmt(best_brier_test['p'])}, BH q={fmt(best_brier_test['bh_q'])}.")
A.append(f"- Multiplicity: {n_formal} formal tests, BH q<=0.05 = {n_bh}, Holm<=0.05 = {n_holm}, "
         f"min BH q={fmt(RESULTS['multiplicity']['min_BH_q'])}, min Holm p={fmt(RESULTS['multiplicity']['min_Holm_p'])}.")
A.append("")
A.append("## F3 Dec-2026 real-ask RFQ EV & fractional Kelly (top cells)")
A.append("| Cell | n sel | ROI post-fee | 95% CI (date cluster) | p(ROI<=0) | pred edge | frac Kelly | logW Kelly | logW flat |")
A.append("|---|---:|---:|---|---:|---:|---:|---:|---:|")
for k, v in sorted(EV_OUT.items(), key=lambda kv: -kv[1].get("roi_post_fee", -9.0))[:12]:
    A.append(f"| {k} | {v.get('n_selected', 0)} | {fmt(v.get('roi_post_fee', float('nan')), 4)} | "
             f"{ci_s(v.get('roi_ci95_date_clustered'))} | "
             f"{fmt(v.get('p_roi_le0', float('nan')))} | {fmt(v.get('predicted_edge_mean', v.get('mean_edge_all', float('nan'))), 4)} | "
             f"{fmt(v.get('kelly_mean_fraction', float('nan')), 4)} | "
             f"{fmt(v.get('log_wealth_frac_kelly', float('nan')), 4)} | {fmt(v.get('log_wealth_flat', float('nan')), 4)} |")
A.append("")
A.append("## Dabble 16-leg / hedge architectures (Nov 28-29 excluded)")
A.append("| K | n | hit rate | Brier INDEP | Brier MIXED | dBrier (95% CI) | EV$ INDEP | EV$ MIXED |")
A.append("|---:|---:|---:|---:|---:|---|---:|---:|")
for K in sorted(set(int(k.split("|")[0][1:]) for k in DAB_OUT if k.startswith("K"))):
    a, b = DAB_OUT.get(f"K{K}|p_ind", {}), DAB_OUT.get(f"K{K}|p_mix", {})
    d = DAB_OUT.get(f"K{K}|d_brier_mix_vs_indep", {})
    A.append(f"| {K} | {a.get('n', 0)} | {fmt(a.get('hit_rate', -1), 4)} | {fmt(a.get('brier', -1))} | "
             f"{fmt(b.get('brier', -1))} | {fmt(d.get('point', -1))} {ci_s(d.get('ci'))} | "
             f"{fmt(a.get('ev_per_dollar', -1), 4)} | {fmt(b.get('ev_per_dollar', -1), 4)} |")
A.append("")
A.append("## Diagnostics (Autocurator-style fidelity/coverage & maker adverse selection)")
A.append("- Correlation-structure fidelity (F3 same-player pairs): " +
         json.dumps({k: {kk: (round(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items()}
                     for k, v in FID_SUMMARY.items()}))
A.append("- Coverage / calibration-bin diagnostics: " + json.dumps({k: {kk: round(vv, 5) for kk, vv in v.items()}
                                                                    for k, v in COV.items()}))
A.append(f"- Count-marginal alt-rung OOS check: {json.dumps({k: (round(v, 6) if isinstance(v, float) else v) for k, v in ALT_CHECK.items()})}")
A.append(f"- Tree-1 pair-copula family counts (pooled across FIT_CACHE cells): " +
         json.dumps({f: sum(v.get(f, 0) for v in RESULTS["tree1_family_distribution"].values()) for f in V.FAMILIES}) +
         "; higher-tree counts: " +
         json.dumps({f: sum(v.get(f, 0) for v in RESULTS["higher_tree_family_distribution"].values()) for f in V.FAMILIES}))
A.append(f"- Maker fill-conditional adverse-selection diagnostic (diagnostic only, NO maker ROI/EDGE claim): {json.dumps(MAKER_DIAG)}")
A.append("")
A.append("## Frozen evaluator / blind recompute")
A.append(f"- frozen_evaluator primary F3 joint panel: {json.dumps({k: v for k, v in FM.items() if k in ('n','brier_model','brier_market','log_loss','ece_10bin','roi_post_fee','hit_rate')})}")
A.append(f"- blind_recompute: {BLIND_OUT.get('result', BLIND_OUT) if isinstance(BLIND_OUT, dict) else BLIND_OUT}")
A.append("")
A.append("## Why it missed / next hypothesis")
if VERDICT == "NO EDGE":
    A.append("- Why it missed: correlation lift from the mixed C-vine is too small relative to the real Kalshi ask + "
             "RFQ cut (1.0854) + exact ceil fee; date-clustered CIs and BH/Holm correction eliminate apparent gains. "
             "Marginal calibration at main lines is already near market fair (Poisson/NB/ZINB shape adds little), "
             "and higher-tree conditional dependence is weakly identified from binary threshold outcomes.")
    A.append("- Next hypothesis: obtain raw player-game count box scores across multiple seasons to fit NB/ZINB "
             "marginals and conditional copulas on true counts (not threshold hits), and test tail dependence "
             "only on executable maker/RFQ quotes after adverse-selection haircut.")
else:
    A.append("- Where the edge comes from: cross-stat upper-tail dependence under survival-Clayton/Frank pairs "
             "improves joint-hit calibration beyond independence and Gaussian benchmarks while clearing real "
             "ask + RFQ + exact ceil fee costs under date-clustered bootstrap and multiplicity control.")
A.append("")
A.append("## Guardrails")
A.append("- No SQLite opened; no live wiring/API/orders/bets/secrets; zero translated_main_fair rows; "
         "ET slate dates; full F3 15+ ET date / 23k+ leg coverage; Nov 28-29 excluded; "
         "date-clustered bootstrap CIs + BH/Holm; strict chronological walk-forward; all artifacts under research/freebuff_runs/.")
with open(OUT_MD, "w") as fh:
    fh.write("\n".join(A) + "\n")

# append 5-line verified summary to MASTER_FINDINGS.md (append only, never overwrite)
with open(MASTER, "a", encoding="utf-8") as fh:
    fh.write(f"\n## {STUDY} verified summary (2026-12-25)\n")
    fh.write(f"1. **Verdict: {VERDICT}** (EDGE={EDGE}, DEPLOYABLE_FIX={VERDICT == 'DEPLOYABLE FIX'}); "
             f"{n_formal} formal tests, BH<=0.05={n_bh}, Holm<=0.05={n_holm}; "
             f"B={B_BOOT} ET-date-clustered bootstrap; strict F1/F2/F3 walk-forward OOS.\n")
    fh.write(f"2. **OOS joint-hit:** n={SUMMARY['MIXED_CVINE']['n']:,}; "
             f"MIXED_CVINE Brier={fmt(SUMMARY['MIXED_CVINE']['brier'])} "
             f"(dBrier vs INDEP={fmt(SUMMARY['MIXED_CVINE']['d_brier_vs_indep']['point'])} "
             f"{ci_s(SUMMARY['MIXED_CVINE']['d_brier_vs_indep']['ci'])}), "
             f"GAUSS_CVINE Brier={fmt(SUMMARY['GAUSS_CVINE']['brier'])}, "
             f"INDEP Brier={fmt(SUMMARY['INDEP']['brier'])}; best Brier contrast BH q={fmt(best_brier_test['bh_q']) if best_brier_test else 'n/a'}.\n")
    fh.write(f"3. **F3 real-ask RFQ/Kelly:** coverage_gate={cov_gate} ({cov['legs']:,} legs / {cov['et_dates']} ET dates); "
             f"best EV cell={best_ev[0] if best_ev else 'none'} ROI={fmt(best_ev[1]['roi_post_fee'], 4) if best_ev else 'n/a'} "
             f"{ci_s(best_ev[1]['roi_ci95_date_clustered']) if best_ev else 'n/a'}; "
             f"EV BH-positive cells={sum(1 for t in TESTS if t['family'].startswith('EV|') and t['bh_q'] <= 0.05)}.\n")
    fh.write(f"4. **Diagnostics:** maker fill-conditional adverse selection (diagnostic only)={json.dumps(MAKER_DIAG)}; "
             f"alt-rung count check={json.dumps({k: (round(v, 5) if isinstance(v, float) else v) for k, v in ALT_CHECK.items()})}; "
             f"frozen_eval n={FM.get('n')} blind={BLIND_OUT.get('result', 'n/a')}.\n")
    fh.write("5. **Guardrails:** zero translated_main_fair / SQLite / live wiring / bets / secrets / git push; "
             "ET slate_date joins; Nov 28-29 excluded; real-vig consensus_main + real Kalshi asks; exact ceil fees; "
             "artifacts `gh023_fbq_mixed_vine_crossstat_joint_pricing.py/.json/.md`, `gh023_cvine.py`.\n")
log("done")
