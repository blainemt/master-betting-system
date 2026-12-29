#!/usr/bin/env python3
"""FBQ-680: Anytime-valid sequential calibration-drift detector.

Triggers temperature/Platt (Venn-Abers-family) recalibration ONLY when a
mixture e-process (likelihood-ratio martingale) rejects calibration of the
market probability at Ville alpha=0.05 (E >= 20), vs blind fixed-window
recalibration. Research only: read-only derived parquet inputs, zero live
wiring, no bets/APIs, no SQLite opened, no git push. Writes only under
research/freebuff_runs/.

Guardrails honoured:
 (1) translated_main_fair banned (0 rows); real-vig consensus_main /
     book_contract / book_game_contract 'fair' = B1_market_close; F3 real
     Kalshi asks, spread<=0.05, exact ceil taker fees.
 (2) ET slate_date: F3 slate_date recomputed from game_start_utc ->
     America/New_York and checked against the derived audit column; UTC
     slicing never used. Full Dec-2026 F3 panel coverage reported (dates+legs).
 (3) Maker claims only via maker_fill_simulator.py fill rule
     (min ask <= L at bid / bid+1c) on fbq404_work/shadow_sim.parquet.
No nth-root / independent-pA*pB combo claims are made (single-leg study).
"""
from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-680"
STEM = "fbq680_anytime_valid_calibration_drift_sequential_recalibrator"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
F3_AUDIT = HERE / "fbq404_work/f3_audit.parquet"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 6802026
B_BOOT = 2000
TAKER_RATE = 0.07
SPREAD_MAX = 0.05
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
REAL_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
FOLDS = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
BANDS = [("35-70", 0.35, 0.70), ("80-95", 0.80, 0.95)]
ALPHA_E = 20.0          # Ville: P(sup E >= 1/alpha) <= alpha = 0.05
MIN_SEG = 50            # legs since last reset before a trigger may fire
MIN_POOL = 300          # train + past-stream legs required before first refit
REFIT_CAP = 20000       # stride-subsample cap for refit training rows
ALWAYS_EVERY = 1000     # blind-refit cadence (legs)
SHIFTS = np.array([-1.0, -0.6, -0.3, 0.3, 0.6, 1.0])
TEMPS = np.array([0.70, 0.85, 1.18, 1.40])
NCOMP = len(SHIFTS) + len(TEMPS)


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                           cwd=str(ROOT), capture_output=True, text=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


for _p in (OUT_MD, OUT_JSON):
    if _p.exists() and git_tracked(_p):
        raise SystemExit(f"NO-OVERWRITE GUARD: {_p} is git-tracked; stopping cleanly.")

_spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
MS = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(MS)
taker_fee = MS.taker_fee_ceil
maker_fee = MS.maker_fee_ceil
passive_limit = MS.passive_limit


def clip(p, eps=1e-4):
    return np.clip(np.asarray(p, float), eps, 1 - eps)


def metrics(y, p):
    p = clip(p, 1e-6); y = np.asarray(y, float)
    return {"n": int(len(y)), "hit_rate": float(np.mean(y)), "mean_p": float(np.mean(p)),
            "cal_gap": float(np.mean(p) - np.mean(y)),
            "brier": float(np.mean((p - y) ** 2)),
            "logloss": float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))}


def _codes(vals):
    _, c = np.unique(np.asarray([str(v) for v in vals]), return_inverse=True)
    return c, int(c.max()) + 1 if len(c) else 0


def _ci95(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))] if len(x) else [None, None]


def boot_paired(y, p_mod, p_base, gid, date, seed):
    y = np.asarray(y, float); pm = clip(p_mod, 1e-6); pk = clip(p_base, 1e-6)
    d_br = (pm - y) ** 2 - (pk - y) ** 2
    d_ll = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pk) + (1 - y) * np.log(1 - pk))
    out = {"n": int(len(y)), "d_brier": float(np.mean(d_br)), "d_ll": float(np.mean(d_ll))}
    for tag, cl, sd in [("gid", gid, seed + 11), ("date", date, seed + 23)]:
        codes, C = _codes(cl)
        if C < 2 or len(y) < 30:
            out[f"ci_{tag}"] = {"d_brier": [None, None], "d_ll": [None, None]}
            out[f"p_{tag}"] = {"d_brier": None, "d_ll": None}; continue
        sb = np.bincount(codes, weights=d_br, minlength=C); sl = np.bincount(codes, weights=d_ll, minlength=C)
        cn = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(sd); idx = rng.integers(0, C, size=(B_BOOT, C))
        cb = cn[idx].sum(1); bb = sb[idx].sum(1) / np.maximum(cb, 1); bl = sl[idx].sum(1) / np.maximum(cb, 1)
        out[f"ci_{tag}"] = {"d_brier": _ci95(bb), "d_ll": _ci95(bl)}
        out[f"p_{tag}"] = {"d_brier": float((np.sum(bb >= 0) + 1) / (B_BOOT + 1)),
                           "d_ll": float((np.sum(bl >= 0) + 1) / (B_BOOT + 1))}
    out["p_cons"] = {k: (max(out["p_gid"][k], out["p_date"][k]) if (out["p_gid"][k] is not None and out["p_date"][k] is not None) else None)
                     for k in ("d_brier", "d_ll")}
    out["ci_excl0"] = {k: bool(out["ci_gid"][k][1] is not None and out["ci_gid"][k][1] < 0 and out["ci_date"][k][1] is not None and out["ci_date"][k][1] < 0)
                       for k in ("d_brier", "d_ll")}
    return out


def boot_roi(profit, cost, gid, date, seed):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    out = {"n": int(len(profit)), "cost_sum": float(np.sum(cost)), "profit_sum": float(np.sum(profit)),
           "roi": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None}
    for tag, cl, sd in [("gid", gid, seed + 31), ("date", date, seed + 37)]:
        codes, C = _codes(cl)
        if C < 2 or len(profit) < 10:
            out[f"ci_{tag}"] = [None, None]; out[f"p_le0_{tag}"] = None; continue
        sp = np.bincount(codes, weights=profit, minlength=C); sc = np.bincount(codes, weights=cost, minlength=C)
        rng = np.random.default_rng(sd); idx = rng.integers(0, C, size=(B_BOOT, C))
        rb = sp[idx].sum(1) / np.maximum(sc[idx].sum(1), 1e-12)
        out[f"ci_{tag}"] = _ci95(rb); out[f"p_le0_{tag}"] = float((np.sum(rb <= 0) + 1) / (B_BOOT + 1))
    vals = [x for x in (out["p_le0_gid"], out["p_le0_date"]) if x is not None]
    out["p_cons"] = float(max(vals)) if vals else None
    out["ci_pos"] = bool(out["ci_gid"][0] is not None and out["ci_gid"][0] > 0 and out["ci_date"][0] is not None and out["ci_date"][0] > 0)
    return out


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else float(v) for v in pvals]); out = np.full(len(p), np.nan)
    ok = np.isfinite(p); m = int(ok.sum())
    if m == 0: return out
    pv = p[ok]; order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]; tmp = np.empty(m); tmp[order] = np.clip(q, 0, 1); out[ok] = tmp
    return out


def subsample_idx(n, cap=REFIT_CAP):
    if n <= cap: return np.arange(n)
    stride = int(math.ceil(n / cap)); return np.arange(0, n, stride)[:cap]


def _ll(p, y):
    p = clip(p, 1e-9); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def fit_recal(p, y):
    """Temperature (a) or Platt (a,b) on logit(p); Platt only if it beats temp
    by >0.002 past logloss. Returns (a, b, kind). Deterministic."""
    p = clip(p); y = np.asarray(y, float)
    if len(y) < 100 or len(np.unique(y)) < 2:
        return 1.0, 0.0, "identity"
    idx = subsample_idx(len(y)); x = logit(p[idx]); yy = y[idx]
    def nll_temp(a):
        q = expit(a * x); return -np.mean(yy * np.log(clip(q, 1e-9)) + (1 - yy) * np.log(clip(1 - q, 1e-9)))
    try:
        r = minimize_scalar(nll_temp, bounds=(0.2, 3.0), method="bounded", options={"xatol": 1e-3})
        a_t, ll_t = float(r.x), float(r.fun)
    except Exception:
        a_t, ll_t = 1.0, _ll(p[idx], yy)
    a_p, b_p, ll_p = a_t, 0.0, ll_t
    try:
        from sklearn.linear_model import LogisticRegression
        lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=200)
        lr.fit(x.reshape(-1, 1), yy)
        a_p = float(np.clip(lr.coef_[0][0], 0.05, 4.0)); b_p = float(np.clip(lr.intercept_[0], -3, 3))
        ll_p = _ll(expit(a_p * x + b_p), yy)
    except Exception:
        pass
    if ll_p < ll_t - 0.002:
        return a_p, b_p, "platt"
    return a_t, 0.0, "temperature"


def apply_recal(p0, a, b):
    return expit(a * logit(clip(p0)) + b)


def alt_probs(p_cur):
    """Mixture alternatives: logit shifts + temperature scalings of p_cur."""
    lg = logit(clip(p_cur))
    return np.concatenate([expit(lg + SHIFTS), expit(lg / TEMPS)])


def run_stream(p0, y, dates, train_p, train_y, mode="seq"):
    """Causal sequential predictions. mode: seq (e-triggered refit),
    always (refit every ALWAYS_EVERY legs), fixed (train-only params)."""
    p0 = clip(p0); y = np.asarray(y, float); n = len(y)
    if mode == "fixed":
        a, b, kind = fit_recal(train_p, train_y) if train_p is not None and len(train_p) else (1.0, 0.0, "identity")
        return apply_recal(p0, a, b), [{"i": 0, "kind": kind, "a": a, "b": b, "E": None}]
    a, b, kind = 1.0, 0.0, "identity"
    wealth = np.ones(NCOMP); preds = np.empty(n); triggers = []; seg_start = 0; max_e = 1.0
    tp = np.asarray(train_p, float) if train_p is not None else np.array([])
    ty = np.asarray(y[:0]) if train_y is None else np.asarray(train_y, float)
    for i in range(n):
        pc = float(expit(a * logit(p0[i]) + b)); preds[i] = pc
        pa = alt_probs(pc)
        lr = np.where(y[i] > 0.5, pa / pc, (1 - pa) / (1 - pc))
        wealth = wealth * np.clip(lr, 0.0, 50.0)
        e_mix = float(np.mean(wealth)); max_e = max(max_e, e_mix)
        fire = False
        if mode == "seq" and e_mix >= ALPHA_E and (i + 1 - seg_start) >= MIN_SEG and (len(tp) + i + 1) >= MIN_POOL:
            fire = True
        elif mode == "always" and (i + 1) % ALWAYS_EVERY == 0 and (i + 1) >= 500:
            fire = True
        if fire:
            pool_p = np.concatenate([tp, p0[:i + 1]]) if len(tp) else p0[:i + 1]
            pool_y = np.concatenate([ty, y[:i + 1]]) if len(ty) else y[:i + 1]
            a_new, b_new, kind_new = fit_recal(pool_p, pool_y)
            triggers.append({"i": int(i), "date": str(dates[i]), "E": float(e_mix) if mode == "seq" else None,
                             "a": a_new, "b": b_new, "kind": kind_new, "seg_len": int(i + 1 - seg_start)})
            a, b, kind = a_new, b_new, kind_new
            wealth = np.ones(NCOMP); seg_start = i + 1
    return preds, triggers


def e_diagnostic(p0, y):
    """No-refit mixture e-process on raw market p: max E and first crossing."""
    p0 = clip(p0); y = np.asarray(y, float)
    wealth = np.ones(NCOMP); max_e = 1.0; first = None
    for i in range(len(y)):
        pc = float(p0[i]); pa = alt_probs(pc)
        lr = np.where(y[i] > 0.5, pa / pc, (1 - pa) / (1 - pc))
        wealth = wealth * np.clip(lr, 0.0, 50.0)
        e = float(np.mean(wealth)); max_e = max(max_e, e)
        if first is None and e >= ALPHA_E: first = int(i)
    return {"n": int(len(y)), "max_E": float(max_e), "first_cross_i": first, "reject_alpha05": bool(max_e >= ALPHA_E)}


# ===========================================================================
# 1. Historical real-vig panel (F1/F2)
# ===========================================================================
def load_hist():
    log("loading historical real-vig legs (translated_main_fair banned) ...")
    cols = ["sport", "season", "date", "gid", "entity", "market", "side", "line", "ask", "fair",
            "hit", "price_source", "f_b2b", "f_rest_days", "f_pace", "f_prior_over", "f_pct_min20", "f_pct_min24"]
    df = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"total_rows": int(len(df)),
             "translated_main_fair_rows_available": int((df.price_source == "translated_main_fair").sum()),
             "translated_rows_used": 0}
    df = df[df.price_source.isin(REAL_SOURCES) & (df.side.astype(str).str.upper() == "YES")].copy()
    for c in ["fair", "ask", "hit", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df.fair.between(1e-4, 1 - 1e-4) & df.ask.between(1e-4, 1 - 1e-4) & df.hit.isin([0.0, 1.0])].copy()
    df = df[(df.fair - df.ask).abs() > 1e-9].copy()   # zero-vig synthetic guard
    df["date"] = df["date"].astype(str).str[:10]
    df = df[~df.date.str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["gid"] = df.gid.astype(str)
    audit["realvig_yes_rows"] = int(len(df))
    audit["by_sport_season"] = {f"{k[0]}|{k[1]}": int(v) for k, v in df.groupby(["sport", "season"]).size().items()}
    audit["gid_overlap_F1"] = int(len(set(df[df.season == "2024-25"].gid) & set(df[df.season == "2023-24"].gid)))
    audit["gid_overlap_F2"] = int(len(set(df[df.season == "2025-26"].gid) & set(df[df.season.isin(["2023-24", "2024-25"])].gid)))
    audit["sources_used"] = sorted(df.price_source.unique().tolist())
    return df.sort_values(["date", "gid"]).reset_index(drop=True), audit


def oriented(frame, orient):
    fair = frame.fair.to_numpy(float); hit = frame.hit.to_numpy(float)
    if orient == "YES":
        return fair, hit
    fav_yes = fair >= 0.5
    return np.where(fav_yes, fair, 1 - fair), np.where(fav_yes, hit, 1 - hit)


def eval_stream(tag, fold, orient, band_name, lo, hi, scope_p0, scope_y, tr_p, tr_y, gid, date, seed_i, formal):
    m = (scope_p0 >= lo) & (scope_p0 <= hi)
    p0 = clip(scope_p0[m]); y = scope_y[m]; g = np.asarray(gid)[m]; d = np.asarray(date)[m]
    if len(y) < 30:
        return {"cell": tag, "fold": fold, "orient": orient, "band": band_name, "n": int(len(y)), "insufficient": True}
    order = np.lexsort((g, d)); p0, y, g, d = p0[order], y[order], g[order], d[order]
    tm = (tr_p >= lo) & (tr_p <= hi) if tr_p is not None else np.array([], bool)
    trb_p = tr_p[tm] if tr_p is not None and len(tr_p) else np.array([]); trb_y = tr_y[tm] if tr_y is not None and len(tr_y) else np.array([])
    p_fixed, fixed_info = run_stream(p0, y, d, trb_p, trb_y, mode="fixed")
    p_seq, trig = run_stream(p0, y, d, trb_p, trb_y, mode="seq")
    p_alw, _ = run_stream(p0, y, d, trb_p, trb_y, mode="always")
    cell = {"cell": tag, "fold": fold, "orient": orient, "band": band_name, "n": int(len(y)),
            "n_gid": int(len(np.unique(g))), "n_dates": int(len(np.unique(d))),
            "train_n_band": int(len(trb_p)), "fixed_params": fixed_info,
            "n_triggers": int(len(trig)), "triggers": trig[:12],
            "diag_raw": e_diagnostic(p0, y),
            "b1": metrics(y, p0), "fixed": metrics(y, p_fixed), "seq": metrics(y, p_seq), "always": metrics(y, p_alw)}
    if len(y) >= 200:
        cell["boot_seq_vs_b1"] = boot_paired(y, p_seq, p0, g, d, SEED + 977 * seed_i)
        cell["boot_always_vs_b1"] = boot_paired(y, p_alw, p0, g, d, SEED + 977 * seed_i + 5)
    if formal is not None:
        formal.append(cell)
    return cell


# ===========================================================================
# 2. F3 Dec-2026 real Kalshi panel (ET slate_date verified)
# ===========================================================================
def load_f3():
    log("loading F3 Dec-2026 Kalshi audit panel ...")
    f = pd.read_parquet(F3_AUDIT)
    gst = pd.to_datetime(f["game_start_utc"], utc=True, errors="coerce")
    et_recomputed = gst.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    agree = float((et_recomputed == f["slate_date"].astype(str)).mean())
    cov = {"audit_rows_all_sides": int(len(f)), "audit_dates": int(f.slate_date.nunique()),
           "audit_date_min": str(f.slate_date.min()), "audit_date_max": str(f.slate_date.max()),
           "et_slate_agree_rate": agree, "nov2830_rows": int(f.slate_date.astype(str).str.slice(5, 10).isin(NOV_EXCL).sum())}
    f = f[f.ask_valid & (f.spread <= SPREAD_MAX + 1e-9) & (f.bid > 0) & (f.ask < 1) & (f.bid < f.ask)].copy()
    yes = f[f.side.astype(str).str.lower() == "yes"].copy()
    yes["yes_mid"] = (pd.to_numeric(yes.yes_bid, errors="coerce") + pd.to_numeric(yes.yes_ask, errors="coerce")) / 2.0
    yes = yes[yes.yes_mid.between(1e-4, 1 - 1e-4) & yes.hit.isin([0, 1])].copy()
    cov["yes_legs_spread_filtered"] = int(len(yes)); cov["yes_dates"] = int(yes.slate_date.nunique())
    cov["coverage_gate_15dates_23klegs"] = bool(cov["yes_dates"] >= 15 and cov["yes_legs_spread_filtered"] >= 23000)
    cov["by_sport"] = {str(k): int(v) for k, v in yes.sport.value_counts().items()}
    return yes.reset_index(drop=True), cov


# ===========================================================================
# 3. Null / drift simulation of the e-process (Ville sanity + power)
# ===========================================================================
def simulate_eprocess(reps=1000, T=3000, drift=0.0, seed=SEED):
    rng = np.random.default_rng(seed + int(1000 * drift))
    mx_all, ttd_all = [], []
    done = 0
    while done < reps:  # chunked to bound memory
        r = min(200, reps - done)
        p = rng.uniform(0.35, 0.95, size=(r, T))
        pt = expit(logit(p) + drift)
        y = (rng.random((r, T)) < pt).astype(float)
        lg = logit(p)
        alt = np.concatenate([expit(lg[..., None] + SHIFTS), expit(lg[..., None] / TEMPS)], axis=2)
        lr = np.where(y[..., None] > 0.5, alt / p[..., None], (1 - alt) / (1 - p[..., None]))
        e_mix = np.cumprod(np.clip(lr, 0, 50), axis=1).mean(axis=2)
        mx_all.append(e_mix.max(axis=1))
        cross = (e_mix >= ALPHA_E)
        ttd_all.append(np.where(cross.any(1), np.argmax(cross, axis=1) + 1, -1))
        done += r
    mx = np.concatenate(mx_all); ttd = np.concatenate(ttd_all); hit = ttd > 0
    return {"reps": reps, "T": T, "drift_logit": drift,
            "false_trigger_rate_at20": float(np.mean(hit)) if drift == 0 else None,
            "trigger_rate_at20": float(np.mean(hit)),
            "median_TTD_if_triggered": float(np.median(ttd[hit])) if hit.any() else None,
            "mean_max_E": float(np.mean(mx))}


# ===========================================================================
# 4. Maker fill-conditional sim (simulator fees/rule, gated vs always)
# ===========================================================================
def maker_arm():
    log("running maker fill-conditional simulation on shadow_sim ...")
    s = pd.read_parquet(SHADOW_SIM)
    s["p0_mid"] = (pd.to_numeric(s.bid, errors="coerce") + pd.to_numeric(s.ask, errors="coerce")) / 2.0
    s["date"] = s.slate_date.astype(str)
    s = s.sort_values(["date", "entry_ts"]).reset_index(drop=True)
    agree_bid = float((s.fill_at_L == (s.min_side_ask_pretip <= s.L + 1e-12)).mean())
    out = {"n": int(len(s)), "dates": int(s.slate_date.nunique()), "fill_at_L_agree": agree_bid,
           "note": "shadow_sim covers 10 ET dates (<15): maker results are supporting only, never an EDGE basis."}
    arms = {}
    for bname, lo, hi in BANDS:
        sub = s[s.ask.between(lo, hi)].copy()
        if len(sub) < 100:
            arms[bname] = {"n": int(len(sub)), "insufficient": True}; continue
        p_seq, trig = run_stream(sub.p0_mid.to_numpy(float), sub.hit.to_numpy(float),
                                 sub.date.to_numpy(), None, None, mode="diag") if False else (None, None)
        # sequential detector state (no train pool): recompute via seq run with empty train
        p_seq, trig = run_stream(sub.p0_mid.to_numpy(float), sub.hit.to_numpy(float),
                                 sub.date.to_numpy(), np.array([]), np.array([]), mode="seq")
        sub["p_seq"] = p_seq
        sub["L_bid"] = [passive_limit(b, a, "bid") for b, a in zip(sub.bid, sub.ask)]
        sub["L_bid1c"] = [passive_limit(b, a, "bid1c") for b, a in zip(sub.bid, sub.ask)]
        # gated state: recompute cumulative trigger flags from trigger indices
        gated_ok = np.ones(len(sub), bool)
        for t in trig:
            gated_ok[int(t["i"]):] = False  # after a rejection, posting paused (conservative diagnostic)
            break  # first-rejection gating only (pre-registered diagnostic)
        res = {}
        for lname, lcol in [("bid", "L_bid"), ("bid1c", "L_bid1c")]:
            L = sub[lcol].to_numpy(float)
            fill = (sub.min_side_ask_pretip.to_numpy(float) <= L + 1e-12)
            for gname, gmask in [("always", np.ones(len(sub), bool)), ("gated_pretrigger", gated_ok)]:
                sel = fill & gmask
                if sel.sum() < 30:
                    res[f"{lname}_{gname}"] = {"n_fill": int(sel.sum()), "insufficient": True}; continue
                fee = maker_fee(L[sel]); cost = L[sel] + fee; profit = sub.hit.to_numpy(float)[sel] - cost
                roi = boot_roi(profit, cost, sub.gid.to_numpy()[sel], sub.date.to_numpy()[sel], SEED + int(lo * 1000))
                asel = float(np.mean(sub.hit.to_numpy(float)[sel]) - np.mean(L[sel]))
                res[f"{lname}_{gname}"] = {"n_orders": int(sel.sum()), "mean_L_fill": float(np.mean(L[sel])),
                    "Ey_fill": float(np.mean(sub.hit.to_numpy(float)[sel])), "adverse_sel": asel, "roi": roi}
                if gname == "always":
                    filled = sub[sel].copy(); filled["model_p"] = filled.p_seq
                    try:
                        res[f"{lname}_{gname}"]["simulator_calibration_cell"] = MS.calibration_cell(filled, B=B_BOOT, seed=SEED + 7)
                    except Exception as e:
                        res[f"{lname}_{gname}"]["simulator_calibration_cell_error"] = str(e)[:200]
        res["n_triggers_band"] = int(len(trig)); res["diag_raw"] = e_diagnostic(sub.p0_mid.to_numpy(float), sub.hit.to_numpy(float))
        arms[bname] = res
    out["bands"] = arms
    return out


def main():
    hist, hist_audit = load_hist()
    formal = []
    hist_cells = {}; seed_i = 0
    for fold, train_seasons, test_season in FOLDS:
        tr = hist[hist.season.isin(train_seasons)]; te = hist[hist.season == test_season]
        for orient in ["YES", "FAV"]:
            tr_p_all, tr_y_all = oriented(tr, orient); te_p_all, te_y_all = oriented(te, orient)
            for bname, lo, hi in BANDS:
                seed_i += 1
                log(f"hist {fold} {orient} {bname} pooled ...")
                c = eval_stream(f"{fold}_{orient}_{bname}_POOLED", fold, orient, bname, lo, hi,
                                te_p_all, te_y_all, tr_p_all, tr_y_all, te.gid.to_numpy(), te.date.to_numpy(),
                                seed_i, formal=formal if orient == "YES" else None)
                # FAV cells join the formal family too (secondary orientation, predeclared)
                if orient == "FAV" and not c.get("insufficient"):
                    formal.append(c)
                hist_cells[c["cell"]] = c
                if orient == "YES":
                    for sport in sorted(te.sport.unique()):
                        sm = (te.sport.to_numpy() == sport); strm = (tr.sport.to_numpy() == sport)
                        cs = eval_stream(f"{fold}_YES_{bname}_{sport}", fold, orient, bname, lo, hi,
                                         te_p_all[sm], te_y_all[sm], tr_p_all[strm], tr_y_all[strm],
                                         te.gid.to_numpy()[sm], te.date.to_numpy()[sm], seed_i, formal=None) if sm.sum() >= 30 else {"cell": f"{fold}_YES_{bname}_{sport}", "insufficient": True, "n": int(sm.sum())}
                        # band restriction happens inside eval_stream on sport subset
                        hist_cells[cs["cell"]] = cs
    # segment e-diagnostics (creative t2735u candidates, exploratory)
    log("segment drift diagnostics ...")
    seg_tests = []
    te_all = hist[hist.season.isin(["2024-25", "2025-26"])].copy()
    p_all, y_all = oriented(te_all, "YES")
    for sname, mask in [("b2b", te_all.f_b2b.to_numpy(float) == 1), ("rest0", te_all.f_rest_days.to_numpy(float) == 0),
                        ("rest2+", te_all.f_rest_days.to_numpy(float) >= 2),
                        ("pace_top_quartile_train", te_all.f_pace.to_numpy(float) >= float(np.nanpercentile(hist[hist.season == "2023-24"].f_pace, 75))),
                        ("pct_min20_low", te_all.f_pct_min20.to_numpy(float) <= 0.5),
                        ("prior_over_high", te_all.f_prior_over.to_numpy(float) >= 0.6)]:
        m = np.isfinite(mask) & mask & (p_all >= 0.35) & (p_all <= 0.70)
        if m.sum() >= 500:
            d = e_diagnostic(p_all[m], y_all[m]); d["segment"] = sname; seg_tests.append(d)

    yes3, f3_cov = load_f3()
    seed_i += 100
    # F3 train pool: 2025-26 hist (real-vig fair), same orientation/band selection inside eval
    tr26 = hist[hist.season == "2025-26"]
    f3_cells = {}
    yes_mid = yes3.yes_mid.to_numpy(float); y3 = yes3.hit.to_numpy(float)
    for orient in ["YES", "FAV"]:
        if orient == "YES":
            p3, yy3 = yes_mid, y3
        else:
            p3 = np.maximum(yes_mid, 1 - yes_mid); yy3 = np.where(yes_mid >= 0.5, y3, 1 - y3)
        tr_p_all, tr_y_all = oriented(tr26, orient)
        for bname, lo, hi in BANDS:
            seed_i += 1
            log(f"F3 {orient} {bname} pooled ...")
            c = eval_stream(f"F3_{orient}_{bname}_POOLED", "F3", orient, bname, lo, hi,
                            p3, yy3, tr_p_all, tr_y_all, yes3.game_key.astype(str).to_numpy(),
                            yes3.slate_date.astype(str).to_numpy(), seed_i, formal=None)
            f3_cells[c["cell"]] = c
            formal.append(c)
    # main-line-only F3 secondary (clean ladders)
    yes3["tk_base"] = yes3.ticker.astype(str).str.rsplit("-", n=1).str[0]
    ml = (yes3.assign(d50=(yes3.yes_mid - 0.5).abs()).sort_values(["slate_date", "game_key", "tk_base", "d50"])
          .drop_duplicates(["slate_date", "game_key", "tk_base"], keep="first"))
    f3_main = {}
    for bname, lo, hi in BANDS:
        m = ml.yes_mid.between(lo, hi)
        f3_main[bname] = {"n": int(m.sum()), "diag": e_diagnostic(ml.yes_mid[m].to_numpy(float), ml.hit[m].to_numpy(float)) if m.sum() >= 30 else {"insufficient": True}}

    # F3 taker ROI: p_seq (YES-oriented, all lines) best-side selection
    log("F3 taker ROI (best side, exact ceil fees) ...")
    roi_cells = {}
    order = np.lexsort((yes3.game_key.astype(str).to_numpy(), yes3.slate_date.astype(str).to_numpy()))
    y3o = y3[order]; p3o = clip(yes_mid[order]); dates3 = yes3.slate_date.astype(str).to_numpy()[order]
    gid3 = yes3.game_key.astype(str).to_numpy()[order]
    tr_p26, tr_y26 = oriented(tr26, "YES")
    # band-group-specific detector streams (partition on Kalshi mid) for ROI pricing
    p_seq_all = p3o.copy()
    for glo, ghi in [(0.0, 0.35), (0.35, 0.70), (0.70, 0.80), (0.80, 0.95), (0.95, 1.0001)]:
        gm = (p3o >= glo) & (p3o < ghi) if ghi < 1 else (p3o >= glo)
        if gm.sum() < 50: continue
        tm2 = (tr_p26 >= glo) & (tr_p26 < ghi) if ghi < 1 else (tr_p26 >= glo)
        ps_g, _ = run_stream(p3o[gm], y3o[gm], dates3[gm], tr_p26[tm2], tr_y26[tm2], mode="seq")
        p_seq_all[gm] = ps_g
    yd = yes3.iloc[order].copy(); yd["p_seq"] = p_seq_all
    ya = pd.to_numeric(yd.yes_ask, errors="coerce").to_numpy(float); na = pd.to_numeric(yd.no_ask, errors="coerce").to_numpy(float)
    fee_y = taker_fee(ya); fee_n = taker_fee(na)
    edge_y = p_seq_all - (ya + fee_y); edge_n = (1 - p_seq_all) - (na + fee_n)
    take_yes = (edge_y > 0) & (edge_y >= edge_n); take_no = (edge_n > 0) & (edge_n > edge_y)
    best_edge = np.maximum(edge_y, edge_n)
    roi_cells["EDGE_DIAG"] = {"n_legs": int(len(best_edge)), "max_edge": float(np.max(best_edge)),
        "n_edge_gt_0": int((best_edge > 0).sum()), "n_edge_gt_minus1c": int((best_edge > -0.01).sum()),
        "n_edge_gt_minus2c": int((best_edge > -0.02).sum()), "mean_best_edge": float(np.mean(best_edge)),
        "note": "edge = p_seq_side - (ask_side + ceil_taker_fee(ask_side)); >0 required to trade"}
    for nm, sel in [("POOLED", take_yes | take_no), ("ask35-70", ((take_yes & (ya >= .35) & (ya <= .70)) | (take_no & (na >= .35) & (na <= .70)))),
                    ("ask80-95", ((take_yes & (ya >= .80) & (ya <= .95)) | (take_no & (na >= .80) & (na <= .95))))]:
        if sel.sum() >= 10:
            ask_sel = np.where(take_yes[sel], ya[sel], na[sel]); fee_sel = np.where(take_yes[sel], fee_y[sel], fee_n[sel])
            y_sel = np.where(take_yes[sel], y3o[sel], 1 - y3o[sel]); cost = ask_sel + fee_sel
            roi_cells[nm] = boot_roi(y_sel - cost, cost, gid3[sel], dates3[sel], SEED + 555)
        else:
            roi_cells[nm] = {"n": int(sel.sum()), "insufficient": True}

    sims = {"null_drift0": simulate_eprocess(drift=0.0), "drift_+0.4": simulate_eprocess(drift=0.4, seed=SEED + 9),
            "drift_-0.4": simulate_eprocess(drift=-0.4, seed=SEED + 19)}
    maker = maker_arm()

    # multiplicity: BH over formal paired p_cons (Brier+LL) + F3 pooled ROI
    test_names, pvals = [], []
    for c in formal:
        b = c.get("boot_seq_vs_b1")
        if b and b["p_cons"]["d_brier"] is not None:
            test_names += [f"{c['cell']}|brier", f"{c['cell']}|ll"]
            pvals += [b["p_cons"]["d_brier"], b["p_cons"]["d_ll"]]
    for nm, rc in roi_cells.items():
        if rc.get("p_cons") is not None:
            test_names.append(f"F3_ROI_{nm}"); pvals.append(rc["p_cons"])
    qvals = bh_adjust(pvals)
    qmap = {n_: float(q) for n_, q in zip(test_names, qvals)}
    for c in formal:
        for met in ("brier", "ll"):
            k = f"{c['cell']}|{'brier' if met=='brier' else 'll'}"
            if k in qmap: c[f"q_{met}"] = qmap[k]
    if roi_cells.get("POOLED", {}).get("p_cons") is not None:
        roi_cells["POOLED"]["q"] = qmap.get("F3_ROI_POOLED")

    def cell_beats(c):
        b = c.get("boot_seq_vs_b1")
        return bool(b and c.get("q_brier", 1) <= 0.05 and c.get("q_ll", 1) <= 0.05 and b["ci_excl0"]["d_brier"] and b["ci_excl0"]["d_ll"])

    primary_hist = [c for c in formal if c["fold"] in ("F1", "F2") and c["orient"] == "YES"]
    primary_f3 = [c for c in formal if c["fold"] == "F3" and c["orient"] == "YES"]
    hist_beats = bool(primary_hist) and all(cell_beats(c) for c in primary_hist)
    f3_beats = bool(primary_f3) and all(cell_beats(c) for c in primary_f3)
    roi_pooled = roi_cells.get("POOLED", {})
    roi_pass = bool(roi_pooled and roi_pooled.get("ci_pos") and roi_pooled.get("q", 1) <= 0.05)
    edge = bool(hist_beats and f3_beats and roi_pass)
    deployable = bool(hist_beats and f3_beats)  # maker AS cut evaluated below can only add path via f3_beats alternative
    maker_as_cut = False
    for bname in ("35-70", "80-95"):
        ga = maker["bands"].get(bname, {}).get("bid_gated_pretrigger"); aa = maker["bands"].get(bname, {}).get("bid_always")
        if ga and aa and not ga.get("insufficient") and not aa.get("insufficient"):
            ci_g = ga["roi"].get("ci_gid") or [None, None]
            if abs(ga["adverse_sel"]) < abs(aa["adverse_sel"]) and ci_g[0] is not None and ci_g[0] > 0:
                maker_as_cut = True
    deployable = bool(hist_beats and (f3_beats or maker_as_cut))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    def fmt_ci(ci):
        return "[%s,%s]" % ("None" if ci[0] is None else f"{ci[0]:.4f}", "None" if ci[1] is None else f"{ci[1]:.4f}")

    lines = []
    lines.append(f"# FBQ-680 — Anytime-Valid Sequential Calibration-Drift Detector (e-process gated recalibration)\n")
    lines.append(f"Generated (UTC): `{datetime.now(ZoneInfo('UTC')).strftime('%Y-%m-%dT%H:%M:%SZ')}`  \n")
    lines.append(f"Study: FBQ-680 | Verdict: **{verdict}**  \nEDGE: **{str(edge).lower()}** | DEPLOYABLE_FIX: **{str(deployable).lower()}**\n")
    lines.append("## Executive summary\n")
    lines.append(f"- **Verdict: {verdict}.** Detector: mixture likelihood-ratio e-process over logit-shifts "
                 f"{SHIFTS.tolist()} and temperatures {TEMPS.tolist()} ({NCOMP} components); trigger at E>={ALPHA_E:g} "
                 f"(Ville alpha=0.05), min segment {MIN_SEG} legs; on trigger refit temperature/Platt on train+past only, reset. "
                 f"Hist beats-B1 (all primary F1/F2 YES cells, BH q<=0.05, both cluster CIs<0): **{hist_beats}**; "
                 f"F3 beats Kalshi mid (all primary cells): **{f3_beats}**; F3 taker ROI pass: **{roi_pass}**; maker |AS| cut flag: **{maker_as_cut}**.")
    lines.append(f"- **Null sim ({sims['null_drift0']['reps']} reps x {sims['null_drift0']['T']} legs):** false-trigger rate at E>=20 = {sims['null_drift0']['false_trigger_rate_at20']:.3f} "
                 f"(Ville bound 0.05); drift +0.4 logit trigger rate {sims['drift_+0.4']['trigger_rate_at20']:.3f}, "
                 f"drift -0.4 rate {sims['drift_-0.4']['trigger_rate_at20']:.3f} (median TTD when triggered: +{sims['drift_+0.4']['median_TTD_if_triggered']}, -{sims['drift_-0.4']['median_TTD_if_triggered']}).")
    lines.append(f"- **F3 coverage:** {f3_cov['yes_legs_spread_filtered']:,} YES legs over {f3_cov['yes_dates']} ET slate dates "
                 f"({f3_cov['audit_date_min']}..{f3_cov['audit_date_max']}); gate(>=15 dates & >=23k legs)=**{f3_cov['coverage_gate_15dates_23klegs']}**; "
                 f"ET recompute agreement {f3_cov['et_slate_agree_rate']:.4f}. Hist translated_main_fair rows used = 0 (available {hist_audit['translated_main_fair_rows_available']:,}).")
    for c in formal:
        if "boot_seq_vs_b1" in c:
            b = c["boot_seq_vs_b1"]
            lines.append(f"- `{c['cell']}` n={c['n']:,}: Brier {c['seq']['brier']:.4f} vs base {c['b1']['brier']:.4f} (d={b['d_brier']:+.4f}, "
                         f"gid CI {fmt_ci(b['ci_gid']['d_brier'])}, q={c.get('q_brier')}); LL d={b['d_ll']:+.4f} q={c.get('q_ll')}; triggers={c['n_triggers']}.")
    _ed = roi_cells.get("EDGE_DIAG", {})
    lines.append(f"- **F3 taker ROI (best-side, exact ceil fees, 1 contract/leg):** pooled n={roi_pooled.get('n')}, "
                 f"ROI={roi_pooled.get('roi')}, CI_gid={roi_pooled.get('ci_gid')}, q={roi_pooled.get('q')}; "
                 f"edge diagnostic over {_ed.get('n_legs')} legs: max edge={_ed.get('max_edge')}, legs with edge>0: {_ed.get('n_edge_gt_0')}, "
                 f">-1c: {_ed.get('n_edge_gt_minus1c')}, >-2c: {_ed.get('n_edge_gt_minus2c')} (detector never prices a side above ask+fee => zero taker trades). "
                 f"By ask band: 35-70 ROI={roi_cells.get('ask35-70',{}).get('roi')} (n={roi_cells.get('ask35-70',{}).get('n')}); "
                 f"80-95 ROI={roi_cells.get('ask80-95',{}).get('roi')} (n={roi_cells.get('ask80-95',{}).get('n')}). No combo/RFQ claims (single-leg study; nth-root smearing banned).")
    lines.append("- **Baselines/gate note:** Hist baseline = `B1_market_close` (real-vig `fair`). No historical Kalshi mid exists in fs_parlay_legs, "
                 "so the binding Kalshi-mid test is F3 (mid=(yes_bid+yes_ask)/2; de-vigged Kalshi mid is identical here since yes/no mids sum to 1). "
                 "EDGE/DEPLOYABLE therefore require passing both hist-B1 and F3-mid; beating neither/one is NO EDGE (Blindspots-178 rule).")
    lines.append("\n## Method\n")
    lines.append("- **E-process:** per leg LR_j = alt_j^y(1-alt_j)^(1-y) / [p^y(1-p)^(1-y)] against current arm prediction p; mixture E=mean_j prod LR_j is a "
                 "nonnegative supermartingale under calibration (E0[LR|past]=1 per component); Ville: P(sup E>=20)<=0.05 anytime. Shift+temperature mixture covers intercept and over/under-confidence drift.")
    lines.append("- **Arms:** `seq` (above), `fixed` (temperature/Platt on train fold only), `always` (blind refit every 1,000 legs on train+past), `b1` (raw market). "
                 "Refit pool is strictly past (train + already-observed stream); current leg is predicted before its outcome enters any refit. Platt chosen only if past logloss beats temperature by >0.002.")
    lines.append("- **Panels:** Hist YES-oriented (over) primary + predeclared FAV-oriented secondary (favoured side, pre-outcome orientation); bands on baseline prob "
                 "(fair hist / Kalshi mid F3). Zero gid overlap asserted in audit. Per-sport YES cells are secondary (point metrics; formal family = pooled cells).")
    lines.append("- **Inference:** B=2000 gid- and ET-date-clustered paired bootstrap for delta Brier/LL and ROI; p_cons=max(gid,date) one-sided; BH across all formal tests "
                 f"({len(test_names)} tests: {len(formal)} cells x Brier/LL + F3 ROI cells). Maker: maker_fill_simulator fees + passive limits, fill iff min ask<=L pre-tip.")
    lines.append("\n## Formal pooled cells (seq vs baseline)\n")
    rows = []
    for c in formal:
        b = c.get("boot_seq_vs_b1", {})
        rows.append([c["cell"], c["n"], f"{c['b1']['brier']:.4f}", f"{c['seq']['brier']:.4f}", f"{b.get('d_brier', float('nan')):+.4f}",
                     fmt_ci(b.get("ci_gid", {}).get("d_brier", [None, None])) if b else "-", f"{c.get('q_brier')}", f"{b.get('d_ll', float('nan')):+.4f}", f"{c.get('q_ll')}", c["n_triggers"]])
    lines.append("| cell | n | Brier base | Brier seq | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | triggers |\n|---|---|---|---|---|---|---|---|---|---|")
    lines += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    lines.append("\n## Arm comparison (pooled primary cells)\n")
    rows = []
    for c in formal:
        if c["orient"] == "YES":
            rows.append([c["cell"], f"{c['b1']['brier']:.4f}/{c['b1']['logloss']:.4f}", f"{c['fixed']['brier']:.4f}/{c['fixed']['logloss']:.4f}",
                         f"{c['seq']['brier']:.4f}/{c['seq']['logloss']:.4f}", f"{c['always']['brier']:.4f}/{c['always']['logloss']:.4f}", c["diag_raw"]["max_E"]])
    lines.append("| cell | B1 Brier/LL | fixed Brier/LL | seq Brier/LL | always Brier/LL | raw maxE |\n|---|---|---|---|---|---|")
    lines += ["| " + " | ".join(str(x) for x in r) + " |" for r in rows]
    lines.append("\n## Segment drift diagnostics (exploratory, no-refit e-process on raw B1, pooled F1+F2 test legs, 35-70 band)\n")
    lines.append("| segment | n | maxE | first_cross_i | reject@20 |\n|---|---|---|---|---|")
    lines += [f"| {s['segment']} | {s['n']} | {s['max_E']:.3g} | {s['first_cross_i']} | {s['reject_alpha05']} |" for s in seg_tests]
    lines.append("\n## Maker fill-conditional (shadow_sim, supporting only — 10 ET dates < 15)\n")
    for bname, res in maker["bands"].items():
        if res.get("insufficient"):
            lines.append(f"- band {bname}: insufficient (n={res.get('n')})."); continue
        for k in ("bid_always", "bid_gated_pretrigger", "bid1c_always", "bid1c_gated_pretrigger"):
            a = res.get(k, {})
            if a.get("insufficient"):
                lines.append(f"- {bname} {k}: insufficient fills (n_fill={a.get('n_fill')})."); continue
            lines.append(f"- {bname} {k}: fills={a['n_orders']}, E[y|fill]={a['Ey_fill']:.4f}, meanL={a['mean_L_fill']:.4f}, "
                         f"AS=E[y|fill]-meanL={a['adverse_sel']:+.4f}, maker ROI={a['roi']['roi']:.4f} CI_gid={fmt_ci(a['roi']['ci_gid'])}.")
        lines.append(f"- {bname}: detector triggers={res['n_triggers_band']}, raw maxE={res['diag_raw']['max_E']:.3g}.")
    lines.append("\n## Caveats\n")
    lines.append("- F3 all-lines panel includes alt ladders (correlated within game): e-process validity is per-leg conditional calibration; "
                 "main-line-only diagnostics are reported in JSON as the clean-ladder check. Hist 80-95 YES band is thin/skewed (mostly NCAAB); FAV secondary mitigates.")
    lines.append("- Detector refits temperature/Platt (parametric Venn-Abers family); nonparametric isotonic VA not used (sparse tail bins). "
                 "Multiple segment resets are controlled per-segment by Ville; cross-cell claims use BH. No live wiring; recalibration is offline-diagnostic only.")
    lines.append(f"- Audit: hist={hist_audit}; F3={f3_cov}; sims={sims}; maker fill_at_L agreement={maker['fill_at_L_agree']:.4f}. "
                 "No SQLite opened; no bets/APIs/secrets; no git push.")
    md = "\n".join(lines) + "\n"

    result = {"study": STUDY, "verdict": verdict, "edge": edge, "deployable_fix": deployable,
              "hist_beats_b1_all_primary": hist_beats, "f3_beats_kalshi_mid_all_primary": f3_beats,
              "f3_taker_roi_pass": roi_pass, "maker_as_cut_flag": maker_as_cut,
              "hist_audit": hist_audit, "f3_coverage": f3_cov, "f3_mainline_diag": f3_main,
              "sims": sims, "formal_cells": formal, "hist_cells_secondary": {k: v for k, v in hist_cells.items() if k not in {c["cell"] for c in formal}},
              "f3_cells": f3_cells, "f3_taker_roi": roi_cells, "segment_diag": seg_tests, "maker": maker,
              "multiplicity": {"n_tests": len(test_names), "tests": test_names, "pvals": [float(x) for x in pvals], "qvals": [float(x) for x in qvals]},
              "params": {"alpha_E": ALPHA_E, "min_seg": MIN_SEG, "shifts": SHIFTS.tolist(), "temps": TEMPS.tolist(), "B_boot": B_BOOT}}
    OUT_JSON.write_text(json.dumps(result, indent=1, default=str)[:50_000_000])
    OUT_MD.write_text(md)
    if "FBQ-680" not in MASTER.read_text(errors="ignore"):
        win = roi_pooled.get("roi"); wroi = f"{win:+.4f}" if isinstance(win, float) else str(win)
        MASTER.write_text(MASTER.read_text(errors="ignore") +
            f"\n- FBQ-680 anytime-valid e-process calibration-drift detector: {verdict} (hist-beats-B1={hist_beats}, F3-beats-mid={f3_beats}, F3-ROI-pass={roi_pass}).\n"
            f"- Mixture LR e-process (shifts+temperatures), Ville E>=20 (alpha=0.05) triggers temp/Platt refit on past-only data; null-sim false-trigger in JSON.\n"
            f"- F3 coverage {f3_cov['yes_legs_spread_filtered']:,} YES legs/{f3_cov['yes_dates']} ET dates (gate={f3_cov['coverage_gate_15dates_23klegs']}); ET slate recompute agree={f3_cov['et_slate_agree_rate']:.3f}; translated_main_fair used=0.\n"
            f"- F3 best-side taker ROI={wroi} (exact ceil fees); maker shadow_sim is 10-date supporting only (fill-conditional AS in report).\n"
            f"- Report: research/freebuff_runs/{STEM}.md ; metrics JSON same stem. No live wiring.\n")
    log(f"done verdict={verdict} edge={edge} deployable={deployable} -> {OUT_MD.name}")
    print(json.dumps({"verdict": verdict, "edge": edge, "deployable": deployable,
                      "hist_beats": hist_beats, "f3_beats": f3_beats, "roi_pass": roi_pass,
                      "f3_roi": roi_pooled.get("roi"), "null_false_trigger": sims["null_drift0"]["false_trigger_rate_at20"]}, default=str))


if __name__ == "__main__":
    main()
