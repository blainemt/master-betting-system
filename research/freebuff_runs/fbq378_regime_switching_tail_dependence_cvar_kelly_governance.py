#!/usr/bin/env python3
"""FBQ-378: Regime-switching Clayton/Student-t lower-tail dependence &
CVaR-constrained Kelly governance on high-concentration same-game slates.

Parent: FBQ-358 (multisport residual covariance multivariate Kelly).
Hypothesis: full-slate linear Pearson correlations near zero can hide
nonlinear lower-tail co-failure on concentrated same-game slates. Replace
the linear covariance governor with a regime-switching tail-dependence
governor that activates only on high-concentration slates, plus a
CVaR-95 per-game-capped variant, and test against Independent Kelly (A)
and the FBQ-358 Ledoit-Wolf linear MV-Kelly (B) on the exact FBQ-358
multi-sport streams S1..S4.

Design notes (pre-registered here, fixed before seeing test outcomes):
- Streams S1..S4 reconstructed with the exact FBQ-358 parent builders
  (FBQ-336 build_stream1/2/3 + FBQ-320 line0.5_K3_all, identical fees,
  haircuts H and train-only lifts). Tickets cached once under
  fbq378_work/ to allow reruns without refitting parents.
- Universe: FBQ-358 used top-1 ticket per stream per date (max 4 bets,
  so a >=6 bets/gid regime can never occur). To make the concentration
  regimes non-degenerate we use top-3 tickets per stream per date
  (max 12 assets/date), same score ordering, same taker costs, same
  $1 integer-contract ledger. This is the ONLY universe deviation;
  stream construction, fees, folds and sizing formulas are FBQ-358's.
- Slate concentration per date: bets/gid counts on the universe slate;
  game-HHI from Policy-A fraction weights grouped by gid (count-share
  fallback if total fraction is 0). Low: max bets/gid <= 2 and HHI<0.25.
  Medium: max bets/gid 3-5 and HHI<0.25. High: max bets/gid >= 6 or
  HHI >= 0.25.
- Tail dependence (train only): deduped legs (FBQ-358 rule), success
  score s = sign-adjusted (actual-line) standardized per sport-market
  on train (miss = lower tail of s for both YES and NO bets). Within-gid
  leg pairs (cap 100/gid): empirical both-miss lift vs independence
  (fair-based), Clayton theta/lambda_L on rank pseudo-observations,
  Student-t (rho, nu, lambda_L) MLE, empirical chi(0.1). Haircut for
  Policy C uses the train pooled lift shrunk toward 1 (Ledoit-Wolf
  style, date-bootstrap SE) and the pooled Clayton lambda_L:
    h = clip(min(1/sqrt(lift_shrunk), 1 - 0.5*lambda_L_clayton), 0.5, 1)
  applied only on High dates, only to assets in gids with >=2 bets
  (all assets if HHI-driven with all counts==1). Low/Medium = Policy A.
- Policy D (CVaR-95, soft): Policy A fractions scaled per gid by
  min(1, 0.05 / gid_exposure) (per-game drawdown cap 5% of bankroll),
  then slate-scaled to a 0.15 total-fraction cap if exceeded. Soft
  scaling only; no leg bans.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 ->
  test 2025-26. Ovserve zero gid/date overlap (asserted). Nov 28-29
  excluded everywhere. F3 Dec-2026 forward legs zero-refit descriptive
  (NBA/NHL, |ask-fair|<=0.05 spread proxy, binary co-miss lift only;
  forward legs carry no `actual` column).
- Simulation: N=2000 paired circular date-block bootstrap paths
  (block=5, shared across policies/B0), horizon = full test-season
  active-date count, B0 in {10,100,500}, exact $1 integer contracts,
  taker fee ceil(0.07*p*(1-p)*100)/100. P(hit $10k/$100k/$1M) from
  path peak wealth within horizon.
- Inference: paired bootstrap CIs (B=1000) on path diffs; date-clustered
  bootstrap for lifts; gid-clustered for stream ROI; single
  pre-registered family with BH q-values and Holm p-values.
- GATE (DEPLOYABLE FIX / EDGE): Policy C or D beats A at a common B0 in
  BOTH folds on BOTH Sharpe (diff CI>0, BH q<=0.05) AND 95th-pct max
  drawdown (p95 diff CI<0, BH q<=0.05); OR median log-growth diff
  (CI>0, BH q<=0.05) with Sharpe point>0 and p95 maxDD point<=0
  (equal-drawdown alternative), both folds.

Research only. Read-only inputs: fs_parlay_legs.parquet,
fs_parlay_forward_legs.parquet, parent builder artifacts, FBQ-358
derived JSON (shrunk block correlations for Policy B), and
data/odds_hist.db ONLY via sqlite URI mode=ro inside the FBQ-336 S1
rebuild. No SQLite writes, no bets/APIs/secrets/env, no live
processes, no raw prediction dumps (ticket cache in fbq378_work/ is a
derived rebuild cache, <5 MB), no git push. Outputs only in
research/freebuff_runs/.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "fbq378_work"
BAD_MD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NFL"]
SP = {s: i for i, s in enumerate(SPORTS)}
FOLDS = [
    dict(name="F1", train=["2023-24"], test="2024-25"),
    dict(name="F2", train=["2023-24", "2024-25"], test="2025-26"),
]
SEED = 3782026
B = 1000
N_PATHS = 2000
BLOCK_LEN = 5
KELLY_FRAC = 0.25
B0_GRID = [10.0, 100.0, 500.0]
TOPK = 3
J_MAX = 12
S4_H = 0.9660
PAIR_CAP_PER_GID = 100
T_SUBSAMPLE = 25000
PER_GAME_CAP = 0.05
SLATE_CAP = 0.15

PREFIX = "fbq378_regime_switching_tail_dependence_cvar_kelly_governance"
OUT_JSON = HERE / f"{PREFIX}.json"
OUT_MD = HERE / f"{PREFIX}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ358_JSON = HERE / "fbq358_multisport_residual_covariance_multivariate_kelly_governance.json"
STREAM_CACHE = WORK / "streams_cache.parquet"
T0 = time.time()


def log(msg):
    print(f"[FBQ-378 {time.time() - T0:7.1f}s] {msg}", flush=True)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


def bootstrap_p_two_sided(v):
    v = np.asarray(v, float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return 1.0
    lo = float(np.mean(v <= 0))
    hi = float(np.mean(v >= 0))
    return float(np.clip(2.0 * min(lo, hi), 1.0 / len(v), 1.0))


def bh_holm(tests):
    if not tests:
        return []
    p = np.array([max(min(float(t.get("p", 1.0)), 1.0), 0.0) for t in tests], float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        q[i] = min(prev, p[i] * m / (rank + 1))
        prev = q[i]
    q = np.clip(q, 0.0, 1.0)
    ph = np.empty(m)
    run = 0.0
    for rank in range(m):
        i = order[rank]
        run = max(run, min(1.0, p[i] * (m - rank)))
        ph[i] = run
    return [dict(id=t["id"], p=float(p[i]), q_bh=float(q[i]), p_holm=float(ph[i]),
                 bh_sig_05=bool(q[i] <= 0.05), holm_sig_05=bool(ph[i] <= 0.05))
            for i, t in enumerate(tests)]


def load_parent(name):
    path = HERE / name
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Deduped legs (FBQ-358 rule) for train tail fits + overlap checks
# ---------------------------------------------------------------------------
LEG_COLS = ["sport", "season", "date", "gid", "player_key", "market", "line",
            "side", "fair", "hit", "actual"]


def load_legs_dedup():
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=LEG_COLS)
    n_raw = len(df)
    df = df[df.sport.isin(SPORTS)].copy()
    df["date"] = df["date"].astype(str)
    md = df["date"].str.slice(5, 10)
    n_excl = int(md.isin(BAD_MD).sum())
    df = df[~md.isin(BAD_MD)].copy()
    df["_pref"] = (df["side"] != "YES").astype(int)
    df = df.sort_values(["gid", "player_key", "market", "line", "_pref"])
    df = df.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
    df = df[np.isfinite(df["fair"]) & df["hit"].notna() & df["fair"].notna()].copy()
    df = df[df["hit"].isin([0, 1])].copy()
    audit = {
        "rows_raw": int(n_raw),
        "rows_excluded_nov28_29": int(n_excl),
        "rows_deduped_by_sport": {s: int((df.sport == s).sum()) for s in SPORTS},
        "dedupe_rule": "one row per (gid, player_key, market, line); prefer side=YES when a mirrored YES/NO pair exists",
    }
    return df, audit


# ---------------------------------------------------------------------------
# 2. Streams S1..S4 (exact FBQ-358 reconstruction, cached)
# ---------------------------------------------------------------------------
def build_streams_fresh():
    log("loading FBQ-336 parent module and rebuilding S1/S2/S3")
    m336 = load_parent("fbq336_multi_stream_two_phase_10_to_1m_escape_engine.py")
    log("loading FBQ-320 parent module and rebuilding S4")
    m320 = load_parent("fbq320_nhl_focused_preregistered_same_team_points_no_shutout_stacks.py")
    s1, a1 = m336.build_stream1()
    log("S1 built")
    s2, a2 = m336.build_stream2()
    log("S2 built")
    s3, a3 = m336.build_stream3()
    log("S3 built")
    c320 = m320.load_team_points()
    md = c320["date"].astype(str).str.slice(5, 10)
    c320 = c320[~md.isin(BAD_MD)].copy()
    st4 = m320.build_stacks(c320, 0.5, 3)
    if len(st4):
        st4 = st4[st4["reg_all"]].copy()
        md4 = st4["date"].astype(str).str.slice(5, 10)
        st4 = st4[~md4.isin(BAD_MD)].copy()
    out = {}
    s4_meta = {"H": S4_H, "cell": "line0.5_K3_all", "train_lift": {}}
    for fn in ["F1", "F2"]:
        frames = []
        d1 = s1[fn]
        ask = np.clip(d1["p_entry"].to_numpy(float) + 0.0395, 0.01, 0.99)
        p1 = d1["p_low"].to_numpy(float)
        c_t = ask + taker_fee(ask)
        c_m = ask + maker_fee(ask)
        f1 = pd.DataFrame({
            "stream": "S1", "sport": "NFL", "date": d1["date"].astype(str).to_numpy(),
            "gid": d1["gid"].astype(str).to_numpy(), "price": ask,
            "cost_taker": c_t, "cost_maker": c_m, "p": p1,
            "p_kelly": d1["p_iso"].to_numpy(float),
            "hit": d1["hit"].to_numpy(float), "score": p1 - c_t,
        })
        f1 = f1[f1["score"] >= 0.0].copy()
        frames.append(f1)
        d2 = s2[fn]
        ask2 = np.clip(d2["ask"].to_numpy(float), 0.01, 0.99)
        p2 = d2["p_model"].to_numpy(float)
        c_t2 = ask2 + taker_fee(ask2)
        c_m2 = ask2 + maker_fee(ask2)
        f2 = pd.DataFrame({
            "stream": "S2", "sport": d2["sport"].astype(str).to_numpy(),
            "date": d2["date"].astype(str).to_numpy(), "gid": d2["gid"].astype(str).to_numpy(),
            "price": ask2, "cost_taker": c_t2, "cost_maker": c_m2,
            "p": p2, "p_kelly": p2, "hit": d2["hit"].to_numpy(float),
            "score": p2 - c_t2,
        })
        f2 = f2[f2["score"] > 0.0].copy()
        frames.append(f2)
        d3 = s3[fn]
        if len(d3):
            price3 = np.clip(d3["prod_ask"].to_numpy(float) / 0.7705, 0.01, 0.99)
            p3 = np.clip(d3["prod_p"].to_numpy(float) * d3["lift_train"].to_numpy(float),
                         1e-6, 0.9999)
            c_t3 = price3 + taker_fee(price3)
            c_m3 = price3 + maker_fee(price3)
            f3 = pd.DataFrame({
                "stream": "S3", "sport": "NBA", "date": d3["date"].astype(str).to_numpy(),
                "gid": d3["gid"].astype(str).to_numpy(), "price": price3,
                "cost_taker": c_t3, "cost_maker": c_m3, "p": p3,
                "p_kelly": p3, "hit": d3["hit"].to_numpy(float), "score": p3 - c_t3,
            })
            f3 = f3[f3["score"] > 0.0].copy()
            frames.append(f3)
        if len(st4):
            fv_meta = [f for f in FOLDS if f["name"] == fn][0]
            tr4 = st4[st4["season"].astype(str).isin(fv_meta["train"])]
            lift4 = float(tr4["y_joint"].mean() / max(tr4["prod_m_row"].mean(), 1e-9)) if len(tr4) else 1.0
            s4_meta["train_lift"][fn] = lift4
            d4 = st4[st4["season"].astype(str) == fv_meta["test"]].copy()
            if len(d4):
                price4 = np.clip(d4["prod_ask"].to_numpy(float) / S4_H, 0.01, 0.99)
                p4 = np.clip(d4["prod_m_row"].to_numpy(float) * lift4, 1e-6, 0.9999)
                c_t4 = price4 + taker_fee(price4)
                c_m4 = price4 + maker_fee(price4)
                f4 = pd.DataFrame({
                    "stream": "S4", "sport": "NHL", "date": d4["date"].astype(str).to_numpy(),
                    "gid": d4["gid"].astype(str).to_numpy(), "price": price4,
                    "cost_taker": c_t4, "cost_maker": c_m4, "p": p4,
                    "p_kelly": p4, "hit": d4["y_joint"].to_numpy(float),
                    "score": p4 - c_t4,
                })
                f4 = f4[f4["score"] > 0.0].copy()
                frames.append(f4)
        out[fn] = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
        log(f"{fn} stream tickets total={len(out[fn])} by stream=" +
            str(out[fn]["stream"].value_counts().to_dict()))
    return out, {"S1": a1, "S2": a2, "S3": a3, "S4": s4_meta}


def build_streams():
    WORK.mkdir(parents=True, exist_ok=True)
    if STREAM_CACHE.exists():
        log(f"loading cached stream tickets {STREAM_CACHE}")
        cdf = pd.read_parquet(STREAM_CACHE)
        out = {fn: cdf[cdf["fold"] == fn].drop(columns=["fold"]).reset_index(drop=True)
               for fn in ["F1", "F2"]}
        return out, {"cached": True, "cache_path": str(STREAM_CACHE)}
    out, meta = build_streams_fresh()
    cdf = pd.concat([v.assign(fold=k) for k, v in out.items()], ignore_index=True)
    cdf.to_parquet(STREAM_CACHE, index=False)
    log(f"cached stream tickets -> {STREAM_CACHE} ({len(cdf)} rows)")
    return out, meta


def cluster_boot_roi(profit, cost, clusters, seed, B_=B):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or np.nansum(cost) <= 0:
        return dict(roi=None, ci=[None, None], p=1.0, n=0, n_clusters=0)
    cl = np.asarray(clusters).astype(str)
    g = pd.DataFrame({"cl": cl, "p": profit, "c": cost}).groupby("cl", sort=False).sum().to_numpy(float)
    nc = len(g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B_, nc))
    sums = g[idx].sum(axis=1)
    den = np.where(sums[:, 1] > 0, sums[:, 1], np.nan)
    rb = sums[:, 0] / den
    rb = rb[np.isfinite(rb)]
    roi = float(np.nansum(profit) / np.nansum(cost))
    if len(rb) == 0:
        return dict(roi=roi, ci=[None, None], p=1.0, n=int(len(profit)), n_clusters=int(nc))
    return dict(roi=roi,
                ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p=bootstrap_p_two_sided(rb),
                n=int(len(profit)), n_clusters=int(nc))


def stream_audit(tickets, tests):
    out = {}
    for fn in ["F1", "F2"]:
        d = tickets[fn]
        out[fn] = {}
        for st in ["S1", "S2", "S3", "S4"]:
            x = d[d["stream"] == st]
            if len(x) == 0:
                out[fn][st] = dict(n=0)
                continue
            roi_t = cluster_boot_roi(x["hit"] - x["cost_taker"], x["cost_taker"], x["gid"],
                                     seed=SEED + hash((fn, st, "gt")) % 9973)
            roi_td = cluster_boot_roi(x["hit"] - x["cost_taker"], x["cost_taker"], x["date"],
                                      seed=SEED + hash((fn, st, "dt")) % 9973)
            out[fn][st] = dict(
                n=int(len(x)), n_dates=int(x["date"].nunique()),
                n_gids=int(x["gid"].nunique()),
                mean_price=float(x["price"].mean()),
                mean_p=float(x["p"].mean()),
                hit_rate=float(x["hit"].mean()),
                roi_taker=roi_t["roi"], roi_taker_gid_ci95=roi_t["ci"],
                roi_taker_date_ci95=roi_td["ci"],
                roi_taker_p_gid=roi_t["p"], roi_taker_p_date=roi_td["p"],
                mean_score=float(x["score"].mean()),
            )
            tests.append(dict(id=f"stream|{fn}|{st}|roi_taker|gid", p=roi_t["p"]))
    return out


# ---------------------------------------------------------------------------
# 3. Train leg-pair tail dependence (Clayton / Student-t / empirical lift)
# ---------------------------------------------------------------------------
def _t_cop_logpdf_sum(ti, tj, rho, nu):
    R = 1.0 - rho * rho
    q = (ti * ti - 2 * rho * ti * tj + tj * tj) / (nu * R)
    logc = (math.lgamma((nu + 2) / 2) - math.lgamma(nu / 2) - math.log(nu * math.pi)
            - 0.5 * math.log(R) - (nu + 2) / 2 * np.log1p(q))
    logm = (math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(nu * math.pi)
            - (nu + 1) / 2 * np.log1p(ti * ti / nu)
            + math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(nu * math.pi)
            - (nu + 1) / 2 * np.log1p(tj * tj / nu))
    return float(np.sum(logc - logm))


def fit_clayton(u, v):
    u = np.clip(np.asarray(u, float), 1e-9, 1.0)
    v = np.clip(np.asarray(v, float), 1e-9, 1.0)
    lu, lv = np.log(u), np.log(v)

    def nll(th):
        logc = (math.log1p(th) - (th + 1) * (lu + lv)
                - (2 + 1 / th) * np.log(u ** (-th) + v ** (-th) - 1.0))
        return -float(np.sum(logc))

    res = optimize.minimize_scalar(nll, bounds=(1e-3, 8.0), method="bounded")
    th = float(res.x)
    return dict(theta=th, lambda_L=float(2.0 ** (-1.0 / th)),
                tau=float(th / (th + 2.0)))


def fit_student_t(u, v, rng):
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    if len(u) > T_SUBSAMPLE:
        idx = rng.choice(len(u), size=T_SUBSAMPLE, replace=False)
        u, v = u[idx], v[idx]
    u = np.clip(u, 1e-6, 1 - 1e-6)
    v = np.clip(v, 1e-6, 1 - 1e-6)
    best = None
    for nu0 in [4.0, 8.0]:
        t0i = stats.t.ppf(u, nu0)
        t0j = stats.t.ppf(v, nu0)
        r0 = float(np.clip(np.corrcoef(t0i, t0j)[0, 1], -0.9, 0.9))
        if not np.isfinite(r0):
            r0 = 0.0

        def nll(par):
            rho = float(np.tanh(par[0]))
            nu = 2.05 + float(np.exp(par[1]))
            ti = stats.t.ppf(u, nu)
            tj = stats.t.ppf(v, nu)
            return -_t_cop_logpdf_sum(ti, tj, rho, nu)

        res = optimize.minimize(nll, [np.arctanh(r0), math.log(nu0 - 2.05)],
                                method="Nelder-Mead",
                                options={"maxiter": 60, "xatol": 1e-3, "fatol": 1e-3})
        if best is None or res.fun < best.fun:
            best = res
    rho = float(np.tanh(best.x[0]))
    nu = float(2.05 + math.exp(best.x[1]))
    lam = 2.0 * float(stats.t.sf(math.sqrt((nu + 1) * (1 - rho) / (1 + rho)), nu + 1))
    tau = 2 / math.pi * math.asin(rho)
    return dict(rho=rho, nu=nu, lambda_L=float(lam), tau=float(tau))


def date_boot_lift(both, exp, dates, seed):
    """Date-cluster bootstrap of lift = sum(both)/sum(exp)."""
    d = pd.DataFrame({"date": np.asarray(dates).astype(str),
                      "b": np.asarray(both, float), "e": np.asarray(exp, float)})
    g = d.groupby("date", sort=False).sum()
    dates_u = g.index.to_numpy(str)
    bv = g["b"].to_numpy(float)
    ev = g["e"].to_numpy(float)
    D = len(bv)
    if D == 0 or ev.sum() <= 0:
        return dict(lift=None, ci=[None, None], p=1.0, se=None, n_dates=int(D))
    lift_pt = float(bv.sum() / ev.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    bs = bv[idx].sum(axis=1)
    es = ev[idx].sum(axis=1)
    lb = np.where(es > 0, bs / np.maximum(es, 1e-12), np.nan)
    lb = lb[np.isfinite(lb)]
    return dict(lift=lift_pt,
                ci=[float(np.percentile(lb, 2.5)), float(np.percentile(lb, 97.5))],
                p=bootstrap_p_two_sided(lb - 1.0),
                se=float(np.std(lb, ddof=1)) if len(lb) > 1 else None,
                n_dates=int(D))


def fit_leg_tail(df_train, seed):
    """Train-only tail fits on within-gid deduped-leg pairs."""
    rng = np.random.default_rng(seed)
    d = df_train[df_train["actual"].notna() & df_train["line"].notna()].copy()
    d["s"] = np.where(d["side"].astype(str) == "YES",
                      d["actual"].astype(float) - d["line"].astype(float),
                      d["line"].astype(float) - d["actual"].astype(float))
    # standardize per (sport, market) using train stats only
    stats_map = d.groupby(["sport", "market"])["s"].agg(["mean", "std"])
    key = list(zip(d["sport"].astype(str), d["market"].astype(str)))
    mu = np.array([stats_map.loc[k, "mean"] for k in key], float)
    sd = np.array([stats_map.loc[k, "std"] for k in key], float)
    sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, 1.0)
    d["sz"] = (d["s"].to_numpy(float) - mu) / sd
    d = d[np.isfinite(d["sz"])].copy()

    si_l, sj_l, pi_l, pj_l, yi_l, yj_l, sp_l, dt_l = [], [], [], [], [], [], [], []
    for gid, g in d.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, 1)
        if len(ii) > PAIR_CAP_PER_GID:
            sel = rng.choice(len(ii), size=PAIR_CAP_PER_GID, replace=False)
            ii, jj = ii[sel], jj[sel]
        si_l.append(g["sz"].to_numpy(float)[ii])
        sj_l.append(g["sz"].to_numpy(float)[jj])
        pi_l.append(g["fair"].to_numpy(float)[ii])
        pj_l.append(g["fair"].to_numpy(float)[jj])
        yi_l.append(g["hit"].to_numpy(float)[ii])
        yj_l.append(g["hit"].to_numpy(float)[jj])
        sp_l.append(np.full(len(ii), str(g["sport"].iloc[0])))
        dt_l.append(np.full(len(ii), str(g["date"].iloc[0])))
    pr = pd.DataFrame(dict(
        si=np.concatenate(si_l), sj=np.concatenate(sj_l),
        pi=np.concatenate(pi_l), pj=np.concatenate(pj_l),
        yi=np.concatenate(yi_l), yj=np.concatenate(yj_l),
        sport=np.concatenate(sp_l), date=np.concatenate(dt_l)))
    pr["both_miss"] = ((pr.yi == 0) & (pr.yj == 0)).astype(float)
    pr["exp_miss"] = (1 - pr.pi) * (1 - pr.pj)
    pr["both_win"] = ((pr.yi == 1) & (pr.yj == 1)).astype(float)
    pr["exp_win"] = pr.pi * pr.pj

    def summarize(sub, tag, seed_):
        if len(sub) < 200:
            return dict(n=int(len(sub)), status="insufficient")
        boot = date_boot_lift(sub["both_miss"], sub["exp_miss"], sub["date"], seed_)
        win_lift = float(sub["both_win"].sum() / max(sub["exp_win"].sum(), 1e-12))
        u = stats.rankdata(sub["si"].to_numpy(float)) / (len(sub) + 1.0)
        v = stats.rankdata(sub["sj"].to_numpy(float)) / (len(sub) + 1.0)
        rho_s = float(stats.spearmanr(sub["si"], sub["sj"]).statistic)
        clay = fit_clayton(u, v)
        stud = fit_student_t(u, v, np.random.default_rng(seed_ + 5))
        q = 0.1
        chi01 = float(np.mean(v[u < q] < q)) if int((u < q).sum()) >= 20 else None
        return dict(n=int(len(sub)), n_dates=int(sub["date"].nunique()),
                    emp_lift=boot["lift"], emp_lift_ci95=boot["ci"],
                    emp_lift_p_vs1=boot["p"], emp_lift_se=boot["se"],
                    win_lift=win_lift, spearman=rho_s,
                    clayton=clay, student_t=stud, chi_0p1=chi01)

    out = {"n_pairs": int(len(pr))}
    for spn in SPORTS:
        out[spn] = summarize(pr[pr.sport == spn], spn, seed + 11 * SP[spn])
    pooled = summarize(pr, "pooled", seed + 101)
    out["pooled"] = pooled
    # Policy-C haircut from train pooled fits (pre-registered formula)
    lift = pooled.get("emp_lift")
    se = pooled.get("emp_lift_se") or 0.0
    lam_L = pooled.get("clayton", {}).get("lambda_L", 0.0)
    if lift is not None and lift > 1.0:
        lam = float(np.clip(se ** 2 / max((lift - 1.0) ** 2 + se ** 2, 1e-12), 0.0, 1.0))
        lift_shrunk = float(1.0 + (1.0 - lam) * (lift - 1.0))
    else:
        lam = 1.0
        lift_shrunk = 1.0
    h_lift = 1.0 / math.sqrt(max(lift_shrunk, 1.0))
    h_clay = 1.0 - 0.5 * float(np.clip(lam_L, 0.0, 1.0))
    h = float(np.clip(min(h_lift, h_clay), 0.5, 1.0))
    out["haircut"] = dict(emp_lift=lift, emp_lift_se=se, lw_lambda_toward1=lam,
                          lift_shrunk=lift_shrunk, clayton_lambda_L=float(lam_L),
                          h_lift=float(h_lift), h_clayton=float(h_clay), h=h)
    return out


# ---------------------------------------------------------------------------
# 4. Universe (top-3/stream/date), concentration regimes, policies A-D
# ---------------------------------------------------------------------------
def long_only_solve(Sigma, mu):
    a = len(mu)
    f = np.zeros(a)
    active = np.where(mu > 0)[0]
    if len(active) == 0:
        return f
    for _ in range(a + 1):
        if len(active) == 0:
            break
        sub = Sigma[np.ix_(active, active)]
        m = mu[active]
        try:
            sol = np.linalg.solve(sub, m)
        except Exception:
            sol = np.linalg.lstsq(sub, m, rcond=None)[0]
        if np.all(sol >= 0):
            f[active] = sol
            break
        drop = active[int(np.argmin(sol))]
        active = active[active != drop]
    return f


def build_universe(tickets_fn, cov_shrunk, haircut_h):
    streams = ["S1", "S2", "S3", "S4"]
    sidx = {s: i for i, s in enumerate(streams)}
    d = tickets_fn.copy()
    d = d.sort_values(["stream", "date", "score", "gid"],
                      ascending=[True, True, False, True])
    top = d.groupby(["stream", "date"], sort=False).head(TOPK).copy()
    dates = np.array(sorted(top["date"].astype(str).unique()))
    D = len(dates)
    dmap = {dt: i for i, dt in enumerate(dates)}
    recs = {dt: [] for dt in dates}
    for _, r in top.iterrows():
        recs[str(r["date"])].append(r)

    rho_sg = cov_shrunk.get("same_game", 0.0)
    rho_cross = cov_shrunk.get("cross_sport", 0.0)
    rho_ss = {s: cov_shrunk.get("same_sport_" + s, cov_shrunk.get("same_sport", 0.0))
              for s in SPORTS}

    costT = np.zeros((D, J_MAX))
    p_arr = np.zeros((D, J_MAX))
    hit_arr = np.zeros((D, J_MAX))
    stream_arr = np.full((D, J_MAX), -1, dtype=int)
    sport_arr = np.full((D, J_MAX), -1, dtype=int)
    gid_arr = np.full((D, J_MAX), "", dtype=object)
    fracs = {m: np.zeros((D, J_MAX)) for m in ["A", "B", "C", "D"]}
    regime = np.full(D, "Low", dtype=object)
    maxcnt_arr = np.zeros(D, dtype=int)
    hhi_arr = np.zeros(D)
    nassets_arr = np.zeros(D, dtype=int)

    for dt in dates:
        di = dmap[dt]
        rows = sorted(recs[dt], key=lambda r: (-float(r["score"]), str(r["gid"])))
        a = len(rows)
        nassets_arr[di] = a
        if a == 0:
            continue
        ps = np.array([float(r["p"]) for r in rows])
        cT = np.array([float(r["cost_taker"]) for r in rows])
        hs = np.array([float(r["hit"]) for r in rows])
        sps = [str(r["sport"]) for r in rows]
        gs = [str(r["gid"]) for r in rows]
        sts = [sidx[str(r["stream"])] for r in rows]
        # FBQ-358 structured correlation matrix (shrunk blocks), PSD-clipped
        R = np.eye(a)
        for j in range(a):
            for k in range(j + 1, a):
                if sps[j] == sps[k]:
                    c = rho_sg if gs[j] == gs[k] else rho_ss.get(sps[j], 0.0)
                else:
                    c = rho_cross
                c = float(np.clip(c if np.isfinite(c) else 0.0, -0.95, 0.95))
                R[j, k] = c
                R[k, j] = c
        w, v = np.linalg.eigh(R)
        w = np.clip(w, 1e-6, None)
        R = (v * w) @ v.T
        dg = np.sqrt(np.maximum(np.diag(R), 1e-12))
        R = R / np.outer(dg, dg)
        R = 0.5 * (R + R.T)
        for j in range(a):
            costT[di, j] = cT[j]
            p_arr[di, j] = ps[j]
            hit_arr[di, j] = hs[j]
            stream_arr[di, j] = sts[j]
            sport_arr[di, j] = SP.get(sps[j], -1)
            gid_arr[di, j] = gs[j]
        sd = np.sqrt(np.maximum(ps * (1.0 - ps), 1e-12)) / cT
        Sigma = R * np.outer(sd, sd)
        mu = (ps - cT) / cT
        diag = np.maximum(np.diag(Sigma), 1e-12)
        fA = KELLY_FRAC * np.maximum(mu, 0.0) / diag
        # B: FBQ-358 multivariate Kelly (long-only Sigma^-1 mu)
        fB_raw = long_only_solve(Sigma, np.maximum(mu, 0.0))
        fB = KELLY_FRAC * np.maximum(fB_raw, 0.0)
        if float(fB.sum()) > 1.0:
            fB *= 1.0 / float(fB.sum())
        # concentration regime from A weights / counts
        gids_u, cnts = np.unique(np.array(gs), return_counts=True)
        maxcnt = int(cnts.max()) if len(cnts) else 0
        if float(fA.sum()) > 1e-12:
            gw = {g: float(fA[[j for j in range(a) if gs[j] == g]].sum()) for g in gids_u}
            tot = sum(gw.values())
            hhi = float(sum((x / tot) ** 2 for x in gw.values())) if tot > 0 else 0.0
        else:
            hhi = float(sum((c / a) ** 2 for c in cnts)) if a else 0.0
        maxcnt_arr[di] = maxcnt
        hhi_arr[di] = hhi
        if maxcnt >= 6 or hhi >= 0.25:
            regime[di] = "High"
        elif maxcnt >= 3:
            regime[di] = "Medium"
        else:
            regime[di] = "Low"
        # C: regime-switching tail governor (train-fitted haircut h)
        fC = fA.copy()
        if regime[di] == "High":
            conc = [j for j in range(a) if cnts[list(gids_u).index(gs[j])] >= 2]
            if conc:
                fC[conc] *= haircut_h
            else:
                fC *= haircut_h
        # D: CVaR-95 per-game capped soft scaling + slate cap
        fD = fA.copy()
        for g in gids_u:
            msk = np.array([x == g for x in gs])
            e_g = float(fD[msk].sum())
            if e_g > PER_GAME_CAP:
                fD[msk] *= PER_GAME_CAP / e_g
        if float(fD.sum()) > SLATE_CAP:
            fD *= SLATE_CAP / float(fD.sum())
        fracs["A"][di, :a] = fA
        fracs["B"][di, :a] = fB
        fracs["C"][di, :a] = fC
        fracs["D"][di, :a] = fD

    universe = dict(dates=dates, D=D, cost=costT, p=p_arr, hit=hit_arr,
                    stream=stream_arr, sport=sport_arr, gid=gid_arr,
                    fracs=fracs, regime=regime, maxcnt=maxcnt_arr,
                    hhi=hhi_arr, nassets=nassets_arr)
    return universe


def ticket_tail_by_regime(universe, tests, seed):
    """OOS descriptive: same-gid ticket-pair co-miss lift by date regime."""
    out = {}
    dates = universe["dates"]
    rows = []
    for di in range(universe["D"]):
        a = int(universe["nassets"][di])
        if a < 2:
            continue
        gs = universe["gid"][di, :a]
        for j in range(a):
            for k in range(j + 1, a):
                if gs[j] == gs[k]:
                    rows.append(dict(
                        date=str(dates[di]), regime=str(universe["regime"][di]),
                        both_miss=float(universe["hit"][di, j] == 0 and universe["hit"][di, k] == 0),
                        exp_miss=float((1 - universe["p"][di, j]) * (1 - universe["p"][di, k])),
                        both_win=float(universe["hit"][di, j] == 1 and universe["hit"][di, k] == 1),
                        exp_win=float(universe["p"][di, j] * universe["p"][di, k])))
    pr = pd.DataFrame(rows)
    out["n_same_gid_pairs"] = int(len(pr))
    out["by_regime"] = {}
    if len(pr) == 0:
        return out
    for reg in ["Low", "Medium", "High"]:
        sub = pr[pr.regime == reg]
        if len(sub) < 30:
            out["by_regime"][reg] = dict(n=int(len(sub)), status="insufficient")
            continue
        boot = date_boot_lift(sub["both_miss"], sub["exp_miss"], sub["date"], seed + hash(reg) % 997)
        out["by_regime"][reg] = dict(
            n=int(len(sub)), n_dates=int(sub["date"].nunique()),
            emp_lift=boot["lift"], emp_lift_ci95=boot["ci"], emp_lift_p_vs1=boot["p"],
            win_lift=float(sub["both_win"].sum() / max(sub["exp_win"].sum(), 1e-12)))
    return out


# ---------------------------------------------------------------------------
# 5. Paired date-block simulation with $1 integer contracts (taker)
# ---------------------------------------------------------------------------
def make_path_dates(n_dates, N, days, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    n_blocks = int(math.ceil(days / block))
    starts = rng.integers(0, n_dates, size=(N, n_blocks))
    offsets = np.arange(block)[None, None, :]
    seq = ((starts[:, :, None] + offsets) % n_dates).reshape(N, n_blocks * block)[:, :days]
    return seq.astype(np.int32)


def run_simulation(universe, path_dates, method, B0):
    N, T = path_dates.shape
    frac = universe["fracs"][method]
    cost = universe["cost"]
    hit = universe["hit"]
    W = np.full(N, float(B0))
    peakw = W.copy()
    peak = W.copy()
    maxdd = np.zeros(N)
    ruined = np.zeros(N, dtype=bool)
    sum_r = np.zeros(N)
    sum_r2 = np.zeros(N)
    prevW = W.copy()
    for t in range(T):
        di = path_dates[:, t]
        f = frac[di]
        c = cost[di]
        h = hit[di]
        desired = f * W[:, None]
        for j in range(J_MAX):
            cj = c[:, j]
            bj = (desired[:, j] > 1e-12) & (cj > 0) & (W >= cj)
            safe = np.where(cj > 0, cj, 1.0)
            n = np.floor(desired[:, j] / safe)
            n = np.where(bj & (n < 1.0), 1.0, n)
            n = np.minimum(n, np.floor(W / safe))
            n = np.where(bj, n, 0.0)
            W = W - n * cj + n * h[:, j]
        peakw = np.maximum(peakw, W)
        peak = np.maximum(peak, W)
        dd = np.where(peak > 0, (peak - W) / np.maximum(peak, 1e-12), 0.0)
        maxdd = np.maximum(maxdd, dd)
        ruined |= (W < 1.0)
        rr = np.log(np.maximum(W, 0.01) / np.maximum(prevW, 0.01))
        sum_r += rr
        sum_r2 += rr * rr
        prevW = W.copy()
    growth = np.log(np.maximum(W, 0.01) / float(B0)) / max(T, 1)
    mr = sum_r / max(T, 1)
    vr = np.maximum(sum_r2 / max(T, 1) - mr * mr, 1e-18)
    sharpe = mr / np.sqrt(vr) * np.sqrt(252.0)
    return dict(growth=growth, maxdd=maxdd, ruined=ruined.astype(float),
                sharpe=sharpe, terminal=W, peakw=peakw)


def paired_boot(a, b, seed):
    d = np.asarray(a, float) - np.asarray(b, float)
    n = len(d)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bm = d[idx].mean(axis=1)
    return dict(point=float(d.mean()),
                ci95=[float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))],
                p=bootstrap_p_two_sided(bm), n=n)


def paired_boot_p95(a, b, seed):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    n = len(a)
    pt = float(np.percentile(a, 95) - np.percentile(b, 95))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bd = np.percentile(a[idx], 95, axis=1) - np.percentile(b[idx], 95, axis=1)
    return dict(point=pt,
                ci95=[float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
                p=bootstrap_p_two_sided(bd), n=n)


def paired_boot_median(a, b, seed):
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    n = len(a)
    pt = float(np.median(a) - np.median(b))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bd = np.median(a[idx], axis=1) - np.median(b[idx], axis=1)
    return dict(point=pt,
                ci95=[float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
                p=bootstrap_p_two_sided(bd), n=n)


def sim_fold(universe, fn_idx, tests):
    D = universe["D"]
    path_dates = make_path_dates(D, N_PATHS, D, block=BLOCK_LEN, seed=SEED + 101 * fn_idx)
    results = {}
    for B0 in B0_GRID:
        per = {m: run_simulation(universe, path_dates, m, B0) for m in ["A", "B", "C", "D"]}
        res_b = {}
        for m in ["A", "B", "C", "D"]:
            r = per[m]
            res_b[m] = dict(
                mean_log_growth_rate=float(r["growth"].mean()),
                median_log_growth_rate=float(np.median(r["growth"])),
                max_drawdown_p95=float(np.percentile(r["maxdd"], 95)),
                mean_max_drawdown=float(r["maxdd"].mean()),
                p_ruin=float(r["ruined"].mean()),
                mean_sharpe=float(r["sharpe"].mean()),
                median_sharpe=float(np.median(r["sharpe"])),
                p_hit_10k=float(np.mean(r["peakw"] >= 10000.0)),
                p_hit_100k=float(np.mean(r["peakw"] >= 100000.0)),
                p_hit_1m=float(np.mean(r["peakw"] >= 1000000.0)),
                median_terminal=float(np.median(r["terminal"])),
            )
        diffs = {}
        for cmp_name, hi, lo in [("C_minus_A", "C", "A"), ("D_minus_A", "D", "A"),
                                 ("C_minus_B", "C", "B"), ("D_minus_B", "D", "B")]:
            sseed = SEED + (hash((fn_idx, B0, cmp_name)) % 99991)
            diffs[cmp_name] = {
                "growth_rate": paired_boot(per[hi]["growth"], per[lo]["growth"], sseed + 1),
                "sharpe": paired_boot(per[hi]["sharpe"], per[lo]["sharpe"], sseed + 2),
                "maxdd_p95": paired_boot_p95(per[hi]["maxdd"], per[lo]["maxdd"], sseed + 3),
                "max_drawdown": paired_boot(per[hi]["maxdd"], per[lo]["maxdd"], sseed + 4),
                "ruin": paired_boot(per[hi]["ruined"], per[lo]["ruined"], sseed + 5),
                "hit_10k": paired_boot((per[hi]["peakw"] >= 10000.0).astype(float),
                                       (per[lo]["peakw"] >= 10000.0).astype(float), sseed + 6),
                "hit_100k": paired_boot((per[hi]["peakw"] >= 100000.0).astype(float),
                                        (per[lo]["peakw"] >= 100000.0).astype(float), sseed + 7),
            }
            if cmp_name in ("C_minus_A", "D_minus_A"):
                diffs[cmp_name]["median_growth"] = paired_boot_median(
                    per[hi]["growth"], per[lo]["growth"], sseed + 8)
            for metric in ["growth_rate", "sharpe", "maxdd_p95", "max_drawdown",
                           "ruin", "hit_10k", "hit_100k"]:
                tests.append(dict(id=f"path|F{fn_idx}|B0={int(B0)}|{cmp_name}|{metric}",
                                  p=diffs[cmp_name][metric]["p"]))
            if "median_growth" in diffs[cmp_name]:
                tests.append(dict(id=f"path|F{fn_idx}|B0={int(B0)}|{cmp_name}|median_growth",
                                  p=diffs[cmp_name]["median_growth"]["p"]))
        results[str(int(B0))] = dict(methods=res_b, paired_diffs=diffs)
    frac_stats = {}
    for m in ["A", "B", "C", "D"]:
        f = universe["fracs"][m]
        frac_stats[m] = dict(
            mean_total_fraction=float(f.sum(axis=1).mean()),
            p95_total_fraction=float(np.percentile(f.sum(axis=1), 95)),
            by_stream={st: float(np.where(universe["stream"] == si, f, 0.0).sum(axis=1).mean())
                       for si, st in enumerate(["S1", "S2", "S3", "S4"])},
        )
    regime_counts = {r: int((universe["regime"] == r).sum()) for r in ["Low", "Medium", "High"]}
    return dict(n_dates=int(D), n_paths=int(N_PATHS), horizon_days=int(D),
                block_len=int(BLOCK_LEN), results=results,
                sizing_fractions=frac_stats, regime_date_counts=regime_counts,
                mean_maxcnt=float(universe["maxcnt"].mean()),
                mean_hhi=float(universe["hhi"].mean()),
                mean_nassets=float(universe["nassets"].mean()))


# ---------------------------------------------------------------------------
# 6. F3 Dec-2026 zero-refit forward-leg sanity (binary co-miss lift)
# ---------------------------------------------------------------------------
def f3_forward_sanity():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "line",
            "side", "ask", "fair", "hit"]
    df = pd.read_parquet(HERE / "fs_parlay_forward_legs.parquet", columns=cols)
    df = df[df["sport"].isin(["NBA", "NHL"]) & (df["season"].astype(str) == "2026-27-Dec")].copy()
    df["date"] = df["date"].astype(str)
    md = df["date"].str.slice(5, 10)
    df = df[~md.isin(BAD_MD)].copy()
    df = df[np.isfinite(df["fair"]) & np.isfinite(df["ask"]) & np.isfinite(df["hit"])].copy()
    df = df[df["hit"].isin([0, 1])].copy()
    n_pre_spread = len(df)
    df = df[(df["ask"] - df["fair"]).abs() <= 0.05].copy()
    n_post_spread = len(df)
    df["_pref"] = (df["side"] != "YES").astype(int)
    df = df.sort_values(["gid", "player_key", "market", "line", "_pref"])
    df = df.drop_duplicates(["gid", "player_key", "market", "line"], keep="first").copy()
    if len(df) < 50 or df["date"].nunique() < 3:
        return dict(status="insufficient_forward_data", n_rows=int(len(df)))
    rng = np.random.default_rng(SEED + 555)
    rows = []
    for gid, g in df.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        ii, jj = np.triu_indices(n, 1)
        if len(ii) > 200:
            sel = rng.choice(len(ii), size=200, replace=False)
            ii, jj = ii[sel], jj[sel]
        rows.append(pd.DataFrame(dict(
            date=str(g["date"].iloc[0]), sport=str(g["sport"].iloc[0]),
            both_miss=((g["hit"].to_numpy(float)[ii] == 0) & (g["hit"].to_numpy(float)[jj] == 0)).astype(float),
            exp_miss=(1 - g["fair"].to_numpy(float)[ii]) * (1 - g["fair"].to_numpy(float)[jj]))))
    pr = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    out = dict(status="ok", n_rows_pre_spread=int(n_pre_spread),
               n_rows_post_spread=int(n_post_spread), n_rows=int(len(df)),
               n_dates=int(df["date"].nunique()),
               n_by_sport={s: int((df.sport == s).sum()) for s in ["NBA", "NHL"]},
               date_range=[str(df.date.min()), str(df.date.max())],
               n_pairs=int(len(pr)), zero_refit=True,
               note=("F3 uses Dec-2026 forward legs (NBA/NHL only; no NFL; no `actual` "
                     "column so binary co-miss only), |ask-fair|<=0.05 spread proxy, "
                     "non-live consensus rows, hit in {0,1} only (no DNP rows present). "
                     "Descriptive sanity; no model refit."))
    if len(pr):
        for tag, sub in [("pooled", pr), ("NBA", pr[pr.sport == "NBA"]), ("NHL", pr[pr.sport == "NHL"])]:
            if len(sub) < 30:
                out[tag] = dict(n=int(len(sub)), status="insufficient")
                continue
            boot = date_boot_lift(sub["both_miss"], sub["exp_miss"], sub["date"], SEED + 777)
            out[tag] = dict(n_pairs=int(len(sub)), emp_lift=boot["lift"],
                            emp_lift_ci95=boot["ci"], emp_lift_p_vs1=boot["p"])
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    tests = []
    log("loading deduped legs")
    legs, leg_audit = load_legs_dedup()
    log(f"legs deduped={len(legs)} by sport={leg_audit['rows_deduped_by_sport']}")

    log("loading FBQ-358 shrunk block correlations (Policy B inputs)")
    f358 = json.load(open(FBQ358_JSON, encoding="utf-8"))
    cov358_shrunk = {fn: f358["covariance_blocks"][fn]["shrunk"] for fn in ["F1", "F2"]}

    tickets, stream_build_meta = build_streams()
    stream_roi = stream_audit(tickets, tests)

    fold_overlap = {}
    fold_tail = {}
    fold_universe_meta = {}
    fold_ticket_tail = {}
    fold_sim = {}
    for fi, fv in enumerate(FOLDS):
        fn = fv["name"]
        tr_legs = legs[legs["season"].isin(fv["train"])].copy()
        te_t = tickets[fn]
        tr_gids = set(tr_legs["gid"].astype(str))
        te_gids = set(te_t["gid"].astype(str))
        tr_dates = set(tr_legs["date"].astype(str))
        te_dates = set(te_t["date"].astype(str))
        gid_ov = len(tr_gids & te_gids)
        date_ov = len(tr_dates & te_dates)
        assert gid_ov == 0, f"gid overlap {fn}: {gid_ov}"
        assert date_ov == 0, f"date overlap {fn}: {date_ov}"
        assert str(tr_legs["date"].max()) < str(te_t["date"].min()), f"date order {fn}"
        assert not te_t["date"].astype(str).str.slice(5, 10).isin(BAD_MD).any()
        fold_overlap[fn] = dict(
            train_seasons=fv["train"], test_season=fv["test"],
            gid_overlap_n=int(gid_ov), date_overlap_n=int(date_ov),
            zero_gid_overlap=bool(gid_ov == 0), zero_date_overlap=bool(date_ov == 0),
            train_legs=int(len(tr_legs)), test_tickets=int(len(te_t)),
            train_date_max=str(tr_legs["date"].max()), test_date_min=str(te_t["date"].min()),
            test_date_max=str(te_t["date"].max()),
            test_dates=int(te_t["date"].nunique()),
            nov_28_29_test=int(te_t["date"].astype(str).str.slice(5, 10).isin(BAD_MD).sum()),
        )
        log(f"{fn} overlap gid={gid_ov} date={date_ov} train_legs={len(tr_legs)} test_tickets={len(te_t)}")

        log(f"{fn} fitting train leg-pair tail dependence (Clayton/Student-t/lift)")
        tail = fit_leg_tail(tr_legs, seed=SEED + 31 * (fi + 1))
        fold_tail[fn] = tail
        pooled = tail.get("pooled", {})
        if pooled.get("emp_lift") is not None:
            tests.append(dict(id=f"legtail|{fn}|pooled|emp_lift_vs1", p=pooled["emp_lift_p_vs1"]))
        log(f"{fn} haircut h={tail['haircut']['h']:.4f} (lift_shrunk={tail['haircut']['lift_shrunk']:.4f}, "
            f"clayton_lambdaL={tail['haircut']['clayton_lambda_L']:.4g})")

        log(f"{fn} building top-{TOPK} universe + concentration regimes")
        uni = build_universe(te_t, cov358_shrunk[fn], tail["haircut"]["h"])
        fold_universe_meta[fn] = dict(
            n_dates=int(uni["D"]),
            regime_date_counts={r: int((uni["regime"] == r).sum()) for r in ["Low", "Medium", "High"]},
            mean_nassets=float(uni["nassets"].mean()),
            mean_max_bets_per_gid=float(uni["maxcnt"].mean()),
            mean_game_hhi=float(uni["hhi"].mean()),
            p95_game_hhi=float(np.percentile(uni["hhi"], 95)),
            max_bets_per_gid=int(uni["maxcnt"].max()),
        )
        log(f"{fn} ticket OOS tail by regime")
        tt = ticket_tail_by_regime(uni, tests, seed=SEED + 53 * (fi + 1))
        fold_ticket_tail[fn] = tt
        for reg in ["Low", "Medium", "High"]:
            r = tt.get("by_regime", {}).get(reg, {})
            if r.get("emp_lift") is not None:
                tests.append(dict(id=f"tickettaillift|{fn}|{reg}|vs1", p=r["emp_lift_p_vs1"]))

        log(f"{fn} simulating {N_PATHS} paired paths x policies A-D x B0 grid, D={uni['D']}")
        fs = sim_fold(uni, fi + 1, tests)
        fold_sim[fn] = fs
        del uni

    log("F3 forward Dec-2026 zero-refit sanity")
    f3 = f3_forward_sanity()

    mult = bh_holm(tests)
    qmap = {r["id"]: r for r in mult}
    mult_summary = dict(
        n_tests=len(mult),
        n_bh_sig_05=int(sum(1 for r in mult if r["bh_sig_05"])),
        n_holm_sig_05=int(sum(1 for r in mult if r["holm_sig_05"])),
        min_q_bh=float(min((r["q_bh"] for r in mult), default=1.0)),
        min_p_holm=float(min((r["p_holm"] for r in mult), default=1.0)),
    )

    def ci_pos(ci):
        return ci is not None and ci[0] is not None and ci[0] > 0

    def ci_neg(ci):
        return ci is not None and ci[1] is not None and ci[1] < 0

    def sig(id_):
        r = qmap.get(id_)
        return r is not None and r["q_bh"] <= 0.05

    # PASS GATE: C or D beats A on BOTH Sharpe and p95 maxDD (or median
    # growth at equal drawdown), paired CI excluding 0 + BH q<=0.05,
    # in BOTH folds at a common B0.
    gate_detail = {}
    for pol, cmp_name in [("C", "C_minus_A"), ("D", "D_minus_A")]:
        gate_detail[pol] = {}
        for B0 in B0_GRID:
            b = str(int(B0))
            fold_ok = {}
            fold_main = {}
            fold_alt = {}
            for fn, fi in [("F1", 1), ("F2", 2)]:
                dd = fold_sim[fn]["results"][b]["paired_diffs"][cmp_name]
                main_ok = bool(
                    dd["sharpe"]["point"] > 0 and ci_pos(dd["sharpe"]["ci95"])
                    and sig(f"path|F{fi}|B0={int(B0)}|{cmp_name}|sharpe")
                    and dd["maxdd_p95"]["point"] < 0 and ci_neg(dd["maxdd_p95"]["ci95"])
                    and sig(f"path|F{fi}|B0={int(B0)}|{cmp_name}|maxdd_p95"))
                mg = dd.get("median_growth", {})
                alt_ok = bool(
                    mg.get("point", -1) > 0 and ci_pos(mg.get("ci95"))
                    and sig(f"path|F{fi}|B0={int(B0)}|{cmp_name}|median_growth")
                    and dd["maxdd_p95"]["point"] <= 0
                    and dd["sharpe"]["point"] > 0)
                fold_main[fn] = main_ok
                fold_alt[fn] = alt_ok
                fold_ok[fn] = bool(main_ok or alt_ok)
            gate_detail[pol][b] = dict(
                fold_pass=fold_ok, fold_main_sharpe_and_dd=fold_main,
                fold_alt_median_growth_equal_dd=fold_alt,
                pass_both_folds=bool(all(fold_ok.values())))
    deployable = any(gate_detail[p][str(int(B0))]["pass_both_folds"]
                     for p in ["C", "D"] for B0 in B0_GRID)
    verdict = "EDGE + DEPLOYABLE FIX" if deployable else "NO EDGE"

    gates = dict(
        DEPLOYABLE_FIX=bool(deployable),
        EDGE=bool(deployable),
        gate_detail=gate_detail,
        rule=("Policy C or D beats Policy A at a common B0 in BOTH F1 and F2 on BOTH "
              "Sharpe (paired diff CI>0, BH q<=0.05) AND 95th-pct max drawdown "
              "(paired p95 diff CI<0, BH q<=0.05); OR median log-growth diff "
              "(CI>0, BH q<=0.05) with Sharpe point>0 and p95 maxDD point<=0 "
              "(equal-drawdown alternative), both folds."),
    )

    out = dict(
        study="FBQ-378",
        parent="fbq358_multisport_residual_covariance_multivariate_kelly_governance",
        title=("Regime-Switching Clayton/Student-t Lower-Tail Dependence & "
               "CVaR-Constrained Kelly Governance on High-Concentration Same-Game Slates"),
        seed=SEED, B=B, N_paths=N_PATHS, block_len=BLOCK_LEN,
        generated_at=pd.Timestamp.now().strftime("%Y-%m-%dT%H:%M:%S"),
        verdict=verdict, gates=gates,
        fee_formula="taker ceil(0.07*p*(1-p)*100)/100 (exact Kalshi ceil-fee as in FBQ-358)",
        excluded_dates=["11-28", "11-29"],
        kelly_fraction=KELLY_FRAC,
        B0_grid=B0_GRID, targets=[10000.0, 100000.0, 1000000.0],
        topk_per_stream_date=TOPK,
        per_game_cap_fraction=PER_GAME_CAP, slate_cap_fraction=SLATE_CAP,
        data_audit=leg_audit,
        stream_build_meta=stream_build_meta,
        stream_roi=stream_roi,
        fold_overlap_checks=fold_overlap,
        fbq358_shrunk_correlations_used_for_policy_B=cov358_shrunk,
        train_leg_tail_fits=fold_tail,
        universe_meta=fold_universe_meta,
        ticket_tail_oos_by_regime=fold_ticket_tail,
        simulation=fold_sim,
        f3_dec2026_zero_refit=f3,
        multiplicity=dict(summary=mult_summary, tests=mult),
        policy_definitions={
            "A_independent_fractional_kelly": "FBQ-358 baseline: f=KELLY_FRAC*max(mu,0)/Sigma_kk diagonal only",
            "B_fbq358_linear_mv_kelly": "FBQ-358 method C: f=KELLY_FRAC*Sigma^-1 mu long-only, Sigma from FBQ-358 Ledoit-Wolf-shrunk block correlations (loaded from FBQ-358 JSON, train-fitted)",
            "C_regime_switching_tail_governor": f"Policy A on Low/Medium dates; on High dates (max bets/gid>=6 or game-HHI>=0.25) assets in gids with >=2 bets scaled by train-fitted haircut h (all assets if HHI-driven with unit counts)",
            "D_cvar95_per_game_capped_kelly": f"Policy A with per-gid soft cap {PER_GAME_CAP} of bankroll (scale=min(1,cap/exposure)), then slate total-fraction soft cap {SLATE_CAP}; no leg bans",
        },
        concentration_definition=("Per date on the top-3/stream universe slate: Low=max bets/gid<=2 and HHI<0.25; "
                                  "Medium=max bets/gid 3-5 and HHI<0.25; High=max bets/gid>=6 or HHI>=0.25. "
                                  "HHI from Policy-A fraction weights grouped by gid (count-share fallback)."),
        limitations=[
            "Universe deviation from FBQ-358 (documented, necessary): top-3 per stream/date instead of top-1, because top-1 caps bets/gid at 4 and makes the >=6 regime vacuous. Streams, fees, folds, sizing formulas identical.",
            "Regime prevalence caveat: on this top-3 universe ~98% of dates classify High (mean game-HHI ~0.61; top-score tickets cluster on 1-2 gids), so the Policy-C switch is effectively always-on and Low/Medium ticket-tail strata are mostly insufficient. The gate therefore does not isolate a pure switching effect vs a global ~2.5% haircut; no always-on ablation was run.",
            "Gate-magnitude caveat: Policy-C Sharpe gains are tiny in absolute terms (+0.002..+0.028) with a material growth cost (median terminal wealth -8% F1 / -23% F2 at B0=100 vs A). Paired-path CIs treat the 2000 bootstrap paths as the sampling unit (FBQ-358 precedent), so very small systematic stake-scaling effects attain BH significance; the DEPLOYABLE_FIX label follows the pre-registered mechanical gate, not an economic-magnitude judgment.",
            "Train tail fits use deduped-leg within-gid pairs with signed line-distance success scores (available for all sports; f_mean/f_sd exist only for NBA). Ticket-level OOS tail lifts are descriptive (test outcomes), never used for fitting haircuts.",
            "Policy-C haircut is a pre-registered scalar function of train pooled emp-lift (LW-shrunk toward 1) and pooled Clayton lambda_L; it is not a full copula-optimized allocator.",
            "Policy D operationalizes CVaR-95 as a per-game 5% drawdown cap + 15% slate cap (soft scaling), not scenario-optimized CVaR (cf. FBQ-229).",
            "P(hit $1M) is within one test-season horizon (~189 bootstrap days); longer-horizon compounding toward $1M is not simulated.",
            "Policy-B correlations are loaded from the FBQ-358 derived JSON (train-fitted there) rather than refit here; identical values by construction.",
            "F3 forward legs have no `actual`/spread fields: binary co-miss lift with |ask-fair|<=0.05 proxy filter, NBA/NHL only, zero refit.",
            "Read-only inputs only; odds_hist.db opened only via mode=ro URI inside FBQ-336 S1 rebuild; no bets/APIs/secrets/live processes; no git push.",
        ],
        artifacts={
            "script": f"research/freebuff_runs/{PREFIX}.py",
            "json": f"research/freebuff_runs/{PREFIX}.json",
            "markdown": f"research/freebuff_runs/{PREFIX}.md",
        },
        inputs={
            "parquets": ["fs_parlay_legs.parquet", "fs_parlay_forward_legs.parquet",
                         "parent stream-builder artifacts via fbq336/fbq320 modules"],
            "derived_json": ["fbq358_multisport_residual_covariance_multivariate_kelly_governance.json (Policy-B shrunk correlations)"],
            "sqlite": "data/odds_hist.db?mode=ro (read-only, inside FBQ-336 S1 rebuild)",
            "sqlite_writes": False,
        },
        read_only_and_safety={
            "bets_placed": False, "trading_apis_called": False, "secrets_read": False,
            "recorders_or_live_processes_touched": False, "raw_prediction_dumps_written": False,
            "sqlite_opened_read_only": True, "git_push": False,
        },
    )

    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(out), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON}")
    write_markdown(out)
    log(f"wrote {OUT_MD}")
    append_master(out)
    log("DONE")


def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_markdown(P):
    L = []
    A = L.append
    A("# FBQ-378 — Regime-Switching Tail-Dependence & CVaR-Constrained Kelly Governance")
    A("")
    A(f"**Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); "
      f"seed={P['seed']}, B={P['B']}, N_paths={P['N_paths']}, generated={P['generated_at']}.")
    A("")
    A("## 0. Protocol & data audit")
    au = P["data_audit"]
    A("- Parent: FBQ-358 multi-sport streams S1 (NFL <1h conformal), S2 (monotonic-LGBM NBA/NHL), S3 (shooting NO clusters, H=0.7705), S4 (FBQ-320 NHL Points-NO K3, H=0.9660), reconstructed with exact parent builders; SQLite `data/odds_hist.db?mode=ro` only inside FBQ-336 S1 rebuild; Policy-B correlations loaded from FBQ-358 derived JSON (train-fitted shrunk blocks).")
    A(f"- Deduped legs: {sum(au['rows_deduped_by_sport'].values())} {au['rows_deduped_by_sport']}; Nov 28-29 excluded everywhere ({au['rows_excluded_nov28_29']} leg rows). Folds F1 2023-24->2024-25, F2 2023-24+2024-25->2025-26; F3 Dec-2026 zero-refit.")
    for fn, oc in P["fold_overlap_checks"].items():
        A(f"  - {fn}: gid overlap={oc['gid_overlap_n']}, date overlap={oc['date_overlap_n']}, train legs={oc['train_legs']}, test tickets={oc['test_tickets']}, test dates={oc['test_dates']} ({oc['test_date_min']}..{oc['test_date_max']}).")
    A(f"- Universe: **top-{P['topk_per_stream_date']} tickets per stream per date** (max 12 assets). FBQ-358's top-1 caps bets/gid at 4, which would make the >=6-bets/gid high regime vacuous; streams/fees/folds/sizing formulas are otherwise FBQ-358's. Concentration per date: Low (max bets/gid<=2, HHI<0.25), Medium (3-5, HHI<0.25), High (>=6 or HHI>=0.25); HHI on Policy-A fraction weights by gid.")
    A("")
    A("## 1. Verified streams (OOS taker ROI, gid-clustered)")
    A("")
    A("| Fold | Stream | n | dates | gids | mean p | hit | ROI taker [gid CI] | p gid |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for fn in ["F1", "F2"]:
        for st in ["S1", "S2", "S3", "S4"]:
            r = P["stream_roi"][fn][st]
            if r.get("n", 0) == 0:
                A(f"| {fn} | {st} | 0 | - | - | - | - | - | - |")
                continue
            A(f"| {fn} | {st} | {r['n']} | {r['n_dates']} | {r['n_gids']} | {r['mean_p']:.4f} | "
              f"{r['hit_rate']:.4f} | {r['roi_taker']:+.4f} {fmt_ci(r['roi_taker_gid_ci95'])} | {r['roi_taker_p_gid']:.4g} |")
    A("")
    A("## 2. Train leg-pair tail dependence (fit strictly on train seasons)")
    A("")
    A("Within-gid deduped-leg pairs (cap 100/gid); success score = signed (actual-line) standardized per sport-market (miss = lower tail). Empirical lift = both-miss rate / independence expectation from fair. Clayton lambda_L=2^-1/theta; Student-t lambda_L symmetric formula. 95% CIs for lift: date-clustered bootstrap B=1000.")
    A("")
    A("| Fold | Sport | n pairs | emp miss-lift [date CI] | win-lift | Spearman | Clayton theta | Clayton lambda_L | t rho | t nu | t lambda_L | chi(0.1) |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn in ["F1", "F2"]:
        tf = P["train_leg_tail_fits"][fn]
        for spn in ["NBA", "NFL", "NHL", "pooled"]:
            r = tf.get(spn, {})
            if r.get("status") == "insufficient" or r.get("emp_lift") is None:
                A(f"| {fn} | {spn} | {r.get('n', 0)} | insufficient | - | - | - | - | - | - | - | - |")
                continue
            chi_str = f"{r['chi_0p1']:.3f}" if r.get('chi_0p1') is not None else 'NA'
            A(f"| {fn} | {spn} | {r['n']} | {r['emp_lift']:.4f} {fmt_ci(r['emp_lift_ci95'])} | {r['win_lift']:.4f} | "
              f"{r['spearman']:+.4f} | {r['clayton']['theta']:.4f} | {r['clayton']['lambda_L']:.4g} | "
              f"{r['student_t']['rho']:+.4f} | {r['student_t']['nu']:.1f} | {r['student_t']['lambda_L']:.4g} | "
              f"{chi_str} |")
        hc = tf["haircut"]
        A(f"- {fn} Policy-C haircut (train pooled): emp lift={hc['emp_lift']:.4f} (se={hc['emp_lift_se']}), "
          f"LW-shrunk lift={hc['lift_shrunk']:.4f}, Clayton lambda_L={hc['clayton_lambda_L']:.4g} -> **h={hc['h']:.4f}** "
          f"(h_lift={hc['h_lift']:.4f}, h_clayton={hc['h_clayton']:.4f}); applied only on High dates to concentrated gids.")
    A("")
    A("## 3. OOS ticket co-miss by concentration regime (descriptive, test outcomes)")
    A("")
    A("| Fold | Regime | dates | same-gid pairs | emp miss-lift [date CI] | win-lift |")
    A("|---|---|---:|---:|---|---:|")
    for fn in ["F1", "F2"]:
        um = P["universe_meta"][fn]
        tt = P["ticket_tail_oos_by_regime"][fn]
        for reg in ["Low", "Medium", "High"]:
            r = tt.get("by_regime", {}).get(reg, {})
            nd = um["regime_date_counts"][reg]
            if r.get("emp_lift") is None:
                A(f"| {fn} | {reg} | {nd} | {r.get('n', 0)} | insufficient | - |")
                continue
            A(f"| {fn} | {reg} | {nd} | {r['n']} | {r['emp_lift']:.4f} {fmt_ci(r['emp_lift_ci95'])} | {r['win_lift']:.4f} |")
        A(f"- {fn} universe: mean assets/date={um['mean_nassets']:.2f}, mean max bets/gid={um['mean_max_bets_per_gid']:.2f}, "
          f"mean game-HHI={um['mean_game_hhi']:.3f} (p95={um['p95_game_hhi']:.3f}), max bets/gid={um['max_bets_per_gid']}.")
    A("")
    A("## 4. Policies A-D paired path results (N=2000, block=5, taker)")
    A("")
    A("A = Independent fractional Kelly (FBQ-358 baseline). B = FBQ-358 Ledoit-Wolf linear MV-Kelly. C = Regime-switching tail governor (A on Low/Medium; train-fitted haircut on High concentrated gids). D = CVaR-95 per-game-capped Kelly (5% per-game soft cap + 15% slate cap). P(hit) = fraction of paths whose peak wealth reaches the target within the one-season horizon.")
    A("")
    for fn in ["F1", "F2"]:
        S = P["simulation"][fn]
        A(f"### {fn} (D={S['n_dates']} dates; regimes={S['regime_date_counts']}; mean total fractions: " +
          ", ".join(f"{m}={S['sizing_fractions'][m]['mean_total_fraction']:.4f}" for m in ["A", "B", "C", "D"]) + ")")
        A("")
        A("| B0 | Policy | median log-growth/day | mean log-growth/day | Sharpe (mean) | maxDD p95 | P(ruin) | P($10k) | P($100k) | P($1M) | median terminal $ |")
        A("|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for B0 in B0_GRID:
            b = str(int(B0))
            mm = S["results"][b]["methods"]
            for m in ["A", "B", "C", "D"]:
                r = mm[m]
                A(f"| {B0:g} | {m} | {r['median_log_growth_rate']:+.5f} | {r['mean_log_growth_rate']:+.5f} | "
                  f"{r['mean_sharpe']:+.3f} | {r['max_drawdown_p95']:.4f} | {r['p_ruin']:.4f} | "
                  f"{r['p_hit_10k']:.4f} | {r['p_hit_100k']:.4f} | {r['p_hit_1m']:.4f} | {r['median_terminal']:.2f} |")
        A("")
        A("Paired diffs vs A (taker; negative maxDD/ruin diff = improvement):")
        A("")
        A("| B0 | Cmp | Metric | Diff | 95% CI | p |")
        A("|---:|---|---|---:|---|---:|")
        for B0 in B0_GRID:
            b = str(int(B0))
            for cmp_name in ["C_minus_A", "D_minus_A"]:
                dd = S["results"][b]["paired_diffs"][cmp_name]
                for metric in ["growth_rate", "median_growth", "sharpe", "maxdd_p95", "ruin", "hit_100k"]:
                    if metric not in dd:
                        continue
                    v = dd[metric]
                    A(f"| {B0:g} | {cmp_name} | {metric} | {v['point']:+.5f} | {fmt_ci(v['ci95'])} | {v['p']:.4g} |")
        A("")
    f3 = P["f3_dec2026_zero_refit"]
    A(f"F3 Dec-2026 zero-refit forward sanity: status={f3.get('status')}.")
    if f3.get("status") == "ok":
        A(f"- rows={f3['n_rows']} (pre-spread {f3['n_rows_pre_spread']}, post |ask-fair|<=0.05 {f3['n_rows_post_spread']}), "
          f"dates={f3['n_dates']}, sports={f3['n_by_sport']}, range={f3['date_range']}, pairs={f3['n_pairs']}; {f3['note']}")
        for tag in ["pooled", "NBA", "NHL"]:
            r = f3.get(tag, {})
            if r.get("emp_lift") is not None:
                A(f"  - {tag}: emp miss-lift={r['emp_lift']:.4f} {fmt_ci(r['emp_lift_ci95'])} p={r['emp_lift_p_vs1']:.4g} (n_pairs={r['n_pairs']})")
    A("")
    A("## 5. Multiplicity and gates")
    ms = P["multiplicity"]["summary"]
    g = P["gates"]
    A(f"- Full-family tests={ms['n_tests']}, BH q<=0.05={ms['n_bh_sig_05']}, Holm p<=0.05={ms['n_holm_sig_05']}, min BH q={ms['min_q_bh']:.4g}, min Holm p={ms['min_p_holm']:.4g}.")
    A(f"- Gate detail: {g['gate_detail']}")
    A(f"- **EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}** — {g['rule']}")
    A("")
    A("## 6. Limitations & safety")
    for x in P["limitations"]:
        A(f"- {x}")
    A("")
    A(f"Artifacts: `{PREFIX}.py`, `.json`, `.md`.")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def append_master(P):
    def gdiff(fn, b0, cmp_name, metric):
        v = P["simulation"][fn]["results"][str(b0)]["paired_diffs"][cmp_name][metric]
        return f"{v['point']:+.5f} {fmt_ci(v['ci95'])} p={v['p']:.3g}"

    lines = [
        "## FBQ-378 verified summary (2026-12-23)",
        f"1. **Verdict:** **{P['verdict']}** (EDGE={P['gates']['EDGE']}, DEPLOYABLE_FIX={P['gates']['DEPLOYABLE_FIX']}); regime-switching Clayton/Student-t tail governor (C) + CVaR-95 per-game-capped Kelly (D) vs Independent Kelly (A) and FBQ-358 linear MV-Kelly (B) on exact S1-S4 streams; F1/F2 zero gid+date overlap, Nov 28-29 excluded, N={P['N_paths']} paired date-block paths, B={P['B']}; top-3/stream/date universe (FBQ-358 top-1 makes >=6 bets/gid vacuous).",
        f"2. **Train tail fits:** F1 pooled emp miss-lift={P['train_leg_tail_fits']['F1']['pooled'].get('emp_lift')} Clayton lambda_L={P['train_leg_tail_fits']['F1']['haircut']['clayton_lambda_L']:.4g} h={P['train_leg_tail_fits']['F1']['haircut']['h']:.4f}; F2 pooled emp miss-lift={P['train_leg_tail_fits']['F2']['pooled'].get('emp_lift')} Clayton lambda_L={P['train_leg_tail_fits']['F2']['haircut']['clayton_lambda_L']:.4g} h={P['train_leg_tail_fits']['F2']['haircut']['h']:.4f}; regimes F1={P['universe_meta']['F1']['regime_date_counts']} F2={P['universe_meta']['F2']['regime_date_counts']} (Low/Medium/High dates).",
        f"3. **OOS ticket tail by regime:** F1 High lift={P['ticket_tail_oos_by_regime']['F1'].get('by_regime', {}).get('High', {}).get('emp_lift')} Medium lift={P['ticket_tail_oos_by_regime']['F1'].get('by_regime', {}).get('Medium', {}).get('emp_lift')} Low lift={P['ticket_tail_oos_by_regime']['F1'].get('by_regime', {}).get('Low', {}).get('emp_lift')}; F2 High lift={P['ticket_tail_oos_by_regime']['F2'].get('by_regime', {}).get('High', {}).get('emp_lift')} Medium lift={P['ticket_tail_oos_by_regime']['F2'].get('by_regime', {}).get('Medium', {}).get('emp_lift')} Low lift={P['ticket_tail_oos_by_regime']['F2'].get('by_regime', {}).get('Low', {}).get('emp_lift')} (date-clustered CIs in JSON/MD).",
        f"4. **Policy diffs vs A (B0=100):** F1 C-A sharpe {gdiff('F1', 100, 'C_minus_A', 'sharpe')}, maxDDp95 {gdiff('F1', 100, 'C_minus_A', 'maxdd_p95')}, growth {gdiff('F1', 100, 'C_minus_A', 'growth_rate')}; F1 D-A sharpe {gdiff('F1', 100, 'D_minus_A', 'sharpe')}, maxDDp95 {gdiff('F1', 100, 'D_minus_A', 'maxdd_p95')}; F2 C-A sharpe {gdiff('F2', 100, 'C_minus_A', 'sharpe')}, maxDDp95 {gdiff('F2', 100, 'C_minus_A', 'maxdd_p95')}, growth {gdiff('F2', 100, 'C_minus_A', 'growth_rate')}; F2 D-A sharpe {gdiff('F2', 100, 'D_minus_A', 'sharpe')}, maxDDp95 {gdiff('F2', 100, 'D_minus_A', 'maxdd_p95')}; full family tests={P['multiplicity']['summary']['n_tests']} BH<=0.05={P['multiplicity']['summary']['n_bh_sig_05']} Holm<=0.05={P['multiplicity']['summary']['n_holm_sig_05']}, gate={P['gates']['gate_detail']}; CAVEAT: ~98% dates High (switch ~always-on), Sharpe gains tiny (+0.002..+0.028) at -8%/-23% median-terminal growth cost (F1/F2 B0=100).",
        f"5. **Artifacts:** `{PREFIX}.py/.json/.md`; F3 Dec-2026 zero-refit status={P['f3_dec2026_zero_refit'].get('status')}; read-only parquet + odds_hist.db?mode=ro only (FBQ-336 S1), no bets/APIs/secrets/live processes, no git push (local commit only).",
    ]
    txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
    marker = "## FBQ-378 verified summary"
    if marker in txt:
        txt = txt[:txt.index(marker)].rstrip("\n")
        with open(MASTER, "w", encoding="utf-8") as fh:
            fh.write(txt + "\n")
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n\n" + "\n".join(lines) + "\n")
    log("appended MASTER_FINDINGS")


if __name__ == "__main__":
    main()
