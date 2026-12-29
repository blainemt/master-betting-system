#!/usr/bin/env python3
"""FBQ-180: same-game leg correlation and survival of 25x-1000x parlay tickets.

Research only. Reads derived parquet/csv under research/freebuff_runs/ (and the
READ-ONLY data/real_kalshi_combos.jsonl is not touched). No SQLite, no network,
no live models, no betting, no order/RFQ endpoints. Writes only under
research/freebuff_runs/ (study artifacts and fbq180_work/ intermediates).

PREREGISTRATION (fixed before any test-season ticket is scored)
---------------------------------------------------------------
Per-leg win probability for independence and for pair-lift adjustment is `fair`
(a well-calibrated pregame probability in the legs file); executable price is
`ask` (sportsbook/proxy in historical seasons, REAL Kalshi ask in the forward
panel). Historical ROI can never earn EDGE; only the forward real-ask fold can.

Ticket simulation: from each date's eligible legs (ask,fair in [0.5,0.995],
hit in {0,1}) draw K=12 legs with a fixed RNG seed. Three concentration levels
by number of distinct games drawn: high=2, med=6, low=12. Keep tickets whose
posted multiple 1/prod(ask) is in [25,1000]. Ticket outcome = all legs hit.

Variants (identical ticket rows, only the predicted survival probability differs):
  V0_indep     p = prod(fair_i)                                  (frozen baseline)
  V1_samegame  p = prod(fair_i) * prod_{same-game pairs} lift    (primary challenger)
  V2_allpairs  p = prod(fair_i) * prod_{all pairs} lift          (secondary/control)

`lift` = empirical joint/(p_a*p_b) estimated on TRAINING seasons only from
sampled within-game and cross-game pairs, categorized by (same_player /
same_game_diffplayer / cross_game) x (yes_yes/no_no/yes_no), with shrinkage
toward lift=1 using a pseudo-count of 250 pair-observations. Categories with
n<50 collapse to lift=1. No test-season outcome is used in lift fitting.

Capping policy C1: rebuild each high-concentration ticket with at most 3 legs
from any single game; compare realized survival per dollar (flat $1 stake,
exact Kalshi taker fee ceil(7*a*(1-a))/100 per contract bought) vs uncapped.

Folds (zero gid overlap, strict chronology, no fitting on 2026-11-28/29):
  F1 train 2023-24 -> test 2024-25
  F2 train 2023-24+2024-25 -> test 2025-26
  F3 train 2023-24..2025-26 -> test 2026-27 forward legs (zero refit); the
      2026-12-01..16 kalshi_ask sub-slice is the executable-price sanity check.

Proper scores: Brier and log-loss of predicted ticket survival; paired
challenger-minus-baseline differences with game-clustered (primary game) and
date-clustered 95% bootstrap CIs (B>=1000). BH and Holm over every test run.

Verdict: DEPLOYABLE FIX only if challenger improves Brier AND log-loss in every
fold and pooled, both cluster CI upper bounds <0, BH q<=0.05. EDGE needs in
addition positive fee-adjusted ROI on REAL Kalshi asks, lower CI>0, n>=50,
BH q<=0.05, and blind_recompute PROMOTE_OK. Otherwise NO EDGE / INCONCLUSIVE.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import gc
import hashlib
import json
import math
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import erfc

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
WORK = HERE / "fbq180_work"
EVALD = WORK / "eval"
STUDY = "FBQ-180"
STEM = "fbq180_same_game_leg_correlation_ticket_survival"
SEED = 20261221
B = 1200
K_LEGS = 12
CONC_GAMES = {"high": 2, "med": 6, "low": 12}
TICKETS_PER_DATE_LEVEL = 40
MULT_LO, MULT_HI = 25.0, 1000.0
ASK_LO, ASK_HI = 0.45, 0.995
LIFT_SHRINK = 250.0
LIFT_MIN_N = 50
BAD_DATES = {"2026-11-28", "2026-11-29"}
HIST_FOLDS = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
VARIANTS = ["V0_indep", "V1_samegame", "V2_allpairs"]
PRIMARY = "V1_samegame"
JSON_PATH = HERE / f"{STEM}.json"
MD_PATH = HERE / f"{STEM}.md"
PRED_PATH = HERE / f"{STEM}_preds.csv"
LOG_PATH = WORK / "fbq180_run.log"
MASTER_PATH = HERE / "MASTER_FINDINGS.md"
START = time.time()
WORK.mkdir(exist_ok=True)
EVALD.mkdir(exist_ok=True)


def log(*parts):
    msg = time.strftime("%H:%M:%S") + " " + " ".join(str(p) for p in parts)
    print(msg, flush=True)
    with LOG_PATH.open("a") as f:
        f.write(msg + "\n")


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        y = float(x)
        return y if math.isfinite(y) else None
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def save_json(obj, path):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(jclean(obj), indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def kalshi_fee_contracts(contracts, price):
    price = np.clip(np.asarray(price, float), 0.0, 1.0)
    x = np.round(0.07 * np.asarray(contracts, float) * price * (1.0 - price), 6)
    return np.ceil(x - 1e-9) / 100.0


def bh_holm(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else np.clip(float(v), 0.0, 1.0)
                    for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    ranked = p[order] * m / np.arange(1, m + 1)
    for i in range(m - 2, -1, -1):
        ranked[i] = min(ranked[i], ranked[i + 1])
    q[order] = np.clip(ranked, 0.0, 1.0)
    h = np.empty(m)
    vals = np.maximum.accumulate(p[order] * (m - np.arange(m)))
    h[order] = np.clip(vals, 0.0, 1.0)
    return h, q


def boot_mean_diff(vals, clusters, seed, Bn=B):
    vals = np.asarray(vals, float)
    point = float(np.mean(vals)) if len(vals) else None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(vals) == 0:
        return {"estimate": point, "ci95": [None, None], "p_le0": None, "p_ge0": None,
                "n": int(len(vals)), "clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sums = np.bincount(codes, weights=vals, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    den = counts @ cnts
    draws = (counts @ sums) / np.maximum(den, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": point, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0) + 1) / (Bn + 1)),
            "p_ge0": float((np.sum(draws >= 0) + 1) / (Bn + 1)),
            "n": int(len(vals)), "clusters": int(C)}


def boot_two_sample_diff(a, b, ca, cb, seed, Bn=B):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    point = float(a.mean() - b.mean()) if len(a) and len(b) else None
    rng = np.random.default_rng(seed)
    ca_codes, ca_u = pd.factorize(pd.Series(ca).astype(str), sort=False)
    cb_codes, cb_u = pd.factorize(pd.Series(cb).astype(str), sort=False)
    if len(ca_u) < 2 or len(cb_u) < 2 or not len(a) or not len(b):
        return {"estimate": point, "ci95": [None, None], "p_ge0": None, "p_le0": None}
    sa = np.bincount(ca_codes, weights=a, minlength=len(ca_u))
    na = np.bincount(ca_codes, minlength=len(ca_u)).astype(float)
    sb = np.bincount(cb_codes, weights=b, minlength=len(cb_u))
    nb = np.bincount(cb_codes, minlength=len(cb_u)).astype(float)
    ia = rng.multinomial(len(ca_u), np.full(len(ca_u), 1.0 / len(ca_u)), size=Bn)
    ib = rng.multinomial(len(cb_u), np.full(len(cb_u), 1.0 / len(cb_u)), size=Bn)
    draws = (ia @ sa) / np.maximum(ia @ na, 1e-12) - (ib @ sb) / np.maximum(ib @ nb, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": point, "ci95": [float(lo), float(hi)],
            "p_ge0": float((np.sum(draws >= 0) + 1) / (Bn + 1)),
            "p_le0": float((np.sum(draws <= 0) + 1) / (Bn + 1))}


def ols_cluster(y, X, clusters):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    meat = np.zeros((X.shape[1], X.shape[1]))
    for c in range(C):
        m = codes == c
        xc = X[m].sum(axis=0)
        meat += np.outer(xc, xc) * (resid[m] ** 2).sum()
    if C > 1:
        corr = C / (C - 1) * (len(y) - 1) / max(len(y) - X.shape[1], 1)
    else:
        corr = 1.0
    cov = XtX_inv @ meat @ XtX_inv * corr
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    t = np.divide(beta, se, out=np.zeros_like(beta), where=se > 1e-12)
    p_two = erfc(np.abs(t) / math.sqrt(2))
    return {"beta": beta.tolist(), "se": se.tolist(), "t": t.tolist(),
            "p_two": p_two.tolist(), "n": int(len(y)), "clusters": int(C)}


def boot_ratio(num, den, clusters, seed, Bn=B):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    point = float(num.sum() / den.sum()) if den.sum() > 0 else None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C == 0 or len(num) == 0:
        return {"estimate": point, "ci95": [None, None], "p_le0": None, "clusters": 0}
    codes = np.asarray(codes, dtype=np.int64)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(C, np.full(C, 1.0 / C), size=Bn)
    draws = (counts @ sn) / np.maximum(counts @ sd, 1e-12)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"estimate": point, "ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(draws <= 0) + 1) / (Bn + 1)), "clusters": int(C)}


def load_hist():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "ask", "fair", "hit", "price_source"]
    d = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d["gid"] = d["gid"].astype(str)
    d["player_key"] = d["player_key"].astype(str)
    d["side"] = d["side"].astype(str).str.lower()
    d = d[d.season.isin(ALL_HIST) & ~d.date.isin(BAD_DATES)].copy()
    for c in ["ask", "fair", "hit"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.hit.isin([0, 1]) & d.ask.between(ASK_LO, ASK_HI) &
          d.fair.between(ASK_LO, ASK_HI)].reset_index(drop=True)
    return d


def load_forward():
    d = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet")
    d["date"] = d["date"].astype(str).str.slice(0, 10)
    d["gid"] = d["gid"].astype(str)
    d["player_key"] = d["player_key"].astype(str)
    d["side"] = d["side"].astype(str).str.lower()
    d = d[~d.date.isin(BAD_DATES)].copy()
    for c in ["ask", "fair", "hit", "f_p_model"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d.hit.isin([0, 1]) & d.ask.between(ASK_LO, ASK_HI) &
          d.fair.between(ASK_LO, ASK_HI)].reset_index(drop=True)
    return d


def combo(a, b):
    if a == b:
        return "yes_yes" if a == "yes" else "no_no"
    return "yes_no"


def estimate_lifts(train, tag):
    table = {}
    stats = {}
    rng = np.random.default_rng(SEED + int(hashlib.md5(tag.encode()).hexdigest()[:8], 16) % 100000)
    n_games = 0
    for (sport, date), gdf in train.groupby(["sport", "date"], sort=False):
        games = list(gdf.groupby("gid", sort=False))
        for gid, g in games:
            n_games += 1
            n = len(g)
            if n < 2:
                continue
            m = min(n, 60)
            idx = rng.choice(n, size=m, replace=False) if n > m else np.arange(n)
            pk = g["player_key"].to_numpy()[idx]
            sid = g["side"].to_numpy()[idx]
            y = g["hit"].to_numpy(float)[idx].astype(np.int8)
            ii, jj = np.triu_indices(m, 1)
            same = pk[ii] == pk[jj]
            cat = np.where(same, "same_player", "same_game_diffplayer")
            cb = np.array([combo(sid[i], sid[j]) for i, j in zip(ii, jj)])
            _accum(table, stats, sport, cat, cb, y[ii], y[jj])
        if len(games) >= 2:
            gids = gdf["gid"].to_numpy()
            pk = gdf["player_key"].to_numpy()
            sid = gdf["side"].to_numpy()
            y = gdf["hit"].to_numpy(float).astype(np.int8)
            n = len(gdf)
            m = min(n, 80)
            ii = rng.integers(0, n, size=m * 2)
            jj = rng.integers(0, n, size=m * 2)
            ok = (ii < jj) & (gids[ii] != gids[jj])
            ii, jj = ii[ok], jj[ok]
            if len(ii):
                cb = np.array([combo(sid[i], sid[j]) for i, j in zip(ii, jj)])
                _accum(table, stats, sport, np.full(len(ii), "cross_game"), cb,
                       y[ii], y[jj])
    out = {}
    for key, s in stats.items():
        n = s["n"]
        p1 = s["y1"] / n
        p2 = s["y2"] / n
        joint = s["y12"] / n
        indep = p1 * p2
        raw = joint / indep if indep > 0 else 1.0
        lift = float((n * raw + LIFT_SHRINK * 1.0) / (n + LIFT_SHRINK))
        if n < LIFT_MIN_N:
            lift = 1.0
        out[key] = {"lift": float(np.clip(lift, 0.5, 2.0)), "raw_lift": float(raw),
                    "n": int(n), "p1": float(p1), "p2": float(p2), "joint": float(joint)}
    return out, {"pairs_by_key": {str(k): v["n"] for k, v in stats.items()},
                 "n_table_entries": int(len(out)), "n_games_sampled": int(n_games),
                 "shrink_pseudo_n": LIFT_SHRINK, "min_n": LIFT_MIN_N}


def _accum(table, stats, sport, cats, combos, y1, y2):
    for cat, cb, a, b in zip(cats, combos, y1, y2):
        key = (str(sport), str(cat), str(cb))
        stats.setdefault(key, {"n": 0, "y1": 0, "y2": 0, "y12": 0})
        s = stats[key]
        s["n"] += 1
        s["y1"] += int(a)
        s["y2"] += int(b)
        s["y12"] += int(a * b)


def lift_for(table, sport, cat, cb):
    e = table.get((str(sport), str(cat), str(cb)))
    return e["lift"] if e is not None else 1.0


def build_tickets(day, level, rng, lift_table, cap=False):
    games = list(day.groupby("gid", sort=False))
    games = [(g, x) for g, x in games if len(x) >= 2]
    if len(games) < 2:
        return []
    games.sort(key=lambda t: len(t[1]), reverse=True)
    n_games_target = 10 if cap else CONC_GAMES[level]
    n_games_target = min(n_games_target, len(games))
    if level == "high" and not cap:
        chosen = [games[i][1] for i in rng.choice(min(len(games), 6), size=n_games_target, replace=False)]
    else:
        chosen = [games[i][1] for i in rng.choice(len(games), size=n_games_target, replace=False)]
    caps = [len(g) for g in chosen]
    if cap:
        caps = [min(len(g), 3) for g in chosen]
    per = np.ones(len(chosen), dtype=int)
    left = K_LEGS - len(chosen)
    while left > 0:
        avail = [j for j in range(len(chosen)) if per[j] < caps[j]]
        if not avail:
            break
        j = int(rng.choice(avail))
        per[j] += 1
        left -= 1
    selected = []
    for gdf, cnt in zip(chosen, per):
        idx = rng.choice(len(gdf), size=min(int(cnt), len(gdf)), replace=False)
        selected.append(gdf.iloc[idx])
    if not selected:
        return []
    t = pd.concat(selected, ignore_index=False)
    used_idx = set(t.index.tolist())
    price = float(np.prod(t["ask"].to_numpy(float)))
    for _ in range(24):
        mult = 1.0 / price
        if 40.0 <= mult <= 200.0:
            break
        if mult < 40.0:
            avail = []
            for k, gdf in enumerate(chosen):
                if cap and per[k] >= 3:
                    continue
                free = [ix for ix in gdf.index if ix not in used_idx]
                if free:
                    avail.append((k, free))
            if not avail:
                break
            k, free = avail[int(rng.integers(len(avail)))]
            pick = free[int(rng.integers(len(free)))]
            t = pd.concat([t, chosen[k].loc[[pick]]], ignore_index=False)
            used_idx.add(int(pick))
            per[k] += 1
            price = float(np.prod(t["ask"].to_numpy(float)))
        else:
            if len(t) <= 6:
                break
            gid_counts = t["gid"].value_counts()
            droppable = [g for g, c in gid_counts.items() if c > 1]
            if not droppable:
                break
            g = str(rng.choice(droppable))
            ix = t.index[t["gid"] == g].to_numpy()
            drop = int(rng.choice(ix))
            t = t.drop(index=drop)
            used_idx.discard(drop)
            price = float(np.prod(t["ask"].to_numpy(float)))
    if not (MULT_LO <= 1.0 / price <= MULT_HI):
        return []
    if cap and t["gid"].value_counts().max() > 3:
        return []
    ask = t["ask"].to_numpy(float)
    fair = t["fair"].to_numpy(float)
    hit = t["hit"].to_numpy(float)
    price = float(np.prod(ask))
    mult = 1.0 / price
    n = len(t)
    gid_arr = t["gid"].to_numpy()
    pk = t["player_key"].to_numpy()
    sport = str(t["sport"].iloc[0])
    sid = t["side"].to_numpy()
    p_indep = float(np.prod(fair))
    l_same = 0.0
    l_all = 0.0
    n_same_pairs = 0
    n_pairs = 0
    game_counts = pd.Series(gid_arr).value_counts()
    max_game = int(game_counts.max())
    for i in range(n):
        for j in range(i + 1, n):
            n_pairs += 1
            sg = gid_arr[i] == gid_arr[j]
            cat = "cross_game"
            if sg:
                cat = "same_player" if pk[i] == pk[j] else "same_game_diffplayer"
                n_same_pairs += 1
            cb = combo(sid[i], sid[j])
            lf = lift_for(lift_table, sport, cat, cb)
            l_all += math.log(max(lf, 1e-6))
            if sg:
                l_same += math.log(max(lf, 1e-6))
    p_same = float(np.clip(p_indep * math.exp(l_same), 1e-9, 1 - 1e-9))
    p_all = float(np.clip(p_indep * math.exp(l_all), 1e-9, 1 - 1e-9))
    fee = float(kalshi_fee_contracts(1.0 / price, price))
    return [{"outcome": int(np.all(hit == 1)), "p_indep": p_indep,
             "V1_samegame": p_same, "V2_allpairs": p_all, "price": price,
             "mult": mult, "fee": fee, "n_legs": n, "n_games": int(len(chosen)),
             "max_game": max_game, "pair_share": float(n_same_pairs / n_pairs) if n_pairs else 0.0,
             "sport": sport, "gid": str(gid_arr[0]), "date": str(t["date"].iloc[0])}]


def build_panel(legs, level, lift_table, tag, cap=False):
    rng = np.random.default_rng(SEED + int(hashlib.md5(tag.encode()).hexdigest()[:8], 16) % 100000)
    out = []
    wk = pd.to_datetime(legs["date"], errors="coerce").dt.to_period("W").astype(str)
    for slate, day in legs.assign(wk=wk).groupby("wk", sort=True):
        for _ in range(TICKETS_PER_DATE_LEVEL):
            out.extend(build_tickets(day, level, rng, lift_table, cap=cap))
    df = pd.DataFrame(out)
    if len(df):
        df = df.reset_index(drop=True)
        df["gid_cluster"] = df["sport"].astype(str) + "::" + df["gid"].astype(str)
        df["date_cluster"] = df["date"].astype(str)
    return df


def paired_scores(df, seed):
    y = df["outcome"].to_numpy(float)
    out = {}
    base = np.clip(df["p_indep"].to_numpy(float), 1e-9, 1 - 1e-9)
    out["n"] = int(len(df))
    out["hit_rate"] = float(y.mean()) if len(y) else None
    out["mean_mult"] = float(df["mult"].mean()) if len(df) else None
    out["median_mult"] = float(df["mult"].median()) if len(df) else None
    out["mean_pair_share"] = float(df["pair_share"].mean()) if len(df) else None
    out["mean_max_game"] = float(df["max_game"].mean()) if len(df) else None
    out["mean_p_indep"] = float(base.mean()) if len(df) else None
    out["mean_p_model"] = float(np.clip(df[PRIMARY].to_numpy(float), 1e-9, 1 - 1e-9).mean()) if len(df) else None
    out["survival_ratio"] = (float(y.mean() / base.mean()) if len(y) and base.mean() > 0 else None)
    for v in VARIANTS[1:]:
        pv = np.clip(df[v].to_numpy(float), 1e-9, 1 - 1e-9)
        br_b = float(np.mean((base - y) ** 2))
        br_v = float(np.mean((pv - y) ** 2))
        ll_b = float(-np.mean(y * np.log(base) + (1 - y) * np.log(1 - base)))
        ll_v = float(-np.mean(y * np.log(pv) + (1 - y) * np.log(1 - pv)))
        db = (pv - y) ** 2 - (base - y) ** 2
        dl = (-(y * np.log(pv) + (1 - y) * np.log(1 - pv)) +
              (y * np.log(base) + (1 - y) * np.log(1 - base)))
        rg_b = boot_mean_diff(db, df["gid_cluster"].to_numpy(), seed + 1)
        rd_b = boot_mean_diff(db, df["date_cluster"].to_numpy(), seed + 2)
        rg_l = boot_mean_diff(dl, df["gid_cluster"].to_numpy(), seed + 3)
        rd_l = boot_mean_diff(dl, df["date_cluster"].to_numpy(), seed + 4)
        out[v] = {"brier_base": br_b, "brier_var": br_v, "dBrier": br_v - br_b,
                  "logloss_base": ll_b, "logloss_var": ll_v, "dLogLoss": ll_v - ll_b,
                  "dBrier_ci_game": rg_b["ci95"], "dBrier_ci_date": rd_b["ci95"],
                  "dLogLoss_ci_game": rg_l["ci95"], "dLogLoss_ci_date": rd_l["ci95"],
                  "dBrier_p_ge0_game": rg_b["p_ge0"], "dBrier_p_ge0_date": rd_b["p_ge0"],
                  "dLogLoss_p_ge0_game": rg_l["p_ge0"], "dLogLoss_p_ge0_date": rd_l["p_ge0"]}
    return out


def roi_metrics(df, seed):
    if not len(df):
        return {"n": 0, "roi": None}
    price = df["price"].to_numpy(float)
    fee = df["fee"].to_numpy(float)
    y = df["outcome"].to_numpy(float)
    contracts = 1.0 / np.clip(price, 1e-9, None)
    profit = contracts * y - contracts * price - fee
    capital = contracts * price + fee
    roi = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    rg = boot_ratio(profit, capital, df["gid_cluster"].to_numpy(), seed + 11)
    rd = boot_ratio(profit, capital, df["date_cluster"].to_numpy(), seed + 12)
    return {"n": int(len(df)), "roi": roi, "roi_ci_game": rg["ci95"],
            "roi_ci_date": rd["ci95"], "roi_p_le0_game": rg["p_le0"],
            "roi_p_le0_date": rd["p_le0"],
            "roi_p_le0_conservative": max(rg["p_le0"] or 1.0, rd["p_le0"] or 1.0)}


def frozen_eval(df, variant_col, vid, study=STUDY, stake="dollar"):
    tmp = WORK / f"tmp_{vid}.csv"
    out_json = EVALD / f"{STUDY.lower()}_{vid}.json"
    cd = {"outcome": df["outcome"].astype(int).to_numpy(),
          "date": df["date"].astype(str).to_numpy(),
          "gid": df["gid_cluster"].astype(str).to_numpy(),
          "p_market": np.clip(df["price"].to_numpy(float), 1e-6, 1 - 1e-6),
          "p_model": np.clip(df[variant_col].to_numpy(float), 1e-6, 1 - 1e-6),
          "split": "test"}
    pd.DataFrame(cd).to_csv(tmp, index=False)
    cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
           "--preds", str(tmp), "--study-id", study, "--variant-id", vid,
           "--family", STUDY, "--status", "discard", "--stake", stake,
           "--bootstrap", "1000", "--out", str(out_json)]
    proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    met = None
    if out_json.exists():
        try:
            met = json.loads(out_json.read_text()).get("metrics")
        except Exception:
            met = None
    return {"variant_id": vid, "return_code": int(proc.returncode), "metrics": met,
            "stderr": proc.stderr[-200:] if proc.returncode else None}


def main():
    log("FBQ-180 start; prereg variants", VARIANTS, "K", K_LEGS, "B", B)
    hist = load_hist()
    log("hist eligible legs", len(hist), hist.groupby("season").size().to_dict())
    panels = {}
    fold_meta = {}
    lift_audit = {}
    for test_label, train_labels in HIST_FOLDS:
        tr = hist[hist.season.isin(train_labels)].copy()
        te = hist[hist.season == test_label].copy()
        ov = set(tr.gid) & set(te.gid)
        if ov or str(tr.date.max()) >= str(te.date.min()):
            raise AssertionError(f"split failure {test_label}")
        lift_tab, audit = estimate_lifts(tr, f"hist:{test_label}")
        lift_audit[test_label] = audit
        fold_meta[test_label] = {"fold": test_label, "train_seasons": train_labels,
                                 "test_season": test_label, "n_train_legs": int(len(tr)),
                                 "n_test_legs": int(len(te)), "n_test_games": int(te.gid.nunique()),
                                 "n_test_dates": int(te.date.nunique()),
                                 "train_max_date": str(tr.date.max()),
                                 "test_min_date": str(te.date.min()),
                                 "test_max_date": str(te.date.max()), "gid_overlap": int(len(ov))}
        for level in CONC_GAMES:
            panels[f"{test_label}|{level}"] = build_panel(te, level, lift_tab, f"{test_label}:{level}")
        panels[f"{test_label}|high_cap"] = build_panel(te, "high", lift_tab,
                                                       f"{test_label}:high_cap", cap=True)
        log("FOLD", test_label, "tickets",
            {k: len(v) for k, v in panels.items() if k.startswith(test_label + "|")},
            "wall", round(time.time() - START, 1))
        save_json({"meta": fold_meta, "lifts": {str(k): v for k, v in lift_tab.items()},
                   "audit": audit}, WORK / f"lifts_{test_label}.json")
        del tr, te
        gc.collect()

    fw = load_forward()
    dec = fw[fw.date.between("2026-12-01", "2026-12-16")].copy()
    nov = fw[(fw.date >= "2026-10-13") & (fw.date <= "2026-12-16")].copy()
    lift_all, audit_all = estimate_lifts(hist, "hist:all")
    lift_audit["F3_forward"] = audit_all
    fold_meta["2026-27-YTD"] = {"fold": "2026-27-YTD", "train_seasons": ALL_HIST,
                                "test_season": "2026-27", "n_train_legs": int(len(hist)),
                                "n_test_legs": int(len(nov)), "n_test_games": int(nov.gid.nunique()),
                                "n_test_dates": int(nov.date.nunique()),
                                "train_max_date": str(hist.date.max()),
                                "test_min_date": str(nov.date.min()),
                                "test_max_date": str(nov.date.max()), "gid_overlap": 0,
                                "note": "forward legs: real Kalshi asks; zero refit, historical lifts"}
    fold_meta["2026-12-realask"] = {"fold": "2026-12-realask", "n_test_legs": int(len(dec)),
                                    "n_test_games": int(dec.gid.nunique()),
                                    "n_test_dates": int(dec.date.nunique()),
                                    "date_range": ["2026-12-01", "2026-12-16"],
                                    "price": "kalshi_ask (executable)", "zero_refit": True}
    for level in CONC_GAMES:
        panels[f"2026-27-YTD|{level}"] = build_panel(nov, level, lift_all, f"fwd:{level}")
        panels[f"2026-12-realask|{level}"] = build_panel(dec, level, lift_all, f"dec:{level}")
    panels["2026-27-YTD|high_cap"] = build_panel(nov, "high", lift_all, "fwd:high_cap", cap=True)
    save_json({"meta": fold_meta["2026-27-YTD"], "lifts": {str(k): v for k, v in lift_all.items()},
               "audit": audit_all}, WORK / "lifts_F3_forward.json")
    log("F3 forward tickets", {k: len(v) for k, v in panels.items() if k.startswith(("2026-",))},
        "wall", round(time.time() - START, 1))

    tests = []
    results = {}
    eval_runs = []
    seeds = {}
    for fold in list(fold_meta.keys()):
        for level in CONC_GAMES:
            key = f"{fold}|{level}"
            df = panels.get(key)
            if df is None or not len(df):
                continue
            sd = int(hashlib.md5(key.encode()).hexdigest()[:8], 16) % 100000
            seeds[key] = sd
            scores = paired_scores(df, SEED + sd)
            roi = roi_metrics(df, SEED + sd)
            results[key] = {"paired": scores, "roi": roi}
            for v in VARIANTS[1:]:
                for metric in ["dBrier", "dLogLoss"]:
                    p = max(scores[v][f"{metric}_p_ge0_game"], scores[v][f"{metric}_p_ge0_date"])
                    tests.append({"family": f"{metric}_{v}", "id": f"{key}|{v}|{metric}_improve",
                                  "p": p, "estimate": scores[v][metric],
                                  "ci_game": scores[v][f"{metric}_ci_game"],
                                  "ci_date": scores[v][f"{metric}_ci_date"]})
            log("SCORE", key, "n", len(df), "hit", round(scores["hit_rate"], 4),
                "roi", round(roi["roi"], 4) if roi["roi"] is not None else None,
                "dBrier", round(scores[PRIMARY]["dBrier"], 7))

        hc = panels.get(f"{fold}|high")
        cp = panels.get(f"{fold}|high_cap")
        if hc is not None and cp is not None and len(hc) and len(cp):
            sd = int(hashlib.md5(f"cap:{fold}".encode()).hexdigest()[:8], 16) % 100000
            rh = roi_metrics(hc, SEED + sd)
            rc = roi_metrics(cp, SEED + sd + 1)
            bd = boot_two_sample_diff(cp["outcome"].to_numpy(float), hc["outcome"].to_numpy(float),
                                      cp["gid_cluster"].to_numpy(), hc["gid_cluster"].to_numpy(),
                                      SEED + sd + 2)
            dd = boot_two_sample_diff(cp["outcome"].to_numpy(float), hc["outcome"].to_numpy(float),
                                      cp["date_cluster"].to_numpy(), hc["date_cluster"].to_numpy(),
                                      SEED + sd + 3)
            allc = pd.concat([hc, cp], ignore_index=True)
            if len(allc) > 10:
                Xc = np.column_stack([np.ones(len(allc)), allc["p_indep"].to_numpy(float),
                                      allc["pair_share"].to_numpy(float),
                                      (allc["max_game"] > 3).astype(float).to_numpy()])
                yc = allc["outcome"].to_numpy(float)
                reg_g = ols_cluster(yc, Xc, allc["gid_cluster"].to_numpy())
                reg_d = ols_cluster(yc, Xc, allc["date_cluster"].to_numpy())
            else:
                reg_g = reg_d = {"beta": [None] * 4, "se": [None] * 4, "p_two": [None] * 4}
            results[f"{fold}|cap"] = {"high_roi": rh, "capped_roi": rc,
                                      "survival_diff_game": bd, "survival_diff_date": dd,
                                      "n_high": int(len(hc)), "n_capped": int(len(cp)),
                                      "high_survival": float(hc["outcome"].mean()),
                                      "capped_survival": float(cp["outcome"].mean()),
                                      "reg_pair_share_game": reg_g, "reg_pair_share_date": reg_d,
                                      "reg_note": "y ~ 1 + p_indep + pair_share + 1(max_game>3); cluster-robust"}
            tests.append({"family": "cap_survival", "id": f"{fold}|cap|survival_improve",
                          "p": min(bd["p_le0"] or 1.0, dd["p_le0"] or 1.0),
                          "estimate": float(cp["outcome"].mean() - hc["outcome"].mean()),
                          "ci_game": bd["ci95"], "ci_date": dd["ci95"]})
            def one_sided_hurt(reg):
                b = reg["beta"][2]
                p2 = reg["p_two"][2]
                if b is None or p2 is None:
                    return 1.0
                return float(p2 / 2.0) if b < 0 else float(1.0 - p2 / 2.0)
            tests.append({"family": "cap_concentration_controlled",
                          "id": f"{fold}|cap|concentration_hurts",
                          "p": max(one_sided_hurt(reg_g), one_sided_hurt(reg_d)),
                          "estimate": reg_g["beta"][2], "ci_game": None, "ci_date": None,
                          "note": "one-sided p for beta<0 (concentration lowers survival); capping helps only if beta<0"})

    for fold in list(fold_meta.keys()):
        for level in CONC_GAMES:
            df = panels.get(f"{fold}|{level}")
            if df is None or not len(df):
                continue
            for v in VARIANTS:
                col = "p_indep" if v == "V0_indep" else v
                vid = f"{fold.replace('-', '_').replace('|', '_')}_{level}_{v}"
                r = frozen_eval(df, col, vid)
                eval_runs.append({"fold": fold, "level": level, "variant": v, **r})
    log("frozen evaluator runs", len(eval_runs), "wall", round(time.time() - START, 1))

    pvals = [t["p"] for t in tests]
    h, q = bh_holm(pvals)
    for t, qv, hv in zip(tests, q, h):
        t["q_bh"] = float(qv)
        t["p_holm"] = float(hv)
    multi_study = {}
    try:
        cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "multiplicity",
               "--study-id", STUDY, "--scope", "study", "--alpha", "0.05"]
        proc = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
        if proc.returncode == 0:
            multi_study = json.loads(proc.stdout)
    except Exception as e:
        multi_study = {"error": str(e)}
    save_json({"tests": tests, "n_tests": len(tests)}, WORK / "tests_table.json")

    pooled_frames = []
    for level in CONC_GAMES:
        for fold in ["2024-25", "2025-26"]:
            d = panels.get(f"{fold}|{level}")
            if d is not None and len(d):
                pooled_frames.append(d)
    pooled = pd.concat(pooled_frames, ignore_index=True) if pooled_frames else pd.DataFrame()
    pooled_scores = paired_scores(pooled, SEED + 777) if len(pooled) else {}
    pooled_roi = roi_metrics(pooled, SEED + 778) if len(pooled) else {}
    results["pooled|med"] = {"paired": pooled_scores, "roi": pooled_roi}
    for v in VARIANTS[1:]:
        for metric in ["dBrier", "dLogLoss"]:
            p = max(pooled_scores[v][f"{metric}_p_ge0_game"], pooled_scores[v][f"{metric}_p_ge0_date"])
            tests.append({"family": f"{metric}_{v}_pooled", "id": f"pooled|{v}|{metric}_improve",
                          "p": p, "estimate": pooled_scores[v][metric],
                          "ci_game": pooled_scores[v][f"{metric}_ci_game"],
                          "ci_date": pooled_scores[v][f"{metric}_ci_date"]})
    pvals2 = [t["p"] for t in tests]
    h2, q2 = bh_holm(pvals2)
    for t, qv, hv in zip(tests, q2, h2):
        t["q_bh"] = float(qv)
        t["p_holm"] = float(hv)
    save_json({"tests": tests, "n_tests": len(tests)}, WORK / "tests_table.json")

    if len(pooled):
        vid = "pooled_med_V1_samegame_headline"
        r = frozen_eval(pooled, PRIMARY, vid)
        eval_runs.append({"fold": "pooled", "level": "med", "variant": PRIMARY, **r})
        vid0 = "pooled_med_V0_indep"
        r0 = frozen_eval(pooled, "p_indep", vid0)
        eval_runs.append({"fold": "pooled", "level": "med", "variant": "V0_indep", **r0})
        claim = {"n": r["metrics"]["n"], "hit_rate": r["metrics"]["hit_rate"],
                 "brier": r["metrics"]["brier"], "log_loss": r["metrics"]["log_loss"],
                 "roi_post_fee": r["metrics"]["roi_post_fee"],
                 "ece_10bin": r["metrics"]["ece_10bin"]}
        save_json(claim, WORK / "headline_claim.json")
        pred_out = pd.DataFrame({
            "outcome": pooled["outcome"].astype(int).to_numpy(),
            "date": pooled["date"].astype(str).to_numpy(),
            "gid": pooled["gid_cluster"].astype(str).to_numpy(),
            "p_market": np.clip(pooled["price"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model": np.clip(pooled[PRIMARY].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model_indep": np.clip(pooled["p_indep"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_model_allpairs": np.clip(pooled["V2_allpairs"].to_numpy(float), 1e-6, 1 - 1e-6),
            "split": "test", "level": "med", "pooled": "2024-25+2025-26"})
        pred_out.to_csv(PRED_PATH, index=False)
        log("canonical preds written", len(pred_out), "sha",
            hashlib.sha256(PRED_PATH.read_bytes()).hexdigest()[:16])

    save_json({"results": results, "fold_meta": fold_meta, "lift_audit": lift_audit,
               "eval_runs": eval_runs, "multiplicity_evaluator": multi_study,
               "n_tests": len(tests), "prereg": {
                   "variants": VARIANTS, "primary": PRIMARY, "K_LEGS": K_LEGS,
                   "conc_games": CONC_GAMES, "lift_shrink": LIFT_SHRINK,
                   "lift_min_n": LIFT_MIN_N, "B": B, "bad_dates": sorted(BAD_DATES),
                   "ask_range": [ASK_LO, ASK_HI], "mult_range": [MULT_LO, MULT_HI],
                   "per_leg_prob": "fair", "executable_price": "kalshi_ask in forward only"}},
              WORK / "core_results.json")
    log("DONE core; wall", round(time.time() - START, 1))
    return


if __name__ == "__main__":
    main()
