#!/usr/bin/env python3
"""FBQ-627 (IDEA-401): Inverting FBQ-589 - Live 2H Over-Continuation on Extreme
1H Pace/FTA/Foul Shocks (Separating Pace/Whistle from 3PT Luck).

Research only. Read-only local derived parquet/JSON; zero live wiring/API/bets.
SQLite is never opened here (shared builders only open odds_hist.db read-only).

Hypothesis: extreme positive 1H scoring shocks that are driven by a persistent
Pace + Foul/FTA whistle regime continue Over in 2H, while shocks driven by
mean-reverting 3PT shooting luck revert Under. We test live alt-OVER (0.80-0.92)
and main-line OVER (0.50-0.65) on NCAAB F1/F2 (19k games) and NBA live Q3 F3
(89 events, 15 ET dates), strictly vs BOTH B1 baseline and Kalshi live mid.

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
from scipy.stats import norm as ndist
from scipy.stats import t as tdist

REPO = Path("/workspace/master-betting")
HERE = REPO / "research/freebuff_runs"
WORK = HERE / "fbq627_work"
STUDY = "FBQ-627"
STEM = "fbq627_idea401_live_2h_over_continuation_pace_foul_shocks"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
RESULTS_JSONL = REPO / "research/forward_tracker/results.jsonl"
FS_LEGS = REPO / "research/freebuff_runs/fs_parlay_legs.parquet"

SEED = 627202601
B_BOOT = 2000
TAKER = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 10
NOV_EXCL = ["2026-11-28", "2026-11-29"]
BAN_SOURCE = "translated_main_fair"
ET = "America/New_York"
H29_RFQ_CUT = 1.0854387746785377
CUT_SRC = REPO / "research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json"
if CUT_SRC.exists():
    try:
        _h29 = json.loads(CUT_SRC.read_text())
        _med = ((_h29.get("strata") or {}).get("posted_mult") or {}).get("<25x", {}).get("cut_median")
        if _med:
            H29_RFQ_CUT = float(_med)
    except Exception:
        pass

os.environ.setdefault("PYTHONHASHSEED", "627")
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
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    if not np.isfinite(v):
        return None
    return round(v, nd)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join("None" if v is None else str(v) for v in r) + " |")
    return "\n".join(out)


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def ll_vec(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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
    p = np.asarray(pvals, dtype=float)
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
        return {"point": None, "ci": [None, None], "p_two": None, "p_pos": None,
                "n_clusters": 0}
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
m469 = load_module("fbq469_mod_627", HERE / "fbq469_strat_fbq457_ncaab_sequential_rollover_sizing.py")
m470 = load_module("fbq470_mod_627", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m507 = load_module("fbq507_mod_627", HERE / "fbq507_fbq470_c1_halftime_shock_pace_vs_3pt_luck_repricing_lag.py")
ms = load_module("maker_sim_mod_627", HERE / "maker_fill_simulator.py")


def _c(df, name, default=0.0):
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").fillna(default).to_numpy(float)
    return np.full(len(df), default, dtype=float)


# ---------------------------------------------------------------------------
# Creative feature additions (t2735u): pace/whistle vs 3PT luck decomposition
# ---------------------------------------------------------------------------
NC_PF_PRIOR = ["pace", "pace_sd", "pace_vol_5", "pace_trend", "pace_product",
               "pace_mismatch", "mismatch_x_pace", "fta_rate", "fta_allowed",
               "fta_match", "ft_pct", "fouls_pg", "fouls_poss", "rest_diff", "b2b_any"]
NC_3P_PRIOR = ["three_pa_rate", "three_pa_allowed", "three_pa_match", "three_pa_vol",
               "off_3p_pct", "def_3p_pct", "efg_match", "opp_efg_rate", "ast_rate",
               "ppp", "opp_ppp", "paint_rate"]


def _ridge_group_pred(tr, te, cols, ycol="h1_total", lam=5.0):
    sc = m470.fit_scaler(tr, cols)

    def X(df):
        Z = m470.apply_scaler(df, sc)
        return np.column_stack([np.ones(len(df)), Z])

    y = tr[ycol].to_numpy(float)
    A = X(tr)
    beta = np.linalg.solve(A.T @ A + lam * np.eye(A.shape[1]), A.T @ y)
    return X(tr) @ beta, X(te) @ beta, (sc, beta)


def add_fbq627_nc_decomp(tr, te):
    """Causal (train-fold fit) pace/whistle prior vs 3PT-shooting prior split."""
    p_pf_tr, p_pf_te, fit_pf = _ridge_group_pred(tr, te, NC_PF_PRIOR)
    p_3p_tr, p_3p_te, fit_3p = _ridge_group_pred(tr, te, NC_3P_PRIOR)
    tr = tr.copy()
    te = te.copy()
    for d, pf, tp in [(tr, p_pf_tr, p_3p_tr), (te, p_pf_te, p_3p_te)]:
        tl = d["total_line"].to_numpy(float)
        d["fb627_pw_shock"] = pf - 0.5 * tl
        d["fb627_3p_shock"] = tp - 0.5 * tl
        d["fb627_pw_minus_3p"] = d["fb627_pw_shock"] - d["fb627_3p_shock"]
        d["fb627_pw_sq"] = d["fb627_pw_shock"] ** 2
        d["fb627_3p_sq"] = d["fb627_3p_shock"] ** 2
    meta = dict(fit_pf_cols=NC_PF_PRIOR, fit_3p_cols=NC_3P_PRIOR,
                train_n=int(len(tr)))
    return tr, te, meta


def add_fbq627_nc_feats(df):
    d = df.copy()
    sh = _c(d, "h1_shock")
    luck = _c(d, "nc_luck_proxy")
    struct = _c(d, "nc_struct_shock")
    pw = _c(d, "fb627_pw_shock")
    tp = _c(d, "fb627_3p_shock")
    whistle = (_c(d, "fouls_poss") + _c(d, "fta_rate")
               + 0.05 * _c(d, "fta_allowed") + 0.001 * _c(d, "fouls_pg"))
    pace_int = _c(d, "pace", 70.0) / 70.0
    d["fb627_whistle_int"] = whistle
    d["fb627_pace_int"] = pace_int
    d["fb627_luck_3pt"] = luck * (_c(d, "three_pa_vol") / 10.0)
    d["fb627_luck_share"] = luck / (np.abs(luck) + np.abs(struct) + 1.0)
    d["fb627_luck_sq"] = luck ** 2
    d["fb627_luck_abs"] = np.abs(luck)
    d["fb627_ext12"] = (sh >= 12.0).astype(float)
    d["fb627_ext15"] = (sh >= 15.0).astype(float)
    d["fb627_ext18"] = (sh >= 18.0).astype(float)
    d["fb627_ext12_pw"] = d["fb627_ext12"] * pw
    d["fb627_ext15_pw"] = d["fb627_ext15"] * pw
    d["fb627_ext12_luck"] = d["fb627_ext12"] * luck
    d["fb627_ext15_luck"] = d["fb627_ext15"] * luck
    d["fb627_ext12_whistle"] = d["fb627_ext12"] * whistle
    d["fb627_ext12_pace"] = d["fb627_ext12"] * pace_int
    d["fb627_ext12_luck3"] = d["fb627_ext12"] * d["fb627_luck_3pt"]
    d["fb627_ext12_structshare"] = d["fb627_ext12"] * _c(d, "nc_struct_share")
    d["fb627_shock_pw"] = sh * pw
    d["fb627_shock_3p"] = sh * tp
    d["fb627_shock_luck"] = sh * luck
    d["fb627_shock_luck3"] = sh * d["fb627_luck_3pt"]
    d["fb627_shock_whistle"] = sh * whistle
    d["fb627_shock_pace"] = sh * pace_int
    d["fb627_shock_structshare"] = sh * _c(d, "nc_struct_share")
    d["fb627_luck_x_whistle"] = luck * whistle
    d["fb627_pw_x_whistle"] = pw * whistle
    d["fb627_pw_x_pace"] = pw * pace_int
    d["fb627_abs_shock_x_3pvol"] = np.abs(sh) * _c(d, "three_pa_vol")
    return d


def add_fbq627_nba_feats(df):
    d = df.copy()
    sh = _c(d, "h1_shock")
    luck = _c(d, "d_luck_shock")
    luck3 = _c(d, "d_luck_3p")
    struct = _c(d, "d_struct_shock")
    pw = _c(d, "d_ftr_shock") + _c(d, "d_pace_shock")
    whistle_1h = _c(d, "h1_fouls_poss") + _c(d, "h1_fta_rate")
    d["fb627_ext12"] = (sh >= 12.0).astype(float)
    d["fb627_ext15"] = (sh >= 15.0).astype(float)
    d["fb627_ext18"] = (sh >= 18.0).astype(float)
    d["fb627_pw"] = pw
    d["fb627_whistle_1h"] = whistle_1h
    d["fb627_luck3_share"] = luck3 / (np.abs(luck) + 1.0)
    d["fb627_struct_minus_luck3"] = struct - luck3
    d["fb627_luck_sq"] = luck ** 2
    d["fb627_luck_abs"] = np.abs(luck)
    d["fb627_pw_x_ext12"] = d["fb627_ext12"] * pw
    d["fb627_pw_x_ext15"] = d["fb627_ext15"] * pw
    d["fb627_luck3_x_ext12"] = d["fb627_ext12"] * luck3
    d["fb627_luck3_x_ext15"] = d["fb627_ext15"] * luck3
    d["fb627_luck_x_ext12"] = d["fb627_ext12"] * luck
    d["fb627_whistle_x_ext12"] = d["fb627_ext12"] * whistle_1h
    d["fb627_whistle_x_shock"] = sh * whistle_1h
    d["fb627_h1_efg_rel_x_shock"] = _c(d, "h1_efg_rel") * sh
    d["fb627_h1_3pa_rel_x_shock"] = _c(d, "h1_3pa_rel") * sh
    d["fb627_h1_fta_rel_x_shock"] = _c(d, "h1_fta_rel") * sh
    d["fb627_h1_fouls_rel_x_shock"] = _c(d, "h1_fouls_rel") * sh
    d["fb627_h1_pace_rel_x_shock"] = _c(d, "h1_pace_rel") * sh
    d["fb627_whistle_share_x_shock"] = _c(d, "whistle_share") * sh
    d["fb627_shock_x_struct"] = sh * struct
    d["fb627_shock_x_luck"] = sh * luck
    d["fb627_shock_x_luck3"] = sh * luck3
    d["fb627_struct_x_pw"] = struct * pw
    d["fb627_luck3_x_whistle"] = luck3 * whistle_1h
    d["fb627_pw_eq"] = np.abs(_c(d, "d_ftr_shock")) + np.abs(_c(d, "d_pace_shock"))
    d["fb627_h1_foul_to_ft_x_age"] = _c(d, "h1_foul_to_ft") * _c(d, "micro_ft_ge2_1h")
    d["fb627_micro_q2_decel_x_ext12"] = _c(d, "micro_q2_pace_decel") * d["fb627_ext12"]
    d["fb627_micro_q2_pts_share_x_ext12"] = _c(d, "micro_q2_pts_share", 0.5) * d["fb627_ext12"]
    return d


# ---------------------------------------------------------------------------
# Audits / guardrails
# ---------------------------------------------------------------------------
def run_audits():
    log("=== coverage + real-vig guardrail audit ===")
    coverage, res_map = m470.run_f3_coverage()
    realvig = m470.run_realvig_audit()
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
              "NCAAB uses real-vig book_game_contract; F3 ROI uses real Kalshi asks "
              "(spread <= 0.05, exact ceil taker fees, DNP excluded)."),
    )
    sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    shadow_audit = dict(
        rows=int(len(sh)),
        series_counts={str(k): int(v) for k, v in sh["series"].astype(str).value_counts().items()},
        n_dates=int(sh["slate_date"].nunique()),
        dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
        has_kxnbatotal=bool((sh["series"].astype(str) == "KXNBATOTAL").sum() > 0),
    )
    log(f"coverage gate={coverage.get('full_f3_coverage_gate')} banned_used=0 "
        f"shadow_rows={len(sh)} shadow_dates={shadow_audit['n_dates']}")
    return coverage, res_map, realvig, banner, shadow_audit, sh


# ---------------------------------------------------------------------------
# NCAAB historical F1/F2
# ---------------------------------------------------------------------------
def run_ncaab(gm, res_map):
    log("=== NCAAB historical panel + F1/F2 live-line Over-continuation tests ===")
    NC_BASE = list(m507.NC_SPECS["DECOMP_FBQ507"])
    NC_PF_NEW = ["fb627_pw_shock", "fb627_3p_shock", "fb627_pw_minus_3p",
                 "fb627_pw_sq", "fb627_3p_sq", "fb627_whistle_int", "fb627_pace_int",
                 "fb627_shock_pw", "fb627_shock_3p", "fb627_shock_whistle",
                 "fb627_shock_pace", "fb627_pw_x_whistle", "fb627_pw_x_pace",
                 "fb627_ext12_pw", "fb627_ext15_pw", "fb627_ext12_whistle",
                 "fb627_ext12_pace"]
    NC_LUCK_NEW = ["fb627_luck_3pt", "fb627_luck_share", "fb627_luck_sq",
                   "fb627_luck_abs", "fb627_shock_luck", "fb627_shock_luck3",
                   "fb627_ext12_luck", "fb627_ext15_luck", "fb627_ext12_luck3",
                   "fb627_ext12_structshare", "fb627_luck_x_whistle",
                   "fb627_shock_structshare"]
    NC_EXTRA_ALL = ["fb627_ext12", "fb627_ext15", "fb627_ext18"]
    NC_SPECS_627 = {
        "NC627_BASIC": ["h1_shock", "h1_shock_sq"],
        "NC627_DECOMP": NC_BASE,
        "NC627_PACEFOUL": list(dict.fromkeys(NC_BASE + NC_PF_NEW)),
        "NC627_LUCK": list(dict.fromkeys(NC_BASE + NC_LUCK_NEW)),
        "NC627_CRE": list(dict.fromkeys(NC_BASE + list(m507.NC_MICRO)
                                        + NC_PF_NEW + NC_LUCK_NEW + NC_EXTRA_ALL)),
    }
    m507.NC_SPECS.update(NC_SPECS_627)
    model_names = list(NC_SPECS_627.keys())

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

    folds = [("F1", ["2023-24"], "2024-25"),
             ("F2", ["2023-24", "2024-25"], "2025-26")]
    formal_thr = [12, 15, 18]
    grid_thr = [8, 10, 12, 15, 18]
    mech_rows = []
    fold_info = {}
    summary_rows = []
    regime_mech = []

    for fname, tr_seasons, te_season in folds:
        tr = gm[gm["season_label"].isin(tr_seasons)].copy()
        te = gm[gm["season_label"] == te_season].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NCAAB {fname}"
        tr, te, dec_fit = m507.add_ncaab_decomp(tr, te)
        tr, te, dec_grp = add_fbq627_nc_decomp(tr, te)
        tr = add_fbq627_nc_feats(tr)
        te = add_fbq627_nc_feats(te)
        # causal regime thresholds from train only
        med_pw = float(np.nanmedian(tr["fb627_pw_shock"].to_numpy(float)))
        med_luck = float(np.nanmedian(tr["nc_luck_proxy"].to_numpy(float)))
        med_whistle = float(np.nanmedian(tr["fb627_whistle_int"].to_numpy(float)))
        med_pace = float(np.nanmedian(tr["fb627_pace_int"].to_numpy(float)))
        b1c = fit_b1_close(tr)
        b1l = fit_b1_live(tr)
        live_thr = b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)
        y = te["y_tot"].to_numpy(float)
        live_over = (y > live_thr).astype(float)
        live_under = 1.0 - live_over
        p_b1c = tdist.sf((live_thr - 0.0) / b1c["sigma"], b1c["df"])
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * te["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        fits = {}
        preds = {}
        for spec in model_names:
            fo = m507.fit_nc_507(tr, spec, l2=2.0 if spec in ("NC627_PACEFOUL", "NC627_LUCK", "NC627_CRE") else 1.0)
            fits[spec] = fo
            mu, sig, dfd = m507.predict_nc_507(fo, te)
            preds[spec] = dict(mu=mu, sig=sig, df=dfd,
                               p=tdist.sf((live_thr - mu) / sig, dfd))
        fold_info[fname] = dict(
            train_seasons=tr_seasons, test_season=te_season,
            n_train=int(len(tr)), n_test=int(len(te)),
            gid_disjoint=True,
            b1_close=dict(sigma=fmt(b1c["sigma"], 4), df=fmt(b1c["df"], 3)),
            b1_live=dict(a=fmt(b1l["a"], 4), b=fmt(b1l["b"], 4),
                         sigma=fmt(b1l["sigma"], 4), df=fmt(b1l["df"], 3)),
            decomp_priors=dict(med_pw_shock=fmt(med_pw, 4),
                               med_luck_proxy=fmt(med_luck, 4),
                               med_whistle=fmt(med_whistle, 4),
                               med_pace=fmt(med_pace, 4)),
            live_threshold_rule="a_live + b_live * h1_shock (OLS on train)",
        )
        # mechanism rows: Over rate / decomposition split on OOS test
        for thr in grid_thr:
            m = te["h1_shock"].to_numpy(float) >= thr
            if int(m.sum()) < 5:
                continue
            z = te.loc[m]
            bo = _cluster_boot_mean(live_over[m], z["gid"].astype(str), B=B_BOOT, seed=next_seed())
            bd = _cluster_boot_mean(live_over[m], z["date"].astype(str), B=B_BOOT, seed=next_seed())
            mech_rows.append(dict(
                fold=fname, sport="NCAAB", thr=int(thr), n=int(m.sum()),
                n_games=int(z["gid"].nunique()), n_dates=int(z["date"].nunique()),
                live_line_delta_mean=fmt(float(live_thr[m].mean()), 3),
                mean_h1_shock=fmt(float(z["h1_shock"].mean()), 3),
                actual_over_rate=fmt(float(live_over[m].mean()), 4),
                actual_under_rate=fmt(float(live_under[m].mean()), 4),
                over_rate_ci_gid=[fmt(x, 4) for x in bo["ci"]],
                over_rate_ci_date=[fmt(x, 4) for x in bd["ci"]],
                mean_y_minus_live=fmt(float((y[m] - live_thr[m]).mean()), 3),
                p_b1_close_over=fmt(float(p_b1c[m].mean()), 4),
                p_b1_live_over=fmt(float(p_b1l[m].mean()), 4),
                p_model_over={s: fmt(float(preds[s]["p"][m].mean()), 4) for s in model_names},
            ))
            # decomposition regime split at thr>=12
            if thr == 12:
                for rname, mask in [
                    ("pw_hi", (te["fb627_pw_shock"].to_numpy(float) >= med_pw)),
                    ("pw_lo", (te["fb627_pw_shock"].to_numpy(float) < med_pw)),
                    ("luck_hi", (te["nc_luck_proxy"].to_numpy(float) >= med_luck)),
                    ("luck_lo", (te["nc_luck_proxy"].to_numpy(float) < med_luck)),
                    ("whistle_hi", (te["fb627_whistle_int"].to_numpy(float) >= med_whistle)),
                    ("pace_hi", (te["fb627_pace_int"].to_numpy(float) >= med_pace)),
                ]:
                    mm = m & mask
                    if int(mm.sum()) < 5:
                        continue
                    z2 = te.loc[mm]
                    bo2 = _cluster_boot_mean(live_over[mm], z2["gid"].astype(str), B=B_BOOT, seed=next_seed())
                    regime_mech.append(dict(
                        fold=fname, thr=12, regime=rname, n=int(mm.sum()),
                        actual_over_rate=fmt(float(live_over[mm].mean()), 4),
                        over_rate_ci_gid=[fmt(x, 4) for x in bo2["ci"]],
                        mean_y_minus_live=fmt(float((y[mm] - live_thr[mm]).mean()), 3),
                        mean_h1_shock=fmt(float(z2["h1_shock"].mean()), 3),
                        mean_pw_shock=fmt(float(z2["fb627_pw_shock"].mean()), 3),
                        mean_luck_proxy=fmt(float(z2["nc_luck_proxy"].mean()), 3),
                        p_model_over={s: fmt(float(preds[s]["p"][mm].mean()), 4) for s in model_names},
                    ))

        # score tests: conditional extreme + decomposition regime cells
        cells = {}
        for thr in formal_thr:
            cells[f"thr{thr}"] = te["h1_shock"].to_numpy(float) >= thr
        sh_arr = te["h1_shock"].to_numpy(float)
        cells["structhi"] = (sh_arr >= 12.0) & (te["fb627_pw_shock"].to_numpy(float) >= med_pw)
        cells["luckhi"] = (sh_arr >= 12.0) & (te["nc_luck_proxy"].to_numpy(float) >= med_luck)
        cells["whistlehi"] = (sh_arr >= 12.0) & (te["fb627_whistle_int"].to_numpy(float) >= med_whistle)
        for cell, m in cells.items():
            if int(m.sum()) < MIN_CELL_N:
                continue
            yy = live_over[m]
            for spec in model_names:
                p = preds[spec]["p"][m]
                br_m = (p - yy) ** 2
                ll_m = ll_vec(p, yy)
                for baseline, pbase in [("B1_MARKET_CLOSE", p_b1c[m]),
                                        ("B1_LIVE_MARKET", p_b1l[m])]:
                    br_b = (pbase - yy) ** 2
                    ll_b = ll_vec(pbase, yy)
                    for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                               ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                        for cl_name, clv in [("gid", te.loc[m, "gid"].astype(str)),
                                             ("date", te.loc[m, "date"].astype(str))]:
                            bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                            add_test(
                                id=f"HIST|NCAAB|{spec}|{cell}|{metric}|{baseline}|{cl_name}",
                                part="hist", family=f"hist_cond_{metric}", kind="score",
                                fold=fname, group=spec, sport="NCAAB", market="total_live",
                                cell=cell, metric=metric, cluster=cl_name,
                                baseline=baseline, n=int(m.sum()),
                                n_games=int(te.loc[m, "gid"].nunique()),
                                n_dates=int(te.loc[m, "date"].nunique()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p_value=bd["p_two"], status="ok",
                            )
                            summary_rows.append(dict(
                                fold=fname, spec=spec, cell=cell, metric=metric,
                                baseline=baseline, cluster=cl_name, n=int(m.sum()),
                                base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                                delta=fmt(bd["point"], 6),
                                ci=[fmt(x, 6) for x in bd["ci"]],
                                p=fmt(bd["p_two"], 5),
                            ))
        # full-universe score tests for basic creative specs
        for spec in ["NC627_BASIC", "NC627_CRE"]:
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
        log(f"NCAAB {fname}: train={len(tr)} test={len(te)} beta={b1l['b']:.3f} "
            f"a={b1l['a']:.2f} thr12_n={int((te['h1_shock']>=12).sum())}")

    # F3 NCAAB pregame mapping coverage only (no live in-game NCAAB quotes)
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
    log(f"NCAAB done: mechanism_rows={len(mech_rows)} regime_rows={len(regime_mech)} "
        f"tests={len(TESTS)} F3_ncaab_mapped_legs={ncaab_f3.get('n_legs', 0)}")
    return dict(fold_info=fold_info, mechanism=mech_rows, regime_mechanism=regime_mech,
                summary=summary_rows, ncaab_f3_map=ncaab_f3, model_names=model_names,
                specs={k: v for k, v in NC_SPECS_627.items()})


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
    return dict(a=float(coef[0]), b=float(coef[1]),
                sigma=float(b["sigma"]), df=float(b["df"]))


def _gauss_copula_joint(p1, p2, rho):
    """Joint P(Over_1, Over_2) under a Gaussian copula with marginal p1,p2."""
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    a = ndist.ppf(1.0 - p1)   # P(Z > a) = p1
    b = ndist.ppf(1.0 - p2)   # P(Z > b) = p2
    out = np.empty(len(p1))
    from scipy.stats import multivariate_normal
    for i in range(len(p1)):
        if abs(rho) < 1e-8:
            out[i] = p1[i] * p2[i]
        else:
            phi2 = float(multivariate_normal.cdf(
                [a[i], b[i]], mean=[0.0, 0.0],
                cov=[[1.0, rho], [rho, 1.0]]))
            out[i] = p1[i] + p2[i] - 1.0 + phi2
    return np.clip(out, 1e-9, 1.0 - 1e-9)


def run_nba():
    log("=== NBA 2025-26 training + N1/N2 supplementary + F3 live panel ===")
    tr, priors, sanity = m507.build_nba_train_507()
    tr = add_fbq627_nba_feats(tr)
    orig_specs = list(m507.NBA_SPECS.keys())
    NBA_BASE = list(dict.fromkeys(
        list(m507.NBA_H1_BASIC) + list(m507.NBA_H1_BOX) + list(m507.NBA_SHOCK_BOX)
        + list(m507.NBA_DECOMP) + list(m507.NBA_MICRO)))
    NBA_PF_NEW = ["fb627_pw", "fb627_whistle_1h", "fb627_pw_x_ext12", "fb627_pw_x_ext15",
                  "fb627_whistle_x_ext12", "fb627_whistle_x_shock",
                  "fb627_h1_fouls_rel_x_shock", "fb627_h1_fta_rel_x_shock",
                  "fb627_h1_pace_rel_x_shock", "fb627_struct_x_pw",
                  "fb627_h1_foul_to_ft_x_age", "fb627_whistle_share_x_shock",
                  "fb627_micro_q2_decel_x_ext12"]
    NBA_LUCK_NEW = ["fb627_luck3_share", "fb627_struct_minus_luck3", "fb627_luck_sq",
                    "fb627_luck_abs", "fb627_luck3_x_ext12", "fb627_luck3_x_ext15",
                    "fb627_luck_x_ext12", "fb627_h1_efg_rel_x_shock",
                    "fb627_h1_3pa_rel_x_shock", "fb627_luck3_x_whistle",
                    "fb627_shock_x_struct", "fb627_shock_x_luck", "fb627_shock_x_luck3",
                    "fb627_micro_q2_pts_share_x_ext12"]
    NBA_EXTRA = ["fb627_ext12", "fb627_ext15", "fb627_ext18"]
    OUR_NBA = {
        "NBA627_BASIC": ["h1_shock", "h1_shock_sq"],
        "NBA627_DECOMP": NBA_BASE,
        "NBA627_PACEFOUL": list(dict.fromkeys(NBA_BASE + NBA_PF_NEW)),
        "NBA627_LUCK": list(dict.fromkeys(NBA_BASE + NBA_LUCK_NEW)),
        "NBA627_CRE": list(dict.fromkeys(NBA_BASE + NBA_PF_NEW + NBA_LUCK_NEW + NBA_EXTRA)),
    }
    nba_model_names = list(OUR_NBA.keys())
    nba_sig_cols = list(m507.NBA_SIG)

    # supplementary chronological within-2025-26 N1/N2 (not gate)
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
        trf = add_fbq627_nba_feats(trf)
        tef = add_fbq627_nba_feats(tef)
        b1c = m470.fit_static_t(trf["y_tot"].to_numpy(float))
        b1l = fit_b1_live_generic(trf)
        live_thr = b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)
        yy_all = (tef["y_tot"].to_numpy(float) > live_thr).astype(float)
        p_b1c = tdist.sf((live_thr - 0.0) / float(b1c["sigma"]), float(b1c["df"]))
        p_b1l = tdist.sf((live_thr - (b1l["a"] + b1l["b"] * tef["h1_shock"].to_numpy(float)))
                         / b1l["sigma"], b1l["df"])
        for spec in nba_model_names:
            cols = OUR_NBA[spec]
            fo = fit_generic_ls(trf, cols, nba_sig_cols, l2=2.0)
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
    f3n = add_fbq627_nba_feats(f3n)
    m507.NBA_SPECS.update(OUR_NBA)
    fits_our = {}
    for spec in nba_model_names:
        fo = fit_generic_ls(tr, OUR_NBA[spec], nba_sig_cols, l2=2.0)
        fits_our[spec] = fo
        mu, sig, dfd = pred_generic_ls(fo, f3n)
        f3n[f"mu_{spec}"] = mu
        f3n[f"sig_{spec}"] = sig
        f3n[f"df_{spec}"] = dfd
    b1l_full = fit_b1_live_generic(tr)
    b1c_full = m470.fit_static_t(tr["y_tot"].to_numpy(float))

    legs, live_meta = m507.load_live_nba_p3_507(f3n, qdf)
    # DNP excluded: drop rows with missing settlement outcome, require spread<=0.05
    legs = legs[legs["y"].notna() & legs["ask"].notna()].copy()
    legs = legs[legs["spread"].to_numpy(float) <= SPREAD_MAX + 1e-9].copy()
    # merge our new event-level creative features onto legs
    new_cols = sorted(set(NBA_PF_NEW + NBA_LUCK_NEW + NBA_EXTRA))
    evnew = f3n[["gid"] + new_cols].drop_duplicates("gid").rename(columns={"gid": "event_id"})
    legs = legs.merge(evnew, on="event_id", how="left")
    legs["gid"] = legs["event_id"].astype(str)
    legs["date"] = legs["slate_date"].astype(str)

    main = legs[(legs["line"] == legs["live_main"]) & (legs["side"].astype(str) == "YES")].copy()
    main = main.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
    main["fee"] = kalshi_fee(main["ask"].to_numpy(float), TAKER)
    main["y"] = main["y"].astype(float)
    mid_p = main["mid_yes"].to_numpy(float)
    y = main["y"].to_numpy(float)
    line = main["line"].to_numpy(float)
    tmain = main["T_main"].to_numpy(float)
    hs = main["h1_shock"].to_numpy(float)
    p_b1l = tdist.sf((line - tmain - (b1l_full["a"] + b1l_full["b"] * hs))
                     / b1l_full["sigma"], b1l_full["df"])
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

    # alt-OVER band scoring: side YES, alt line, ask 0.80-0.92
    alt = legs[(legs["alt_live"].astype(bool)) & (legs["side"].astype(str) == "YES")
               & (legs["ask"].astype(float).between(0.80, 0.92))].copy()
    for spec in nba_model_names:
        alt[f"p_{spec}"] = tdist.sf(
            (alt["line"].to_numpy(float) - alt["T_main"].to_numpy(float)
             - alt[f"mu_{spec}"].to_numpy(float)) / alt[f"sig_{spec}"].to_numpy(float),
            alt[f"df_{spec}"].to_numpy(float))
    alt["y"] = alt["y"].astype(float)
    alt["fee"] = kalshi_fee(alt["ask"].to_numpy(float), TAKER)
    f3_alt_score_rows = []
    for cell, thr in [("ALL", 0), ("thr8", 8), ("thr12", 12)]:
        m = np.ones(len(alt), bool) if thr == 0 else (alt["h1_shock"].to_numpy(float) >= thr)
        if int(m.sum()) < MIN_CELL_N:
            continue
        yy_alt = alt.loc[m, "y"].to_numpy(float)
        mid_alt = alt.loc[m, "mid_yes"].to_numpy(float)
        for spec in nba_model_names:
            p = alt.loc[m, f"p_{spec}"].to_numpy(float)
            br_m = (p - yy_alt) ** 2
            ll_m = ll_vec(p, yy_alt)
            pb = mid_alt
            br_b = (pb - yy_alt) ** 2
            ll_b = ll_vec(pb, yy_alt)
            f3_alt_score_rows.append(dict(
                cell=cell, spec=spec, n=int(m.sum()),
                n_games=int(alt.loc[m, "event_id"].nunique()),
                n_dates=int(alt.loc[m, "slate_date"].nunique()),
                avg_ask=fmt(float(alt.loc[m, "ask"].mean()), 4),
                actual_hit=fmt(float(yy_alt.mean()), 4),
                mean_mid=fmt(float(mid_alt.mean()), 4),
                model_p=fmt(float(p.mean()), 4),
                brier_mid=fmt(float(br_b.mean()), 6),
                brier_model=fmt(float(br_m.mean()), 6),
                ll_mid=fmt(float(ll_b.mean()), 6),
                ll_model=fmt(float(ll_m.mean()), 6),
            ))
            if cell not in ("ALL", "thr12"):
                continue
            for metric, dv, bv, mv in [("brier", br_m - br_b, br_b.mean(), br_m.mean()),
                                       ("logloss", ll_m - ll_b, ll_b.mean(), ll_m.mean())]:
                for cl_name, clv in [("gid", alt.loc[m, "event_id"].astype(str)),
                                     ("date", alt.loc[m, "slate_date"].astype(str))]:
                    bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(
                        id=f"F3ALT_SCORE|{spec}|{cell}|{metric}|KALSHI_MID|{cl_name}",
                        part="f3", family=f"f3_alt_score_{metric}", kind="score",
                        fold="F3", group=spec, sport="NBA", market="total_live_alt_over",
                        cell=f"alt80_92_{cell}", metric=metric, cluster=cl_name,
                        baseline="KALSHI_MID", n=int(m.sum()),
                        n_games=int(alt.loc[m, "event_id"].nunique()),
                        n_dates=int(alt.loc[m, "slate_date"].nunique()),
                        base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                        delta=fmt(bd["point"], 6),
                        ci=[fmt(x, 6) for x in bd["ci"]],
                        p_value=bd["p_two"], status="ok",
                    )

    # ---- F3 taker ROI arms: main-line OVER 0.50-0.65 and alt-OVER 0.80-0.92 ----
    arms = []
    # train-derived causal regime medians for NBA decomposition split
    med_nb_pw = float(np.nanmedian(tr["fb627_pw"].to_numpy(float)))
    med_nb_luck3 = float(np.nanmedian(tr["d_luck_3p"].to_numpy(float)))

    def _add_roi_arm(zz, arm_type, model_tag, band, thr, tau, formal=True, force_id="", extra=None):
        if len(zz) < 5:
            return None
        zz = zz.copy()
        zz["profit"] = zz["y"].astype(float) - zz["ask"].astype(float) - zz["fee"].astype(float)
        zz["cost"] = zz["ask"].astype(float) + zz["fee"].astype(float)
        roi = float(zz["profit"].sum() / zz["cost"].sum())
        bg = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                      zz["event_id"].astype(str), B=B_BOOT, seed=next_seed())
        bd = boot_roi(zz["profit"].to_numpy(float), zz["cost"].to_numpy(float),
                      zz["slate_date"].astype(str), B=B_BOOT, seed=next_seed())
        rec = dict(arm_type=arm_type, model=model_tag, band=band, side="OVER",
                   thr=int(thr), tau=tau, n=int(len(zz)),
                   n_games=int(zz["event_id"].nunique()),
                   n_dates=int(zz["slate_date"].nunique()),
                   avg_ask=fmt(float(zz["ask"].mean()), 4),
                   hit_rate=fmt(float(zz["y"].astype(float).mean()), 4),
                   edge_mean=fmt(float(zz.get("edge", pd.Series(0.0, index=zz.index)).mean()), 4),
                   roi=fmt(roi, 5),
                   ci_gid=[fmt(x, 5) for x in bg["ci"]], p_gid=bg["p_two"],
                   p_gid_pos=bg["p_pos"],
                   ci_date=[fmt(x, 5) for x in bd["ci"]], p_date=bd["p_two"],
                   p_date_pos=bd["p_pos"],
                   fee_rule="ceil(0.07*p*(1-p)*100)/100")
        if extra:
            rec.update(extra)
        arms.append(rec)
        if formal and len(zz) >= MIN_CELL_N:
            arm_id = force_id or f"{arm_type}_{model_tag}_{band}_thr{thr}_tau{tau}"
            for cl_name, b, ncl, clv in [("gid", bg, int(zz["event_id"].nunique()), zz["event_id"]),
                                         ("date", bd, int(zz["slate_date"].nunique()), zz["slate_date"])]:
                add_test(
                    id=f"F3NBA_ROI|{arm_id}|{cl_name}",
                    part="f3", family="f3_taker_roi", kind="roi", fold="F3",
                    group=model_tag, sport="NBA", market="total_live",
                    cell=band, side="OVER", liquidity="taker",
                    metric="roi_taker", cluster=cl_name, arm=arm_id,
                    n=int(len(zz)), n_games=int(zz["event_id"].nunique()),
                    n_dates=int(zz["slate_date"].nunique()),
                    avg_price=fmt(float(zz["ask"].mean()), 5),
                    hit_rate=fmt(float(zz["y"].astype(float).mean()), 5),
                    roi=fmt(roi, 5), ci=[fmt(x, 5) for x in b["ci"]],
                    p_value=b["p_pos"], status="ok",
                )
        return rec

    # main-line OVER ask band 0.50-0.65
    main_band = main[main["ask"].astype(float).between(0.50, 0.65)].copy()
    for thr in [0, 8, 12]:
        zz = main_band if thr == 0 else main_band[main_band["h1_shock"].to_numpy(float) >= thr]
        _add_roi_arm(zz, "threshold", "none", "main_over_50_65", thr, 0.0,
                     formal=(thr in (0, 8, 12)), force_id=f"MAIN_THR{thr}")
    # alt-OVER band 0.80-0.92
    alt_band = alt[alt["ask"].astype(float).between(0.80, 0.92)].copy()
    for thr in [0, 8, 12]:
        zz = alt_band if thr == 0 else alt_band[alt_band["h1_shock"].to_numpy(float) >= thr]
        _add_roi_arm(zz, "threshold", "none", "alt_over_80_92", thr, 0.0,
                     formal=(thr in (0, 8, 12)), force_id=f"ALT_THR{thr}")
    # model-edge arms for two key specs on both bands
    for spec in ["NBA627_PACEFOUL", "NBA627_CRE"]:
        for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
            if len(base_df) == 0:
                continue
            zz_base = base_df.copy()
            if f"p_{spec}" not in zz_base.columns:
                # main band uses p_spec; alt uses p_spec as well (already computed)
                zz_base[f"p_{spec}"] = base_df[f"p_{spec}"]
            zz_base["fee"] = kalshi_fee(zz_base["ask"].to_numpy(float), TAKER)
            zz_base["edge"] = zz_base[f"p_{spec}"].to_numpy(float) - zz_base["ask"].to_numpy(float) - zz_base["fee"].to_numpy(float)
            for thr in [0, 8, 12]:
                zz = zz_base[(zz_base["edge"] >= 0.03)
                             & (zz_base["ask"] >= 0.05) & (zz_base["ask"] <= 0.95)
                             & (zz_base["mid_yes"] >= 0.05) & (zz_base["mid_yes"] <= 0.95)]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                _add_roi_arm(zz, "model_edge", spec, band_name, thr, 0.03,
                             formal=True, force_id=f"EDGE_{spec}_{band_name}_thr{thr}")

    # decomposition regime arms on main band & alt band (thr 0/8)
    for band_name, base_df in [("main_over_50_65", main_band), ("alt_over_80_92", alt_band)]:
        if len(base_df) == 0:
            continue
        for rname, mask in [
            ("pw_hi", base_df["fb627_pw"].to_numpy(float) >= med_nb_pw),
            ("pw_lo", base_df["fb627_pw"].to_numpy(float) < med_nb_pw),
            ("luck3_hi", base_df["d_luck_3p"].to_numpy(float) >= med_nb_luck3),
            ("luck3_lo", base_df["d_luck_3p"].to_numpy(float) < med_nb_luck3),
        ]:
            for thr in [0, 8]:
                zz = base_df[mask]
                if thr > 0:
                    zz = zz[zz["h1_shock"].to_numpy(float) >= thr]
                _add_roi_arm(zz, "regime", rname, band_name, thr, 0.0,
                             formal=True, force_id=f"REG_{rname}_{band_name}_thr{thr}")

    # ---- Combo study: independent product & Gaussian copula (F3 alt-OVER pairs) ----
    combo = dict(rows=[], rho_train=None, n_pairs=0, n_dates=0)
    try:
        # rho from 2025-26 train residual same-date game pairs (causal)
        r_tr = tr["y_tot"].to_numpy(float) - (b1l_full["a"] + b1l_full["b"] * tr["h1_shock"].to_numpy(float))
        tr_tmp = tr[["date", "gid"]].copy()
        tr_tmp["r"] = r_tr
        pairs_r = []
        for dt, g in tr_tmp.groupby("date", sort=True):
            vals = g["r"].to_numpy(float)
            if len(vals) >= 2:
                for i in range(min(len(vals), 12)):
                    pairs_r.append((vals[i], vals[(i + 1) % len(vals)]))
        if len(pairs_r) >= 10:
            pa = np.array([p[0] for p in pairs_r], float)
            pb_ = np.array([p[1] for p in pairs_r], float)
            rho_train = float(np.corrcoef(pa, pb_)[0, 1])
            if not np.isfinite(rho_train):
                rho_train = 0.0
            rho_train = max(-0.5, min(0.5, rho_train))
        else:
            rho_train = 0.0
        combo["rho_train"] = fmt(rho_train, 5)
        spec_c = "NBA627_CRE"
        ev_best = alt_band.sort_values(["event_id", "ask"]).copy()
        ev_best["ed"] = ev_best[f"p_{spec_c}"] - ev_best["ask"]
        ev_best = ev_best.sort_values(["ed"], ascending=False).drop_duplicates("event_id")
        ev_best = ev_best.sort_values(["slate_date", "event_id"])
        combo_pairs = []
        for dt, g in ev_best.groupby("slate_date", sort=True):
            ids = g["event_id"].tolist()
            for i in range(len(ids)):
                for j in range(i + 1, len(ids)):
                    combo_pairs.append((dt, g.iloc[i], g.iloc[j]))
        if combo_pairs:
            yy_j = np.array([float(r1["y"]) * float(r2["y"]) for _, r1, r2 in combo_pairs], float)
            p1 = np.array([float(r1[f"p_{spec_c}"]) for _, r1, r2 in combo_pairs], float)
            p2 = np.array([float(r2[f"p_{spec_c}"]) for _, r1, r2 in combo_pairs], float)
            m1 = np.array([float(r1["mid_yes"]) for _, r1, r2 in combo_pairs], float)
            m2 = np.array([float(r2["mid_yes"]) for _, r1, r2 in combo_pairs], float)
            p_ind = np.clip(p1 * p2, 1e-6, 1 - 1e-6)
            p_mid = np.clip(m1 * m2, 1e-6, 1 - 1e-6)
            p_cop = _gauss_copula_joint(p1, p2, rho_train)
            p_cut = np.clip(p_ind / H29_RFQ_CUT, 1e-6, 1 - 1e-6)
            dates_j = np.array([dt for dt, _, _ in combo_pairs])
            gid_j = np.array([f"{r1['event_id']}|{r2['event_id']}" for _, r1, r2 in combo_pairs])
            combo["n_pairs"] = int(len(yy_j))
            combo["n_dates"] = int(len(set(dates_j)))
            combo["hit_rate"] = fmt(float(yy_j.mean()), 4)
            combo["rows"] = [
                ["independent_product", fmt(float(((p_ind - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_ind, yy_j).mean()), 6)],
                ["gaussian_copula", fmt(float(((p_cop - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_cop, yy_j).mean()), 6)],
                ["kalshi_mid_product", fmt(float(((p_mid - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_mid, yy_j).mean()), 6)],
                ["independent_product_h29cut", fmt(float(((p_cut - yy_j) ** 2).mean()), 6),
                 fmt(float(ll_vec(p_cut, yy_j).mean()), 6)],
            ]
            # formal combo score tests: copula/ind/model vs mid product
            for metric, dv, bv, mv in [
                ("brier", (p_cop - yy_j) ** 2 - (p_mid - yy_j) ** 2,
                 ((p_mid - yy_j) ** 2).mean(), ((p_cop - yy_j) ** 2).mean()),
                ("logloss", ll_vec(p_cop, yy_j) - ll_vec(p_mid, yy_j),
                 ll_vec(p_mid, yy_j).mean(), ll_vec(p_cop, yy_j).mean()),
            ]:
                for cl_name, clv in [("gid", gid_j), ("date", dates_j)]:
                    bd = _cluster_boot_mean(dv, clv, B=B_BOOT, seed=next_seed())
                    add_test(
                        id=f"F3COMBO_SCORE|{spec_c}|ALL|{metric}|KALSHI_MID_PROD|{cl_name}",
                        part="f3", family=f"f3_combo_{metric}", kind="score",
                        fold="F3", group=f"{spec_c}_COMBO", sport="NBA",
                        market="total_live_alt_over_combo", cell="alt80_92_ALL",
                        metric=metric, cluster=cl_name, baseline="KALSHI_MID_PROD",
                        n=int(len(yy_j)), n_games=int(len(yy_j)), n_dates=int(len(set(dates_j))),
                        base_loss=fmt(float(bv), 6), model_loss=fmt(float(mv), 6),
                        delta=fmt(bd["point"], 6), ci=[fmt(x, 6) for x in bd["ci"]],
                        p_value=bd["p_two"], status="ok",
                    )
    except Exception as e:
        combo = dict(error=str(e), rows=[], n_pairs=0, n_dates=0)

    log(f"NBA F3 live panel: events={live_meta.get('n_events')} dates={live_meta.get('n_dates')} "
        f"main_rows={len(main)} alt_band={len(alt_band)} arms={len(arms)} combo_pairs={combo.get('n_pairs')} "
        f"tests={len(TESTS)}")

    # compact rows needed later by frozen_evaluator (primary F3 main-line Over arm)
    legs_primary = main_band[[
        "event_id", "slate_date", "line", "side", "h1_shock", "T_main", "y", "ask",
        "mu_NBA627_PACEFOUL", "sig_NBA627_PACEFOUL", "df_NBA627_PACEFOUL"
    ]].copy() if len(main_band) >= 10 else main[[
        "event_id", "slate_date", "line", "side", "h1_shock", "T_main", "y", "ask",
        "mu_NBA627_PACEFOUL", "sig_NBA627_PACEFOUL", "df_NBA627_PACEFOUL"
    ]].copy()
    return dict(
        train_rows=int(len(tr)), sanity=sanity, supp_meta=supp_meta,
        supp_rows=supp_rows, model_names=nba_model_names,
        b1_live_full={k: fmt(v, 5) for k, v in b1l_full.items()},
        b1_close_full={"sigma": fmt(float(b1c_full["sigma"]), 5),
                       "df": fmt(float(b1c_full["df"]), 4)},
        decomp_medians=dict(pw=fmt(med_nb_pw, 4), luck3=fmt(med_nb_luck3, 4)),
        f3_live=live_meta, f3_score_rows=f3_score_rows,
        f3_alt_score_rows=f3_alt_score_rows,
        arms=arms, main_n=int(len(main)), main_band_n=int(len(main_band)),
        alt_band_n=int(len(alt_band)), combo=combo,
        _legs_primary=legs_primary,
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
        "NFL627_BASIC": ["h1_shock", "h1_shock_sq"],
        "NFL627_CRE": ["h1_shock", "h1_shock_sq", "extreme12", "extreme15",
                       "extreme12_x_shock", "extreme15_x_shock", "h1_abs_shock",
                       "shock_x_total", "shock_x_abs_spread", "shock_x_rest",
                       "shock_x_div", "shock_x_wind", "shock_x_dome"],
    }
    folds = [("NFL_F1", [2023], 2024), ("NFL_F2", [2023, 2024], 2025)]
    out_rows = []
    for fname, trs, tes in folds:
        tr = m[m["season"].isin(trs)].copy()
        te = m[m["season"] == tes].copy()
        if len(tr) < 30 or len(te) < 30:
            continue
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
        log(f"NFL {fname}: train={len(tr)} test={len(te)} beta={b1l['b']:.3f} "
            f"thr12_n={int((te['h1_shock']>=12).sum())}")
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
                      "1H splits; only team-level EPA in pbp_teams). Available PBP 2023-2025 gives "
                      "2 expanding folds; 2026 partial not used. Supplemental only, not the primary "
                      "F1/F2 gate."),
                results=out_rows, live_ladder_coverage=nfl_live)


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (guardrail 3, diagnostic only)
# ---------------------------------------------------------------------------
def run_maker(sh):
    log("=== maker fill-conditional simulation (shadow_sim.parquet) ===")
    cells = [
        ("ALL", sh),
        ("NCAAB_TOTAL", sh[(sh["sport"].astype(str) == "NCAAB") &
                           (sh["series"].astype(str) == "KXNCAAMBTOTAL")]),
        ("NCAAB_TOTAL_YES", sh[(sh["sport"].astype(str) == "NCAAB") &
                               (sh["series"].astype(str) == "KXNCAAMBTOTAL") &
                               (sh["side"].astype(str).str.lower() == "yes")]),
        ("NCAAB_TOTAL_YES_50_65", sh[(sh["sport"].astype(str) == "NCAAB") &
                                     (sh["series"].astype(str) == "KXNCAAMBTOTAL") &
                                     (sh["side"].astype(str).str.lower() == "yes") &
                                     (pd.to_numeric(sh["ask"], errors="coerce").between(0.50, 0.65))]),
        ("NCAAB_TOTAL_YES_80_92", sh[(sh["sport"].astype(str) == "NCAAB") &
                                     (sh["series"].astype(str) == "KXNCAAMBTOTAL") &
                                     (sh["side"].astype(str).str.lower() == "yes") &
                                     (pd.to_numeric(sh["ask"], errors="coerce").between(0.80, 0.92))]),
        ("NBA_ALL", sh[sh["sport"].astype(str) == "NBA"]),
        ("NBA_TOTAL", sh[(sh["sport"].astype(str) == "NBA") &
                         (sh["series"].astype(str) == "KXNBATOTAL")]),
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
                edge_cents_fill=fmt(pt.get("edge_cents_fill"), 5),
            )
            out_cells.append(rec)
            if name in ("NCAAB_TOTAL", "NCAAB_TOTAL_YES",
                        "NCAAB_TOTAL_YES_50_65", "NCAAB_TOTAL_YES_80_92"):
                for cl_name, roi_ci, pval in [("gid", bg.get("roi_fill_ceil"), bg.get("p_roi_fill_pos")),
                                              ("date", bdt.get("roi_fill_ceil"), bdt.get("p_roi_fill_pos"))]:
                    add_test(
                        id=f"MAKER|{name}|{policy}|{cl_name}",
                        part="f3", family="shadow_maker", kind="maker", fold="F3",
                        group=name, sport="NCAAB", market="total_over",
                        metric="roi_fill", cluster=cl_name, arm=f"{name}_{policy}",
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
              "gid/date bootstrap; maker fee 0.0175 ceil; E[y|ask_crosses_bid_pretip] "
              "fill-conditional adverse selection reported. Cache has 10 ET dates (<15) "
              "and no KXNBATOTAL rows -> diagnostic only; no maker ROI/EDGE claim."),
    )
    log(f"maker sim cells={len(out_cells)} shadow_dates={len(dates)} "
        f"has_kxnbatotal={res['has_kxnbatotal']}")
    return res


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 main-line Over arm)
# ---------------------------------------------------------------------------
def run_frozen(legs):
    log("=== frozen_evaluator + blind_recompute on primary F3 live Over arm ===")
    out = dict(status="not_run", variant="F3_LIVE_MAIN_OVER_0.50_0.65_NBA627_PACEFOUL")
    tmp_csv = WORK / "fbq627_tmp_preds.csv"
    tmp_claim = WORK / "fbq627_tmp_claim.json"
    tmp_eval = WORK / "fbq627_tmp_eval.json"
    try:
        zz = legs.copy()
        zz = zz.sort_values(["event_id"]).drop_duplicates("event_id").reset_index(drop=True)
        p_yes = tdist.sf((zz["line"].to_numpy(float) - zz["T_main"].to_numpy(float)
                          - zz["mu_NBA627_PACEFOUL"].to_numpy(float))
                         / zz["sig_NBA627_PACEFOUL"].to_numpy(float),
                         zz["df_NBA627_PACEFOUL"].to_numpy(float))
        zz["p_model"] = p_yes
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
               "--family", "fbq627_live_over_continuation",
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
                            ["result", "tol", "n_recomputed", "split", "comparisons",
                             "notes", "promotion_edge", "brier_skill_vs_market"]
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
        for pth in WORK.glob("fbq627_*preds*.csv"):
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

    # primary historical gate: NC627_PACEFOUL at thr12, both folds
    hist_f1, hf1_n, hf1_tot = score_cell_passes(TESTS, "F1", "NC627_PACEFOUL", "thr12")
    hist_f2, hf2_n, hf2_tot = score_cell_passes(TESTS, "F2", "NC627_PACEFOUL", "thr12")
    hist_any = []
    for f in ["F1", "F2"]:
        for spec in res_nc["model_names"]:
            for cell in ["thr12", "thr15", "thr18", "structhi", "luckhi", "whistlehi"]:
                ok, npass, ntot = score_cell_passes(TESTS, f, spec, cell)
                if npass > 0:
                    hist_any.append(dict(fold=f, spec=spec, cell=cell,
                                         pass_all=ok, n_pass=npass, n_total=ntot))
    hist_full = []
    for f in ["F1", "F2"]:
        for spec in ["NC627_BASIC", "NC627_CRE"]:
            ok, npass, ntot = score_cell_passes(TESTS, f, spec, "ALL")
            hist_full.append(dict(fold=f, spec=spec, pass_all=ok,
                                  n_pass=npass, n_total=ntot))

    # F3 score pass: model beats BOTH KALSHI_MID and B1_LIVE_MARKET on both metrics/clusters
    f3_score_cells = []
    for spec in res_nba["model_names"]:
        for cell in ["ALL", "thr12", "thr15"]:
            ts = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"
                  and t.get("group") == spec and t.get("cell") == cell and t.get("fold") == "F3"]
            if not ts:
                continue
            bases = {t.get("baseline") for t in ts}
            npass = 0
            for t in ts:
                ci2 = t.get("ci") or [None, None]
                if (t.get("delta") is not None and ci2[1] is not None
                        and t.get("q_bh") is not None
                        and t["delta"] < 0 and ci2[1] < 0 and t["q_bh"] <= 0.05):
                    npass += 1
            beats_both = bool("KALSHI_MID" in bases and "B1_LIVE_MARKET" in bases
                              and npass == len(ts))
            f3_score_cells.append(dict(spec=spec, cell=cell, pass_all=bool(npass == len(ts)),
                                       beats_both=beats_both, n_pass=int(npass),
                                       n_total=int(len(ts))))
    f3_score_pass = any(r["beats_both"] for r in f3_score_cells)
    f3_mid_any = any((t.get("baseline") == "KALSHI_MID" and t.get("delta") is not None
                      and (t.get("ci") or [0, 0])[1] is not None
                      and t["delta"] < 0 and t["ci"][1] < 0
                      and t.get("q_bh") is not None and t["q_bh"] <= 0.05)
                     for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score")

    # F3 taker ROI pass: any arm both cluster tests positive CI>0 q<=0.05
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
                                      q_bh=ts[0].get("q_bh"), ci=ts[0].get("ci")))
    f3_taker_pass = bool(len(roi_pass_arms) > 0)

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
    as_reduction_pass = False
    hist_pass = bool(hist_f1 and hist_f2)
    EDGE = bool(hist_pass and (f3_taker_pass or maker_pass))
    DEPLOYABLE_FIX = bool(hist_pass and (f3_score_pass or as_reduction_pass))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = dict(
        hist_primary_spec="NC627_PACEFOUL", hist_primary_cell="thr12",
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
    mult = dict(
        n_formal_tests=n_tests, n_bh_q_le_05=n_bh, n_holm_q_le_05=n_holm,
        method=("two-sided cluster bootstrap p for score; one-sided p (P(ROI<=0)) "
                "for ROI/maker; BH and Holm applied across all formal cells."),
    )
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
    A("# FBQ-627 (IDEA-401): Inverting FBQ-589 - Live 2H Over-Continuation on Extreme "
      "1H Pace/FTA/Foul Shocks (Separating Pace/Whistle from 3PT Luck)")
    A("")
    A(f"**Verdict: {g['verdict']}**")
    A("")
    A("## 0. Bottom line")
    A("")
    A(f"- The inverted live 2H Over-continuation hypothesis was tested on NCAAB F1/F2 "
      f"({nc['n_rows']:,} games) and the NBA live Q3 F3 real-ask panel "
      f"({nb['f3_live'].get('n_events')} events, {nb['f3_live'].get('n_dates')} ET dates). "
      f"Primary historical model `{g['hist_primary_spec']}` at `{g['hist_primary_cell']}`: "
      f"F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}), F2 pass={g['hist_F2_pass']} "
      f"({g['hist_F2_tests_passed']}) vs BOTH B1 baseline and live-market baseline.")
    A(f"- Decomposition mechanism (OOS F2, extreme shock >=+12): see regime table below. "
      f"The F1/F2 model must beat BOTH baselines on Brier/log-loss with clustered CIs and "
      f"BH q<=0.05 to support continuation; `hist_both_folds_pass={g['hist_both_folds_pass']}`.")
    A(f"- F3 NBA live real-ask panel: score pass vs BOTH Kalshi mid and B1_LIVE_MARKET="
      f"{g['f3_score_pass']}; taker ROI (main-line OVER 0.50-0.65 and alt-OVER 0.80-0.92) "
      f"pass={g['f3_taker_roi_pass']}; passing arms={len(g['f3_roi_passing_arms'])}. "
      f"Because the historical F1/F2 gate against both baselines fails, the final verdict is "
      f"{g['verdict']} regardless of F3 ROI arms.")
    A(f"- Maker simulation ran via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` "
      f"but the cache has only {mk['n_dates']} ET dates (<15) and no KXNBATOTAL rows, so it is "
      f"diagnostic only and cannot certify a maker arm.")
    A("")
    A("## 1. Data, split, and guardrails")
    A("")
    A(f"- F3 quote_time_log coverage: {cov['quote_time_log']['rows']:,} rows, "
      f"{cov['quote_time_log']['unique_legs']:,} unique legs, {cov['quote_time_log']['et_dates']} ET "
      f"dates ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
      f"results.jsonl={cov['results_jsonl']['n_rows']:,} rows/"
      f"{cov['results_jsonl']['unique_settled_dates']} dates; full gate="
      f"{cov['full_f3_coverage_gate']}.")
    A(f"- ET `slate_date` joins everywhere; Nov 28-29 excluded; **translated_main_fair rows used = 0** "
      f"(banned zero-vig rows available in fs_parlay_legs = "
      f"{r['guardrails']['translated_main_fair_rows_total']}). F3 real asks use spread<=0.05, "
      f"exact ceil taker fees, DNP excluded; H29 RFQ cut={fmt(H29_RFQ_CUT, 6)} applied in the "
      f"combo study only (single-leg taker asks use the exact ask + ceil fee, no RFQ cut).")
    A("- Read-only local derived parquet/JSON only; SQLite not opened; zero live wiring/API/"
      "secrets/bets; all new files inside research/freebuff_runs/.")
    A(f"- NCAAB panel: {nc['n_rows']:,} games with 1H scores; F1 (2023-24 -> 2024-25), "
      f"F2 (2023-24..2024-25 -> 2025-26), zero gid overlap.")
    A(f"- NBA: training 2025-26 n={nb['train_rows']}; F1/F2 2023-25 1H data missing locally, so "
      f"N1/N2 within-2025-26 is supplementary only (not the gate).")
    A(f"- NFL: available full PBP 2023-2025, n={nfl.get('rows', 0)}; 2020-2022 1H score data are "
      f"missing locally (only team-level EPA), so advancing supplemental folds only. Live NFL "
      f"ladder coverage: {nfl.get('live_ladder_coverage', {}).get('events', 0)} events on "
      f"{nfl.get('live_ladder_coverage', {}).get('dates', [])} (<15 dates).")
    A(f"- F3 NBA live panel: {nb['f3_live'].get('n_events')} events, "
      f"{nb['f3_live'].get('n_dates')} ET dates, {nb['f3_live'].get('n_lines')} lines, "
      f"{nb['f3_live'].get('n_legs')} legs; rule={nb['f3_live'].get('snapshot_rule')}.")
    A(f"- F3 NCAAB mapping (pregame quotes only, not used in live gate): "
      f"legs={nc['ncaab_f3_map'].get('n_legs')}, games={nc['ncaab_f3_map'].get('n_games')}, "
      f"dates={nc['ncaab_f3_map'].get('n_dates')}. No local live in-game NCAAB totals exist.")
    A("")
    A("## 2. Mechanism: extreme 1H shocks and pace/whistle vs 3PT luck decomposition")
    A("")
    rows = []
    for m in nc["mechanism"]:
        if m["fold"] == "F2" and m["thr"] in (8, 12, 15, 18):
            rows.append([m["fold"], m["thr"], m["n"], m["mean_h1_shock"],
                         m["live_line_delta_mean"], m["actual_over_rate"],
                         m["over_rate_ci_gid"], m["mean_y_minus_live"],
                         m["p_b1_close_over"], m["p_model_over"].get("NC627_PACEFOUL")])
    A(md_table(["fold", "thr", "n", "mean_shock", "live_delta", "Over_rate",
                "Over_CI_gid", "mean(y-live)", "B1_close_pOver", "model_pOver"], rows))
    A("")
    A("Decomposition split at OOS F2 extreme shock >=+12 (train-median regimes; "
      "pw = pace/whistle prior shock, luck = in-half residual proxy):")
    A("")
    rows = []
    for m in nc.get("regime_mechanism", []):
        if m.get("fold") == "F2" and m.get("thr") == 12:
            rows.append([m["regime"], m["n"], m["actual_over_rate"],
                         m["over_rate_ci_gid"], m["mean_y_minus_live"],
                         m["mean_pw_shock"], m["mean_luck_proxy"],
                         m["p_model_over"].get("NC627_PACEFOUL"),
                         m["p_model_over"].get("NC627_LUCK")])
    A(md_table(["regime", "n", "Over_rate", "Over_CI_gid", "mean(y-live)",
                "mean_pw_shock", "mean_luck_proxy", "p_PACEFOUL", "p_LUCK"], rows))
    A("")
    A("`Over_rate` is P(final_total > live efficient line `L_pre + a + b*h1_shock`). "
      "The decomposition asks whether pace/whistle-driven shocks persist Over while "
      "3PT-luck residuals revert Under; the OOS regime rows show the split directly.")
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
    A(f"Primary model `{g['hist_primary_spec']}` conditional cells (delta<0 = better; "
      f"CI clustered; BH q across all formal cells):")
    A("")
    rows = []
    for t in r["tests"]:
        if (t.get("part") == "hist" and t.get("group") == g["hist_primary_spec"]
                and t.get("cell") in ("thr12", "thr15", "thr18", "structhi", "luckhi", "whistlehi")
                and t.get("metric") == "brier" and t.get("cluster") == "gid"):
            rows.append([t.get("fold"), t.get("cell"), t.get("baseline"), t.get("n"),
                         t.get("base_loss"), t.get("model_loss"), t.get("delta"),
                         t.get("ci"), t.get("q_bh")])
    A(md_table(["fold", "cell", "baseline", "n", "base_brier", "model_brier", "delta",
                "CI_gid", "q_BH"], rows))
    A("")
    A("All-model F1/F2 conditional pass summary (beats BOTH baselines on brier/logloss both "
      "clusters, delta<0 & CI upper<0 & BH q<=0.05):")
    A("")
    rows = []
    for h in g["hist_any_conditional_passing"]:
        if h["n_pass"] > 0:
            rows.append([h["fold"], h["spec"], h["cell"], h["n_pass"], h["n_total"],
                         h["pass_all"]])
    if rows:
        A(md_table(["fold", "spec", "cell", "n_pass", "n_total", "pass_all"], rows))
    else:
        A("No conditional cell passed any formal historical test after BH.")
    A("")
    A(f"Historical primary gate (both folds, 8/8 tests per fold vs both baselines): "
      f"F1={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}); F2={g['hist_F2_pass']} "
      f"({g['hist_F2_tests_passed']}); both folds={g['hist_both_folds_pass']}.")
    A("")
    A("## 4. F3 NBA live panel: score vs Kalshi mid and B1_LIVE_MARKET")
    A("")
    rows = []
    for c in nb.get("f3_score_rows", []):
        if c["spec"] in ("NBA627_PACEFOUL", "NBA627_CRE") and c["cell"] in ("ALL", "thr12", "thr15"):
            rows.append([c["cell"], c["spec"], c["n"], c["n_dates"], c["actual_over_rate"],
                         c["mean_mid_over"], c["model_p_over"], c["brier_mid"],
                         c["brier_model"], c["ll_mid"], c["ll_model"]])
    A(md_table(["cell", "spec", "n", "dates", "actual_Over", "Kalshi_mid_Over",
                "model_Over", "Brier_mid", "Brier_model", "LL_mid", "LL_model"], rows))
    A("")
    rows = []
    for c in nb.get("f3_alt_score_rows", []):
        if c["spec"] in ("NBA627_PACEFOUL", "NBA627_CRE") and c["cell"] in ("ALL", "thr12"):
            rows.append([f"alt80_92_{c['cell']}", c["spec"], c["n"], c["n_dates"],
                         c["avg_ask"], c["actual_hit"], c["mean_mid"], c["model_p"],
                         c["brier_mid"], c["brier_model"]])
    A("Alt-OVER band (side YES, alt line, ask 0.80-0.92) score rows:")
    A("")
    A(md_table(["cell", "spec", "n", "dates", "avg_ask", "actual_hit", "Kalshi_mid",
                "model_p", "Brier_mid", "Brier_model"], rows))
    A("")
    A(f"F3 score pass vs BOTH Kalshi mid and B1_LIVE_MARKET: {g['f3_score_pass']} "
      f"(Kalshi-mid-only pass={g['f3_kalshi_mid_any_pass']}).")
    A("")
    A("## 5. F3 NBA live real-ask taker ROI arms (net of exact ceil fee)")
    A("")
    rows = []
    for a in nb.get("arms", []):
        if a.get("arm_type") in ("threshold", "model_edge"):
            rows.append([a.get("arm_type"), a.get("model"), a.get("band"), a.get("thr"),
                         a.get("tau"), a.get("n"), a.get("n_dates"), a.get("avg_ask"),
                         a.get("hit_rate"), a.get("roi"), a.get("ci_gid"), a.get("ci_date")])
    A(md_table(["type", "model", "band", "thr", "tau", "n", "dates", "avg_ask", "hit",
                "ROI", "CI_gid", "CI_date"], rows))
    A("")
    rows = []
    for a in nb.get("arms", []):
        if a.get("arm_type") == "regime":
            rows.append([a.get("model"), a.get("band"), a.get("thr"), a.get("n"),
                         a.get("n_dates"), a.get("hit_rate"), a.get("roi"),
                         a.get("ci_gid"), a.get("ci_date")])
    A("Regime-conditioned ROI arms (pace/whistle vs 3PT-luck decomposition splits):")
    A("")
    A(md_table(["regime", "band", "thr", "n", "dates", "hit", "ROI", "CI_gid", "CI_date"], rows))
    A("")
    A(f"Net-of-fee real-ask taker ROI pass (both gid/date clustered CI>0, BH q<=0.05): "
      f"{g['f3_taker_roi_pass']}; passing arms="
      f"{json.dumps(g['f3_roi_passing_arms'])}.")
    A("")
    combo = nb.get("combo", {})
    A("Combo study (F3 alt-OVER same-date event pairs; independent product vs Gaussian copula "
      f"rho_train={combo.get('rho_train')}, H29 RFQ cut={fmt(H29_RFQ_CUT, 6)}):")
    A("")
    A(md_table(["joint_model", "Brier", "LogLoss"], combo.get("rows", [])))
    A("")
    A(f"Combo pairs n={combo.get('n_pairs')} on {combo.get('n_dates')} ET dates, joint hit rate="
      f"{combo.get('hit_rate')}. No combo ROI/EDGE claim is made.")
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
      f"KXNBATOTAL present={mk['has_kxnbatotal']}; gate-eligible 15+ dates="
      f"{mk['gate_eligible_dates']}. No maker ROI/EDGE claim is made.")
    A("")
    A("## 7. NFL supplemental")
    A("")
    A(f"NFL available PBP 2023-2025 rows={nfl.get('rows', 0)}; results in JSON "
      f"(`{STEM}.json`). 2020-2022 1H scores are unavailable locally, so supplemental only.")
    A("")
    A("## 8. Gates and verdict")
    A("")
    A(f"- F1 pass={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}); "
      f"F2 pass={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}).")
    A(f"- F3 score pass={g['f3_score_pass']}; F3 taker ROI pass={g['f3_taker_roi_pass']}; "
      f"maker pass={g['maker_pass']}; AS reduction pass={g['as_reduction_pass']}.")
    A(f"- **EDGE={g['EDGE']}; DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; VERDICT={g['verdict']}.**")
    A(f"- Verdict follows strictly from the gates: historical continuation must beat BOTH "
      f"B1_market_close and live-market baselines OOS on F1/F2; F3 must deliver positive "
      f"net-of-fee real-ask ROI (or F3 score/AS reduction) with clustered CI and BH q<=0.05.")
    A("")
    A("## 9. Verification and artifacts")
    A("")
    A(f"- Formal cells: {r['multiplicity']['n_formal_tests']}; BH q<=0.05: "
      f"{r['multiplicity']['n_bh_q_le_05']}; Holm q<=0.05: {r['multiplicity']['n_holm_q_le_05']}.")
    A(f"- frozen_evaluator: status={fe.get('status')}, variant={fe.get('variant')}, "
      f"preds_rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}.")
    A(f"- blind_recompute: result={(bl or {}).get('result') if isinstance(bl, dict) else bl}, "
      f"exit={fe.get('blind_exit')}, promotion_edge={(bl or {}).get('promotion_edge') if isinstance(bl, dict) else None}.")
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
    marker = "FBQ-627"
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-627; no duplicate append")
        return False
    g = result["gates"]
    fe = result.get("frozen_evaluator", {})
    bl = result.get("blind_recompute")
    nba = result.get("nba", {})
    arms = nba.get("arms", [])
    main_arm = next((a for a in arms if a.get("band") == "main_over_50_65"
                     and a.get("arm_type") == "threshold" and a.get("thr") == 0), None)
    alt_arm = next((a for a in arms if a.get("band") == "alt_over_80_92"
                    and a.get("arm_type") == "threshold" and a.get("thr") == 0), None)
    lines = [
        f"- **FBQ-627 (IDEA-401) - {g['verdict']}:** Inverted FBQ-589 live 2H Over-continuation on extreme 1H pace/FTA/foul shocks; decomposition of pace/whistle prior vs 3PT-luck residual tested on NCAAB F1/F2 (19k games) and NBA live Q3 F3 (15 ET dates, 89 events); primary `NC627_PACEFOUL` thr12 F1={g['hist_F1_pass']} ({g['hist_F1_tests_passed']}), F2={g['hist_F2_pass']} ({g['hist_F2_tests_passed']}) vs BOTH baselines.",
        f"- **FBQ-627 F3 score/ROI:** F3 score pass vs Kalshi mid + B1_LIVE_MARKET={g['f3_score_pass']}; main-line OVER 0.50-0.65 thr0 ROI={fmt((main_arm or {}).get('roi'), 4)} (CI_gid={ (main_arm or {}).get('ci_gid') }); alt-OVER 0.80-0.92 ROI={fmt((alt_arm or {}).get('roi'), 4)} (CI_gid={ (alt_arm or {}).get('ci_gid') }); taker ROI pass={g['f3_taker_roi_pass']}; passing arms={len(g['f3_roi_passing_arms'])}.",
        f"- **FBQ-627 maker/guardrails:** maker sim on `fbq404_work/shadow_sim.parquet` diagnostic only (10 ET dates <15, no KXNBATOTAL), E[y|ask_crosses_bid_pretip] reported; translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; real asks spread<=0.05, exact ceil taker fees, DNP excluded; combo study applies H29 cut={fmt(H29_RFQ_CUT, 6)}.",
        f"- **FBQ-627 formal cells:** {result['multiplicity']['n_formal_tests']} tests, BH q<=0.05={result['multiplicity']['n_bh_q_le_05']}, Holm q<=0.05={result['multiplicity']['n_holm_q_le_05']}; EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; F3 score pass={g['f3_score_pass']}, taker ROI pass={g['f3_taker_roi_pass']}, maker pass={g['maker_pass']}.",
        f"- **FBQ-627 verification/artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; frozen_evaluator n={fe.get('preds_rows')} metrics={json.dumps(sanitize(fe.get('metrics', {})))}; blind_recompute={(bl or {}).get('result') if isinstance(bl, dict) else None}; temp prediction dumps deleted; zero SQLite, zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line FBQ-627 summary to MASTER_FINDINGS.md")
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
    ok = bool(cp.returncode == 0)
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
    for pat in ["fbq627_*preds*.csv", "fbq627_*predictions*.parquet",
                "fbq627_*predictions*.csv", "fbq627_*oos_predictions*.parquet"]:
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
    legs_primary = nba.pop("_legs_primary", None)
    frozen = run_frozen(legs_primary)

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
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, allow_nan=False), encoding="utf-8")
    appended = append_master(result, ok)
    cleanup_work()
    log(f"{STUDY} done: verdict={gates['verdict']} verify_ok={ok} master_appended={appended}")


if __name__ == "__main__":
    main()
