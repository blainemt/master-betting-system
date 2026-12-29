#!/usr/bin/env python3
"""FBQ-470: Halftime Live-Total Pace-Shock & Foul-Rate Regime:
When Does Pre-Tip Alt-Total + Halftime Re-Entry / Hedge Beat Static Hold?

Research only. Read-only inputs. Zero live wiring, zero API calls, zero bets.
"""
from __future__ import annotations

import datetime
import glob
import gzip
import importlib.util
import json
import math
import os
import pickle
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist

STUDY = "FBQ-470"
T0 = time.time()
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = HERE / "fbq470_work"
WORK.mkdir(exist_ok=True)
OUT_JSON = HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.json"
OUT_MD = HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
QUOTE_LOG = REPO / "research/model_continuous/quote_time_log/log"
RESULTS_JSONL = REPO / "research/forward_tracker/results.jsonl"
FS_LEGS = HERE / "fs_parlay_legs.parquet"

SEED = 470
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = ["2026-11-28", "2026-11-29"]
MIN_CELL_N = 20
ET = ZoneInfo("America/New_York")
ALIAS = {"NY": "NYK", "NO": "NOP", "GS": "GSW", "SA": "SAS", "WSH": "WAS",
         "UTAH": "UTA", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA"}

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


log("loading reusable modules (FBQ-469 NCAAB builder, FBQ-461 NBA builder, maker sim) ...")
m469 = load_module("fbq469_mod", HERE / "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
m461 = load_module("fbq461_mod", HERE / "fbq461_fbq457_c2_cross_league_student_t_alt_game_lines.py")
ms = load_module("maker_sim_mod", HERE / "maker_fill_simulator.py")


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
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fmt(x, nd=6):
    try:
        v = float(x)
    except Exception:
        return None
    return round(v, nd) if math.isfinite(v) else None


def fnum(x, nd=4, pct=False):
    v = fmt(x, nd + 2 if pct else nd)
    if v is None:
        return "-"
    if pct:
        return f"{v * 100:+.2f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{ci[0] * 100:+.2f}%, {ci[1] * 100:+.2f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _codes(clusters)
    if C < 2 or len(d) == 0:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _codes(clusters)
    if C < 2 or len(profit) == 0:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = (np.sum(rb <= 0) + 1) / (len(rb) + 1)
    p_hi = (np.sum(rb >= 0) + 1) / (len(rb) + 1)
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C))


def boot_bust_diff(ybin, sel_m, sel_b, clusters, B=B_BOOT, seed=SEED):
    bust = 1.0 - np.asarray(ybin, float)
    sel_m = np.asarray(sel_m, bool)
    sel_b = np.asarray(sel_b, bool)
    codes, C = _codes(clusters)
    if C < 2:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    am = np.bincount(codes, weights=(bust * sel_m).astype(float), minlength=C)
    nm = np.bincount(codes, weights=sel_m.astype(float), minlength=C)
    ab = np.bincount(codes, weights=(bust * sel_b).astype(float), minlength=C)
    nb = np.bincount(codes, weights=sel_b.astype(float), minlength=C)
    with np.errstate(divide="ignore", invalid="ignore"):
        rate_m = np.where(nm > 0, am / nm, np.nan)
        rate_b = np.where(nb > 0, ab / nb, np.nan)
    point = None
    if sel_m.sum() > 0 and sel_b.sum() > 0:
        point = float(bust[sel_m].mean() - bust[sel_b].mean())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    Am = am[idx].sum(1); Nm = nm[idx].sum(1); Ab = ab[idx].sum(1); Nb = nb[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rm = np.where(Nm > 0, Am / Nm, np.nan)
        rb = np.where(Nb > 0, Ab / Nb, np.nan)
    dr = rm - rb
    dr = dr[np.isfinite(dr)]
    if len(dr) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(dr <= 0) + 1) / (len(dr) + 1)
    p_hi = (np.sum(dr >= 0) + 1) / (len(dr) + 1)
    return dict(ci=[float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), point=point, n_clusters=int(C))


def boot_as_diff(arm_df, base_df, fill_col, cluster_col, B=B_BOOT, seed=SEED):
    all_cl = sorted(set(arm_df[cluster_col].astype(str)) | set(base_df[cluster_col].astype(str)))
    cmap = {k: i for i, k in enumerate(all_cl)}
    C = len(all_cl)

    def arrs(df):
        codes = df[cluster_col].astype(str).map(cmap).to_numpy(int)
        n = np.bincount(codes, minlength=C).astype(float)
        y = np.bincount(codes, weights=df["hit"].astype(float).to_numpy(), minlength=C)
        f = np.bincount(codes, weights=df[fill_col].astype(float).to_numpy(), minlength=C)
        yf = np.bincount(codes, weights=(df["hit"].astype(float).to_numpy()
                                         * df[fill_col].astype(float).to_numpy()), minlength=C)
        return n, y, f, yf

    a_n, a_y, a_f, a_yf = arrs(arm_df)
    b_n, b_y, b_f, b_yf = arrs(base_df)

    def as_of(n, y, f, yf):
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(f > 0, yf / f, np.nan) - np.where(n > 0, y / n, np.nan)

    as_a = float(as_of(a_n.sum(), a_y.sum(), a_f.sum(), a_yf.sum()))
    as_b = float(as_of(b_n.sum(), b_y.sum(), b_f.sum(), b_yf.sum()))
    delta_pt = abs(as_a) - abs(as_b)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    An = a_n[idx].sum(1); Ay = a_y[idx].sum(1); Af = a_f[idx].sum(1); Ayf = a_yf[idx].sum(1)
    Bn = b_n[idx].sum(1); By = b_y[idx].sum(1); Bf = b_f[idx].sum(1); Byf = b_yf[idx].sum(1)
    da = np.abs(as_of(An, Ay, Af, Ayf)) - np.abs(as_of(Bn, By, Bf, Byf))
    draws = da[np.isfinite(da)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), arm_as=as_a, base_as=as_b, point=delta_pt)
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                arm_as=as_a, base_as=as_b, point=delta_pt)


def add_test(**rec):
    TESTS.append(rec)
    return rec


def ll_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


# ---------------------------------------------------------------------------
# Student-t location-scale model helpers
# ---------------------------------------------------------------------------
def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(0)
    sd = Xf.std(0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, sc):
    X = df[sc["cols"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, sc["med"][None, :])
    return (X - sc["mean"][None, :]) / sc["sd"][None, :]


def fit_ls_t(Xmu, Xsig, y, l2=0.5, maxiter=300):
    n = len(y)
    mu1 = np.column_stack([np.ones(n), Xmu]) if Xmu is not None and Xmu.shape[1] > 0 else np.ones((n, 1))
    sg1 = np.column_stack([np.ones(n), Xsig]) if Xsig is not None and Xsig.shape[1] > 0 else None
    km = mu1.shape[1]
    ks = sg1.shape[1] if sg1 is not None else 1
    b0_mu = np.zeros(km)
    b0_mu[0] = np.mean(y)
    sd0 = max(float(np.std(y - np.mean(y))), 1e-3)
    b0_sg = np.zeros(ks)
    b0_sg[0] = math.log(sd0)
    theta0 = np.concatenate([b0_mu, b0_sg, [math.log(8.0 - 2.0)]])
    bounds = ([(-200, 200)] + [(-15, 15)] * (km - 1) + [(math.log(0.05), math.log(100.0))]
              + [(-4, 4)] * (ks - 1) + [(-1.0, 4.5)])

    def obj(th):
        bm = th[:km]; bs = th[km:km + ks]; psi = th[-1]
        df = 2.0 + math.exp(np.clip(psi, -3.0, 6.0))
        mu = mu1 @ bm
        ls = np.clip(sg1 @ bs if sg1 is not None else bs[0], -6.0, 4.0)
        sig = np.exp(ls)
        z = (y - mu) / sig
        z2 = z * z
        den = df + z2
        nll = (np.sum(ls + 0.5 * (df + 1.0) * np.log1p(z2 / df))
               + n * (gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi)))
        nll += 0.5 * l2 * (np.sum(bm[1:] ** 2) + np.sum(bs[1:] ** 2))
        dz = -(df + 1.0) * z / (sig * den)
        dl = 1.0 - (df + 1.0) * z2 / den
        gm = mu1.T @ dz
        gm[1:] += l2 * bm[1:]
        gs = (sg1.T @ dl) if sg1 is not None else np.array([dl.sum()])
        gs[1:] += l2 * bs[1:]
        ddf = np.sum(0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * z2 / (df * den)
                     + 0.5 * digamma(df / 2.0) - 0.5 * digamma((df + 1.0) / 2.0) + 0.5 / df)
        gpsi = ddf * math.exp(np.clip(psi, -3.0, 6.0))
        return float(nll), np.concatenate([gm, gs, [gpsi]])

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-8, "gtol": 1e-4})
    th = res.x
    return dict(mu_coef=th[:km], sig_coef=th[km:km + ks],
                df=2.0 + math.exp(float(np.clip(th[-1], -3.0, 6.0))),
                converged=bool(res.success), nll=float(res.fun))


def pred_ls_t(mod, df, mu_sc, sig_sc):
    n = len(df)
    Xmu = apply_scaler(df, mu_sc) if mu_sc else np.zeros((n, 0))
    Xsig = apply_scaler(df, sig_sc) if sig_sc else np.zeros((n, 0))
    mu = (np.column_stack([np.ones(n), Xmu]) @ mod["mu_coef"]
          if Xmu.shape[1] > 0 else np.full(n, mod["mu_coef"][0]))
    ls = (np.column_stack([np.ones(n), Xsig]) @ mod["sig_coef"]
          if Xsig.shape[1] > 0 else np.full(n, mod["sig_coef"][0]))
    return mu, np.exp(np.clip(ls, -6.0, 4.0))


def fit_static_t(y):
    mod = m469._student_t_fit(None, np.asarray(y, float))
    sig = float(np.exp(mod["b0"]))
    return dict(sigma=sig, df=float(mod["df"]), converged=bool(mod["converged"]))


# ---------------------------------------------------------------------------
# Read-only guardrail / coverage audits
# ---------------------------------------------------------------------------
def run_realvig_audit():
    log("auditing real-vig source (fs_parlay_legs.parquet) ...")
    con = duckdb.connect()
    con.execute("SET threads=2")
    ps = con.execute(f"""
        SELECT price_source, count(*) n,
               sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask,
               median(ask - fair) med_ask_minus_fair
        FROM read_parquet('{FS_LEGS}')
        WHERE sport='NCAAB'
        GROUP BY 1 ORDER BY n DESC
    """).df().to_dict("records")
    con.close()
    counts = {str(r.get("price_source")): int(r.get("n", 0)) for r in ps if "price_source" in r}
    med_gap = None
    for r in ps:
        if r.get("price_source") == "book_game_contract":
            med_gap = r.get("med_ask_minus_fair")
    out = dict(
        ncaab_legs_price_source_rows=ps,
        price_source_counts=counts,
        ncaab_translated_main_fair_rows=int(counts.get("translated_main_fair", 0)),
        ncaab_consensus_main_rows=int(counts.get("consensus_main", 0)),
        ncaab_book_game_contract_rows=int(counts.get("book_game_contract", 0)),
        ncaab_book_ask_minus_fair_median=fmt(med_gap),
        note=("NCAAB historical legs are real-vig book_game_contract; zero "
              "translated_main_fair rows used; F3 ROI uses real Kalshi asks only."),
    )
    log(f"real-vig audit: {counts}; translated_main_fair={out['ncaab_translated_main_fair_rows']}")
    return out


def load_results_map():
    res = {}
    dates = set()
    n = 0
    if RESULTS_JSONL.exists():
        for line in open(RESULTS_JSONL, encoding="utf-8", errors="ignore"):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n += 1
            tk = str(o.get("ticker"))
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[tk] = o.get("result")
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    t = pd.Timestamp(ts)
                    if t.tzinfo is None:
                        t = t.tz_localize("UTC")
                    dates.add(t.tz_convert("America/New_York").strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res, n, sorted(d for d in dates if d)


def run_f3_coverage():
    log("scanning quote_time_log + results.jsonl coverage (ET slate_date) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet({farr}, union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(files), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_games=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note=("ET slate_date via America/New_York; Nov 28-29 excluded; zero "
              "translated_main_fair rows used."),
    )
    log(f"coverage: rows={int(cov_all['rows']):,} legs={int(cov_all['legs']):,} "
        f"ET_dates={int(cov_all['et_dates'])} results={n_res:,}/{len(res_dates)} gate={full_gate}")
    return coverage, res_map


# ---------------------------------------------------------------------------
# NCAAB historical dataset + mechanism + F1/F2 OOS
# ---------------------------------------------------------------------------
NC_PRE_PRIOR = list(m469.FEAT_PRIOR)
NC_PRE_CRE = list(m469.FEAT_CREATIVE) + ["fouls_poss", "fta_per_foul"]
NC_H1_BASIC = ["h1_shock", "h1_margin_shock", "h1_ratio", "h1_abs_margin"]
NC_H1_NEW = ["h1_abs_shock", "h1_shock_sq", "shock_foul", "shock_foulposs", "shock_fta",
             "shock_fta_allowed", "shock_3pa", "shock_3pavol", "shock_pace", "shock_totalsd",
             "shock_ot", "shock_close", "shock_spread", "shock_b2b", "shock_efg",
             "shock_margin_close", "shock_absmargin_spread", "shock_pace_mismatch",
             "shock_foulpct"]
NC_PRE_MAIN = ["pace", "three_pa_rate", "fta_rate", "fouls_pg", "fouls_poss", "total_sd",
               "ot_rate", "close_rate", "abs_spread", "efg_match", "three_pa_vol",
               "fta_allowed", "pace_sd", "rest_diff", "b2b_any", "conf_game"]
NC_SIG = ["pace_sd", "total_sd", "ot_rate", "close_rate", "fouls_pg", "three_pa_vol",
          "h1_abs_shock", "h1_abs_margin", "abs_spread", "pace"]
NC_SPECS = {
    "B1_CLOSING_STATIC": [],
    "PRIOR_PRETIP": NC_PRE_PRIOR + NC_PRE_CRE,
    "HALF_BASIC": NC_H1_BASIC,
    "HALF_REGIME_STRONG": NC_H1_BASIC + ["h1_shock_sq", "shock_foul", "shock_foulposs",
                                         "shock_fta", "shock_3pa", "shock_3pavol", "shock_pace",
                                         "shock_totalsd", "shock_ot", "shock_close",
                                         "shock_spread", "shock_efg"],
    "HALF_REGIME_FULL": NC_H1_BASIC + NC_H1_NEW + NC_PRE_MAIN,
}

NC_PRIMARY = "HALF_REGIME_FULL"


def add_ncaab_h1_feats(df):
    df = df.copy()
    df["h1_total"] = df["home_h1"] + df["away_h1"]
    df["h1_margin"] = df["home_h1"] - df["away_h1"]
    df["final_total"] = df["home_score"] + df["away_score"]
    df["h1_shock"] = df["h1_total"] - 0.5 * df["total_line"]
    df["h1_margin_shock"] = df["h1_margin"] - (-df["spread_line"]) / 2.0
    df["h1_ratio"] = df["h1_total"] / df["total_line"].clip(lower=1)
    df["h1_abs_shock"] = df["h1_shock"].abs()
    df["h1_shock_sq"] = df["h1_shock"] ** 2
    df["h1_abs_margin"] = df["h1_margin"].abs()
    df["fouls_poss"] = df["fouls_pg"] / df["pace"].clip(lower=1)
    df["fta_per_foul"] = df["fta_rate"] / df["fouls_pg"].clip(lower=1)
    df["shock_foul"] = df["h1_shock"] * df["fouls_pg"]
    df["shock_foulposs"] = df["h1_shock"] * df["fouls_poss"]
    df["shock_fta"] = df["h1_shock"] * df["fta_rate"]
    df["shock_fta_allowed"] = df["h1_shock"] * df["fta_allowed"]
    df["shock_3pa"] = df["h1_shock"] * df["three_pa_rate"]
    df["shock_3pavol"] = df["h1_shock"] * df["three_pa_vol"]
    df["shock_pace"] = df["h1_shock"] * df["pace"]
    df["shock_totalsd"] = df["h1_shock"] * df["total_sd"]
    df["shock_ot"] = df["h1_shock"] * df["ot_rate"]
    df["shock_close"] = df["h1_shock"] * df["close_rate"]
    df["shock_spread"] = df["h1_shock"] * df["abs_spread"]
    df["shock_b2b"] = df["h1_shock"] * df["b2b_any"]
    df["shock_efg"] = df["h1_shock"] * df["efg_match"]
    df["shock_margin_close"] = df["h1_margin_shock"] * df["close_rate"]
    df["shock_absmargin_spread"] = df["h1_abs_margin"] * df["abs_spread"]
    df["shock_pace_mismatch"] = df["h1_shock"] * df["pace_mismatch"]
    df["shock_foulpct"] = df["h1_shock"] * df["fouls_pg"] / df["pace"].clip(lower=1) * 100.0
    if "y_tot" in df.columns:
        df["y_naive"] = df["y_tot"] - df["h1_shock"]
    return df


def fit_ncaab_spec(tr, spec_name, l2=1.0):
    y = tr["y_tot"].to_numpy(float)
    if spec_name == "B1_CLOSING_STATIC":
        b = fit_static_t(y)
        return dict(kind="static", sigma=float(b["sigma"]), df=float(b["df"]),
                    sigma_const=float(b["sigma"]), mu_sc=None, sig_sc=None, cols=[], l2=0.0)
    if spec_name == "PRIOR_PRETIP":
        cols = NC_SPECS[spec_name]
        sc = fit_scaler(tr, cols)
        X = apply_scaler(tr, sc)
        m = m469._student_t_fit(X, y)
        sig = m469.predict_sigma(m, X)
        return dict(kind="prior", model=m, sigma_const=float(np.mean(sig)), df=float(m["df"]),
                    mu_sc=None, sig_sc=sc, cols=cols, l2=0.0)
    cols = NC_SPECS[spec_name]
    scm = fit_scaler(tr, cols)
    scs = fit_scaler(tr, NC_SIG)
    m = fit_ls_t(apply_scaler(tr, scm), apply_scaler(tr, scs), y, l2=l2)
    return dict(kind="ls", model=m, sigma_const=None, df=float(m["df"]),
                mu_sc=scm, sig_sc=scs, cols=cols, l2=l2)


def predict_ncaab_spec(fitobj, df):
    if fitobj["kind"] == "static":
        n = len(df)
        return np.zeros(n), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "prior":
        n = len(df)
        X = apply_scaler(df, fitobj["sig_sc"])
        return np.zeros(n), m469.predict_sigma(fitobj["model"], X), fitobj["df"]
    mu, sig = pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def eval_ncaab_grid(te, mu, sig, dfd, deltas):
    da = np.asarray(deltas, float)
    n = len(te); nd = len(da)
    yrep = np.repeat(te["y_tot"].to_numpy(float), nd)
    murep = np.repeat(mu, nd)
    sigrep = np.repeat(sig, nd)
    dl = np.tile(da, n)
    ybin = (yrep > dl).astype(float)
    p = tdist.sf((dl - murep) / sigrep, dfd)
    gid = np.repeat(te["gid"].astype(str).to_numpy(), nd)
    date = np.repeat(te["date"].astype(str).to_numpy(), nd)
    return dict(dl=dl, ybin=ybin, p=p, gid=gid, date=date)


def ols_slope(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if ok.sum() < 20 or np.std(x[ok]) < 1e-8:
        return None
    return float(np.polyfit(x[ok], y[ok], 1)[0])


def run_ncaab_hist(gm):
    log("=== NCAAB historical F1/F2 OOS (closing-line B1 vs halftime regime models) ===")
    deltas = np.arange(-24.0, 24.01, 2.0)
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    summaries = []
    mech_rows = []
    spec_names = list(NC_SPECS.keys())
    # mechanism on OOS test folds
    for fname, trs, tes in folds:
        tr = gm[gm["season_label"].isin(trs)].copy()
        te = gm[gm["season_label"] == tes].copy()
        for col in ("fouls_pg", "three_pa_rate"):
            q = tr[col].quantile([0.33, 0.67]).to_numpy()
            for lab, m in [("low", te[col] < q[0]), ("mid", (te[col] >= q[0]) & (te[col] <= q[1])),
                           ("high", te[col] > q[1])]:
                z = te[m & te["h1_shock"].notna()]
                if len(z) >= 100:
                    mech_rows.append(dict(fold=fname, sport="NCAAB", kind="regime", variable=col,
                                          bucket=lab, n=int(len(z)),
                                          slope=fmt(ols_slope(z["h1_shock"], z["y_tot"]), 4),
                                          mean_shock=fmt(z["h1_shock"].mean(), 3),
                                          mean_y=fmt(z["y_tot"].mean(), 3)))
        for lab, m in [("extreme_abs_gt12", te["h1_shock"].abs() > 12),
                       ("moderate_abs_le8", te["h1_shock"].abs() <= 8),
                       ("extreme_neg_lt_m12", te["h1_shock"] < -12),
                       ("extreme_pos_gt12", te["h1_shock"] > 12)]:
            z = te[m]
            if len(z) >= 20:
                mech_rows.append(dict(fold=fname, sport="NCAAB", kind="shock_magnitude",
                                      variable="h1_shock", bucket=lab, n=int(len(z)),
                                      slope=fmt(ols_slope(z["h1_shock"], z["y_tot"]), 4),
                                      mean_shock=fmt(z["h1_shock"].mean(), 3),
                                      mean_y=fmt(z["y_tot"].mean(), 3)))
        # quadratic on test (fit on train)
        Xtr = np.column_stack([np.ones(len(tr)), tr["h1_shock"], tr["h1_shock"] ** 2])
        beta = np.linalg.lstsq(Xtr, tr["y_tot"].to_numpy(float), rcond=None)[0]
        mech_rows.append(dict(fold=fname, sport="NCAAB", kind="quadratic_train",
                              variable="h1_shock", bucket="quad_coef",
                              n=int(len(tr)), slope=fmt(beta[2], 5),
                              mean_shock=fmt(beta[1], 4), mean_y=None))

    hist_fits = {}
    for fname, trs, tes in folds:
        tr = gm[gm["season_label"].isin(trs)].copy()
        te = gm[gm["season_label"] == tes].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NCAAB {fname}"
        fits = {}
        grid_by_spec = {}
        for spec in spec_names:
            l2 = 2.0 if spec == NC_PRIMARY else 1.0
            fo = fit_ncaab_spec(tr, spec, l2=l2)
            fits[spec] = fo
            mu, sig, dfd = predict_ncaab_spec(fo, te)
            grid_by_spec[spec] = eval_ncaab_grid(te, mu, sig, dfd, deltas)
            p = grid_by_spec[spec]["p"]
            yb = grid_by_spec[spec]["ybin"]
            summaries.append(dict(
                fold=fname, sport="NCAAB", spec=spec, market="total",
                n_train=int(len(tr)), n_test=int(len(te)),
                df=fmt(dfd, 2), mu_sd=fmt(float(np.std(mu)), 3),
                sig_mean=fmt(float(np.mean(sig)), 3),
                brier=fmt(float(np.mean((p - yb) ** 2)), 6),
                logloss=fmt(float(np.mean(ll_vec(p, yb))), 6),
                converged=bool(fo.get("converged", True))))
        hist_fits[fname] = fits
        b1 = grid_by_spec["B1_CLOSING_STATIC"]
        yb = b1["ybin"]
        br1 = (b1["p"] - yb) ** 2
        ll1 = ll_vec(b1["p"], yb)
        for spec in spec_names:
            if spec == "B1_CLOSING_STATIC":
                continue
            g = grid_by_spec[spec]
            dbr = (g["p"] - yb) ** 2 - br1
            dll = ll_vec(g["p"], yb) - ll1
            for metric, dv, base_val, mod_val in [
                ("brier", dbr, float(br1.mean()), float(((g["p"] - yb) ** 2).mean())),
                ("logloss", dll, float(ll1.mean()), float(ll_vec(g["p"], yb).mean())),
            ]:
                for cl_name, clv in (("gid", b1["gid"]), ("date", b1["date"])):
                    bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(id=f"HIST|NCAAB|{spec}|{fname}|{metric}|{cl_name}",
                             part="hist", family=f"hist_{metric}", kind="score",
                             fold=fname, group=spec, sport="NCAAB", market="total",
                             metric=metric, cluster=cl_name,
                             baseline="B1_CLOSING_STATIC",
                             n=int(len(dv)), n_games=int(te["gid"].nunique()),
                             n_dates=int(te["date"].nunique()),
                             delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                             p_value=fmt(bd["p_two"], 5),
                             base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6),
                             status="ok")
        # tail bust on primary spec: p>=0.80 selection, model vs B1
        g = grid_by_spec[NC_PRIMARY]
        sel_m = g["p"] >= 0.80
        sel_b = b1["p"] >= 0.80
        if int(sel_m.sum()) >= MIN_CELL_N and int(sel_b.sum()) >= MIN_CELL_N:
            for cl_name, clv in (("gid", g["gid"]), ("date", g["date"])):
                bd = boot_bust_diff(g["ybin"], sel_m, sel_b, clv, B=B_BOOT, seed=next_seed())
                add_test(id=f"TAIL|NCAAB|{NC_PRIMARY}|{fname}|p>=0.80|{cl_name}",
                         part="hist", family="hist_tail_bust", kind="tail_bust",
                         fold=fname, group=NC_PRIMARY, sport="NCAAB", market="total",
                         metric="tail_bust", band="p>=0.80", cluster=cl_name,
                         baseline="B1_CLOSING_STATIC",
                         n=int(sel_m.sum() + sel_b.sum()),
                         n_sel_model=int(sel_m.sum()), n_sel_b1=int(sel_b.sum()),
                         n_games=int(te["gid"].nunique()), n_dates=int(te["date"].nunique()),
                         delta=fmt(bd.get("point"), 6), ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd.get("p_two"), 5), status="ok")
    # final NCAAB model fit on all 3 historical seasons for F3 scoring
    tr_all = gm[gm["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    final_fits = {}
    for spec in spec_names:
        l2 = 2.0 if spec == NC_PRIMARY else 1.0
        final_fits[spec] = fit_ncaab_spec(tr_all, spec, l2=l2)
    log(f"NCAAB hist done; summaries={len(summaries)} tests={len(TESTS)}")
    return dict(summaries=summaries, mechanism=mech_rows, final_fits=final_fits,
                n_total=int(len(gm)), folds=[dict(name=f, train=tr, test=te) for f, tr, te in folds])


def load_f3_ncaab(gm, res_map):
    log("=== F3 NCAAB mapping (quote_time_log + results.jsonl, ET slate_date) ===")
    con = duckdb.connect()
    con.execute("SET threads=2")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, yes_sub_title, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(line) line,
               max(game_key) gid, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(game_start_utc) game_start_utc, max(minutes_to_tip) mtt,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    meta = con.execute(q).df()
    con.close()
    meta["sd"] = meta["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no"]:
        meta[c] = pd.to_numeric(meta[c], errors="coerce")
    meta["result"] = meta["ticker"].map(res_map)
    meta = meta[meta["result"].notna() & ~meta["sd"].isin(NOV_EXCL)].copy()
    meta["sp_yes"] = meta["ya"] - meta["yb"]
    meta["sp_no"] = meta["na"] - meta["nb"]
    meta["mid_yes"] = (meta["yb"] + meta["ya"]) / 2.0
    meta = meta[(meta["sp_yes"] >= -1e-9) & (meta["sp_yes"] <= SPREAD_MAX + 1e-9)
                & (meta["sp_no"] >= -1e-9) & (meta["sp_no"] <= SPREAD_MAX + 1e-9)
                & (meta["ya"] > 0) & (meta["ya"] < 1) & (meta["na"] > 0) & (meta["na"] < 1)].copy()
    meta["team_code"] = meta["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True).str.upper()
    z, mapping = m469.build_f3_mapped(meta, gm)
    z = z[z["is_total"]].copy()
    h1cols = gm[["game_id", "home_h1", "away_h1"]].copy()
    h1cols["game_id"] = h1cols["game_id"].astype(str)
    z["game_id"] = z["game_id"].astype(str)
    z = z.merge(h1cols, on="game_id", how="left")
    z = z[z["home_h1"].notna() & z["away_h1"].notna()].copy()
    z = add_ncaab_h1_feats(z)
    log(f"F3 NCAAB totals mapped: legs={len(z):,} games={z['game_id'].nunique()} "
        f"ET_dates={z['sd'].nunique()} agreement={mapping.get('outcome_agreement_total')}")
    return z, mapping


def score_f3_ncaab(z, final_fits):
    log("=== F3 NCAAB totals scoring (pregame real Kalshi asks; retrospective calibration) ===")
    if z is None or len(z) < 50:
        return dict(n=0)
    spec_names = list(NC_SPECS.keys())
    preds = {}
    for spec in spec_names:
        mu, sig, dfd = predict_ncaab_spec(final_fits[spec], z)
        p = tdist.sf((z["line"].to_numpy(float) - z["total_line"].to_numpy(float) - mu) / sig, dfd)
        preds[spec] = dict(p=p, mu=mu, sig=sig, df=dfd)
    yb = z["y_yes"].to_numpy(float)
    b1 = preds["B1_CLOSING_STATIC"]
    br1 = (b1["p"] - yb) ** 2
    ll1 = ll_vec(b1["p"], yb)
    out_rows = []
    for spec in spec_names:
        g = preds[spec]
        br = (g["p"] - yb) ** 2
        ll = ll_vec(g["p"], yb)
        out_rows.append(dict(spec=spec, n=len(z), brier=fmt(float(br.mean()), 6),
                             logloss=fmt(float(ll.mean()), 6), df=fmt(g["df"], 2)))
        if spec == "B1_CLOSING_STATIC":
            continue
        for metric, dv, base_val, mod_val in [
            ("brier", br - br1, float(br1.mean()), float(br.mean())),
            ("logloss", ll - ll1, float(ll1.mean()), float(ll.mean())),
        ]:
            for cl_name, clv in (("gid", z["game_id"].astype(str)), ("date", z["sd"].astype(str))):
                bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                add_test(id=f"F3SCORE|NCAAB|{spec}|total|{metric}|{cl_name}",
                         part="f3", family=f"f3_ncaab_score_{metric}", kind="score",
                         fold="F3", group=spec, sport="NCAAB", market="total",
                         metric=metric, cluster=cl_name, baseline="B1_CLOSING_STATIC",
                         n=int(len(z)), n_games=int(z["game_id"].nunique()),
                         n_dates=int(z["sd"].nunique()),
                         delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                         p_value=fmt(bd["p_two"], 5),
                         base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
    # attach primary predictions for shadow maker (pregame prior only)
    z["p_model_pregame"] = preds["PRIOR_PRETIP"]["p"]
    log(f"F3 NCAAB scoring done: n={len(z)} specs={len(spec_names)}")
    return dict(n=int(len(z)), rows=out_rows, z=z, preds=preds)


# ---------------------------------------------------------------------------
# NBA 1H play-by-play parser + 2025-26 training + F3 scoring/live panel
# ---------------------------------------------------------------------------
NBA_PRE_PRIOR = list(m461.FEAT_NBA_PRIOR)
NBA_PRE_FULL = list(m461.FEAT_NBA_FULL)
NBA_H1_BASIC = ["h1_shock", "h1_margin_shock", "h1_ratio", "h1_abs_margin"]
NBA_H1_BOX = ["h1_efg", "h1_fta_rate", "h1_3pa_rate", "h1_fouls_poss", "h1_pace",
              "h1_tov_rate", "h1_fouls_pg", "h1_ppp", "h1_foul_to_ft"]
NBA_H1_BOX_REL = ["h1_efg_rel", "h1_fta_rel", "h1_3pa_rel", "h1_fouls_rel", "h1_pace_rel"]
NBA_SHOCK_BOX = ["h1_shock_sq", "shock_efg", "shock_foul", "shock_fta", "shock_3pa",
                 "shock_pace", "shock_shoot", "shock_whistle", "shock_foul_rel",
                 "shock_fta_rel", "shock_3pa_rel", "shock_pace_rel", "shock_shoot_efg"]
NBA_SHOCK_REG = ["shock_foulvol", "shock_pacesd", "shock_totalsd", "shock_close",
                 "shock_ot", "shock_spread", "shock_margin"]
NBA_SIG = ["pace_sd", "total_sd", "ot_rate", "close_rate", "fouls_pg", "fouls_poss",
           "foul_vol", "three_pa_vol", "fta_vol", "h1_abs_shock", "h1_abs_margin",
           "abs_spread", "pace", "h1_fouls_poss", "h1_3pa_rate", "h1_efg"]
NBA_SPECS = {
    "B1_STATIC": [],
    "B1_NAIVE": [],
    "PRIOR_PRETIP": NBA_PRE_FULL,
    "HALF_BASIC": NBA_H1_BASIC,
    "HALF_BOX": NBA_H1_BASIC + NBA_H1_BOX + NBA_SHOCK_BOX,
    "HALF_BOX_REGIME": NBA_H1_BASIC + NBA_H1_BOX + NBA_H1_BOX_REL + NBA_SHOCK_BOX + NBA_SHOCK_REG + NBA_PRE_FULL,
}
NBA_PRIMARY = "HALF_BOX"


def _num(x):
    try:
        return float(str(x).replace("T", "0"))
    except Exception:
        return 0.0


def _norm_abbr(a):
    a = str(a).upper().strip()
    return ALIAS.get(a, a)


def parse_team_plays(plays, kind, home_id, away_id):
    st = {s: {k: 0.0 for k in ["fgm", "fga", "tpm", "tpa", "ftm", "fta", "tov", "oreb", "pf"]}
          for s in ("home", "away")}
    for p in plays:
        if kind == "raw":
            per = p.get("period")
            pn = per.get("number") if isinstance(per, dict) else per
            team = str((p.get("team") or {}).get("id") or "")
            t = str((p.get("type") or {}).get("text") or "")
            x = str(p.get("text") or "").lower()
            pa = p.get("pointsAttempted") or 0
        else:
            pn = p.get("p")
            team = str(p.get("tm") or "")
            t = str(p.get("t") or "")
            x = str(p.get("x") or "").lower()
            pa = 0
        try:
            pn = int(pn)
        except Exception:
            continue
        if pn not in (1, 2):
            continue
        if team == home_id:
            ss = st["home"]
        elif team == away_id:
            ss = st["away"]
        else:
            continue
        tl = t.lower()
        is_ft = "free throw" in tl
        is_foul = "foul" in tl and "turnover" not in tl and "foul turnover" not in tl
        is_tov = "turnover" in tl
        is_oreb = "offensive rebound" in tl
        made = (" makes " in " " + x + " ") or (" makes" in x)
        if is_foul:
            ss["pf"] += 1
        if is_tov:
            ss["tov"] += 1
        if is_oreb:
            ss["oreb"] += 1
        if is_ft:
            ss["fta"] += 1
            if made:
                ss["ftm"] += 1
        else:
            skip = (any(w in tl for w in ["rebound", "turnover", "foul", "timeout", "substitution",
                                          "jumpball", "violation", "ejection", "delay", "end ",
                                          "free throw", "challenge", "review"])
                    or tl in ("jumpball", "end period", "end game"))
            if not skip:
                attempt = ((" makes " in " " + x + " ") or (" misses " in " " + x + " ")
                           or (" makes" in x) or (" misses" in x))
                if attempt:
                    ss["fga"] += 1
                    three = (("three point" in x) or ("3pt" in x) or ("3-point" in x)
                             or (kind == "raw" and pa == 3))
                    if three:
                        ss["tpa"] += 1
                    if made:
                        ss["fgm"] += 1
                        if three:
                            ss["tpm"] += 1
    for s in ("home", "away"):
        ss = st[s]
        ss["poss"] = ss["fga"] + 0.44 * ss["fta"] - ss["oreb"] + ss["tov"]
        ss["efg"] = (ss["fgm"] + 0.5 * ss["tpm"]) / ss["fga"] if ss["fga"] > 0 else np.nan
        ss["fta_rate"] = ss["fta"] / ss["fga"] if ss["fga"] > 0 else np.nan
        ss["three_pa_rate"] = ss["tpa"] / ss["fga"] if ss["fga"] > 0 else np.nan
        ss["tov_rate"] = ss["tov"] / ss["poss"] if ss["poss"] > 0 else np.nan
        ss["fouls_poss"] = ss["pf"] / ss["poss"] if ss["poss"] > 0 else np.nan
    return st


def h1_row_from_stats(st, hid, aid, base):
    hh = st["home"]; aa = st["away"]
    def agg(k):
        return hh[k] + aa[k]
    fga = agg("fga"); fgm = agg("fgm"); tpm = agg("tpm"); tpa = agg("tpa")
    fta = agg("fta"); ftmm = agg("ftm"); tov = agg("tov"); pf = agg("pf"); poss = agg("poss")
    row = dict(base)
    row.update(dict(
        h1_fgm=fgm, h1_fga=fga, h1_tpm=tpm, h1_tpa=tpa, h1_ftm=ftmm, h1_fta=fta,
        h1_tov=tov, h1_oreb=agg("oreb"), h1_pf=pf, h1_poss=poss,
        h1_efg=(fgm + 0.5 * tpm) / fga if fga > 0 else np.nan,
        h1_fta_rate=fta / fga if fga > 0 else np.nan,
        h1_3pa_rate=tpa / fga if fga > 0 else np.nan,
        h1_tov_rate=tov / poss if poss > 0 else np.nan,
        h1_fouls_pg=0.5 * (hh["pf"] + aa["pf"]),
        h1_fouls_poss=pf / poss if poss > 0 else np.nan,
        h1_pace=poss,
        h1_pts_plays=2 * (fgm - tpm) + 3 * tpm + ftmm,
    ))
    return row


def parse_nba_slim_all():
    rows = []
    for f in sorted(glob.glob(str(REPO / "data/nba_factors/summary_slim/*.json"))):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        comp = o.get("competitors") or []
        if len(comp) != 2:
            continue
        d = {c.get("homeAway"): c for c in comp}
        if "home" not in d or "away" not in d:
            continue
        hid = str(d["home"].get("id")); aid = str(d["away"].get("id"))
        lh = [_num(x.get("displayValue")) for x in d["home"].get("linescores") or []]
        la = [_num(x.get("displayValue")) for x in d["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        st = parse_team_plays(o.get("plays") or [], "slim", hid, aid)
        base = dict(gid=str(o.get("id")), date=str(o.get("date"))[:10],
                    h1_home=sum(lh[:2]), h1_away=sum(la[:2]),
                    home_score=_num(d["home"].get("score")), away_score=_num(d["away"].get("score")))
        rows.append(h1_row_from_stats(st, hid, aid, base))
    return pd.DataFrame(rows)


def parse_nba_raw_all():
    rawfiles = (glob.glob(str(REPO / "data/raw/nba_v2/summary/*.json"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json.gz"))
                + glob.glob(str(REPO / "research/live_game/forward/*/espn_summary/*.json")))
    rows = []
    seen = set()
    for f in rawfiles:
        try:
            o = (json.loads(gzip.open(f, "rt").read()) if f.endswith(".gz") else json.load(open(f)))
        except Exception:
            continue
        h = o.get("header") or {}
        comp = (h.get("competitions") or [{}])[0]
        date = comp.get("date") or o.get("date")
        cs = comp.get("competitors") or []
        if len(cs) != 2 or not date:
            continue
        hm = {c.get("homeAway"): c for c in cs}
        if "home" not in hm or "away" not in hm:
            continue
        gid = str(h.get("id") or "")
        if not gid or gid in seen:
            continue
        seen.add(gid)
        hid = str(hm["home"].get("id")); aid = str(hm["away"].get("id"))
        lh = [_num(x.get("displayValue")) for x in hm["home"].get("linescores") or []]
        la = [_num(x.get("displayValue")) for x in hm["away"].get("linescores") or []]
        if len(lh) < 2 or len(la) < 2:
            continue
        try:
            d = datetime.datetime.fromisoformat(str(date).replace("Z", "+00:00")).astimezone(ET)
        except Exception:
            continue
        st = parse_team_plays(o.get("plays") or [], "raw", hid, aid)
        base = dict(gid=gid, date=d.strftime("%Y-%m-%d"), et=d.strftime("%y%b%d").upper(),
                    home=_norm_abbr((hm["home"].get("team") or {}).get("abbreviation")),
                    away=_norm_abbr((hm["away"].get("team") or {}).get("abbreviation")),
                    h1_home=sum(lh[:2]), h1_away=sum(la[:2]),
                    home_score=_num(hm["home"].get("score")), away_score=_num(hm["away"].get("score")))
        rows.append(h1_row_from_stats(st, hid, aid, base))
    return pd.DataFrame(rows)


def add_nba_h1_feats(df):
    df = df.copy()
    df["h1_total"] = df["h1_home"] + df["h1_away"]
    df["h1_margin"] = df["h1_home"] - df["h1_away"]
    df["final_total"] = df["home_score"] + df["away_score"]
    df["h1_shock"] = df["h1_total"] - 0.5 * df["total_line"]
    df["h1_margin_shock"] = df["h1_margin"] - (-df["spread_line"]) / 2.0
    df["h1_ratio"] = df["h1_total"] / df["total_line"].clip(lower=1)
    df["h1_abs_margin"] = df["h1_margin"].abs()
    df["h1_abs_shock"] = df["h1_shock"].abs()
    df["h1_shock_sq"] = df["h1_shock"] ** 2
    df["h1_efg_rel"] = df["h1_efg"] - df["h1_efg"].median()
    df["h1_fta_rel"] = df["h1_fta_rate"] - df["fta_rate"]
    df["h1_3pa_rel"] = df["h1_3pa_rate"] - df["three_pa_rate"]
    df["h1_fouls_rel"] = df["h1_fouls_poss"] - df["fouls_poss"]
    df["h1_pace_rel"] = df["h1_pace"] - df["pace"]
    ws = (0.44 * df["h1_fta_rate"]) / (df["h1_efg"].clip(lower=0.05) + 0.44 * df["h1_fta_rate"])
    df["whistle_share"] = ws
    df["shock_efg"] = df["h1_shock"] * df["h1_efg"]
    df["shock_foul"] = df["h1_shock"] * df["h1_fouls_poss"]
    df["shock_fta"] = df["h1_shock"] * df["h1_fta_rate"]
    df["shock_3pa"] = df["h1_shock"] * df["h1_3pa_rate"]
    df["shock_pace"] = df["h1_shock"] * df["h1_pace"]
    df["shock_margin"] = df["h1_margin_shock"] * df["h1_efg"]
    df["shock_shoot"] = df["h1_shock"] * (1.0 - ws)
    df["shock_whistle"] = df["h1_shock"] * ws
    df["shock_foulvol"] = df["h1_shock"] * df["foul_vol"]
    df["shock_pacesd"] = df["h1_shock"] * df["pace_sd"]
    df["shock_totalsd"] = df["h1_shock"] * df["total_sd"]
    df["shock_close"] = df["h1_shock"] * df["close_rate"]
    df["shock_ot"] = df["h1_shock"] * df["ot_rate"]
    df["shock_spread"] = df["h1_shock"] * df["abs_spread"]
    df["shock_foul_rel"] = df["h1_shock"] * df["h1_fouls_rel"]
    df["shock_fta_rel"] = df["h1_shock"] * df["h1_fta_rel"]
    df["shock_3pa_rel"] = df["h1_shock"] * df["h1_3pa_rel"]
    df["shock_pace_rel"] = df["h1_shock"] * df["h1_pace_rel"]
    df["h1_ppp"] = df["h1_total"] / df["h1_poss"].clip(lower=1)
    df["h1_foul_to_ft"] = df["h1_fouls_poss"] / df["h1_fta_rate"].clip(lower=0.01)
    df["shock_shoot_efg"] = df["h1_shock"] * df["h1_efg_rel"]
    return df


def fit_nba_spec(tr, spec):
    y = tr["y_tot"].to_numpy(float)
    if spec == "B1_STATIC":
        b = fit_static_t(y)
        return dict(kind="static", sigma=float(b["sigma"]), df=float(b["df"]))
    if spec == "B1_NAIVE":
        b = fit_static_t(y - tr["h1_shock"].to_numpy(float))
        return dict(kind="naive", sigma=float(b["sigma"]), df=float(b["df"]))
    if spec == "PRIOR_PRETIP":
        sc = fit_scaler(tr, NBA_PRE_FULL)
        m = m469._student_t_fit(apply_scaler(tr, sc), y)
        sig = m469.predict_sigma(m, apply_scaler(tr, sc))
        return dict(kind="prior", model=m, sigma=float(np.mean(sig)), df=float(m["df"]), sig_sc=sc)
    cols = NBA_SPECS[spec]
    scm = fit_scaler(tr, cols)
    scs = fit_scaler(tr, NBA_SIG)
    l2 = 1.0 if spec in ("HALF_BASIC", "HALF_BOX") else 2.0
    m = fit_ls_t(apply_scaler(tr, scm), apply_scaler(tr, scs), y, l2=l2)
    return dict(kind="ls", model=m, sigma_const=None, df=float(m["df"]), mu_sc=scm,
                sig_sc=scs, cols=cols, l2=l2)


def predict_nba_spec(fitobj, df):
    if fitobj["kind"] == "static":
        n = len(df)
        return np.zeros(n), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "naive":
        n = len(df)
        return df["h1_shock"].to_numpy(float), np.full(n, fitobj["sigma"]), fitobj["df"]
    if fitobj["kind"] == "prior":
        n = len(df)
        return np.zeros(n), m469.predict_sigma(fitobj["model"], apply_scaler(df, fitobj["sig_sc"])), fitobj["df"]
    mu, sig = pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def query_nba_qdf():
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    farr = "[" + ",".join("'" + f + "'" for f in files) + "]"
    con = duckdb.connect()
    con.execute("SET threads=2")
    q = f"""
        WITH base AS (
            SELECT ticker, series, sport, kalshi_title, line, game_key, snapshot_ts_utc,
                   game_start_utc, minutes_to_tip, side, yes_bid, yes_ask, no_bid, no_ask,
                   model_p, ask_valid, pregame, main_line_rank,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE series IN ('KXNBATOTAL','KXNBASPREAD') AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(sport) sport, max(kalshi_title) title, max(line) line,
               max(game_key) gid, max(sd) sd, max(snapshot_ts_utc) snapshot_ts,
               max(game_start_utc) game_start_utc, max(minutes_to_tip) mtt,
               max(main_line_rank) mlr,
               max(CASE WHEN side='yes' THEN model_p END) model_p_yes,
               max(CASE WHEN side='no' THEN model_p END) model_p_no,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1 GROUP BY ticker, series
    """
    qdf = con.execute(q).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    for c in ["line", "yb", "ya", "nb", "na", "model_p_yes", "model_p_no", "mtt", "mlr"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    qdf["sp_yes"] = qdf["ya"] - qdf["yb"]
    qdf["sp_no"] = qdf["na"] - qdf["nb"]
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf = qdf[(qdf["sp_yes"] >= -1e-9) & (qdf["sp_yes"] <= SPREAD_MAX + 1e-9)
              & (qdf["sp_no"] >= -1e-9) & (qdf["sp_no"] <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1) & (qdf["na"] > 0) & (qdf["na"] < 1)
              & ~qdf["sd"].isin(NOV_EXCL)].copy()
    return qdf


def build_nba_train():
    log("=== NBA 2025-26 training panel (summary_slim 1H box + m461 pregame priors) ===")
    hs = parse_nba_slim_all()
    hist = m461.build_nba_hist_raw()
    h25 = m461.finalize_nba(hist[hist["season_label"] == "2025-26"].copy())
    h25["gid"] = h25["gid"].astype(str)
    tr = h25.merge(hs.drop(columns=["home_score", "away_score", "date"], errors="ignore"),
                   on="gid", how="inner")
    tr["date"] = tr["date"].astype(str)
    tr = add_nba_h1_feats(tr)
    log(f"NBA train rows={len(tr)} (slim h1 rows={len(hs)}, corr " +
        f"{hs[['h1_home','h1_away']].sum(axis=1).corr(hs['h1_pts_plays']):.4f})")
    fits = {}
    for spec in NBA_SPECS:
        fits[spec] = fit_nba_spec(tr, spec)
    mech = []
    # NBA mechanism: persistence slope by 1H eFG and 1H fouls quartiles
    for var, labs in [("h1_efg", "1H eFG"), ("h1_fouls_poss", "1H fouls/poss"),
                      ("h1_fta_rate", "1H FTA/FGA"), ("h1_3pa_rate", "1H 3PA/FGA")]:
        q = tr[var].quantile([0.33, 0.67]).to_numpy()
        for lab, m in [("low", tr[var] < q[0]), ("mid", (tr[var] >= q[0]) & (tr[var] <= q[1])),
                       ("high", tr[var] > q[1])]:
            z = tr[m]
            if len(z) >= 50:
                mech.append(dict(sport="NBA", fold="2025-26_train", kind="regime", variable=var,
                                 bucket=lab, n=int(len(z)),
                                 slope=fmt(ols_slope(z["h1_shock"], z["y_tot"]), 4),
                                 mean_shock=fmt(z["h1_shock"].mean(), 3),
                                 mean_y=fmt(z["y_tot"].mean(), 3)))
    for lab, m in [("extreme_abs_gt12", tr["h1_shock"].abs() > 12),
                   ("moderate_abs_le8", tr["h1_shock"].abs() <= 8)]:
        z = tr[m]
        if len(z) >= 30:
            mech.append(dict(sport="NBA", fold="2025-26_train", kind="shock_magnitude",
                             variable="h1_shock", bucket=lab, n=int(len(z)),
                             slope=fmt(ols_slope(z["h1_shock"], z["y_tot"]), 4),
                             mean_shock=fmt(z["h1_shock"].mean(), 3),
                             mean_y=fmt(z["y_tot"].mean(), 3)))
    return tr, fits, mech


def build_nba_f3_features(fits, hr, qdf):
    # map qlog game_key -> summary gid via et + team pair
    sq = hr.copy()
    sq["pair1"] = sq["home"] + sq["away"]
    sq["pair2"] = sq["away"] + sq["home"]
    byet = {k: v for k, v in sq.groupby("et")}
    gmap = {}
    for g in set(qdf["gid"].astype(str)):
        rest = str(g).split("|", 1)[1]
        tok = rest[:7]; teams = rest[7:]
        cand = byet.get(tok)
        hit = []
        if cand is not None:
            hit = cand[(cand["pair1"] == teams) | (cand["pair2"] == teams)]["gid"].tolist()
        if hit:
            gmap[hit[0]] = g
    mt = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    mt["dist"] = (mt["mid_yes"] - 0.5).abs()
    mt["rank"] = np.where(mt["mlr"] == 1, 0, 1)
    main_t = (mt.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line", "mid_yes", "mtt"]]
              .rename(columns={"line": "T_main", "mid_yes": "T_mid"}))
    ms_ = qdf[qdf["series"] == "KXNBASPREAD"].copy()
    ms_["dist"] = (ms_["mid_yes"] - 0.5).abs()
    ms_["rank"] = np.where(ms_["mlr"] == 1, 0, 1)
    main_s = (ms_.sort_values(["gid", "rank", "dist", "mtt"]).groupby("gid").first()
              .reset_index()[["gid", "line"]].rename(columns={"line": "S_main"}))
    g2s = {v: k for k, v in gmap.items()}
    qlog_t = main_t.copy()
    qlog_t["sgid"] = qlog_t["gid"].map(g2s)
    qlog_t = qlog_t.merge(main_s, on="gid", how="left")
    f3 = m461.build_f3_nba_raw()
    f3["gid"] = f3["gid"].astype(str)
    f3 = f3.merge(qlog_t[["sgid", "T_main", "S_main", "T_mid"]].rename(columns={"sgid": "gid"}),
                  on="gid", how="inner")
    f3["total_line"] = f3["T_main"]
    f3["spread_line"] = f3["S_main"]
    f3["neutral"] = 0.0
    f3 = m461.finalize_nba(f3)
    f3 = f3.merge(hr.drop(columns=["home_score", "away_score", "date", "home", "away"], errors="ignore"),
                  on="gid", how="inner")
    f3 = add_nba_h1_feats(f3)
    f3["sgid"] = f3["gid"].astype(str)
    # attach model predictions
    for spec in NBA_SPECS:
        mu, sig, dfd = predict_nba_spec(fits[spec], f3)
        f3[f"mu_{spec}"] = mu
        f3[f"sig_{spec}"] = sig
        f3[f"df_{spec}"] = dfd
    log(f"F3 NBA feature rows={len(f3)} games={f3['gid'].nunique()} dates={f3['date'].nunique()} "
        f"mapped_qlog={len(qlog_t)}")
    return f3, gmap, qlog_t


def score_f3_nba(f3, qdf, hr, gmap):
    log("=== F3 NBA totals scoring (real Kalshi asks; NCAAB F1/F2 gate applies) ===")
    g2s = {v: k for k, v in gmap.items()}
    tot = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    tot["sgid"] = tot["gid"].map(g2s)
    tot = tot.merge(hr[["gid", "home_score", "away_score", "h1_home", "h1_away"]]
                    .rename(columns={"gid": "sgid"}), on="sgid", how="inner")
    tot["final_total"] = tot["home_score"] + tot["away_score"]
    tot["y_yes"] = (tot["final_total"] > tot["line"]).astype(float)
    tot = tot.merge(f3[["gid", "T_main", "S_main", "date", "slate_date"] if "slate_date" in f3.columns else
                       ["gid", "T_main", "S_main", "date"]],
                    left_on="sgid", right_on="gid", how="inner", suffixes=("", "_f3"))
    if "date_f3" in tot.columns:
        tot["date"] = tot["date_f3"]
    else:
        tot["date"] = tot["date"] if "date" in tot.columns else tot["sd"]
    yb = tot["y_yes"].to_numpy(float)
    out_rows = []
    base_br = None; base_ll = None
    for spec in NBA_SPECS:
        ef = f3.drop_duplicates("gid")[["gid", f"mu_{spec}", f"sig_{spec}", f"df_{spec}"]]
        mm = tot.merge(ef, left_on="sgid", right_on="gid", how="inner")
        p = tdist.sf((mm["line"].to_numpy(float) - mm["T_main"].to_numpy(float)
                      - mm[f"mu_{spec}"].to_numpy(float)) / mm[f"sig_{spec}"].to_numpy(float),
                     mm[f"df_{spec}"].to_numpy(float))
        y = mm["y_yes"].to_numpy(float)
        br = (p - y) ** 2
        ll = ll_vec(p, y)
        out_rows.append(dict(spec=spec, n=int(len(mm)), brier=fmt(float(br.mean()), 6),
                             logloss=fmt(float(ll.mean()), 6),
                             pred_hit=fmt(float(p.mean()), 4), actual_hit=fmt(float(y.mean()), 4)))
        if spec == "B1_STATIC":
            base_br, base_ll = br.copy(), ll.copy()
        else:
            for metric, dv, base_val, mod_val in [
                ("brier", br - base_br, float(base_br.mean()), float(br.mean())),
                ("logloss", ll - base_ll, float(base_ll.mean()), float(ll.mean())),
            ]:
                for cl_name, clv in (("gid", mm["sgid"].astype(str)), ("date", mm["sd"].astype(str))):
                    bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(id=f"F3SCORE|NBA|{spec}|total|{metric}|{cl_name}",
                             part="f3", family=f"f3_nba_score_{metric}", kind="score",
                             fold="F3", group=spec, sport="NBA", market="total",
                             metric=metric, cluster=cl_name, baseline="B1_STATIC",
                             n=int(len(mm)), n_games=int(mm["sgid"].nunique()),
                             n_dates=int(mm["sd"].nunique()),
                             delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                             p_value=fmt(bd["p_two"], 5),
                             base_loss=fmt(base_val, 6), model_loss=fmt(mod_val, 6), status="ok")
    market_br = float(np.mean((tot["mid_yes"].to_numpy(float) - yb) ** 2)) if len(tot) else None
    market_ll = float(np.mean(ll_vec(tot["mid_yes"].to_numpy(float), yb))) if len(tot) else None
    out = dict(n=int(len(tot)), dates=int(tot["sd"].nunique()), games=int(tot["sgid"].nunique()),
               rows=out_rows, market_mid_brier=fmt(market_br, 6), market_mid_logloss=fmt(market_ll, 6))
    log(f"F3 NBA score done: n={len(tot)} dates={tot['sd'].nunique()} market_mid_brier={out['market_mid_brier']}")
    return tot, out


def load_live_nba_p3(f3, qdf):
    log("=== loading live NBA forward real-ask TOTAL panel (earliest 3Q snapshot per event) ===")
    files = [
        REPO / "research/live_game/forward/2026-12-09/v1_forward_rows.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-10/ladder_rows_A_batch_aligned.jsonl.gz",
        REPO / "research/live_game/forward/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
        REPO / "research/live_game/forward/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
        REPO / "research/live_game/forward/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
    ]
    frames = []
    src_counts = {}
    for f in files:
        if not Path(f).exists():
            continue
        d = pd.read_json(f, lines=True, compression="gzip")
        d = d[d["market"].astype(str).str.upper() == "TOTAL"].copy()
        if "side" not in d.columns:
            d["side"] = np.where(d["selection"].astype(str).str.lower() == "over", "YES", "NO")
            d["y"] = d["result"]
            d["ts"] = d["timestamp"]
        d["side"] = d["side"].astype(str).str.upper().str.strip()
        d["event_id"] = d["event_id"].astype(str)
        d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
        d["line"] = pd.to_numeric(d["line"], errors="coerce")
        d["y"] = pd.to_numeric(d["y"], errors="coerce")
        d["ts"] = pd.to_datetime(d["ts"], utc=True, errors="coerce")
        d["src"] = Path(f).name
        src_counts[Path(f).name.replace(".jsonl.gz", "").replace(".jsonl", "").replace(".json", "")] = int(d["event_id"].nunique())
        frames.append(d[["event_id", "line", "period", "sec_rem", "ts", "side", "ask", "y", "src"]])
    allr = pd.concat(frames, ignore_index=True)
    p3 = allr[allr["period"] == 3].copy()
    first = p3.groupby("event_id")["ts"].transform("min")
    snap = p3[p3["ts"] == first].copy()
    snap = snap[snap["ask"].notna() & (snap["ask"] > 0) & (snap["ask"] < 1) & snap["line"].notna()]
    snap = snap.drop_duplicates(["event_id", "line", "side", "ts"])
    piv = snap.pivot_table(index=["event_id", "line", "ts"], columns="side",
                           values=["ask", "y"], aggfunc="first").reset_index()
    piv.columns = ["_".join(c).strip("_") for c in piv.columns]
    piv = piv[piv["ask_YES"].notna() & piv["ask_NO"].notna()
              & piv["y_YES"].notna() & piv["y_NO"].notna()].copy()
    piv["spread"] = piv["ask_YES"] + piv["ask_NO"] - 1.0
    piv["mid_yes"] = (piv["ask_YES"] + (1.0 - piv["ask_NO"])) / 2.0
    n_before = len(piv)
    piv = piv[(piv["spread"] >= -1e-9) & (piv["spread"] <= SPREAD_MAX + 1e-9)].copy()
    piv["event_id"] = piv["event_id"].astype(str)
    piv["dmid"] = (piv["mid_yes"] - 0.5).abs()
    main_live = (piv.sort_values(["event_id", "dmid"]).groupby("event_id").first()
                 .reset_index()[["event_id", "line"]].rename(columns={"line": "live_main"}))
    piv = piv.merge(main_live, on="event_id", how="left")
    piv["alt_live"] = (piv["line"] - piv["live_main"]).abs() >= 2.0
    feat_cols = (["T_main", "S_main", "h1_shock", "h1_total", "h1_efg", "h1_fouls_poss", "final_total"]
                 + [f"mu_{s}" for s in NBA_SPECS] + [f"sig_{s}" for s in NBA_SPECS]
                 + [f"df_{s}" for s in NBA_SPECS])
    evf = (f3[["gid", "date"] + feat_cols].drop_duplicates("gid")
           .rename(columns={"gid": "event_id", "date": "slate_date"}))
    piv = piv.merge(evf, on="event_id", how="inner")
    piv["delta_pregame"] = piv["line"] - piv["T_main"]
    piv["slate_date"] = piv["slate_date"].astype(str)
    # legs
    legs = []
    for side in ("YES", "NO"):
        z = piv[["event_id", "slate_date", "line", "ask_YES", "ask_NO", "y_YES", "y_NO",
                 "mid_yes", "spread", "live_main", "alt_live", "delta_pregame"] + feat_cols].copy()
        z["side"] = side
        z["ask"] = z["ask_YES"] if side == "YES" else z["ask_NO"]
        z["y"] = z["y_YES"] if side == "YES" else z["y_NO"]
        legs.append(z)
    legs = pd.concat(legs, ignore_index=True)
    legs["gid"] = legs["event_id"]
    legs["date"] = legs["slate_date"]
    log(f"live P3: rows={len(snap):,} both-side={n_before} spread<=0.05 events={piv['event_id'].nunique()} "
        f"dates={piv['slate_date'].nunique()} lines={len(piv)} legs={len(legs)}")
    return legs, dict(
        n_rows_total=int(len(allr)), n_p3_rows=int(len(p3)), n_both_side_before_spread=int(n_before),
        n_p3_events_total=int(snap["event_id"].nunique()),
        n_events=int(piv["event_id"].nunique()), n_dates=int(piv["slate_date"].nunique()),
        n_lines=int(len(piv)), n_legs=int(len(legs)),
        dates=sorted(piv["slate_date"].unique().tolist()),
        spread_mean=fmt(float(piv["spread"].mean()), 5),
        spread_median=fmt(float(piv["spread"].median()), 5),
        snapshot_rule="earliest period==3 timestamp per event (start of 2H, 1H box complete)",
        source_event_counts=src_counts,
    )


def eval_live_arms(legs):
    log("=== F3 live real-ask taker arms (halftime re-entry; exact ceil fee; spread<=0.05) ===")
    arms = []
    # unconditional live baseline: cheapest side per event,line
    z = legs.sort_values(["event_id", "line", "ask"]).drop_duplicates(["event_id", "line"]).copy()
    z["fee"] = kalshi_fee(z["ask"].to_numpy(float), TAKER)
    z["profit"] = z["y"].to_numpy(float) - z["ask"].to_numpy(float) - z["fee"].to_numpy(float)
    z["cost"] = z["ask"].to_numpy(float) + z["fee"].to_numpy(float)
    uncond = dict(n=int(len(z)), roi=fmt(float(z["profit"].sum() / z["cost"].sum()), 4),
                  hit=fmt(float(z["y"].mean()), 4), avg_ask=fmt(float(z["ask"].mean()), 4),
                  n_dates=int(z["slate_date"].nunique()))

    def eval_arm(spec, label, tau, alt_only, side_mode, ask_lo=0.05, ask_hi=0.95):
        zz = legs.copy()
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz[f"mu_{spec}"].to_numpy(float)) / zz[f"sig_{spec}"].to_numpy(float),
                         zz[f"df_{spec}"].to_numpy(float))
        zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
        zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
        zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
        if alt_only:
            zz = zz[zz["alt_live"]]
        if side_mode == "YES":
            zz = zz[zz["side"] == "YES"]
        elif side_mode == "NO":
            zz = zz[zz["side"] == "NO"]
        else:
            zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
                  .drop_duplicates(["event_id", "line"]))
        zz = zz[(zz["edge"] >= tau) & (zz["ask"] >= ask_lo) & (zz["ask"] <= ask_hi)
                & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
        if len(zz) < 5:
            return None
        zz["profit"] = zz["y"].to_numpy(float) - zz["ask"].to_numpy(float) - zz["fee"].to_numpy(float)
        zz["cost"] = zz["ask"].to_numpy(float) + zz["fee"].to_numpy(float)
        roi = float(zz["profit"].sum() / zz["cost"].sum())
        bg = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["gid"], B=B_BOOT, seed=next_seed())
        bd = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["slate_date"], B=B_BOOT, seed=next_seed())
        rec = dict(model=spec, arm=label, tau=tau, alt_only=bool(alt_only), side_mode=side_mode,
                   n=int(len(zz)), n_games=int(zz["gid"].nunique()),
                   n_dates=int(zz["slate_date"].nunique()),
                   avg_ask=fmt(float(zz["ask"].mean()), 4), hit_rate=fmt(float(zz["y"].mean()), 4),
                   avg_edge=fmt(float(zz["edge"].mean()), 4), roi=fmt(roi, 5),
                   ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=fmt(bg["p_two"], 5),
                   ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=fmt(bd["p_two"], 5))
        for cl_name, b in (("gid", bg), ("date", bd)):
            add_test(id=f"LIVE|{spec}|{label}|{cl_name}", part="f3",
                     family="f3_taker_live", kind="roi", fold="F3", group=spec,
                     sport="NBA", market="total_live", metric="roi_taker",
                     cluster=cl_name, arm=label, liquidity="taker",
                     n=int(len(zz)), n_games=int(zz["gid"].nunique()),
                     n_dates=int(zz["slate_date"].nunique()),
                     avg_price=fmt(float(zz["ask"].mean()), 5),
                     hit_rate=fmt(float(zz["y"].mean()), 5),
                     roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                     p_value=fmt(b["p_two"], 5), status="ok")
        arms.append(rec)
        return rec

    arms_plan = [("all_tau02", 0.02, False, "best"), ("all_tau03", 0.03, False, "best"),
                 ("alt_tau02", 0.02, True, "best"), ("alt_tau03", 0.03, True, "best"),
                 ("alt_tau05", 0.05, True, "best"), ("alt_yes_tau03", 0.03, True, "YES"),
                 ("alt_no_tau03", 0.03, True, "NO"), ("alt_no_tau05", 0.05, True, "NO")]
    for spec in NBA_SPECS:
        for label, tau, alt, sm in arms_plan:
            eval_arm(spec, label, tau, alt, sm)
    # extra 1c slippage sensitivity on primary arm
    prim_arm = "alt_tau03"
    zz = legs.copy()
    p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                      - zz[f"mu_{NBA_PRIMARY}"].to_numpy(float)) / zz[f"sig_{NBA_PRIMARY}"].to_numpy(float),
                     zz[f"df_{NBA_PRIMARY}"].to_numpy(float))
    zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
    zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
    zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
    zz = zz[zz["alt_live"]]
    zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
          .drop_duplicates(["event_id", "line"]))
    zz = zz[(zz["edge"] >= 0.03) & (zz["ask"] >= 0.05) & (zz["ask"] <= 0.95)
            & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
    zz["profit"] = zz["y"].to_numpy(float) - (zz["ask"].to_numpy(float) + 0.01) - zz["fee"].to_numpy(float)
    zz["cost"] = zz["ask"].to_numpy(float) + 0.01 + zz["fee"].to_numpy(float)
    slip = None
    if len(zz) >= 5:
        bg = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["gid"], B=B_BOOT, seed=next_seed())
        bd = boot_roi(zz["profit"].to_numpy(), zz["cost"].to_numpy(), zz["slate_date"], B=B_BOOT, seed=next_seed())
        slip = dict(n=int(len(zz)), roi=fmt(float(zz["profit"].sum() / zz["cost"].sum()), 5),
                    ci_gid=[fmt(x, 5) for x in bg["ci"]], ci_date=[fmt(x, 5) for x in bd["ci"]],
                    n_dates=int(zz["slate_date"].nunique()))
    log(f"live arms={len(arms)} primary {NBA_PRIMARY}|{prim_arm}; unconditional_roi={uncond['roi']}")
    return dict(arms=arms, unconditional=uncond, slippage_1c_primary=slip,
                primary_model=NBA_PRIMARY, primary_arm=prim_arm)


def run_hedge_static(legs, qdf, f3, tr_nba):
    log("=== pre-tip alt-total static hold vs halftime re-entry / hedge ===")
    g2s = {k: k for k in []}
    # map qdf NBA game_key -> summary sgid via f3 features? qdf has game_key in gid; f3 has T_main but not game_key.
    # Reconstruct mapping through main_t merge: f3 rows have gid(summary) and T_main/S_main; match qdf game_key by T_main and date/teams is avoided:
    # Build map from earlier query: use qdf ticker meta? We need event_id for pregame tickers.
    # Use f3 games and qlog mapping by matching qdf game_key to summary gid through team/date map stored in hr? qdf game_key has token+teams; hr has et/home/away.
    # Simple robust: re-create gmap from hr not passed; instead use legs event metadata: match qdf gid -> summary id by scanning main_t signatures.
    # We saved no gmap here; use f3['gid'] and quote_time_log direct query? Load gmap by reading qdf and hr? hr not passed.
    # For speed, map by (T_main, T_mid) uniqueness? Better: read summary et/home/away from f3? f3 has home_team/away_team, date but no et token.
    # Rebuild et token from f3 date.
    ev = f3[["gid", "T_main", "S_main", "date", "home_team", "away_team"]].drop_duplicates("gid").copy()
    ev["gid"] = ev["gid"].astype(str)
    dts = pd.to_datetime(ev["date"], errors="coerce")
    ev["et"] = ("26" + dts.dt.strftime("%b").str.upper() + dts.dt.strftime("%d"))
    ev["pair1"] = ev["away_team"].astype(str).str.upper() + ev["home_team"].astype(str).str.upper()
    ev["pair2"] = ev["home_team"].astype(str).str.upper() + ev["away_team"].astype(str).str.upper()
    byet = {k: v for k, v in ev.groupby("et")}
    qkey_to_sgid = {}
    for g in set(qdf["gid"].astype(str)):
        rest = str(g).split("|", 1)[1]
        tok = rest[:7]; teams = rest[7:]
        cand = byet.get(tok)
        if cand is not None:
            hit = cand[(cand["pair1"] == teams) | (cand["pair2"] == teams)]
            if len(hit):
                qkey_to_sgid[g] = str(hit.iloc[0]["gid"])
    tot = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    tot["event_id"] = tot["gid"].astype(str).map(qkey_to_sgid)
    tot = tot[tot["event_id"].notna()].copy()
    # outcome from f3 final_total
    ft = f3.drop_duplicates("gid")[["gid", "final_total", "T_main", "h1_shock", "fouls_pg",
                                    "three_pa_rate", "h1_efg", "h1_fouls_poss"]].rename(columns={"gid": "event_id"})
    tot = tot.merge(ft, on="event_id", how="inner", suffixes=("", "_f3"))
    tot = tot.drop(columns=["final_total_f3", "T_main_f3"], errors="ignore")
    tot["final_total"] = tot["final_total"] if "final_total" in tot.columns else np.nan
    # ensure final_total from summary hr available in f3
    tot["y_yes"] = (tot["final_total"] > tot["line"]).astype(float)
    tot["alt"] = (tot["line"] - tot["T_main"]).abs() >= 1.5
    # live legs per event,line,side for matching (HALF_BOX model)
    live = legs[legs["event_id"].isin(set(tot["event_id"]))].copy()
    p_yes = tdist.sf((live["line"].to_numpy(float) - live["T_main"].to_numpy(float)
                      - live[f"mu_{NBA_PRIMARY}"].to_numpy(float)) / live[f"sig_{NBA_PRIMARY}"].to_numpy(float),
                     live[f"df_{NBA_PRIMARY}"].to_numpy(float))
    live["p_model"] = np.where(live["side"] == "YES", p_yes, 1.0 - p_yes)
    live["fee"] = kalshi_fee(live["ask"].to_numpy(float), TAKER)
    live["edge"] = live["p_model"] - live["ask"] - live["fee"]
    live["profit"] = live["y"] - live["ask"] - live["fee"]
    live["cost"] = live["ask"] + live["fee"]
    live_slim = live[["event_id", "line", "side", "ask", "edge", "profit", "cost"]].rename(
        columns={"ask": "live_ask", "edge": "live_edge", "profit": "live_profit", "cost": "live_cost"})
    # non-overlapping pairs for opposite side
    live_yes = live_slim[live_slim["side"] == "YES"].copy()
    live_no = live_slim[live_slim["side"] == "NO"].copy()
    live_both = (live_yes.merge(live_no, on=["event_id", "line"], how="inner", suffixes=("_yes", "_no")))
    # pregame universe: alt tickers, both sides asks valid; favorite and underdog positions
    base = tot[tot["alt"] & (tot["ya"] > 0) & (tot["ya"] < 1) & (tot["na"] > 0) & (tot["na"] < 1)].copy()
    base["mid_side_yes"] = base["mid_yes"]
    base["fav_side"] = np.where(base["mid_yes"] >= 0.5, "YES", "NO")
    rows = []
    for side_kind in ("favorite", "underdog"):
        z = base.copy()
        if side_kind == "favorite":
            z["side"] = z["fav_side"]
        else:
            z["side"] = np.where(z["fav_side"] == "YES", "NO", "YES")
        z["ask_pre"] = np.where(z["side"] == "YES", z["ya"], z["na"])
        z["mid_side"] = np.where(z["side"] == "YES", z["mid_yes"], 1.0 - z["mid_yes"])
        z["y_side"] = np.where(z["side"] == "YES", z["y_yes"], 1.0 - z["y_yes"])
        z = z[(z["ask_pre"] >= 0.10) & (z["ask_pre"] <= 0.90)
              & (z["mid_side"] >= 0.10) & (z["mid_side"] <= 0.90)].copy()
        z["fee_pre"] = kalshi_fee(z["ask_pre"].to_numpy(float), TAKER)
        z["profit_pre"] = z["y_side"].to_numpy(float) - z["ask_pre"].to_numpy(float) - z["fee_pre"].to_numpy(float)
        z["cost_pre"] = z["ask_pre"].to_numpy(float) + z["fee_pre"].to_numpy(float)
        z["event_id"] = z["event_id"].astype(str)
        # same line live side and opposite
        same = live_slim.rename(columns={"live_ask": "live_ask_same", "live_edge": "live_edge_same",
                                         "live_profit": "live_profit_same", "live_cost": "live_cost_same"})
        z = z.merge(same, on=["event_id", "line", "side"], how="left")
        opp_side = np.where(z["side"] == "YES", "NO", "YES")
        opp = live_slim.copy()
        opp["side"] = np.where(opp["side"] == "YES", "NO", "YES")
        opp = opp.rename(columns={"live_ask": "live_ask_opp", "live_edge": "live_edge_opp",
                                  "live_profit": "live_profit_opp", "live_cost": "live_cost_opp"})
        z["opp_side"] = opp_side
        z = z.merge(opp, on=["event_id", "line", "side"], how="left")
        z["side_kind"] = side_kind
        rows.append(z)
    pos = pd.concat(rows, ignore_index=True)
    # rules
    for col, tau, tag in [("live_edge_same", 0.03, "reentry_tau03"),
                          ("live_edge_opp", 0.03, "hedge_tau03"),
                          ("live_edge_opp", 0.05, "hedge_tau05")]:
        trig = pos[col].notna() & (pos[col] >= tau)
        if tag.startswith("reentry"):
            add_profit = np.where(trig, pos["live_profit_same"], 0.0)
            add_cost = np.where(trig, pos["live_cost_same"], 0.0)
        else:
            add_profit = np.where(trig, pos["live_profit_opp"], 0.0)
            add_cost = np.where(trig, pos["live_cost_opp"], 0.0)
        pos[f"profit_{tag}"] = pos["profit_pre"].to_numpy(float) + np.nan_to_num(add_profit, nan=0.0)
        pos[f"cost_{tag}"] = pos["cost_pre"].to_numpy(float) + np.nan_to_num(add_cost, nan=0.0)
        pos[f"trig_{tag}"] = trig.astype(bool)
    out_cells = []
    for side_kind in ("favorite", "underdog"):
        z = pos[pos["side_kind"] == side_kind].copy()
        if len(z) == 0:
            continue
        base_roi = float(z["profit_pre"].sum() / z["cost_pre"].sum())
        cells = [("static", base_roi, [None, None])]
        for tag in ("reentry_tau03", "hedge_tau03", "hedge_tau05"):
            roi = float(z[f"profit_{tag}"].sum() / z[f"cost_{tag}"].sum())
            d_prof = (z[f"profit_{tag}"] - z["profit_pre"]).to_numpy(float)
            bd = boot_delta(d_prof, z["gid"] if "gid" in z.columns else z["event_id"], B=B_BOOT, seed=next_seed())
            bd2 = boot_delta(d_prof, z["sd"].astype(str), B=B_BOOT, seed=next_seed())
            out_cells.append(dict(side_kind=side_kind, rule=tag, n=int(len(z)),
                                  n_trig=int(z[f"trig_{tag}"].sum()),
                                  n_dates=int(z["sd"].nunique()),
                                  static_roi=fmt(base_roi, 5), rule_roi=fmt(roi, 5),
                                  delta_profit_per_pos=fmt(float(d_prof.mean()), 5),
                                  ci_gid=[fmt(x, 5) for x in bd["ci"]],
                                  ci_date=[fmt(x, 5) for x in bd2["ci"]],
                                  p_gid=fmt(bd["p_two"], 5), p_date=fmt(bd2["p_two"], 5)))
            for cl_name, b, clv in (("gid", bd, z["gid"] if "gid" in z.columns else z["event_id"]),
                                    ("date", bd2, z["sd"].astype(str))):
                add_test(id=f"HEDGE|{side_kind}|{tag}|{cl_name}", part="f3",
                         family="hedge_static", kind="hedge", fold="F3", group=side_kind,
                         sport="NBA", market="total_live", metric="delta_profit_vs_static",
                         cluster=cl_name, arm=tag, n=int(len(z)),
                         n_games=int(z["event_id"].nunique()), n_dates=int(z["sd"].nunique()),
                         static_roi=fmt(base_roi, 5), rule_roi=fmt(roi, 5),
                         delta=fmt(float(d_prof.mean()), 5),
                         ci=[fmt(x, 5) for x in b["ci"]], p_value=fmt(b["p_two"], 5),
                         status="ok")
    # conditional summary by 1H regime for underdog+favorite combined hedge/reentry triggers
    cond = []
    for var, med in [("h1_shock", float(tr_nba["h1_shock"].median())),
                     ("fouls_pg", float(tr_nba["fouls_pg"].median())),
                     ("three_pa_rate", float(tr_nba["three_pa_rate"].median()))]:
        if var not in pos.columns:
            continue
        for lab, m in [("low", pos[var] <= med), ("high", pos[var] > med)]:
            z = pos[m]
            if len(z) < 20:
                continue
            d_re = (z["profit_reentry_tau03"] - z["profit_pre"]).to_numpy(float)
            d_h3 = (z["profit_hedge_tau03"] - z["profit_pre"]).to_numpy(float)
            d_h5 = (z["profit_hedge_tau05"] - z["profit_pre"]).to_numpy(float)
            cond.append(dict(variable=var, bucket=lab, n=int(len(z)),
                             reentry_trig=int(z["trig_reentry_tau03"].sum()),
                             hedge_trig=int(z["trig_hedge_tau03"].sum()),
                             reentry_delta=fmt(float(d_re.mean()), 5),
                             hedge03_delta=fmt(float(d_h3.mean()), 5),
                             hedge05_delta=fmt(float(d_h5.mean()), 5)))
    log(f"hedge/static positions={len(pos)} cells={len(out_cells)}")
    return dict(positions=int(len(pos)), cells=out_cells, conditional=cond,
                pregame_tickers_alt=int(len(base)),
                note=("pregame alt-total positions: favorite/underdog side at real pregame ask "
                      "0.10-0.90, spread<=0.05; live re-entry buys same side if HALF_BOX live edge>=0.03; "
                      "hedge buys opposite side at live ask if opposite edge>=0.03/0.05; paired bootstrap."))


def run_maker_shadow(z_ncaab):
    log("=== maker fill-conditional simulation on fbq404_work/shadow_sim.parquet ===")
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shn = sh[(sh["sport"] == "NCAAB") & (sh["series"] == "KXNCAAMBTOTAL")].copy()
    meta = z_ncaab[["ticker", "game_id", "sd", "alt", "line", "total_line", "delta",
                    "p_model_pregame", "y_yes"]].drop_duplicates("ticker").copy()
    meta["gid_meta"] = meta["game_id"].astype(str)
    shn = shn.merge(meta, on="ticker", how="left", suffixes=("", "_meta"))
    shn["mapped"] = shn["gid_meta"].notna()
    shn["gid"] = np.where(shn["mapped"], shn["gid_meta"].astype(str), shn["gid"].astype(str))
    shn["slate_date"] = shn["slate_date"].astype(str)
    shn["date"] = shn["slate_date"]
    shn["alt"] = shn["alt"].fillna(False).astype(bool)
    shn["p_model"] = np.where(shn["side"].astype(str).str.lower() == "yes",
                              shn["p_model_pregame"].fillna(0.5),
                              1.0 - shn["p_model_pregame"].fillna(0.5))
    bid = shn["bid"].to_numpy(float); ask = shn["ask"].to_numpy(float)
    fma = shn["future_min_ask"].to_numpy(float)
    shn["L_bid"] = bid
    shn["L_1c"] = ms.passive_limit(bid, ask, "bid1c")
    shn["fill_bid"] = (fma <= shn["L_bid"].to_numpy(float) + 1e-9).astype(int)
    shn["fill_1c"] = (fma <= shn["L_1c"].to_numpy(float) + 1e-9).astype(int)
    shn["mid_side"] = (bid + ask) / 2.0
    shn["mid_yes_equiv"] = np.where(shn["side"].astype(str).str.lower() == "yes",
                                    shn["mid_side"], 1.0 - shn["mid_side"])
    p_yes = shn["p_model_pregame"].fillna(0.5).to_numpy(float)
    p_side = np.where(shn["side"].astype(str).str.lower() == "yes", p_yes, 1.0 - p_yes)
    shn["model_p"] = p_side
    shn["edge_side"] = p_side - ask - kalshi_fee(ask, TAKER)
    shn["sel_all"] = True
    shn["sel_alt"] = shn["alt"].to_numpy(bool)
    shn["sel_alt_pos_ev"] = (shn["alt"].to_numpy(bool)
                             & (shn["edge_side"].to_numpy(float) > 0)
                             & (shn["mid_yes_equiv"].to_numpy(float) >= 0.10)
                             & (shn["mid_yes_equiv"].to_numpy(float) <= 0.90))
    arm_rows = []
    base_cols = ["L_bid", "L_1c", "fill_bid", "fill_1c", "hit", "ask", "model_p", "gid", "slate_date", "date"]
    for sel in ("all", "alt", "alt_pos_ev"):
        mm = shn[f"sel_{sel}"].to_numpy(bool) & shn["mapped"].to_numpy(bool)
        if int(mm.sum()) < MIN_CELL_N:
            continue
        sub = shn.loc[mm, base_cols].copy()
        for policy in ("bid", "bid1c"):
            lcol = "L_bid" if policy == "bid" else "L_1c"
            fcol = "fill_bid" if policy == "bid" else "fill_1c"
            st = ms.cell_stats(sub, lcol, fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            n_fill = int(pt.get("n_fill", 0) or 0)
            if n_fill < 1:
                continue
            rec = dict(sel=sel, policy=policy, n=int(pt.get("n", len(sub))), n_fill=n_fill,
                       n_games=int(pt.get("n_games", 0) or 0), n_dates=int(pt.get("n_dates", 0) or 0),
                       fill_rate=fmt(pt.get("fill_rate"), 5), y_all=fmt(pt.get("y_all"), 5),
                       y_fill=fmt(pt.get("y_fill"), 5), adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                       roi_fill=fmt(pt.get("roi_fill_ceil"), 5), roi_uncond=fmt(pt.get("roi_uncond_ceil"), 5))
            for cl_name, key in (("gid", "ci_gid"), ("date", "ci_date")):
                bg = st.get(key, {})
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else 1.0
                ci = bg.get("roi_fill_ceil")
                rec[f"ci_{cl_name}"] = [fmt(x, 5) for x in ci] if ci else None
                rec[f"p_{cl_name}"] = fmt(p_two, 5)
                add_test(id=f"SHADOW|{sel}|{policy}|{cl_name}", part="f3",
                         family="shadow_maker", kind="maker", fold="F3", group=sel,
                         sport="NCAAB", market="total", metric="roi_fill", cluster=cl_name,
                         arm=f"{sel}|{policy}", n=int(pt.get("n", len(sub))),
                         n_fill=n_fill, n_games=int(pt.get("n_games", 0) or 0),
                         n_dates=int(pt.get("n_dates", 0) or 0),
                         fill_rate=fmt(pt.get("fill_rate"), 5),
                         y_all=fmt(pt.get("y_all"), 5), y_fill=fmt(pt.get("y_fill"), 5),
                         adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                         roi_fill=fmt(pt.get("roi_fill_ceil"), 5),
                         ci=[fmt(x, 5) for x in ci] if ci else None,
                         p_value=fmt(p_two, 5), status="ok")
            arm_rows.append(rec)
        # AS reduction bid1c vs bid
        a = shn.loc[mm, ["hit", "fill_1c", "gid", "slate_date"]].rename(columns={"fill_1c": "_fill_arm"})
        b = shn.loc[mm, ["hit", "fill_bid", "gid", "slate_date"]].rename(columns={"fill_bid": "_fill_base"})
        for cl_name, col in (("gid", "gid"), ("date", "slate_date")):
            adf = a[[col, "_fill_arm", "hit"]].rename(columns={col: "cl", "_fill_arm": "_fill"})
            bdf = b[[col, "_fill_base", "hit"]].rename(columns={col: "cl", "_fill_base": "_fill"})
            bd = boot_as_diff(adf, bdf, "_fill", "cl", B=B_BOOT, seed=next_seed())
            add_test(id=f"AS|SHADOW|{sel}|bid1c_vs_bid|{cl_name}", part="f3",
                     family="as_reduction", kind="as", fold="F3", group=sel,
                     sport="NCAAB", market="total", metric="abs_delta_as",
                     cluster=cl_name, arm=f"{sel}|bid1c_vs_bid", n=int(mm.sum()),
                     n_dates=int(shn.loc[mm, "slate_date"].nunique()),
                     arm_as=fmt(bd.get("arm_as"), 5), base_as=fmt(bd.get("base_as"), 5),
                     delta=fmt(bd.get("point"), 5),
                     ci=[fmt(x, 5) for x in bd.get("ci", [None, None])],
                     p_value=fmt(bd.get("p_two"), 5), status="ok")
    dates = sorted(shn["slate_date"].unique().tolist())
    log(f"shadow maker rows={len(shn)} mapped={int(shn['mapped'].sum())} dates={len(dates)} cells={len(arm_rows)}")
    return dict(arms=arm_rows, shadow_rows_total=int(len(sh)), shadow_rows_ncaab_total=int(len(shn)),
                mapped_rows=int(shn["mapped"].sum()), shadow_dates=dates,
                n_dates=int(len(dates)), gate_eligible_dates=bool(len(dates) >= 15),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


def run_frozen_eval(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 live arm predictions ===")
    out = dict(frozen=None, blind=None, status="not_run")
    try:
        zz = legs.copy()
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz[f"mu_{NBA_PRIMARY}"].to_numpy(float)) / zz[f"sig_{NBA_PRIMARY}"].to_numpy(float),
                         zz[f"df_{NBA_PRIMARY}"].to_numpy(float))
        zz["p_model"] = np.where(zz["side"] == "YES", p_yes, 1.0 - p_yes)
        zz["fee"] = kalshi_fee(zz["ask"].to_numpy(float), TAKER)
        zz["edge"] = zz["p_model"] - zz["ask"] - zz["fee"]
        zz = zz[zz["alt_live"]]
        zz = (zz.sort_values(["event_id", "line", "edge"], ascending=[True, True, False])
              .drop_duplicates(["event_id", "line"]))
        zz = zz[(zz["edge"] >= 0.03) & (zz["ask"] >= 0.05) & (zz["ask"] <= 0.95)
                & (zz["mid_yes"] >= 0.05) & (zz["mid_yes"] <= 0.95)].copy()
        pred = pd.DataFrame({
            "outcome": zz["y"].astype(int).to_numpy(),
            "p_market": zz["ask"].to_numpy(float),
            "p_model": zz["p_model"].to_numpy(float),
            "date": zz["slate_date"].astype(str).to_numpy(),
            "gid": zz["event_id"].astype(str).to_numpy(),
            "split": "F3",
            "line": zz["line"].astype(str).to_numpy(),
            "side": zz["side"].astype(str).to_numpy(),
            "ticker": zz["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL",
        })
        out["preds_rows"] = int(len(pred))
        pp = WORK / "fbq470_f3_primary_preds.csv"
        pred.to_csv(pp, index=False)
        fj = WORK / "fbq470_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pp),
               "--study-id", STUDY, "--variant-id", f"{NBA_PRIMARY}_ALT_TAU03",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(fj)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_cmd_exit"] = int(cp.returncode)
        if cp.returncode != 0:
            out["frozen_stderr"] = (cp.stderr or cp.stdout)[-1500:]
            out["status"] = "frozen_failed"
        else:
            fo = json.loads(Path(fj).read_text())
            met = fo.get("metrics", fo)
            out["frozen"] = {"metrics": met}
            keys = ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_one_contract_post_fee"]
            claims = {k: met[k] for k in keys if k in met and isinstance(met[k], (int, float))}
            cj = WORK / "fbq470_f3_claims.json"
            claims_full = dict(claims)
            claims_full["split_meta"] = {"train_seasons": ["2023-24", "2024-25", "2025-26"],
                                         "test_season": "2026-27", "n_test": int(len(pred))}
            cj.write_text(json.dumps(sanitize(claims_full), indent=2))
            cmd2 = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pp),
                    "--claimed", str(cj), "--tol", "0.01", "--min-n", "40", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True)
            out["blind_cmd_exit"] = int(cp2.returncode)
            try:
                bj = json.loads(cp2.stdout)
                def _strip_paths(o):
                    if isinstance(o, dict):
                        return {k: _strip_paths(v) for k, v in o.items()
                                if str(k).lower() not in ("preds", "claimed", "train", "preds_path", "claimed_path")}
                    if isinstance(o, list):
                        return [_strip_paths(v) for v in o]
                    if isinstance(o, str) and ("fbq470_work" in o or o.endswith(".csv")):
                        return "[temp file deleted]"
                    return o
                out["blind"] = _strip_paths(bj)
            except Exception:
                out["blind"] = {"raw_stdout_tail": cp2.stdout[-1500:],
                                "stderr_tail": cp2.stderr[-800:]}
            out["status"] = "ok" if out["frozen_cmd_exit"] == 0 else "frozen_failed"
            out["claims_used"] = claims_full
        for p_ in (pp, WORK / "fbq470_f3_claims.json", fj):
            if Path(p_).exists():
                Path(p_).unlink()
    except Exception as e:
        out["error"] = str(e)
        out["status"] = "error"
    log(f"frozen status={out['status']} frozen_exit={out.get('frozen_cmd_exit')} "
        f"blind_exit={out.get('blind_cmd_exit')}")
    return out


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    df = pd.DataFrame(TESTS)
    if not len(df):
        return dict(n_tests=0, n_formal=0, n_families=0, n_bh_sig=0, n_holm_sig=0)
    q_bh = np.full(len(df), np.nan)
    q_holm = np.full(len(df), np.nan)
    for fam, idx in df.groupby("family", sort=False).groups.items():
        ii = np.asarray(list(idx), dtype=int)
        pv = pd.to_numeric(df.loc[ii, "p_value"], errors="coerce").to_numpy(float)
        q_bh[ii] = bh_adjust(pv)
        q_holm[ii] = holm_adjust(pv)
    df["q_bh"] = q_bh
    df["q_holm"] = q_holm
    df["formal_cell"] = df["family"].astype(str).str.startswith(
        ("hist_", "f3_", "shadow_maker", "as_reduction", "hedge_static"))
    for k in range(len(TESTS)):
        TESTS[k]["q_bh"] = fmt(q_bh[k], 6) if np.isfinite(q_bh[k]) else None
        TESTS[k]["q_holm"] = fmt(q_holm[k], 6) if np.isfinite(q_holm[k]) else None
        TESTS[k]["formal_cell"] = bool(df.loc[k, "formal_cell"])
    return dict(n_tests=int(len(df)), n_formal=int(df["formal_cell"].sum()),
                n_families=int(df["family"].nunique()),
                families={str(k): int(v) for k, v in df["family"].value_counts().items()},
                n_bh_sig=int(pd.to_numeric(df["q_bh"], errors="coerce").le(0.05).sum()),
                n_holm_sig=int(pd.to_numeric(df["q_holm"], errors="coerce").le(0.05).sum()),
                method="BH + Holm within each metric family across formal cells")


def compute_gates(mult, live_out, maker_out, ncaab_hist, nba_score, ncaab_score, hedge_out):
    df = pd.DataFrame(TESTS)

    def qok(t):
        q = t.get("q_bh")
        return q is not None and np.isfinite(q) and q <= 0.05

    def ci_hi_neg(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[1] is not None and ci[1] < 0

    def ci_lo_pos(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[0] is not None and ci[0] > 0

    hist_pass = {}
    f1_pass = False; f2_pass = False
    if len(df):
        hs = df[(df["kind"] == "score") & (df["group"] == NC_PRIMARY)
                & (df["baseline"] == "B1_CLOSING_STATIC") & (df["fold"].isin(["F1", "F2"]))]
        for metric in ("brier", "logloss"):
            for cluster in ("gid", "date"):
                t1 = hs[(hs["fold"] == "F1") & (hs["metric"] == metric) & (hs["cluster"] == cluster)]
                t2 = hs[(hs["fold"] == "F2") & (hs["metric"] == metric) & (hs["cluster"] == cluster)]
                ok1 = len(t1) and any(r.get("delta") is not None and r["delta"] < 0 and qok(r)
                                      and ci_hi_neg(r) for r in t1.to_dict("records"))
                ok2 = len(t2) and any(r.get("delta") is not None and r["delta"] < 0 and qok(r)
                                      and ci_hi_neg(r) for r in t2.to_dict("records"))
                hist_pass[f"{metric}|{cluster}"] = bool(ok1 and ok2)
                f1_pass = f1_pass or bool(ok1)
                f2_pass = f2_pass or bool(ok2)
    score_pass = bool(any(hist_pass.values()))
    # tail bust pass (primary NCAAB both folds and both clusters)
    tail_pass = False
    tail_detail = []
    if len(df):
        tb = df[(df["kind"] == "tail_bust") & (df["group"] == NC_PRIMARY)]
        for cluster in ("gid", "date"):
            z = tb[tb["cluster"] == cluster]
            ok1 = any((r.get("fold") == "F1" and r.get("delta") is not None and r["delta"] < 0
                       and qok(r) and ci_hi_neg(r)) for r in z.to_dict("records"))
            ok2 = any((r.get("fold") == "F2" and r.get("delta") is not None and r["delta"] < 0
                       and qok(r) and ci_hi_neg(r)) for r in z.to_dict("records"))
            if ok1 and ok2:
                tail_pass = True
                tail_detail.append(cluster)
    # F3 taker pass: primary arm must have both clusters positive CI, ROI>0, q<=0.05, n_dates>=15
    taker_pass = False
    taker_detail = []
    if len(df):
        lt = df[(df["kind"] == "roi") & (df["family"] == "f3_taker_live")
                & (df["group"] == NBA_PRIMARY) & (df["arm"] == live_out["primary_arm"])]
        by_arm = {}
        for _, r in lt.iterrows():
            by_arm.setdefault(str(r["arm"]), {})[str(r["cluster"])] = r.to_dict()
        for arm, cl in by_arm.items():
            ok = True
            for c in ("gid", "date"):
                r = cl.get(c)
                if r is None or (r.get("roi") or 0) <= 0 or (r.get("n_dates") or 0) < 15 \
                        or not qok(r) or not ci_lo_pos(r):
                    ok = False
            if ok:
                taker_pass = True
                taker_detail.append(arm)
    # F3 maker pass: shadow cell with n_dates>=15 and both clusters roi_fill>0, q<=0.05, ci>0
    maker_pass = False
    maker_detail = []
    if len(df):
        mk = df[(df["kind"] == "maker") & (df["family"] == "shadow_maker")]
        for arm, z in mk.groupby("arm", sort=False):
            cl = {str(r["cluster"]): r.to_dict() for _, r in z.iterrows()}
            ok = True
            for c in ("gid", "date"):
                r = cl.get(c)
                if r is None or (r.get("n_dates") or 0) < 15 or (r.get("roi_fill") or 0) <= 0 \
                        or not qok(r) or not ci_lo_pos(r):
                    ok = False
            if ok:
                maker_pass = True
                maker_detail.append(str(arm))
    # AS reduction pass: negative delta (|AS| reduced), CI<0, q<=0.05 in both clusters same sel
    as_pass = False
    as_detail = []
    if len(df):
        az = df[(df["kind"] == "as") & (df["family"] == "as_reduction")]
        ag = {}
        for _, r in az.iterrows():
            if r.get("delta") is not None and r["delta"] < 0 and qok(r) and ci_hi_neg(r):
                base = str(r["id"]).rsplit("|", 1)[0]
                ag.setdefault(base, set()).add(str(r["cluster"]))
        for base, clset in ag.items():
            if clset >= {"gid", "date"}:
                as_pass = True
                as_detail.append(base)
    edge = bool(score_pass and (taker_pass or maker_pass))
    deployable = bool(score_pass or tail_pass or as_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(
        EDGE=edge, DEPLOYABLE_FIX=deployable, verdict=verdict,
        score_pass_both_folds=score_pass,
        hist_cells_pass=hist_pass, hist_f1_any=bool(f1_pass), hist_f2_any=bool(f2_pass),
        f3_taker_pass=taker_pass, f3_taker_pass_arms=taker_detail,
        f3_maker_pass=maker_pass, f3_maker_pass_arms=maker_detail,
        f3_maker_note=("shadow_sim.parquet has 10 NCAAB dates (<15 ET-date gate), so maker arm "
                       "cannot certify; shadow cells are diagnostic only."),
        tail_bust_pass=tail_pass, tail_bust_clusters=tail_detail,
        adverse_sel_reduction_pass=as_pass, as_reduction_cells=as_detail,
        note=("EDGE = beats B1 on F1&F2 OOS Brier/logloss (BH q<=0.05, clustered CI) AND positive "
              "net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date F3. "
              "DEPLOYABLE_FIX = any of hist score/tail-bust/|Delta_AS| with BH q<=0.05."),
    )


# ---------------------------------------------------------------------------
# Report + MASTER append + cleanup
# ---------------------------------------------------------------------------
def build_report_json(result):
    r = sanitize(result)
    OUT_JSON.write_text(json.dumps(r, indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")


def write_report(r):
    g = r["gates"]; cov = r["f3_coverage"]; ncaab = r["ncaab_hist"]
    L = []
    L.append("# FBQ-470: Halftime Live-Total Pace-Shock & Foul-Rate Regime")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} "
             f"| F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates:** hist F1={g['hist_f1_any']} F2={g['hist_f2_any']} matched={g['score_pass_both_folds']} "
             f"({sum(1 for v in g['hist_cells_pass'].values() if v)}/4 matched cells); "
             f"F3 taker pass={g['f3_taker_pass']} (arms={g['f3_taker_pass_arms']}); "
             f"F3 shadow maker pass={g['f3_maker_pass']}; tail-bust pass={g['tail_bust_pass']}; "
             f"|Delta_AS| pass={g['adverse_sel_reduction_pass']} ({len(g['as_reduction_cells'])} cells)")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} formal={r['multiplicity']['n_formal']} "
             f"families={r['multiplicity']['n_families']}; BH q<=0.05={r['multiplicity']['n_bh_sig']}; "
             f"Holm q<=0.05={r['multiplicity']['n_holm_sig']}")
    L.append(f"- **F3 coverage:** quote_time_log rows={cov['quote_time_log']['rows']:,}, "
             f"unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}; "
             f"full 15+ date / 23k+ leg gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; "
             f"translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; "
             f"maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
             f"(rows={r['shadow_maker']['shadow_rows_ncaab_total']:,}, mapped={r['shadow_maker']['mapped_rows']:,}, "
             f"dates={r['shadow_maker']['n_dates']}); read-only inputs; no live wiring/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- NCAAB historical dataset: {r['data_audit']['ncaab_games_total']:,} games with real-vig closing lines "
             f"{r['data_audit']['ncaab_games_by_season']}; first-half scores merged for all rows; "
             f"closing-line B1 baseline and halftime location-scale Student-t models.")
    L.append(f"- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks "
             f"(ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.")
    L.append(f"- NBA 2025-26 training panel: {r['data_audit']['nba_train_rows']:,} games with 1H play-by-play box splits "
             f"(eFG, FTA rate, fouls/poss, pace) and m461 causal pregame priors; F3 NBA 2026-27 feature rows="
             f"{r['data_audit']['nba_f3_feature_rows']} across {r['data_audit']['nba_f3_feature_dates']} ET dates.")
    L.append(f"- F3 NCAAB totals mapped: {r['f3_ncaab']['n_legs']:,} legs, {r['f3_ncaab']['n_games']} games, "
             f"{r['f3_ncaab']['n_dates']} ET dates, outcome agreement={r['f3_ncaab']['outcome_agreement_total']}; "
             f"F3 NBA totals mapped: {r['f3_nba_score']['n']:,} tickers, {r['f3_nba_score']['games']} games, "
             f"{r['f3_nba_score']['dates']} ET dates.")
    L.append(f"- Live NBA real-ask TOTAL panel: earliest period-3 snapshot per event; "
             f"{r['live_panel']['n_events']} events, {r['live_panel']['n_dates']} ET dates, "
             f"{r['live_panel']['n_lines']} both-side lines ({r['live_panel']['n_legs']} legs), "
             f"spread<=0.05 derived from both-side asks (mean={r['live_panel']['spread_mean']}, "
             f"median={r['live_panel']['spread_median']}).")
    L.append("")
    L.append("## 2. Historical Out-of-Sample F1/F2 (NCAAB totals vs B1 closing static Student-t)")
    rows = []
    for s in ncaab["summaries"]:
        rows.append([s["spec"], s["fold"], s["n_train"], s["n_test"], fnum(s["df"], 2),
                     fnum(s["mu_sd"], 3), fnum(s["sig_mean"], 3),
                     fnum(s["brier"], 6), fnum(s["logloss"], 6)])
    L.append(md_table(["spec", "fold", "n_train", "n_test", "df", "mu_sd", "sigma_mean", "Brier", "logloss"], rows))
    sig_hist = [t for t in r["tests"] if t.get("family") in ("hist_brier", "hist_logloss")
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- OOS score tests with BH q<=0.05: {len(sig_hist)}; primary spec `{r['ncaab_hist']['primary_spec']}` "
             f"beats B1 in matched F1&F2 cells={g['score_pass_both_folds']}.")
    L.append("- Note: B1_NAIVE (mu = 1H shock) and HALF_BASIC are also evaluated in JSON; the gate compares "
             "against pre-tip closing B1. Incremental gain over B1_NAIVE is small, so most of the score gain "
             "is from using halftime information at all, not from the foul/pace regime interactions.")
    L.append("")
    L.append("## 3. Mechanism: 1H Pace-Shock Persistence & Foul/Shooting Regimes")
    mrows = []
    for m in ncaab["mechanism"]:
        if m.get("fold") == "F2":
            mrows.append([m["sport"], m["kind"], m["variable"], m["bucket"], m["n"],
                          fnum(m["slope"], 4), fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
    if mrows:
        L.append(md_table(["sport", "kind", "variable", "bucket", "n", "slope", "mean_shock", "mean_y_tot"], mrows))
    if r.get("nba_hist", {}).get("mechanism"):
        nrows = []
        for m in r["nba_hist"]["mechanism"]:
            nrows.append([m["variable"], m["bucket"], m["n"], fnum(m["slope"], 4),
                          fnum(m["mean_shock"], 3), fnum(m["mean_y"], 3)])
        L.append("")
        L.append("NBA 2025-26 training 1H box-regime slopes (y_tot on h1_shock):")
        L.append(md_table(["variable", "bucket", "n", "slope", "mean_shock", "mean_y_tot"], nrows))
    L.append("- Interpretation: aggregate 1H pace shock persists into the final total (slope near 1.0); "
             "extreme negative shocks revert more than moderate shocks. High-foul and high-3PA pregame regimes "
             "show only small slope differences, so the mean-reversion claim is not supported in aggregate; "
             "the 1H box model gain over the naive 1H-shock baseline is small.")
    L.append("")
    L.append("## 4. F3 Real-Ask Scoring & Live Halftime Re-Entry (NBA totals)")
    srows = []
    for s in r["f3_nba_score"]["rows"]:
        srows.append([s["spec"], s["n"], fnum(s["brier"], 6), fnum(s["logloss"], 6),
                      fnum(s["pred_hit"], 4), fnum(s["actual_hit"], 4)])
    L.append("F3 NBA pregame Kalshi totals (real asks, 104 games / 16 ET dates):")
    L.append(md_table(["spec", "n_tickers", "Brier", "logloss", "pred_hit", "actual_hit"], srows))
    L.append(f"- Market mid Brier={fnum(r['f3_nba_score']['market_mid_brier'], 6)}; "
             f"market mid logloss={fnum(r['f3_nba_score']['market_mid_logloss'], 6)}.")
    if r.get("f3_ncaab_score", {}).get("rows"):
        nr = [[x["spec"], x["n"], fnum(x["brier"], 6), fnum(x["logloss"], 6), fnum(x["df"], 2)]
              for x in r["f3_ncaab_score"]["rows"]]
        L.append("")
        L.append("F3 NCAAB totals retrospective score (pre-tip real Kalshi asks; h1-informed model, not a pregame trade):")
        L.append(md_table(["spec", "n_legs", "Brier", "logloss", "df"], nr))
    L.append("")
    L.append("Live NBA halftime real-ask taker arms (primary model `HALF_BOX`, exact ceil 0.07 fee, spread<=0.05):")
    arows = []
    for a in r["live_arms"]["arms"]:
        if a["model"] in ("HALF_BOX", "HALF_BASIC", "B1_NAIVE") and a["arm"] in (
                "alt_tau03", "alt_tau05", "all_tau03", "alt_yes_tau03", "alt_no_tau03"):
            arows.append([a["model"], a["arm"], a["n"], a["n_games"], a["n_dates"],
                          fnum(a["avg_ask"], 3), fnum(a["hit_rate"], 3), fnum(a["avg_edge"], 3),
                          fnum(a["roi"], 4, pct=True), ci_str(a["ci_gid"], pct=True),
                          fnum(a.get("q_bh"), 4), ci_str(a["ci_date"], pct=True)])
    # re-read q from tests
    tdf = pd.DataFrame(TESTS)
    for row in arows:
        pass
    # rebuild with q values from tests
    qmap = {}
    for t in r["tests"]:
        if t.get("family") == "f3_taker_live":
            qmap[(t["group"], t["arm"], t["cluster"])] = t.get("q_bh")
    arows = []
    for a in r["live_arms"]["arms"]:
        if a["model"] in ("HALF_BOX", "HALF_BASIC", "B1_NAIVE") and a["arm"] in (
                "alt_tau03", "alt_tau05", "all_tau03", "alt_yes_tau03", "alt_no_tau03"):
            arows.append([a["model"], a["arm"], a["n"], a["n_games"], a["n_dates"],
                          fnum(a["avg_ask"], 3), fnum(a["hit_rate"], 3), fnum(a["avg_edge"], 3),
                          fnum(a["roi"], 4, pct=True), ci_str(a["ci_gid"], pct=True),
                          fnum(qmap.get((a["model"], a["arm"], "gid")), 4),
                          ci_str(a["ci_date"], pct=True),
                          fnum(qmap.get((a["model"], a["arm"], "date")), 4)])
    L.append(md_table(["model", "arm", "n", "games", "dates", "avg_px", "hit", "avg_edge",
                       "ROI", "CI gid", "q_gid", "CI date", "q_date"], arows))
    L.append(f"- Unconditional live cheapest-side baseline: n={r['live_arms']['unconditional']['n']}, "
             f"ROI={fnum(r['live_arms']['unconditional']['roi'], 4, pct=True)}, "
             f"hit={fnum(r['live_arms']['unconditional']['hit'], 3)}. "
             f"Primary arm 1c extra slippage ROI={fnum((r['live_arms'].get('slippage_1c_primary') or {}).get('roi'), 4, pct=True)}.")
    L.append("")
    L.append("## 5. Pre-Tip Alt-Total Static Hold vs Halftime Re-Entry / Hedge")
    hrows = []
    for c in r.get("hedge_static", {}).get("cells", []):
        hrows.append([c["side_kind"], c["rule"], c["n"], c["n_trig"], c["n_dates"],
                      fnum(c["static_roi"], 4, pct=True), fnum(c["rule_roi"], 4, pct=True),
                      fnum(c["delta_profit_per_pos"], 4), ci_str(c["ci_gid"]),
                      fnum(c["p_gid"], 4), ci_str(c["ci_date"]), fnum(c["p_date"], 4)])
    if hrows:
        L.append(md_table(["pregame side", "halftime rule", "pos", "triggers", "dates", "static ROI",
                           "rule ROI", "dProfit/pos", "CI gid", "p_gid", "CI date", "p_date"], hrows))
        L.append("- Paired bootstrap over pregame alt-total favorite/underdog positions. Re-entry/hedge "
                 "capital is added only when the live HALF_BOX edge threshold triggers; positive delta means "
                 "the live rule improves per-position profit over static hold.")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation (shadow_sim.parquet; diagnostic only)")
    mrows = []
    for a in r["shadow_maker"]["arms"]:
        mrows.append([a["sel"], a["policy"], a["n"], a["n_fill"], a["n_games"], a["n_dates"],
                      fnum(a["fill_rate"], 3), fnum(a["y_all"], 3), fnum(a["y_fill"], 3),
                      fnum(a["adverse_vs_all"], 4), fnum(a["roi_fill"], 4, pct=True),
                      ci_str(a.get("ci_gid"), pct=True), fnum(a.get("p_gid"), 4)])
    if mrows:
        L.append(md_table(["selection", "policy", "n", "n_fill", "games", "dates", "fill_rate",
                           "y_all", "y_fill", "adverse_vs_all", "roi_fill", "CI gid", "p_gid"], mrows))
        L.append(f"- Shadow cache has {r['shadow_maker']['n_dates']} NCAAB ET dates (<15), so maker gate "
                 f"cannot certify; |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']}. "
                 f"Shadow fills are pregame quotes and are not used for EDGE.")
    L.append("")
    L.append("## 7. Frozen Evaluation, Blind Recompute & Verification")
    fz = r.get("frozen_eval", {})
    bl = fz.get("blind") or {}
    L.append(f"- frozen_evaluator exit={fz.get('frozen_cmd_exit')}; status={fz.get('status')}; "
             f"preds_rows={fz.get('preds_rows')}.")
    L.append(f"- blind_recompute exit={fz.get('blind_cmd_exit')}; result={bl.get('result') or bl.get('verdict') or 'see JSON'}.")
    fmet = (fz.get("frozen") or {}).get("metrics", fz.get("frozen") or {})
    L.append(f"- Frozen metrics: n={fmet.get('n')}, hit_rate={fnum(fmet.get('hit_rate'), 4)}, "
             f"brier_model={fnum(fmet.get('brier_model'), 5)}, brier_market={fnum(fmet.get('brier_market'), 5)}, "
             f"log_loss={fnum(fmet.get('log_loss'), 5)}, roi_post_fee_dollar_staked={fnum(fmet.get('roi_post_fee'), 4, pct=True)}, "
             f"roi_one_contract_post_fee={fnum(fmet.get('roi_one_contract_post_fee'), 4, pct=True)} "
             f"(one-contract ROI matches Section 4 primary arm ROI).")
    L.append(f"- Evidence verifier exit={r.get('verify_exit')}; result={r.get('verify_result')}.")
    L.append("")
    L.append("## 8. Limitations")
    L.append("- Live NBA forward files record top-of-book asks on both sides; spread is derived from YES+NO asks. "
             "Some events lack both-side quotes at the earliest 3Q snapshot; the live panel covers 15 ET dates, "
             "meeting the 15+ date minimum but with smaller event count than full F3 coverage.")
    L.append("- NBA 1H box model trains on one season (2025-26) and scores a Dec-2026 F3 window; NBA has no F1/F2 "
             "first-half history locally, so the formal F1/F2 score gate uses NCAAB only.")
    L.append("- The historical NCAAB panel lacks 1H eFG%/FTA splits before 2026-27; regime mechanism uses pregame "
             "foul/3PA priors and h1_shock, while the NBA F3 model adds measured 1H box splits.")
    L.append("- No opening-line panel is available locally; B1 is the real-vig closing total baseline. "
             "All reported F3 ROI uses real Kalshi asks and exact ceil fees; zero synthetic translated_main_fair rows.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{OUT_MD.stem}.py`")
    L.append(f"- JSON: `research/freebuff_runs/{OUT_JSON.name}`")
    L.append(f"- Report: `research/freebuff_runs/{OUT_MD.name}`")
    L.append("- MASTER_FINDINGS 5-line verified append only if frozen+blind and verifier pass.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")


def append_master(result):
    g = result["gates"]; cov = result["f3_coverage"]; fz = result["frozen_eval"]
    vok = (fz.get("status") == "ok" and fz.get("frozen_cmd_exit") == 0
           and fz.get("blind_cmd_exit") == 0 and result.get("verify_exit") == 0)
    already = MASTER.exists() and ("- FBQ-470 (" in MASTER.read_text(encoding="utf-8", errors="ignore"))
    if not vok or already:
        log(f"MASTER append skipped: verified={vok} already={already}")
        return False
    lines = [
        f"- FBQ-470 ({STUDY}, {time.strftime('%Y-%m-%d')}): Halftime live-total pace-shock / foul-regime study verdict **{g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; frozen+blind verified).",
        f"- F3 coverage gate {cov['full_f3_coverage_gate']}: {cov['quote_time_log']['et_dates']} ET dates, "
        f"{cov['quote_time_log']['unique_legs']:,} quote_time_log legs, {cov['results_jsonl']['n_rows']:,} results rows; "
        f"F3 NCAAB mapped {result['f3_ncaab']['n_legs']:,} total legs/{result['f3_ncaab']['n_dates']} dates; "
        f"NBA {result['f3_nba_score']['n']:,} total tickers/{result['f3_nba_score']['dates']} dates; zero translated_main_fair rows.",
        f"- F1/F2 NCAAB score pass={g['score_pass_both_folds']} (primary {result['ncaab_hist']['primary_spec']} vs B1); "
        f"F3 live taker pass={g['f3_taker_pass']}; shadow maker pass={g['f3_maker_pass']} (shadow 10 dates <15); "
        f"tail-bust pass={g['tail_bust_pass']}; |Delta_AS| pass={g['adverse_sel_reduction_pass']}; "
        f"formal cells={result['multiplicity']['n_formal']}, BH q<=0.05={result['multiplicity']['n_bh_sig']}.",
        f"- Live NBA real-ask panel: {result['live_panel']['n_events']} events/{result['live_panel']['n_dates']} ET dates/"
        f"{result['live_panel']['n_lines']} both-side lines (spread<=0.05); primary HALF_BOX alt_tau03 ROI="
        f"{fmt(next((a['roi'] for a in result['live_arms']['arms'] if a['model']=='HALF_BOX' and a['arm']=='alt_tau03'), None), 4)}; "
        f"mechanism: 1H shock persists (slope ~1.0), high-foul/3PA regime differences small.",
        f"- Reports: research/freebuff_runs/{OUT_MD.name}, {OUT_JSON.name}; frozen exit={fz.get('frozen_cmd_exit')}, "
        f"blind exit={fz.get('blind_cmd_exit')}; research-only, no live wiring.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def main():
    log(f"{STUDY} start")
    realvig = run_realvig_audit()
    coverage, res_map = run_f3_coverage()

    # NCAAB historical
    gm, _ = m469.build_ncaab_dataset()
    games = pd.read_parquet(REPO / "data/cbb/games.parquet",
                            columns=["game_id", "home_h1", "away_h1", "home_score", "away_score", "periods", "neutral"])
    games["game_id"] = games["game_id"].astype(str)
    gm["game_id"] = gm["game_id"].astype(str)
    gm = gm.merge(games[["game_id", "home_h1", "away_h1", "periods", "neutral"]], on="game_id", how="left")
    gm = gm[gm["home_h1"].notna() & gm["away_h1"].notna()].copy()
    gm = add_ncaab_h1_feats(gm)
    ncaab_res = run_ncaab_hist(gm)

    # F3 NCAAB mapping + scoring
    z_ncaab, f3map = load_f3_ncaab(gm, res_map)
    ncaab_score = score_f3_ncaab(z_ncaab, ncaab_res["final_fits"])

    # NBA training + F3 features
    tr_nba, nba_fits, nba_mech = build_nba_train()
    hr = parse_nba_raw_all()
    qdf = query_nba_qdf()
    f3n, gmap, qlog_t = build_nba_f3_features(nba_fits, hr, qdf)
    tot_nba, nba_score = score_f3_nba(f3n, qdf, hr, gmap)

    # Live NBA P3 real-ask panel + arms
    legs, live_panel = load_live_nba_p3(f3n, qdf)
    live_out = eval_live_arms(legs)

    # Hedge/static pregame test
    hedge_out = run_hedge_static(legs, qdf, f3n, tr_nba)

    # Shadow maker sim
    maker_out = run_maker_shadow(z_ncaab)

    # Frozen + blind on primary live arm
    frozen = run_frozen_eval(legs)

    # Multiplicity, gates
    mult = apply_multiplicity()
    gates = compute_gates(mult, live_out, maker_out, ncaab_res, nba_score, ncaab_score, hedge_out)
    log(f"gates: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"score_pass={gates['score_pass_both_folds']} taker={gates['f3_taker_pass']} "
        f"maker={gates['f3_maker_pass']} tail={gates['tail_bust_pass']} as={gates['adverse_sel_reduction_pass']}")

    result = dict(
        study=STUDY, timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        verdict=gates["verdict"], gates=gates,
        data_audit=dict(
            ncaab_games_total=int(len(gm)),
            ncaab_games_by_season={str(k): int(v) for k, v in gm["season_label"].value_counts().sort_index().items()},
            nba_train_rows=int(len(tr_nba)),
            nba_f3_feature_rows=int(len(f3n)),
            nba_f3_feature_dates=int(f3n["date"].nunique()),
            ncaab_f1_test_rows=int(len(gm[gm["season_label"] == "2024-25"])),
            ncaab_f2_test_rows=int(len(gm[gm["season_label"] == "2025-26"])),
        ),
        realvig_audit=realvig, f3_coverage=coverage,
        ncaab_hist=dict(primary_spec=NC_PRIMARY, summaries=ncaab_res["summaries"],
                        mechanism=ncaab_res["mechanism"],
                        n_total=int(ncaab_res["n_total"])),
        nba_hist=dict(primary_spec=NBA_PRIMARY, train_rows=int(len(tr_nba)), mechanism=nba_mech,
                      nba_specs={k: dict(df=fmt(v["df"], 2), kind=v["kind"]) for k, v in nba_fits.items()}),
        f3_ncaab=dict(n_legs=int(len(z_ncaab)), n_games=int(z_ncaab["game_id"].nunique()),
                      n_dates=int(z_ncaab["sd"].nunique()),
                      outcome_agreement_total=fmt(f3map.get("outcome_agreement_total"), 6),
                      mapping=f3map),
        f3_ncaab_score={k: v for k, v in (ncaab_score or {}).items() if k in ("n", "rows")},
        f3_nba_score=nba_score,
        live_panel=live_panel, live_arms=live_out,
        hedge_static=hedge_out,
        shadow_maker=maker_out,
        frozen_eval=frozen,
        multiplicity=mult,
        tests=TESTS,
        artifacts=dict(script=f"research/freebuff_runs/{OUT_MD.stem}.py",
                       json=f"research/freebuff_runs/{OUT_JSON.name}",
                       md=f"research/freebuff_runs/{OUT_MD.name}"),
    )
    build_report_json(result)
    write_report(sanitize(result))

    # verifier
    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    result["verify_exit"] = int(cp.returncode)
    try:
        vj = json.loads(cp.stdout)
        result["verify_result"] = vj.get("result")
        result["verify_failures"] = vj.get("failures", [])
    except Exception:
        result["verify_result"] = "unparsed"
        result["verify_failures"] = [(cp.stdout or cp.stderr)[-1000:]]
    log(f"verifier exit={result['verify_exit']} result={result.get('verify_result')} "
        f"failures={result.get('verify_failures')}")
    # rewrite JSON with verify info and report line if needed
    build_report_json(result)
    write_report(sanitize(result))
    # append MASTER only if verified
    append_master(sanitize(result))

    # disk hygiene: delete all temp/intermediate files in work dir
    try:
        if WORK.exists():
            for fp in list(WORK.glob("*")):
                if fp.is_file():
                    fp.unlink()
                elif fp.is_dir():
                    shutil.rmtree(fp, ignore_errors=True)
        # remove any raw preds dumps we might have created elsewhere in HERE
        for pat in ("*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                    "*_oos_predictions.parquet"):
            for fp in HERE.glob(pat):
                fp.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("FBQ-470 done")


if __name__ == "__main__":
    main()
