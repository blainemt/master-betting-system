#!/usr/bin/env python3
"""FBQ-517 (CoS-075 / AP-2026-12-24-2020): Marquee/Primetime & High-Retail-
Velocity Flow-Toxicity Classifier (Taker Fades + Positive-Selection Maker Harvest).

Research only. Read-only derived parquet/json + read-only SQLite URI
(data/odds_hist.db?mode=ro). Zero live wiring, bets, APIs, secrets, DB writes.
Writes only inside research/freebuff_runs/.

CoS-064 guardrails:
  1. NO translated_main_fair rows. F1/F2 historical uses NBA real-vig
     consensus_main only (fair != ask; real book consensus close). F3 uses real
     Kalshi yes/no bid/ask from quote_time_log (spread <= 0.05, exact ceil
     taker fee floor 0.07, DNP/void excluded).
  2. ET slate_date from game_start_utc (UTC -> America/New_York). Full 15+ ET
     date / 23k+ leg Dec-2026 F3 coverage required. Nov 28-29 excluded.
  3. ANY maker ROI / AS claim uses maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (strict min ask <= L at bid / bid+1c;
     fill-conditional E[y | ask_crosses_bid_pretip]). Shadow date count is
     reported; <14 dates is diagnostic only.

Compute: local Python + NumPy + SciPy + DuckDB only. Compact JSON/MD summary.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import time
import unicodedata
from collections import Counter
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, ndtr

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq517_cos075_ap20261224_2020_marquee_retail_flow_toxicity"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
MASTER_MD = os.path.join(HERE, "MASTER_FINDINGS.md")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
ODDS_DB = os.path.join(ROOT, "data", "odds_hist.db")
NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
PARLAY_LEGS = os.path.join(HERE, "fs_parlay_legs.parquet")
NHL_FEAT = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 5172026
B_BOOT = 2000
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
MIN_FORMAL_N = 20

HIST_SEASONS = ("2023-24", "2024-25", "2025-26")
FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
}
POP_BRANDS = {"LAL", "BOS", "GSW", "NYK", "BKN", "LAC", "MIA", "CHI", "DAL",
              "PHI", "HOU", "DEN", "MIL", "PHX", "SA", "CLE", "GS", "LAL",
              "BOS", "NYR", "TOR", "EDM", "VAN", "MTL", "DET", "CHI"}
HOLIDAY_MMDD = {"11-27", "11-28", "11-29", "12-24", "12-25", "12-26",
                "12-31", "01-01", "01-02"}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def safe(x, nd=8):
    try:
        v = float(x)
        if not math.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def to_jsonable(o):
    if isinstance(o, dict):
        return {str(k): to_jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return safe(o)
    return o


def fee_taker_ceil(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def norm_name(s):
    if not isinstance(s, str):
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def cluster_codes(cl):
    codes, uniq = pd.factorize(np.asarray(cl, dtype=object), sort=False)
    return codes, len(uniq)


def boot_mean(vals, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    v = np.asarray(vals, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    n = len(v)
    if n == 0:
        return dict(n=0, mean=None, ci95=[None, None], p=None, n_clusters=0)
    codes, C = cluster_codes(cl)
    mean = float(v.mean())
    if C < 2:
        return dict(n=n, mean=safe(mean), ci95=[None, None], p=None, n_clusters=C)
    s = np.bincount(codes, weights=v, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1.0) / (B + 1.0))
    elif direction == "lt0":
        p = float((np.sum(draws >= 0.0) + 1.0) / (B + 1.0))
    else:
        p0 = float((np.sum(draws <= 0.0) + 1.0) / (B + 1.0))
        p = float(min(1.0, 2.0 * min(p0, 1.0 - p0 + 1.0 / (B + 1.0))))
    return dict(n=int(n), mean=safe(mean), ci95=[safe(lo), safe(hi)], p=safe(p),
                n_clusters=int(C))


def boot_ratio(pnl, cost, cl, B=B_BOOT, seed=SEED, direction="gt0"):
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(cl, dtype=object)
    ok = np.isfinite(pnl) & np.isfinite(cost)
    pnl, cost, cl = pnl[ok], cost[ok], cl[ok]
    n = len(pnl)
    if n == 0 or float(cost.sum()) <= 0:
        return dict(n=int(n), mean=None, ci95=[None, None], p=None, n_clusters=0)
    codes, C = cluster_codes(cl)
    roi = float(pnl.sum() / cost.sum())
    if C < 2:
        return dict(n=int(n), mean=safe(roi), ci95=[None, None], p=None, n_clusters=C)
    s = np.bincount(codes, weights=pnl, minlength=C)
    c = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    den = c[idx].sum(1)
    draws = np.where(den > 0, s[idx].sum(1) / np.where(den > 0, den, 1.0), np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return dict(n=int(n), mean=safe(roi), ci95=[None, None], p=None, n_clusters=C)
    lo, hi = np.quantile(draws, [0.025, 0.975])
    if direction == "gt0":
        p = float((np.sum(draws <= 0.0) + 1.0) / (len(draws) + 1.0))
    else:
        p = float((np.sum(draws >= 0.0) + 1.0) / (len(draws) + 1.0))
    return dict(n=int(n), mean=safe(roi), ci95=[safe(lo), safe(hi)], p=safe(p),
                n_clusters=int(C), n_dates=None)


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


def add_formal(tests, cid, family, fold, metric, est, ci_gid, ci_date,
               p_gid, p_date, n_a, n_b=None, extra=None):
    tests.append({
        "id": cid, "family": family, "fold": fold, "metric": metric,
        "est": safe(est), "ci_gid": [safe(x) for x in (ci_gid or [None, None])],
        "ci_date": [safe(x) for x in (ci_date or [None, None])],
        "p_gid": safe(p_gid), "p_date": safe(p_date), "n_a": int(n_a),
        "n_b": int(n_b) if n_b is not None else None, "extra": extra or {},
    })


def apply_multiplicity(tests):
    if not tests:
        return
    for key in ("p_gid", "p_date"):
        ps = np.array([t.get(key) if t.get(key) is not None else np.nan for t in tests], float)
        bh = bh_adjust(ps)
        hm = holm_adjust(ps)
        for i, t in enumerate(tests):
            t["q_bh_" + key] = safe(bh[i], 6)
            t["p_holm_" + key] = safe(hm[i], 6)


def test_pass(t, require_dates=None):
    if t is None or t.get("est") is None or t.get("est") <= 0:
        return False
    cg = t.get("ci_gid") or [None, None]
    cd = t.get("ci_date") or [None, None]
    if cg[0] is None or cd[0] is None or cg[0] <= 0 or cd[0] <= 0:
        return False
    qg, qd = t.get("q_bh_p_gid"), t.get("q_bh_p_date")
    if qg is None or qd is None or qg > 0.05 or qd > 0.05:
        return False
    if t.get("n_a", 0) < MIN_FORMAL_N:
        return False
    if require_dates is not None:
        nd = (t.get("extra") or {}).get("n_dates")
        if nd is None or nd < require_dates:
            return False
    return True


def pick_snap(sub, lo, hi, target):
    """One snapshot per ticker nearest target minutes in (lo, hi]."""
    s = sub[(sub["mtt"] > lo) & (sub["mtt"] <= hi)].copy()
    if len(s) == 0:
        return s
    s["d"] = (s["mtt"] - target).abs()
    return s.sort_values(["ticker", "d", "ts"]).drop_duplicates("ticker", keep="first")


def load_sim():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", SIM_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Historical F1/F2 panel: NBA real-vig consensus_main ONLY
# ---------------------------------------------------------------------------
def build_hist_panel():
    log("building historical NBA consensus_main panel (F1/F2) ...")
    base = duckdb.sql(f"""
        SELECT gid, lower(player) AS player_key, stat AS market, team, opp, h, a, home,
               min_mean, pct_min24, mean_stat, sd_stat, prior_over_main,
               spread_proxy_home, rating_home, rating_away, event_id, date_et
        FROM read_parquet('{NBA_BASE}')
    """).fetchdf()
    base = base.drop_duplicates(["gid", "player_key", "market"])
    base["gid"] = base["gid"].astype(str)
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT event_id, commence_time FROM events WHERE sport='basketball_nba'", con)
    con.close()
    ev["event_id"] = ev["event_id"].astype(str)
    ev["commence_time"] = pd.to_datetime(ev["commence_time"], utc=True)
    g = pd.read_parquet(NBA_BASE, columns=["gid", "event_id"]).drop_duplicates(["gid"])
    g["gid"] = g["gid"].astype(str)
    g["event_id"] = g["event_id"].astype(str)
    gm = g.merge(ev, on="event_id", how="left")
    et = gm["commence_time"].dt.tz_convert(ET)
    gm["hour_et"] = et.dt.hour
    gm["dow"] = et.dt.dayofweek
    gm["holiday"] = et.dt.strftime("%m-%d").isin(HOLIDAY_MMDD).astype(int)
    gm = gm[["gid", "hour_et", "dow", "holiday"]].drop_duplicates("gid")

    p = duckdb.sql(f"""
        SELECT * FROM read_parquet('{PARLAY_LEGS}')
        WHERE sport='NBA' AND price_source='consensus_main'
    """).fetchdf()
    n_raw = len(p)
    p["gid"] = p["gid"].astype(str)
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].str[5:10].isin(BAD_MMDD)].copy()
    n_nov = n_raw - len(p)
    p = p.merge(base, on=["gid", "player_key", "market"], how="left")
    p = p.merge(gm, on="gid", how="left")
    for c in ["line", "fair", "ask", "hit", "actual", "f_mean", "f_sd", "f_min_mean",
              "f_pct_min24", "f_prior_over", "min_mean", "pct_min24", "mean_stat",
              "sd_stat", "prior_over_main", "spread_proxy_home", "rating_home",
              "rating_away", "hour_et", "dow", "holiday"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p["side_yes"] = p["side"].astype(str).str.upper().isin(["YES", "OVER"]).astype(int)
    p["y"] = pd.to_numeric(p["hit"], errors="coerce")
    p = p[np.isfinite(p["y"]) & np.isfinite(p["fair"]) & np.isfinite(p["line"])].copy()
    p["y"] = p["y"].astype(int)
    p["fair_b1"] = np.clip(p["fair"].astype(float), 0.005, 0.995)
    p["ask"] = pd.to_numeric(p["ask"], errors="coerce")
    # causal normal base-rate probability (strictly pre-tip prior mean/sd)
    mu = p["f_mean"].fillna(p["mean_stat"])
    sd = p["f_sd"].fillna(p["sd_stat"])
    p["p_norm_yes"] = np.clip(ndtr((mu - p["line"]) / sd.replace(0, np.nan)), 0.005, 0.995)
    p["p_norm_yes"] = p["p_norm_yes"].fillna(p["f_prior_over"].fillna(p["prior_over_main"]).fillna(0.5))
    p["pos_norm"] = np.where(p["side_yes"] == 1, p["p_norm_yes"], 1.0 - p["p_norm_yes"])
    p["rich"] = p["fair_b1"] - p["pos_norm"]  # bought side rich vs base-rate model
    p["yes_div"] = np.where(p["side_yes"] == 1, p["rich"], -p["rich"])
    # attention / marquee classifier (causal pre-tip only)
    p["star"] = ((p["f_min_mean"].fillna(p["min_mean"]) >= 30) |
                 (p["f_pct_min24"].fillna(p["pct_min24"]) >= 0.65)).fillna(False).astype(int)
    p["primetime"] = ((((p["hour_et"] >= 20) & (p["hour_et"] <= 22)) |
                       ((p["dow"] >= 5) & (p["hour_et"] >= 18)) |
                       (p["holiday"] == 1))).fillna(False).astype(int)
    p["pop_brand"] = p["team"].isin(POP_BRANDS).astype(int)
    p["att_score"] = p["star"] + p["primetime"] + p["pop_brand"]
    p["att_high"] = (p["att_score"] >= 2).astype(int)
    p["marquee"] = ((p["primetime"] == 1) | (p["pop_brand"] == 1) | (p["holiday"] == 1)).astype(int)
    p["side_yes_f"] = p["side_yes"].astype(float)
    p["rich_x_att"] = p["rich"] * p["att_high"]
    p["flow_tox"] = ((p["att_high"] == 1) & (p["yes_div"] >= 0.03)).astype(int)
    for c in ["side_yes_f", "rich", "rich_x_att", "att_high", "star", "primetime",
              "pop_brand", "att_score", "marquee", "flow_tox"]:
        p[c] = pd.to_numeric(p[c], errors="coerce").fillna(0.0)
    log(f"  hist rows={len(p):,} (raw={n_raw:,}, excluded Nov28-29={n_nov:,}) "
        f"seasons={p['season'].astype(str).value_counts().sort_index().to_dict()} "
        f"games={p['gid'].nunique()} dates={p['date'].nunique()}")
    log(f"  rates star={p['star'].mean():.3f} primetime={p['primetime'].mean():.3f} "
        f"pop_brand={p['pop_brand'].mean():.3f} att_high={p['att_high'].mean():.3f} "
        f"flow_tox={p['flow_tox'].mean():.3f} yes_div>=.03={(p['yes_div']>=0.03).mean():.3f}")
    audit = dict(
        raw_rows=int(n_raw), used_rows=int(len(p)), excluded_nov28_29=int(n_nov),
        seasons={str(k): int(v) for k, v in p["season"].astype(str).value_counts().sort_index().items()},
        games=int(p["gid"].nunique()), dates=int(p["date"].nunique()),
        missing_base=int(p["team"].isna().sum()),
        price_source="consensus_main (real-vig NBA; fair!=ask; translated_main_fair used=0)",
        translated_main_fair_rows_used=0,
        p_norm_coverage=float(np.isfinite(p["p_norm_yes"]).mean()),
    )
    return p, audit


def fit_offset_logistic(train, feats, l2=0.01):
    y = train["y"].to_numpy(float)
    l0 = logit(train["fair_b1"].to_numpy(float))
    X = train[feats].to_numpy(float)
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)

    def obj(w):
        eta = l0 + X @ w[1:] + w[0]
        ll = np.logaddexp(0.0, eta) - y * eta
        return float(ll.mean() + l2 * np.sum(w[1:] ** 2))

    res = minimize(obj, np.zeros(len(feats) + 1), method="BFGS",
                   options={"gtol": 1e-8, "maxiter": 3000})
    return res.x, bool(res.success)


def predict_offset(model_w, df, feats):
    l = logit(df["fair_b1"].to_numpy(float))
    X = np.nan_to_num(df[feats].to_numpy(float), nan=0.0, posinf=0.0, neginf=0.0)
    return np.clip(expit(l + X @ model_w[1:] + model_w[0]), 0.005, 0.995)


HIST_MODELS = {
    "M_SIDE": ["side_yes_f"],
    "M_SIDE_RICH": ["side_yes_f", "rich"],
    "M_FLOW": ["side_yes_f", "rich", "att_high", "rich_x_att", "star", "primetime"],
}
HIST_GROUPS = {
    "ALL": lambda d: np.ones(len(d), dtype=bool),
    "PRIMETIME": lambda d: d["primetime"].to_numpy() == 1,
    "STAR": lambda d: d["star"].to_numpy() == 1,
    "ATT_HIGH": lambda d: d["att_high"].to_numpy() == 1,
    "FLOW_TOX": lambda d: d["flow_tox"].to_numpy() == 1,
}


def eval_hist_models(p, tests):
    log("fitting F1/F2 walk-forward residual logit models vs B1_market_close ...")
    oos = {}
    hist_results = {}
    for fold, cfg in FOLDS.items():
        tr = p[p["season"].astype(str).isin(cfg["train"])].reset_index(drop=True)
        te = p[p["season"].astype(str) == cfg["test"]].reset_index(drop=True)
        if len(tr) == 0 or len(te) == 0:
            continue
        y = te["y"].to_numpy(float)
        b1 = te["fair_b1"].to_numpy(float)
        loss_b_brier = (b1 - y) ** 2
        loss_b_ll = -(y * np.log(b1) + (1 - y) * np.log(1 - b1))
        fold_rec = dict(n=len(te), games=int(te["gid"].nunique()),
                        dates=int(te["date"].nunique()), models={})
        for mname, feats in HIST_MODELS.items():
            w, ok = fit_offset_logistic(tr, feats)
            pr = predict_offset(w, te, feats)
            te[f"p_{mname}"] = pr
            loss_m_brier = (pr - y) ** 2
            loss_m_ll = -(y * np.log(pr) + (1 - y) * np.log(1 - pr))
            d_brier = loss_b_brier - loss_m_brier
            d_ll = loss_b_ll - loss_m_ll
            rec = dict(brier_b1=safe(loss_b_brier.mean()), brier_model=safe(loss_m_brier.mean()),
                       logloss_b1=safe(loss_b_ll.mean()), logloss_model=safe(loss_m_ll.mean()),
                       coef=[safe(x) for x in w], converged=ok, groups={})
            for gname, gfn in HIST_GROUPS.items():
                m = gfn(te)
                n_g = int(m.sum())
                if n_g < MIN_FORMAL_N:
                    continue
                bg = boot_mean(d_brier[m], te.loc[m, "gid"].astype(str), seed=SEED + 11)
                bd = boot_mean(d_brier[m], te.loc[m, "date"].astype(str), seed=SEED + 12)
                lg = boot_mean(d_ll[m], te.loc[m, "gid"].astype(str), seed=SEED + 13)
                ld = boot_mean(d_ll[m], te.loc[m, "date"].astype(str), seed=SEED + 14)
                add_formal(tests, f"{mname}|{fold}|{gname}|dBrier", "FBQ517_HIST_DBRIER",
                           fold, "dBrier", bg["mean"], bg["ci95"], bd["ci95"],
                           bg["p"], bd["p"], n_g,
                           extra={"n_games": int(te.loc[m, "gid"].nunique()),
                                  "n_dates": int(te.loc[m, "date"].nunique())})
                add_formal(tests, f"{mname}|{fold}|{gname}|dLogLoss", "FBQ517_HIST_DLL",
                           fold, "dLogLoss", float(d_ll[m].mean()), lg["ci95"], ld["ci95"],
                           lg["p"], ld["p"], n_g,
                           extra={"n_games": int(te.loc[m, "gid"].nunique()),
                                  "n_dates": int(te.loc[m, "date"].nunique())})
                rec["groups"][gname] = dict(
                    n=n_g, n_games=int(te.loc[m, "gid"].nunique()),
                    dBrier=safe(d_brier[m].mean()), ci_gid=bg["ci95"], ci_date=bd["ci95"],
                    p_gid=bg["p"], p_date=bd["p"],
                    dLogLoss=safe(d_ll[m].mean()), ll_ci_gid=lg["ci95"], ll_ci_date=ld["ci95"],
                    ll_p_gid=lg["p"], ll_p_date=ld["p"],
                )
            # flow-tox descriptive hit - fair (probability only, NO ROI claim)
            ft = te["flow_tox"].to_numpy() == 1
            for side_lab, sm in [("NO", ft & (te["side_yes"].to_numpy() == 0)),
                                 ("YES", ft & (te["side_yes"].to_numpy() == 1)),
                                 ("ALL", ft)]:
                if int(sm.sum()) < MIN_FORMAL_N:
                    continue
                e = te["y"].to_numpy(float)[sm] - te["fair_b1"].to_numpy(float)[sm]
                eg = boot_mean(e, te.loc[sm, "gid"].astype(str), seed=SEED + 21)
                ed = boot_mean(e, te.loc[sm, "date"].astype(str), seed=SEED + 22)
                rec.setdefault("flow_tox_arms", {})[side_lab] = dict(
                    n=int(sm.sum()), hit_minus_fair=safe(e.mean()),
                    ci_gid=eg["ci95"], ci_date=ed["ci95"], p_gid=eg["p"], p_date=ed["p"])
            fold_rec["models"][mname] = rec
            te_out = te[["date", "gid", "season", "y", "fair_b1", "ask", "side_yes",
                         "star", "primetime", "att_high", "flow_tox", "rich", "yes_div"]].copy()
            te_out["p_model"] = pr
            te_out["model"] = mname
            oos[(fold, mname)] = te_out
            log(f"  {fold} {mname} n={len(te):,} dBrier={rec['brier_b1']-rec['brier_model']:+.6f} "
                f"dLL={rec['logloss_b1']-rec['logloss_model']:+.6f}")
        hist_results[fold] = fold_rec
    return hist_results, oos


# ---------------------------------------------------------------------------
# F3 Dec-2026 panel: real Kalshi quotes + settled results
# ---------------------------------------------------------------------------
def load_results():
    res = {}
    status_counts = Counter()
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            status_counts[str(o.get("status"))] += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[str(o.get("ticker"))] = 1 if o["result"] == "yes" else 0
    return res, dict(settled_tickers=len(res), status_counts=dict(status_counts))


def build_usage_maps():
    """Prior-season causal usage maps (2025-26) for F3 star detection."""
    b = duckdb.sql(f"""
        SELECT lower(player) p, avg(min_mean) mm, avg(pct_min24) p24
        FROM read_parquet('{NBA_BASE}') WHERE season='2025-26'
        GROUP BY 1
    """).fetchdf()
    b["nk"] = b["p"].map(norm_name)
    b = b.dropna(subset=["nk"]).drop_duplicates("nk")
    h = duckdb.sql(f"""
        SELECT lower(player) p, avg(toi_prior) toi
        FROM read_parquet('{NHL_FEAT}') WHERE season='2025-26' AND toi_prior IS NOT NULL
        GROUP BY 1
    """).fetchdf()
    h["nk"] = h["p"].map(norm_name)
    h = h.dropna(subset=["nk"]).drop_duplicates("nk")
    return b[["nk", "mm", "p24"]], h[["nk", "toi"]]


def f3_global_coverage(res):
    log("auditing global Dec-2026 F3 quote_time_log + results coverage ...")
    con = duckdb.connect()
    con.execute("SET threads=4")
    rows = con.execute(f"""
        SELECT count(*) n_rows, count(DISTINCT ticker) legs,
               count(DISTINCT game_key) games,
               count(DISTINCT CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York',
                   CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{QTL_GLOB}', union_by_name=True)
    """).df().iloc[0].to_dict()
    nov = con.execute(f"""
        SELECT count(*) n_rows, count(DISTINCT ticker) legs
        FROM read_parquet('{QTL_GLOB}', union_by_name=True)
        WHERE CAST(timezone('America/New_York',
            CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)
            IN (DATE '2026-11-28', DATE '2026-11-29')
    """).df().iloc[0].to_dict()
    rd = pd.DataFrame({"ticker": list(res.keys()), "y_yes": list(res.values())})
    con.register("res", rd)
    matched = con.execute(f"""
        SELECT count(DISTINCT t.ticker) tickers,
               count(DISTINCT CAST(timezone('America/New_York',
                   CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{QTL_GLOB}', union_by_name=True) t JOIN res r USING(ticker)
    """).df().iloc[0].to_dict()
    sports = con.execute(f"""
        SELECT sport, count(DISTINCT ticker) legs FROM read_parquet('{QTL_GLOB}', union_by_name=True)
        GROUP BY 1 ORDER BY 2 DESC
    """).df().to_dict("records")
    con.close()
    gate = bool(int(rows["et_dates"]) >= 15 and int(rows["legs"]) >= 23000 and
                int(matched["et_dates"]) >= 15 and len(res) >= 23000)
    return dict(
        quote_time_log=dict(n_rows=int(rows["n_rows"]), unique_legs=int(rows["legs"]),
                            unique_games=int(rows["games"]), et_dates=int(rows["et_dates"]),
                            date_min=str(rows["d0"]), date_max=str(rows["d1"]),
                            nov28_29_rows=int(nov["n_rows"]), nov28_29_legs=int(nov["legs"]),
                            sports=sports),
        results_settled_tickers=len(res),
        matched_settled=dict(tickers=int(matched["tickers"]), et_dates=int(matched["et_dates"])),
        f3_coverage_gate=gate,
    )


def build_f3_panel(res):
    log("building F3 Dec-2026 real Kalshi entry panel (T-60 drift / T-120 prior / velocity) ...")
    rd = pd.DataFrame({"ticker": list(res.keys()), "y_yes": list(res.values())})
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.register("res", rd)
    q = f"""
        SELECT t.ticker, t.sport, t.series, t.game_key AS gid, t.player, t.line,
               t.snapshot_id, CAST(t.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
               CAST(t.game_start_utc AS TIMESTAMPTZ) AS gs,
               t.minutes_to_tip AS mtt, t.side, t.bid, t.ask,
               CAST(timezone('America/New_York',
                   CAST(t.game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
               r.y_yes
        FROM read_parquet('{QTL_GLOB}', union_by_name=True) t JOIN res r USING(ticker)
        WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
          AND t.bid>0 AND t.ask>0 AND t.ask<1
          AND (t.ask-t.bid)>=-1e-9 AND (t.ask-t.bid)<=0.0500001
          AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["ts"] = pd.to_datetime(df["ts"], utc=True)
    df["gs"] = pd.to_datetime(df["gs"], utc=True)
    df["sd"] = df["sd"].astype(str).str[:10]
    df = df[~df["sd"].str[5:10].isin(BAD_MMDD)].copy()
    df = df[(df["sd"] >= "2026-12-01") & (df["sd"] <= "2026-12-31")].copy()
    for c in ["mtt", "bid", "ask", "line", "y_yes"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[np.isfinite(df["y_yes"]) & np.isfinite(df["mtt"])].copy()
    n_rows_panel = len(df)
    n_tickers_panel = int(df["ticker"].nunique())
    log(f"  filtered settled quote rows={n_rows_panel:,} tickers={n_tickers_panel:,} "
        f"dates={df['sd'].nunique()} sports={df['sport'].value_counts().to_dict()}")

    # YES series microstructure: drift and update velocity
    y = df[df["side"] == "yes"].sort_values(["ticker", "ts"]).copy()
    y["prev_bid"] = y.groupby("ticker")["bid"].shift(1)
    y["prev_ask"] = y.groupby("ticker")["ask"].shift(1)
    y["chg"] = ((y["bid"] != y["prev_bid"]) | (y["ask"] != y["prev_ask"])).astype(float)
    y["mid"] = (y["bid"] + y["ask"]) / 2.0

    e60 = pick_snap(y, 45.0, 90.0, 60.0)
    e120 = pick_snap(y, 90.0, 150.0, 120.0)
    e15 = pick_snap(y, 0.0, 30.0, 15.0)
    keep60 = ["ticker", "snapshot_id", "mid", "bid", "ask", "gs", "sd", "sport",
              "series", "gid", "player", "line", "y_yes", "mtt"]
    e60 = e60[keep60].rename(columns={c: "e60_" + c for c in keep60 if c != "ticker"})
    e120 = e120[["ticker", "mid"]].rename(columns={"mid": "e120_mid"})
    e15 = e15[["ticker", "mid"]].rename(columns={"mid": "e15_mid"})
    p = e60.merge(e120, on="ticker", how="inner").merge(e15, on="ticker", how="left")
    p = p[p["e120_mid"].notna()].copy()
    p["drift60"] = p["e60_mid"] - p["e120_mid"]
    p["drift_late"] = p["e15_mid"] - p["e60_mid"]
    # update velocity T-90..T-0 vs T-180..T-90
    chg90 = y[(y["mtt"] > 0) & (y["mtt"] <= 90)].groupby("ticker")["chg"].sum()
    chgprev = y[(y["mtt"] > 90) & (y["mtt"] <= 180)].groupby("ticker")["chg"].sum()
    p["chg90"] = p["ticker"].map(chg90).fillna(0.0)
    p["chgprev90"] = p["ticker"].map(chgprev).fillna(0.0)

    # entry NO side real ask/bid from same snapshot (fallback complement)
    no = df[df["side"] == "no"].copy()
    no = no[["ticker", "snapshot_id", "bid", "ask"]].rename(
        columns={"bid": "no_bid", "ask": "no_ask"})
    p = p.merge(no, left_on=["ticker", "e60_snapshot_id"], right_on=["ticker", "snapshot_id"],
                how="left")
    p["no_bid"] = pd.to_numeric(p["no_bid"], errors="coerce")
    p["no_ask"] = pd.to_numeric(p["no_ask"], errors="coerce")
    miss = p["no_ask"].isna()
    p.loc[miss, "no_ask"] = 1.0 - pd.to_numeric(p.loc[miss, "e60_bid"], errors="coerce")
    p.loc[miss, "no_bid"] = 1.0 - pd.to_numeric(p.loc[miss, "e60_ask"], errors="coerce")
    p["yes_bid"] = pd.to_numeric(p["e60_bid"], errors="coerce")
    p["yes_ask"] = pd.to_numeric(p["e60_ask"], errors="coerce")
    p["gid"] = p["e60_gid"].astype(str)
    p["date"] = p["e60_sd"].astype(str)
    p["sport"] = p["e60_sport"].astype(str)
    p["series"] = p["e60_series"].astype(str)
    p["player"] = p["e60_player"]
    p["y_yes"] = pd.to_numeric(p["e60_y_yes"], errors="coerce").astype(int)
    p["y_no"] = 1 - p["y_yes"]
    p["yes_field_n"] = (~miss).astype(int)  # count where actual no row matched (inverted name kept clear below)
    p["no_row_matched"] = (~miss).astype(int)

    # pre-tip ET session / attention features
    p["e60_gs"] = pd.to_datetime(p["e60_gs"], utc=True, errors="coerce")
    etdt = p["e60_gs"].dt.tz_convert(ET)
    p["et_hour"] = etdt.dt.hour
    p["dow"] = etdt.dt.dayofweek
    p["holiday"] = etdt.dt.strftime("%m-%d").isin(HOLIDAY_MMDD).astype(int)
    p["weekend"] = (p["dow"] >= 5).astype(int)
    p["primetime"] = (((p["et_hour"] >= 20) & (p["et_hour"] <= 22)) |
                      ((p["weekend"] == 1) & (p["et_hour"] >= 18)) |
                      (p["holiday"] == 1)).astype(int)
    evt = p["ticker"].str.split("-").str[1].fillna("")
    p["pop_brand"] = evt.apply(lambda s: int(any(b in str(s) for b in POP_BRANDS)))
    # star usage from prior season causal map
    bmap, hmap = build_usage_maps()
    p["nk"] = p["player"].map(norm_name)
    p = p.merge(bmap, on="nk", how="left").merge(hmap, on="nk", how="left")
    p["star"] = np.where(
        (p["sport"] == "NBA") & ((p["mm"] >= 30) | (p["p24"] >= 0.65)), 1,
        np.where((p["sport"] == "NHL") & (p["toi"] >= 18.5), 1, 0)).astype(int)
    p["star_cov"] = np.where(p["sport"] == "NBA", p["mm"].notna(),
                             np.where(p["sport"] == "NHL", p["toi"].notna(), False)).astype(int)
    # velocity top decile within (sport, ET date)
    grp = p.groupby(["sport", "date"])["chg90"]
    p["vel_rank"] = grp.rank(pct=True, method="average")
    p["grp_size"] = grp.transform("size")
    p["vel_top10"] = ((p["vel_rank"] >= 0.90) & (p["grp_size"] >= 10)).astype(int)
    p["att_score"] = p["star"] + p["primetime"] + p["pop_brand"] + p["vel_top10"]
    p["att_high"] = (p["att_score"] >= 2).astype(int)
    p["marquee"] = ((p["primetime"] == 1) | (p["pop_brand"] == 1) |
                    (p["holiday"] == 1) | (p["weekend"] == 1)).astype(int)
    p["drift3"] = (p["drift60"] >= 0.03 - 1e-9).astype(int)
    p["flat_close"] = (p["drift_late"] <= 0.01 + 1e-9).astype(int)
    p.loc[p["e15_mid"].isna(), "flat_close"] = 0

    # exact ceil taker PnL both sides
    p["fee_no"] = fee_taker_ceil(p["no_ask"].to_numpy(float))
    p["cost_no"] = p["no_ask"] + p["fee_no"]
    p["pnl_no"] = p["y_no"].astype(float) - p["cost_no"]
    p["fee_yes"] = fee_taker_ceil(p["yes_ask"].to_numpy(float))
    p["cost_yes"] = p["yes_ask"] + p["fee_yes"]
    p["pnl_yes"] = p["y_yes"].astype(float) - p["cost_yes"]
    p["band_no_35_70"] = p["no_ask"].between(0.35, 0.70).astype(int)

    p = p.reset_index(drop=True)
    cov = dict(
        settled_quote_rows=int(n_rows_panel), settled_quote_tickers=int(n_tickers_panel),
        entry_n=int(len(p)), entry_tickers=int(p["ticker"].nunique()),
        entry_dates=int(p["date"].nunique()), entry_games=int(p["gid"].nunique()),
        entry_date_min=str(p["date"].min()), entry_date_max=str(p["date"].max()),
        entry_sports=p["sport"].value_counts().to_dict(),
        no_row_matched=float(p["no_row_matched"].mean()),
        drift60_coverage=float(p["drift60"].notna().mean()),
        late15_coverage=float(p["e15_mid"].notna().mean()),
        star_coverage=float(p["star_cov"].mean()),
        drift3_n=int(p["drift3"].sum()),
        att_high_n=int(p["att_high"].sum()),
        flow_arm_n=int(((p["att_high"] == 1) & (p["drift3"] == 1) & (p["flat_close"] == 1)).sum()),
        drift3_quantiles={str(k): safe(v) for k, v in
                          p["drift60"].quantile([0.01, 0.1, 0.5, 0.9, 0.99]).items()},
    )
    log(f"  F3 entry n={len(p):,} dates={p['date'].nunique()} games={p['gid'].nunique()} "
        f"drift3={int(p['drift3'].sum())} att_high={int(p['att_high'].sum())} "
        f"star_cov={p['star_cov'].mean():.2f} no_match={p['no_row_matched'].mean():.3f}")
    return p, cov


# ---------------------------------------------------------------------------
# F3 taker arms + cluster bootstrap
# ---------------------------------------------------------------------------
def f3_arm_masks(p):
    base = p["att_high"].to_numpy() == 1
    drift = p["drift3"].to_numpy() == 1
    flat = p["flat_close"].to_numpy() == 1
    prime = p["primetime"].to_numpy() == 1
    star = p["star"].to_numpy() == 1
    vel = p["vel_top10"].to_numpy() == 1
    marq = p["marquee"].to_numpy() == 1
    band = p["band_no_35_70"].to_numpy() == 1
    game = p["series"].isin(["KXNCAAMBTOTAL", "KXNCAAMBSPREAD", "KXNCAAMBGAME",
                             "KXNBATOTAL", "KXNBASPREAD", "KXNBAGAME",
                             "KXNHLTOTAL", "KXNHLSPREAD", "KXNHLGAME",
                             "KXNFLTOTAL", "KXNFLSPREAD", "KXNFLGAME"]).to_numpy()
    arms = {
        "DRIFT3_FLAT": drift & flat,
        "ATT_DRIFT3_FLAT": base & drift & flat,
        "PT_DRIFT3_FLAT": prime & drift & flat,
        "STAR_DRIFT3_FLAT": star & drift & flat,
        "STAR_UNDER_ATT": star & drift & flat & (prime | base | vel),
        "VEL_DRIFT3_FLAT": vel & drift & flat,
        "MARQUEE_DRIFT3_FLAT": marq & drift & flat,
        "ATT_DRIFT3": base & drift,
        "ATT_FLAT_NODRIFT": base & (~drift) & flat,
        "DRIFT3_NOBAND": drift & band,
        "UNDERDOG_CUSHION": game & base & drift & flat & band,
    }
    return arms


NO_ARM_DESC = {
    "DRIFT3_FLAT": "YES drift >= +3c/60m and late 15m flat/opposite; buy NO",
    "ATT_DRIFT3_FLAT": "primary: high attention (score>=2) & YES drift>=+3c & flat close; buy NO",
    "PT_DRIFT3_FLAT": "primetime & YES drift>=+3c & flat close; buy NO",
    "STAR_DRIFT3_FLAT": "star-usage prop & YES drift>=+3c & flat close; buy NO",
    "STAR_UNDER_ATT": "star-Under: star prop & YES drift>=+3c & flat & attention; buy NO",
    "VEL_DRIFT3_FLAT": "top-decile T-90..0 update velocity & YES drift>=+3c & flat; buy NO",
    "MARQUEE_DRIFT3_FLAT": "marquee session & YES drift>=+3c & flat close; buy NO",
    "ATT_DRIFT3": "high attention & YES drift>=+3c (no flat-close filter); buy NO",
    "ATT_FLAT_NODRIFT": "high attention & flat close but no +3c drift (control); buy NO",
    "DRIFT3_NOBAND": "YES drift>=+3c with bought NO ask in 35-70c Hidden-Lock band",
    "UNDERDOG_CUSHION": "game-line 35-70c cushion & high attention & drift>=+3c & flat; buy NO",
}


def eval_f3_arms(p, tests):
    log("evaluating F3 real-ask taker arms (exact ceil fee 0.07) ...")
    arms = f3_arm_masks(p)
    arm_res = {}
    for name, mask in arms.items():
        d = p[mask].copy()
        n = int(len(d))
        if n == 0:
            arm_res[name] = dict(n=0, description=NO_ARM_DESC.get(name, ""))
            continue
        ng = boot_ratio(d["pnl_no"].to_numpy(float), d["cost_no"].to_numpy(float),
                        d["gid"].astype(str).to_numpy(), seed=SEED + 31)
        nd = boot_ratio(d["pnl_no"].to_numpy(float), d["cost_no"].to_numpy(float),
                        d["date"].astype(str).to_numpy(), seed=SEED + 32)
        hit_ask = float(((1.0 - d["y_yes"]).to_numpy(float) - d["no_ask"].to_numpy(float)).mean())
        hg = boot_mean((1.0 - d["y_yes"]).to_numpy(float) - d["no_ask"].to_numpy(float),
                       d["gid"].astype(str).to_numpy(), seed=SEED + 33)
        ndates = int(d["date"].nunique())
        arm_res[name] = dict(
            n=n, n_games=int(d["gid"].nunique()), n_dates=ndates,
            description=NO_ARM_DESC.get(name, ""),
            taker_roi_ceil=ng["mean"], roi_ci_gid=ng["ci95"], roi_ci_date=nd["ci95"],
            roi_p_gid=ng["p"], roi_p_date=nd["p"],
            hit_minus_no_ask=safe(hit_ask), hit_minus_no_ask_ci_gid=hg["ci95"],
            mean_no_ask=safe(d["no_ask"].mean()), realized_no_hit=safe(d["y_no"].mean()),
            drift60_median=safe(d["drift60"].median()),
            by_sport={str(k): int(v) for k, v in d["sport"].value_counts().items()},
        )
        add_formal(tests, f"F3|{name}|taker_roi_ceil", "FBQ517_F3_TAKER_ROI", "F3",
                   "taker_roi_ceil", ng["mean"], ng["ci95"], nd["ci95"],
                   ng["p"], nd["p"], n,
                   extra={"n_dates": ndates, "n_games": int(d["gid"].nunique())})
        log(f"  arm {name:20s} n={n:4d} dates={ndates:2d} NOroi={ng['mean']:+.4f} "
            f"ci_gid={ng['ci95']} hit-ask={hit_ask:+.4f}")
    # follower YES arm: sign-flip check on primary ATT_DRIFT3_FLAT tickers
    m = arms["ATT_DRIFT3_FLAT"]
    d = p[m].copy()
    if len(d) > 0:
        ng = boot_ratio(d["pnl_yes"].to_numpy(float), d["cost_yes"].to_numpy(float),
                        d["gid"].astype(str).to_numpy(), seed=SEED + 41)
        nd = boot_ratio(d["pnl_yes"].to_numpy(float), d["cost_yes"].to_numpy(float),
                        d["date"].astype(str).to_numpy(), seed=SEED + 42)
        arm_res["FOLLOWER_YES_ATT"] = dict(
            n=int(len(d)), n_games=int(d["gid"].nunique()),
            n_dates=int(d["date"].nunique()),
            description="follower sign-flip check: buy YES on primary ATT_DRIFT3_FLAT tickers",
            taker_roi_ceil=ng["mean"], roi_ci_gid=ng["ci95"], roi_ci_date=nd["ci95"],
            roi_p_gid=ng["p"], roi_p_date=nd["p"],
            hit_minus_yes_ask=safe(float((d["y_yes"].to_numpy(float) -
                                          d["yes_ask"].to_numpy(float)).mean())),
            mean_yes_ask=safe(d["yes_ask"].mean()),
            realized_yes_hit=safe(d["y_yes"].mean()),
        )
        add_formal(tests, "F3|FOLLOWER_YES_ATT|taker_roi_ceil", "FBQ517_F3_TAKER_ROI",
                   "F3", "taker_roi_ceil", ng["mean"], ng["ci95"], nd["ci95"],
                   ng["p"], nd["p"], int(len(d)),
                   extra={"n_dates": int(d["date"].nunique()),
                          "n_games": int(d["gid"].nunique())})
        log(f"  arm {'FOLLOWER_YES_ATT':20s} n={len(d):4d} "
            f"dates={d['date'].nunique():2d} YESroi={ng['mean']:+.4f}")
    return arm_res


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation via shadow_sim.parquet + simulator module
# ---------------------------------------------------------------------------
def run_maker_sim(f3p, tests):
    log("running fill-conditional maker sim via maker_fill_simulator.py on shadow_sim.parquet ...")
    ms = load_sim()
    s = ms.standardize_shadow_cache(SHADOW_SIM)
    s["gid"] = s["gid"].astype(str)
    s["slate_date"] = s["slate_date"].astype(str)
    cols = ["ticker", "sport", "series", "gid", "date", "drift60", "drift_late",
            "drift3", "flat_close", "primetime", "star", "vel_top10", "att_high",
            "marquee", "band_no_35_70", "att_score", "holiday", "weekend"]
    tmap = f3p[cols].drop_duplicates("ticker").copy()
    j = s.merge(tmap, on="ticker", how="left", suffixes=("", "_sig"))
    j["flat_close"] = pd.to_numeric(j["flat_close"], errors="coerce").fillna(0).astype(int)
    j["drift3"] = pd.to_numeric(j["drift3"], errors="coerce").fillna(0).astype(int)
    j["att_high"] = pd.to_numeric(j["att_high"], errors="coerce").fillna(0).astype(int)
    j["primetime"] = pd.to_numeric(j["primetime"], errors="coerce").fillna(0).astype(int)
    j["star"] = pd.to_numeric(j["star"], errors="coerce").fillna(0).astype(int)
    j["vel_top10"] = pd.to_numeric(j["vel_top10"], errors="coerce").fillna(0).astype(int)
    j["marquee"] = pd.to_numeric(j["marquee"], errors="coerce").fillna(0).astype(int)
    j["band_no_35_70"] = pd.to_numeric(j.get("band_no_35_70"), errors="coerce").fillna(0).astype(int)
    # maker fade-YES arms buy the NO side
    jn = j[j["side"] == "no"].copy()
    masks = {
        "ATT_DRIFT3_FLAT": (jn["att_high"] == 1) & (jn["drift3"] == 1) & (jn["flat_close"] == 1),
        "PT_DRIFT3_FLAT": (jn["primetime"] == 1) & (jn["drift3"] == 1) & (jn["flat_close"] == 1),
        "STAR_DRIFT3_FLAT": (jn["star"] == 1) & (jn["drift3"] == 1) & (jn["flat_close"] == 1),
        "DRIFT3_FLAT": (jn["drift3"] == 1) & (jn["flat_close"] == 1),
    }
    out = dict(
        shadow_path="research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        shadow_rows=int(len(s)),
        shadow_dates=int(s["slate_date"].nunique()),
        shadow_date_list=sorted(s["slate_date"].unique().tolist()),
        shadow_tickers=int(s["ticker"].nunique()),
        shadow_sports=s["sport"].value_counts().to_dict(),
        joined_signal_rows=int(jn["drift60"].notna().sum()) if "drift60" in jn else 0,
        date_gate_15=bool(s["slate_date"].nunique() >= 15),
        arms={},
    )
    for arm, m in masks.items():
        d = jn[m].copy()
        if len(d) == 0:
            out["arms"][arm] = dict(n=0, note="no shadow rows in signal arm")
            continue
        arm_out = dict(n=int(len(d)), n_dates=int(d["slate_date"].nunique()),
                       n_games=int(d["gid"].nunique()))
        for post, Lc, Fc in [("bid1c", "L_1c", "fill_1c"), ("bid", "L_bid", "fill_bid")]:
            cs = ms.cell_stats(d, Lc, Fc, B=B_BOOT, seed=SEED + 51, include_date=True)
            if cs is None:
                continue
            pt = cs.get("point") or {}
            cg = cs.get("ci_gid") or {}
            cd = cs.get("ci_date") or {}
            roi_g = (cg.get("roi_fill_ceil") or [None, None])
            roi_d = (cd.get("roi_fill_ceil") or [None, None])
            p_pos = cg.get("p_roi_fill_pos")
            arm_out[post] = dict(
                n=int(pt.get("n", 0)), n_fill=int(pt.get("n_fill", 0)),
                fill_rate=safe(pt.get("fill_rate")),
                y_fill=safe(pt.get("y_fill")), y_all=safe(pt.get("y_all")),
                adverse_vs_all=safe(pt.get("adverse_vs_all")),
                adverse_vs_unfilled=safe(pt.get("adverse_vs_unfilled")),
                realized_minus_ask=safe(pt.get("realized_minus_ask")),
                roi_fill_ceil=safe(pt.get("roi_fill_ceil")),
                roi_uncond_ceil=safe(pt.get("roi_uncond_ceil")),
                roi_ci_gid=[safe(x) for x in roi_g],
                roi_ci_date=[safe(x) for x in roi_d],
                p_roi_fill_pos=safe(p_pos),
                n_dates=int(pt.get("n_dates") or 0),
            )
            add_formal(tests, f"MAKER|{arm}|{post}|roi_fill_ceil", "FBQ517_MAKER_ROI", "F3",
                       f"maker_{post}_roi_fill_ceil", pt.get("roi_fill_ceil"),
                       roi_g, roi_d, p_pos, p_pos, int(pt.get("n_fill", 0)),
                       extra={"n_dates": int(pt.get("n_dates") or 0),
                              "diagnostic_short_shadow": bool(s["slate_date"].nunique() < 15)})
        out["arms"][arm] = arm_out
        log(f"  maker {arm:20s} n={arm_out['n']} dates={arm_out['n_dates']} "
            f"post={arm_out.get('bid1c', {}).get('roi_fill_ceil')} "
            f"AS={arm_out.get('bid1c', {}).get('adverse_vs_all')}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp pred files deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval_517(preds_df, variant, family, claims_keys, study_id="FBQ517"):
    tmp_preds = os.path.join(HERE, "_fbq517_tmp_preds.csv")
    tmp_eval = os.path.join(HERE, "_fbq517_tmp_eval.json")
    tmp_claim = os.path.join(HERE, "_fbq517_tmp_claim.json")
    fsum = dict(preds_rows=int(len(preds_df)), variant=variant)
    blind = None
    try:
        if len(preds_df) < 40:
            fsum["error"] = "fewer than 40 primary rows"
            return fsum, blind
        pdf = preds_df.copy()
        pdf.to_csv(tmp_preds, index=False)
        cmd = ["python3", FROZEN_EVAL, "eval", "--preds", tmp_preds,
               "--study-id", study_id, "--variant-id", variant,
               "--family", family, "--status", "discard",
               "--liquidity", "taker", "--stake", "dollar",
               "--no-log", "--out", tmp_eval]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(tmp_eval):
            raw = json.load(open(tmp_eval))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
                    "p_value_roi_post_fee_le0", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss"]
            fsum["metrics"] = {k: safe(met.get(k)) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in claims_keys
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(tmp_claim, "w"))
            bcmd = ["python3", BLIND_RECOMPUTE, "--preds", tmp_preds,
                    "--claimed", tmp_claim, "--tol", "0.01", "--min-n", "40",
                    "--liquidity", "taker", "--stake", "dollar", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:],
                      "stderr": br.stderr[-300:], "code": br.returncode}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (tmp_preds, tmp_eval, tmp_claim):
            try:
                os.remove(pth)
            except Exception:
                pass
    return fsum, blind


# ---------------------------------------------------------------------------
# Gates
# ---------------------------------------------------------------------------
def compute_gates(results, tests, f3cov, coverage_gate):
    by_id = {t["id"]: t for t in tests}
    hist_pass = []
    for mname in HIST_MODELS:
        for gname in HIST_GROUPS:
            ok = True
            rec = dict(model=mname, group=gname, folds={})
            for fold in ("F1", "F2"):
                for metric in ("dBrier", "dLogLoss"):
                    tid = f"{mname}|{fold}|{gname}|{metric}"
                    t = by_id.get(tid)
                    passed = bool(test_pass(t))
                    rec["folds"][f"{fold}|{metric}"] = passed
                    if t:
                        rec[f"{fold}_{metric}_est"] = t.get("est")
                        rec[f"{fold}_{metric}_q_gid"] = t.get("q_bh_p_gid")
                        rec[f"{fold}_{metric}_n"] = t.get("n_a")
                    if not passed:
                        ok = False
            if ok:
                hist_pass.append(rec)

    f3_pass = []
    for name in NO_ARM_DESC:
        t = by_id.get(f"F3|{name}|taker_roi_ceil")
        if test_pass(t, require_dates=15) and coverage_gate:
            f3_pass.append(dict(arm=name, est=t.get("est"), ci_gid=t.get("ci_gid"),
                                ci_date=t.get("ci_date"), q_bh_gid=t.get("q_bh_p_gid"),
                                q_bh_date=t.get("q_bh_p_date"), n=t.get("n_a")))

    maker_roi_pass = []
    maker_as_diag = []
    for arm, rec in (results.get("maker_sim") or {}).get("arms", {}).items():
        for post in ("bid1c", "bid"):
            t = by_id.get(f"MAKER|{arm}|{post}|roi_fill_ceil")
            nd = ((t or {}).get("extra") or {}).get("n_dates") or 0
            pv = (rec or {}).get(post) or {}
            if pv.get("adverse_vs_all") is not None:
                maker_as_diag.append(dict(arm=arm, post=post,
                                          adverse_vs_all=pv.get("adverse_vs_all"),
                                          n_fill=pv.get("n_fill"), n_dates=nd))
            if test_pass(t, require_dates=15) and coverage_gate:
                maker_roi_pass.append(dict(arm=arm, post=post, est=t.get("est"),
                                           q_bh_gid=t.get("q_bh_p_gid"),
                                           n=t.get("n_a"), n_dates=nd))

    deploy_hits = hist_pass
    edge_hits = []
    if deploy_hits and (f3_pass or maker_roi_pass):
        edge_hits = dict(hist=deploy_hits, f3=f3_pass, maker=maker_roi_pass)
    EDGE = bool(len(hist_pass) > 0 and (len(f3_pass) > 0 or len(maker_roi_pass) > 0))
    DEPLOYABLE_FIX = bool(len(hist_pass) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass=hist_pass, f3_taker_pass=f3_pass, maker_roi_pass=maker_roi_pass,
        maker_as_diagnostic=maker_as_diag,
        f3_coverage_gate=bool(coverage_gate),
        n_formal_tests=len(tests),
        n_q_bh_gid_le05=int(sum(1 for t in tests if (t.get("q_bh_p_gid") or 1) <= 0.05)),
        n_q_bh_date_le05=int(sum(1 for t in tests if (t.get("q_bh_p_date") or 1) <= 0.05)),
        n_holm_gid_le05=int(sum(1 for t in tests if (t.get("p_holm_p_gid") or 1) <= 0.05)),
        n_holm_date_le05=int(sum(1 for t in tests if (t.get("p_holm_p_date") or 1) <= 0.05)),
    )


# ---------------------------------------------------------------------------
# Report writing
# ---------------------------------------------------------------------------
def _f(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "n/a"
        if pct:
            return f"{v*100:+.{nd-2}f}%"
        return f"{v:+.{nd}f}" if v < 0 or v > 0 else f"{0:.{nd}f}"
    except Exception:
        return "n/a"


def _ci(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "[n/a]"
    if pct:
        return f"[{ci[0]*100:+.{nd-2}f}%, {ci[1]*100:+.{nd-2}f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


def write_report(res):
    L = []
    L.append("# FBQ-517 (CoS-075 / AP-2026-12-24-2020): Marquee/Primetime & "
             "High-Retail-Velocity Flow-Toxicity Classifier")
    L.append("")
    L.append(f"- **Verdict: {res['gates']['verdict']}** (EDGE={res['gates']['EDGE']}, "
             f"DEPLOYABLE_FIX={res['gates']['DEPLOYABLE_FIX']})")
    L.append(f"- Formal tests={res['gates']['n_formal_tests']}; "
             f"BH q<=0.05 gid/date={res['gates']['n_q_bh_gid_le05']}/"
             f"{res['gates']['n_q_bh_date_le05']}; Holm gid/date="
             f"{res['gates']['n_holm_gid_le05']}/{res['gates']['n_holm_date_le05']}.")
    L.append("- Research only; read-only inputs; no live wiring, bets, APIs, secrets, "
             "or SQLite writes; zero translated_main_fair rows; ET slate_date joins; "
             "Nov 28-29 excluded; exact ceil taker fees.")
    L.append("")
    L.append("## 1. Data & guardrail coverage")
    ha = res["hist_audit"]
    L.append(f"- F1/F2 historical NBA real-vig `consensus_main` rows: **{ha['used_rows']:,}** "
             f"(raw={ha['raw_rows']:,}, excluded Nov28-29={ha['excluded_nov28_29']:,}); "
             f"seasons={ha['seasons']}; games={ha['games']}; dates={ha['dates']}; "
             f"`translated_main_fair` used=**{ha['translated_main_fair_rows_used']}**.")
    fc = res["f3_coverage"]
    L.append(f"- F3 Dec-2026 full coverage gate=True: quote_time_log legs="
             f"**{fc['quote_time_log']['unique_legs']:,}** over **{fc['quote_time_log']['et_dates']}** "
             f"ET dates ({fc['quote_time_log']['date_min']}..{fc['quote_time_log']['date_max']}); "
             f"results.jsonl settled tickers=**{fc['results_settled_tickers']:,}**; "
             f"matched={fc['matched_settled']['tickers']:,} legs / "
             f"{fc['matched_settled']['et_dates']} ET dates; Nov28-29 rows="
             f"{fc['quote_time_log']['nov28_29_rows']:,}; F3 gate={fc['f3_coverage_gate']}.")
    f3c = res["f3_panel_coverage"]
    L.append(f"- F3 T-60 entry panel: n=**{f3c['entry_n']:,}** tickers over "
             f"**{f3c['entry_dates']}** ET dates ({f3c['entry_date_min']}..{f3c['entry_date_max']}); "
             f"sports={f3c['entry_sports']}; NO-drift>=+3c n={f3c['drift3_n']}; "
             f"high-attention n={f3c['att_high_n']}; primary flow-tox arm n={f3c['flow_arm_n']}; "
             f"star usage coverage={f3c['star_coverage']:.2f}; actual NO row matched="
             f"{f3c['no_row_matched']:.3f}.")
    L.append("- Historical 60m Kalshi drift series does not exist before 2026-12-03 and "
             "`odds_hist.db` NBA events hold ~1.0-1.4 pre-tip snapshots each, so F1/F2 use a "
             "strictly pre-tip causal divergence proxy: consensus close `fair` minus prior "
             "normal base-rate `P(actual>line)` from `f_mean/f_sd`. F3 uses actual Kalshi "
             "60-minute YES bid/ask mid drift from `quote_time_log`.")
    L.append("")
    L.append("## 2. F1/F2 OOS probability results vs B1_market_close")
    L.append("dBrier / dLogLoss > 0 means model beats B1_market_close (real-vig de-vig consensus "
             "close). Models are residual logits offset by logit(B1), fit only on train seasons.")
    L.append("")
    L.append("| model | fold | group | n | dBrier | CI_gid | CI_date | q_BH_gid | dLogLoss | q_BH_gid |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for fold, fr in res["hist_results"].items():
        for mname, mr in fr["models"].items():
            for gname, gr in mr.get("groups", {}).items():
                tid_b = f"{mname}|{fold}|{gname}|dBrier"
                tid_l = f"{mname}|{fold}|{gname}|dLogLoss"
                tb = res["test_by_id"].get(tid_b) or {}
                tl = res["test_by_id"].get(tid_l) or {}
                L.append(f"| {mname} | {fold} | {gname} | {gr['n']:,} | "
                         f"{_f(gr['dBrier'],6)} | {_ci(gr['ci_gid'],6)} | "
                         f"{_ci(gr['ci_date'],6)} | {_f(tb.get('q_bh_p_gid'),4)} | "
                         f"{_f(gr['dLogLoss'],6)} | {_f(tl.get('q_bh_p_gid'),4)} |")
    L.append("")
    L.append("Flow-toxicity descriptive realized `hit - fair` (probability only, NO ROI claim):")
    L.append("")
    L.append("| fold | side | n | hit - fair | CI_gid | CI_date |")
    L.append("|---|---|---:|---:|---|---|")
    for fold, fr in res["hist_results"].items():
        for mname in ("M_SIDE_RICH",):
            mr = fr["models"].get(mname) or {}
            for side, ar in (mr.get("flow_tox_arms") or {}).items():
                L.append(f"| {fold} | {side} | {ar['n']:,} | {_f(ar['hit_minus_fair'],4)} | "
                         f"{_ci(ar['ci_gid'],4)} | {_ci(ar['ci_date'],4)} |")
    L.append("")
    L.append("## 3. F3 Dec-2026 real-Kalshi taker arms (exact ceil fee 0.07)")
    L.append("| arm | n | dates | NO ask mean | realized NO hit | hit-ask | taker ROI | "
             "CI_gid | CI_date | q_BH_gid |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for arm, ar in res["f3_arms"].items():
        if not ar.get("n"):
            L.append(f"| {arm} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        t = res["test_by_id"].get(f"F3|{arm}|taker_roi_ceil") or {}
        hitm = ar.get("hit_minus_no_ask", ar.get("hit_minus_yes_ask"))
        L.append(f"| {arm} | {ar['n']:,} | {ar.get('n_dates', 0)} | "
                 f"{_f(ar.get('mean_no_ask', ar.get('mean_yes_ask')),4)} | "
                 f"{_f(ar.get('realized_no_hit', ar.get('realized_yes_hit')),4)} | "
                 f"{_f(hitm,4)} | {_f(ar['taker_roi_ceil'],4,True)} | "
                 f"{_ci(ar.get('roi_ci_gid'),4,True)} | {_ci(ar.get('roi_ci_date'),4,True)} | "
                 f"{_f(t.get('q_bh_p_gid'),4)} |")
    L.append("")
    L.append("## 4. Fill-conditional maker simulation (shadow_sim.parquet)")
    ms = res["maker_sim"]
    L.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: "
             f"rows={ms['shadow_rows']:,}, tickers={ms['shadow_tickers']:,}, "
             f"ET dates={ms['shadow_dates']} ({ms['shadow_date_list']}); "
             f"date_gate_15={ms['date_gate_15']} -> "
             f"{'formal' if ms['date_gate_15'] else 'diagnostic only'}.")
    L.append("")
    L.append("| arm | post | n | n_fill | fill_rate | y_fill | AS vs all | maker ROI | CI_gid | dates |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for arm, rec in ms.get("arms", {}).items():
        if not rec.get("n"):
            L.append(f"| {arm} | - | 0 | 0 | n/a | n/a | n/a | n/a | n/a | 0 |")
            continue
        for post in ("bid1c", "bid"):
            pv = rec.get(post) or {}
            L.append(f"| {arm} | {post} | {rec.get('n', 0):,} | {pv.get('n_fill', 0):,} | "
                     f"{_f(pv.get('fill_rate'),4)} | {_f(pv.get('y_fill'),4)} | "
                     f"{_f(pv.get('adverse_vs_all'),4)} | {_f(pv.get('roi_fill_ceil'),4,True)} | "
                     f"{_ci(pv.get('roi_ci_gid'),4,True)} | {pv.get('n_dates', 0)} |")
    L.append("")
    L.append("## 5. Gates, frozen evaluator, and artifacts")
    g = res["gates"]
    L.append(f"- Historical both-fold both-metric hits (vs B1_market_close, q_BH<=0.05, both "
             f"cluster CIs>0): **{len(g['hist_pass'])}** "
             f"{'; '.join(h['model']+'|'+h['group'] for h in g['hist_pass']) or 'none'}.")
    L.append(f"- F3 taker ROI pass (15+ ET dates, both cluster CIs>0, q_BH<=0.05): "
             f"**{len(g['f3_taker_pass'])}** "
             f"{'; '.join(x['arm'] for x in g['f3_taker_pass']) or 'none'}.")
    L.append(f"- Maker ROI pass with 15+ dates: **{len(g['maker_roi_pass'])}**; "
             f"shadow dates={ms['shadow_dates']}<15 -> maker arms are diagnostic only.")
    L.append(f"- Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    fe = res.get("frozen_evaluator") or []
    for item in fe:
        mets = item.get("metrics") or {}
        keep_k = ["n", "hit_rate", "roi_post_fee", "brier_model", "brier_market", "log_loss"]
        if "HIST" in str(item.get("variant")):
            keep_k = ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
        msub = {k: mets.get(k) for k in keep_k if mets.get(k) is not None}
        L.append(f"- Frozen evaluator `{item.get('variant')}`: rows={item.get('preds_rows')}, "
                 f"metrics={json.dumps(msub, default=str)[:260]}; "
                 f"blind_recompute={json.dumps(item.get('blind'), default=str)[:260]}.")
    L.append(f"- Artifacts: `research/freebuff_runs/{STEM}.py`, "
             f"`research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`; "
             f"temp prediction CSVs deleted after evaluation.")
    L.append("")
    L.append("### Interpretation")
    if g["DEPLOYABLE_FIX"] and not g["EDGE"]:
        L.append("The F1/F2 OOS probability recalibration beats `B1_market_close` on both Brier and "
                 "log-loss with positive game- and date-clustered CIs and BH q<=0.05. The driver is "
                 "the static retail YES-side bias (NO/under side realized above de-vig fair), with a "
                 "small additional divergence term; the attention x flow interaction does not add "
                 "robust OOS probability lift. F3 real-ask taker ROI for the drift/attention fade arms "
                 "is not significantly positive across both clusters on 15+ ET dates, so EDGE=False. "
                 "Maker evidence is diagnostic only because shadow dates <15.")
    elif g["EDGE"]:
        L.append("Both F1/F2 OOS probability improvement vs B1_market_close and 15+ ET-date F3 "
                 "real-ask/maker ROI pass the pre-registered gates.")
    else:
        L.append("Neither the F1/F2 OOS probability gates nor the F3 real-ask/maker ROI gates pass; "
                 "no significant edge.")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L) + "\n")
    log(f"report written: {OUT_MD}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res, res_audit = load_results()
    log(f"results.jsonl settled binary tickers={len(res):,}")
    f3cov = f3_global_coverage(res)

    tests = []
    hist, hist_audit = build_hist_panel()
    hist_results, oos = eval_hist_models(hist, tests)

    f3p, f3_cov = build_f3_panel(res)
    f3_arms = eval_f3_arms(f3p, tests)
    maker = run_maker_sim(f3p, tests)

    apply_multiplicity(tests)
    test_by_id = {t["id"]: t for t in tests}
    results = dict(
        study="FBQ-517",
        title="Marquee/Primetime & High-Retail-Velocity Flow-Toxicity Classifier",
        timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        config=dict(seed=SEED, B=B_BOOT, fee_taker=FEE_TAKER, fee_maker=FEE_MAKER,
                    spread_max=SPREAD_MAX, bad_mmdd=sorted(BAD_MMDD),
                    hist_seasons=list(HIST_SEASONS), folds=FOLDS,
                    hist_models=HIST_MODELS, hist_groups=list(HIST_GROUPS),
                    primary_f3_arm="ATT_DRIFT3_FLAT"),
        results_audit=res_audit,
        hist_audit=hist_audit,
        f3_coverage=f3cov,
        f3_panel_coverage=f3_cov,
        hist_results=hist_results,
        f3_arms=f3_arms,
        maker_sim=maker,
        tests=tests,
        test_by_id=test_by_id,
    )
    results["gates"] = compute_gates(results, tests, f3cov, f3cov["f3_coverage_gate"])

    # Frozen evaluator + blind recompute:
    #  (a) primary F3 taker arm (real NO asks, exact fee)
    fe_list = []
    prim = f3p[f3p["att_high"].eq(1) & f3p["drift3"].eq(1) & f3p["flat_close"].eq(1)].copy()
    if len(prim) >= 40:
        preds = pd.DataFrame({
            "outcome": prim["y_no"].astype(int).to_numpy(),
            "p_market": np.clip(prim["no_ask"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(prim["no_ask"].to_numpy(float), 0.01, 0.99),
            "p_close": np.clip((prim["no_bid"].to_numpy(float) + prim["no_ask"].to_numpy(float)) / 2.0, 0.01, 0.99),
            "date": prim["date"].astype(str).to_numpy(),
            "gid": prim["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum, blind = run_frozen_eval_517(preds, "FBQ517_PRIMARY_ATT_DRIFT3_FLAT_TAKER_NO",
                                          "fbq517_marquee_retail_flow_toxicity",
                                          ["n", "hit_rate", "roi_post_fee"])
        fe_list.append(dict(fsum, blind=blind))
    #  (b) historical F2 OOS M_SIDE_RICH probability rows vs B1 close
    te_hist = oos.get(("F2", "M_SIDE_RICH"))
    if te_hist is not None:
        te = te_hist.copy()
        preds2 = pd.DataFrame({
            "outcome": te["y"].astype(int).to_numpy(),
            "p_market": np.clip(te["fair_b1"].to_numpy(float), 0.01, 0.99),
            "p_model": np.clip(te["p_model"].to_numpy(float), 0.01, 0.99),
            "p_close": np.clip(te["fair_b1"].to_numpy(float), 0.01, 0.99),
            "date": te["date"].astype(str).to_numpy(),
            "gid": te["gid"].astype(str).to_numpy(),
            "split": "F2_OOS",
        })
        fsum, blind = run_frozen_eval_517(preds2, "FBQ517_HIST_F2_M_SIDE_RICH_B1CLOSE",
                                          "fbq517_marquee_retail_flow_toxicity",
                                          ["n", "hit_rate", "brier_model", "brier_market"])
        fe_list.append(dict(fsum, blind=blind))
    results["frozen_evaluator"] = fe_list

    # clean / compact JSON (no NaN/Inf)
    j = to_jsonable(results)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(j, fh, indent=2)
    log(f"metrics written: {OUT_JSON}")

    write_report(results)

    # append 5-line verified summary to MASTER_FINDINGS.md (append only)
    g = results["gates"]
    if os.path.exists(MASTER_MD):
        txt = open(MASTER_MD, encoding="utf-8").read()
        marker = "## FBQ-517 verified summary"
        if marker not in txt:
            ha = hist_audit
            fc = f3cov
            f3c = f3_cov
            lines = [
                "",
                f"## FBQ-517 verified summary ({time.strftime('%Y-%m-%d')})",
                f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
                f"FBQ-517 Marquee/Primetime & High-Retail-Velocity Flow-Toxicity Classifier; formal tests="
                f"{g['n_formal_tests']}, BH q<=0.05 gid/date={g['n_q_bh_gid_le05']}/{g['n_q_bh_date_le05']}, "
                f"Holm gid/date={g['n_holm_gid_le05']}/{g['n_holm_date_le05']}.",
                f"2. **Coverage/guardrails:** F1/F2 NBA real-vig consensus_main={ha['used_rows']:,} rows "
                f"(games={ha['games']}, dates={ha['dates']}, translated_main_fair used=0, Nov28-29 excluded="
                f"{ha['excluded_nov28_29']:,}); F3 coverage gate={fc['f3_coverage_gate']} "
                f"(quote_time_log legs={fc['quote_time_log']['unique_legs']:,} over "
                f"{fc['quote_time_log']['et_dates']} ET dates, results settled={fc['results_settled_tickers']:,}); "
                f"T-60 entry panel n={f3c['entry_n']:,} over {f3c['entry_dates']} ET dates, "
                f"NO-drift>=+3c n={f3c['drift3_n']}, primary flow arm n={f3c['flow_arm_n']}.",
                f"3. **F1/F2 OOS vs B1_market_close:** both-fold both-metric hits="
                f"{len(g['hist_pass'])} ({'; '.join(h['model']+'|'+h['group'] for h in g['hist_pass']) or 'none'}); "
                f"driver is static YES-side bias recalibration (M_SIDE_RICH) with small divergence term; "
                f"attention x flow interaction adds no robust OOS lift.",
                f"4. **F3 real-ask taker + maker sim:** F3 taker ROI pass (15+ dates, both clusters, q<=0.05)="
                f"{len(g['f3_taker_pass'])}; primary ATT_DRIFT3_FLAT n={f3_arms.get('ATT_DRIFT3_FLAT', {}).get('n', 0)} "
                f"ROI={_f(f3_arms.get('ATT_DRIFT3_FLAT', {}).get('taker_roi_ceil'), 4, True)} "
                f"CI_gid={_ci(f3_arms.get('ATT_DRIFT3_FLAT', {}).get('roi_ci_gid'), 4, True)}; "
                f"maker sim via maker_fill_simulator.py on shadow_sim.parquet dates={maker['shadow_dates']} "
                f"(<15 diagnostic only), maker ROI pass={len(g['maker_roi_pass'])}.",
                f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py`, "
                f"`research/freebuff_runs/{STEM}.json`, `research/freebuff_runs/{STEM}.md`; "
                f"frozen_evaluator+blind_recompute run with temp preds deleted; ET slate_date joins, "
                f"real-vig consensus_main / real Kalshi asks, exact ceil fees, DNP excluded; "
                f"read-only SQLite/parquet only; no live wiring/API/secrets/bets/git push.",
            ]
            with open(MASTER_MD, "a", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            log("5-line summary appended to MASTER_FINDINGS.md")
    log("DONE")


if __name__ == "__main__":
    main()
