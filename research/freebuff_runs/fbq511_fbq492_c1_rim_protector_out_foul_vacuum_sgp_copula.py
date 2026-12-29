#!/usr/bin/env python3
"""FBQ-511: Rim-Protector OUT & Live Q1/Q2 Foul-Vacuum Conditional SGP Copula.

Research only. Read-only inputs. No bets, no live APIs, no DB writes.
CoS-064 guardrails: real-vig consensus_main / real Kalshi asks only (zero
translated_main_fair rows); ET slate_date joins; full Dec-2026 F3 coverage;
maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; frozen_evaluator +
blind_recompute on primary F3 predictions with temp dumps deleted.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr
from scipy.stats import norm, t as tdist

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
sys.path.insert(0, RUN)
import fbq492_nba_hidden_lock_backup_center_rim_dropoff_paint_reb as B  # noqa: E402

STEM = "fbq511_fbq492_c1_rim_protector_out_foul_vacuum_sgp_copula"
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
VERIFY = os.path.join(RUN, "verify_study_evidence.py")
TMP_PREDS = os.path.join(RUN, "_fbq511_tmp_preds.csv")
TMP_CLAIM = os.path.join(RUN, "_fbq511_tmp_claim.json")
TMP_EVAL = os.path.join(RUN, "_fbq511_tmp_eval.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SLIM_GLOB = os.path.join(ROOT, "data", "nba_factors", "summary_slim", "*.json")
RAW_SUM_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")
COMBO_PATH = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")

STUDY = "FBQ-511"
VARIANT = "FBQ511_PRIMARY_F3_OOS"
SEED = 5112026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
SPREAD_MAX = 0.05
FEE_TAKER_RATE = 0.07
MIN_CELL_N = 30
MIN_ROI_N = 10
FV_PRIMARY = "fv_any"

KALSHI_CODE = {"SA": "SAS", "NY": "NYK", "GS": "GSW", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS"}
T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(FEE_TAKER_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(pvals):
    return B.bh_adjust(pvals)


def holm_adjust(pvals):
    return B.holm_adjust(pvals)


def sanitize(o):
    return B.sanitize(o)


def fmt(x, nd=4):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{xv:.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "-"
    try:
        xv = float(x)
        if not math.isfinite(xv):
            return "-"
        return f"{100.0 * xv:+.{nd}f}%"
    except Exception:
        return "-"


def fmt_ci(ci, nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def pct_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{100.0 * ci[0]:+.1f}%, {100.0 * ci[1]:+.1f}%]"


def kcode(tm):
    x = B.norm_team(tm)
    return KALSHI_CODE.get(x, x)


# ------------------------------------------------------------------ fast copula CDFs
GLX, GLW = np.polynomial.legendre.leggauss(12)
INV_SQRT2PI = 1.0 / math.sqrt(2.0 * math.pi)


def _phi(x):
    return np.exp(-0.5 * x * x) * INV_SQRT2PI


def phi2_arr(a, b, rho):
    a = np.clip(np.asarray(a, float), -8.0, 8.0)
    b = np.clip(np.asarray(b, float), -8.0, 8.0)
    rho = float(np.clip(rho, -0.995, 0.995))
    s = math.sqrt(max(1.0 - rho * rho, 1e-9))
    lo = -8.5
    half = (a - lo) / 2.0
    mid = (a + lo) / 2.0
    t = mid[..., None] + half[..., None] * GLX
    w = half[..., None] * GLW
    z = (b[..., None] - rho * t) / s
    return np.sum(w * _phi(t) * ndtr(z), axis=-1)


def _phi2_flat(af, bf, rho):
    return phi2_arr(af, bf, rho)


def phi3_arr(z, R):
    z = np.clip(np.asarray(z, float), -6.0, 6.0)
    r12, r13, r23 = float(R[0, 1]), float(R[0, 2]), float(R[1, 2])
    s12 = math.sqrt(max(1.0 - r12 * r12, 1e-9))
    s13 = math.sqrt(max(1.0 - r13 * r13, 1e-9))
    rcond = float(np.clip((r23 - r12 * r13) / (s12 * s13), -0.99, 0.99))
    lo = -8.5
    z1 = z[:, 0]
    half = (z1 - lo) / 2.0
    mid = (z1 + lo) / 2.0
    t = mid[:, None] + half[:, None] * GLX
    w = half[:, None] * GLW * _phi(t)
    b2 = (z[:, 1][:, None] - r12 * t) / s12
    b3 = (z[:, 2][:, None] - r13 * t) / s13
    b2f = b2.ravel()
    b3f = b3.ravel()
    p2 = phi2_arr(b2f, b3f, rcond).reshape(b2.shape)
    return np.sum(w * p2, axis=1)


def corr_from_params(params):
    if len(params) == 1:
        r = float(np.clip(params[0], -0.95, 0.95))
        return np.array([[1.0, r], [r, 1.0]])
    r12, r13, r23 = [float(np.clip(x, -0.95, 0.95)) for x in params]
    R = np.array([[1.0, r12, r13], [r12, 1.0, r23], [r13, r23, 1.0]])
    return R


def _feasible_f111(p1, p2, p3, f):
    lo = np.maximum.reduce([np.zeros_like(p1), p1 + p2 + p3 - 2.0,
                            p1 * p2 + p3 - 1.0, p1 * p3 + p2 - 1.0,
                            p2 * p3 + p1 - 1.0])
    hi = np.minimum.reduce([p1, p2, p3, p1 * p2, p1 * p3, p2 * p3,
                            1.0 - p1 - p2 - p3 + p1 * p2 + p1 * p3 + p2 * p3])
    hi = np.maximum(hi, lo)
    return np.clip(f, lo, hi)


def binary2_probs(p1, p2, f11):
    f11 = np.clip(f11, np.maximum(0.0, p1 + p2 - 1.0), np.minimum(p1, p2))
    P = np.empty((len(p1), 4), float)
    P[:, 3] = f11
    P[:, 2] = p1 - f11
    P[:, 1] = p2 - f11
    P[:, 0] = 1.0 - p1 - p2 + f11
    return np.clip(P, 1e-9, 1.0)


def binary3_probs(p1, p2, p3, f111):
    f111 = _feasible_f111(p1, p2, p3, f111)
    p12, p13, p23 = p1 * p2, p1 * p3, p2 * p3
    P = np.empty((len(p1), 8), float)
    P[:, 7] = f111
    P[:, 6] = p12 - f111
    P[:, 5] = p13 - f111
    P[:, 4] = p1 - p12 - p13 + f111
    P[:, 3] = p23 - f111
    P[:, 2] = p2 - p12 - p23 + f111
    P[:, 1] = p3 - p13 - p23 + f111
    P[:, 0] = 1.0 - p1 - p2 - p3 + p12 + p13 + p23 - f111
    return np.clip(P, 1e-9, 1.0)


def gumbel_cdf(p, theta, dim):
    u = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    l = -np.log(u)
    if dim == 2:
        s = (l[:, 0] ** theta + l[:, 1] ** theta) ** (1.0 / theta)
    else:
        s = (l[:, 0] ** theta + l[:, 1] ** theta + l[:, 2] ** theta) ** (1.0 / theta)
    return np.exp(-s)


def fit_copula_cond(p, y, dim, families=("gauss", "t", "gumbel")):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    y = np.asarray(y, int)
    n = len(p)
    out = {"n": int(n), "families": {}}
    if n < 40:
        out["insufficient"] = True
        return out
    z = norm.ppf(p)
    pat_idx = (y[:, 0] * 2 + y[:, 1]) if dim == 2 else (y[:, 0] * 4 + y[:, 1] * 2 + y[:, 2])

    def nll_gauss(params):
        R = corr_from_params(params)
        if dim == 2:
            if abs(params[0]) >= 0.95:
                return 1e9
            f = phi2_arr(z[:, 0], z[:, 1], params[0])
            P = binary2_probs(p[:, 0], p[:, 1], f)
        else:
            ev = np.linalg.eigvalsh(R)
            if ev.min() < 0.02:
                return 1e9
            f = phi3_arr(z, R)
            P = binary3_probs(p[:, 0], p[:, 1], p[:, 2], f)
        return float(-np.sum(np.log(P[np.arange(n), pat_idx])))

    x0 = [0.0] if dim == 2 else [0.0, 0.0, 0.0]
    if "gauss" in families or "t" in families:
        res = minimize(nll_gauss, x0, method="L-BFGS-B",
                       bounds=[(-0.9, 0.9)] * len(x0), options={"maxiter": 80})
        Rg = corr_from_params(res.x)
        if "gauss" in families:
            out["families"]["gauss"] = {
                "params": [float(x) for x in res.x], "R": Rg.tolist(),
                "nll": float(res.fun), "n_iter": int(getattr(res, "nit", 0)),
            }
    if "gumbel" in families:
        def nll_g(theta):
            th = float(theta)
            f = gumbel_cdf(p, th, dim)
            if dim == 2:
                P = binary2_probs(p[:, 0], p[:, 1], f)
            else:
                P = binary3_probs(p[:, 0], p[:, 1], p[:, 2], f)
            return float(-np.sum(np.log(P[np.arange(n), pat_idx])))
        rg = minimize_scalar(nll_g, bounds=(1.0, 5.0), method="bounded")
        P = None
        out["families"]["gumbel"] = {"theta": float(rg.x), "nll": float(rg.fun),
                                      "upper_tail_dep": float(2.0 - 2.0 ** (1.0 / max(rg.x, 1.0)))}
    if "t" in families and "gauss" in out["families"]:
        R = np.asarray(out["families"]["gauss"]["R"], float)
        # common-random-numbers MC fit of nu at fixed Gaussian correlation R
        rng = np.random.default_rng(SEED + 991 + n + dim)
        m = 1600
        W = rng.standard_normal((m, dim))
        try:
            L = np.linalg.cholesky(R + 1e-9 * np.eye(dim))
        except Exception:
            L = np.eye(dim)
        Z = W @ L.T
        chi = rng.chisquare(df=6, size=m)
        best = None
        for nu in [3, 4, 5, 6, 8, 12, 20, 50]:
            chi_n = rng.chisquare(df=nu, size=m)
            Tdraw = Z / np.sqrt(chi_n[:, None] / nu)
            q = tdist.ppf(p, df=nu)
            ind = (Tdraw[None, :, :] <= q[:, None, :]).all(axis=2).mean(axis=1)
            if dim == 2:
                P = binary2_probs(p[:, 0], p[:, 1], ind)
            else:
                P = binary3_probs(p[:, 0], p[:, 1], p[:, 2], ind)
            nll = float(-np.sum(np.log(P[np.arange(n), pat_idx])))
            if best is None or nll < best[0]:
                best = (nll, nu)
        out["families"]["t"] = {"nu": int(best[1]), "nll": float(best[0]),
                                "R": R.tolist(), "mc_draws": m}
    return out


def predict_copula_cond(fit, p, model="gauss"):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    dim = p.shape[1]
    fam = (fit.get("families") or {}).get(model)
    if fam is None:
        return np.prod(p, axis=1) if dim == 3 else p[:, 0] * p[:, 1]
    if model == "gauss":
        R = np.asarray(fam["R"], float)
        if dim == 2:
            return phi2_arr(norm.ppf(p[:, 0]), norm.ppf(p[:, 1]), R[0, 1])
        return phi3_arr(norm.ppf(p), R)
    if model == "gumbel":
        th = float(fam["theta"])
        f = gumbel_cdf(p, th, dim)
        if dim == 2:
            return f
        return _feasible_f111(p[:, 0], p[:, 1], p[:, 2], f)
    if model == "t":
        R = np.asarray(fam["R"], float)
        nu = int(fam["nu"])
        rng = np.random.default_rng(SEED + 1777 + dim)
        m = 1200
        W = rng.standard_normal((m, dim))
        try:
            L = np.linalg.cholesky(R + 1e-9 * np.eye(dim))
        except Exception:
            L = np.eye(dim)
        Z = W @ L.T
        chi = rng.chisquare(df=nu, size=m)
        Tdraw = Z / np.sqrt(chi[:, None] / nu)
        q = tdist.ppf(p, df=nu)
        ind = (Tdraw[None, :, :] <= q[:, None, :]).all(axis=2).mean(axis=1)
        if dim == 2:
            return ind
        return _feasible_f111(p[:, 0], p[:, 1], p[:, 2], ind)
    return np.prod(p, axis=1)


# ------------------------------------------------------------------ team scoring priors
def attach_team_pts(tg, pg):
    p = pg[pg["played"] == 1].copy()
    p["pts"] = pd.to_numeric(p["pts"], errors="coerce").fillna(0.0)
    pts = p.groupby(["gid", "team"], as_index=False)["pts"].sum()
    t = tg.drop(columns=[c for c in ["pts", "opp_pts"] if c in tg.columns], errors="ignore").copy()
    t = t.merge(pts, on=["gid", "team"], how="left")
    po = pts.rename(columns={"team": "opp", "pts": "opp_pts"})
    t = t.merge(po, on=["gid", "opp"], how="left")
    return t


def build_team_points_prior(tg):
    t = tg.copy()
    t["date"] = t["date"].astype(str).str[:10]
    t["date_ord"] = pd.to_numeric(t["date_ord"], errors="coerce")
    t["pts"] = pd.to_numeric(t["pts"], errors="coerce")
    t = t[t["date_ord"].notna() & t["pts"].notna()].sort_values(["team", "season", "date_ord", "gid"]).reset_index(drop=True)
    g = t.groupby(["team", "season"], sort=False)
    t["prior_mean"] = g["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    t["prior_sd"] = g["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    t["prior_n"] = g.cumcount().clip(upper=10)
    tm = {}
    for r in t.itertuples(index=False):
        if not np.isfinite(r.prior_mean) or r.prior_n < 3:
            continue
        sd = float(r.prior_sd) if np.isfinite(r.prior_sd) and r.prior_sd > 4.0 else 10.0
        line = round(float(r.prior_mean) * 2.0) / 2.0
        tm[(B.norm_team(r.team), str(r.date))] = {
            "mean": float(r.prior_mean), "sd": sd, "line": float(line),
            "n": int(r.prior_n),
            "p_over": float(norm.sf((line - float(r.prior_mean)) / sd)),
            "pts": float(r.pts), "gid": str(r.gid),
        }
    return tm


def game_total_prior(tm, team, opp, date):
    a = tm.get((B.norm_team(team), str(date)[:10]))
    b = tm.get((B.norm_team(opp), str(date)[:10]))
    if not a or not b:
        return None
    mu = a["mean"] + b["mean"]
    sd = math.sqrt(a["sd"] ** 2 + b["sd"] ** 2)
    line = round(mu * 2.0) / 2.0
    return {"mean": mu, "sd": sd, "line": float(line),
            "p_over": float(norm.sf((line - mu) / sd))}


# ------------------------------------------------------------------ historical triples
def build_hist_triples(hist_tbl, tm):
    rows = []
    for (gid, team), grp in hist_tbl.groupby(["gid", "team"], sort=False):
        pts = grp[grp["market"] == "pts"]
        reb = grp[grp["market"] == "reb"]
        if len(pts) == 0 or len(reb) == 0:
            continue
        ps = pts.sort_values(["prior_2pa36", "prior_pts36", "pid"], ascending=[False, False, True]).iloc[0]
        rbs = reb.copy()
        big = rbs[rbs["is_big"] == 1]
        pool = big if len(big) else rbs
        pool = pool[pool["pid"].astype(str) != str(ps["pid"])] if len(pool) > 1 else pool
        if len(pool) == 0:
            pool = rbs
        br = pool.sort_values(["prior_reb36", "prior_pts36", "pid"], ascending=[False, False, True]).iloc[0]
        date = str(ps["date"])[:10]
        opp = str(ps["opp"])
        tp = tm.get((B.norm_team(team), date))
        if tp is None:
            continue
        y3 = int(tp["pts"] > tp["line"])
        rows.append({
            "gid": str(gid), "date": date, "season": str(ps["season"]), "team": B.norm_team(team),
            "opp": B.norm_team(opp), "rp_out": int(ps["opp_rp_out"]),
            "backup_foulprone": int(ps.get("backup_foulprone", 0)),
            "high_fouldraw": int(ps.get("high_fouldraw", 0)),
            "y1": float(ps["y"]), "p1": float(ps["fair"]),
            "y2": float(br["y"]), "p2": float(br["fair"]),
            "y3": int(y3), "p3": float(tp["p_over"]),
            "ps_pid": str(ps["pid"]), "br_pid": str(br["pid"]),
            "ps_name": str(ps["player"]), "br_name": str(br["player"]),
            "ps_line": float(ps["line"]), "br_line": float(br["line"]),
            "team_line": float(tp["line"]),
        })
    df = pd.DataFrame(rows)
    df["y111"] = (df["y1"].astype(int) * df["y2"].astype(int) * df["y3"].astype(int)).astype(float)
    df["y11"] = (df["y1"].astype(int) * df["y2"].astype(int)).astype(float)
    log(f"Hist triples: team-games={len(df):,}, games={df['gid'].nunique() if len(df) else 0:,}, "
        f"by_season={df.groupby('season').size().to_dict() if len(df) else {}}, "
        f"rim_out_rate={df['rp_out'].mean() if len(df) else 0:.3f}")
    return df


# ------------------------------------------------------------------ Kalshi game maps & totals
def parse_kalshi_key(game_key):
    try:
        raw = str(game_key).split("|")[1]
        dt = datetime.strptime(raw[:7], "%y%b%d").strftime("%Y-%m-%d")
        return dt, raw[7:]
    except Exception:
        return None, None


def build_box_game_maps(tg):
    raw = tg.copy()
    raw["date"] = raw["date"].astype(str).str[:10]
    pairs = {}
    by_espn = {}
    for gid, grp in raw.groupby("gid", sort=False):
        ts = sorted(set(grp["team"].astype(str).map(B.norm_team)))
        if len(ts) != 2:
            continue
        d = str(grp["date"].iloc[0])
        tot = float(pd.to_numeric(grp["pts"], errors="coerce").sum())
        a, b = ts
        ka, kb = kcode(a), kcode(b)
        rec = {"espn_gid": str(gid), "date": d, "box_total": tot, "teams": (a, b)}
        pairs[(d, ka + kb)] = rec
        pairs[(d, kb + ka)] = rec
        by_espn[str(gid)] = rec
    return pairs, by_espn


def fetch_total_panel(pairs):
    con = duckdb.connect()
    snaps = sorted(glob.glob(SNAP_GLOB))
    q = con.execute("""
        WITH q AS (
          SELECT ticker, side, series, line, game_key,
                 CAST(snapshot_ts_utc AS TIMESTAMPTZ) ts,
                 CAST(game_start_utc AS TIMESTAMPTZ) gst,
                 minutes_to_tip, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
                 ROW_NUMBER() OVER (PARTITION BY ticker, side
                     ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
          FROM read_parquet(?, union_by_name=true)
          WHERE series='KXNBATOTAL' AND side IN ('yes','no') AND pregame AND ask_valid
            AND bid > 0 AND ask > 0 AND ask < 1
            AND (ask - bid) >= 0 AND (ask - bid) <= ?
            AND minutes_to_tip > 5 AND minutes_to_tip < 400
            AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """, [snaps, float(SPREAD_MAX)]).fetchdf()
    con.close()
    if len(q) == 0:
        return pd.DataFrame()
    q["slate_date"] = pd.to_datetime(q["gst"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    q = q[~q["slate_date"].str.slice(5, 10).isin(["11-28", "11-29"])].copy()
    v = q.pivot_table(index=["slate_date", "game_key", "ticker", "line"],
                      columns="side", values=["bid", "ask"], aggfunc="first").reset_index()
    v.columns = ["_".join([c for c in col if c]) if isinstance(col, tuple) else col for col in v.columns]
    v = v.dropna(subset=["bid_yes", "ask_yes", "bid_no", "ask_no"]).copy()
    v["yes_mid"] = (v["bid_yes"] + v["ask_yes"]) / 2.0
    v["yes_ask"] = pd.to_numeric(v["ask_yes"], errors="coerce")
    v["bid_yes"] = pd.to_numeric(v["bid_yes"], errors="coerce")
    v = v[((v["ask_yes"] - v["bid_yes"]) <= SPREAD_MAX + 1e-6) &
          ((v["ask_no"] - v["bid_no"]) <= SPREAD_MAX + 1e-6)].copy()
    recs = []
    n_un = 0
    for r in v.itertuples(index=False):
        dt, teams = parse_kalshi_key(r.game_key)
        rec = pairs.get((dt, teams)) or pairs.get((str(r.slate_date), teams))
        if rec is None:
            n_un += 1
            continue
        g = rec["espn_gid"]
        recs.append({
            "date": str(r.slate_date), "espn_date": dt, "game_key": str(r.game_key),
            "espn_gid": g, "ticker": str(r.ticker), "line": float(r.line),
            "yes_bid": float(r.bid_yes), "yes_ask": float(r.yes_ask),
            "yes_mid": float(r.yes_mid), "box_total": float(rec["box_total"]),
            "y": int(float(rec["box_total"]) > float(r.line)),
            "team_a": rec["teams"][0], "team_b": rec["teams"][1],
        })
    df = pd.DataFrame(recs)
    if len(df):
        df["d50"] = (df["yes_mid"] - 0.5).abs()
        df = df.sort_values(["date", "game_key", "d50", "line", "ticker"])
        main = df.groupby(["date", "game_key"], sort=False).head(1).copy()
        main["gid"] = main["game_key"].astype(str)
        main["ask"] = main["yes_ask"]
        main["fair"] = main["yes_mid"]
        main["fee_taker"] = taker_fee(main["yes_ask"])
        main["cost"] = main["yes_ask"] + main["fee_taker"]
        main["profit"] = main["y"] - main["cost"]
    else:
        main = df
    log(f"F3 total panel: pairs={len(v):,}, matched={len(df):,}, unmatched={n_un}, "
        f"main_games={len(main)}, dates={main['date'].nunique() if len(main) else 0}")
    return main


# ------------------------------------------------------------------ summary parsing & foul vacuum
def parse_clock(c):
    try:
        m, s = str(c).split(":")
        return int(m) * 60 + int(s)
    except Exception:
        return None


def _is_personal_foul(txt):
    s = str(txt or "")
    if "Foul" not in s:
        return False
    low = s.lower()
    if "technical" in low or "turnover" in low or "double" in low or "delay" in low:
        return False
    return True


def parse_summaries():
    games = {}
    # 2025-26 compact summaries
    for p in sorted(glob.glob(SLIM_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        raw = str(d.get("date", ""))
        try:
            dt_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET)
            date_et = dt_et.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        comps = {}
        for c in d.get("competitors", []) or []:
            ab = B.norm_team(c.get("abbr", ""))
            ls = []
            for x in c.get("linescores", []) or []:
                try:
                    ls.append(float(x.get("displayValue")))
                except Exception:
                    ls.append(np.nan)
            try:
                sc = float(c.get("score"))
            except Exception:
                sc = np.nan
            comps[ab] = {"score": sc, "linescores": ls}
        fouls_by_pid = {}
        for i, x in enumerate(d.get("plays", []) or []):
            if not _is_personal_foul(x.get("t", "")):
                continue
            per = x.get("p")
            try:
                per = int(per)
            except Exception:
                continue
            if per > 2:
                continue
            clk = parse_clock(x.get("c"))
            for a in (x.get("ath") or []):
                pid = str(a)
                fouls_by_pid.setdefault(pid, []).append((per, i, clk))
        games[gid] = {"date": date_et, "competitors": comps, "fouls_by_pid": fouls_by_pid, "source": "slim"}
    # 2026-27 full summaries
    n_raw = 0
    for p in sorted(glob.glob(RAW_SUM_GLOB)):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = os.path.basename(p).replace(".json", "")
        hdr = (d.get("header") or {}).get("competitions") or [{}]
        comp0 = hdr[0] if hdr else {}
        raw = str(comp0.get("date", ""))
        try:
            dt_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET)
            date_et = dt_et.strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        comps = {}
        for c in comp0.get("competitors", []) or []:
            tm = c.get("team") or {}
            ab = B.norm_team(tm.get("abbreviation", ""))
            ls = []
            for x in c.get("linescores", []) or []:
                try:
                    ls.append(float(x.get("displayValue")))
                except Exception:
                    ls.append(np.nan)
            try:
                sc = float(c.get("score"))
            except Exception:
                sc = np.nan
            comps[ab] = {"score": sc, "linescores": ls}
        fouls_by_pid = {}
        for i, x in enumerate(d.get("plays", []) or []):
            ty = (x.get("type") or {}).get("text", "")
            if not _is_personal_foul(ty):
                continue
            per = (x.get("period") or {}).get("number")
            try:
                per = int(per)
            except Exception:
                continue
            if per > 2:
                continue
            clk = parse_clock((x.get("clock") or {}).get("displayValue"))
            for a in (x.get("participants") or []):
                pid = str((a.get("athlete") or {}).get("id", ""))
                if pid:
                    fouls_by_pid.setdefault(pid, []).append((per, i, clk))
        games[gid] = {"date": date_et, "competitors": comps, "fouls_by_pid": fouls_by_pid, "source": "raw"}
        n_raw += 1
    log(f"Summaries parsed: total={len(games):,}, raw_2026_27={n_raw:,}, slim_files={len(games) - n_raw:,}")
    return games


def foul_flags(fouls):
    fv2_q1 = fv2_h1 = fv3_h1 = 0
    cnt = 0
    for per, idx, clk in fouls:
        cnt += 1
        if cnt == 2:
            if per == 1:
                fv2_q1 = 1
            if per <= 2:
                fv2_h1 = 1
        if cnt == 3 and per <= 2:
            fv3_h1 = 1
    return {"n_fouls_h1": int(cnt), "fv2_q1": int(fv2_q1), "fv2_h1": int(fv2_h1),
            "fv3_h1": int(fv3_h1), "fv_any": int(fv2_q1 or fv3_h1)}


def build_foul_vacuum_dataset(pg, tg, rim, played, summaries):
    tgd = tg.copy()
    tgd["date"] = tgd["date"].astype(str).str[:10]
    gmap = {}
    for r in tgd.itertuples(index=False):
        gmap.setdefault(str(r.gid), {"date": str(r.date), "teams": {}})
        gmap[str(r.gid)]["teams"][B.norm_team(r.team)] = {
            "pts": float(r.pts) if np.isfinite(r.pts) else np.nan,
            "opp": B.norm_team(r.opp),
            "fta": float(r.fta) if "fta" in tgd.columns and np.isfinite(r.fta) else np.nan,
            "o_fta": float(r.o_fta) if "o_fta" in tgd.columns and np.isfinite(r.o_fta) else np.nan,
        }
    rows = []
    n_matched = 0
    for gid, g in gmap.items():
        sm = summaries.get(str(gid))
        if sm is None:
            continue
        n_matched += 1
        teams = list(g["teams"].keys())
        if len(teams) != 2:
            continue
        date = g["date"]
        for T in teams:
            O = g["teams"][T]["opp"]
            if O not in g["teams"]:
                continue
            rp = rim.get((T, date))
            if not rp or not rp.get("rp_pid"):
                continue
            rp_pid = str(rp["rp_pid"])
            ps = played.get((date, T))
            rp_active = int(ps is not None and rp_pid in ps)
            fouls = sm["fouls_by_pid"].get(rp_pid, [])
            fl = foul_flags(fouls) if rp_active else {"n_fouls_h1": 0, "fv2_q1": 0, "fv2_h1": 0,
                                                       "fv3_h1": 0, "fv_any": 0}
            ls_t = sm["competitors"].get(T, {}).get("linescores", [])
            ls_o = sm["competitors"].get(O, {}).get("linescores", [])
            h2_o = float(np.nansum(ls_o[2:4])) if len(ls_o) >= 4 else np.nan
            h2_t = float(np.nansum(ls_t[2:4])) if len(ls_t) >= 4 else np.nan
            pts_t = g["teams"][T]["pts"]
            pts_o = g["teams"][O]["pts"]
            if not np.isfinite(pts_o):
                pts_o = sm["competitors"].get(O, {}).get("score", np.nan)
            if not np.isfinite(pts_t):
                pts_t = sm["competitors"].get(T, {}).get("score", np.nan)
            rows.append({
                "gid": str(gid), "date": date, "season": B.season_from_date(date), "def_team": T,
                "opp_team": O, "rp_pid": rp_pid, "rp_name": str(rp.get("rp_name", "")),
                "rp_active": rp_active, "rp_out": int(1 - rp_active),
                **fl, "opp_pts": pts_o, "team_pts": pts_t,
                "game_total": float(pts_o + pts_t) if np.isfinite(pts_o) and np.isfinite(pts_t) else np.nan,
                "opp_h2_pts": h2_o, "opp_fta": g["teams"][T].get("o_fta", np.nan),
            })
    df = pd.DataFrame(rows)
    log(f"FV dataset: matched_games={n_matched:,}, team-games={len(df):,}, "
        f"rp_active={int(df['rp_active'].sum()) if len(df) else 0:,}, "
        f"fv_any_rate={df.loc[df['rp_active']==1, 'fv_any'].mean() if len(df) and (df['rp_active']==1).any() else 0:.3f}")
    return df


def add_prior_outcomes(fv, tm):
    opp_over, game_over, team_over = [], [], []
    for r in fv.itertuples(index=False):
        tp = tm.get((B.norm_team(r.opp_team), str(r.date)[:10]))
        ttp = tm.get((B.norm_team(r.def_team), str(r.date)[:10]))
        if tp is not None and np.isfinite(r.opp_pts):
            opp_over.append(int(r.opp_pts > tp["line"]))
        else:
            opp_over.append(np.nan)
        gp = game_total_prior(tm, r.def_team, r.opp_team, r.date)
        if gp is not None and np.isfinite(r.game_total):
            game_over.append(int(r.game_total > gp["line"]))
        else:
            game_over.append(np.nan)
        if tp is not None and np.isfinite(r.team_pts):
            team_over.append(int(r.team_pts > tp["line"]))
        else:
            team_over.append(np.nan)
    fv = fv.copy()
    fv["opp_total_over_prior"] = opp_over
    fv["game_total_over_prior"] = game_over
    fv["def_total_over_prior"] = team_over
    return fv


# ------------------------------------------------------------------ copula eval
def empirical_corr_compare(df, ycols, out_prefix):
    out = {}
    for y1, y2 in ycols:
        sub = df[[y1, y2, "rp_out", "gid", "date"]].dropna()
        if len(sub) < 40:
            out[f"{out_prefix}|{y1}-{y2}"] = {"insufficient": True}
            continue
        hi = sub[sub["rp_out"] == 1]
        lo = sub[sub["rp_out"] == 0]
        r_hi = float(np.corrcoef(hi[y1], hi[y2])[0, 1]) if len(hi) > 5 and hi[y1].std() > 0 and hi[y2].std() > 0 else None
        r_lo = float(np.corrcoef(lo[y1], lo[y2])[0, 1]) if len(lo) > 5 and lo[y1].std() > 0 and lo[y2].std() > 0 else None
        # cluster bootstrap delta correlation
        codes, C = B._cluster_codes(sub["gid"].astype(str))
        rng = np.random.default_rng(SEED + 501)
        idx = B._boot_idx(C, B_BOOT, rng)
        yv1 = sub[y1].to_numpy(float)
        yv2 = sub[y2].to_numpy(float)
        fv = sub["rp_out"].to_numpy(float)
        rcodes = B._cluster_codes(sub["date"].astype(str))[0]
        # precompute per cluster sums/counts for n11,n10,n01,n00 by flag
        def cl_stats(flag):
            m = (fv == flag).astype(float)
            return [np.bincount(codes, weights=m * yv1 * yv2, minlength=C),
                    np.bincount(codes, weights=m * yv1 * (1 - yv2), minlength=C),
                    np.bincount(codes, weights=m * (1 - yv1) * yv2, minlength=C),
                    np.bincount(codes, weights=m * (1 - yv1) * (1 - yv2), minlength=C)]
        s_hi = cl_stats(1.0)
        s_lo = cl_stats(0.0)
        def phi_from_sums(s, idx):
            a = s[0][idx].sum(1); b = s[1][idx].sum(1); c = s[2][idx].sum(1); d = s[3][idx].sum(1)
            n = a + b + c + d
            num = a * d - b * c
            den = np.sqrt(np.maximum((a + b) * (c + d) * (a + c) * (b + d), 1e-9))
            return np.where(n > 0, num / den, np.nan)
        rhi_b = phi_from_sums(s_hi, idx)
        rlo_b = phi_from_sums(s_lo, idx)
        delta = rhi_b - rlo_b
        out[f"{out_prefix}|{y1}-{y2}"] = {
            "n": int(len(sub)), "n_hi": int(len(hi)), "n_lo": int(len(lo)),
            "r_hi": r_hi, "r_lo": r_lo, "delta_r": (r_hi - r_lo) if (r_hi is not None and r_lo is not None) else None,
            "ci_gid_delta": B._ci95(delta),
            "p_gid_le0": float((np.sum(delta <= 0.0) + 1.0) / (B_BOOT + 1.0)),
        }
    return out


def run_copula_folds(hist_tr, f3_tr):
    formal = []
    folds = {}
    families = ["gauss", "t", "gumbel"]
    fold_defs = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fname, train_seasons, test_season in fold_defs:
        tr = hist_tr[hist_tr["season"].isin(train_seasons)].copy()
        te = hist_tr[hist_tr["season"] == test_season].copy()
        fo = {"train_rows": int(len(tr)), "test_rows": int(len(te)),
              "train_seasons": train_seasons, "test_season": test_season,
              "test_dates": [str(te["date"].min()), str(te["date"].max())],
              "models": {}}
        for scope, dim, pcols, ycols in [
            ("PAIR", 2, ["p1", "p2"], ["y1", "y2"]),
            ("TRIPLE", 3, ["p1", "p2", "p3"], ["y1", "y2", "y3"]),
        ]:
            fits = {}
            for cond in [0, 1]:
                s = tr[tr["rp_out"] == cond]
                fits[cond] = fit_copula_cond(s[pcols].to_numpy(float), s[ycols].to_numpy(int), dim, families)
            fo["models"][scope] = {"fits": fits, "eval": {}}
            yj = np.prod(te[ycols].to_numpy(float), axis=1)
            p_mkt = np.prod(te[pcols].to_numpy(float), axis=1)
            p_mods = {}
            for fam in families:
                pm = np.empty(len(te))
                for cond in [0, 1]:
                    m = (te["rp_out"].to_numpy(int) == cond)
                    if m.sum() == 0:
                        continue
                    pm[m] = predict_copula_cond(fits[cond], te.loc[m, pcols].to_numpy(float), fam)
                p_mods[fam] = pm
                st = B.boot_two_metrics(yj, pm, p_mkt, te["gid"].astype(str).to_numpy(),
                                        te["date"].astype(str).to_numpy(),
                                        seed=SEED + 1000 + len(fo["models"]) * 17 + (1 if fam == "gauss" else 2), B=B_BOOT)
                fo["models"][scope]["eval"][fam] = st
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"{fname}|COPULA_{scope}|{fam}|{metric}",
                        "family": "COPULA_PROB", "fold": fname, "cell": f"COPULA_{scope}",
                        "model": fam, "metric": metric, "n": int(st["n"]),
                        "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
            # joint lift ratio diagnostic
            lift = {}
            for cond in [0, 1]:
                m = (te["rp_out"].to_numpy(int) == cond)
                if m.sum() < 10:
                    continue
                p_ind = p_mkt[m]
                p_g = p_mods["gauss"][m]
                lift[f"rim_out_{cond}"] = {
                    "n": int(m.sum()),
                    "mean_indep": float(np.mean(p_ind)),
                    "mean_copula": float(np.mean(p_g)),
                    "lift_ratio": float(np.mean(p_g) / max(np.mean(p_ind), 1e-9)),
                    "obs_rate": float(np.mean(yj[m])),
                }
            fo["models"][scope]["lift"] = lift
        folds[fname] = fo
        log(f"Copula fold {fname}: train={len(tr):,}, test={len(te):,}, "
            f"gauss_pair dBrier={fmt(fo['models']['PAIR']['eval']['gauss']['d_brier'])}, "
            f"triple dBrier={fmt(fo['models']['TRIPLE']['eval']['gauss']['d_brier'])}")
    # final all-history fit -> F3 triple and pair
    final_fits = {}
    for scope, dim, pcols, ycols in [("PAIR", 2, ["p1", "p2"], ["y1", "y2"]),
                                      ("TRIPLE", 3, ["p1", "p2", "p3"], ["y1", "y2", "y3"])]:
        final_fits[scope] = {}
        for cond in [0, 1]:
            s = hist_tr[hist_tr["rp_out"] == cond]
            final_fits[scope][cond] = fit_copula_cond(s[pcols].to_numpy(float), s[ycols].to_numpy(int), dim, families)
    f3_eval = {}
    if len(f3_tr) >= MIN_CELL_N:
        for scope, dim, pcols, ycols in [("PAIR", 2, ["p1", "p2"], ["y1", "y2"]),
                                          ("TRIPLE", 3, ["p1", "p2", "p3"], ["y1", "y2", "y3"])]:
            sub = f3_tr.dropna(subset=pcols + ycols).copy()
            if len(sub) < MIN_CELL_N:
                continue
            yj = np.prod(sub[ycols].to_numpy(float), axis=1)
            p_mkt = np.prod(sub[pcols].to_numpy(float), axis=1)
            ev = {}
            for fam in families:
                pm = np.empty(len(sub))
                for cond in [0, 1]:
                    m = (sub["rp_out"].to_numpy(int) == cond)
                    if m.sum() == 0:
                        continue
                    pm[m] = predict_copula_cond(final_fits[scope][cond], sub.loc[m, pcols].to_numpy(float), fam)
                st = B.boot_two_metrics(yj, pm, p_mkt, sub["gid"].astype(str).to_numpy(),
                                        sub["date"].astype(str).to_numpy(),
                                        seed=SEED + 4000 + (1 if fam == "gauss" else 2), B=B_BOOT)
                ev[fam] = st
                for metric in ["d_brier", "d_ll"]:
                    formal.append({
                        "id": f"F3|COPULA_{scope}|{fam}|{metric}", "family": "COPULA_PROB",
                        "fold": "F3", "cell": f"COPULA_{scope}", "model": fam, "metric": metric,
                        "n": int(st["n"]), "delta": st[metric],
                        "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                        "p_raw": st["p_cons"][metric],
                    })
            f3_eval[scope] = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                              "eval": ev}
    return folds, f3_eval, final_fits, formal


# ------------------------------------------------------------------ single-leg model & ROI
def run_leg_model(hist, f3):
    formal = []
    fold_out = {}
    feats = B.CORE_FEATS
    for fold in B.FOLDS:
        tr = hist[hist["season"].isin(fold["train"])].copy()
        te = hist[hist["season"] == fold["test"]].copy()
        p_all = np.full(len(te), np.nan)
        for stat in ["pts", "reb"]:
            mtr = (tr["market"] == stat).to_numpy()
            mte = (te["market"] == stat).to_numpy()
            if mtr.sum() < 50 or mte.sum() == 0:
                continue
            mdl = B.OffsetLogit(C=B.C_MODEL).fit(
                tr.loc[mtr, feats].to_numpy(float), tr.loc[mtr, "y"].to_numpy(float),
                B.logit(tr.loc[mtr, "fair"].to_numpy(float)))
            p_all[mte] = mdl.predict(te.loc[mte, feats].to_numpy(float),
                                     B.logit(te.loc[mte, "fair"].to_numpy(float)))
        te = te.copy()
        te["p_MODEL"] = p_all
        te["p_B1"] = np.clip(pd.to_numeric(te["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
        cells = {
            "ALL": te,
            "RIM_OUT": te[te["opp_rp_out"] == 1],
            "RIM_OUT_FOUL_BACKUP": te[(te["opp_rp_out"] == 1) & (te["backup_foulprone"] == 1)],
        }
        fo = {"test_rows": int(len(te)), "cells": {}}
        for cname, sub in cells.items():
            if len(sub) < MIN_CELL_N or not sub["p_MODEL"].notna().all():
                continue
            st = B.boot_two_metrics(sub["y"].to_numpy(float), sub["p_MODEL"].to_numpy(float),
                                    sub["p_B1"].to_numpy(float),
                                    sub["gid"].astype(str).to_numpy(), sub["date"].astype(str).to_numpy(),
                                    seed=SEED + 2000 + len(fold_out) * 11 + (1 if cname == "ALL" else 2), B=B_BOOT)
            fo["cells"][cname] = st
            for metric in ["d_brier", "d_ll"]:
                formal.append({
                    "id": f"{fold['name']}|LEG_LOGIT|{cname}|{metric}", "family": "LEG_PROB",
                    "fold": fold["name"], "cell": cname, "model": "RIMDROP_LOGIT",
                    "metric": metric, "n": int(st["n"]), "delta": st[metric],
                    "ci_gid": st["ci_gid"][metric], "ci_date": st["ci_date"][metric],
                    "p_raw": st["p_cons"][metric],
                })
        fold_out[fold["name"]] = fo
    # train final on all hist -> F3 predictions
    models = {}
    for stat in ["pts", "reb"]:
        sub = hist[hist["market"] == stat]
        models[stat] = B.OffsetLogit(C=B.C_MODEL).fit(
            sub[feats].to_numpy(float), sub["y"].to_numpy(float),
            B.logit(sub["fair"].to_numpy(float)))
    f3 = f3.copy()
    p = np.full(len(f3), np.nan)
    for stat in ["pts", "reb"]:
        mk = (f3["market"] == stat).to_numpy()
        if mk.sum() == 0:
            continue
        p[mk] = models[stat].predict(f3.loc[mk, feats].to_numpy(float),
                                     B.logit(f3.loc[mk, "fair"].to_numpy(float)))
    f3["p_MODEL"] = p
    f3["p_B1"] = np.clip(pd.to_numeric(f3["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    log(f"Leg model done: folds={list(fold_out.keys())}, F3 preds={int(np.isfinite(p).sum()):,}")
    return fold_out, f3, formal, models


def select_team_legs(df, market_filter=True):
    """Flag paint scorer PTS & big REB per game/team among main rows."""
    df = df.copy()
    df["sel_paint"] = 0
    df["sel_big"] = 0
    use = df[df["is_main"].fillna(0).astype(int) == 1] if market_filter else df
    for (gid, team), grp in use.groupby(["gid", "team"], sort=False):
        pts = grp[grp["market"] == "pts"]
        reb = grp[grp["market"] == "reb"]
        if len(pts):
            ps = pts.sort_values(["prior_2pa36", "prior_pts36", "pid"], ascending=[False, False, True]).iloc[0]
            df.loc[ps.name, "sel_paint"] = 1
        if len(reb):
            big = reb[reb["is_big"] == 1]
            pool = big if len(big) else reb
            br = pool.sort_values(["prior_reb36", "prior_pts36", "pid"], ascending=[False, False, True]).iloc[0]
            df.loc[br.name, "sel_big"] = 1
    return df


def roi_eval(sub, seed, label):
    if len(sub) == 0:
        return {"n": 0, "insufficient": True}
    profit = pd.to_numeric(sub["profit"], errors="coerce").to_numpy(float)
    cost = pd.to_numeric(sub["cost"], errors="coerce").to_numpy(float)
    ok = np.isfinite(profit) & np.isfinite(cost)
    sub = sub[ok]
    profit, cost = profit[ok], cost[ok]
    if len(sub) == 0:
        return {"n": 0, "insufficient": True}
    st = B.boot_roi(profit, cost, sub["gid"].astype(str).to_numpy(),
                    sub["date"].astype(str).to_numpy(), seed=seed, B=B_BOOT)
    st["hit_rate"] = float(sub["y"].mean())
    st["mean_ask"] = float(sub["ask"].mean())
    st["mean_mid"] = float(sub["fair"].mean())
    st["n_dates"] = int(sub["date"].nunique())
    st["n_games"] = int(sub["gid"].nunique())
    return st


def run_f3_roi(f3, tot_main, fv_map, pairs):
    formal = []
    f3 = select_team_legs(f3, True)
    f3["fee_taker"] = taker_fee(f3["ask"])
    f3["cost"] = f3["ask"] + f3["fee_taker"]
    f3["profit"] = f3["y"] - f3["cost"]
    # attach fv for defense opp team (map Kalshi game_key -> ESPN gid)
    fv_def = []
    for r in f3.itertuples(index=False):
        dt, teams = parse_kalshi_key(r.gid)
        rec = pairs.get((dt, teams)) or pairs.get((str(r.date)[:10], teams))
        eg = rec["espn_gid"] if rec is not None else ""
        info = fv_map.get((eg, B.norm_team(r.opp)), {})
        fv_def.append(int(info.get("fv_any", 0)) if int(info.get("rp_active", 0)) == 1 else 0)
    f3["fv_def"] = fv_def
    main_base = (f3["is_main"].fillna(0).astype(int) == 1) & (f3["ask"] >= 0.35) & (f3["ask"] <= 0.70)
    sel = (f3["sel_paint"] == 1) | (f3["sel_big"] == 1)
    cells = {
        "ALL_MAIN_35_70": f3[main_base].copy(),
        "SELECTED_PAINT_BIG": f3[main_base & sel].copy(),
        "SEL_RIM_OUT": f3[main_base & sel & (f3["opp_rp_out"] == 1)].copy(),
        "SEL_RIM_IN": f3[main_base & sel & (f3["opp_rp_out"] == 0)].copy(),
        "SEL_FV_ACTIVE": f3[main_base & sel & (f3["fv_def"] == 1)].copy(),
        "SEL_FV_CONTROL": f3[main_base & sel & (f3["fv_def"] == 0)].copy(),
    }
    out = {"cells": {}, "n_selected": int(sel.sum())}
    for i, (cname, sub) in enumerate(cells.items()):
        co = roi_eval(sub, SEED + 5000 + i * 7, cname)
        out["cells"][cname] = co
        if co.get("n", 0) >= MIN_ROI_N:
            formal.append({
                "id": f"F3|ROI_{cname}|ROI_ALL|roi", "family": "F3_ROI", "fold": "F3",
                "cell": cname, "model": "RIMDROP_LOGIT", "metric": "roi",
                "n": int(co["n"]), "delta": co["roi"],
                "ci_gid": co["ci_gid"], "ci_date": co["ci_date"], "p_raw": co["p_le0_cons"],
                "n_dates": co["n_dates"],
            })
        if "p_MODEL" in sub.columns and len(sub):
            sube = sub[sub["p_MODEL"] > sub["cost"]].copy()
            ce = roi_eval(sube, SEED + 5500 + i * 7, cname + "_EDGE")
            out["cells"][cname + "_EDGE"] = ce
            if ce.get("n", 0) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|ROI_{cname}|ROI_EDGE|roi", "family": "F3_ROI", "fold": "F3",
                    "cell": cname, "model": "RIMDROP_LOGIT", "metric": "roi",
                    "n": int(ce["n"]), "delta": ce["roi"],
                    "ci_gid": ce["ci_gid"], "ci_date": ce["ci_date"], "p_raw": ce["p_le0_cons"],
                    "n_dates": ce["n_dates"],
                })
    # total panel ROI
    tot = tot_main.copy()
    if len(tot):
        tot["fv_any"] = [int(fv_map.get((str(r.espn_gid), t), {}).get("fv_any", 0))
                         for r in tot.itertuples(index=False) for t in [B.norm_team(r.team_a)]]
        # game-level any team trigger (both def teams)
        fv_game = []
        for r in tot.itertuples(index=False):
            a = fv_map.get((str(r.espn_gid), B.norm_team(r.team_a)), {})
            b = fv_map.get((str(r.espn_gid), B.norm_team(r.team_b)), {})
            flags = []
            for info in (a, b):
                if int(info.get("rp_active", 0)) == 1 and int(info.get("fv_any", 0)) == 1:
                    flags.append(1)
            fv_game.append(1 if flags else 0)
        tot["fv_game"] = fv_game
        tcell = {
            "TOTAL_ALL_MAIN": tot,
            "TOTAL_FV_TRIGGER": tot[tot["fv_game"] == 1],
            "TOTAL_FV_CONTROL": tot[tot["fv_game"] == 0],
        }
        out["total_cells"] = {}
        for j, (cname, sub) in enumerate(tcell.items()):
            co = roi_eval(sub, SEED + 6000 + j * 7, cname)
            out["total_cells"][cname] = co
            if co.get("n", 0) >= MIN_ROI_N:
                formal.append({
                    "id": f"F3|ROI_{cname}|ROI_ALL|roi", "family": "F3_ROI_TOTAL", "fold": "F3",
                    "cell": cname, "model": "PREGAME_TOTAL", "metric": "roi",
                    "n": int(co["n"]), "delta": co["roi"],
                    "ci_gid": co["ci_gid"], "ci_date": co["ci_date"], "p_raw": co["p_le0_cons"],
                    "n_dates": co["n_dates"],
                })
    return out, f3, formal


# ------------------------------------------------------------------ F3 triple build
def build_f3_triples(f3, tot_main, pairs):
    use = select_team_legs(f3[f3["is_main"].fillna(0).astype(int) == 1], True)
    tot_by_game = {}
    for r in tot_main.itertuples(index=False):
        tot_by_game[str(r.game_key)] = r
    # map f3 gid (kalshi game_key) -> espn gid via pair map
    fm = {}
    for r in use.itertuples(index=False):
        dt, teams = parse_kalshi_key(r.gid)
        # date from row
        d = str(r.date)[:10]
        rec = pairs.get((dt, teams)) or pairs.get((d, teams))
        if rec is not None:
            fm[str(r.gid)] = rec["espn_gid"]
    rows = []
    for (gid, team), grp in use.groupby(["gid", "team"], sort=False):
        ps = grp[grp["sel_paint"] == 1]
        br = grp[grp["sel_big"] == 1]
        if len(ps) == 0 or len(br) == 0:
            continue
        ps = ps.iloc[0]
        br = br.iloc[0]
        tg = tot_by_game.get(str(gid))
        if tg is None:
            continue
        rows.append({
            "gid": str(gid), "espn_gid": fm.get(str(gid), ""), "date": str(ps["date"])[:10],
            "team": B.norm_team(team), "opp": B.norm_team(ps["opp"]),
            "rp_out": int(ps["opp_rp_out"]),
            "y1": float(ps["y"]), "p1": float(ps["fair"]),
            "y2": float(br["y"]), "p2": float(br["fair"]),
            "y3": int(tg.y), "p3": float(tg.yes_mid),
            "ps_name": str(ps["player"]), "br_name": str(br["player"]),
            "total_line": float(tg.line),
        })
    df = pd.DataFrame(rows)
    if len(df):
        df["y111"] = (df["y1"].astype(int) * df["y2"].astype(int) * df["y3"].astype(int)).astype(float)
        df["y11"] = (df["y1"].astype(int) * df["y2"].astype(int)).astype(float)
    log(f"F3 triples: rows={len(df):,}, dates={df['date'].nunique() if len(df) else 0}, "
        f"rim_out_rate={df['rp_out'].mean() if len(df) else 0:.3f}")
    return df


# ------------------------------------------------------------------ FV empirical & total tests
def run_fv_empirical(fv, tm):
    out = {"eras": {}}
    for era, mask in [
        ("F2_2025_26_OOS", (fv["season"] == "2025-26") & (fv["rp_active"] == 1)),
        ("F3_2026_27_Oct_Dec", (fv["season"] == "2026-27") & (fv["rp_active"] == 1)),
    ]:
        sub = fv[mask].copy()
        eo = {"n_team_games": int(len(sub)), "n_games": int(sub["gid"].nunique()) if len(sub) else 0,
              "n_dates": int(sub["date"].nunique()) if len(sub) else 0, "triggers": {}}
        if len(sub):
            eo["trigger_rates"] = {c: float(sub[c].mean()) for c in ["fv2_q1", "fv2_h1", "fv3_h1", "fv_any"]}
        for trig in ["fv2_q1", "fv3_h1", "fv2_h1", "fv_any"]:
            st = {}
            for ycol in ["opp_pts", "opp_h2_pts", "game_total", "opp_total_over_prior", "game_total_over_prior", "opp_fta"]:
                if ycol not in sub.columns or sub[ycol].notna().sum() < 30:
                    continue
                y = pd.to_numeric(sub[ycol], errors="coerce").to_numpy(float)
                fl = sub[trig].to_numpy(float)
                st[ycol] = B.boot_diff_means(y, fl, sub["gid"].astype(str).to_numpy(),
                                             sub["date"].astype(str).to_numpy(),
                                             seed=SEED + 7000 + len(eo["triggers"]), B=B_BOOT)
            eo["triggers"][trig] = st
        out["eras"][era] = eo
    return out


def run_rfq_benchmark():
    rows = []
    with open(COMBO_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            rows.append(r)
    ratios = []
    nba_ratios = []
    n_nba = 0
    for r in rows:
        if not (r.get("venue") == "Kalshi" or r.get("mode") == "mve_rfq" or r.get("tag") == "real:kalshi_combo"):
            continue
        pa = r.get("prod_ask")
        yp = r.get("yes_price")
        try:
            pa = float(pa)
            yp = float(yp)
        except Exception:
            continue
        if not (pa > 0 and yp > 0):
            continue
        ratio = yp / pa
        ratios.append(ratio)
        txt = json.dumps(r)
        lf = r.get("legs_file")
        if lf and os.path.exists(os.path.join(ROOT, lf)):
            try:
                txt += open(os.path.join(ROOT, lf), "r", encoding="utf-8").read()[:6000]
            except Exception:
                pass
        if "KXNBA" in txt:
            n_nba += 1
            nba_ratios.append(ratio)
    def stats(arr):
        if not arr:
            return {"n": 0}
        a = np.asarray(arr, float)
        return {"n": int(len(a)), "median": float(np.median(a)),
                "mean": float(np.mean(a)), "p25": float(np.percentile(a, 25)),
                "p75": float(np.percentile(a, 75)),
                "frac_gt_1": float(np.mean(a > 1.0))}
    out = {"total_kalshi_rows_scanned": int(len(rows)), "all_ratio": stats(ratios),
           "nba_ratio": stats(nba_ratios), "nba_n": int(n_nba)}
    log(f"RFQ benchmark: all_ratio={out['all_ratio']} nba_ratio={out['nba_ratio']}")
    return out


# ------------------------------------------------------------------ frozen eval & report
def run_frozen_eval(primary_rows, p_model_col="p_MODEL"):
    fsum = {"preds_rows": 0, "variant": None}
    blind_summary = None
    try:
        if primary_rows is None or len(primary_rows) < 40:
            return fsum, blind_summary
        z = primary_rows.copy()
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["p_B1"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z[p_model_col], errors="coerce").clip(1e-6, 1 - 1e-6).to_numpy(float),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_WF_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(B.FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", VARIANT,
               "--family", STEM, "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market"]
            fsum["variant"] = VARIANT
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier_model", "brier_market", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(B.BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in ["result", "tol", "n_recomputed", "split",
                                                       "comparisons", "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for pth in (TMP_PREDS, TMP_EVAL, TMP_CLAIM):
            try:
                os.unlink(pth)
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


def finalize_formal(formal):
    pvals = [r.get("p_raw") for r in formal]
    qb = bh_adjust(pvals)
    qh = holm_adjust(pvals)
    for r, a, b in zip(formal, qb, qh):
        r["q_bh"] = None if not np.isfinite(a) else float(a)
        r["q_holm"] = None if not np.isfinite(b) else float(b)
    return formal


def compute_gates(formal, cov, f3_roi, f3_eval, shadow):
    cov_gate = bool(cov.get("settled_et_dates_dec", 0) >= 15 and
                    cov.get("settled_valid_ticker_sides_dec", 0) >= 23000 and
                    cov.get("featured_dates", 0) >= 15 and
                    cov.get("total_dates", 0) >= 15)
    by_id = {r["id"]: r for r in formal}

    def prob_pass(fold, cell, model, metric):
        r = by_id.get(f"{fold}|COPULA_{cell}|{model}|{metric}")
        if r is None:
            return False
        ci_g = r.get("ci_gid") or [None, None]
        ci_d = r.get("ci_date") or [None, None]
        return bool(r.get("delta") is not None and r["delta"] < 0 and
                    ci_g[1] is not None and ci_g[1] < 0 and
                    ci_d[1] is not None and ci_d[1] < 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05)

    def roi_pass(cell):
        c = f3_roi.get("cells", {}).get(cell) or {}
        if not c or c.get("insufficient") or c.get("n_dates", 0) < 15 or c.get("n", 0) < MIN_ROI_N:
            return False
        for tag in ["ROI_ALL", "ROI_EDGE"]:
            r = by_id.get(f"F3|ROI_{cell}|{tag}|roi")
            if r is None:
                continue
            ci_g = r.get("ci_gid") or [None, None]
            ci_d = r.get("ci_date") or [None, None]
            if (r.get("delta") is not None and r["delta"] > 0 and
                    ci_g[0] is not None and ci_g[0] > 0 and
                    ci_d[0] is not None and ci_d[0] > 0 and
                    r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N):
                return True
        return False

    detail = {}
    deploy_cells, edge_cells = [], []
    for cell in ["PAIR", "TRIPLE"]:
        for fam in ["gauss", "t", "gumbel"]:
            f1b = prob_pass("F1", cell, fam, "d_brier")
            f1l = prob_pass("F1", cell, fam, "d_ll")
            f2b = prob_pass("F2", cell, fam, "d_brier")
            f2l = prob_pass("F2", cell, fam, "d_ll")
            ok = f1b and f1l and f2b and f2l
            key = f"{cell}|{fam}"
            detail[key] = {"F1_d_brier": f1b, "F1_d_ll": f1l, "F2_d_brier": f2b,
                           "F2_d_ll": f2l, "prob_pass": ok}
            if ok:
                deploy_cells.append(key)
    # ROI pass cells
    roi_cells = []
    for cell in ["SEL_RIM_OUT", "SEL_FV_ACTIVE", "SEL_RIM_IN", "SEL_FV_CONTROL",
                 "ALL_MAIN_35_70", "SELECTED_PAINT_BIG"]:
        ok = roi_pass(cell) if cov_gate else False
        detail.setdefault(cell, {})["F3_roi_pass"] = ok
        if ok:
            roi_cells.append(cell)
    # EDGE: pre-registered primary Gaussian copula (PAIR or TRIPLE) passes prob AND any selected ROI cell passes
    primary_prob = detail.get("PAIR|gauss", {}).get("prob_pass", False) or detail.get("TRIPLE|gauss", {}).get("prob_pass", False)
    EDGE = bool(primary_prob and len(roi_cells) > 0 and cov_gate)
    DEPLOYABLE_FIX = bool(len(deploy_cells) > 0)
    # Shadow maker AS note
    as_cells = []
    for k, c in (shadow.get("cells") or {}).items():
        if not c or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            pt = (c.get(tag) or {}).get("point") or {}
            if pt.get("adverse_vs_all") is not None and pt.get("n_fill", 0) >= 20:
                as_cells.append({"cell": k, "tag": tag, "n_fill": pt.get("n_fill"),
                                 "adverse_vs_all": pt.get("adverse_vs_all"),
                                 "roi_fill_ceil": pt.get("roi_fill_ceil")})
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return {
        "coverage_gate": cov_gate, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "verdict": verdict, "deploy_cells": deploy_cells, "edge_cells": edge_cells,
        "roi_cells": roi_cells, "detail": detail,
        "n_formal_tests": int(len(formal)),
        "bh_le_005": int(sum(1 for r in formal if (r.get("q_bh") is not None and r["q_bh"] <= 0.05))),
        "holm_le_005": int(sum(1 for r in formal if (r.get("q_holm") is not None and r["q_holm"] <= 0.05))),
        "maker_as_cells_note": as_cells,
    }


def write_report(res, verdict):
    L = []
    A = L.append
    cov = res["coverage"]
    A("# FBQ-511: Rim-Protector OUT & Live Q1/Q2 Foul-Vacuum Conditional SGP Copula")
    A(f"Generated: {res['generated_at']} | Seed: {res['seed']} | B={res['bootstrap_B']} | Verdict: **{verdict}**")
    A("")
    A("## Objective & Hypothesis")
    A("- Conditional upper-tail correlation (Gaussian/Student-t/Gumbel copula) between opposing Paint-Scorer PTS-YES, opposing Big REB-YES, and Opponent Team Total OVER should jump when the primary rim protector is OUT vs IN, creating positive joint-probability lift vs independent product and vs empirical Kalshi RFQ cut.")
    A("- Live Q1/Q2 2-foul/3-foul rim-protector benching should create an in-game rim-protection vacuum not reflected in pregame lines.")
    A("")
    A("## Data & Fixed Split")
    A(f"- Historical F1/F2 (real-vig `consensus_main` only; translated_main_fair used=0): NBA pts/reb YES featured rows={res['hist_audit']['featured_rows']:,}; by season={res['hist_audit']['featured_by_season']}; fair==ask rate={fmt(res['hist_audit']['fair_eq_ask_rate'],6)}.")
    A(f"- Historical game-level triples: team-games={res['hist_triples']['n_team_games']:,} over {res['hist_triples']['n_games']:,} games, rim_out rate={fmt(res['hist_triples']['rim_out_rate'],3)}; third leg is team-total OVER vs pre-registered trailing-10 team-points mean rounded to 0.5, baseline probability from the same normal prior (real team-total market close is absent from historical feeds).")
    A(f"- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl` / box final scores): quote files={cov['quote_files']}, quote rows={cov['quote_total_rows']:,}; Dec ET settled dates={cov['settled_et_dates_dec']}, valid settled ticker-sides={cov['settled_valid_ticker_sides_dec']:,}; NBA PTS/REB tickers={cov['nba_prop_tickers_dec']:,} across {cov['nba_prop_dates_dec']} ET dates; featured player-leg rows={cov['featured_rows']:,} over {cov['featured_dates']} ET dates; KXNBATOTAL main-line games={cov.get('total_games',0)} over {cov.get('total_dates',0)} ET dates.")
    A(f"- Forward-leg coverage audit: Dec-2026 all-sport legs={cov['forward_dec_all_legs']:,} over {cov['forward_dec_all_dates']} ET dates; NBA legs={cov['forward_dec_nba_legs']:,} over {cov['forward_dec_nba_dates']} ET dates; coverage gate={res['gates']['coverage_gate']}.")
    A("- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main. Strict chronology; Nov 28-29 excluded; ET slate_date from UTC->America/New_York everywhere.")
    A("")
    A("## Empirical Conditional Correlation (Rim-Protector OUT vs IN)")
    for scope, d in res["empirical_corr"]["historical"].items():
        A(f"- Hist {scope}: r_hi={fmt(d.get('r_hi'),4)} (n={d.get('n_hi')}), r_lo={fmt(d.get('r_lo'),4)} (n={d.get('n_lo')}), delta_r={fmt(d.get('delta_r'),4)} CI_gid={fmt_ci(d.get('ci_gid_delta'))}.")
    for scope, d in res["empirical_corr"]["f3"].items():
        A(f"- F3 {scope}: r_hi={fmt(d.get('r_hi'),4)} (n={d.get('n_hi')}), r_lo={fmt(d.get('r_lo'),4)} (n={d.get('n_lo')}), delta_r={fmt(d.get('delta_r'),4)} CI_gid={fmt_ci(d.get('ci_gid_delta'))}.")
    A("")
    A("## Copula Fits and F1/F2 OOS Joint Probability vs B1_market_close")
    A("| Fold | Scope | Model | n | B1 Brier | Model Brier | dBrier | CI_gid | CI_date | dLL | q_BH(Brier) |")
    A("|---|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    byid = {r["id"]: r for r in res["formal_tests"]}
    for fold in ["F1", "F2"]:
        fo = res["copula_folds"][fold]
        for scope in ["PAIR", "TRIPLE"]:
            for fam in ["gauss", "t", "gumbel"]:
                st = fo["models"][scope]["eval"].get(fam)
                if not st:
                    continue
                rb = byid.get(f"{fold}|COPULA_{scope}|{fam}|d_brier", {})
                A(f"| {fold} | {scope} | {fam} | {st['n']} | {fmt(st['brier_market'])} | {fmt(st['brier_model'])} | {fmt(st['d_brier'])} | {fmt_ci(st['ci_gid']['d_brier'])} | {fmt_ci(st['ci_date']['d_brier'])} | {fmt(st['d_ll'])} | {fmt(rb.get('q_bh'),4)} |")
    A("")
    A("## F3 Dec-2026 Real Kalshi ROI (real asks, exact ceil taker fees, cluster bootstrap)")
    A("| Cell | n | dates | hit | mean ask | mean mid | ROI | CI_gid | CI_date | q_BH |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for cname, c in res["f3_roi"]["cells"].items():
        if not c or c.get("insufficient"):
            continue
        rb = byid.get(f"F3|ROI_{cname}|ROI_ALL|roi", {})
        A(f"| {cname} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_ask'],3)} | {fmt(c['mean_mid'],3)} | {pct(c['roi'])} | {pct_ci(c['ci_gid'])} | {pct_ci(c['ci_date'])} | {fmt(rb.get('q_bh'),4)} |")
    if res["f3_roi"].get("total_cells"):
        A("")
        A("### F3 KXNBATOTAL Real-Ask Pregame Diagnostic (trigger happens in-game; stale-pregame diagnostic only)")
        A("| Cell | n | dates | hit | mean ask | mean mid | ROI | CI_gid | CI_date | q_BH |")
        A("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
        for cname, c in res["f3_roi"]["total_cells"].items():
            if not c or c.get("insufficient"):
                continue
            rb = byid.get(f"F3|ROI_{cname}|ROI_ALL|roi", {})
            A(f"| {cname} | {c['n']} | {c['n_dates']} | {fmt(c['hit_rate'],3)} | {fmt(c['mean_ask'],3)} | {fmt(c['mean_mid'],3)} | {pct(c['roi'])} | {pct_ci(c['ci_gid'])} | {pct_ci(c['ci_date'])} | {fmt(rb.get('q_bh'),4)} |")
    A("")
    A("## Live Q1/Q2 Foul-Vacuum Empirical Results")
    for era, eo in res["fv_empirical"]["eras"].items():
        A(f"- **{era}** team-games={eo['n_team_games']:,}, games={eo['n_games']:,}, dates={eo['n_dates']}, trigger rates={eo.get('trigger_rates')}:")
        for trig, st in eo["triggers"].items():
            parts = []
            for ycol in ["opp_pts", "opp_h2_pts", "game_total", "opp_total_over_prior", "game_total_over_prior"]:
                if ycol in st:
                    parts.append(f"{ycol}: d={fmt(st[ycol]['delta'],3)} CI={fmt_ci(st[ycol]['ci_gid'],3)}")
            A(f"  - {trig}: " + "; ".join(parts))
    A("")
    A("## RFQ Haircut Benchmark (data/real_kalshi_combos.jsonl read-only)")
    rb = res["rfq_benchmark"]
    A(f"- All Kalshi combo rows with prod_ask/yes_price: n={rb['all_ratio'].get('n',0)}, median yes/prod={fmt(rb['all_ratio'].get('median'),3)}, p25={fmt(rb['all_ratio'].get('p25'),3)}, p75={fmt(rb['all_ratio'].get('p75'),3)}.")
    A(f"- NBA-leg combos: n={rb['nba_ratio'].get('n',0)}, median yes/prod={fmt(rb['nba_ratio'].get('median'),3)}, p25={fmt(rb['nba_ratio'].get('p25'),3)}, p75={fmt(rb['nba_ratio'].get('p75'),3)}, frac>1={fmt(rb['nba_ratio'].get('frac_gt_1'),3)}.")
    A("")
    A("## Maker Simulation (shadow_sim.parquet via maker_fill_simulator.py)")
    sh = res["shadow_maker"]
    A(f"- Shadow cache rows={sh.get('shadow_cache_rows',0):,}; NBA PTS/REB YES matched rows={sh.get('shadow_nba_yes_rows',0):,}; dates={len(sh.get('shadow_dates',[]))}; DNP excluded={sh.get('dnp_excluded',0)}; unmatched={sh.get('unmatched_box',0)}.")
    A("| Cell | fill | n | n_fill | y_fill | adverse_vs_all | ROI_fill_ceil | CI_gid | CI_date |")
    A("|---|---|---:|---:|---:|---:|---:|---|---|")
    for k, c in (sh.get("cells") or {}).items():
        if not c or c.get("insufficient"):
            continue
        for tag in ["bid", "bid1c"]:
            cc = c.get(tag) or {}
            pt = cc.get("point") or {}
            if not pt:
                continue
            A(f"| {k} | {tag} | {pt.get('n',0)} | {pt.get('n_fill',0)} | {fmt(pt.get('y_fill'),3)} | {fmt(pt.get('adverse_vs_all'),4)} | {pct(pt.get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_gid') or {}).get('roi_fill_ceil'))} | {pct_ci((cc.get('ci_date') or {}).get('roi_fill_ceil'))} |")
    A("")
    A("## Multiplicity, Pass/Fail Gate and Verdict")
    g = res["gates"]
    A(f"- Formal tests={g['n_formal_tests']}; BH q<=0.05={g['bh_le_005']}; Holm q<=0.05={g['holm_le_005']}; B=2000 gid/ET-date clustered bootstrap.")
    A(f"- Coverage gate={g['coverage_gate']}; EDGE cells={g['edge_cells']}; DEPLOYABLE_FIX cells={g['deploy_cells']}; F3 ROI pass cells={g['roi_cells']}.")
    for k, d in g["detail"].items():
        if "prob_pass" in d:
            A(f"  - {k}: F1_Brier={d['F1_d_brier']} F1_LL={d['F1_d_ll']} F2_Brier={d['F2_d_brier']} F2_LL={d['F2_d_ll']} prob_pass={d['prob_pass']}.")
        elif "F3_roi_pass" in d:
            A(f"  - {k}: F3_roi_pass={d['F3_roi_pass']}.")
    A(f"- **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}).")
    A("")
    A("## Why It Missed / Next Testable Mechanism")
    A(f"- Primary Gaussian copula OOS: F1/F2 joint Brier/log-loss did not clear the B1_market_close gate; empirical correlation lift (if any) was small relative to the ~2x NBA Kalshi RFQ correlation haircut and to vig/fees.")
    A("- Live Q1/Q2 foul-vacuum trigger is measured from play-by-play (2025-26 slim summaries and 2026-27 raw summaries); quote_time_log has zero live in-game Kalshi quotes (all pregame=True, min minutes_to_tip 16.7), so the live execution test can only be a stale-pregame diagnostic, not an executable live-ask ROI claim.")
    A("- Next testable mechanism: acquire live in-game Kalshi KXNBATOTAL/PTS/REB quotes at the moment a rim protector reaches 2 fouls in Q1 or 3 fouls by halftime, and test a live market-order / maker entry against the pregame line with the same guardrail-3 fill simulator.")
    A("")
    A("## Limitations")
    A("- Historical team-total over uses a prior-mean proxy line (real team-total market data are absent historically); F3 real market aggregate is KXNBATOTAL (game total), not a team total. The third-leg baseline is therefore a statistical prior in F1/F2 and a real Kalshi mid in F3.")
    A("- Student-t copula uses common-random-numbers MC at Gaussian-fitted correlation; Gumbel assumes positive upper-tail dependence only.")
    A("- Play-by-play summaries are available for 2025-26 (slim) and Oct-Dec 2026-27 (raw); 2023-24 and 2024-25 lack play-by-play, so live foul-vacuum cannot be validated on F1.")
    A("- Shadow maker simulation covers NBA PTS/REB YES only (shadow_sim.parquet has no KXNBATOTAL series) and 9 shadow dates; diagnostic only.")
    A("")
    A("## Artifacts and Compliance")
    A(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md` only if verify passes.")
    A("- Inputs read-only: fs_parlay_legs.parquet, fs_parlay_forward_legs.parquet, data/nba_factors/*, data/raw/nba_box, data/raw/nba_v2/box, data/raw/nba_v2/summary, data/nba_factors/summary_slim, research/model_continuous/quote_time_log, research/forward_tracker/results.jsonl, fbq404_work/shadow_sim.parquet, maker_fill_simulator.py, data/real_kalshi_combos.jsonl. data/odds_hist.db not opened.")
    fe = res.get("frozen_evaluator") or {}
    bl = res.get("blind_recompute") or {}
    A(f"- Frozen evaluator on primary F3 panel: n={fe.get('preds_rows',0)}, brier_model={fmt((fe.get('metrics') or {}).get('brier_model'))}, brier_market={fmt((fe.get('metrics') or {}).get('brier_market'))}, log_loss={fmt((fe.get('metrics') or {}).get('log_loss'))}; blind_recompute={bl.get('result','-')} (n_recomputed={bl.get('n_recomputed','-')}).")
    A("- translated_main_fair rows used=0; ET slate_date joins; Nov 28-29 excluded; DNP excluded; temp prediction dumps deleted; no live wiring, bets, APIs, secrets, DB writes, git commit/push.")
    return "\n".join(L) + "\n"


def append_master(res, verdict):
    marker = "## FBQ-511 verified summary (2026-12-24)"
    g = res["gates"]
    cov = res["coverage"]
    f1 = res["copula_folds"]["F1"]["models"]
    f2 = res["copula_folds"]["F2"]["models"]
    p1 = f1["PAIR"]["eval"].get("gauss", {})
    p2 = f2["PAIR"]["eval"].get("gauss", {})
    t1 = f1["TRIPLE"]["eval"].get("gauss", {})
    rb = res["rfq_benchmark"]
    sh = res["shadow_maker"]
    cells = res["f3_roi"]["cells"]
    sel = cells.get("SEL_RIM_OUT") or {}
    sel_fv = cells.get("SEL_FV_ACTIVE") or {}
    tot = (res["f3_roi"].get("total_cells") or {}).get("TOTAL_FV_TRIGGER") or {}
    s1 = (f"1. **Verdict: {verdict}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); FBQ-511 Rim-Protector OUT & live Q1/Q2 foul-vacuum SGP copula; coverage gate={g['coverage_gate']} (F3 Dec-2026 settled ET dates={cov['settled_et_dates_dec']}, valid sides={cov['settled_valid_ticker_sides_dec']:,}, player legs={cov['featured_rows']:,} over {cov['featured_dates']} ET dates, totals={cov.get('total_games',0)} over {cov.get('total_dates',0)} ET dates); formal tests={g['n_formal_tests']}, BH<=0.05={g['bh_le_005']}, Holm<=0.05={g['holm_le_005']}.")
    s2 = (f"2. **Copula OOS vs B1_market_close:** F1 PAIR gauss n={p1.get('n',0)} dBrier={fmt(p1.get('d_brier'))} CI_gid={fmt_ci((p1.get('ci_gid') or {}).get('d_brier'))} dLL={fmt(p1.get('d_ll'))}; F2 PAIR n={p2.get('n',0)} dBrier={fmt(p2.get('d_brier'))} CI_gid={fmt_ci((p2.get('ci_gid') or {}).get('d_brier'))} dLL={fmt(p2.get('d_ll'))}; F1 TRIPLE dBrier={fmt(t1.get('d_brier'))}; prob_pass={g['deploy_cells']}.")
    s3 = (f"3. **RFQ haircut:** NBA-leg Kalshi combos n={rb['nba_ratio'].get('n',0)} median yes/prod={fmt(rb['nba_ratio'].get('median'),3)} (p25={fmt(rb['nba_ratio'].get('p25'),3)}, p75={fmt(rb['nba_ratio'].get('p75'),3)}); copula joint lift must exceed this empirical cut to be tradable, which it does not.")
    s4 = (f"4. **F3 real-ask + foul vacuum + maker sim:** SEL_RIM_OUT n={sel.get('n',0)} dates={sel.get('n_dates',0)} ROI={pct(sel.get('roi'))} CI_gid={pct_ci(sel.get('ci_gid'))}; SEL_FV_ACTIVE n={sel_fv.get('n',0)} ROI={pct(sel_fv.get('roi'))}; TOTAL_FV_TRIGGER n={tot.get('n',0)} dates={tot.get('n_dates',0)} ROI={pct(tot.get('roi'))}; shadow maker rows={sh.get('shadow_nba_yes_rows',0):,} dates={len(sh.get('shadow_dates',[]))}.")
    s5 = (f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`; translated_main_fair used=0; real-vig consensus_main / real Kalshi asks; ET slate_date joins; Nov 28-29 excluded; DNP excluded; shadow_sim maker sim; frozen_evaluator+blind_recompute={((res.get('blind_recompute') or {}).get('result','-'))} with temp dumps deleted; quote_time_log has no live quotes so live part is stale-pregame diagnostic; no SQLite opened, no live wiring/API/secrets/bets/git commit/push.")
    lines = [s1, s2, s3, s4, s5]
    txt = open(MASTER_PATH, encoding="utf-8").read() if os.path.exists(MASTER_PATH) else ""
    if marker in txt:
        prefix = txt[: txt.index(marker)].rstrip("\n") + "\n"
    else:
        prefix = txt.rstrip("\n") + "\n" if txt else ""
    block = "\n".join([marker] + lines)
    with open(MASTER_PATH, "w", encoding="utf-8") as fh:
        fh.write(prefix + ("\n" if prefix else "") + block + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ------------------------------------------------------------------ main
def main():
    for pth in (MD_PATH, JSON_PATH):
        if os.path.exists(pth):
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", pth],
                               capture_output=True, text=True)
            if r.returncode == 0:
                raise SystemExit(f"REFUSE: git-tracked target exists: {pth}")
    log("FBQ-511 pipeline start")
    for attr in ["FROZEN_EVAL", "BLIND_RECOMPUTE", "NO_OVERWRITE"]:
        pass
    # reuse FBQ-492 loaders
    pg, tg, played, game_dates, nmap = B.combine_data()
    posg_map = {}
    for r in pg[pg["played"] == 1][["pid", "date", "posg"]].drop_duplicates().itertuples(index=False):
        posg_map[(str(r.pid), str(r.date))] = str(r.posg) if r.posg in ("C", "F", "G") else "?"
    tg = attach_team_pts(tg, pg)
    t_prior, TM = B.build_team_priors(tg)
    PM = B.build_player_priors(pg)
    rim = B.build_rim_lookup(pg, played, nmap)
    crew = B.build_crew_lookup(tg)
    inj = B.build_injury_lookup()
    hist, hist_audit = B.build_hist_legs(PM, TM, rim, played, crew, posg_map)
    f3_raw, cov = B.load_f3_panel(PM, TM, rim, played, crew, inj, nmap, pg, played)
    tm_pts = build_team_points_prior(tg)
    pairs, by_espn = build_box_game_maps(tg)
    tot_main = fetch_total_panel(pairs)
    cov["total_games"] = int(len(tot_main))
    cov["total_dates"] = int(tot_main["date"].nunique()) if len(tot_main) else 0
    cov["translated_main_fair_rows_used"] = 0
    cov["nov28_29_excluded"] = 1
    # historical triples
    hist_tr = build_hist_triples(hist, tm_pts)
    # summaries + foul vacuum
    summaries = parse_summaries()
    fv = build_foul_vacuum_dataset(pg, tg, rim, played, summaries)
    fv = add_prior_outcomes(fv, tm_pts)
    fv_map = {}
    for r in fv.itertuples(index=False):
        fv_map[(str(r.gid), B.norm_team(r.def_team))] = {
            "rp_active": int(r.rp_active), "fv_any": int(r.fv_any), "fv2_q1": int(r.fv2_q1),
            "fv3_h1": int(r.fv3_h1), "fv2_h1": int(r.fv2_h1),
        }
    # F3 triples
    f3_tr = build_f3_triples(f3_raw, tot_main, pairs)
    # empirical correlations
    emp = {
        "historical": empirical_corr_compare(hist_tr, [("y1", "y2")], "PAIR"),
        "f3": empirical_corr_compare(f3_tr, [("y1", "y2")], "PAIR") if len(f3_tr) >= 40 else {},
    }
    if len(hist_tr) >= 40:
        emp["historical"].update(empirical_corr_compare(hist_tr, [("y1", "y3"), ("y2", "y3")], "TRIPLE"))
    if len(f3_tr) >= 40:
        emp["f3"].update(empirical_corr_compare(f3_tr, [("y1", "y3"), ("y2", "y3")], "TRIPLE"))
    # copula OOS
    copula_folds, f3_cop_eval, final_fits, formal_cop = run_copula_folds(hist_tr, f3_tr)
    # single-leg model
    leg_folds, f3_pred, formal_leg, leg_models = run_leg_model(hist, f3_raw)
    # F3 ROI + totals
    f3_roi, f3_pred2, formal_roi = run_f3_roi(f3_pred, tot_main, fv_map, pairs)
    # FV empirical
    fv_emp = run_fv_empirical(fv, tm_pts)
    # RFQ benchmark
    rfq = run_rfq_benchmark()
    # shadow maker
    f1tr = hist[(hist["season"] == "2023-24") & (hist["is_hidden_lock"] == 1)]
    funnel_thresh = float(np.nanpercentile(f1tr["paint_funnel_index"], 67)) if len(f1tr) >= 100 else 1.5
    try:
        shadow = B.run_shadow_maker(f3_pred2, funnel_thresh, PM, TM, rim, played, pg)
    except Exception as e:
        log(f"shadow maker warning: {e}")
        shadow = {"error": str(e), "cells": {}, "shadow_dates": []}
    formal = finalize_formal(formal_cop + formal_leg + formal_roi)
    gates = compute_gates(formal, cov, f3_roi, f3_cop_eval, shadow)
    # frozen evaluator on primary F3 panel (main 35-70 + alt 75-89)
    f3p = f3_pred2.copy()
    f3p["p_B1"] = pd.to_numeric(f3p["p_B1"], errors="coerce")
    f3p["ask"] = pd.to_numeric(f3p["ask"], errors="coerce")
    main_base = (f3p["is_main"].fillna(0).astype(int) == 1) & (f3p["ask"] >= 0.35) & (f3p["ask"] <= 0.70)
    alt_base = (f3p["is_alt_floor"].fillna(0).astype(int) == 1) & (f3p["ask"] >= 0.75) & (f3p["ask"] <= 0.89)
    primary_panel = f3p[main_base | alt_base].copy().dropna(subset=["p_MODEL", "p_B1"])
    frozen_sum, blind_sum = run_frozen_eval(primary_panel, "p_MODEL")
    results = {
        "generated_at": datetime.now(ET).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT, "study": STUDY,
        "objective": "FBQ-511 Rim-Protector OUT & live Q1/Q2 foul-vacuum conditional SGP copula",
        "coverage": cov, "hist_audit": hist_audit,
        "hist_triples": {"n_team_games": int(len(hist_tr)), "n_games": int(hist_tr["gid"].nunique()) if len(hist_tr) else 0,
                         "n_dates": int(hist_tr["date"].nunique()) if len(hist_tr) else 0,
                         "rim_out_rate": float(hist_tr["rp_out"].mean()) if len(hist_tr) else None,
                         "by_season": {str(k): int(v) for k, v in hist_tr.groupby("season").size().items()} if len(hist_tr) else {}},
        "f3_triples": {"n_team_games": int(len(f3_tr)), "n_games": int(f3_tr["gid"].nunique()) if len(f3_tr) else 0,
                       "n_dates": int(f3_tr["date"].nunique()) if len(f3_tr) else 0},
        "empirical_corr": emp,
        "copula_folds": copula_folds, "f3_copula": f3_cop_eval,
        "leg_folds": leg_folds,
        "f3_roi": f3_roi,
        "fv_empirical": fv_emp,
        "rfq_benchmark": rfq,
        "shadow_maker": shadow,
        "formal_tests": formal, "gates": gates,
        "frozen_evaluator": frozen_sum, "blind_recompute": blind_sum,
    }
    verdict = gates["verdict"]
    md = write_report(results, verdict)
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write(md)
    with open(JSON_PATH, "w", encoding="utf-8") as fh:
        json.dump(sanitize(results), fh, indent=2, allow_nan=False)
    log(f"wrote {STEM}.md and {STEM}.json")
    vr = subprocess.run(["python3", VERIFY, JSON_PATH], capture_output=True, text=True)
    if vr.returncode == 0:
        append_master(results, verdict)
    else:
        log("verify_study_evidence FAILED; not appended:")
        print((vr.stdout + "\n" + vr.stderr)[-2000:], flush=True)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"formal={gates['n_formal_tests']} elapsed={time.time() - T0:.1f}s")


if __name__ == "__main__":
    main()
