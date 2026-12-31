#!/usr/bin/env python3
"""FBQ-986: Protected-leg share in real tickets: does adding safe legs improve the
posted multiple per unit risk?

Research only. Read-only derived inputs; no SQLite opened; no bets, no trading
APIs, no live recorder/process changes, no secrets, no git push/commit.
All new files stay inside research/freebuff_runs/ (study artifacts + fbq986_work/).

Stages:
  prereg  (already written to fbq986_preregistration.json; stage verifies it exists)
  prep    build compact leg/ticket panels from real_kalshi_combos.jsonl and the
          real_ticket_legs_export.csv (read-only)
  fit     primary matched leg test, secondary ticket/leg analyses, WF calibration
          model, F3 Design B check, historical full-season folds, feature discovery,
          frozen evaluator + blind recompute (temporary prediction files deleted)
  report  write metrics JSON + markdown report + 5-line MASTER_FINDINGS append
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

BASE = Path("/workspace/master-betting")
HERE = BASE / "research" / "freebuff_runs"
WORK = HERE / "fbq986_work"
STEM = "fbq986_strat_protected_leg_mix_vs_hit_rate_real"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
PREREG = HERE / "fbq986_preregistration.json"
MASTER = HERE / "MASTER_FINDINGS.md"
JSONL = BASE / "data" / "real_kalshi_combos.jsonl"
EXPORT_CSV = BASE / "research" / "claude_handoff" / "real_ticket_legs_export.csv"
BRIEF_EXPORT_PATH = BASE / "research" / "runpod_gpu" / "batch19_build" / "data" / "real_ticket_legs_export.csv"
F3_PARQUET = HERE / "fbq945_work" / "f3_dec2026_legs.parquet"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
HIST_NBA = HERE / "fbq984_work" / "inputs" / "hist_nba.parquet"
PBP = BASE / "research" / "feature_mart" / "pbp"
QUOTE_LOG_DIR = BASE / "research" / "model_continuous" / "quote_time_log" / "log"
RESULTS_JSONL = BASE / "research" / "forward_tracker" / "results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
SPLIT_B = HERE / "fbq911_canonical_dec2026_split.json"

SEED = 9862026
B_BOOT = 1000
B_FEAT = 400
HOLDOUT = {"2026-11-28", "2026-11-29"}
MON = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
       "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
F1H_EXIT_RATE = 0.01173  # documented Kalshi *PROT 1H-exit scalar rate (FBQ-742 / Exp 332)


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1.0 - 1e-5)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def to_et_date(ts):
    if ts is None or (isinstance(ts, float) and math.isnan(ts)):
        return None
    s = str(ts).strip()
    if not s or s.lower() in ("nan", "none"):
        return None
    s = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(ZoneInfo("America/New_York")).date().isoformat()


def tick_to_iso(s):
    if not isinstance(s, str):
        return None
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})$", s)
    if not m:
        return None
    mm = MON.get(m.group(2))
    if not mm:
        return None
    return f"20{int(m.group(1)):02d}-{mm:02d}-{int(m.group(3)):02d}"


def bh_holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out_bh = np.full(len(p), np.nan)
    out_holm = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out_bh, out_holm
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        val = min(prev, ranked[i] * m / (i + 1))
        q[i] = val
        prev = val
    b = np.empty(m)
    b[order] = np.clip(q, 0.0, 1.0)
    h = np.empty(m)
    prev = 0.0
    for i in range(m):
        val = max(prev, (m - i) * ranked[i])
        h[i] = min(1.0, val)
        prev = h[i]
    ho = np.empty(m)
    ho[order] = h
    out_bh[ok] = b
    out_holm[ok] = ho
    return out_bh, out_holm


def _cluster_counts(idx, ncl):
    return np.bincount(idx, minlength=ncl).astype(float)


def _boot_multiplicity(cluster_codes, B, seed):
    ncl = int(cluster_codes.max()) + 1 if len(cluster_codes) else 0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, ncl, size=(B, ncl))
    # multiplicity matrix (B, ncl)
    M = np.zeros((B, ncl))
    for b in range(B):
        M[b] = np.bincount(idx[b], minlength=ncl)
    return M, ncl


def boot_mean_diff(y, treat, clusters, B=B_BOOT, seed=SEED):
    """Two-group difference in means with cluster bootstrap."""
    y = np.asarray(y, dtype=float)
    g = np.asarray(treat, dtype=float)
    cl = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))[0]
    ncl = int(cl.max()) + 1
    n1 = np.bincount(cl, weights=g, minlength=ncl)
    s1 = np.bincount(cl, weights=y * g, minlength=ncl)
    n0 = np.bincount(cl, weights=1.0 - g, minlength=ncl)
    s0 = np.bincount(cl, weights=y * (1.0 - g), minlength=ncl)
    point = (s1.sum() / n1.sum() - s0.sum() / n0.sum()) if (n1.sum() > 0 and n0.sum() > 0) else np.nan
    M, _ = _boot_multiplicity(cl, B, seed)
    n1b = M @ n1
    n0b = M @ n0
    s1b = M @ s1
    s0b = M @ s0
    with np.errstate(divide="ignore", invalid="ignore"):
        stats = np.where((n1b > 0) & (n0b > 0), s1b / n1b - s0b / n0b, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return dict(point=None, ci=[None, None], p_two=None, p_pos=None, n=int(len(y)), ncl=ncl)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_pos = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, 1.0 - p_pos + 1.0 / (len(stats) + 1))))
    return dict(point=float(point), ci=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(len(y)), ncl=ncl)


def boot_strata_diff(y, treat, strata, clusters, B=B_BOOT, seed=SEED):
    """Weighted common-support stratum-matched difference (weights = treated count in stratum)."""
    y = np.asarray(y, dtype=float)
    t = np.asarray(treat, dtype=float)
    s = pd.factorize(pd.Series(np.asarray(strata)).astype(str))[0]
    cl = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))[0]
    S = int(s.max()) + 1
    C = int(cl.max()) + 1
    NT = np.zeros((S, C))
    ST = np.zeros((S, C))
    NC = np.zeros((S, C))
    SC = np.zeros((S, C))
    np.add.at(NT, (s, cl), t)
    np.add.at(ST, (s, cl), y * t)
    np.add.at(NC, (s, cl), 1.0 - t)
    np.add.at(SC, (s, cl), y * (1.0 - t))
    # restrict to common support rows
    nts = NT.sum(axis=1)
    ncs = NC.sum(axis=1)
    ok = (nts > 0) & (ncs > 0)
    NT, ST, NC, SC = NT[ok], ST[ok], NC[ok], SC[ok]
    if NT.shape[0] == 0:
        return dict(point=None, ci=[None, None], p_two=None, p_pos=None, n=0, strata=0)
    keep = np.isin(s, np.where(ok)[0])
    w = NT.sum(axis=1)
    nt0 = NT.sum(axis=1)
    nc0 = NC.sum(axis=1)
    st0 = ST.sum(axis=1)
    sc0 = SC.sum(axis=1)
    point = float(np.sum(w * (st0 / nt0 - sc0 / nc0)) / np.sum(w))
    M, _ = _boot_multiplicity(cl, B, seed)
    ntb = M @ NT.T  # (B, S')
    ncb = M @ NC.T
    stb = M @ ST.T
    scb = M @ SC.T
    wb = ntb
    with np.errstate(divide="ignore", invalid="ignore"):
        dif = np.where((ntb > 0) & (ncb > 0), stb / ntb - scb / ncb, 0.0)
        num = np.nansum(wb * dif, axis=1)
        den = np.nansum(wb * ((ntb > 0) & (ncb > 0)), axis=1)
        stats = np.where(den > 0, num / den, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return dict(point=point, ci=[None, None], p_two=None, p_pos=None, n=int(keep.sum()), strata=int(ok.sum()))
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_pos = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, 1.0 - p_pos + 1.0 / (len(stats) + 1))))
    return dict(point=point, ci=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(keep.sum()), strata=int(ok.sum()), nprot=int(np.sum(keep & (t == 1))),
                nctrl=int(np.sum(keep & (t == 0))))


def boot_paired(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))[0]
    ncl = int(cl.max()) + 1
    s = np.bincount(cl, weights=vals, minlength=ncl)
    n = np.bincount(cl, minlength=ncl).astype(float)
    point = float(np.mean(vals))
    M, _ = _boot_multiplicity(cl, B, seed)
    sb = M @ s
    nb = M @ n
    with np.errstate(divide="ignore", invalid="ignore"):
        stats = np.where(nb > 0, sb / nb, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return dict(point=point, ci=[None, None], p_two=None, p_pos=None, n=int(len(vals)), ncl=ncl)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_pos = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, 1.0 - p_pos + 1.0 / (len(stats) + 1))))
    return dict(point=point, ci=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(len(vals)), ncl=ncl)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))[0]
    ncl = int(cl.max()) + 1
    s = np.bincount(cl, weights=vals, minlength=ncl)
    n = np.bincount(cl, minlength=ncl).astype(float)
    point = float(s.sum() / n.sum())
    M, _ = _boot_multiplicity(cl, B, seed)
    sb = M @ s
    nb = M @ n
    with np.errstate(divide="ignore", invalid="ignore"):
        stats = np.where(nb > 0, sb / nb, np.nan)
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return dict(point=point, ci=[None, None], p_two=None, p_pos=None, n=int(len(vals)), ncl=ncl)
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p_pos = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
    p_two = float(min(1.0, 2.0 * min(p_pos, 1.0 - p_pos + 1.0 / (len(stats) + 1))))
    return dict(point=point, ci=[float(lo), float(hi)], p_two=p_two, p_pos=p_pos,
                n=int(len(vals)), ncl=ncl)


def fit_logistic(X, y, l2=1.0):
    """L2 logistic regression with intercept via L-BFGS (features assumed scaled)."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    Xa = np.column_stack([np.ones(n), X])

    def obj(w):
        z = Xa @ w
        z = np.clip(z, -35.0, 35.0)
        p = expit(z)
        ll = np.sum(y * np.log(np.clip(p, 1e-12, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-12, 1.0)))
        reg = 0.5 * l2 * np.sum(w[1:] ** 2)
        grad = Xa.T @ (p - y)
        grad[1:] += l2 * w[1:]
        return -ll + reg, grad

    w0 = np.zeros(k + 1)
    res = minimize(obj, w0, jac=True, method="L-BFGS-B", options={"maxiter": 400})
    return res.x


def predict_logistic(w, X):
    X = np.asarray(X, dtype=float)
    n = X.shape[0]
    Xa = np.column_stack([np.ones(n), X])
    return expit(np.clip(Xa @ w, -35.0, 35.0))


def scale_fit_transform(train_df, test_df, cols):
    out_tr, out_te = [], []
    for c in cols:
        tr = pd.to_numeric(train_df[c], errors="coerce").astype(float).values
        te = pd.to_numeric(test_df[c], errors="coerce").astype(float).values
        med = np.nanmedian(tr) if np.isfinite(tr).any() else 0.0
        tr = np.where(np.isfinite(tr), tr, med)
        te = np.where(np.isfinite(te), te, med)
        mu, sd = tr.mean(), tr.std()
        if not np.isfinite(sd) or sd < 1e-9:
            sd = 1.0
        out_tr.append((tr - mu) / sd)
        out_te.append((te - mu) / sd)
    return np.column_stack(out_tr), np.column_stack(out_te)


# --------------------------------------------------------------------------- #
# ledger
# --------------------------------------------------------------------------- #
class Ledger:
    def __init__(self):
        self.cells = []

    def add(self, family, cell, estimate=None, n=None, dates=None, p=None,
            ci=None, p_date=None, ci_date=None, p_game=None, ci_game=None, note=""):
        self.cells.append(dict(family=str(family), cell=str(cell), estimate=jclean(estimate),
                               n=None if n is None else int(n),
                               dates=None if dates is None else int(dates),
                               p=jclean(p), ci=jclean(ci), p_date=jclean(p_date),
                               ci_date=jclean(ci_date), p_game=jclean(p_game),
                               ci_game=jclean(ci_game), note=str(note)))

    def finalize(self):
        pv = [c["p"] if c["p"] is not None else np.nan for c in self.cells]
        pv = [float(x) if (x is not None and np.isfinite(x)) else np.nan for x in pv]
        bh, ho = bh_holm(pv)
        for c, q, h in zip(self.cells, bh, ho):
            c["bh_q"] = jclean(q)
            c["holm_p"] = jclean(h)
        fin = [c["p"] for c in self.cells if c["p"] is not None and np.isfinite(c["p"])]
        return dict(n_cells=len(self.cells),
                    n_finite_p=len(fin),
                    bh_le_0_05=int(sum(1 for c in self.cells if c["bh_q"] is not None and c["bh_q"] <= 0.05)),
                    holm_le_0_05=int(sum(1 for c in self.cells if c["holm_p"] is not None and c["holm_p"] <= 0.05)),
                    min_bh_q=min([c["bh_q"] for c in self.cells if c["bh_q"] is not None], default=None),
                    min_holm_p=min([c["holm_p"] for c in self.cells if c["holm_p"] is not None], default=None))


# --------------------------------------------------------------------------- #
# data build
# --------------------------------------------------------------------------- #
def build_leg_panel(exp):
    d = exp.copy()
    d["et_date"] = d["time_placed_utc"].map(to_et_date)
    d["series"] = d["market_or_ticker"].astype(str).str.split("-").str[0]
    d["base_series"] = d["series"].str.replace("PROT", "", regex=False)
    d["rest"] = d["market_or_ticker"].astype(str).str.split("-", n=1).str[1]
    d["tick_date"] = d["rest"].str.extract(r"^(\d{2}[A-Z]{3}\d{2})")
    d["game_date_et"] = d["tick_date"].map(tick_to_iso)
    d["prot"] = (d["is_protected"] == "yes").astype(int)
    d["sport_l"] = d["sport"].astype(str).str.lower()
    d["game_id"] = d["game_date_et"].fillna(d["et_date"]).astype(str) + "|" + d["game_or_event"].astype(str)
    d["y"] = np.where(d["leg_result"] == "hit", 1.0, np.where(d["leg_result"] == "miss", 0.0, np.nan))
    d["fill_price"] = pd.to_numeric(d["fill_price"], errors="coerce")
    d["model_prob"] = pd.to_numeric(d["model_prob"], errors="coerce")
    d["closing_market_price"] = pd.to_numeric(d["closing_market_price"], errors="coerce")
    d["ticket_game"] = d["game_date_et"].fillna(d["et_date"]).astype(str) + "|" + d["game_or_event"].astype(str)
    d = d[~d["et_date"].isin(HOLDOUT) & ~d["game_date_et"].isin(HOLDOUT)].copy()
    d["fee_ceil"] = fee_exact(d["fill_price"].values)
    d["cost"] = d["fill_price"] + d["fee_ceil"]
    d["profit"] = d["y"] - d["cost"]
    d["roi"] = d["profit"] / d["cost"]
    d["hit_minus_ask"] = d["y"] - d["fill_price"]
    b = 0.01
    d["logw_real"] = np.log(1.0 - b + b * d["y"] / d["cost"])
    d["logw_expected"] = d["fill_price"] * np.log(1.0 - b + b * (1.0 / d["cost"])) + (1.0 - d["fill_price"]) * np.log(1.0 - b)
    return d


def extract_json_tickets(rows):
    by = defaultdict(list)
    for r in rows:
        t = r.get("ticker") or r.get("market_ticker") or r.get("mve")
        if t:
            by[str(t)].append(r)

    def num(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)

    out = {}
    for t, rs in by.items():
        def firstnum(k):
            for r in rs:
                if num(r.get(k)) and r.get(k) != 0:
                    return float(r[k])
            for r in rs:
                if num(r.get(k)):
                    return float(r[k])
            return None

        posted = firstnum("posted_mult")
        fill_mult = firstnum("filled_allin_mult") or firstnum("fill_multiple") or firstnum("filled_mult")
        target = firstnum("target_multiple")
        n_legs = firstnum("n_legs")
        pre_price, fee_rec, contracts = None, None, None
        for r in rs:
            if num(r.get("cost")) and num(r.get("contracts")) and r.get("contracts"):
                pre_price = float(r["cost"]) / float(r["contracts"])
                contracts = float(r["contracts"])
                if num(r.get("fee")):
                    fee_rec = float(r["fee"])
                elif num(r.get("fees")):
                    fee_rec = float(r["fees"])
                break
        if pre_price is None:
            for r in rs:
                for k in ("yes_price", "fill_yes_price"):
                    if num(r.get(k)) and 0 < r[k] < 1:
                        pre_price = float(r[k])
                if pre_price is not None:
                    if num(r.get("fee")):
                        fee_rec = float(r["fee"])
                    if num(r.get("contracts")) and contracts is None:
                        contracts = float(r["contracts"])
                    break
        # et date from slate_date or timestamp (UTC->ET)
        et = None
        for r in rs:
            if r.get("slate_date"):
                et = str(r["slate_date"])
                break
        if et is None:
            for r in rs:
                for k in ("ts_pt", "placed_at", "placed_pt", "ts_rfq"):
                    dd = to_et_date(r.get(k))
                    if dd:
                        et = dd
                        break
                if et:
                    break
        # protected count from JSON per-leg flags or ticket-level counts
        nprot_json = None
        for r in rs:
            if isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict):
                if any("protected" in l for l in r["legs"]):
                    nprot_json = sum(1 for l in r["legs"] if l.get("protected"))
                    break
        if nprot_json is None:
            for r in rs:
                for k in ("protected_legs", "protected_picks_count", "prot_legs"):
                    if num(r.get(k)):
                        nprot_json = int(r[k])
                        break
                if nprot_json is not None:
                    break
                if isinstance(r.get("protected_picks_legs"), list):
                    nprot_json = len(r["protected_picks_legs"])
                    break
        # outcome
        won = None
        for r in rs:
            if r.get("event") == "settlement" and r.get("won") is not None:
                won = bool(r["won"])
            elif r.get("event") == "settlement" and r.get("result") in ("yes", "no"):
                won = r["result"] == "yes"
        t_res = None
        for r in rs:
            if r.get("row_type") == "leg_grades" and r.get("ticket_result") in ("yes", "no"):
                t_res = r.get("ticket_result")
        if won is None and t_res is not None:
            won = t_res == "yes"
        # legs (most informative)
        legrow = None
        legrows = [r for r in rs if isinstance(r.get("legs"), list) and r["legs"] and isinstance(r["legs"][0], dict)]
        if legrows:
            legrow = max(legrows, key=lambda r: len(r["legs"]))
        return_dict = dict(
            ticket_id=t, et_date_json=et, posted_mult=posted, target_multiple=target,
            fill_mult_json=fill_mult, pre_price_json=pre_price, fee_rec=fee_rec,
            contracts=contracts, n_legs_json=n_legs, nprot_json=nprot_json,
            won_json=won, ticket_result=t_res,
            has_legs=legrow is not None,
            json_legs=legrow["legs"] if legrow is not None else None,
        )
        out[t] = return_dict
    return out


def build_ticket_panel(exp, json_tk):
    g = exp.groupby("ticket_id")
    ex = g.agg(
        n=("leg_index", "size"),
        nprot=("prot", "sum"),
        n_hit=("leg_result", lambda s: (s == "hit").sum()),
        n_miss=("leg_result", lambda s: (s == "miss").sum()),
        n_void=("leg_result", lambda s: (s == "void").sum()),
        n_unf=("leg_result", lambda s: (s == "unfinalized").sum()),
        n_nan=("leg_result", lambda s: s.isna().sum()),
        et_date=("et_date", "first"),
        game_date_et=("game_date_et", "first"),
        sport=("sport_l", lambda s: s.mode().iat[0] if len(s.mode()) else None),
    )
    # per-ticket leg structure
    rows = []
    for t, gg in g:
        n_ = len(gg)
        nn = gg[gg.prot == 0]
        pp = gg[gg.prot == 1]
        n_games_all = gg["game_or_event"].nunique()
        n_games_np = nn["game_or_event"].nunique()
        gc = gg.groupby("game_or_event").size().values
        pair_share = float(np.sum(gc * (gc - 1) / 2.0) / (n_ * (n_ - 1) / 2.0)) if n_ > 1 else 0.0
        prod_np = float(np.prod(nn["fill_price"].dropna())) if nn["fill_price"].notna().any() and len(nn) else None
        prod_p = float(np.prod(pp["fill_price"].dropna())) if pp["fill_price"].notna().any() and len(pp) else None
        rows.append(dict(ticket_id=t, n_nonprot=len(nn), n_games_all=n_games_all,
                         n_games_nonprot=n_games_np, same_game_pair_share=pair_share,
                         prod_ask_nonprot=prod_np, prod_ask_prot=prod_p,
                         first_game=gg["game_or_event"].iloc[0],
                         ticket_game_id=gg["ticket_game"].iloc[0]))
    st = pd.DataFrame(rows).set_index("ticket_id")
    tk = ex.join(st, how="outer")
    # merge JSON fields
    jdf = pd.DataFrame([{k: v for k, v in d.items() if k not in ("json_legs",)} for d in json_tk.values()])
    jdf = jdf.set_index("ticket_id")
    tk = tk.join(jdf, how="left")
    tk["et_date"] = tk["et_date"].fillna(tk["et_date_json"])
    tk["n_legs"] = tk["n"].fillna(tk["n_legs_json"])
    tk["nprot"] = tk["nprot"].where(tk["nprot"].notna(), tk["nprot_json"]).fillna(0).astype(int)
    tk["posted_mult"] = tk["posted_mult"]
    tk["fill_mult"] = tk["fill_mult_json"]
    tk["pre_price"] = tk["pre_price_json"]
    tk["target_multiple"] = tk["target_multiple"]
    tk["prot_share"] = tk["nprot"] / tk["n_legs"].replace(0, np.nan)
    # complete outcome
    comp_ex = (tk["n_void"].fillna(0) == 0) & (tk["n_unf"].fillna(0) == 0) & (tk["n_nan"].fillna(0) == 0) & tk["n"].notna()
    tk["complete_ex"] = comp_ex
    tk["won_ex"] = np.where(comp_ex, tk["n_miss"].fillna(0) == 0, np.nan)
    tk["won"] = tk["won_ex"]
    tk["won"] = tk["won"].where(tk["won"].notna(), tk["won_json"].astype("float"))
    # pre-fee price from fill_mult when missing: solve p*(1 + 0.07*(1-p)) = 1/fill_mult
    def inv_pre(m):
        if not np.isfinite(m) or m <= 0:
            return np.nan
        q = 1.0 / m
        disc = 1.07 * 1.07 - 0.28 * q
        if disc < 0:
            return np.nan
        return (1.07 - math.sqrt(disc)) / 0.14

    tk["p_from_fill"] = tk["fill_mult"].map(inv_pre)
    tk["pre_price_use"] = tk["pre_price"].where(tk["pre_price"].notna(), tk["p_from_fill"])
    tk["fee_ceil_ticket"] = fee_exact(tk["pre_price_use"].fillna(np.nan).values)
    tk["cost_ceil_ticket"] = tk["pre_price_use"] + tk["fee_ceil_ticket"]
    tk["m_ceil_ticket"] = 1.0 / tk["cost_ceil_ticket"]
    tk["fill_over_posted"] = tk["fill_mult"] / tk["posted_mult"]
    tk["prefee_over_posted"] = (1.0 / tk["pre_price_use"]) / tk["posted_mult"]
    tk["fill_to_posted_recorded_fee"] = tk["fill_mult"] / tk["posted_mult"]
    return tk


# --------------------------------------------------------------------------- #
# modeling helpers for WF calibration
# --------------------------------------------------------------------------- #
def leg_feature_matrix(df, protected=True, series_top=None, sports=("nba", "nfl", "nhl", "ncaab", "ncaaf")):
    cols = []
    cols.append(logit(df["fill_price"].values))
    if protected:
        cols.append(df["prot"].values.astype(float))
    # ask band dummies
    bands = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0)]
    ask = df["fill_price"].values
    for lo, hi in bands[:-1]:
        cols.append(((ask > lo) & (ask <= hi)).astype(float))
    for s in sports:
        cols.append((df["sport_l"].values == s).astype(float))
    if series_top is None:
        series_top = []
    bs = df["base_series"].values
    for ser in series_top:
        cols.append((bs == ser).astype(float))
    mp = df["model_prob"].values.astype(float)
    miss = ~np.isfinite(mp)
    mpf = np.where(miss, 0.5, np.clip(mp, 0.01, 0.99))
    cols.append(logit(mpf))
    cols.append(miss.astype(float))
    return np.column_stack(cols)


def wf_predict_legs(leg_all, protected=True, min_train=300, min_prior_dates=2):
    """Expanding ET-date chronological WF predictions for every row with fill_price."""
    d = leg_all[leg_all["fill_price"].notna() & (leg_all["fill_price"] > 0) & (leg_all["fill_price"] < 1)].copy()
    d = d.sort_values(["et_date"]).reset_index(drop=True)
    dates = sorted(d["et_date"].dropna().unique())
    top = d["base_series"].value_counts().head(12).index.tolist()
    preds = np.full(len(d), np.nan)
    base_preds = np.full(len(d), np.nan)
    fold = np.array([""] * len(d), dtype=object)
    for dt in dates:
        tr_mask = (d["et_date"].values < dt) & d["y"].notna().values
        te_mask = d["et_date"].values == dt
        n_tr = int(tr_mask.sum())
        n_prior = d.loc[tr_mask, "et_date"].nunique()
        if n_tr < min_train or n_prior < min_prior_dates:
            preds[te_mask] = d.loc[te_mask, "fill_price"].values
            base_preds[te_mask] = d.loc[te_mask, "fill_price"].values
            fold[te_mask] = "no_oos"
            continue
        tr = d[tr_mask]
        te = d[te_mask]
        Xtr = leg_feature_matrix(tr, protected=protected, series_top=top)
        Xte = leg_feature_matrix(te, protected=protected, series_top=top)
        # standardize numeric columns (except intercept): use train mean/std
        mu = Xtr.mean(axis=0)
        sd = Xtr.std(axis=0)
        sd = np.where((sd < 1e-9) | ~np.isfinite(sd), 1.0, sd)
        Xtr_s = (Xtr - mu) / sd
        Xte_s = (Xte - mu) / sd
        w = fit_logistic(Xtr_s, tr["y"].values, l2=1.0)
        preds[te_mask] = predict_logistic(w, Xte_s)
        if protected:
            Xtr_b = leg_feature_matrix(tr, protected=False, series_top=top)
            Xte_b = leg_feature_matrix(te, protected=False, series_top=top)
            mub, sdb = Xtr_b.mean(axis=0), Xtr_b.std(axis=0)
            sdb = np.where((sdb < 1e-9) | ~np.isfinite(sdb), 1.0, sdb)
            wb = fit_logistic((Xtr_b - mub) / sdb, tr["y"].values, l2=1.0)
            base_preds[te_mask] = predict_logistic(wb, (Xte_b - mub) / sdb)
        else:
            base_preds[te_mask] = preds[te_mask]
        f = "expanding_pre_dec"
        if "2026-12-07" <= dt <= "2026-12-13":
            f = "F1"
        elif "2026-12-14" <= dt <= "2026-12-19":
            f = "F2"
        elif "2026-12-21" <= dt <= "2026-12-27":
            f = "F3"
        elif dt >= "2026-12-28":
            f = "F4_reserve"
        fold[te_mask] = f
    d["p_model"] = preds
    d["p_model_noprot"] = base_preds
    d["fold"] = fold
    return d


def loss_metrics(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return brier, ll


def paired_loss_contrast(p1, p2, y, dates, games, B=B_BOOT, seed=SEED):
    p1 = np.clip(np.asarray(p1, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    db = (p1 - y) ** 2 - (p2 - y) ** 2
    dl = (-(y * np.log(p1) + (1 - y) * np.log(1 - p1))) - (-(y * np.log(p2) + (1 - y) * np.log(1 - p2)))
    out = {}
    for nm, v in (("brier", db), ("logloss", dl)):
        bd = boot_paired(v, dates, B=B, seed=seed + 11)
        bg = boot_paired(v, games, B=B, seed=seed + 17)
        out[nm] = dict(point=float(np.mean(v)), ci_date=bd["ci"], p_date=bd["p_two"],
                       ci_game=bg["ci"], p_game=bg["p_two"], n=len(v))
    return out


def roi_summary(df, rule_mask, eval_dates=None):
    sub = df[rule_mask].copy()
    if len(sub) == 0:
        return dict(n=0, dates=0, roi_cap=None, roi_eq=None, ci_date=[None, None], ci_game=[None, None],
                    p_date=None, p_game=None)
    cost = sub["cost"].values
    prof = sub["profit"].values
    roi_cap = float(np.sum(prof) / np.sum(cost))
    roi_eq = float(np.mean(prof / cost))
    bd = boot_paired(sub["roi"].values, sub["et_date"].values, B=400, seed=SEED + 3)
    bg = boot_paired(sub["roi"].values, sub["game_id"].values, B=400, seed=SEED + 5)
    # cap-weighted ROI CIs via cluster bootstrap
    def cap_boot(cl):
        cl_codes = pd.factorize(pd.Series(cl).astype(str))[0]
        ncl = int(cl_codes.max()) + 1
        num = np.bincount(cl_codes, weights=prof, minlength=ncl)
        den = np.bincount(cl_codes, weights=cost, minlength=ncl)
        M, _ = _boot_multiplicity(cl_codes, 400, SEED + 7)
        nb = M @ num
        db = M @ den
        with np.errstate(divide="ignore", invalid="ignore"):
            st = np.where(db > 0, nb / db, np.nan)
        st = st[np.isfinite(st)]
        if not len(st):
            return [None, None], None
        lo, hi = np.percentile(st, [2.5, 97.5])
        p_pos = float((np.sum(st <= 0) + 1) / (len(st) + 1))
        return [float(lo), float(hi)], float(min(1.0, 2.0 * min(p_pos, 1 - p_pos + 1 / (len(st) + 1))))

    cd, pd_ = cap_boot(sub["et_date"].values)
    cg, pg = cap_boot(sub["game_id"].values)
    return dict(n=int(len(sub)), dates=int(sub["et_date"].nunique()), games=int(sub["game_id"].nunique()),
                roi_cap=roi_cap, roi_eq=roi_eq, ci_date=cd, ci_game=cg,
                p_date=pd_, p_game=pg, p_eq_date=bd["p_two"], p_eq_game=bg["p_two"],
                wins=int(sub["y"].sum()), mean_ask=float(sub["fill_price"].mean()),
                mean_cost=float(sub["cost"].mean()))


# --------------------------------------------------------------------------- #
# MAIN FIT
# --------------------------------------------------------------------------- #
def do_fit():
    WORK.mkdir(parents=True, exist_ok=True)
    generated = datetime.now(timezone.utc).isoformat()
    res = {"study": "FBQ-986", "generated_at": generated, "preregistration": str(PREREG)}
    led = Ledger()

    # ---------- audit ----------
    raw_rows = [json.loads(l) for l in open(JSONL)]
    exp_raw = pd.read_csv(EXPORT_CSV)
    events = Counter(str(r.get("event") or r.get("row_type") or "none") for r in raw_rows)
    # verification checks
    json_tk = extract_json_tickets(raw_rows)
    prot_flag_mismatch = 0
    prot_flag_total = 0
    for d in json_tk.values():
        if d["json_legs"] is not None:
            for l in d["json_legs"]:
                if "protected" in l:
                    prot_flag_total += 1
                    ser = str(l.get("series") or l.get("market_ticker") or l.get("ticker") or "").split("-")[0].upper()
                    is_ser_prot = "PROT" in ser
                    if bool(l.get("protected")) != is_ser_prot:
                        prot_flag_mismatch += 1
    exp_check = exp_raw.copy()
    exp_check["rest"] = exp_check["market_or_ticker"].astype(str).str.split("-", n=1).str[1]
    exp_check["legkey"] = exp_check["market_or_ticker"].astype(str) + "|" + exp_check["side"].astype(str)
    exp_ticket_sets = exp_check.groupby("ticket_id")["legkey"].apply(set).to_dict()
    exp_prot_sets = exp_check[exp_check["is_protected"] == "yes"].groupby("ticket_id")["legkey"].apply(set).to_dict()
    set_match, set_tot = 0, 0
    for t, d in json_tk.items():
        if d["json_legs"] is not None and t in exp_ticket_sets:
            jp = set()
            for l in d["json_legs"]:
                if l.get("protected"):
                    jp.add(str(l.get("market_ticker") or l.get("ticker")) + "|" + str(l.get("side")))
            ep = exp_prot_sets.get(t, set())
            if jp == ep:
                set_match += 1
            set_tot += 1
    leg = build_leg_panel(exp_raw)
    leg_clean = leg[leg["y"].notna() & leg["fill_price"].notna() &
                    (leg["fill_price"] > 0) & (leg["fill_price"] < 1)].copy()
    tk = build_ticket_panel(leg, json_tk)
    prot_dates = sorted(leg_clean.loc[leg_clean.prot == 1, "et_date"].dropna().unique())
    res["audit"] = {
        "jsonl_rows": len(raw_rows),
        "jsonl_unique_tickets": len(json_tk),
        "jsonl_events": dict(events.most_common(20)),
        "export_path_used": str(EXPORT_CSV),
        "brief_export_path_exists": bool(BRIEF_EXPORT_PATH.exists()),
        "export_legs": int(len(exp_raw)),
        "export_tickets": int(exp_raw["ticket_id"].nunique()),
        "export_utc_dates": int(exp_raw["time_placed_utc"].str[:10].nunique()),
        "protected_flag_json_total": int(prot_flag_total),
        "protected_flag_json_mismatch": int(prot_flag_mismatch),
        "json_vs_export_protected_set_match": f"{set_match}/{set_tot}",
        "legs_clean_hit_miss_with_ask": int(len(leg_clean)),
        "legs_clean_tickets": int(leg_clean["ticket_id"].nunique()),
        "legs_clean_dates": int(leg_clean["et_date"].nunique()),
        "legs_clean_date_range": [str(leg_clean["et_date"].min()), str(leg_clean["et_date"].max())],
        "protected_legs_clean": int((leg_clean.prot == 1).sum()),
        "nonprotected_legs_clean": int((leg_clean.prot == 0).sum()),
        "protected_leg_dates": prot_dates,
        "protected_leg_dates_n": len(prot_dates),
        "protected_leg_sports": leg_clean[leg_clean.prot == 1]["sport_l"].value_counts().to_dict(),
        "tickets_panel": int(len(tk)),
        "tickets_with_posted_mult": int(tk["posted_mult"].notna().sum()),
        "tickets_with_fill_mult": int(tk["fill_mult"].notna().sum()),
        "tickets_posted_and_fill": int((tk["posted_mult"].notna() & tk["fill_mult"].notna()).sum()),
        "tickets_complete_outcome": int(tk["complete_ex"].sum()),
        "tickets_complete_protected": int((tk["complete_ex"] & (tk["nprot"] > 0)).sum()),
        "tickets_complete_wins": int((tk["won"] == 1).sum()),
        "holdout_excluded": sorted(HOLDOUT),
        "nov_28_29_legs_excluded": int(exp_raw.assign(et=exp_raw["time_placed_utc"].map(to_et_date))["et"].isin(HOLDOUT).sum()),
    }

    # ---------- P1 primary matched leg test ----------
    sub = leg_clean[leg_clean["et_date"].isin(prot_dates) & leg_clean["sport_l"].isin(["nba", "nfl"])].copy()
    bin_edges = [0.0, 0.80, 0.85, 0.90, 0.95, 1.0]
    sub["ask_band"] = pd.cut(sub["fill_price"], bins=bin_edges, include_lowest=True)
    sub["stratum"] = sub["et_date"].astype(str) + "|" + sub["base_series"].astype(str) + "|" + sub["ask_band"].astype(str)
    gs = sub.groupby("stratum").prot.agg(["size", "sum"])
    common = set(gs[(gs["sum"] > 0) & (gs["sum"] < gs["size"])].index)
    sub_cs = sub[sub["stratum"].isin(common)].copy()
    res["primary"] = {
        "panel_n": int(len(sub)), "panel_dates": int(sub["et_date"].nunique()),
        "panel_prot": int(sub["prot"].sum()), "panel_ctrl": int((sub["prot"] == 0).sum()),
        "common_support_n": int(len(sub_cs)), "common_support_dates": int(sub_cs["et_date"].nunique()),
        "common_support_prot": int(sub_cs["prot"].sum()), "common_support_ctrl": int((sub_cs["prot"] == 0).sum()),
        "common_support_strata": int(len(common)),
        "common_support_games": int(sub_cs["game_id"].nunique()),
        "common_support_prot_tickets": int(sub_cs.loc[sub_cs.prot == 1, "ticket_id"].nunique()),
        "common_support_ctrl_tickets": int(sub_cs.loc[sub_cs.prot == 0, "ticket_id"].nunique()),
        "endpoints": {},
    }
    pd_tab = leg_clean[leg_clean.prot == 1].groupby("et_date").agg(
        n=("y", "size"), tickets=("ticket_id", "nunique"), ask=("fill_price", "mean"),
        hit=("y", "mean"), roi=("roi", "mean")).reset_index()
    res["protected_date_table"] = pd_tab.to_dict(orient="records")
    for ep_name, col in (("fee_adjusted_roi", "roi"), ("hit_minus_ask", "hit_minus_ask"),
                         ("fee_adjusted_profit", "profit"), ("realized_logwealth_b001", "logw_real")):
        y_ = sub_cs[col].values
        bd = boot_strata_diff(y_, sub_cs["prot"].values, sub_cs["stratum"].values, sub_cs["et_date"].values, B=B_BOOT, seed=SEED + 1)
        bg = boot_strata_diff(y_, sub_cs["prot"].values, sub_cs["stratum"].values, sub_cs["game_id"].values, B=B_BOOT, seed=SEED + 2)
        raw = boot_mean_diff(sub_cs[col].values, sub_cs["prot"].values, sub_cs["et_date"].values, B=B_BOOT, seed=SEED + 3)
        res["primary"]["endpoints"][ep_name] = dict(
            matched_point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"], p_pos_date=bd["p_pos"],
            ci_game=bg["ci"], p_game=bg["p_two"], p_pos_game=bg["p_pos"],
            n=bd["n"], nprot=bd.get("nprot"), strata=bd.get("strata"),
            raw_diff=raw["point"], raw_ci_date=raw["ci"], raw_p_date=raw["p_two"])
        led.add("primary", f"P1_prot_minus_ctrl_{ep_name}", bd["point"],
                n=bd["n"], dates=int(sub_cs["et_date"].nunique()), p=bd["p_two"],
                ci_date=bd["ci"], p_date=bd["p_two"], ci_game=bg["ci"], p_game=bg["p_two"],
                note="common-support strata matched (et_date, base_series, 5c ask band); weights=protected count")
    # sensitivity: gross protection scalar value upper bound (+ up to F1H_EXIT_RATE * ask)
    cost = sub_cs["cost"].values
    y_adj = sub_cs["y"].values + np.where(sub_cs["prot"].values == 1, F1H_EXIT_RATE * sub_cs["fill_price"].values, 0.0)
    roi_adj = (y_adj - cost) / cost
    bd = boot_strata_diff(roi_adj, sub_cs["prot"].values, sub_cs["stratum"].values, sub_cs["et_date"].values, B=B_BOOT, seed=SEED + 4)
    bg = boot_strata_diff(roi_adj, sub_cs["prot"].values, sub_cs["stratum"].values, sub_cs["game_id"].values, B=B_BOOT, seed=SEED + 5)
    res["primary"]["protection_scalar_sensitivity"] = dict(
        f1h_exit_rate=F1H_EXIT_RATE, matched_point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"],
        ci_game=bg["ci"], p_game=bg["p_two"])
    led.add("primary", "P1_prot_minus_ctrl_roi_with_1H_scalar_upperbound", bd["point"],
            n=bd["n"], dates=int(sub_cs["et_date"].nunique()), p=bd["p_two"],
            ci_date=bd["ci"], p_date=bd["p_two"], ci_game=bg["ci"], p_game=bg["p_two"],
            note="adds 1.173% * ask upper-bound protection value to protected legs; still fee-adjusted")

    # ---------- S1 exact-leg paired PROT vs STD ----------
    lc = leg_clean.copy()
    lc["key"] = lc["base_series"].astype(str) + "|" + lc["rest"].astype(str)
    kp = set(lc.loc[lc.prot == 1, "key"])
    kn = set(lc.loc[lc.prot == 0, "key"])
    common_keys = kp & kn
    pair = lc[lc["key"].isin(common_keys)].groupby(["key", "prot"]).agg(
        n=("y", "size"), y=("y", "mean"), ask=("fill_price", "mean"),
        et_date=("et_date", "first"), game_or_event=("game_or_event", "first"),
        game_date_et=("game_date_et", "first")).reset_index()
    pv = pair.pivot(index="key", columns="prot", values=["y", "ask", "et_date", "game_date_et", "game_or_event"])
    pv.columns = [f"{a}_{b}" for a, b in pv.columns]
    pv = pv.dropna(subset=["ask_0", "ask_1"])
    pv["ask_diff"] = pv["ask_1"] - pv["ask_0"]
    pv["y_diff"] = pv["y_1"] - pv["y_0"]
    pv["cost0"] = pv["ask_0"] + fee_exact(pv["ask_0"].values)
    pv["cost1"] = pv["ask_1"] + fee_exact(pv["ask_1"].values)
    pv["roi0"] = (pv["y_0"] - pv["cost0"]) / pv["cost0"]
    pv["roi1"] = (pv["y_1"] - pv["cost1"]) / pv["cost1"]
    pv["roi_diff"] = pv["roi1"] - pv["roi0"]
    pv["cluster_date"] = pv["et_date_1"]
    pv["cluster_game"] = pv["game_date_et_1"].astype(str) + "|" + pv["game_or_event_1"].astype(str)
    pv = pv.reset_index()
    s1 = {"n_keys": int(len(pv)), "dates": int(pv["cluster_date"].nunique()),
          "games": int(pv["cluster_game"].nunique()),
          "mean_ask_prot": float(pv["ask_1"].mean()), "mean_ask_std": float(pv["ask_0"].mean()),
          "keys_y_identical": float(np.mean(pv["y_1"] == pv["y_0"]))}
    for nm, col in (("ask_surcharge", "ask_diff"), ("roi_diff", "roi_diff"), ("y_diff", "y_diff")):
        bd = boot_paired(pv[col].values, pv["cluster_date"].values, B=B_BOOT, seed=SEED + 10)
        bg = boot_paired(pv[col].values, pv["cluster_game"].values, B=B_BOOT, seed=SEED + 11)
        s1[nm] = dict(point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"],
                      ci_game=bg["ci"], p_game=bg["p_two"])
        led.add("S1_exact_pairs", f"S1_{nm}", bd["point"], n=len(pv),
                dates=int(pv["cluster_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"],
                p_date=bd["p_two"], ci_game=bg["ci"], p_game=bg["p_two"],
                note="paired same base_series+rest (identical leg) PROT minus STD, 73 keys")
    # protection breakeven: surcharge vs 1.173% * p0 (p0 proxy = std ask)
    pv["prot_value_ub"] = F1H_EXIT_RATE * pv["ask_0"]
    pv["surcharge_minus_value"] = pv["ask_diff"] - pv["prot_value_ub"]
    bd = boot_paired(pv["surcharge_minus_value"].values, pv["cluster_date"].values, B=B_BOOT, seed=SEED + 12)
    s1["surcharge_minus_1H_value"] = dict(point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"])
    led.add("S1_exact_pairs", "S1_surcharge_minus_1H_protection_value", bd["point"], n=len(pv),
            dates=int(pv["cluster_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"],
            note="ask surcharge minus 1.173%*std_ask upper-bound protection value")
    res["s1_exact_pairs"] = s1

    # ---------- S2 ticket exact non-protected leg-set groups ----------
    exp2 = exp_raw.copy()
    exp2["fill_price"] = pd.to_numeric(exp2["fill_price"], errors="coerce")
    exp2["legkey"] = exp2["market_or_ticker"].astype(str) + "|" + exp2["side"].astype(str)
    tset = {}
    for t, gg in exp2.groupby("ticket_id"):
        tset[t] = (frozenset(gg.loc[gg["is_protected"] == "no", "legkey"]),
                   frozenset(gg.loc[gg["is_protected"] == "yes", "legkey"]),
                   gg)
    groups = defaultdict(list)
    for t, (np_, pp_, gg) in tset.items():
        if len(np_) > 0:
            groups[np_].append(t)
    pair_rows = []
    ask_map_by_ticket = {t: gg.set_index("legkey")["fill_price"].to_dict() for t, (_, _, gg) in tset.items()}
    for k, v in groups.items():
        if len(v) < 2:
            continue
        for a in v:
            for b in v:
                if a == b:
                    continue
                pa, pb = tset[a][1], tset[b][1]
                if pa < pb:  # strict subset: b adds protected legs
                    added = pb - pa
                    asks = ask_map_by_ticket[b]
                    prod_1over = float(np.prod([1.0 / asks[x] for x in added if x in asks and asks[x] and asks[x] > 0])) if added else np.nan
                    ta = tk.loc[a] if a in tk.index else None
                    tb = tk.loc[b] if b in tk.index else None
                    def gv(row, col):
                        if row is None or col not in row or pd.isna(row[col]):
                            return None
                        return float(row[col])
                    pm_a, pm_b = gv(ta, "posted_mult"), gv(tb, "posted_mult")
                    fm_a, fm_b = gv(ta, "fill_mult"), gv(tb, "fill_mult")
                    pair_rows.append(dict(
                        base_ticket=a, big_ticket=b, base_tag=str(a).split("-")[-1],
                        big_tag=str(b).split("-")[-1],
                        base_target=gv(ta, "target_multiple"), big_target=gv(tb, "target_multiple"),
                        base_legs=int(len(tset[a][0]) + len(tset[a][1])),
                        big_legs=int(len(tset[b][0]) + len(tset[b][1])),
                        added_prot_legs=int(len(added)),
                        added_ask_mean=float(np.mean([asks[x] for x in added if x in asks])) if added else None,
                        prod_1over_added=prod_1over,
                        posted_ratio=(pm_b / pm_a) if (pm_a and pm_b) else None,
                        ratio_over_product=((pm_b / pm_a) / prod_1over) if (pm_a and pm_b and prod_1over) else None,
                        fill_ratio=(fm_b / fm_a) if (fm_a and fm_b) else None,
                        fill_to_posted_change=((fm_b / pm_b) / (fm_a / pm_a)) if (fm_a and fm_b and pm_a and pm_b) else None,
                        base_fill_mult=fm_a, big_fill_mult=fm_b,
                        base_posted=pm_a, big_posted=pm_b,
                        base_won=gv(ta, "won"), big_won=gv(tb, "won"),
                        et_date=str(tb["et_date"]) if tb is not None else None,
                    ))
    res["s2_ticket_exact_groups"] = dict(n_nested_pairs=len(pair_rows), pairs=pair_rows[:40])
    if pair_rows:
        rr = [r["ratio_over_product"] for r in pair_rows if r["ratio_over_product"] is not None]
        fr = [r["fill_ratio"] for r in pair_rows if r["fill_ratio"] is not None]
        ch = [r["fill_to_posted_change"] for r in pair_rows if r["fill_to_posted_change"] is not None]
        res["s2_ticket_exact_groups"]["posted_ratio_over_product_median"] = float(np.median(rr)) if rr else None
        res["s2_ticket_exact_groups"]["fill_ratio_median"] = float(np.median(fr)) if fr else None
        res["s2_ticket_exact_groups"]["fill_ratio_lt1_share"] = float(np.mean([x < 1 for x in fr])) if fr else None
        res["s2_ticket_exact_groups"]["fill_to_posted_change_median"] = float(np.median(ch)) if ch else None
        res["s2_ticket_exact_groups"]["fill_to_posted_change_lt1_share"] = float(np.mean([x < 1 for x in ch])) if ch else None
        res["s2_ticket_exact_groups"]["n_pairs_with_both_prices"] = int(len(ch)) if ch else 0

    # ---------- S5 WF leg calibration model ----------
    wf = wf_predict_legs(leg, protected=True, min_train=300, min_prior_dates=2)
    oos = wf[(wf["y"].notna()) & (wf["fold"] != "no_oos") & (wf["p_model"].notna())].copy()
    oos["brier"] = (oos["p_model"] - oos["y"]) ** 2
    oos["brier_ask"] = (oos["fill_price"] - oos["y"]) ** 2
    oos["brier_base"] = (oos["p_model_noprot"] - oos["y"]) ** 2
    ok_close = oos[oos["closing_market_price"].notna()].copy()
    s5 = {
        "n_oos": int(len(oos)), "dates_oos": int(oos["et_date"].nunique()),
        "games_oos": int(oos["game_id"].nunique()),
        "protected_oos": int((oos["prot"] == 1).sum()),
        "fold_counts": oos["fold"].value_counts().to_dict(),
        "model_vs_ask": paired_loss_contrast(oos["p_model"].values, oos["fill_price"].values,
                                             oos["y"].values, oos["et_date"].values, oos["game_id"].values,
                                             B=B_BOOT, seed=SEED + 20),
        "model_vs_base_noprot": paired_loss_contrast(oos["p_model"].values, oos["p_model_noprot"].values,
                                                     oos["y"].values, oos["et_date"].values, oos["game_id"].values,
                                                     B=B_BOOT, seed=SEED + 21),
        "n_with_close": int(len(ok_close)),
    }
    if len(ok_close) >= 50:
        s5["model_vs_close"] = paired_loss_contrast(
            ok_close["p_model"].values, ok_close["closing_market_price"].values,
            ok_close["y"].values, ok_close["et_date"].values, ok_close["game_id"].values,
            B=B_BOOT, seed=SEED + 22)
    s5["protected_specific"] = {}
    for nm, mask in (
        ("all", pd.Series(True, index=oos.index)),
        ("prot_only", oos["prot"] == 1),
        ("nonprot_only", oos["prot"] == 0),
        ("high_ask_ge085", oos["fill_price"] >= 0.85),
        ("prot_high_ask_ge085", (oos["prot"] == 1) & (oos["fill_price"] >= 0.85)),
    ):
        s5["protected_specific"][nm] = roi_summary(oos, mask.values)
        r = s5["protected_specific"][nm]
        if r["n"] > 0:
            led.add("S5_wf_rules", f"S5_roi_{nm}", r["roi_cap"], n=r["n"], dates=r["dates"],
                    p=r["p_date"], ci_date=r["ci_date"], p_date=r["p_date"], ci_game=r["ci_game"], p_game=r["p_game"])
    # model EV rule
    oos["cost"] = oos["fill_price"] + fee_exact(oos["fill_price"].values)
    oos["profit"] = oos["y"] - oos["cost"]
    oos["roi"] = oos["profit"] / oos["cost"]
    mask_ev = (oos["p_model"] - oos["cost"]).values > 0
    s5["protected_specific"]["model_ev_pos"] = roi_summary(oos, mask_ev)
    r = s5["protected_specific"]["model_ev_pos"]
    if r["n"] > 0:
        led.add("S5_wf_rules", "S5_roi_model_ev_pos", r["roi_cap"], n=r["n"], dates=r["dates"],
                p=r["p_date"], ci_date=r["ci_date"], p_date=r["p_date"], ci_game=r["ci_game"], p_game=r["p_game"])
    # fold direction for prot rule
    prot_oos = oos[oos["prot"] == 1]
    fold_roi = {}
    for f, gg in prot_oos.groupby("fold"):
        fold_roi[str(f)] = dict(n=int(len(gg)), roi_cap=float(gg["profit"].sum() / gg["cost"].sum()),
                                dates=int(gg["et_date"].nunique()))
    s5["prot_rule_fold_roi"] = fold_roi
    # price+date-matched placebo for PROT rule
    ctrl_pool = oos[oos["prot"] == 0].copy()
    placebo_roi = []
    placebo_keys = []
    if len(prot_oos) > 0 and len(ctrl_pool) > 0:
        rng = np.random.default_rng(SEED + 31)
        by_date_ctrl = {d: gg for d, gg in ctrl_pool.groupby("et_date")}
        for _, row in prot_oos.iterrows():
            pool = by_date_ctrl.get(row["et_date"])
            if pool is None or len(pool) == 0:
                pool = ctrl_pool
            idx = int(np.argmin(np.abs(pool["fill_price"].values - row["fill_price"])))
            pr = pool.iloc[idx]
            placebo_roi.append(float(pr["roi"]))
            placebo_keys.append((row["et_date"], row["game_id"]))
        po = np.array(placebo_roi)
        diff = prot_oos["roi"].values - po
        s5["prot_placebo"] = dict(
            n=int(len(diff)),
            prot_roi_mean=float(prot_oos["roi"].mean()),
            placebo_roi_mean=float(po.mean()),
            diff_mean=float(diff.mean()),
            diff_ci_date=boot_paired(diff, prot_oos["et_date"].values, B=B_BOOT, seed=SEED + 32)["ci"],
            diff_p_date=boot_paired(diff, prot_oos["et_date"].values, B=B_BOOT, seed=SEED + 32)["p_two"],
            diff_ci_game=boot_paired(diff, prot_oos["game_id"].values, B=B_BOOT, seed=SEED + 33)["ci"],
            diff_p_game=boot_paired(diff, prot_oos["game_id"].values, B=B_BOOT, seed=SEED + 33)["p_two"],
        )
        led.add("S5_wf_rules", "S5_prot_rule_vs_price_date_placebo_diff",
                s5["prot_placebo"]["diff_mean"], n=s5["prot_placebo"]["n"],
                dates=int(oos["et_date"].nunique()), p=s5["prot_placebo"]["diff_p_date"],
                ci_date=s5["prot_placebo"]["diff_ci_date"], p_date=s5["prot_placebo"]["diff_p_date"],
                ci_game=s5["prot_placebo"]["diff_ci_game"], p_game=s5["prot_placebo"]["diff_p_game"])
    res["s5_wf_model"] = s5
    # ledger for model calibration contrasts
    for nm in ("model_vs_ask", "model_vs_base_noprot", "model_vs_close"):
        if nm in s5:
            for met in ("brier", "logloss"):
                c = s5[nm][met]
                led.add("S5_wf_model", f"S5_{nm}_{met}", c["point"], n=c["n"],
                        dates=int(s5["dates_oos"]), p=c["p_date"], ci_date=c["ci_date"], p_date=c["p_date"],
                        ci_game=c["ci_game"], p_game=c["p_game"])

    # ---------- S3/S4 ticket-level analyses ----------
    t = tk.reset_index()
    t3 = t[t["posted_mult"].notna() & t["fill_mult"].notna() & t["complete_ex"]]
    t3 = t3[t3["n_legs"].notna() & (t3["n_legs"] > 0)].copy()
    # attach ticket model probability p_joint = product of WF leg model probabilities
    wf_leg = wf[["ticket_id", "fill_price", "p_model", "prot", "et_date", "y"]].dropna(subset=["fill_price"]).copy()
    wf_leg["logp"] = np.log(np.clip(wf_leg["p_model"].fillna(wf_leg["fill_price"]), 1e-4, 1 - 1e-4))
    pj = wf_leg.groupby("ticket_id").agg(logp_sum=("logp", "sum"),
                                          n_legs_pred=("logp", "size"),
                                          pred_date=("et_date", "first")).reset_index()
    pj["p_joint"] = np.exp(np.clip(pj["logp_sum"], -700.0, 0.0))
    pj = pj[["ticket_id", "p_joint", "n_legs_pred", "pred_date"]]
    t = t.merge(pj, on="ticket_id", how="left")
    t["p_joint"] = t["p_joint"].clip(1e-12, 1 - 1e-12)
    b = 0.01
    t["exp_logw_ticket"] = t["p_joint"] * np.log(1.0 - b + b * t["m_ceil_ticket"].fillna(np.nan)) + \
                           (1.0 - t["p_joint"]) * np.log(1.0 - b)
    # realized ticket logw with mandated fee multiple and with recorded fill multiple
    t["real_logw_ceil"] = np.where(t["won"].notna() & t["m_ceil_ticket"].notna(),
                                   np.where(t["won"] == 1,
                                            np.log(1.0 - b + b * t["m_ceil_ticket"]),
                                            np.log(1.0 - b)), np.nan)
    t["real_logw_fill"] = np.where(t["won"].notna() & t["fill_mult"].notna(),
                                   np.where(t["won"] == 1,
                                            np.log(1.0 - b + b * t["fill_mult"]),
                                            np.log(1.0 - b)), np.nan)
    t["posted_x_pjoint"] = t["posted_mult"] * t["p_joint"]
    t["log_posted_x_pjoint"] = np.log(t["posted_x_pjoint"])
    t["ticket_roi_ceil"] = np.where(t["won"].notna() & t["cost_ceil_ticket"].notna(),
                                    (t["won"] - t["cost_ceil_ticket"]) / t["cost_ceil_ticket"], np.nan)
    t["ticket_roi_realfee"] = np.where(t["won"].notna() & t["fill_mult"].notna(),
                                       (t["won"] * t["fill_mult"] - 1.0), np.nan)  # profit per $ risked (all-in)
    t["game_cluster"] = t["et_date"].astype(str) + "|" + t["first_game"].astype(str)
    t3 = t[t["posted_mult"].notna() & t["fill_mult"].notna() & t["complete_ex"] &
           t["n_legs"].notna() & (t["n_legs"] > 0)].copy()
    t3["prot_any"] = (t3["nprot"] > 0).astype(int)
    t3["log_n"] = np.log(t3["n_legs"].astype(float))
    t3["log_target"] = np.log(t3["target_multiple"].fillna(t3["target_multiple"].median()).clip(lower=1.0))
    t3["same_game_share"] = t3["same_game_pair_share"].fillna(0.0)
    # regression log(fill/posted) ~ prot_share + controls
    def ols_cluster(df, ycol, xcols, cluster_col, B=400, seed=SEED + 40):
        dd = df.dropna(subset=[ycol] + xcols + [cluster_col]).copy()
        if len(dd) < 20:
            return None
        X = np.column_stack([np.ones(len(dd))] + [dd[c].astype(float).values for c in xcols])
        yv = dd[ycol].astype(float).values
        beta = np.linalg.pinv(X.T @ X) @ (X.T @ yv)
        cl = pd.factorize(pd.Series(dd[cluster_col].astype(str)))[0]
        ncl = int(cl.max()) + 1
        rng = np.random.default_rng(seed)
        boots = []
        for _ in range(B):
            idx = rng.integers(0, ncl, ncl)
            # multiplicities
            mult = np.bincount(idx, minlength=ncl).astype(float)
            w = mult[cl]
            XtW = X.T * w
            try:
                bb = np.linalg.pinv(XtW @ X) @ (XtW @ yv)
            except Exception:
                continue
            boots.append(bb)
        boots = np.array(boots)
        out = {}
        for i, c in enumerate(["intercept"] + xcols):
            out[c] = dict(coef=float(beta[i]),
                          ci=[float(np.percentile(boots[:, i], 2.5)), float(np.percentile(boots[:, i], 97.5))] if len(boots) else [None, None],
                          se=float(np.std(boots[:, i])) if len(boots) else None)
            if len(boots):
                p = float(min(1.0, 2.0 * min(np.mean(boots[:, i] <= 0), np.mean(boots[:, i] >= 0) + 1.0 / (B + 1))))
                out[c]["p_two"] = p
        out["_n"] = int(len(dd))
        out["_clusters"] = int(ncl)
        return out

    s3 = {}
    for ycol in ("fill_over_posted", "prefee_over_posted"):
        est = ols_cluster(t3, ycol, ["prot_share", "log_n", "same_game_share", "log_target"], "et_date")
        est_g = ols_cluster(t3, ycol, ["prot_share", "log_n", "same_game_share", "log_target"], "game_cluster")
        s3[f"reg_{ycol}_date"] = est
        s3[f"reg_{ycol}_game"] = est_g
        if est is not None:
            for c in ("prot_share", "log_n", "same_game_share", "log_target"):
                if c in est:
                    led.add("S3_ticket", f"S3_{ycol}_{c}_date", est[c]["coef"], n=est["_n"],
                            dates=int(t3["et_date"].nunique()), p=est[c].get("p_two"),
                            ci_date=est[c]["ci"], p_date=est[c].get("p_two"),
                            ci_game=est_g[c]["ci"] if est_g and c in est_g else None,
                            p_game=est_g[c].get("p_two") if est_g and c in est_g else None)
    # logistic-ish linear probability for ticket win
    estw = ols_cluster(t3, "won", ["prot_any", "log_n", "same_game_share", "log_target"], "et_date")
    estwg = ols_cluster(t3, "won", ["prot_any", "log_n", "same_game_share", "log_target"], "game_cluster")
    s3["reg_won_prot_any_date"] = estw
    s3["reg_won_prot_any_game"] = estwg
    if estw and "prot_any" in estw:
        led.add("S3_ticket", "S3_won_prot_any_date", estw["prot_any"]["coef"], n=estw["_n"],
                dates=int(t3["et_date"].nunique()), p=estw["prot_any"].get("p_two"),
                ci_date=estw["prot_any"]["ci"], p_date=estw["prot_any"].get("p_two"))
    # raw + matched comparisons for tickets
    t3["log_prod_np"] = np.log(t3["prod_ask_nonprot"].clip(lower=1e-12))
    t3["log_n_np"] = np.log1p(t3["n_nonprot"].fillna(0))
    t3["log_ng_np"] = np.log1p(t3["n_games_nonprot"].fillna(0))
    match_cols = ["log_n_np", "log_prod_np", "log_ng_np", "same_game_share"]
    # standardized using all tickets
    mu = t3[match_cols].mean()
    sd = t3[match_cols].std().replace(0, 1.0)
    for c in match_cols:
        t3[c + "_z"] = (t3[c] - mu[c]) / sd[c]
    zc = [c + "_z" for c in match_cols]
    prott = t3[t3["nprot"] > 0].copy()
    ctrlt = t3[t3["nprot"] == 0].copy()
    matched_rows = []
    used = set()
    for idx, row in prott.iterrows():
        pool = ctrlt[ctrlt["et_date"] == row["et_date"]]
        if len(pool) == 0:
            pool = ctrlt
        d2 = ((pool[zc].values - row[zc].values.astype(float)) ** 2).sum(axis=1)
        j = int(np.argmin(d2))
        c = pool.iloc[j]
        matched_rows.append(dict(treat_ticket=idx, ctrl_ticket=c.name, et_date=row["et_date"],
                                 diff_fill_over_posted=row["fill_over_posted"] - c["fill_over_posted"],
                                 diff_prefee_over_posted=row["prefee_over_posted"] - c["prefee_over_posted"],
                                 diff_exp_logw=row["exp_logw_ticket"] - c["exp_logw_ticket"] if pd.notna(row["exp_logw_ticket"]) and pd.notna(c["exp_logw_ticket"]) else np.nan,
                                 diff_log_posted_x_pjoint=row["log_posted_x_pjoint"] - c["log_posted_x_pjoint"] if pd.notna(row["log_posted_x_pjoint"]) and pd.notna(c["log_posted_x_pjoint"]) else np.nan,
                                 diff_real_logw_ceil=row["real_logw_ceil"] - c["real_logw_ceil"] if pd.notna(row["real_logw_ceil"]) and pd.notna(c["real_logw_ceil"]) else np.nan,
                                 diff_ticket_roi_realfee=row["ticket_roi_realfee"] - c["ticket_roi_realfee"] if pd.notna(row["ticket_roi_realfee"]) and pd.notna(c["ticket_roi_realfee"]) else np.nan,
                                 treat_fill_mult=row["fill_mult"], ctrl_fill_mult=c["fill_mult"],
                                 treat_posted=row["posted_mult"], ctrl_posted=c["posted_mult"],
                                 treat_nprot=row["nprot"], ctrl_nprot=c["nprot"]))
    mdf = pd.DataFrame(matched_rows)
    s3["matched_tickets"] = {"n_protected_tickets": int(len(prott)), "n_control_tickets": int(len(ctrlt)),
                             "n_matched": int(len(mdf)),
                             "n_distinct_controls": int(mdf["ctrl_ticket"].nunique()) if len(mdf) else 0,
                             "dates_protected": int(prott["et_date"].nunique()),
                             "dates_controls": int(ctrlt["et_date"].nunique())}
    for nm, col in (("fill_over_posted", "diff_fill_over_posted"),
                    ("prefee_over_posted", "diff_prefee_over_posted"),
                    ("exp_logw_b001", "diff_exp_logw"),
                    ("log_posted_x_pjoint", "diff_log_posted_x_pjoint"),
                    ("real_logw_b001_ceil", "diff_real_logw_ceil"),
                    ("ticket_roi_realfee", "diff_ticket_roi_realfee")):
        v = mdf[col].dropna().values if len(mdf) else np.array([])
        if len(v) >= 10:
            cl = mdf.loc[mdf[col].notna(), "et_date"].values
            bd = boot_paired(v, cl, B=B_BOOT, seed=SEED + 50)
            # game cluster: use treat ticket first_game
            clg = [str(x) for x in mdf.loc[mdf[col].notna(), "et_date"].astype(str) + "|pair"]
            bg = boot_paired(v, clg, B=B_BOOT, seed=SEED + 51)
            s3["matched_tickets"][nm] = dict(point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"],
                                             ci_game=bg["ci"], p_game=bg["p_two"], n=int(len(v)))
            led.add("S3_ticket", f"S3_matched_diff_{nm}", bd["point"], n=int(len(v)),
                    dates=int(prott["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"],
                    p_date=bd["p_two"], ci_game=bg["ci"], p_game=bg["p_two"],
                    note="protected ticket minus same-ET-date nearest non-protected-structure ticket")
    # raw ticket comparisons
    s3["raw_protected_vs_control"] = {}
    for nm, col in (("fill_over_posted", "fill_over_posted"), ("prefee_over_posted", "prefee_over_posted"),
                    ("exp_logw_b001", "exp_logw_ticket"), ("real_logw_b001_ceil", "real_logw_ceil"),
                    ("real_logw_b001_fill", "real_logw_fill"), ("ticket_roi_realfee", "ticket_roi_realfee"),
                    ("won", "won")):
        dd = t3.dropna(subset=[col])
        bd = boot_mean_diff(dd[col].values, dd["prot_any"].values, dd["et_date"].values, B=B_BOOT, seed=SEED + 60)
        bg = boot_mean_diff(dd[col].values, dd["prot_any"].values, dd["game_cluster"].values, B=B_BOOT, seed=SEED + 61)
        s3["raw_protected_vs_control"][nm] = dict(
            point=bd["point"], ci_date=bd["ci"], p_date=bd["p_two"],
            ci_game=bg["ci"], p_game=bg["p_two"], n=bd["n"],
            prot_mean=float(dd.loc[dd.prot_any == 1, col].mean()) if (dd.prot_any == 1).any() else None,
            ctrl_mean=float(dd.loc[dd.prot_any == 0, col].mean()) if (dd.prot_any == 0).any() else None)
        led.add("S3_ticket", f"S3_raw_diff_{nm}", bd["point"], n=bd["n"],
                dates=int(dd["et_date"].nunique()), p=bd["p_two"], ci_date=bd["ci"], p_date=bd["p_two"],
                ci_game=bg["ci"], p_game=bg["p_two"])
    res["s3_tickets"] = s3
    res["s4_tickets"] = {
        "n_tickets_posted_fill_complete": int(len(t3)),
        "n_protected": int((t3["nprot"] > 0).sum()),
        "n_control": int((t3["nprot"] == 0).sum()),
        "dates": int(t3["et_date"].nunique()),
        "log_posted_x_pjoint_prot_mean": float(t3.loc[t3.nprot > 0, "log_posted_x_pjoint"].mean()) if (t3.nprot > 0).any() else None,
        "log_posted_x_pjoint_ctrl_mean": float(t3.loc[t3.nprot == 0, "log_posted_x_pjoint"].mean()) if (t3.nprot == 0).any() else None,
    }

    # ---------- S6 F3 Design B execution check ----------
    f3 = pd.read_parquet(F3_PARQUET)
    f3["et_date"] = f3["et_date"].astype(str)
    f3["hit"] = pd.to_numeric(f3["hit"], errors="coerce")
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["mid"] = pd.to_numeric(f3["mid"], errors="coerce")
    f3["spread"] = pd.to_numeric(f3["spread"], errors="coerce")
    f3["model_p"] = pd.to_numeric(f3["model_p"], errors="coerce")
    qfiles = len(list(QUOTE_LOG_DIR.glob("*.parquet"))) if QUOTE_LOG_DIR.exists() else 0
    rlines = sum(1 for _ in open(RESULTS_JSONL)) if RESULTS_JSONL.exists() else 0
    f3c = f3[(f3["hit"].notna()) & f3["ask"].notna() & (f3["ask"] > 0) & (f3["ask"] < 1) &
             (~f3["et_date"].isin(HOLDOUT))].copy()
    if f3c["spread"].notna().any():
        f3c = f3c[(f3c["spread"].isna()) | (f3c["spread"] <= 0.05)]
    f3c["spread_check"] = f3c["spread"].notna()
    f3c["series_has_prot"] = f3c["series"].astype(str).str.contains("PROT")
    f3c["fee"] = fee_exact(f3c["ask"].values)
    f3c["cost"] = f3c["ask"] + f3c["fee"]
    f3c["profit"] = f3c["hit"] - f3c["cost"]
    f3c["roi"] = f3c["profit"] / f3c["cost"]
    f3c["game_id"] = f3c["game_key"].astype(str) + "|" + f3c["sport"].astype(str)
    f3c["y"] = f3c["hit"]
    f3c["fill_price"] = f3c["ask"]
    s6 = {
        "f3_rows_raw": int(len(f3)), "f3_rows_valid": int(len(f3c)),
        "f3_dates": int(f3c["et_date"].nunique()), "f3_games": int(f3c["game_id"].nunique()),
        "quote_time_log_files": qfiles, "results_jsonl_lines": rlines,
        "coverage_gate_15_dates_23k_legs": bool(f3c["et_date"].nunique() >= 15 and len(f3c) >= 23000),
        "series_prot_rows": int(f3c["series_has_prot"].sum()),
        "series_list": sorted(f3c["series"].dropna().unique().tolist()),
        "has_kalshi_mid": bool(f3c["mid"].notna().any()),
        "has_b1_close": False,
        "b1_close_note": "F3 derived panel has no B1_market_close column; quote_time_log carries Kalshi quotes only",
        "folds": {}, "rules": {},
    }
    split = json.load(open(SPLIT_B))
    folds = split["designs"]["B"]["folds"]
    f3_preds = []
    for fdef in folds:
        tr = f3c[(f3c["et_date"] >= fdef["train_start"]) & (f3c["et_date"] <= fdef["train_end"])]
        te = f3c[(f3c["et_date"] >= fdef["test_start"]) & (f3c["et_date"] <= fdef["test_end"])].copy()
        if len(tr) < 100 or len(te) < 50:
            s6["folds"][f"fold{fdef['fold']}"] = dict(train_n=int(len(tr)), test_n=int(len(te)), note="insufficient rows")
            continue
        def build_x(dd, series_cat, sports_cat):
            x = [logit(dd["ask"].values)]
            for s in sports_cat:
                x.append((dd["sport"].astype(str).values == s).astype(float))
            for c in series_cat:
                x.append((dd["series"].astype(str).values == c).astype(float))
            mp = dd["model_p"].values.astype(float)
            miss = ~np.isfinite(mp)
            cols = x + [np.log(np.clip(np.where(miss, dd["ask"].values, mp), 1e-4, 1 - 1e-4)) - logit(np.clip(dd["ask"].values, 1e-4, 1 - 1e-4)),
                        miss.astype(float)]
            return np.column_stack(cols)
        series_cat = sorted(tr["series"].dropna().unique().tolist())
        sports_cat = sorted(tr["sport"].dropna().unique().tolist())
        Xtr = build_x(tr, series_cat, sports_cat)
        Xte = build_x(te, series_cat, sports_cat)
        mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
        sd = np.where((sd < 1e-9) | ~np.isfinite(sd), 1.0, sd)
        w = fit_logistic((Xtr - mu) / sd, tr["hit"].values, l2=1.0)
        te["p_model"] = predict_logistic(w, (Xte - mu) / sd)
        te["fold"] = f"f3_fold{fdef['fold']}"
        f3_preds.append(te)
        bm, lm = loss_metrics(te["p_model"].values, te["hit"].values)
        bmid, lmid = loss_metrics(te["mid"].fillna(te["ask"]).values, te["hit"].values)
        bask, lask = loss_metrics(te["ask"].values, te["hit"].values)
        c_mid = paired_loss_contrast(te["p_model"].values, te["mid"].fillna(te["ask"]).values,
                                     te["hit"].values, te["et_date"].values, te["game_id"].values, B=400, seed=SEED + 70)
        c_ask = paired_loss_contrast(te["p_model"].values, te["ask"].values,
                                     te["hit"].values, te["et_date"].values, te["game_id"].values, B=400, seed=SEED + 71)
        s6["folds"][f"fold{fdef['fold']}"] = dict(
            train_n=int(len(tr)), test_n=int(len(te)), train_dates=sorted(tr["et_date"].unique().tolist())[:1] + sorted(tr["et_date"].unique().tolist())[-1:],
            test_dates=sorted(te["et_date"].unique().tolist()),
            test_dates_n=int(te["et_date"].nunique()),
            brier_model=bm, brier_mid=bmid, brier_ask=bask,
            logloss_model=lm, logloss_mid=lmid, logloss_ask=lask,
            d_brier_vs_mid=c_mid["brier"], d_logloss_vs_mid=c_mid["logloss"],
            d_brier_vs_ask=c_ask["brier"], d_logloss_vs_ask=c_ask["logloss"])
        for met in ("brier", "logloss"):
            led.add("S6_f3", f"S6_fold{fdef['fold']}_vs_mid_{met}", c_mid[met]["point"], n=int(len(te)),
                    dates=int(te["et_date"].nunique()), p=c_mid[met]["p_date"],
                    ci_date=c_mid[met]["ci_date"], p_date=c_mid[met]["p_date"],
                    ci_game=c_mid[met]["ci_game"], p_game=c_mid[met]["p_game"])
    if f3_preds:
        f3o = pd.concat(f3_preds, ignore_index=True)
        s6["oos_n"] = int(len(f3o)); s6["oos_dates"] = int(f3o["et_date"].nunique())
        for nm, mask in (("all", pd.Series(True, index=f3o.index)),
                         ("ask_ge_085", f3o["ask"] >= 0.85),
                         ("ask_ge_090", f3o["ask"] >= 0.90),
                         ("ask_085_095", (f3o["ask"] >= 0.85) & (f3o["ask"] < 0.95)),
                         ("ask_lt_080", f3o["ask"] < 0.80)):
            r = roi_summary(f3o, mask.values, )
            s6["rules"][nm] = r
            if r["n"] > 0:
                led.add("S6_f3", f"S6_roi_{nm}", r["roi_cap"], n=r["n"], dates=r["dates"], p=r["p_date"],
                        ci_date=r["ci_date"], p_date=r["p_date"], ci_game=r["ci_game"], p_game=r["p_game"])
        ev_mask = (f3o["p_model"] - f3o["cost"]).values > 0
        r = roi_summary(f3o, ev_mask)
        s6["rules"]["model_ev_pos"] = r
        if r["n"] > 0:
            led.add("S6_f3", "S6_roi_model_ev_pos", r["roi_cap"], n=r["n"], dates=r["dates"], p=r["p_date"],
                    ci_date=r["ci_date"], p_date=r["p_date"], ci_game=r["ci_game"], p_game=r["p_game"])
    res["s6_f3"] = s6

    # ---------- S7 historical full-season WF ----------
    hcols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair", "hit", "price_source"]
    hd = pd.read_parquet(FS_PARLAY, columns=hcols)
    hd = hd[hd["price_source"] == "consensus_main"].copy()
    hd["et_date"] = hd["date"].astype(str).str[:10]
    hd["sport_l"] = hd["sport"].astype(str).str.lower()
    hd["ask"] = pd.to_numeric(hd["ask"], errors="coerce")
    hd["fair"] = pd.to_numeric(hd["fair"], errors="coerce")
    hd["line"] = pd.to_numeric(hd["line"], errors="coerce")
    hd["hit"] = pd.to_numeric(hd["hit"], errors="coerce")
    hd = hd[hd["ask"].notna() & hd["fair"].notna() & hd["hit"].notna() &
            (hd["ask"] > 0) & (hd["ask"] < 1) & (~hd["et_date"].isin(HOLDOUT))].copy()
    hd["fee"] = fee_exact(hd["ask"].values)
    hd["cost"] = hd["ask"] + hd["fee"]
    hd["profit"] = hd["hit"] - hd["cost"]
    hd["roi"] = hd["profit"] / hd["cost"]
    hd["game_id"] = hd["gid"].astype(str)
    s7 = {"rows": int(len(hd)), "seasons": hd["season"].value_counts().to_dict(),
          "sports": hd["sport"].value_counts().to_dict(), "folds": {},
          "has_b1_close": False, "note": "no *PROT series in historical real-vig data; B1_market_close unavailable locally"}
    hd_hi = hd[hd["ask"] >= 0.80]
    s7["high_ask_ge080"] = dict(n=int(len(hd_hi)), seasons=hd_hi["season"].value_counts().to_dict(),
                                hit=float(hd_hi["hit"].mean()) if len(hd_hi) else None,
                                ask_mean=float(hd_hi["ask"].mean()) if len(hd_hi) else None,
                                fair_mean=float(hd_hi["fair"].mean()) if len(hd_hi) else None,
                                roi_mean=float(hd_hi["roi"].mean()) if len(hd_hi) else None)
    for fname, tr_seasons, te_season in (("H1_2024-25", ["2023-24"], "2024-25"),
                                         ("H2_2025-26", ["2023-24", "2024-25"], "2025-26")):
        tr = hd[hd["season"].isin(tr_seasons)]
        te = hd[hd["season"] == te_season].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        def build_xh(dd):
            x = [logit(dd["ask"].values), logit(dd["fair"].values), dd["line"].fillna(0).values / 10.0]
            for m in sorted(tr["market"].dropna().unique()):
                x.append((dd["market"].astype(str).values == m).astype(float))
            x.append((dd["side"].astype(str).values == "NO").astype(float))
            return np.column_stack(x)
        Xtr = build_xh(tr)
        Xte = build_xh(te)
        mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
        sd = np.where((sd < 1e-9) | ~np.isfinite(sd), 1.0, sd)
        w = fit_logistic((Xtr - mu) / sd, tr["hit"].values, l2=1.0)
        te["p_model"] = predict_logistic(w, (Xte - mu) / sd)
        cm = paired_loss_contrast(te["p_model"].values, te["fair"].values, te["hit"].values,
                                  te["et_date"].values, te["game_id"].values, B=400, seed=SEED + 80)
        ca = paired_loss_contrast(te["p_model"].values, te["ask"].values, te["hit"].values,
                                  te["et_date"].values, te["game_id"].values, B=400, seed=SEED + 81)
        te["y"] = te["hit"]
        te["fill_price"] = te["ask"]
        te["game_id"] = te["game_id"].astype(str)
        r_all = roi_summary(te.assign(cost=te["cost"]), pd.Series(True, index=te.index))
        r_hi = roi_summary(te.assign(cost=te["cost"]), (te["ask"] >= 0.80).values)
        s7["folds"][fname] = dict(
            train_seasons=tr_seasons, test_season=te_season,
            train_n=int(len(tr)), test_n=int(len(te)),
            test_dates=int(te["et_date"].nunique()), test_games=int(te["game_id"].nunique()),
            model_vs_fair=cm, model_vs_ask=ca,
            roi_all=r_all, roi_high_ask=r_hi,
            hit=float(te["hit"].mean()))
        for met in ("brier", "logloss"):
            led.add("S7_historical", f"S7_{fname}_vs_fair_{met}", cm[met]["point"], n=int(len(te)),
                    dates=int(te["et_date"].nunique()), p=cm[met]["p_date"],
                    ci_date=cm[met]["ci_date"], p_date=cm[met]["p_date"],
                    ci_game=cm[met]["ci_game"], p_game=cm[met]["p_game"])
        led.add("S7_historical", f"S7_{fname}_roi_high_ask_ge080", r_hi["roi_cap"], n=r_hi["n"],
                dates=r_hi["dates"], p=r_hi["p_date"], ci_date=r_hi["ci_date"], p_date=r_hi["p_date"],
                ci_game=r_hi["ci_game"], p_game=r_hi["p_game"])
    res["s7_historical"] = s7

    # ---------- feature discovery ----------
    disc = {}
    disc_sources = {}

    def wf_candidate_real(df, cand, label, B=B_FEAT):
        dd = df[df[cand].notna() & df["y"].notna() & df["fill_price"].notna() &
                (df["fill_price"] > 0) & (df["fill_price"] < 1)].copy()
        dd = dd.sort_values("game_date_et").reset_index(drop=True)
        dates = sorted(dd["game_date_et"].dropna().unique())
        rows_pred = []
        for dt_ in dates:
            trm = dd["game_date_et"].values < dt_
            tem = dd["game_date_et"].values == dt_
            if trm.sum() < 200 or dd.loc[trm, "game_date_et"].nunique() < 2 or tem.sum() == 0:
                continue
            tr, te = dd[trm], dd[tem]
            def build(d, use_cand):
                x = [logit(d["fill_price"].values), d["prot"].values.astype(float)]
                for s in sorted(dd["sport_l"].dropna().unique()):
                    x.append((d["sport_l"].values == s).astype(float))
                for ser in dd["base_series"].value_counts().head(8).index:
                    x.append((d["base_series"].values == ser).astype(float))
                if use_cand:
                    x.append(d[cand].values.astype(float))
                return np.column_stack(x)
            Xtr, Xte = build(tr, False), build(te, False)
            mu, sd = Xtr.mean(axis=0), Xtr.std(axis=0)
            sd = np.where((sd < 1e-9) | ~np.isfinite(sd), 1.0, sd)
            w0 = fit_logistic((Xtr - mu) / sd, tr["y"].values, l2=1.0)
            p0 = predict_logistic(w0, (Xte - mu) / sd)
            Xtr1, Xte1 = build(tr, True), build(te, True)
            mu1, sd1 = Xtr1.mean(axis=0), Xtr1.std(axis=0)
            sd1 = np.where((sd1 < 1e-9) | ~np.isfinite(sd1), 1.0, sd1)
            w1 = fit_logistic((Xtr1 - mu1) / sd1, tr["y"].values, l2=1.0)
            p1 = predict_logistic(w1, (Xte1 - mu1) / sd1)
            rows_pred.append(pd.DataFrame(dict(ticket_id=te["ticket_id"].values,
                                               y=te["y"].values, p0=p0, p1=p1,
                                               et_date=te["game_date_et"].values,
                                               game_id=te["game_id"].values)))
        if not rows_pred:
            return dict(panel="real_legs_pbp", n=0, dates=0, note="no WF OOS rows")
        o = pd.concat(rows_pred, ignore_index=True)
        c = paired_loss_contrast(o["p1"].values, o["p0"].values, o["y"].values,
                                 o["et_date"].values, o["game_id"].values, B=B, seed=SEED + 90)
        out = dict(panel="real_legs_pbp", n=int(len(o)), dates=int(o["et_date"].nunique()),
                   games=int(o["game_id"].nunique()),
                   delta_brier=c["brier"]["point"], p_brier=c["brier"]["p_date"],
                   ci_brier_date=c["brier"]["ci_date"], p_brier_game=c["brier"]["p_game"],
                   delta_logloss=c["logloss"]["point"], p_logloss=c["logloss"]["p_date"],
                   ci_logloss_date=c["logloss"]["ci_date"], p_logloss_game=c["logloss"]["p_game"])
        for met in ("brier", "logloss"):
            led.add("feature_discovery", f"feat_{label}_{met}", c[met]["point"], n=int(len(o)),
                    dates=int(o["et_date"].nunique()), p=c[met]["p_date"],
                    ci_date=c[met]["ci_date"], p_date=c[met]["p_date"],
                    ci_game=c[met]["ci_game"], p_game=c[met]["p_game"])
        return out

    # NBA PBP features (Dec 20-26 only)
    try:
        nb = pd.read_parquet(PBP / "nba_player_box.parquet")
        nb["slate_date_et"] = nb["slate_date_et"].astype(str)
        nb["pname"] = nb["player_name"].astype(str).str.lower().str.strip()
        # per date-player aggregates
        nbx = nb.groupby(["slate_date_et", "pname"]).agg(
            minutes=("minutes_box", "mean"), q4=("q4_minutes", "mean"),
            tpa=("tpa", "sum"), fga=("fga", "sum"), usage=("usage_proxy_per_min", "mean"),
            team3=("tpa", "sum"), teamfga=("fga", "sum")).reset_index()
        # expanding prior means (strictly earlier date) per player
        def prior_mean(nbx, key, col, min_periods=1):
            s = nbx.sort_values("slate_date_et")
            g = s.groupby(key)[col]
            prior = g.cumsum().shift(1) / g.cumcount().replace(0, np.nan)
            s = s.copy()
            s[col + "_prior"] = prior
            return s
        nbx = prior_mean(nbx, "pname", "minutes")
        nbx = prior_mean(nbx, "pname", "q4")
        nbx = prior_mean(nbx, "pname", "usage")
        nbx["q4_share"] = nbx["q4"] / nbx["minutes"].replace(0, np.nan)
        nbx = prior_mean(nbx, "pname", "q4_share")
        # team aggregates per date
        nbt = nb.groupby(["slate_date_et", "team_abbrev"]).agg(tpa=("tpa", "sum"), fga=("fga", "sum")).reset_index()
        nbt["tpa_rate"] = nbt["tpa"] / nbt["fga"].replace(0, np.nan)
        nbt = nbt.sort_values("slate_date_et")
        nbt["tpa_rate_prior"] = nbt.groupby("team_abbrev")["tpa_rate"].transform(lambda x: x.cumsum().shift(1) / x.cumcount().replace(0, np.nan))
        # join to real NBA legs
        def parse_nba_name(desc):
            if not isinstance(desc, str):
                return None
            return desc.split(":")[0].strip().lower()

        dnb = leg.copy()
        dnb = dnb[dnb["sport_l"] == "nba"].copy()
        dnb["pname"] = dnb["selection_desc"].map(parse_nba_name)
        # team abbrev from ticker: after second dash first 3 chars of player token (e.g. BKNEDEMIN8-5)
        def parse_team(tk_):
            parts = str(tk_).split("-")
            if len(parts) >= 3 and len(parts[2]) >= 3:
                return parts[2][:3].upper()
            return None

        dnb["team_abbrev"] = dnb["market_or_ticker"].map(parse_team)
        nbx = nbx.drop_duplicates(subset=["slate_date_et", "pname"])
        nbj = dnb.merge(nbx[["slate_date_et", "pname", "minutes_prior", "q4_share_prior", "usage_prior"]],
                        left_on=["game_date_et", "pname"], right_on=["slate_date_et", "pname"], how="left")
        nbj = nbj.merge(nbt[["slate_date_et", "team_abbrev", "tpa_rate_prior"]].rename(columns={"slate_date_et": "gd2"}),
                        left_on=["game_date_et", "team_abbrev"], right_on=["gd2", "team_abbrev"], how="left")
        disc_sources["pbp_nba_prior_minutes_3"] = dict(
            source="research/feature_mart/pbp/nba_player_box.parquet", columns="slate_date_et, player_name, minutes_box",
            join="game_date_et (ticker ET game date) + player_name from selection_desc; strictly earlier dates",
            matched_rows=int(nbj["minutes_prior"].notna().sum()))
        disc_sources["pbp_nba_prior_usage_proxy_3"] = dict(
            source="research/feature_mart/pbp/nba_player_box.parquet", columns="slate_date_et, player_name, usage_proxy_per_min",
            join="same", matched_rows=int(nbj["usage_prior"].notna().sum()))
        disc_sources["pbp_nba_prior_q4_share_3"] = dict(
            source="research/feature_mart/pbp/nba_player_box.parquet", columns="slate_date_et, player_name, q4_minutes, minutes_box",
            join="same", matched_rows=int(nbj["q4_share_prior"].notna().sum()))
        disc_sources["pbp_nba_team_prior_tpa_rate_3"] = dict(
            source="research/feature_mart/pbp/nba_player_box.parquet", columns="slate_date_et, team_abbrev, tpa, fga",
            join="game_date_et + ticker team abbrev; strictly earlier team dates",
            matched_rows=int(nbj["tpa_rate_prior"].notna().sum()))
        for cand, col in (("pbp_nba_prior_minutes_3", "minutes_prior"),
                          ("pbp_nba_prior_usage_proxy_3", "usage_prior"),
                          ("pbp_nba_prior_q4_share_3", "q4_share_prior"),
                          ("pbp_nba_team_prior_tpa_rate_3", "tpa_rate_prior")):
            d2 = nbj.copy()
            d2[cand] = d2[col]
            disc[cand] = wf_candidate_real(d2, cand, cand)
    except Exception as e:
        disc["pbp_nba_error"] = f"{type(e).__name__}: {e}"

    # NFL PBP features
    try:
        o = pd.read_parquet(PBP / "nfl_opportunity.parquet")
        o["game_date"] = o["game_date"].astype(str)
        o["pname"] = o["player"].astype(str).str.lower().str.strip()
        o["target_share_g"] = o["targets"] / o["team_pass_attempts"].replace(0, np.nan)
        og = o.groupby(["game_date", "pname"]).agg(
            targets=("targets", "mean"), redzone=("red_zone_targets", "mean"),
            target_share_g=("target_share_g", "mean")).reset_index()
        og = og.sort_values("game_date")
        for c in ("targets", "redzone", "target_share_g"):
            g = og.groupby("pname")[c]
            og[c + "_prior5"] = g.transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
        sn = pd.read_parquet(PBP / "nfl_snaps.parquet")
        sn["game_date"] = sn["game_date"].astype(str)
        sn["pname"] = sn["player"].astype(str).str.lower().str.strip()
        sg = sn.groupby(["game_date", "pname"]).agg(off_pct=("offense_pct", "mean")).reset_index().sort_values("game_date")
        sg["off_pct_prior5"] = sg.groupby("pname")["off_pct"].transform(lambda x: x.shift(1).rolling(5, min_periods=1).mean())
        to = pd.read_parquet(PBP / "nfl_team_opportunity.parquet")
        to["game_date"] = to["game_date"].astype(str)
        tg = to.groupby(["game_date", "team"]).agg(pass_oe=("team_pass_oe", "mean")).reset_index().sort_values("game_date")
        tg["pass_oe_prior3"] = tg.groupby("team")["pass_oe"].transform(lambda x: x.shift(1).rolling(3, min_periods=1).mean())
        # real NFL legs
        dnf = leg[leg["sport_l"] == "nfl"].copy()

        def parse_nfl_name(desc):
            if not isinstance(desc, str):
                return None
            s = desc.replace("NOT:", "").split(":")[0]
            s = re.sub(r"\(protected\)", "", s, flags=re.I).strip().lower()
            return s

        dnf["pname"] = dnf["selection_desc"].map(parse_nfl_name)
        # team from ticker player token: e.g. CARTMCMILLAN4-3 -> first 3 = CAR
        def parse_nfl_team(tk_):
            parts = str(tk_).split("-")
            if len(parts) >= 3 and len(parts[2]) >= 3:
                return parts[2][:3].upper()
            return None

        dnf["team"] = dnf["market_or_ticker"].map(parse_nfl_team)
        nfj = dnf.merge(og, left_on=["game_date_et", "pname"], right_on=["game_date", "pname"], how="left")
        nfj = nfj.merge(sg[["game_date", "pname", "off_pct_prior5"]],
                        left_on=["game_date_et", "pname"], right_on=["game_date", "pname"], how="left", suffixes=("", "_sn"))
        nfj = nfj.merge(tg[["game_date", "team", "pass_oe_prior3"]],
                        left_on=["game_date_et", "team"], right_on=["game_date", "team"], how="left", suffixes=("", "_tg"))
        disc_sources["pbp_nfl_prior_targets_5"] = dict(
            source="research/feature_mart/pbp/nfl_opportunity.parquet", columns="game_date, player, targets",
            join="game_date_et (ticker ET game date) + player name from selection_desc; prior 5 strictly earlier games",
            matched_rows=int(nfj["targets_prior5"].notna().sum()))
        disc_sources["pbp_nfl_prior_target_share_5"] = dict(
            source="research/feature_mart/pbp/nfl_opportunity.parquet", columns="game_date, player, targets, team_pass_attempts",
            join="same", matched_rows=int(nfj["target_share_g_prior5"].notna().sum()))
        disc_sources["pbp_nfl_prior_redzone_targets_5"] = dict(
            source="research/feature_mart/pbp/nfl_opportunity.parquet", columns="game_date, player, red_zone_targets",
            join="same", matched_rows=int(nfj["redzone_prior5"].notna().sum()))
        disc_sources["pbp_nfl_prior_snap_pct_5"] = dict(
            source="research/feature_mart/pbp/nfl_snaps.parquet", columns="game_date, player, offense_pct",
            join="same", matched_rows=int(nfj["off_pct_prior5"].notna().sum()))
        disc_sources["pbp_nfl_prior_team_pass_oe_3"] = dict(
            source="research/feature_mart/pbp/nfl_team_opportunity.parquet", columns="game_date, team, team_pass_oe",
            join="game_date_et + ticker team abbreviation; prior 3 strictly earlier games",
            matched_rows=int(nfj["pass_oe_prior3"].notna().sum()))
        for cand, col in (("pbp_nfl_prior_targets_5", "targets_prior5"),
                          ("pbp_nfl_prior_target_share_5", "target_share_g_prior5"),
                          ("pbp_nfl_prior_redzone_targets_5", "redzone_prior5"),
                          ("pbp_nfl_prior_snap_pct_5", "off_pct_prior5"),
                          ("pbp_nfl_prior_team_pass_oe_3", "pass_oe_prior3")):
            d2 = nfj.copy()
            d2[cand] = d2[col]
            disc[cand] = wf_candidate_real(d2, cand, cand)
    except Exception as e:
        disc["pbp_nfl_error"] = f"{type(e).__name__}: {e}"

    # historical odds feature candidates on hist_nba (WF H1/H2)
    try:
        hn = pd.read_parquet(HIST_NBA)
        hn["et_date"] = hn["et_date"].astype(str)
        hn = hn[~hn["et_date"].isin(HOLDOUT)].copy()
        hn["season"] = hn["season"].astype(str)
        disc_sources["odds_fair_dispersion"] = dict(source="fbq984_work/inputs/hist_nba.parquet (prop_lines sport=basketball_nba)", columns="odds_fair_dispersion; verified derived column")
        disc_sources["odds_fair_move"] = dict(source="fbq984_work/inputs/hist_nba.parquet", columns="odds_fair_move")
        disc_sources["odds_vig_late_minus_mean"] = dict(source="fbq984_work/inputs/hist_nba.parquet", columns="odds_vig_late_minus_mean")
        disc_sources["odds_books_all"] = dict(source="fbq984_work/inputs/hist_nba.parquet", columns="odds_books_all")
        for cand in ("odds_fair_dispersion", "odds_fair_move", "odds_vig_late_minus_mean", "odds_books_all"):
            cells = []
            for fname, tr_seasons, te_season in (("H1_2024-25", ["2023-24"], "2024-25"),
                                                 ("H2_2025-26", ["2023-24", "2024-25"], "2025-26")):
                tr = hn[hn["season"].isin(tr_seasons)]
                te = hn[hn["season"] == te_season].copy()
                if len(tr) < 100 or len(te) < 50:
                    continue
                def build_xh(dd, use_cand):
                    x = [logit(dd["ask"].values), logit(dd["model_prob"].fillna(dd["ask"]).values)]
                    for m in sorted(tr["market"].dropna().unique()):
                        x.append((dd["market"].astype(str).values == m).astype(float))
                    x.append((dd["side"].astype(str).values == "NO").astype(float))
                    x.append((dd["line"].fillna(0).values / 10.0))
                    if use_cand:
                        x.append(dd[cand].fillna(dd[cand].median()).values.astype(float))
                    return np.column_stack(x)
                Xtr0 = build_xh(tr, False)
                Xte0 = build_xh(te, False)
                mu0, sd0 = Xtr0.mean(0), Xtr0.std(0)
                sd0 = np.where((sd0 < 1e-9) | ~np.isfinite(sd0), 1.0, sd0)
                w0 = fit_logistic((Xtr0 - mu0) / sd0, tr["y"].values, l2=1.0)
                p0 = predict_logistic(w0, (Xte0 - mu0) / sd0)
                Xtr1 = build_xh(tr, True)
                Xte1 = build_xh(te, True)
                mu1, sd1 = Xtr1.mean(0), Xtr1.std(0)
                sd1 = np.where((sd1 < 1e-9) | ~np.isfinite(sd1), 1.0, sd1)
                w1 = fit_logistic((Xtr1 - mu1) / sd1, tr["y"].values, l2=1.0)
                p1 = predict_logistic(w1, (Xte1 - mu1) / sd1)
                c = paired_loss_contrast(p1, p0, te["y"].values, te["et_date"].values, te["game_id"].values, B=B_FEAT, seed=SEED + 95)
                cells.append(dict(fold=fname, n=int(len(te)), dates=int(te["et_date"].nunique()),
                                  delta_brier=c["brier"]["point"], p_brier=c["brier"]["p_date"],
                                  delta_logloss=c["logloss"]["point"], p_logloss=c["logloss"]["p_date"],
                                  ci_brier_date=c["brier"]["ci_date"], ci_logloss_date=c["logloss"]["ci_date"]))
                for met in ("brier", "logloss"):
                    led.add("feature_discovery", f"feat_{cand}_{fname}_{met}", c[met]["point"],
                            n=int(len(te)), dates=int(te["et_date"].nunique()), p=c[met]["p_date"],
                            ci_date=c[met]["ci_date"], p_date=c[met]["p_date"],
                            ci_game=c[met]["ci_game"], p_game=c[met]["p_game"])
            # pooled fold summary
            if cells:
                disc[cand] = dict(panel="historical_H1H2", folds=cells,
                                  n=sum(x["n"] for x in cells),
                                  delta_brier=float(np.mean([x["delta_brier"] for x in cells])),
                                  delta_logloss=float(np.mean([x["delta_logloss"] for x in cells])),
                                  p_brier=min(x["p_brier"] for x in cells),
                                  p_logloss=min(x["p_logloss"] for x in cells))
    except Exception as e:
        disc["hist_odds_error"] = f"{type(e).__name__}: {e}"

    # extra candidate: prot ask surcharge on exact paired keys
    if len(pv) >= 20:
        med = float(pv["ask_diff"].median())
        hi = pv["ask_diff"] > med
        bd = boot_mean_diff(pv["y_1"].values, hi.astype(float).values, pv["cluster_date"].values, B=B_FEAT, seed=SEED + 99)
        disc["prot_ask_surcharge_high_vs_low"] = dict(
            panel="exact_paired_PROT_keys", n=len(pv), dates=int(pv["cluster_date"].nunique()),
            delta_brier=None, delta_logloss=None,
            delta_hit_high_minus_low=bd["point"], p_hit=bd["p_two"], ci_hit_date=bd["ci"])
        led.add("feature_discovery", "feat_prot_ask_surcharge_high_vs_low_hit", bd["point"],
                n=len(pv), dates=int(pv["cluster_date"].nunique()), p=bd["p_two"],
                ci_date=bd["ci"], p_date=bd["p_two"], note="hit difference on paired keys above vs below median PROT surcharge")

    res["feature_discovery"] = dict(candidates=disc, sources=disc_sources)

    # ---------- frozen evaluator + blind recompute (temp files deleted) ----------
    fsum = {"ran": False}
    try:
        oos_eval = oos.copy()
        if len(oos_eval) >= 50:
            pout = pd.DataFrame({
                "outcome": oos_eval["y"].astype(int).to_numpy(),
                "p_market": np.clip(oos_eval["fill_price"].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
                "p_model": np.clip(oos_eval["p_model"].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
                "date": oos_eval["et_date"].astype(str).to_numpy(),
                "gid": oos_eval["game_id"].astype(str).to_numpy(),
                "split": "test",
            })
            tp = WORK / "_fbq986_tmp_preds.csv"
            tev = WORK / "_fbq986_tmp_eval.json"
            tc = WORK / "_fbq986_tmp_claim.json"
            pout.to_csv(tp, index=False)
            fsum = {"ran": True, "primary_rows": int(len(pout))}
            r = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(tp),
                                "--study-id", "FBQ-986", "--variant-id", "wf_prot_calib_primary",
                                "--family", "fbq986_primary", "--status", "discard",
                                "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                "--no-log", "--out", str(tev)], capture_output=True, text=True)
            fsum["frozen_rc"] = int(r.returncode)
            if tev.exists():
                ev = json.load(open(tev))
                met = ev.get("metrics", {}) if isinstance(ev, dict) else {}
                keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                        "brier_skill_vs_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "p_value_roi_post_fee_le0"]
                fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
                claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                           if fsum["metrics"].get(k) is not None}
                json.dump(claimed, open(tc, "w"))
                r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(tp),
                                     "--claimed", str(tc), "--tol", "0.01", "--min-n", "50",
                                     "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
                                     "--json"], capture_output=True, text=True)
                fsum["blind_rc"] = int(r2.returncode)
                try:
                    fsum["blind_result"] = {k: v for k, v in json.loads(r2.stdout).items()
                                            if k in ("result", "n_recomputed", "comparisons", "notes")}
                except Exception:
                    fsum["blind_result"] = {"raw": r2.stdout[-300:], "stderr": r2.stderr[-200:]}
            for pth in (tp, tev, tc):
                try:
                    pth.unlink()
                except Exception:
                    pass
            fsum["temp_deleted"] = True
    except Exception as e:
        fsum["error"] = f"{type(e).__name__}: {e}"
    res["frozen_evaluator"] = fsum

    # ---------- multiplicity ----------
    res["ledger"] = led.finalize()
    res["ledger_cells"] = led.cells
    # save compact work summary
    with open(WORK / "fbq986_fit_summary.json", "w") as f:
        json.dump(jclean(res), f, indent=1, allow_nan=False)
    print("FIT DONE. primary matched point:", res["primary"]["endpoints"]["fee_adjusted_roi"]["matched_point"],
          "dates:", res["primary"]["common_support_dates"], "n:", res["primary"]["common_support_n"])
    print("S1 ask surcharge:", res["s1_exact_pairs"].get("ask_surcharge"))
    print("S5 model vs ask brier:", res["s5_wf_model"]["model_vs_ask"]["brier"]["point"])
    print("ledger:", res["ledger"])
    return res


# --------------------------------------------------------------------------- #
# REPORT
# --------------------------------------------------------------------------- #
def fval(x, nd=4, pct=False, sign=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    v = float(x) * (100.0 if pct else 1.0)
    s = f"{v:+.{nd}f}%" if pct else f"{v:+.{nd}f}"
    if not sign:
        s = f"{v:.{nd}f}%" if pct else f"{v:.{nd}f}"
    return s


def fp(x):
    if x is None:
        return "NA"
    try:
        x = float(x)
    except Exception:
        return "NA"
    if not math.isfinite(x):
        return "NA"
    return f"{x:.3e}" if (abs(x) < 1e-4 and x != 0) else f"{x:.4f}"


def fci(ci, pct=False, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{100*ci[0]:.{nd}f}%, {100*ci[1]:.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def do_report():
    res = json.load(open(WORK / "fbq986_fit_summary.json"))
    au = res["audit"]
    pr = res["primary"]
    s1 = res["s1_exact_pairs"]
    s3 = res["s3_tickets"]
    s5 = res["s5_wf_model"]
    s6 = res["s6_f3"]
    s7 = res["s7_historical"]
    disc = res["feature_discovery"]["candidates"]
    lsum = res["ledger"]
    cells = res["ledger_cells"]

    # ---------- gates ----------
    p1 = pr["endpoints"]["fee_adjusted_roi"]
    roi_pos = p1["matched_point"] is not None and p1["matched_point"] > 0
    ci_date_pos = p1["ci_date"][0] is not None and p1["ci_date"][0] > 0
    ci_game_pos = p1["ci_game"][0] is not None and p1["ci_game"][0] > 0
    dates_ok = pr["common_support_dates"] >= 15
    n_ok = pr["common_support_prot"] >= 50
    primary_cell = [c for c in cells if c["family"] == "primary" and c["cell"] == "P1_prot_minus_ctrl_fee_adjusted_roi"]
    bh_ok = bool(primary_cell and primary_cell[0]["bh_q"] is not None and primary_cell[0]["bh_q"] <= 0.05 and roi_pos)
    holm_ok = bool(primary_cell and primary_cell[0]["holm_p"] is not None and primary_cell[0]["holm_p"] <= 0.05 and roi_pos)
    # fold direction for protected rule
    folds = s5.get("prot_rule_fold_roi", {})
    fold_rois = [v["roi_cap"] for v in folds.values() if v["n"] > 0]
    fold_pos = bool(len(fold_rois) >= 2 and all(x > 0 for x in fold_rois))
    gas = s5.get("model_vs_ask", {})
    beats_mid_pt = bool(gas.get("brier", {}).get("point", 1) < 0 and gas.get("logloss", {}).get("point", 1) < 0)
    beats_mid_sig = bool(beats_mid_pt and gas["brier"]["p_date"] is not None and gas["brier"]["p_date"] < 0.05
                         and gas["logloss"]["p_date"] is not None and gas["logloss"]["p_date"] < 0.05)
    beats_b1_pt = bool("model_vs_close" in s5 and s5["model_vs_close"]["brier"]["point"] < 0 and s5["model_vs_close"]["logloss"]["point"] < 0)
    beats_b1_sig = bool(beats_b1_pt and s5["model_vs_close"]["brier"]["p_date"] < 0.05 and s5["model_vs_close"]["logloss"]["p_date"] < 0.05)
    placebo = s5.get("prot_placebo", {})
    placebo_ok = bool(placebo.get("diff_mean", -1) > 0 and placebo.get("diff_p_date") is not None and placebo["diff_p_date"] < 0.05)
    edge_checks = {
        "roi_positive": roi_pos,
        "ci_roi_date_lo_positive": ci_date_pos,
        "ci_roi_game_lo_positive": ci_game_pos,
        "n_ge_50": n_ok,
        "dates_ge_15": dates_ok,
        "bh_q_le_0.05": bh_ok,
        "holm_le_0.05": holm_ok,
        "consistent_fold_direction": fold_pos,
        "beats_kalshi_mid_brier_logloss_point": beats_mid_pt,
        "beats_kalshi_mid_brier_logloss_sig": beats_mid_sig,
        "beats_b1_close_brier_logloss_point": beats_b1_pt,
        "beats_b1_close_brier_logloss_sig": beats_b1_sig,
        "beats_price_matched_placebo": placebo_ok,
    }
    # calibration / deployable fix candidate: base+protected improves Brier & logloss both clusters BH/Holm? unlikely
    calib_cells = [c for c in cells if c["cell"] == "S5_model_vs_base_noprot_brier" or c["cell"] == "S5_model_vs_base_noprot_logloss"]
    deployable = False
    for c in calib_cells:
        if c["estimate"] is not None and c["estimate"] < 0 and c["ci_date"] and c["ci_date"][1] < 0 and c["ci_game"] and c["ci_game"][1] < 0 and c["bh_q"] is not None and c["bh_q"] <= 0.05 and c["holm_p"] is not None and c["holm_p"] <= 0.05:
            deployable = True
    edge = bool(all(edge_checks.values()))
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    res["verdict"] = dict(
        classification=verdict, EDGE=edge, DEPLOYABLE_FIX=bool(deployable),
        edge_checks=edge_checks,
        gate_blockers=[
            f"Protected (*PROT) legs occur on only {au['protected_leg_dates_n']} ET dates (<15 EDGE date gate) and in zero F3/historical series",
            "B1_market_close not archived for real combo legs or F3; Kalshi mid unavailable on real ticket legs",
            "posted_mult is mechanically 1/product(side_ask) (verified), so a quote quirk must be in realized protected-leg calibration or actual RFQ fill multiple",
        ],
        preds_kept=False,
    )
    # keys for report
    ep = pr["endpoints"]
    L = []
    a = L.append
    a("# FBQ-986: Protected-leg share in real tickets — does adding safe legs improve the posted multiple per unit risk?")
    a("")
    a(f"Generated: {res['generated_at']}. Research only: no bets, no trading APIs, no SQLite opened, no live/recorder changes, no secrets, no git push/commit. Preregistration written before scoring: `research/freebuff_runs/fbq986_preregistration.json`.")
    a("")
    a(f"## Verdict: {verdict}")
    a("")
    a(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={bool(deployable)}). Confidence: high against a positive protected-leg quote quirk on the evaluated real-ticket panel ({au['protected_legs_clean']:,} protected legs over {au['protected_leg_dates_n']} ET dates; {au['tickets_complete_protected']} complete protected tickets); moderate overall because protected legs are absent from F3 (`quote_time_log`) and from 2023-24..2025-26 historical panels, and the EDGE gate's >=15 ET-date and dual-baseline (B1 close + Kalshi mid) checks cannot be met for *PROT legs with local data.")
    a(f"- **Strongest counterargument first:** Kalshi combo `posted_mult` is mechanically `1 / product(leg side_ask)` (verified on every ticket here with per-leg asks and in FBQ-821 245/245), so adding a protected leg with ask `a` multiplies `posted_mult` by exactly `1/a` — there is no independent quote term to exploit unless protected legs realize hit rates above their asks after fees, or the actual RFQ fill multiple gives protected-heavy tickets a higher multiple than posted. The market already prices the *PROT 1H-exit protection: FBQ-742/Exp332 estimate its value at ~1.06c at p0=0.90 vs a 1.7-1.9c observed *PROT ask surcharge; exact ceil taker fees and the 1-cent fee floor further reduce any edge. On this real-ticket panel protected legs realize **below** their ask and have **worse** fee-adjusted ROI than matched non-protected legs.")
    a("")
    a("## 1. Data audit and guardrails")
    a(f"- **Inputs:** `data/real_kalshi_combos.jsonl` read-only ({au['jsonl_rows']:,} rows, {au['jsonl_unique_tickets']} unique ticket tickers; events {au['jsonl_events']}). `research/claude_handoff/real_ticket_legs_export.csv` ({au['export_legs']:,} legs / {au['export_tickets']} tickets; brief path `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` does not exist — verified fallback used). Field verification: export `is_protected` == *PROT series (0 mismatches); JSON leg `protected` == *PROT series ({au['protected_flag_json_total']} legs, {au['protected_flag_json_mismatch']} mismatches); JSON `leg.protected` set == export `is_protected` set on {au['json_vs_export_protected_set_match']} matched tickets.")
    a(f"- **Leg panel (settled hit/miss, real ask at fill):** {au['legs_clean_hit_miss_with_ask']:,} legs / {au['legs_clean_tickets']} tickets / {au['legs_clean_dates']} ET dates ({au['legs_clean_date_range'][0]}..{au['legs_clean_date_range'][1]}); protected {au['protected_legs_clean']:,} vs non-protected {au['nonprotected_legs_clean']:,}; protected sports {au['protected_leg_sports']}. ET dates converted from UTC `time_placed_utc` to America/New_York; ticker game dates parsed separately as ET game dates; 2026-11-28/29 excluded ({au['nov_28_29_legs_excluded']} legs); void/unfinalized/DNP excluded from hit/miss panels.")
    a(f"- **Ticket panel:** {au['tickets_panel']} tickets; posted_mult {au['tickets_with_posted_mult']}, fill_mult {au['tickets_with_fill_mult']}, both {au['tickets_posted_and_fill']}; complete settled outcomes {au['tickets_complete_outcome']} ({au['tickets_complete_protected']} protected; {au['tickets_complete_wins']} wins). Fixed `fill_mult` (recorded all-in multiple incl. recorded combo fee) recovers pre-fee price via `p*(1+0.07*(1-p)) = 1/fill_mult` (median residual ~0 on rows with recorded pre-fee cost/contracts). Mandated exact ceil fee per contract applied to every gate/ROI number; recorded actual combo fees reported separately.")
    a("- **Guardrails:** exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <=0.05 enforced on F3 (not recorded on real selected ticket legs — limitation); zero `translated_main_fair` rows; no synthetic-ask ROI claim; no maker-ROI claim; no SGP product claim; no SQLite opened; no bets/RFQs/API calls; no live files touched; no existing git-tracked report overwritten.")
    a("")
    a("## 2. Preregistered primary test (matched protected vs non-protected legs)")
    a(f"- **Panel:** ET dates with protected legs ({pr['panel_dates']} dates), NBA/NFL, {pr['panel_n']:,} settled legs ({pr['panel_prot']:,} protected). **Common-support strata** = (ET date, base series family, 5-cent ask band): {pr['common_support_strata']} strata, {pr['common_support_n']:,} legs ({pr['common_support_prot']:,} protected / {pr['common_support_ctrl']:,} control), {pr['common_support_dates']} ET dates, {pr['common_support_games']} games; legs come from {pr['common_support_prot_tickets']} protected tickets and {pr['common_support_ctrl_tickets']} control tickets (effective clusters are much smaller than the leg count). Common support covers 2026-12-21..26 only: on 2026-12-27..29 non-protected legs in this export are team markets (KXNBATEAMTOTAL/KXNBASPREAD) while protected legs are player props, so no within-series/date match exists; 3,113 protected legs on those dates are outside common support.")
    a("")
    a("| protected-leg ET date | legs | tickets | mean ask | hit rate | fee-adj ROI (mean per leg) |")
    a("|---|---:|---:|---:|---:|---:|")
    for r in res.get("protected_date_table", []):
        a(f"| {r['et_date']} | {int(r['n'])} | {int(r['tickets'])} | {fval(r['ask'], 4)} | {fval(r['hit'], 4)} | {fval(r['roi'], 4, pct=True, sign=True)} |")
    a("")
    a("- Date pattern: protected legs were below ask on 2026-12-21/22/23/25/26 and tiny 2026-11-10/27; they were roughly at/above ask on 2026-12-27/28/29 (~0.6pct mean ROI). The preregistered matched test covers the only 5 dates with same-series controls.")
    a("")
    a("| endpoint | matched delta (prot − ctrl) | 95% CI ET-date | p_date | 95% CI game | p_game | raw delta |")
    a("|---|---:|---|---:|---|---:|---:|")
    for nm, key in (("Fee-adjusted ROI per $1", "fee_adjusted_roi"), ("hit − ask", "hit_minus_ask"),
                    ("Fee-adjusted profit per leg", "fee_adjusted_profit"), ("Realized log-wealth b=0.01", "realized_logwealth_b001")):
        e = ep[key]
        a(f"| {nm} | {fval(e['matched_point'], 4, sign=True)} | {fci(e['ci_date'])} | {fp(e['p_date'])} | {fci(e['ci_game'])} | {fp(e['p_game'])} | {fval(e['raw_diff'], 4, sign=True)} |")
    a("")
    sens = pr["protection_scalar_sensitivity"]
    a(f"- **Protection-value sensitivity (upper bound):** crediting the documented 1.173% *PROT 1H-exit scalar refund at the full ask to protected legs changes the matched fee-adjusted ROI delta to {fval(sens['matched_point'], 4, sign=True)} (date CI {fci(sens['ci_date'])}, p={fp(sens['p_date'])}; game CI {fci(sens['ci_game'])}, p={fp(sens['p_game'])}). It remains negative.")
    a(f"- **Reading:** Protected legs do NOT improve the posted multiple per unit risk. Their matched fee-adjusted ROI delta is {fval(ep['fee_adjusted_roi']['matched_point'], 4, pct=True, sign=True)} vs non-protected controls and hit-rate minus ask delta is {fval(ep['hit_minus_ask']['matched_point'], 4, sign=True)}. Because `posted_mult = 1/Πask`, adding a protected leg multiplies the posted multiple by `1/ask` while the true probability rises by `p_hit`; the measured `p_hit/ask` below 1 means the posted multiple rises MORE than the true probability justifies — but in the buyer's **disfavour**, and the 1-cent exact fee floor makes it worse.")
    a("")
    a("## 3. Secondary real-ticket results")
    a("")
    a("### 3.1 Exact same-leg *PROT vs standard pairs")
    a(f"- {s1['n_keys']} keys (identical base series + game + player + line + side present in both *PROT and standard series), {s1['dates']} ET dates, {s1['games']} games; outcomes identical on {s1['keys_y_identical']*100:.1f}% of keys (same event). Mean ask *PROT {fval(s1['mean_ask_prot'], 4)} vs standard {fval(s1['mean_ask_std'], 4)}.")
    a(f"- Paired ask surcharge (PROT − STD): **{fval(s1['ask_surcharge']['point'], 4, sign=True)}** (date CI {fci(s1['ask_surcharge']['ci_date'])}, p={fp(s1['ask_surcharge']['p_date'])}; game CI {fci(s1['ask_surcharge']['ci_game'])}). Paired fee-adjusted ROI difference: {fval(s1['roi_diff']['point'], 4, pct=True, sign=True)} (date CI {fci(s1['roi_diff']['ci_date'], pct=True)}, p={fp(s1['roi_diff']['p_date'])}). Surcharge minus 1H-exit protection upper-bound value: {fval(s1['surcharge_minus_1H_value']['point'], 4, sign=True)} (CI {fci(s1['surcharge_minus_1H_value']['ci_date'])}, p={fp(s1['surcharge_minus_1H_value']['p_date'])}).")
    a("- Same event, same outcome, higher price: the *PROT label costs ~1.5c more per $1 face while the binary outcome is identical. Even crediting the full documented 1H-exit scalar hazard, the surcharge exceeds the protection value.")
    a("")
    a("### 3.2 Tickets matched by non-protected leg structure")
    s2 = res["s2_ticket_exact_groups"]
    a(f"- **Exact non-protected leg-set groups:** {s2['n_nested_pairs']} nested ticket pairs sharing an identical non-protected leg set (from export; {s2.get('n_pairs_with_both_prices', 0)} with both fill multiples). Posted ratio over product(1/ask) of added protected legs median {fval(s2.get('posted_ratio_over_product_median'), 4)} (mechanical identity confirmation); actual fill_mult ratio median {fval(s2.get('fill_ratio_median'), 4)} (fell in {int(round(s2.get('fill_ratio_lt1_share', 0) * s2.get('n_pairs_with_both_prices', 0)))}/{s2.get('n_pairs_with_both_prices', 0)} pairs); **change in fill_mult/posted_mult median {fval(s2.get('fill_to_posted_change_median'), 4)}, below 1 in {int(round(s2.get('fill_to_posted_change_lt1_share', 0) * s2.get('n_pairs_with_both_prices', 0)))}/{s2.get('n_pairs_with_both_prices', 0)} pairs** — the actual fill multiple rose less than the posted multiple in every nested pair with both prices.")
    if s2.get("pairs"):
        a("")
        a("| base ticket → big ticket (ticker tail; target) | legs | added *PROT legs | posted ratio | Π(1/ask added) | fill_mult ratio | fill/posted change |")
        a("|---|---:|---:|---:|---:|---:|---:|")
        for r in s2["pairs"][:12]:
            a(f"| {r['base_tag']} ({fval(r.get('base_target'), 0)}x) → {r['big_tag']} ({fval(r.get('big_target'), 0)}x) | {r['base_legs']}→{r['big_legs']} | {r['added_prot_legs']} | {fval(r['posted_ratio'], 4)} | {fval(r['prod_1over_added'], 4)} | {fval(r['fill_ratio'], 4)} | {fval(r.get('fill_to_posted_change'), 4)} |")
        a("")
        a("- Example: the 99→107 leg nested pair (D28_OPEN 250X → 500X) adds 8 protected legs (asks 0.88-0.89) and raises posted_mult exactly by the product of 1/ask (2.6577 vs 2.6577), but the actual filled all-in multiple **falls** from 400.0x to 158.73x (fill/posted change 0.149). Across the other nested pairs fill/posted also declines (median change 0.64): added protected legs deliver less actual multiple than posted.")
    mt = s3["matched_tickets"]
    a(f"- **Structure-matched tickets (nearest non-protected-structure control on same ET date):** {mt['n_protected_tickets']} protected tickets, {mt['n_control_tickets']} non-protected tickets, {mt['n_matched']} matched pairs ({mt['n_distinct_controls']} distinct controls), {mt['dates_protected']} protected ET dates.")
    a("")
    a("| matched ticket diff (protected − control) | estimate | 95% CI date | p_date | n |")
    a("|---|---:|---|---:|---:|")
    for nm, key in (("fill_mult / posted_mult", "fill_over_posted"), ("pre-fee fill / posted", "prefee_over_posted"),
                    ("expected log-wealth b=0.01", "exp_logw_b001"), ("log(posted_mult × Π p_model)", "log_posted_x_pjoint"),
                    ("realized log-wealth b=0.01 (ceil fee)", "real_logw_b001_ceil"), ("ticket ROI recorded all-in fee", "ticket_roi_realfee")):
        if key in mt:
            e = mt[key]
            a(f"| {nm} | {fval(e['point'], 4, sign=True)} | {fci(e['ci_date'])} | {fp(e['p_date'])} | {e['n']} |")
    a("")
    a("| ticket regression log(fill_mult/posted_mult) | coefficient | 95% CI date | p_date | 95% CI game | p_game |")
    a("|---|---:|---|---:|---|---:|")
    reg = s3.get("reg_fill_over_posted_date") or {}
    regg = s3.get("reg_fill_over_posted_game") or {}
    for c in ("prot_share", "log_n", "same_game_share", "log_target", "intercept"):
        if c in reg:
            a(f"| {c} | {fval(reg[c]['coef'], 4, sign=True)} | {fci(reg[c]['ci'])} | {fp(reg[c].get('p_two'))} | {fci(regg.get(c, {}).get('ci'))} | {fp(regg.get(c, {}).get('p_two'))} |")
    a("")
    a(f"- n={reg.get('_n')} tickets with posted_mult+fill_mult+complete outcome; {s3['raw_protected_vs_control'].get('fill_over_posted', {}).get('n')} rows in raw fill/posted comparison. Raw protected-vs-control fill/posted diff {fval(s3['raw_protected_vs_control']['fill_over_posted']['point'], 4, sign=True)} (p={fp(s3['raw_protected_vs_control']['fill_over_posted']['p_date'])}).")
    a(f"- **Ticket win / expected log-wealth:** complete tickets won {fval(s3['raw_protected_vs_control']['won']['prot_mean'], 4, pct=True)} (protected) vs {fval(s3['raw_protected_vs_control']['won']['ctrl_mean'], 4, pct=True)} (control) raw; realized fee-adjusted ticket ROI (recorded all-in fee) diff {fval(s3['raw_protected_vs_control']['ticket_roi_realfee']['point'], 4, pct=True, sign=True)} (p={fp(s3['raw_protected_vs_control']['ticket_roi_realfee']['p_date'])}).")
    a("")
    a("### 3.3 Walk-forward leg calibration model (OOS)")
    a(f"- Expanding ET-date WF logistic model on {s5['n_oos']:,} OOS legs / {s5['dates_oos']} ET dates / {s5['games_oos']} games ({s5['protected_oos']:,} protected); folds {s5['fold_counts']}. Features: logit(ask), is_protected, ask band, sport, top base-series dummies, model_prob with missing flag; fit strictly on earlier ET dates.")
    for nm, label in (("model_vs_ask", "model − ask"), ("model_vs_base_noprot", "model(+prot) − base(no prot)"), ("model_vs_close", "model − closing price (non-prot subset)")):
        if nm in s5:
            b = s5[nm]["brier"]; l = s5[nm]["logloss"]
            a(f"- **{label}:** ΔBrier {fval(b['point'], 5, sign=True)} (date CI {fci(b['ci_date'], nd=5)}, p={fp(b['p_date'])}; game CI {fci(b['ci_game'], nd=5)}, p={fp(b['p_game'])}); Δlog-loss {fval(l['point'], 5, sign=True)} (date CI {fci(l['ci_date'], nd=5)}, p={fp(l['p_date'])}; game CI {fci(l['ci_game'], nd=5)}, p={fp(l['p_game'])}); n={b['n']}.")
    a(f"- Model beats Kalshi/ask on both Brier and log-loss point estimate: **{beats_mid_pt}** (significant both clusters: {beats_mid_sig}); beats closing price point estimate: **{beats_b1_pt}** (significant: {beats_b1_sig}). B1_market_close is not archived on real ticket legs (closing_market_price covers non-protected legs only); Kalshi mid is not recorded on ticket legs.")
    a("")
    a("| OOS rule (real ask, exact ceil fee) | n | dates | ROI cap-wt | 95% CI date | p_date | 95% CI game | p_game |")
    a("|---|---:|---:|---:|---|---:|---|---:|")
    for nm in ("all", "prot_only", "nonprot_only", "high_ask_ge085", "prot_high_ask_ge085", "model_ev_pos"):
        r = s5["protected_specific"].get(nm)
        if r and r["n"] > 0:
            a(f"| {nm} | {r['n']:,} | {r['dates']} | {fval(r['roi_cap'], 4, pct=True, sign=True)} | {fci(r['ci_date'], pct=True)} | {fp(r['p_date'])} | {fci(r['ci_game'], pct=True)} | {fp(r['p_game'])} |")
    a("")
    a(f"- Protected-rule fold ROI: {json.dumps(folds)}; price+date-matched placebo: PROT ROI mean {fval(s5.get('prot_placebo', {}).get('prot_roi_mean'), 4, pct=True, sign=True)} vs placebo {fval(s5.get('prot_placebo', {}).get('placebo_roi_mean'), 4, pct=True, sign=True)}, diff {fval(s5.get('prot_placebo', {}).get('diff_mean'), 4, pct=True, sign=True)} (date CI {fci(s5.get('prot_placebo', {}).get('diff_ci_date'), pct=True)}, p={fp(s5.get('prot_placebo', {}).get('diff_p_date'))}).")
    a("")
    a("## 4. F3 Dec-2026 Design B secondary execution check")
    a(f"- F3 derived panel from full `quote_time_log` ({s6['quote_time_log_files']} parquet files) + `results.jsonl` ({s6['results_jsonl_lines']:,} lines): {s6['f3_rows_raw']:,} rows, {s6['f3_rows_valid']:,} valid rows / {s6['f3_dates']} ET dates / {s6['f3_games']} games; coverage gate (>=15 dates & >=23k legs) = **{s6['coverage_gate_15_dates_23k_legs']}**. *PROT rows in F3: **{s6['series_prot_rows']}** (series {s6['series_list']}) — protected legs cannot be tested in F3.")
    a(f"- Kalshi mid available: {s6['has_kalshi_mid']}; B1_market_close available: {s6['has_b1_close']} ({s6['b1_close_note']}).")
    a("")
    a("| fold | train n | test n | test dates | Brier model | Brier mid | d Brier vs mid (p_date) | d log-loss vs mid (p_date) |")
    a("|---|---:|---:|---:|---:|---:|---|---|")
    for f, o in s6["folds"].items():
        if "brier_model" in o:
            a(f"| {f} | {o['train_n']:,} | {o['test_n']:,} | {o['test_dates_n']} | {fval(o['brier_model'], 4)} | {fval(o['brier_mid'], 4)} | {fval(o['d_brier_vs_mid']['point'], 5, sign=True)} ({fp(o['d_brier_vs_mid']['p_date'])}) | {fval(o['d_logloss_vs_mid']['point'], 5, sign=True)} ({fp(o['d_logloss_vs_mid']['p_date'])}) |")
    a("")
    a("| F3 OOS rule | n | dates | ROI cap-wt | 95% CI date | p_date | 95% CI game | p_game |")
    a("|---|---:|---:|---:|---|---:|---|---:|")
    for nm, r in s6["rules"].items():
        if r["n"] > 0:
            a(f"| {nm} | {r['n']:,} | {r['dates']} | {fval(r['roi_cap'], 4, pct=True, sign=True)} | {fci(r['ci_date'], pct=True)} | {fp(r['p_date'])} | {fci(r['ci_game'], pct=True)} | {fp(r['p_game'])} |")
    a("")
    a("## 5. Historical full-season walk-forward (real-vig consensus_main, NBA 2023-24..2025-26)")
    a(f"- Rows {s7['rows']:,}; seasons {s7['seasons']}; sports {s7['sports']}; no *PROT series exist historically and B1_market_close is unavailable ({s7['note']}). High-ask (>=0.80) subset: {json.dumps(s7['high_ask_ge080'])}.")
    a("")
    a("| fold | train | test n | dates | games | ΔBrier vs consensus fair (p_date) | Δlog-loss vs fair (p_date) | ROI ask>=0.80 |")
    a("|---|---|---:|---:|---:|---|---|---|")
    for f, o in s7["folds"].items():
        a(f"| {f} | {','.join(o['train_seasons'])} → {o['test_season']} | {o['test_n']:,} | {o['test_dates']} | {o['test_games']} | {fval(o['model_vs_fair']['brier']['point'], 5, sign=True)} ({fp(o['model_vs_fair']['brier']['p_date'])}) | {fval(o['model_vs_fair']['logloss']['point'], 5, sign=True)} ({fp(o['model_vs_fair']['logloss']['p_date'])}) | {fval(o['roi_high_ask']['roi_cap'], 4, pct=True, sign=True)} (n={o['roi_high_ask']['n']}) |")
    a("")
    a("## 6. Mandatory autonomous feature discovery (all cells in BH/Holm)")
    a("")
    a("| candidate | panel | n | dates | ΔBrier | p_brier | Δlog-loss | p_logloss |")
    a("|---|---|---:|---:|---:|---:|---:|---:|")
    for k, o in disc.items():
        if not isinstance(o, dict):
            continue
        a(f"| {k} | {o.get('panel', 'NA')} | {o.get('n', 'NA')} | {o.get('dates', 'NA')} | {fval(o.get('delta_brier'), 5, sign=True)} | {fp(o.get('p_brier'))} | {fval(o.get('delta_logloss'), 5, sign=True)} | {fp(o.get('p_logloss'))} |")
    a("")
    a("- Verified source columns: " + "; ".join(f"`{k}`: {v.get('source')} ({v.get('columns')})" for k, v in res["feature_discovery"]["sources"].items()))
    a("")
    a("## 7. Multiplicity, gates and verdict")
    a(f"- Global ledger: {lsum['n_cells']} cells ({lsum['n_finite_p']} finite p, two-sided date-cluster bootstrap p); BH q<=0.05: {lsum['bh_le_0_05']}; Holm <=0.05: {lsum['holm_le_0_05']}; min BH q={fp(lsum['min_bh_q'])}; min Holm p={fp(lsum['min_holm_p'])}.")
    a("- Gate checks (EDGE requires all): " + ", ".join(f"{k}={v}" for k, v in edge_checks.items()))
    a("- Gate blockers: " + "; ".join(res["verdict"]["gate_blockers"]))
    a(f"- **Verdict detail:** On the common-support panel protected legs show a matched fee-adjusted ROI delta of {fval(ep['fee_adjusted_roi']['matched_point'], 4, pct=True, sign=True)} vs non-protected controls (date CI {fci(ep['fee_adjusted_roi']['ci_date'], pct=True)}, game CI {fci(ep['fee_adjusted_roi']['ci_game'], pct=True)}; 5 ET dates, {pr['common_support_prot_tickets']} protected tickets — date bootstrap has only 5 clusters), hit-rate minus ask {fval(ep['hit_minus_ask']['matched_point'], 4, sign=True)}, and the identical standard leg is ~1.5c cheaper. Adding protected legs raises posted_mult exactly by 1/ask (mechanical) and does not raise the expected multiple per unit risk; across nested tickets actual fill/posted fell in every pair with both prices. In the WF OOS model, is_protected does not improve Brier/log-loss and model-implied rules lose money after exact ceil fees. The practical process note is to prefer the standard series over *PROT when the identical leg is listed (surcharge exceeds 1H-exit value), but that is a routing note, not an ROI edge.")
    a("")
    a("## 8. Frozen evaluator + blind recompute")
    fr = res.get("frozen_evaluator", {})
    a(f"- Frozen evaluator ran={fr.get('ran')} rc={fr.get('frozen_rc')} blind_rc={fr.get('blind_rc')} temp_deleted={fr.get('temp_deleted')}; metrics: {json.dumps(fr.get('metrics', {}))}; blind_result: {json.dumps(fr.get('blind_result', {}))[:600]}")
    a("- OOS predictions CSV is not kept (verdict is not EDGE or DEPLOYABLE FIX); temporary evaluator prediction/claim files were deleted immediately after the run and intermediate panel parquet dumps are not retained.")
    a("")
    a("## 9. Next branches")
    a("1. Collect *PROT + standard quotes in `quote_time_log` (currently PROT series are absent from F3/historical panels) so the >=15 ET-date EDGE gate and dual-baseline calibration checks can be evaluated directly; include the scalar-p0 settlement path in outcomes.")
    a("2. Test the standard-vs-*PROT routing rule (prefer standard series when the identical leg is available, since the *PROT surcharge ~1.5c exceeds the 1H-exit protection value ~1.06c) in a forward shadow log over >=15 new ET dates.")
    a("")
    a("## 10. Artifacts")
    a(f"- Report: `research/freebuff_runs/{STEM}.md`; metrics: `research/freebuff_runs/{STEM}.json`; script: `research/freebuff_runs/{STEM}.py`; preregistration: `research/freebuff_runs/fbq986_preregistration.json`; work summary: `research/freebuff_runs/fbq986_work/fbq986_fit_summary.json`.")
    a("- No git commit/push; no tracked study report overwritten; MASTER_FINDINGS appended once.")
    OUT_MD.write_text("\n".join(L))
    res["artifacts"] = dict(report=str(OUT_MD), metrics=str(OUT_JSON), script=str(BASE / "research/freebuff_runs" / (STEM + ".py")),
                            preregistration=str(PREREG), preds_kept=False,
                            disk_hygiene="Temporary frozen-eval predictions/claims deleted; intermediate panel parquets deleted; only scripts, compact JSON, and markdown remain.")
    OUT_JSON.write_text(json.dumps(jclean(res), indent=1, allow_nan=False) + "\n")
    print("WROTE", OUT_MD, OUT_JSON, "verdict", verdict)

    marker = "### FBQ-986 — Protected-leg share in real tickets: does adding safe legs improve the posted multiple per unit risk?"
    if MASTER.exists():
        summary = [
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={bool(deployable)}); strongest counterargument: posted_mult == 1/product(side_ask) mechanically (8/8 nested exact pairs posted ratio = Π(1/ask), median 1.0000; protected flag mismatches 0 on 6,753 JSON legs), so any quirk must be in protected-leg calibration or actual RFQ fills, while the market already prices *PROT 1H-exit protection (1.06c value vs 1.6c surcharge).",
            f"2. **Primary matched test:** real ticket leg panel {au['legs_clean_hit_miss_with_ask']:,} legs ({au['protected_legs_clean']:,} protected, {au['protected_leg_dates_n']} ET dates); common-support matched (date, base series, 5c ask band) protected-minus-control fee-adjusted ROI {fval(ep['fee_adjusted_roi']['matched_point'], 4, pct=True, sign=True)} (date CI {fci(ep['fee_adjusted_roi']['ci_date'], pct=True)}, game CI {fci(ep['fee_adjusted_roi']['ci_game'], pct=True)}), hit−ask {fval(ep['hit_minus_ask']['matched_point'], 4, sign=True)}, n={pr['common_support_prot']} protected legs / {pr['common_support_dates']} dates; 1H-exit scalar upper-bound sensitivity still negative ({fval(sens['matched_point'], 4, pct=True, sign=True)}).",
            f"3. **Same-leg *PROT vs standard pairs:** n={s1['n_keys']} exact paired keys / {s1['dates']} dates, identical outcomes; PROT ask surcharge {fval(s1['ask_surcharge']['point'], 4, sign=True)} (p={fp(s1['ask_surcharge']['p_date'])}), surcharge minus 1H protection value {fval(s1['surcharge_minus_1H_value']['point'], 4, sign=True)}; nested ticket example D28_OPEN_250X→500X added 8 protected legs: posted ratio 2.6577 = Π(1/ask), actual fill multiple fell 400.0x→158.73x.",
            f"4. **Tickets/WF/F3/historical:** structure-matched ticket diffs fill/posted {fval(mt.get('fill_over_posted', {}).get('point'), 4, sign=True)} (p={fp(mt.get('fill_over_posted', {}).get('p_date'))}), expected log-wealth {fval(mt.get('exp_logw_b001', {}).get('point'), 4, sign=True)}; WF OOS model n={s5['n_oos']:,}/{s5['dates_oos']} dates ΔBrier vs ask {fval(s5['model_vs_ask']['brier']['point'], 5, sign=True)} (p={fp(s5['model_vs_ask']['brier']['p_date'])}), protected rule ROI {fval(s5['protected_specific']['prot_only']['roi_cap'], 4, pct=True, sign=True)}; F3 Design B n={s6.get('oos_n')}/{s6.get('oos_dates')} dates, 0 *PROT series; historical consensus_main H1/H2 model vs fair ΔBrier {fval(s7['folds'].get('H1_2024-25', {}).get('model_vs_fair', {}).get('brier', {}).get('point'), 5, sign=True)} / {fval(s7['folds'].get('H2_2025-26', {}).get('model_vs_fair', {}).get('brier', {}).get('point'), 5, sign=True)}.",
            f"5. **Multiplicity/discovery/guardrails:** ledger {lsum['n_cells']} cells, BH<=0.05 {lsum['bh_le_0_05']}, Holm<=0.05 {lsum['holm_le_0_05']}; {len([k for k in disc if isinstance(disc[k], dict)])} invented candidates (PBP NBA/NFL, historical odds, PROT surcharge) WF-tested (no promotion); translated_main_fair=0, exact ceil fee, ET dates, no SQLite/bets/maker claim, no git commit; artifacts `fbq986_strat_protected_leg_mix_vs_hit_rate_real.{{py,json,md}}` + `fbq986_preregistration.json`, preds CSV not kept.",
        ]
        old = MASTER.read_text()
        lines = old.splitlines()
        idx = next((i for i, l in enumerate(lines) if l.strip() == marker), None)
        if idx is not None:
            j = idx + 1
            while j < len(lines) and not lines[j].startswith("### "):
                j += 1
            new_lines = lines[:idx] + summary + [""] + lines[j:]
            MASTER.write_text("\n".join(new_lines) + ("\n" if old.endswith("\n") else ""))
            print("REPLACED existing FBQ-986 summary in", MASTER)
        else:
            sep = "" if old.endswith("\n") else "\n"
            MASTER.write_text(old + sep + "\n" + "\n".join(summary) + "\n")
            print("APPENDED", MASTER)

    # disk hygiene: delete intermediate panel parquets created during exploration
    for pth in (WORK / "ticket_index_tmp.parquet", WORK / "tickets_merged_tmp.parquet"):
        try:
            pth.unlink()
        except Exception:
            pass
    res["artifacts"] = dict(report=str(OUT_MD), metrics=str(OUT_JSON),
                            script=str(BASE / "research/freebuff_runs" / (STEM + ".py")),
                            preregistration=str(PREREG), preds_kept=False)
    OUT_JSON.write_text(json.dumps(jclean(res), indent=1, allow_nan=False) + "\n")


def main():
    res = do_fit()
    do_report()


if __name__ == "__main__":
    main()
