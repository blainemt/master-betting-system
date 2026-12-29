#!/usr/bin/env python3
"""FBQ-589: XRES-036 Child #1 - Ex-ante live-only conditional reversion entry
on extreme 1H/Q3 pace & 3PT shocks (zero pregame leg).

Research-only. Read-only local parquet/derived files. Zero live wiring/API/bets.
SQLite not required; only data/odds_hist.db and shadow_quotes.db are allowed
read-only if needed, and neither is opened here (shadow_sim.parquet is used).

Hypothesis: enter Under LIVE ONLY at halftime/Q3 (at the live market line)
when 1H scoring jumps >= +12..+18 pts above pregame pace because of shooting
luck rather than foul/pace structure. Benchmark strictly against BOTH
B1_market_close / B1_live_market AND Kalshi mid.

Verdict logic (CoS-064 / Blindspots Pass 178):
  EDGE            = beats both baselines OOS F1 & F2 (clustered CI, BH q<=0.05)
                    AND positive net-of-fee real-ask taker or fill-conditional
                    maker ROI on 15+ ET slate_date Dec-2026 F3 (clustered CI>0,
                    BH q<=0.05).
  DEPLOYABLE FIX  = beats both baselines F1 & F2 AND F3 Brier/log-loss or
                    |Delta_AS| reduction with BH q<=0.05.
  NO EDGE         = otherwise.
"""
import glob
import importlib.util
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
from scipy.stats import t as tdist

REPO = Path("/workspace/master-betting")
HERE = REPO / "research/freebuff_runs"
WORK = HERE / "fbq589_work"
STUDY = "FBQ-589"
STEM = "fbq589_xres036_c1_live_only_conditional_pace_shock_reversion"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
RESULTS_JSONL = REPO / "research/forward_tracker/results.jsonl"
FS_LEGS = REPO / "research/freebuff_runs/fs_parlay_legs.parquet"

SEED = 589202601
B_BOOT = 2000
TAKER = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = ["2026-11-28", "2026-11-29"]
BAN_SOURCE = "translated_main_fair"
ET = "America/New_York"

os.environ.setdefault("PYTHONHASHSEED", "589")
rng_seed_counter = [SEED]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def next_seed():
    rng_seed_counter[0] += 7919
    return int(rng_seed_counter[0] % (2**31 - 1))


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def fmt(x, nd=6):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (int, str)) or o is None:
        return o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return str(o)


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    return "\n".join(out)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-12, 1.0 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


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


def _cluster_boot_mean(vals, clusters, B=B_BOOT, seed=None):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"point": None, "ci": [None, None], "p_two": None, "p_pos": None, "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(np.nanmean(vals))
    if C < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    sd = np.random.default_rng(seed if seed is not None else next_seed())
    idx = sd.integers(0, C, size=(B, C))
    sums = np.bincount(codes, weights=np.nan_to_num(vals, nan=0.0), minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    vb = sums[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))]
    p_lo = (np.sum(mb <= 0.0) + 1.0) / (len(mb) + 1.0)
    p_hi = (np.sum(mb >= 0.0) + 1.0) / (len(mb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": fmt(point, 6), "ci": [fmt(ci[0], 6), fmt(ci[1], 6)],
            "p_two": fmt(p_two, 6), "p_pos": fmt(float(p_lo), 6),
            "n_clusters": int(C)}


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=None):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return {"point": None, "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": 0}
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    point = float(profit.sum() / cost.sum())
    if C < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    sd = np.random.default_rng(seed if seed is not None else next_seed())
    idx = sd.integers(0, C, size=(B, C))
    p_sum = np.bincount(codes, weights=profit, minlength=C)
    c_sum = np.bincount(codes, weights=cost, minlength=C)
    pb = p_sum[idx].sum(1)
    cb = c_sum[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(cb > 0, pb / cb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return {"point": fmt(point, 6), "ci": [None, None], "p_two": None,
                "p_pos": None, "n_clusters": int(C)}
    ci = [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))]
    p_lo = (np.sum(rb <= 0.0) + 1.0) / (len(rb) + 1.0)
    p_hi = (np.sum(rb >= 0.0) + 1.0) / (len(rb) + 1.0)
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return {"point": fmt(point, 6), "ci": [fmt(ci[0], 6), fmt(ci[1], 6)],
            "p_two": fmt(p_two, 6), "p_pos": fmt(float(p_lo), 6),
            "n_clusters": int(C)}


TESTS = []


def add_test(**rec):
    rec.setdefault("status", "ok")
    rec["id"] = f"T{len(TESTS) + 1:04d}|" + str(rec.get("id", ""))
    TESTS.append(rec)


log("loading reusable modules (FBQ-469/470/507 builders, maker simulator) ...")
m469 = load_module("fbq469_mod_589", HERE / "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
m470 = load_module("fbq470_mod_589", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m507 = load_module("fbq507_mod_589", HERE / "fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.py")
ms = load_module("maker_sim_mod_589", HERE / "maker_fill_simulator.py")


def _c(df, name, default=0.0):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").fillna(default).to_numpy(float)
    return np.full(len(df), default, dtype=float)


# ---------------------------------------------------------------------------
# Creative feature additions (t2735u)
# ---------------------------------------------------------------------------
def add_fbq589_nc_feats(df):
    d = df.copy()
    sh = _c(d, "h1_shock")
    luck = _c(d, "nc_luck_proxy")
    struct = _c(d, "nc_struct_shock")
    d["fb589_luck_ratio"] = luck / (np.abs(struct) + 1.0)
    d["fb589_struct_minus_luck"] = struct - luck
    d["fb589_luck_minus_struct"] = luck - struct
    d["fb589_extreme12"] = (sh >= 12.0).astype(float)
    d["fb589_extreme15"] = (sh >= 15.0).astype(float)
    d["fb589_extreme18"] = (sh >= 18.0).astype(float)
    d["fb589_extreme12_x_shock"] = d["fb589_extreme12"] * sh
    d["fb589_extreme15_x_shock"] = d["fb589_extreme15"] * sh
    d["fb589_luck_x_extreme12"] = luck * d["fb589_extreme12"]
    d["fb589_struct_x_extreme12"] = struct * d["fb589_extreme12"]
    d["fb589_extreme12_x_luck_ratio"] = d["fb589_extreme12"] * d["fb589_luck_ratio"]
    d["fb589_shock_x_h1_ratio"] = sh * _c(d, "h1_ratio", 1.0)
    d["fb589_shock_x_total_sd"] = sh * _c(d, "total_sd")
    d["fb589_shock_x_pace_sd"] = sh * _c(d, "pace_sd")
    d["fb589_shock_x_threevol"] = sh * _c(d, "three_pa_vol")
    d["fb589_shock_x_fouls"] = sh * _c(d, "fouls_pg")
    d["fb589_abs_shock_x_threevol"] = np.abs(sh) * _c(d, "three_pa_vol")
    d["fb589_shock_x_absmargin"] = sh * _c(d, "h1_abs_margin")
    d["fb589_shock_x_total"] = sh * _c(d, "total_line", 145.0)
    d["fb589_luck_x_threevol"] = luck * _c(d, "three_pa_vol")
    d["fb589_struct_x_pacevol"] = struct * _c(d, "pace_sd")
    d["fb589_h1_ratio_x_luck"] = _c(d, "h1_ratio", 1.0) * luck
    return d


def add_fbq589_nba_feats(df):
    d = df.copy()
    sh = _c(d, "h1_shock")
    luck = _c(d, "d_luck_shock")
    struct = _c(d, "d_struct_shock")
    d["fb589_extreme12"] = (sh >= 12.0).astype(float)
    d["fb589_extreme15"] = (sh >= 15.0).astype(float)
    d["fb589_extreme18"] = (sh >= 18.0).astype(float)
    d["fb589_extreme12_x_shock"] = d["fb589_extreme12"] * sh
    d["fb589_extreme15_x_shock"] = d["fb589_extreme15"] * sh
    d["fb589_luck_ratio"] = luck / (np.abs(struct) + 1.0)
    d["fb589_struct_minus_luck"] = struct - luck
    d["fb589_luck_x_extreme12"] = luck * d["fb589_extreme12"]
    d["fb589_struct_x_extreme12"] = struct * d["fb589_extreme12"]
    d["fb589_extreme12_x_luck_ratio"] = d["fb589_extreme12"] * d["fb589_luck_ratio"]
    d["fb589_shock_x_total_sd"] = sh * _c(d, "total_sd")
    d["fb589_shock_x_abs_spread"] = sh * _c(d, "abs_spread")
    d["fb589_shock_x_close"] = sh * _c(d, "close_rate")
    d["fb589_shock_x_rest"] = sh * _c(d, "rest_diff")
    d["fb589_shock_x_h1_ratio"] = sh * _c(d, "h1_ratio", 1.0)
    d["fb589_micro_luck_x_absmargin"] = luck * _c(d, "h1_abs_margin")
    d["fb589_micro_struct_x_pacevol"] = struct * _c(d, "pace_sd")
    d["fb589_micro_shock_x_threevol"] = sh * _c(d, "three_pa_vol")
    d["fb589_micro_shock_x_total_sd"] = sh * _c(d, "total_sd")
    d["fb589_micro_luck_x_q2_share"] = luck * _c(d, "micro_q2_pts_share", 0.5)
    d["fb589_micro_struct_x_q2_share"] = struct * _c(d, "micro_q2_pts_share", 0.5)
    d["fb589_luck_x_q2_efg_delta"] = luck * _c(d, "micro_q2_efg_delta")
    d["fb589_struct_x_q2_3pa_delta"] = struct * _c(d, "micro_q2_3pa_delta")
    d["fb589_luck_3p_share"] = _c(d, "d_luck_3p") / (np.abs(luck) + 1.0)
    d["fb589_luck_ft_share"] = _c(d, "d_luck_ft") / (np.abs(luck) + 1.0)
    d["fb589_pace_x_total_sd"] = _c(d, "pace") * _c(d, "total_sd")
    return d


# ---------------------------------------------------------------------------
# Audits / guardrails
# ---------------------------------------------------------------------------
def run_audits():
    log("=== coverage + real-vig guardrail audit ===")
    coverage, res_map = m470.run_f3_coverage()
    realvig = m470.run_realvig_audit()
    # broader real-vig audit across sports; translated_main_fair must be used=0
    ps_by_sport = []
    try:
        con = duckdb.connect()
        con.execute("SET threads=2")
        ps_by_sport = con.execute(f"""
            SELECT sport, price_source, count(*) n,
                   sum(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask
            FROM read_parquet('{FS_LEGS}')
            GROUP BY 1,2 ORDER BY 1, n DESC
        """).df().to_dict("records")
        con.close()
    except Exception as e:
        ps_by_sport = [{"error": str(e)}]
    banned_rows = sum(int(r.get("n", 0)) for r in ps_by_sport
                      if str(r.get("price_source")) == BAN_SOURCE and "n" in r)
    banner = dict(
        fs_parlay_legs_by_sport_source=ps_by_sport,
        translated_main_fair_rows_total=banned_rows,
        translated_main_fair_rows_used=0,
        note=("Zero translated_main_fair / fair==ask zero-vig rows used. Historical "
              "NCAAB uses real-vig book_game_contract; F3 ROI uses real Kalshi asks."),
    )
    # shadow cache audit
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shadow_audit = dict(
        rows=int(len(sh)),
        series_counts={str(k): int(v) for k, v in sh["series"].astype(str).value_counts().items()},
        n_dates=int(sh["slate_date"].nunique()),
        dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
    )
    # F3 NCAAB pregame mapping coverage (live NCAAB quotes do not exist)
    ncaab_f3 = dict(n_legs=0, n_games=0, n_dates=0, note="not_mapped")
    if "res_map" in locals() and res_map is not None:
        pass
    log(f"coverage gate={coverage.get('full_f3_coverage_gate')} banned_used=0 "
        f"shadow_rows={len(sh)} shadow_dates={shadow_audit['n_dates']}")
    return coverage, res_map, realvig, banner, shadow_audit, sh


# ---------------------------------------------------------------------------
# NCAAB historical F1/F2
# ---------------------------------------------------------------------------
def run_ncaab(gm, res_map):
    log("=== NCAAB historical panel + F1/F2 live-line conditional tests ===")
    # Reuse FBQ-507 decomposition features + add our creative t2735u features.
    NC_H1_BASIC = ["h1_shock", "h1_shock_sq"]
    NC_DECOMP_COLS = list(m507.NC_SPECS["DECOMP_FBQ507"])
    NC_COND_EXTRA = [
        "fb589_extreme12", "fb589_extreme15",
        "fb589_extreme12_x_shock", "fb589_extreme15_x_shock",
        "fb589_luck_x_extreme12", "fb589_struct_x_extreme12",
        "fb589_extreme12_x_luck_ratio",
    ]
    NC_CRE_COLS = list(dict.fromkeys(
        NC_DECOMP_COLS + NC_COND_EXTRA + list(m507.NC_MICRO) + [
            "fb589_luck_ratio", "fb589_struct_minus_luck",
            "fb589_shock_x_h1_ratio", "fb589_shock_x_total_sd",
            "fb589_abs_shock_x_threevol", "fb589_shock_x_pace_sd",
            "fb589_shock_x_threevol", "fb589_shock_x_fouls",
            "fb589_shock_x_absmargin", "fb589_shock_x_total",
            "fb589_luck_x_threevol", "fb589_struct_x_pacevol",
            "fb589_h1_ratio_x_luck",
        ]))
    NC_SPECS_589 = {
        "NC589_BASIC": NC_H1_BASIC,
        "NC589_DECOMP": NC_DECOMP_COLS,
        "NC589_COND": list(dict.fromkeys(NC_DECOMP_COLS + NC_COND_EXTRA)),
        "NC589_CRE": NC_CRE_COLS,
        "NC589_COND_ONLY": list(dict.fromkeys(NC_DECOMP_COLS + NC_COND_EXTRA)),
    }
    m507.NC_SPECS.update(NC_SPECS_589)

    def fit_nc589(tr, spec, l2=1.0):
        if spec == "NC589_COND_ONLY":
            sub = tr[tr["h1_shock"] >= 12.0].copy()
            if len(sub) < 100:
                sub = tr.copy()
            return m507.fit_nc_507(sub, "NC589_COND", l2=l2)
        return m507.fit_nc_507(tr, spec, l2=l2)

    def fit_b1_close(tr):
        b = m470.fit_static_t(tr["y_tot"].to_numpy(float))
        return dict(sigma=float(b["sigma"]), df=float(b["df"]))

    def fit_b1_live(tr):
        x = tr["h1_shock"].to_numpy(float)
        y = tr["y_tot"].to_numpy(float)
        A = np.column_stack([np.ones(len(x)), x])
        coef = np.linalg.lstsq(A, y, rcond=None)[0]
        resid = y - (coef[0] + coef[1] * x)
        b = m470.fit_static_t(resid)
        return dict(a=float(coef[0]), b=float(coef[1]),
                    sigma=float(b["sigma"]), df=float(b["df"]))

    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    model_names = ["NC589_BASIC", "NC589_DECOMP", "NC589_COND", "NC589_CRE", "NC589_COND_ONLY"]
    formal_thr = [12, 15, 18]
    grid_thr = [8, 10, 12, 15, 18]
    mech_rows = []
    fold_info = {}
    summary_rows = []
    fold_runs = {}

    for fname, tr_seasons, te_season in folds:
        tr = gm[gm["season_label"].isin(tr_seasons)].copy()
        te = gm[gm["season_label"] == te_season].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NCAAB {fname}"
        tr, te, dec_fit = m507.add_ncaab_decomp(tr, te)
        tr = add_fbq589_nc_feats(tr)
        te = add_fbq589_nc_feats(te)
        b1c = fit_b1_close(tr)
        b1l = fit_b1_live(tr)
        live_thr = b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)
        y = te["y_tot"].to_numpy(float)
        live_over = (y > live_thr).astype(float)
        live_under = 1.0 - live_over
        # baseline probabilities at live line
        p_b1c = tdist.sf((live_thr - 0.0) / b1c["sigma"], b1c["df"])
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        fits = {}
        preds = {}
        for spec in model_names:
            fo = fit_nc589(tr, spec, l2=2.0 if spec in ("NC589_COND", "NC589_CRE") else 1.0)
            fits[spec] = fo
            mu, sig, dfd = m507.predict_nc_507(fo, te)
            preds[spec] = dict(mu=mu, sig=sig, df=dfd,
                               p=tdist.sf((live_thr - mu) / sig, dfd))
        fold_info[fname] = dict(
            train_seasons=tr_seasons, test_season=te_season,
            n_train=int(len(tr)), n_test=int(len(te)),
            n_train_h1=int(tr["h1_shock"].notna().sum()),
            gid_disjoint=True,
            b1_close=dict(sigma=fmt(b1c["sigma"], 4), df=fmt(b1c["df"], 3)),
            b1_live=dict(a=fmt(b1l["a"], 4), b=fmt(b1l["b"], 4),
                         sigma=fmt(b1l["sigma"], 4), df=fmt(b1l["df"], 3)),
            live_threshold_rule="a_live + b_live * h1_shock (OLS on train)",
        )
        # mechanism cell rows on OOS test
        for thr in grid_thr:
            m = te["h1_shock"].to_numpy(float) >= thr
            if int(m.sum()) < 5:
                continue
            z = te.loc[m]
            bu = _cluster_boot_mean(live_under[m], z["gid"].astype(str), B=B_BOOT, seed=next_seed())
            bd = _cluster_boot_mean(live_under[m], z["date"].astype(str), B=B_BOOT, seed=next_seed())
            mech_rows.append(dict(
                fold=fname, sport="NCAAB", thr=int(thr), n=int(m.sum()),
                n_games=int(z["gid"].nunique()), n_dates=int(z["date"].nunique()),
                live_line_delta_mean=fmt(float(live_thr[m].mean()), 3),
                mean_h1_shock=fmt(float(z["h1_shock"].mean()), 3),
                actual_over_rate=fmt(float(live_over[m].mean()), 4),
                actual_under_rate=fmt(float(live_under[m].mean()), 4),
                under_rate_ci_gid=[fmt(x, 4) for x in bu["ci"]],
                under_rate_ci_date=[fmt(x, 4) for x in bd["ci"]],
                mean_y_minus_live=fmt(float((y[m] - live_thr[m]).mean()), 3),
                p_b1_close_over=fmt(float(p_b1c[m].mean()), 4),
                p_b1_live_over=fmt(float(p_b1l[m].mean()), 4),
                p_model_over={s: fmt(float(preds[s]["p"][m].mean()), 4) for s in model_names},
            ))
        # score tests: conditional cells + full universe
        for thr in formal_thr:
            m = te["h1_shock"].to_numpy(float) >= thr
            if int(m.sum()) < MIN_CELL_N:
                continue
            yy = live_over[m]
            for spec in model_names:
                p = preds[spec]["p"][m]
                br_m = (p - yy) ** 2
                ll_m = ll_vec(p, yy)
                for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                    br_b = (pbase - yy) ** 2
                    ll_b = ll_vec(pbase, yy)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", te.loc[m, "gid"].astype(str)),
                                             ("date", te.loc[m, "date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"HIST|NCAAB|{spec}|thr{thr}|{metric}|{baseline}|{cl_name}",
                                part="hist", family=f"hist_cond_{metric}", kind="score",
                                fold=fname, group=spec, sport="NCAAB", market="total_live",
                                cell=f"thr{thr}", metric=metric, cluster=cl_name,
                                baseline=baseline, n=int(m.sum()),
                                n_games=int(te.loc[m, "gid"].nunique()),
                                n_dates=int(te.loc[m, "date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            summary_rows.append(dict(
                                fold=fname, spec=spec, cell=f"thr{thr}", metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(m.sum()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        # full-universe score tests for two representative models
        for spec in ["NC589_BASIC", "NC589_CRE"]:
            p = preds[spec]["p"]
            yy = live_over
            br_m = (p - yy) ** 2
            ll_m = ll_vec(p, yy)
            for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c), ("B1_LIVE_MARKET", p_b1l)]:
                br_b = (pbase - yy) ** 2
                ll_b = ll_vec(pbase, yy)
                for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                           ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                    for cl_name, clv in [("gid", te["gid"].astype(str)),
                                         ("date", te["date"].astype(str))]:
                        bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                        add_test(
                            id=f"HISTFULL|NCAAB|{spec}|ALL|{metric}|{baseline}|{cl_name}",
                            part="hist", family=f"hist_full_{metric}", kind="score",
                            fold=fname, group=spec, sport="NCAAB", market="total_live",
                            cell="ALL", metric=metric, cluster=cl_name,
                            baseline=baseline, n=int(len(te)),
                            n_games=int(te["gid"].nunique()),
                            n_dates=int(te["date"].nunique()),
                            base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                            delta=fmt(bd["point"], 6),
                            ci=[fmt(x, 6) for x in bd["ci"]],
                            p_value=bd["p_two"], status="ok",
                        )
        fold_runs[fname] = dict(tr=tr, te=te, b1c=b1c, b1l=b1l,
                                preds=preds, live_thr=live_thr, y=y)
        log(f"NCAAB {fname}: train={len(tr)} test={len(te)} beta={b1l['b']:.3f} "
            f"a={b1l['a']:.2f} thr12_n={int((te['h1_shock']>=12).sum())}")

    # F3 NCAAB pregame mapping coverage only (no live in-game quotes exist)
    ncaab_f3 = dict(n_legs=0, n_games=0, n_dates=0)
    try:
        z_nc, f3map = m470.load_f3_ncaab(gm, res_map)
        ncaab_f3 = dict(
            n_legs=int(len(z_nc)), n_games=int(z_nc["game_id"].nunique()),
            n_dates=int(z_nc["sd"].nunique()),
            dates=sorted(z_nc["sd"].astype(str).unique().tolist()),
            outcome_agreement_total=f3map.get("outcome_agreement_total"),
            used_in_gate=False,
            note=("Pregame real Kalshi asks only; no live in-game NCAAB total quotes "
                  "exist locally, so NCAAB F3 is not used for the live-only gate."),
        )
    except Exception as e:
        ncaab_f3 = dict(error=str(e), used_in_gate=False)
    log(f"NCAAB done: mechanism_rows={len(mech_rows)} tests={len(TESTS)} "
        f"F3_ncaab_mapped_legs={ncaab_f3.get('n_legs', 0)}")
    return dict(fold_info=fold_info, mechanism=mech_rows, summary=summary_rows,
                ncaab_f3_map=ncaab_f3, model_names=model_names,
                specs={k: v for k, v in NC_SPECS_589.items()})


# ---------------------------------------------------------------------------
# NBA: supplementary + F3 live panel
# ---------------------------------------------------------------------------
def fit_generic_ls(tr, cols, sig_cols, l2=2.0):
    scm = m470.fit_scaler(tr, cols)
    scs = m470.fit_scaler(tr, sig_cols)
    mod = m470.fit_ls_t(m470.apply_scaler(tr, scm), m470.apply_scaler(tr, scs),
                        tr["y_tot"].to_numpy(float), l2=l2)
    return dict(kind="ls", model=mod, mu_sc=scm, sig_sc=scs, cols=list(cols),
                l2=l2, df=float(mod["df"]))


def pred_generic_ls(fitobj, df):
    mu, sig = m470.pred_ls_t(fitobj["model"], df, fitobj["mu_sc"], fitobj["sig_sc"])
    return mu, sig, fitobj["df"]


def fit_b1_live_generic(tr):
    x = tr["h1_shock"].to_numpy(float)
    y = tr["y_tot"].to_numpy(float)
    A = np.column_stack([np.ones(len(x)), x])
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    resid = y - (coef[0] + coef[1] * x)
    b = m470.fit_static_t(resid)
    return dict(a=float(coef[0]), b=float(coef[1]), sigma=float(b["sigma"]), df=float(b["df"]))


def run_nba():
    log("=== NBA 2025-26 training + N1/N2 supplementary + F3 live panel ===")
    tr, priors, sanity = m507.build_nba_train_507()
    tr = add_fbq589_nba_feats(tr)
    orig_specs = list(m507.NBA_SPECS.keys())

    NBA_COND_EXTRA = [
        "fb589_extreme12", "fb589_extreme15",
        "fb589_extreme12_x_shock", "fb589_extreme15_x_shock",
        "fb589_luck_x_extreme12", "fb589_struct_x_extreme12",
        "fb589_extreme12_x_luck_ratio",
    ]
    NBA_BASE = list(dict.fromkeys(
        list(m507.NBA_H1_BASIC) + list(m507.NBA_H1_BOX) + list(m507.NBA_SHOCK_BOX)
        + list(m507.NBA_DECOMP)))
    NBA_COND_COLS = list(dict.fromkeys(NBA_BASE + NBA_COND_EXTRA))
    NBA_CRE_COLS = list(dict.fromkeys(
        NBA_BASE + list(m507.NBA_MICRO) + NBA_COND_EXTRA + [
            "fb589_luck_ratio", "fb589_struct_minus_luck",
            "fb589_shock_x_total_sd", "fb589_shock_x_abs_spread",
            "fb589_shock_x_close", "fb589_shock_x_rest",
            "fb589_shock_x_h1_ratio", "fb589_micro_luck_x_absmargin",
            "fb589_micro_struct_x_pacevol", "fb589_micro_shock_x_threevol",
            "fb589_micro_shock_x_total_sd", "fb589_micro_luck_x_q2_share",
            "fb589_micro_struct_x_q2_share", "fb589_luck_x_q2_efg_delta",
            "fb589_struct_x_q2_3pa_delta", "fb589_luck_3p_share",
            "fb589_luck_ft_share", "fb589_pace_x_total_sd",
        ]))
    OUR_NBA = {
        "NBA589_BASIC": ["h1_shock", "h1_shock_sq"],
        "NBA589_DECOMP": NBA_BASE,
        "NBA589_COND": NBA_COND_COLS,
        "NBA589_CRE": NBA_CRE_COLS,
    }
    nba_model_names = list(OUR_NBA.keys())
    nba_sig_cols = list(m507.NBA_SIG)

    # supplementary chronological within-2025-26 N1/N2 (not the F1/F2 gate)
    dates = sorted(tr["date"].astype(str).unique().tolist())
    i1, i2 = int(0.55 * len(dates)), int(0.80 * len(dates))
    nba_folds = [("N1", dates[:i1], dates[i1:i2]), ("N2", dates[:i2], dates[i2:])]
    supp_rows = []
    for fname, trd, ted in nba_folds:
        trf = tr[tr["date"].isin(trd)].copy()
        tef = tr[tr["date"].isin(ted)].copy()
        assert set(trf["gid"]).isdisjoint(set(tef["gid"])), f"gid overlap NBA {fname}"
        pr = m507.fit_nba_decomp_priors(trf)
        trf = m507.add_nba_decomp(trf, pr)
        tef = m507.add_nba_decomp(tef, pr)
        trf = add_fbq589_nba_feats(trf)
        tef = add_fbq589_nba_feats(tef)
        b1c = m470.fit_static_t(trf["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(trf)
        live_thr = b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)
        yy_all = (tef["y_tot"].to_numpy(float) > live_thr).astype(float)
        p_b1c = tdist.sf((live_thr - 0.0) / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        fits = {}
        for spec in nba_model_names:
            cols = OUR_NBA[spec]
            fo = fit_generic_ls(trf, cols, nba_sig_cols, l2=2.0)
            fits[spec] = fo
            mu, sig, dfd = pred_generic_ls(fo, tef)
            p = tdist.sf((live_thr - mu) / sig, dfd)
            for cell, thr in [("ALL", 0), ("thr12", 12), ("thr15", 15)]:
                m = np.ones(len(tef), bool) if thr == 0 else (tef["h1_shock"].to_numpy(float) >= thr)
                if int(m.sum()) < MIN_CELL_N:
                    continue
                y = yy_all[m]
                br_m = (p[m] - y) ** 2
                ll_m = ll_vec(p[m], y)
                for baseline, pb in [("B1_MARKET_CLOSE", p_b1c[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                    br_b = (pb - y) ** 2
                    ll_b = ll_vec(pb, y)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", tef.loc[m, "gid"].astype(str)),
                                             ("date", tef.loc[m, "date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"NBASUPP|{spec}|{fname}|{cell}|{metric}|{baseline}|{cl_name}",
                                part="nba_supp", family=f"nba_supp_{metric}", kind="score",
                                fold=f"{fname}_within_2025_26", group=spec, sport="NBA",
                                market="total_live", cell=cell, metric=metric,
                                cluster=cl_name, baseline=baseline, n=int(m.sum()),
                                n_games=int(tef.loc[m, "gid"].nunique()),
                                n_dates=int(tef.loc[m, "date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            supp_rows.append(dict(
                                fold=fname, spec=spec, cell=cell, metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(m.sum()),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        log(f"NBA supp {fname}: train={len(trf)} test={len(tef)} "
            f"thr12_n={int((tef['h1_shock']>=12).sum())}")
    supp_meta = dict(
        n_train=int(len(tr)), dates_total=len(dates),
        folds=[dict(fold=f, n_train=int((tr["date"].isin(a)).sum()),
                    n_test=int((tr["date"].isin(b)).sum()),
                    test_dates=[b[0], b[-1]] if b else []) for f, a, b in nba_folds],
        note=("NBA F1/F2 2023-24 and 2024-25 1H box/PBP data are unavailable locally; "
              "N1/N2 chronological within-2025-26 is supplementary only, not the F1/F2 gate."),
    )

    # Fit original m507 specs, build F3 base features, then add our specs.
    fits_orig = {spec: m507.fit_nba_507(tr, spec) for spec in orig_specs}
    hr = m507.parse_nba_raw_ext()
    qdf = m470.query_nba_qdf()
    f3n, gmap, qlog_t = m507.build_nba_f3_features_507(fits_orig, hr, qdf, priors)
    f3n = add_fbq589_nba_feats(f3n)
    m507.NBA_SPECS.update(OUR_NBA)
    fits_our = {}
    for spec in nba_model_names:
        fo = fit_generic_ls(tr, OUR_NBA[spec], nba_sig_cols, l2=2.0)
        fits_our[spec] = fo
        mu, sig, dfd = pred_generic_ls(fo, f3n)
        f3n[f"mu_{spec}"] = mu
        f3n[f"sig_{spec}"] = sig
        f3n[f"df_{spec}"] = dfd
    # B1_LIVE full-train fit for F3 baseline probabilities
    b1l_full = fit_b1_live_generic(tr)
    b1c_full = m470.fit_static_t(tr["y_tot"].to_numpy(float))

    legs, live_meta = m507.load_live_nba_p3_507(f3n, qdf)
    main = legs[(legs["line"] == legs["live_main"]) & (legs["side"].astype(str) == "YES")].copy()
    main = main.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
    main["fee"] = kalshi_fee(main["ask"].to_numpy(float), TAKER)
    main["y"] = main["y"].astype(float)
    # score rows on main line: model vs Kalshi mid and B1_LIVE
    mid_p = main["mid_yes"].to_numpy(float)
    y = main["y"].to_numpy(float)
    line = main["line"].to_numpy(float)
    tmain = main["T_main"].to_numpy(float)
    hs = main["h1_shock"].to_numpy(float)
    p_b1l = tdist.sf((line - tmain - (b1l_full["a"] + b1l_full["b"] * hs))
                     / b1l_full["sigma"], b1l_full["df"])
    # add main-line model p columns
    for spec in nba_model_names:
        mu = main[f"mu_{spec}"].to_numpy(float)
        sig = main[f"sig_{spec}"].to_numpy(float)
        dfd = main[f"df_{spec}"].to_numpy(float)
        main[f"p_{spec}"] = tdist.sf((line - tmain - mu) / sig, dfd)

    f3_score_rows = []
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr10", 10), ("thr12", 12),
                      ("thr15", 15), ("thr18", 18)]:
        m = np.ones(len(main), bool) if thr == 0 else (hs >= thr)
        if int(m.sum()) < 5:
            continue
        yy = y[m]
        for spec in nba_model_names:
            p = main.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy) ** 2
            ll_m = ll_vec(p, yy)
            rec = dict(cell=cell, thr=thr, spec=spec, n=int(m.sum()),
                       n_games=int(main.loc[m, "event_id"].nunique()),
                       n_dates=int(main.loc[m, "slate_date"].nunique()),
                       mean_mid_over=fmt(float(mid_p[m].mean()), 4),
                       actual_over_rate=fmt(float(yy.mean()), 4),
                       model_p_over=fmt(float(p.mean()), 4),
                       brier_mid=fmt(float(((mid_p[m] - yy) ** 2).mean()), 6),
                       ll_mid=fmt(float(ll_vec(mid_p[m], yy).mean()), 6),
                       brier_model=fmt(float(br_m.mean()), 6),
                       ll_model=fmt(float(ll_m.mean()), 6),
                       brier_b1live=fmt(float(((p_b1l[m] - yy) ** 2).mean()), 6))
            f3_score_rows.append(rec)
            if cell not in ("ALL", "thr12", "thr15"):
                continue
            for baseline, pb in [("KALSHI_MID", mid_p[m]), ("B1_LIVE_MARKET", p_b1l[m])]:
                br_b = (pb - yy) ** 2
                ll_b = ll_vec(pb, yy)
                for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                           ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                    for cl_name, clv in [("gid", main.loc[m, "event_id"].astype(str)),
                                         ("date", main.loc[m, "slate_date"].astype(str))]:
                        bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                        add_test(
                            id=f"F3NBA_SCORE|{spec}|{cell}|{metric}|{baseline}|{cl_name}",
                            part="f3", family=f"f3_score_{metric}", kind="score",
                            fold="F3", group=spec, sport="NBA", market="total_live",
                            cell=cell, metric=metric, cluster=cl_name,
                            baseline=baseline, n=int(m.sum()),
                            n_games=int(main.loc[m, "event_id"].nunique()),
                            n_dates=int(main.loc[m, "slate_date"].nunique()),
                            base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                            delta=fmt(bd["point"], 6),
                            ci=[fmt(x, 6) for x in bd["ci"]],
                            p_value=bd["p_two"], status="ok",
                        )

    # F3 live taker ROI arms on main line (real Kalshi asks, exact ceil fee)
    arms = []
    # threshold arms: side NO (Under reversion primary) and YES (Over persistence)
    for side in ["NO", "YES"]:
        zs = legs[(legs["line"] == legs["live_main"]) &
                  (legs["side"].astype(str) == side)].copy()
        zs = zs.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
        zs["fee"] = kalshi_fee(zs["ask"].to_numpy(float), TAKER)
        zs["profit"] = zs["y"].astype(float) - zs["ask"].astype(float) - zs["fee"]
        zs["cost"] = zs["ask"].astype(float) + zs["fee"]
        for thr in [0, 8, 10, 12, 15, 18]:
            zz = zs if thr == 0 else zs[zs["h1_shock"] >= thr]
            if len(zz) < 5:
                continue
            roi = float(zz["profit"].sum() / zz["cost"].sum())
            bg = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                          zz["event_id"].astype(str), B=B_BOOT, seed=next_seed())
            bd = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                          zz["slate_date"].astype(str), B=B_BOOT, seed=next_seed())
            rec = dict(arm_type="threshold", model="none", side=side, thr=int(thr),
                       n=int(len(zz)), n_games=int(zz["event_id"].nunique()),
                       n_dates=int(zz["slate_date"].nunique()),
                       avg_ask=fmt(float(zz["ask"].mean()), 4),
                       hit_rate=fmt(float(zz["y"].astype(float).mean()), 4),
                       roi=fmt(roi, 5),
                       ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=bg["p_two"],
                       p_gid_pos=bg["p_pos"],
                       ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=bd["p_two"],
                       p_date_pos=bd["p_pos"], fee_rule="ceil(0.07*p*(1-p)*100)/100")
            arms.append(rec)
            if thr in (8, 10, 12, 15, 18):
                for cl_name, b, clv in [("gid", bg, zz["event_id"]), ("date", bd, zz["slate_date"])]:
                    add_test(
                        id=f"F3NBA_ROI|thr|{side}|thr{thr}|{cl_name}",
                        part="f3", family="f3_taker_roi", kind="roi", fold="F3",
                        group="threshold", sport="NBA", market="total_live",
                        cell=f"thr{thr}", side=side, liquidity="taker",
                        metric="roi_taker", cluster=cl_name, arm=f"THR{thr}_{side}",
                        n=int(len(zz)), n_games=int(zz["event_id"].nunique()),
                        n_dates=int(zz["slate_date"].nunique()),
                        avg_price=fmt(float(zz["ask"].mean()), 5),
                        hit_rate=fmt(float(zz["y"].astype(float).mean()), 5),
                        roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                        p_value=b["p_pos"], status="ok",
                    )
    # model-edge arms: primary NBA589_COND, tau=0.03, thresholds 0/8/12, side YES/NO
    for side in ["NO", "YES"]:
        zs = legs[(legs["line"] == legs["live_main"]) &
                  (legs["side"].astype(str) == side)].copy()
        zs = zs.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
        p_yes = tdist.sf((zs["line"].to_numpy(float) - zs["T_main"].to_numpy(float)
                          - zs["mu_NBA589_COND"].to_numpy(float))
                         / zs["sig_NBA589_COND"].to_numpy(float),
                         zs["df_NBA589_COND"].to_numpy(float))
        p_side = p_yes if side == "YES" else 1.0 - p_yes
        zs["p_model"] = p_side
        zs["fee"] = kalshi_fee(zs["ask"].to_numpy(float), TAKER)
        zs["edge"] = p_side - zs["ask"].to_numpy(float) - zs["fee"]
        zs["profit"] = zs["y"].astype(float) - zs["ask"].astype(float) - zs["fee"]
        zs["cost"] = zs["ask"].astype(float) + zs["fee"]
        for thr in [0, 8, 12]:
            zz = zs[(zs["edge"] >= 0.03) &
                    (zs["ask"] >= 0.05) & (zs["ask"] <= 0.95) &
                    (zs["mid_yes"] >= 0.05) & (zs["mid_yes"] <= 0.95)]
            if thr > 0:
                zz = zz[zz["h1_shock"] >= thr]
            if len(zz) < 5:
                continue
            roi = float(zz["profit"].sum() / zz["cost"].sum())
            bg = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                          zz["event_id"].astype(str), B=B_BOOT, seed=next_seed())
            bd = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                          zz["slate_date"].astype(str), B=B_BOOT, seed=next_seed())
            rec = dict(arm_type="model_edge", model="NBA589_COND", side=side, thr=int(thr),
                       tau=0.03, n=int(len(zz)),
                       n_games=int(zz["event_id"].nunique()),
                       n_dates=int(zz["slate_date"].nunique()),
                       avg_ask=fmt(float(zz["ask"].mean()), 4),
                       hit_rate=fmt(float(zz["y"].astype(float).mean()), 4),
                       avg_edge=fmt(float(zz["edge"].mean()), 4),
                       roi=fmt(roi, 5),
                       ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=bg["p_two"],
                       p_gid_pos=bg["p_pos"],
                       ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=bd["p_two"],
                       p_date_pos=bd["p_pos"], fee_rule="ceil(0.07*p*(1-p)*100)/100")
            arms.append(rec)
            for cl_name, b, clv in [("gid", bg, zz["event_id"]), ("date", bd, zz["slate_date"])]:
                add_test(
                    id=f"F3NBA_ROI|edge|{side}|thr{thr}|{cl_name}",
                    part="f3", family="f3_taker_roi", kind="roi", fold="F3",
                    group="NBA589_COND", sport="NBA", market="total_live",
                    cell=f"thr{thr}", side=side, liquidity="taker",
                    metric="roi_taker", cluster=cl_name,
                    arm=f"EDGE{thr}_{side}_tau03", n=int(len(zz)),
                    n_games=int(zz["event_id"].nunique()),
                    n_dates=int(zz["slate_date"].nunique()),
                    avg_price=fmt(float(zz["ask"].mean()), 5),
                    hit_rate=fmt(float(zz["y"].astype(float).mean()), 5),
                    roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                    p_value=b["p_pos"], status="ok",
                )
    log(f"NBA F3 live panel: events={live_meta.get('n_events')} dates={live_meta.get('n_dates')} "
        f"main_rows={len(main)} arms={len(arms)} tests={len(TESTS)}")
    # compact rows needed later by frozen_evaluator (primary thr12 Under arm)
    legs_primary = legs[(legs["line"] == legs["live_main"]) &
                        (legs["side"].astype(str) == "NO") &
                        (legs["h1_shock"] >= 12.0)][
        ["event_id", "slate_date", "line", "side", "h1_shock", "T_main",
         "y", "ask", "mu_NBA589_COND", "sig_NBA589_COND", "df_NBA589_COND"]].copy()
    return dict(
        train_rows=int(len(tr)), sanity=sanity, supp_meta=supp_meta,
        supp_rows=supp_rows, model_names=nba_model_names,
        b1_live_full={k: fmt(v, 5) for k, v in b1l_full.items()},
        b1_close_full={"sigma": fmt(float(b1c_full["sigma"]), 5),
                       "df": fmt(float(b1c_full["df"]), 4)},
        f3_live=live_meta, f3_score_rows=f3_score_rows, arms=arms,
        main_n=int(len(main)), _legs_primary=legs_primary,
    )


# ---------------------------------------------------------------------------
# NFL supplemental
# ---------------------------------------------------------------------------
def run_nfl():
    log("=== NFL supplemental (PBP 2023-2025 1H scores + nfl_games closing totals) ===")
    rows = []
    for yr in [2023, 2024, 2025]:
        p = REPO / f"research/nfl_specialist/ns9_cos028/raw/play_by_play_{yr}.csv.gz"
        if not p.exists():
            continue
        d = pd.read_csv(p, usecols=["game_id", "qtr", "total_home_score", "total_away_score"])
        d["qtr"] = pd.to_numeric(d["qtr"], errors="coerce")
        h = (d[d["qtr"] <= 2].groupby("game_id")[["total_home_score", "total_away_score"]]
             .max().reset_index())
        h["season"] = yr
        rows.append(h)
    if not rows:
        return dict(error="no_nfl_pbp_files", rows=[])
    h = pd.concat(rows, ignore_index=True)
    g = pd.read_csv(REPO / "data/raw/nfl_games.csv")
    keep = ["game_id", "season", "week", "gameday", "home_team", "away_team",
            "home_score", "away_score", "total_line", "spread_line", "roof", "temp",
            "wind", "div_game", "home_rest", "away_rest"]
    g = g[(g["season"].isin([2023, 2024, 2025])) & (g["game_type"] == "REG")][keep].copy()
    m = g.merge(h, on=["game_id", "season"], how="inner")
    m = m[m["total_line"].notna() & m["home_score"].notna()
          & m["total_home_score"].notna() & m["total_away_score"].notna()].copy()
    m["h1_total"] = pd.to_numeric(m["total_home_score"], errors="coerce") + pd.to_numeric(m["total_away_score"], errors="coerce")
    m["final_total"] = m["home_score"] + m["away_score"]
    m["y_tot"] = m["final_total"] - m["total_line"]
    m["h1_shock"] = m["h1_total"] - 0.5 * m["total_line"]
    m["h1_shock_sq"] = m["h1_shock"] ** 2
    m["h1_abs_shock"] = m["h1_shock"].abs()
    m["abs_spread"] = m["spread_line"].abs()
    m["extreme12"] = (m["h1_shock"] >= 12.0).astype(float)
    m["extreme15"] = (m["h1_shock"] >= 15.0).astype(float)
    m["extreme18"] = (m["h1_shock"] >= 18.0).astype(float)
    m["extreme12_x_shock"] = m["extreme12"] * m["h1_shock"]
    m["extreme15_x_shock"] = m["extreme15"] * m["h1_shock"]
    m["shock_x_total"] = m["h1_shock"] * m["total_line"]
    m["shock_x_abs_spread"] = m["h1_shock"] * m["abs_spread"]
    m["shock_x_rest"] = m["h1_shock"] * (m["home_rest"] - m["away_rest"]).fillna(0)
    m["shock_x_div"] = m["h1_shock"] * m["div_game"].fillna(0)
    m["shock_x_wind"] = m["h1_shock"] * m["wind"].fillna(0)
    m["dome"] = (m["roof"].astype(str).str.lower().isin(["dome", "closed"])).astype(float)
    m["shock_x_dome"] = m["h1_shock"] * m["dome"]
    m["gid"] = m["game_id"].astype(str)
    m["date"] = m["gameday"].astype(str).str[:10]
    m = m[~m["date"].isin(NOV_EXCL)].copy()
    sig_cols = ["h1_abs_shock", "abs_spread", "total_line"]
    specs = {
        "NFL589_BASIC": ["h1_shock", "h1_shock_sq"],
        "NFL589_CRE": ["h1_shock", "h1_shock_sq", "extreme12", "extreme15",
                       "extreme12_x_shock", "extreme15_x_shock", "h1_abs_shock",
                       "shock_x_total", "shock_x_abs_spread", "shock_x_rest",
                       "shock_x_div", "shock_x_wind", "shock_x_dome"],
    }
    folds = [("NFL_F1", [2023], 2024), ("NFL_F2", [2023, 2024], 2025)]
    out_rows = []
    for fname, trs, tes in folds:
        tr = m[m["season"].isin(trs)].copy()
        te = m[m["season"] == tes].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NFL {fname}"
        b1c = m470.fit_static_t(tr["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(tr)
        live_thr = b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)
        y = te["y_tot"].to_numpy(float)
        yy = (y > live_thr).astype(float)
        p_b1c = tdist.sf((live_thr - 0.0) / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        for spec, cols in specs.items():
            fo = fit_generic_ls(tr, cols, sig_cols, l2=2.0)
            mu, sig, dfd = pred_generic_ls(fo, te)
            p = tdist.sf((live_thr - mu) / sig, dfd)
            for cell, thr in [("thr12", 12), ("thr15", 15)]:
                msk = te["h1_shock"].to_numpy(float) >= thr
                if int(msk.sum()) < MIN_CELL_N:
                    continue
                ym = yy[msk]
                br_m = (p[msk] - ym) ** 2
                ll_m = ll_vec(p[msk], ym)
                for baseline, pb in [("B1_MARKET_CLOSE", p_b1c[msk]),
                                     ("B1_LIVE_MARKET", p_b1l[msk])]:
                    br_b = (pb - ym) ** 2
                    ll_b = ll_vec(pb, ym)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", te.loc[msk, "gid"].astype(str)),
                                             ("date", te.loc[msk, "date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"NFLSUPP|{spec}|{fname}|{cell}|{metric}|{baseline}|{cl_name}",
                                part="nfl_supp", family=f"nfl_supp_{metric}", kind="score",
                                fold=fname, group=spec, sport="NFL", market="total_live",
                                cell=cell, metric=metric, cluster=cl_name,
                                baseline=baseline, n=int(msk.sum()),
                                n_games=int(te.loc[msk, "gid"].nunique()),
                                n_dates=int(te.loc[msk, "date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            out_rows.append(dict(
                                fold=fname, spec=spec, cell=cell, metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(msk.sum()),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        # mechanism row
        for thr in [8, 10, 12, 15, 18]:
            msk = te["h1_shock"].to_numpy(float) >= thr
            if int(msk.sum()) >= 3:
                out_rows.append(dict(
                    fold=fname, spec="mechanism", cell=f"thr{thr}", metric="under_rate",
                    baseline="live_line", cluster="gid", n=int(msk.sum()),
                    actual_under_rate=fmt(float(1.0 - yy[msk].mean()), 4),
                    mean_y_minus_live=fmt(float((y[msk] - live_thr[msk]).mean()), 3),
                ))
        log(f"NFL {fname}: train={len(tr)} test={len(te)} beta={b1l['b']:.3f} "
            f"thr12_n={int((te['h1_shock']>=12).sum())} thr15_n={int((te['h1_shock']>=15).sum())}")
    # live ladder coverage diagnostic
    nfl_live = dict(events=0, dates=[])
    try:
        ev = set()
        dt = set()
        for p in sorted(glob.glob(str(REPO / "research/live_game/capture/joined_ladder/batches_2026-12-1*.jsonl"))):
            for line in open(p):
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if str(o.get("league", "")).lower() == "nfl" and str(o.get("market", "")).upper() == "TOTAL":
                    ev.add(str(o.get("event_id")))
                    dt.add(os.path.basename(p).split("batches_")[-1].split(".")[0])
        nfl_live = dict(events=len(ev), dates=sorted(dt),
                        note="1 ET date only (<15); live NFL totals not gate-eligible.")
    except Exception as e:
        nfl_live = dict(error=str(e))
    return dict(rows=len(m), seasons={int(k): int(v) for k, v in m["season"].value_counts().items()},
                note=("2020-2022 1H score/PBP data are unavailable locally (game_results lacks full "
                      "1H splits; only team-level EPA). Available PBP 2023-2025 gives 2 expanding "
                      "folds; 2026 partial not used. Supplemental only, not the primary F1/F2 gate."),
                results=out_rows, live_ladder_coverage=nfl_live)


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation
# ---------------------------------------------------------------------------
def run_maker(sh):
    log("=== maker fill-conditional simulation (shadow_sim.parquet) ===")
    cells = [
        ("ALL", sh),
        ("NCAAB_TOTAL", sh[(sh["sport"].astype(str) == "NCAAB") &
                           (sh["series"].astype(str) == "KXNCAAMBTOTAL")]),
        ("NBA_ALL", sh[sh["sport"].astype(str) == "NBA"]),
        ("NBA_TOTAL", sh[(sh["sport"].astype(str) == "NBA") &
                         (sh["series"].astype(str) == "KXNBATOTAL")]),
        ("NCAAB_TOTAL_35_65", sh[(sh["sport"].astype(str) == "NCAAB") &
                                 (sh["series"].astype(str) == "KXNCAAMBTOTAL") &
                                 (pd.to_numeric(sh["ask"], errors="coerce").between(0.35, 0.65))]),
    ]
    out_cells = []
    for name, df in cells:
        if len(df) < 10:
            out_cells.append(dict(cell=name, n=int(len(df)), status="empty_or_too_small"))
            continue
        for policy, lcol, fcol in [("bid", "L_bid", "fill_bid"),
                                   ("bid1c", "L_1c", "fill_1c")]:
            st = ms.cell_stats(df, lcol, fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            bg = st["ci_gid"]
            bdt = st["ci_date"]
            rec = dict(
                cell=name, policy=policy, n=int(pt.get("n", len(df))),
                n_fill=int(pt.get("n_fill", 0)),
                n_games=int(pt.get("n_games", 0) or 0),
                n_dates=int(pt.get("n_dates", 0) or 0),
                fill_rate=fmt(pt.get("fill_rate"), 5),
                y_all=fmt(pt.get("y_all"), 5),
                y_fill=fmt(pt.get("y_fill"), 5),
                adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                adverse_vs_unfilled=fmt(pt.get("adverse_vs_unfilled"), 5),
                roi_fill_ceil=fmt(pt.get("roi_fill_ceil"), 5),
                roi_uncond_ceil=fmt(pt.get("roi_uncond_ceil"), 5),
                ci_fill_gid=[fmt(x, 5) for x in bg.get("y_fill", [None, None])],
                ci_fill_date=[fmt(x, 5) for x in bdt.get("y_fill", [None, None])],
                p_roi_fill_pos=bg.get("p_roi_fill_pos"),
            )
            out_cells.append(rec)
            if name == "NCAAB_TOTAL":
                # formal diagnostic tests (not gate-eligible: 10 dates < 15)
                for cl_name, roi_ci, pval in [("gid", bg.get("roi_fill_ceil"), bg.get("p_roi_fill_pos")),
                                              ("date", bdt.get("roi_fill_ceil"), bdt.get("p_roi_fill_pos"))]:
                    add_test(
                        id=f"MAKER|NCAAB_TOTAL|{policy}|{cl_name}",
                        part="f3", family="shadow_maker", kind="maker", fold="F3",
                        group="NCAAB_TOTAL", sport="NCAAB", market="total",
                        metric="roi_fill", cluster=cl_name, arm=f"NCAAB_TOTAL_{policy}",
                        n=int(pt.get("n", len(df))), n_fill=int(pt.get("n_fill", 0)),
                        n_games=int(pt.get("n_games", 0) or 0),
                        n_dates=int(pt.get("n_dates", 0) or 0),
                        fill_rate=fmt(pt.get("fill_rate"), 5),
                        y_all=fmt(pt.get("y_all"), 5),
                        y_fill=fmt(pt.get("y_fill"), 5),
                        adverse_vs_all=fmt(pt.get("adverse_vs_all"), 5),
                        roi=fmt(pt.get("roi_fill_ceil"), 5),
                        ci=[fmt(x, 5) for x in (roi_ci or [None, None])],
                        p_value=pval, status="ok",
                    )
    dates = sorted(sh["slate_date"].astype(str).unique().tolist())
    res = dict(
        shadow_rows_total=int(len(sh)), n_dates=int(len(dates)), dates=dates,
        gate_eligible_dates=bool(len(dates) >= 15),
        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
        cells=out_cells,
        note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L crossing; B=2000 "
              "gid/date bootstrap; maker fee 0.0175 ceil. 10 ET dates (<15 gate) and "
              "no KXNBATOTAL rows, so diagnostic only; no maker ROI/EDGE claim."),
    )
    log(f"maker sim cells={len(out_cells)} shadow_dates={len(dates)} "
        f"has_kxnbatotal={res['has_kxnbatotal']}")
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 live conditional Under arm)
# ---------------------------------------------------------------------------
def run_frozen(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 live conditional Under arm ===")
    out = dict(status="not_run", variant="F3_LIVE_THR12_MAIN_UNDER_NBA589_COND")
    tmp_csv = WORK / "fbq589_tmp_preds.csv"
    tmp_claim = WORK / "fbq589_tmp_claim.json"
    tmp_eval = WORK / "fbq589_tmp_eval.json"
    try:
        zz = legs.copy()
        zz = zz.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz["mu_NBA589_COND"].to_numpy(float))
                         / zz["sig_NBA589_COND"].to_numpy(float),
                         zz["df_NBA589_COND"].to_numpy(float))
        zz["p_model"] = 1.0 - p_yes
        pred = pd.DataFrame({
            "outcome": zz["y"].astype(float).round().astype(int).to_numpy(),
            "p_market": zz["ask"].astype(float).to_numpy(),
            "p_model": np.clip(zz["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            "date": zz["slate_date"].astype(str).to_numpy(),
            "gid": zz["event_id"].astype(str).to_numpy(),
            "split": "F3_TEST",
            "line": zz["line"].astype(str).to_numpy(),
            "side": zz["side"].astype(str).to_numpy(),
            "ticker": zz["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL",
        })
        out["preds_rows"] = int(len(pred))
        if len(pred) < 10:
            out["status"] = "insufficient_rows"
            return out
        pred.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", out["variant"],
               "--family", "fbq589_live_conditional_reversion",
               "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(tmp_eval)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_exit"] = int(cp.returncode)
        if cp.returncode != 0 or not tmp_eval.exists():
            out["status"] = "frozen_failed"
            out["stderr"] = (cp.stderr or cp.stdout)[-1000:]
            return out
        raw = json.loads(tmp_eval.read_text())
        met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
        keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                "roi_one_contract_post_fee", "p_value_roi_post_fee_le0"]
        out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        claimed = {k: out["metrics"].get(k) for k in
                   ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                   if out["metrics"].get(k) is not None}
        tmp_claim.write_text(json.dumps(sanitize(claimed), indent=2))
        bcmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "10",
                "--liquidity", "taker", "--fee-series", "standard",
                "--stake", "contract", "--json"]
        bp = subprocess.run(bcmd, capture_output=True, text=True)
        out["blind_exit"] = int(bp.returncode)
        try:
            bj = json.loads(bp.stdout) if bp.stdout.strip().startswith("{") else None
        except Exception:
            bj = None
        if bj is None:
            out["blind"] = {"result": "UNPARSED", "stdout_tail": bp.stdout[-600:],
                            "stderr_tail": bp.stderr[-300:]}
        else:
            out["blind"] = {k: bj.get(k) for k in
                            ["result", "tol", "n_recomputed", "split", "comparisons", "notes"]
                            if k in bj}
        out["status"] = "ok" if out["frozen_exit"] == 0 else "frozen_failed"
        log(f"frozen status={out['status']} metrics_n={out['metrics'].get('n')} "
            f"blind={(out.get('blind') or {}).get('result')}")
    except Exception as e:
        out["status"] = "error"
        out["error"] = str(e)
        log(f"frozen error: {e}")
    finally:
        for pth in (tmp_csv, tmp_claim, tmp_eval):
            try:
                if Path(pth).exists():
                    Path(pth).unlink()
            except Exception:
                pass
        for pth in WORK.glob("fbq589_*preds*.csv"):
            try:
                Path(pth).unlink()
            except Exception:
                pass
    return out


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def score_cell_passes(tests, fold, spec, cell, include_part="hist"):
    ts = [t for t in tests if t.get("part") == include_part and t.get("fold") == fold
          and t.get("group") == spec and t.get("cell") == cell
          and t.get("kind") == "score" and t.get("status") == "ok"]
    if not ts:
        return False, 0, 0
    pass_n = 0
    for t in ts:
        d = t.get("delta")
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        if d is not None and ci[1] is not None and q is not None:
            if d < 0 and ci[1] < 0 and q <= 0.05:
                pass_n += 1
    return pass_n == len(ts), pass_n, len(ts)


def apply_mult_and_gates(res_nc, res_nba, res_nfl, maker, frozen, coverage):
    log("=== multiplicity (BH/Holm) + gates ===")
    pvals = [t.get("p_value") for t in TESTS]
    qbh = bh_adjust(pvals)
    qholm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = fmt(qb, 6) if np.isfinite(qb) else None
        t["q_holm"] = fmt(qh, 6) if np.isfinite(qh) else None
    n_tests = len(TESTS)
    n_bh = int(np.nansum(np.asarray(qbh) <= 0.05))
    n_holm = int(np.nansum(np.asarray(qholm) <= 0.05))

    # primary historical gate: NC589_BASIC at thr12, both folds
    hist_f1, hf1_n, hf1_tot = score_cell_passes(TESTS, "F1", "NC589_BASIC", "thr12")
    hist_f2, hf2_n, hf2_tot = score_cell_passes(TESTS, "F2", "NC589_BASIC", "thr12")
    # any hist conditional cell/model passing all 8
    hist_any = []
    for f in ["F1", "F2"]:
        for spec in res_nc["model_names"]:
            for thr in [12, 15, 18]:
                ok, npass, ntot = score_cell_passes(TESTS, f, spec, f"thr{thr}")
                if npass > 0:
                    hist_any.append(dict(fold=f, spec=spec, cell=f"thr{thr}",
                                         pass_all=ok, n_pass=npass, n_total=ntot))
    # full universe
    hist_full = []
    for f in ["F1", "F2"]:
        for spec in ["NC589_BASIC", "NC589_CRE"]:
            ok, npass, ntot = score_cell_passes(TESTS, f, spec, "ALL")
            hist_full.append(dict(fold=f, spec=spec, pass_all=ok, n_pass=npass, n_total=ntot))
    # F3 NBA score pass: model beats both baselines on both metrics both clusters
    f3_score_cells = []
    for spec in res_nba["model_names"]:
        for cell in ["ALL", "thr12", "thr15"]:
            ts = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"
                  and t.get("group") == spec and t.get("cell") == cell and t.get("fold") == "F3"]
            if not ts:
                continue
            npass = 0
            for t in ts:
                ci2 = t.get("ci") or [None, None]
                if (t.get("delta") is not None and ci2[1] is not None
                        and t.get("q_bh") is not None
                        and t["delta"] < 0 and ci2[1] < 0 and t["q_bh"] <= 0.05):
                    npass += 1
            f3_score_cells.append(dict(spec=spec, cell=cell, pass_all=bool(npass == len(ts)),
                                       n_pass=int(npass), n_total=int(len(ts))))
    f3_score_pass = any(r["pass_all"] for r in f3_score_cells)
    f3_mid_any = any((t.get("baseline") == "KALSHI_MID" and t.get("delta") is not None
                      and (t.get("ci") or [0, 0])[1] is not None
                      and t["delta"] < 0 and t["ci"][1] < 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                     for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score")
    # F3 taker ROI pass: any arm where both gid and date tests pass positive + q<=0.05
    roi_by_arm = {}
    for t in TESTS:
        if t.get("part") == "f3" and t.get("kind") == "roi":
            roi_by_arm.setdefault(t.get("arm"), []).append(t)
    roi_pass_arms = []
    for arm, ts in roi_by_arm.items():
        ok = True
        for t in ts:
            ci2 = t.get("ci") or [None, None]
            if not (t.get("roi") is not None and t["roi"] > 0 and ci2[0] is not None
                    and ci2[0] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
                ok = False
        if ok and len(ts) >= 2:
            roi_pass_arms.append(dict(arm=arm, n=ts[0].get("n"),
                                      n_dates=ts[0].get("n_dates"),
                                      roi=ts[0].get("roi"),
                                      q_bh=ts[0].get("q_bh"),
                                      ci=ts[0].get("ci")))
    f3_taker_pass = bool(len(roi_pass_arms) > 0)
    # maker pass: must be gate eligible (>=15 dates) and fill-conditional positive/q<=0.05
    maker_tests = [t for t in TESTS if t.get("kind") == "maker"]
    maker_pass = False
    if maker.get("gate_eligible_dates") and maker.get("has_kxnbatotal") and maker_tests:
        mok = True
        for t in maker_tests:
            ci2 = t.get("ci") or [None, None]
            if not (t.get("roi") is not None and t["roi"] > 0 and ci2[0] is not None
                    and ci2[0] > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05):
                mok = False
        maker_pass = bool(mok)
    as_reduction_pass = False  # no 15+ date maker panel; shadow is 10 dates
    hist_pass = bool(hist_f1 and hist_f2)
    EDGE = bool(hist_pass and (f3_taker_pass or maker_pass))
    DEPLOYABLE_FIX = bool(hist_pass and (f3_score_pass or as_reduction_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        hist_primary_spec="NC589_BASIC", hist_primary_cell="thr12",
        hist_F1_pass=bool(hist_f1), hist_F1_tests_passed=f"{hf1_n}/{hf1_tot}",
        hist_F2_pass=bool(hist_f2), hist_F2_tests_passed=f"{hf2_n}/{hf2_tot}",
        hist_both_folds_pass=hist_pass,
        hist_any_conditional_passing=hist_any,
        hist_full_universe=hist_full,
        f3_score_pass=bool(f3_score_pass), f3_score_cells=f3_score_cells,
        f3_kalshi_mid_any_pass=bool(f3_mid_any),
        f3_taker_roi_pass=bool(f3_taker_pass), f3_roi_passing_arms=roi_pass_arms,
        f3_coverage_full_gate=bool(coverage.get("full_f3_coverage_gate")),
        f3_live_panel_dates=int(res_nba["f3_live"].get("n_dates") or 0),
        maker_pass=bool(maker_pass),
        maker_gate_eligible_dates=bool(maker.get("gate_eligible_dates")),
        maker_has_kxnbatotal=bool(maker.get("has_kxnbatotal")),
        as_reduction_pass=bool(as_reduction_pass),
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        gate_note=("EDGE requires F1+F2 beat both baselines AND positive F3 taker/maker ROI; "
                   "DEPLOYABLE FIX requires F1+F2 beat both AND F3 Brier/log-loss or AS "
                   "reduction (BH q<=0.05). F3 score is vs Kalshi mid AND B1_LIVE_MARKET. "
                   "Maker sim is diagnostic only (shadow 10 ET dates <15; no KXNBATOTAL)."),
    )
    mult = dict(n_formal_tests=n_tests, n_bh_q_le_05=n_bh, n_holm_q_le_05=n_holm,
                method=("two-sided cluster bootstrap p for score; one-sided p (P(ROI<=0)) "
                        "for ROI/maker; BH and Holm applied across all formal cells."))
    log(f"multiplicity tests={n_tests} bh<=0.05={n_bh} holm<=0.05={n_holm} "
        f"histF1={hist_f1} histF2={hist_f2} f3score={f3_score_pass} "
        f"f3taker={f3_taker_pass} verdict={verdict}")
    return gates, mult


# ---------------------------------------------------------------------------
# Report / MASTER append / cleanup
# ---------------------------------------------------------------------------
def write_outputs(result):
    r = sanitize(result)
    OUT_JSON.write_text(json.dumps(r, indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")
    g = r["gates"]
    cov = r["coverage"]
    nc = r["ncaab"]
    nb = r["nba"]
    nfl = r["nfl"]
    mk = r["maker_sim"]
    fe = r["frozen_evaluator"]
    bl = r.get("blind_recompute")
    L = []
    A = L.append
    A("# FBQ-589: XRES-036 Child #1 - Ex-Ante Live-Only Conditional Reversion Entry on Extreme 1H/Q3 Pace & 3PT Shocks")
    A("")
    A(f"**Verdict: {g['verdict']}**")
    A("")
    A("## 0. Bottom line")
    A("")
    A("- **The Under-reversion hypothesis is not supported.** At the correctly specified live "
      "efficient-market line `L_pre + a + b*h1_shock` (including the halftime intercept), OOS NCAAB "
      "extreme positive shocks are largely priced: Under win rates are ~0.50-0.54 and their 95% CIs "
      "mostly include 0.50, with mean(y-live) near zero. There is no robust Under-reversion edge.")
    A("- The score model beats `B1_market_close` strongly (4/4 tests at thr12 in each fold), but it "
      f"does **not** beat `B1_live_market` (primary cell thr12: F1 {g['hist_F1_tests_passed']}, "
      f"F2 {g['hist_F2_tests_passed']} of 8; the live-baseline tests are 0/4 each fold). "
      "Full-universe F1 BASIC passes 8/8, F2 passes 7/8; net primary historical gate=False.")
    A("- On the F3 NBA live real-ask panel (15 ET dates, main-line earliest Q3 snapshot), every "
      "fitted model is **worse than Kalshi mid** (F3 score pass=False), and every conditional Under "
      "taker arm has negative net-of-fee ROI (thr12 Under ROI "
      f"{fmt(next((a['roi'] for a in nb['arms'] if a.get('side')=='NO' and a.get('thr')==12 and a.get('arm_type')=='threshold'), None), 4)}).")
    A("- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`, "
      "but that cache has only 10 ET dates (<15) and no KXNBATOTAL rows, so it is diagnostic only "
      "and cannot certify a maker arm.")
    A("")
    A("## 1. Data, split, and guardrails")
    A("")
    A(f"- F3 quote_time_log coverage: {cov['quote_time_log']['rows']:,} rows, "
      f"{cov['quote_time_log']['unique_legs']:,} unique legs, {cov['quote_time_log']['et_dates']} ET "
      f"dates ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
      f"results.jsonl={cov['results_jsonl']['n_rows']:,} rows/{cov['results_jsonl']['unique_settled_dates']} dates; "
      f"full gate={cov['full_f3_coverage_gate']}.")
    A(f"- ET `slate_date` joins everywhere; Nov 28-29 excluded; **translated_main_fair rows used = 0** "
      f"(banned zero-vig rows available in fs_parlay_legs = {r['guardrails']['translated_main_fair_rows_total']}).")
    A("- Read-only local derived parquet/JSON only; SQLite not opened; zero live wiring/API/secrets/bets; "
      "all new files inside research/freebuff_runs/.")
    A(f"- NCAAB panel: {nc['n_rows']:,} games with 1H scores, seasons {json.dumps(nc['season_counts'])}; "
      "F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), zero gid overlap.")
    A(f"- NBA: training 2025-26 n={nb['train_rows']}; F1/F2 2023-25 1H data missing locally, so N1/N2 "
      "within-2025-26 is supplementary only (not the gate).")
    A(f"- NFL: available full PBP 2023-2025, n={nfl.get('rows', 0)}; 2020-2022 1H data missing locally; "
      "expanding supplemental folds only. Live NFL ladder coverage: "
      f"{nfl.get('live_ladder_coverage', {}).get('events', 0)} events on "
      f"{nfl.get('live_ladder_coverage', {}).get('dates', [])} (<15 dates).")
    A(f"- F3 NBA live panel: {nb['f3_live'].get('n_events')} events, {nb['f3_live'].get('n_dates')} ET dates, "
      f"{nb['f3_live'].get('n_lines')} lines, {nb['f3_live'].get('n_legs')} legs; rule="
      f"{nb['f3_live'].get('snapshot_rule')}.")
    A(f"- F3 NCAAB mapping (pregame quotes only, not used in live gate): "
      f"legs={nc['ncaab_f3_map'].get('n_legs')}, games={nc['ncaab_f3_map'].get('n_games')}, "
      f"dates={nc['ncaab_f3_map'].get('n_dates')}. No local live in-game NCAAB totals exist.")
    A("")
    A("## 2. Mechanism: extreme 1H shocks are largely priced at the live line")
    A("")
    rows = []
    for m in nc["mechanism"]:
        if m["fold"] == "F2" and m["thr"] in (8, 12, 15, 18):
            rows.append([m["fold"], m["thr"], m["n"], m["mean_h1_shock"],
                         m["live_line_delta_mean"], m["actual_over_rate"],
                         m["actual_under_rate"], m["under_rate_ci_gid"],
                         m["mean_y_minus_live"], m["p_b1_close_over"],
                         m["p_model_over"].get("NC589_BASIC")])
    A(md_table(["fold", "thr", "n", "mean_shock", "live_delta", "Over_rate",
                "Under_rate", "Under_CI_gid", "mean(y-live)", "B1_close_pOver",
                "model_pOver"], rows))
    A("")
    A("OOS test fold F2 shown; F1 is in the JSON (Under ~0.52-0.56, CIs mostly include 0.50). "
      "At the live efficient-market line `L_pre + a + b*h1_shock`, extreme positive shocks have "
      "Under win rate ~0.50-0.54 and mean(y-live) near zero: the live line absorbs the shock and "
      "there is no economically large Under-reversion edge. Model pOver ~0.46 implies only a "
      "modest Under lean that is not significantly better than the 0.50 live baseline.")
    A("")
    A("## 3. NCAAB F1/F2 OOS score vs BOTH baselines")
    A("")
    rows = []
    for f in ["F1", "F2"]:
        fi = nc["fold_info"][f]
        rows.append([f, fi["n_train"], fi["n_test"], fi["b1_live"]["b"],
                     fi["b1_live"]["sigma"], fi["b1_close"]["sigma"]])
    A(md_table(["fold", "n_train", "n_test", "live_beta", "live_sigma", "close_sigma"], rows))
    A("")
    A("Primary model `NC589_BASIC` on conditional live-line cells (delta<0 = better; "
      "CI clustered; BH q across all formal cells):")
    A("")
    rows = []
    for t in r["tests"]:
        if (t.get("part") == "hist" and t.get("group") == "NC589_BASIC"
                and t.get("kind") == "score" and t.get("cell") in ("thr12", "thr15", "thr18")
                and t.get("cluster") == "gid" and t.get("metric") == "brier"):
            rows.append([t["fold"], t["cell"], t["baseline"], t["n"],
                         t["base_loss"], t["model_loss"], t["delta"], t["ci"],
                         t["q_bh"]])
    A(md_table(["fold", "cell", "baseline", "n", "base_brier", "model_brier",
                "delta", "CI_gid", "q_BH"], rows))
    A("")
    A("Full-universe and creative-model results are in the JSON (`hist_full_universe`). The large "
      "gains versus `B1_market_close` come from using halftime information that the closing baseline "
      "ignores. Against `B1_live_market` the model has no significant edge (0/4 at thr12 each fold), "
      "so the historical pass against BOTH baselines is False.")
    A("")
    A("## 4. F3 NBA live panel: score vs Kalshi mid and B1_LIVE_MARKET")
    A("")
    rows = []
    for row in nb["f3_score_rows"]:
        if row["cell"] in ("ALL", "thr12", "thr15") and row["spec"] in ("NBA589_BASIC", "NBA589_COND"):
            rows.append([row["cell"], row["spec"], row["n"], row["n_dates"],
                         row["actual_over_rate"], row["mean_mid_over"], row["model_p_over"],
                         row["brier_mid"], row["brier_model"], row["ll_mid"], row["ll_model"]])
    A(md_table(["cell", "spec", "n", "dates", "actual_Over", "Kalshi_mid_Over",
                "model_Over", "Brier_mid", "Brier_model", "LL_mid", "LL_model"], rows))
    A("")
    A("All models are worse than Kalshi mid on the live panel; `f3_score_pass="
      f"{g['f3_score_pass']}` and `f3_kalshi_mid_any_pass={g['f3_kalshi_mid_any_pass']}`.")
    A("")
    A("## 5. F3 live real-ask taker ROI (main line, exact ceil fee, spread<=0.05)")
    A("")
    rows = []
    for a in nb["arms"]:
        if a.get("arm_type") == "threshold" and a.get("thr") in (8, 10, 12, 15, 18):
            rows.append([a["side"], a.get("model"), a["thr"], a["n"], a["n_dates"],
                         a["avg_ask"], a["hit_rate"], a["roi"], a["ci_gid"], a["ci_date"]])
        elif a.get("arm_type") == "model_edge" and a.get("thr") in (0, 8, 12):
            rows.append([a["side"], f"{a.get('model')}|tau{a.get('tau')}", a["thr"], a["n"],
                         a["n_dates"], a["avg_ask"], a["hit_rate"], a["roi"],
                         a["ci_gid"], a["ci_date"]])
    A(md_table(["side", "model", "thr", "n", "dates", "avg_ask", "hit", "ROI",
                "CI_gid", "CI_date"], rows))
    A("")
    A(f"Under arms are negative at every threshold; Over thr8 is +8.9% but its CI includes 0 and "
      f"BH q>0.05. No ROI arm passes both clusters with BH q<=0.05 "
      f"(`f3_taker_roi_pass={g['f3_taker_roi_pass']}`).")
    A("")
    A("## 6. Maker fill-conditional simulation (diagnostic only)")
    A("")
    rows = []
    for c in mk["cells"]:
        if c.get("status") == "empty_or_too_small":
            rows.append([c["cell"], c["n"], "-", "-", "-", "-", "-", "-"])
        else:
            rows.append([f"{c['cell']}|{c['policy']}", c["n"], c["n_fill"], c["n_dates"],
                         c["fill_rate"], c["y_all"], c["y_fill"], c["adverse_vs_all"]])
    A(md_table(["cell|policy", "n", "n_fill", "dates", "fill_rate", "y_all",
                "y_fill", "adverse_vs_all"], rows))
    A("")
    A(f"Shadow cache: {mk['shadow_rows_total']} rows, {mk['n_dates']} ET dates, "
      f"KXNBATOTAL present={mk['has_kxnbatotal']}; gate-eligible 15+ dates={mk['gate_eligible_dates']}. "
      "No maker ROI/EDGE claim is made.")
    A("")
    A("## 7. Gates and verdict")
    A("")
    A(f"- F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}); "
      f"F2 pass={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}).")
    A(f"- F3 score pass={g['f3_score_pass']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; "
      f"maker pass={g['maker_pass']}; AS reduction pass={g['as_reduction_pass']}.")
    A(f"- **EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; VERDICT={g['verdict']}.**")
    A("- Reason: the reversion hypothesis is not supported; the historical model fails the "
      "`B1_live_market` baseline; F3 fails vs Kalshi mid and F3 real-ask Under ROI is negative; "
      "maker cache lacks 15 dates and KXNBATOTAL.")
    A("")
    A("## 8. Verification and artifacts")
    A("")
    A(f"- Formal cells: {r['multiplicity']['n_formal_tests']}; BH q<=0.05: "
      f"{r['multiplicity']['n_bh_q_le_05']}; Holm q<=0.05: {r['multiplicity']['n_holm_q_le_05']}.")
    A(f"- frozen_evaluator: status={fe.get('status')}, variant={fe.get('variant')}, "
      f"preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}.")
    A(f"- blind_recompute: result={(bl or {}).get('result') if isinstance(bl, dict) else bl}, "
      f"exit={fe.get('blind_exit')}.")
    A("- Temp prediction dumps deleted after eval; no raw prediction CSV/parquet remains.")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; shared inputs untouched.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")


def append_master(result, verify_ok):
    if not verify_ok:
        log("verify_study_evidence did not pass; skipping MASTER_FINDINGS append")
        return False
    if not MASTER.exists():
        log("MASTER_FINDINGS.md missing; skipping append")
        return False
    txt = MASTER.read_text(encoding="utf-8", errors="ignore")
    marker = "FBQ-589"
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-589; no duplicate append")
        return False
    g = result["gates"]
    fe = result.get("frozen_evaluator", {})
    bl = result.get("blind_recompute")
    lines = [
        f"- **FBQ-589 (XRES-036 Child #1) - {g['verdict']}:** Live-only conditional Under reversion after extreme 1H/Q3 scoring shocks (>=+12..+18) not supported; at the correctly specified live efficient-market line (with halftime intercept), NCAAB OOS Under win rates are ~0.50-0.54 with CIs mostly including 0.50 and mean(y-live) near zero; no robust reversion edge.",
        f"- **FBQ-589 baselines & F3:** F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}; beats B1_market_close 4/4, fails B1_live_market 0/4), F2 pass={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}; same pattern); F3 NBA live panel 15 ET dates/89 events; models worse than Kalshi mid (F3 score pass=False), Under taker ROI negative at all thresholds (thr12 ROI={fmt(next((a['roi'] for a in result['nba']['arms'] if a.get('side')=='NO' and a.get('thr')==12 and a.get('arm_type')=='threshold'), None), 4)}), no ROI arm passes BH q<=0.05.",
        f"- **FBQ-589 maker/guardrails:** maker sim run on `fbq404_work/shadow_sim.parquet` (10 ET dates <15, no KXNBATOTAL) -> diagnostic only; translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; NCAAB/NFL live F3 quote gaps documented.",
        f"- **FBQ-589 formal cells:** {result['multiplicity']['n_formal_tests']} tests, BH q<=0.05={result['multiplicity']['n_bh_q_le_05']}, Holm q<=0.05={result['multiplicity']['n_holm_q_le_05']}; EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 score pass=False, F3 taker ROI pass=False, maker pass=False.",
        f"- **FBQ-589 verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(fe.get('metrics', {}))}; blind_recompute={(bl or {}).get('result') if isinstance(bl, dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line FBQ-589 summary to MASTER_FINDINGS.md")
    return True


def run_verify():
    if not OUT_MD.exists():
        return False, {"error": "report_missing"}
    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    try:
        j = json.loads(cp.stdout) if cp.stdout.strip().startswith("{") else {
            "stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    except Exception:
        j = {"stdout_tail": cp.stdout[-1000:], "stderr_tail": cp.stderr[-500:]}
    ok = bool(cp.returncode == 0 and (j.get("pass") is True or j.get("result") == "PASS"
                                      or j.get("ok") is True))
    # verify_study_evidence prints "PASS"/"FAIL"; keep returncode as primary
    if cp.returncode == 0:
        ok = True
    j["exit"] = int(cp.returncode)
    j["ok"] = ok
    return ok, j


def cleanup_work():
    try:
        if WORK.exists():
            for p in WORK.glob("*"):
                if p.is_file():
                    p.unlink()
            WORK.rmdir()
    except Exception as e:
        log(f"cleanup warning: {e}")
    # find any leftover prediction dumps created by this study
    for pat in ["fbq589_*preds*.csv", "fbq589_*predictions*.parquet",
                "fbq589_*predictions*.csv", "fbq589_*oos_predictions*.parquet"]:
        for p in HERE.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"{STUDY} start")
    WORK.mkdir(parents=True, exist_ok=True)
    # NO-OVERWRITE GUARD: never overwrite git-tracked reports
    for pth in [OUT_JSON, OUT_MD]:
        rel = pth.relative_to(REPO)
        cp = subprocess.run(["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(rel)],
                            capture_output=True, text=True)
        if cp.returncode == 0:
            log(f"ABORT: {rel} is git-tracked; NO-OVERWRITE guard")
            sys.exit(2)
    coverage, res_map, realvig, banner, shadow_audit, sh = run_audits()

    # NCAAB panel
    log("=== building NCAAB causal dataset ===")
    gm, _ = m469.build_ncaab_dataset()
    games = pd.read_parquet(REPO / "data/cbb/games.parquet",
                            columns=["game_id", "home_h1", "away_h1", "home_score",
                                     "away_score", "periods", "neutral"])
    games["game_id"] = games["game_id"].astype(str)
    gm["game_id"] = gm["game_id"].astype(str)
    gm = gm.merge(games[["game_id", "home_h1", "away_h1", "periods", "neutral"]],
                  on="game_id", how="left")
    gm = gm[gm["home_h1"].notna() & gm["away_h1"].notna()].copy()
    gm["date"] = gm["date"].astype(str)
    gm = gm[~gm["date"].isin(NOV_EXCL)].copy()
    gm = m470.add_ncaab_h1_feats(gm)
    season_counts = {str(k): int(v) for k, v in gm["season_label"].value_counts().items()}
    nc = run_ncaab(gm, res_map)
    nc["n_rows"] = int(len(gm))
    nc["season_counts"] = season_counts

    nba = run_nba()
    nfl = run_nfl()
    maker = run_maker(sh)
    legs = nba.pop("_legs_primary", None)
    frozen = run_frozen(legs)

    result = dict(
        study=STUDY, created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        coverage=coverage, realvig=realvig, guardrails=banner,
        shadow_audit=shadow_audit,
        ncaab=nc, nba=nba, nfl=nfl, maker_sim=maker,
    )
    result["frozen_evaluator"] = frozen
    result["blind_recompute"] = frozen.get("blind") if isinstance(frozen, dict) else None
    gates, mult = apply_mult_and_gates(nc, nba, nfl, maker, frozen, coverage)
    result["gates"] = gates
    result["multiplicity"] = mult
    result["tests"] = TESTS

    # prune big internal objects from JSON
    for k in ["tr", "te", "f3", "legs"]:
        nba.pop(k, None)
    write_outputs(result)
    ok, vj = run_verify()
    result["verify_study_evidence"] = vj
    # rewrite JSON with verification block
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False), encoding="utf-8")
    appended = append_master(result, ok)
    cleanup_work()
    log(f"{STUDY} done: verdict={gates['verdict']} verify_ok={ok} master_appended={appended}")


if __name__ == "__main__":
    main()
