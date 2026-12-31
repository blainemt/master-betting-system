#!/usr/bin/env python3
"""FBQ-993: NHL teammate scoring clusters versus shared empty-night risk.

Research only. Read-only inputs. No bets, no trading APIs, no live edits.
Reads compact inputs from AGENT37_INPUT_DIR and writes outputs to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-993"
MAXM = 5
B_BOOT = 1000
RNG_SEED = 993
FEE_RATE = 0.07
SPREAD_MAX = 0.05
SAVES_LINE = 24.5

HERE = Path(__file__).resolve().parent
IN_ROOT = Path(os.environ.get("AGENT37_INPUT_DIR", str(HERE / "fbq993_work" / "agent37_in")))
if not (IN_ROOT / "fs_nhl_contracts_features.parquet").exists() and (IN_ROOT / "agent37_in").exists():
    IN_DIR = IN_ROOT / "agent37_in"
else:
    IN_DIR = IN_ROOT
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(HERE / "fbq993_work" / "agent37_out")))
OUT_DIR.mkdir(parents=True, exist_ok=True)

QUOTE_DIR = Path("/workspace/master-betting/research/model_continuous/quote_time_log/log")


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def norm_tokens(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    return [t for t in s.split() if t]


def name_key(s):
    t = norm_tokens(s)
    if not t:
        return ""
    toks = [t[0]] + [x for x in t[1:] if x not in {"jr", "sr", "ii", "iii", "iv", "v"}]
    return (toks[0][0] + toks[-1]) if toks else ""


def norm_full_name(s):
    return " ".join(norm_tokens(s))


def parse_toi_min(x):
    if pd.isna(x):
        return np.nan
    s = str(x)
    if ":" in s:
        mm, ss = s.split(":")[:2]
        try:
            return float(mm) + float(ss) / 60.0
        except Exception:
            return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan


# ---------------------------------------------------------------------------
# Shared-gamma game-intensity model helpers
# ---------------------------------------------------------------------------
def gamma_coeffs(kappa, maxn):
    kappa = np.asarray(kappa, float)
    n = len(kappa)
    c = np.ones((n, maxn + 1), dtype=np.float64)
    for k in range(1, maxn + 1):
        c[:, k] = c[:, k - 1] * (kappa + (k - 1)) / k
    return c


def make_cm(kappa, m, maxn=MAXM):
    c = gamma_coeffs(kappa, maxn)
    cm = np.zeros_like(c)
    for k in range(maxn + 1):
        cm[:, k] = np.where(m >= k, c[:, k], 0.0)
    return cm


def poly_horner(u, cm, maxn=MAXM):
    poly = cm[:, maxn].copy()
    for k in range(maxn - 1, -1, -1):
        poly = poly * u + cm[:, k]
    return poly


def S_of_u(u, kappa, cm):
    return np.exp(kappa * np.log1p(-u)) * poly_horner(u, cm)


def solve_u(p, m, kappa, cm=None):
    p = np.asarray(p, float)
    m = np.asarray(m, float)
    kappa = np.asarray(kappa, float)
    target = np.clip(1.0 - p, 1e-12, 1.0 - 1e-12)
    if cm is None:
        cm = make_cm(kappa, m)
    u = np.zeros(len(p), dtype=np.float64)
    e = m <= 0
    if e.any():
        u[e] = 1.0 - target[e] ** (1.0 / kappa[e])
    ne = ~e
    if ne.any():
        lo = np.zeros(int(ne.sum()))
        hi = np.full(int(ne.sum()), 1.0 - 1e-12)
        kk = kappa[ne]
        cmm = cm[ne]
        tg = target[ne]
        for _ in range(24):
            mid = 0.5 * (lo + hi)
            S = np.exp(kk * np.log1p(-mid)) * poly_horner(mid, cmm)
            gt = S > tg
            lo = np.where(gt, mid, lo)
            hi = np.where(gt, hi, mid)
        u[ne] = 0.5 * (lo + hi)
    return np.clip(u, 0.0, 1.0 - 1e-12)


def joint_prob(p1, p2, m1, m2, kappa):
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    m1 = np.asarray(m1, float)
    m2 = np.asarray(m2, float)
    kappa = np.asarray(kappa, float)
    cm1 = make_cm(kappa, m1)
    cm2 = make_cm(kappa, m2)
    u1 = solve_u(p1, m1, kappa, cm1)
    u2 = solve_u(p2, m2, kappa, cm2)
    S1 = S_of_u(u1, kappa, cm1)
    S2 = S_of_u(u2, kappa, cm2)
    den = np.clip(1.0 - u1 * u2, 1e-15, None)
    q1 = u1 * (1.0 - u2) / den
    q2 = u2 * (1.0 - u1) / den
    p0_12 = np.exp(kappa * np.log(np.clip((1.0 - u1) * (1.0 - u2) / den, 1e-15, 1.0)))
    c_ext = gamma_coeffs(kappa, 2 * MAXM)
    S12 = np.zeros(len(p1), dtype=np.float64)
    for n1 in range(MAXM + 1):
        mk1 = m1 >= n1
        if not mk1.any():
            continue
        q1p = q1 ** n1
        for n2 in range(MAXM + 1):
            msk = mk1 & (m2 >= n2)
            if not msk.any():
                continue
            coeff = c_ext[:, n1 + n2] * math.comb(n1 + n2, n1)
            S12 += np.where(msk, coeff * q1p * (q2 ** n2), 0.0)
    S12 *= p0_12
    return np.clip(1.0 - S1 - S2 + S12, 1e-12, 1.0 - 1e-12)


def fit_gamma_model(train, z_col, direction, use_state=True):
    p1 = train["p1"].to_numpy(float)
    p2 = train["p2"].to_numpy(float)
    m1 = np.floor(train["line1"].to_numpy(float))
    m2 = np.floor(train["line2"].to_numpy(float))
    y = train["y"].to_numpy(float)
    d = train["direction"].to_numpy()
    z = train[z_col].to_numpy(float) if use_state else np.zeros(len(train))
    z = np.clip(z, -3.0, 3.0)
    is_over = d == "over"
    log_bounds = (math.log(0.3), math.log(30.0))

    def obj(params):
        ao = params[0]
        au = params[1]
        b = params[2] if use_state else 0.0
        logk = np.where(is_over, ao, au) + b * z
        kappa = np.exp(np.clip(logk, math.log(0.05), math.log(500.0)))
        pr = joint_prob(p1, p2, m1, m2, kappa)
        pr = np.clip(pr, 1e-7, 1.0 - 1e-7)
        nll = -np.sum(y * np.log(pr) + (1.0 - y) * np.log(1.0 - pr))
        if use_state:
            nll += 1.0 * b * b
        return float(nll)

    x0 = [math.log(5.0), math.log(5.0)] + ([0.0] if use_state else [])
    bounds = [log_bounds, log_bounds] + ([(-2.0, 2.0)] if use_state else [])
    res = minimize(obj, x0=x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 35, "ftol": 1e-9, "gtol": 1e-4})
    params = res.x.tolist()
    return {"params": params, "use_state": bool(use_state), "fun": float(res.fun),
            "success": bool(res.success), "nit": int(getattr(res, "nit", 0)),
            "message": str(res.message)}


def predict_gamma(model, df, z_col):
    params = model["params"]
    ao, au = params[0], params[1]
    b = params[2] if model["use_state"] else 0.0
    d = df["direction"].to_numpy()
    z = np.clip(df[z_col].to_numpy(float), -3.0, 3.0) if model["use_state"] else np.zeros(len(df))
    logk = np.where(d == "over", ao, au) + b * z
    kappa = np.exp(np.clip(logk, math.log(0.05), math.log(500.0)))
    pr = joint_prob(df["p1"].to_numpy(float), df["p2"].to_numpy(float),
                    np.floor(df["line1"].to_numpy(float)),
                    np.floor(df["line2"].to_numpy(float)), kappa)
    return np.clip(pr, 1e-7, 1.0 - 1e-7)


def fit_offset_logistic(offset, z, y, lam=1.0):
    offset = np.asarray(offset, float)
    z = np.asarray(z, float)
    y = np.asarray(y, float)
    beta = 0.0
    for _ in range(30):
        eta = offset + beta * z
        p = 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))
        g = np.sum((p - y) * z) + 2.0 * lam * beta
        h = np.sum(p * (1.0 - p) * z * z) + 2.0 * lam
        if h <= 1e-12:
            break
        step = g / h
        nb = float(np.clip(beta - step, -2.0, 2.0))
        if abs(nb - beta) < 1e-9:
            beta = nb
            break
        beta = nb
    return beta


def pred_offset_logistic(offset, z, beta):
    eta = np.asarray(offset, float) + beta * np.asarray(z, float)
    return 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def standardize(train_vals, test_vals, clip=3.0):
    tr = np.asarray(train_vals, float)
    tr = np.where(np.isfinite(tr), tr, 0.0)
    mean = float(np.mean(tr))
    std = float(np.std(tr))
    if not np.isfinite(std) or std < 1e-8:
        std = 1.0
    ztr = np.clip((tr - mean) / std, -clip, clip)
    te = np.asarray(test_vals, float)
    te = np.where(np.isfinite(te), te, mean)
    zte = np.clip((te - mean) / std, -clip, clip)
    return ztr, zte


# ---------------------------------------------------------------------------
# Metrics & bootstrap
# ---------------------------------------------------------------------------
def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-7, 1.0 - 1e-7)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def ece(y, p, bins=10):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    edges[0] = -1e-9
    edges[-1] = 1.0 + 1e-9
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    out = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            out += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(out)


def calib_summary(y, p):
    return {
        "n": int(len(y)),
        "mean_p": float(np.mean(p)),
        "hit_rate": float(np.mean(y)),
        "logloss": logloss(y, p),
        "brier": brier(y, p),
        "ece10": ece(y, p),
    }


class ClusterDraw:
    def __init__(self, codes, n_clusters, B, seed):
        self.codes = np.asarray(codes, int)
        self.n_clusters = int(n_clusters)
        self.B = int(B)
        rng = np.random.default_rng(seed)
        self.draw = rng.integers(0, self.n_clusters, size=(self.B, self.n_clusters))

    def boot_mean(self, values):
        vals = np.asarray(values, float)
        sums = np.bincount(self.codes, weights=vals, minlength=self.n_clusters)
        cnts = np.bincount(self.codes, minlength=self.n_clusters).astype(float)
        bs = sums[self.draw].sum(axis=1)
        bc = cnts[self.draw].sum(axis=1)
        out = bs / np.clip(bc, 1e-12, None)
        return out

    def boot_ratio(self, numerator, denominator):
        num = np.asarray(numerator, float)
        den = np.asarray(denominator, float)
        sn = np.bincount(self.codes, weights=num, minlength=self.n_clusters)
        sd = np.bincount(self.codes, weights=den, minlength=self.n_clusters)
        bn = sn[self.draw].sum(axis=1)
        bd = sd[self.draw].sum(axis=1)
        return bn / np.clip(bd, 1e-12, None)


def ci_summary(obs, boot):
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_one = float((1 + np.sum(boot <= 0.0)) / (len(boot) + 1))
    return {
        "delta": float(obs),
        "ci_lo": float(lo),
        "ci_hi": float(hi),
        "p_one_sided": p_one,
    }


def make_draws(df):
    game_codes, game_uniques = pd.factorize(df["game_id"].astype(str), sort=True)
    date_codes, date_uniques = pd.factorize(df["et_date"].astype(str), sort=True)
    gd = ClusterDraw(game_codes, len(game_uniques), B_BOOT, RNG_SEED + 11)
    dd = ClusterDraw(date_codes, len(date_uniques), B_BOOT, RNG_SEED + 29)
    return gd, dd, int(len(game_uniques)), int(len(date_uniques))


def contrast_cell(df, gd, dd, loss_base, loss_model, name, panel, metric="logloss", extra=None):
    delta = np.asarray(loss_base, float) - np.asarray(loss_model, float)
    obs = float(np.mean(delta))
    bg = gd.boot_mean(delta)
    bd = dd.boot_mean(delta)
    cg = ci_summary(obs, bg)
    cd = ci_summary(obs, bd)
    pval = float(max(cg["p_one_sided"], cd["p_one_sided"]))
    row = {
        "cell": name, "panel": panel, "metric": metric,
        "n": int(len(df)), "dates": int(df["et_date"].nunique()),
        "games": int(df["game_id"].nunique()),
        "delta": obs,
        "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
        "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
        "p": pval,
        "p_game": cg["p_one_sided"], "p_date": cd["p_one_sided"],
    }
    if extra:
        row.update(extra)
    return row


def add_multiplicity(ledger):
    m = len(ledger)
    if m == 0:
        return ledger
    ps = np.array([float(r["p"]) for r in ledger], float)
    order = np.argsort(ps)
    bh = np.empty(m, float)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = min(prev, ps[idx] * m / rank)
        bh[idx] = val
        prev = val
    holm = np.empty(m, float)
    running = 0.0
    for rank in range(1, m + 1):
        idx = order[rank - 1]
        val = min(1.0, max(running, (m - rank + 1) * ps[idx]))
        holm[idx] = val
        running = val
    for i, r in enumerate(ledger):
        r["bh_q"] = float(bh[i])
        r["holm_p"] = float(holm[i])
    return ledger


# ---------------------------------------------------------------------------
# Panel building
# ---------------------------------------------------------------------------
def derive_team(row):
    if pd.notna(row.get("team")):
        return row.get("team")
    tk = str(row.get("ticker"))
    parts = tk.split("-")
    if len(parts) >= 3:
        seg1, seg2 = parts[1], parts[2]
        if len(seg1) >= 13:
            cands = [seg1[7:10], seg1[10:13]]
            pref = seg2[:3]
            if pref in cands:
                return pref
            for c in cands:
                if seg2.startswith(c):
                    return c
            return pref
    return None


def make_pair_rows(legs, panel):
    """legs: one row per player-game leg with over/ask/fair/etc and player prior cols."""
    legs = legs.reset_index(drop=True)
    rows = []
    for key, grp in legs.groupby(["gid", "team", "date"], sort=False):
        n = len(grp)
        if n < 2:
            continue
        idx = grp.index.to_numpy()
        # pair positional indices within group
        ii, jj = np.triu_indices(n, 1)
        if len(ii) == 0:
            continue
        i_idx = idx[ii]
        j_idx = idx[jj]
        # make pid order deterministic by pid1 < pid2
        pids = grp["pid"].astype(str).to_numpy()
        swap = pids[ii] > pids[jj]
        p1_idx = np.where(swap, j_idx, i_idx)
        p2_idx = np.where(swap, i_idx, j_idx)
        for direction in ("over", "under"):
            # use group positional arrays aligned to ii/jj, then swap
            pos1 = np.where(swap, jj, ii)
            pos2 = np.where(swap, ii, jj)
            if direction == "over":
                yv = grp["y_over"].to_numpy(float)
                pv = grp["p_over"].to_numpy(float)
                av = grp["ask_over"].to_numpy(float)
                sv = grp["spread_over_ok"].to_numpy(bool)
            else:
                yv = 1.0 - grp["y_over"].to_numpy(float)
                pv = 1.0 - grp["p_over"].to_numpy(float)
                av = grp["ask_no"].to_numpy(float)
                sv = grp["spread_under_ok"].to_numpy(bool)
            ok = sv[pos1] & sv[pos2] & (pv[pos1] > 1e-4) & (pv[pos1] < 1 - 1e-4) & \
                 (pv[pos2] > 1e-4) & (pv[pos2] < 1 - 1e-4) & \
                 (av[pos1] > 0) & (av[pos1] < 1) & (av[pos2] > 0) & (av[pos2] < 1)
            if not ok.any():
                continue
            p1 = pv[pos1][ok]
            p2 = pv[pos2][ok]
            yv1 = yv[pos1][ok]
            yv2 = yv[pos2][ok]
            a1 = av[pos1][ok]
            a2 = av[pos2][ok]
            pid_arr = grp["pid"].astype(str).to_numpy()
            pid1 = pid_arr[pos1][ok]
            pid2 = pid_arr[pos2][ok]
            # leg-level feature arrays
            out = pd.DataFrame({
                "panel": panel,
                "season": str(grp["season"].iloc[0]),
                "et_date": str(grp["date"].iloc[0]),
                "game_id": str(grp["gid"].iloc[0]),
                "team": str(grp["team"].iloc[0]),
                "opp": str(grp["opp"].iloc[0]),
                "pid1": pid1,
                "pid2": pid2,
                "line1": grp["line"].to_numpy(float)[pos1][ok],
                "line2": grp["line"].to_numpy(float)[pos2][ok],
                "direction": direction,
                "y": (yv1 * yv2).astype(int),
                "p1": p1,
                "p2": p2,
                "b": p1 * p2,
                "ask_prod": a1 * a2,
                "spread_ok": True,
            })
            # combine leg prior features
            for c in ["prior_n", "prior_pts_mean", "prior_ppg_mean", "prior_toi_mean",
                      "prior_pts_per60", "prior_ppg_per60", "prior_goals_mean",
                      "prior_assists_mean", "prior_rest_days"]:
                if c in grp.columns:
                    arr = grp[c].to_numpy(float)
                    if c in ("prior_n", "prior_rest_days"):
                        out[c + "_1"] = arr[pos1][ok]
                        out[c + "_2"] = arr[pos2][ok]
                    else:
                        out[c + "_sum"] = arr[pos1][ok] + arr[pos2][ok]
            out["_pid1"] = pid1
            out["_pid2"] = pid2
            out["pair_key"] = np.where(pid1 < pid2, pid1 + "|" + pid2, pid2 + "|" + pid1)
            rows.append(out)
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True)


def build_hist_legs(contracts_path, box, box_game_opp):
    c = pq.read_table(contracts_path).to_pandas()
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c["date"] = c["date"].astype(str)
    c["season"] = c["season"].astype(str)
    raw_n = len(c)
    # main-line dedupe per gid/pid/market
    c = c.sort_values(["gid", "pid", "market", "modal", "books", "market_p"],
                      ascending=[True, True, True, False, False, True])
    # distance for tie-break
    c["_dist"] = (c["market_p"].astype(float) - 0.5).abs()
    c = c.sort_values(["gid", "pid", "market", "modal", "books", "_dist"],
                      ascending=[True, True, True, False, False, True])
    c = c.drop_duplicates(["gid", "pid", "market"], keep="first")
    c = c[c["market"] == "player_points"].copy()
    c = c[c["join_ok"].fillna(False) & c["outcome_match"].fillna(False)].copy()
    c["y_over"] = pd.to_numeric(c["y"], errors="coerce")
    c = c[c["y_over"].isin([0, 1])].copy()
    for col in ["line", "market_p", "over_decimal", "under_decimal", "actual"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c[
        c["market_p"].between(1e-4, 1 - 1e-4)
        & (c["over_decimal"] > 1) & (c["under_decimal"] > 1)
        & c["line"].notna()
    ].copy()
    c["p_over"] = c["market_p"].astype(float)
    c["ask_over"] = 1.0 / c["over_decimal"].astype(float)
    c["ask_no"] = 1.0 / c["under_decimal"].astype(float)
    c["overround"] = c["ask_over"] + c["ask_no"]
    c["spread_over"] = c["ask_over"] - c["p_over"]
    c["spread_under"] = c["ask_no"] - (1.0 - c["p_over"])
    # map box
    bmap = box[["gid", "pid", "date", "season", "team_abbrev", "position", "toi_min",
                "points", "goals", "assists", "power_play_goals"]].copy()
    bmap = bmap.drop_duplicates(["gid", "pid"], keep="first")
    m = c.merge(bmap, on=["gid", "pid"], how="left", suffixes=("", "_b"))
    mapped = m["team_abbrev"].notna().mean()
    date_match = (m["date"] == m["date_b"]).mean()
    m = m[m["team_abbrev"].notna() & (m["date"] == m["date_b"])].copy()
    # DNP/void: skaters with position and toi>0
    m = m[m["position"].notna() & (m["toi_min"] > 0)].copy()
    m = m[m["overround"] > 1.001].copy()  # real vig
    m = m[~m["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    m["team"] = m["team_abbrev"].astype(str)
    m["gid"] = m["gid"].astype(str)
    m["date"] = m["date"].astype(str)
    m["opp"] = m["gid"].map(box_game_opp)
    m["spread_over_ok"] = m["spread_over"] <= SPREAD_MAX + 1e-9
    m["spread_under_ok"] = m["spread_under"] <= SPREAD_MAX + 1e-9
    # filter chosen direction eligibility later in make_pair_rows; also require at least one
    audit = {
        "raw_rows": int(raw_n),
        "main_points_legs": int(len(c)),
        "mapped_box_rate": float(mapped),
        "date_match_rate": float(date_match),
        "eligible_legs_vig_dnp": int(len(m)),
        "seasons": {k: int(v) for k, v in m.groupby("season").size().items()},
        "dates": int(m["date"].nunique()),
        "games": int(m["gid"].nunique()),
        "spread_over_pass_rate": float(m["spread_over_ok"].mean()),
        "spread_under_pass_rate": float(m["spread_under_ok"].mean()),
        "overround_min": float(m["overround"].min()),
        "overround_mean": float(m["overround"].mean()),
        "translated_main_fair_rows": 0,
    }
    return m, audit


def build_f3_legs(f3_path, box27, box_game_opp, contracts_audit=None):
    d = pq.read_table(f3_path).to_pandas()
    d["team"] = d.apply(derive_team, axis=1)
    # verify ET date from UTC timestamp
    gs = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    et_check = gs.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["et_date_check"] = et_check
    et_match = (d["et_date"].astype(str) == d["et_date_check"]).mean()
    d["et_date"] = d["et_date"].astype(str)
    d = d[d["et_date"].between("2026-12-03", "2026-12-27")].copy()
    d = d[~d["et_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    d = d[d["result"].isin(["yes", "no"])].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["mid"] = pd.to_numeric(d["mid"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[
        (d["pregame"] == True) & (d["ask_valid"] == True)  # noqa: E712
        & d["ask"].between(1e-4, 1 - 1e-4)
        & d["mid"].between(1e-4, 1 - 1e-4)
        & (d["ask"] - d["bid"] <= SPREAD_MAX + 1e-9)
        & d["line"].notna() & d["team"].notna()
    ].copy()
    # select main line per player-game: side yes rows -> ticker with mid closest to 0.5, tie lower line
    yes = d[d["side"] == "yes"].copy()
    yes["_dist"] = (yes["mid"] - 0.5).abs()
    yes = yes.sort_values(["et_date", "game_id", "team", "player", "_dist", "line", "ticker"])
    sel = yes.drop_duplicates(["et_date", "game_id", "team", "player"], keep="first")
    no = d[d["side"] == "no"].copy()
    keep_cols_y = ["ticker", "ask", "bid", "mid", "line", "result", "game_start_utc", "player", "team", "game_id", "et_date"]
    ydf = sel[keep_cols_y].rename(columns={c: c + "_yes" for c in ["ask", "bid", "mid"]})
    ndf = no[["ticker"] + [c for c in keep_cols_y if c not in ("ticker", "player", "team", "game_id", "et_date", "game_start_utc")]
             ].copy()
    ndf = ndf.rename(columns={c: c + "_no" for c in ["ask", "bid", "mid"]})
    # columns line/result duplicated; drop and use yes ones verified same
    ndf = ndf[["ticker", "ask_no", "bid_no", "mid_no"]]
    legs = ydf.merge(ndf, on="ticker", how="inner")
    # require both sides spread <=0.05
    legs = legs[
        (legs["ask_yes"] - legs["bid_yes"] <= SPREAD_MAX + 1e-9)
        & (legs["ask_no"] - legs["bid_no"] <= SPREAD_MAX + 1e-9)
    ].copy()
    # map to box27 by date/team/key
    b27 = box27.copy()
    b27["key"] = b27["player_name"].map(name_key)
    bmap = b27[["date", "team_abbrev", "key", "pid", "position", "toi_min", "points",
                "goals", "assists", "power_play_goals", "gid"]].drop_duplicates(
        ["date", "team_abbrev", "key"], keep="first")
    legs["key"] = legs["player"].map(name_key)
    legs["date"] = legs["et_date"].astype(str)
    m = legs.merge(bmap, left_on=["date", "team", "key"], right_on=["date", "team_abbrev", "key"], how="left")
    mapped = m["pid"].notna().mean()
    m = m[m["pid"].notna()].copy()
    # box outcome consistency
    m["box_yes"] = (m["points"] > m["line"]).astype(int)
    m["res_yes"] = (m["result"] == "yes").astype(int)
    oc = (m["box_yes"] == m["res_yes"]).mean()
    m = m[m["box_yes"] == m["res_yes"]].copy()
    m = m[m["position"].notna() & (m["toi_min"] > 0)].copy()
    m["y_over"] = m["res_yes"].astype(float)
    m["p_over"] = m["mid_yes"].astype(float)
    m["ask_over"] = m["ask_yes"].astype(float)
    m["ask_no"] = m["ask_no"].astype(float)
    m["spread_over_ok"] = (m["ask_yes"] - m["bid_yes"]) <= SPREAD_MAX + 1e-9
    m["spread_under_ok"] = (m["ask_no"] - m["bid_no"]) <= SPREAD_MAX + 1e-9
    m["gid"] = m["gid"].astype(str)
    m["team"] = m["team"].astype(str)
    m["date"] = m["date"].astype(str)
    m["opp"] = m["gid"].map(box_game_opp)
    m["team_abbrev"] = m["team"]
    # main line selected per player-game; dedupe safety
    m = m.drop_duplicates(["et_date", "gid", "team", "pid"], keep="first").copy()
    audit = {
        "raw_side_rows_audit_window": int(len(d)),
        "et_date_utc_to_et_match": float(et_match),
        "selected_player_game_legs": int(len(legs)),
        "box_mapped_rate": float(mapped),
        "box_outcome_consistency": float(oc),
        "eligible_legs": int(len(m)),
        "dates": int(m["et_date"].nunique()),
        "games": int(m["gid"].nunique()),
        "players": int(m["pid"].nunique()),
        "line_counts": {str(k): int(v) for k, v in m["line"].value_counts().items()},
        "dates_list": sorted(m["et_date"].unique().tolist()),
    }
    return m, audit


def build_player_priors(box_sk):
    """box_sk: regular-season skater rows with pid,date,gid,team,points,goals,assists,ppg,toi_min.
    Returns per (pid,date) strictly-prior features."""
    b = box_sk.sort_values(["pid", "date", "gid"]).copy()
    # aggregate per player-date (one team-game per date; keep sum safety)
    agg = b.groupby(["pid", "date"], as_index=False).agg(
        points=("points", "sum"), goals=("goals", "sum"),
        assists=("assists", "sum"), power_play_goals=("power_play_goals", "sum"),
        toi_min=("toi_min", "sum"), games=("gid", "nunique"))
    agg = agg.sort_values(["pid", "date"]).reset_index(drop=True)
    g = agg.groupby("pid", sort=False)
    prior_n = g.cumcount().astype(float)
    out = pd.DataFrame({"pid": agg["pid"], "date": agg["date"], "prior_n": prior_n})
    for c in ["points", "goals", "assists", "power_play_goals", "toi_min"]:
        cs = g[c].cumsum() - agg[c]
        out["_sum_" + c] = cs.to_numpy(float)
    out["prior_pts_mean"] = np.where(prior_n > 0, out["_sum_points"] / prior_n, np.nan)
    out["prior_goals_mean"] = np.where(prior_n > 0, out["_sum_goals"] / prior_n, np.nan)
    out["prior_assists_mean"] = np.where(prior_n > 0, out["_sum_assists"] / prior_n, np.nan)
    out["prior_ppg_mean"] = np.where(prior_n > 0, out["_sum_power_play_goals"] / prior_n, np.nan)
    out["prior_toi_mean"] = np.where(prior_n > 0, out["_sum_toi_min"] / prior_n, np.nan)
    toi_sum = out["_sum_toi_min"].to_numpy(float)
    out["prior_pts_per60"] = np.where(toi_sum > 0, 60.0 * out["_sum_points"] / toi_sum, np.nan)
    out["prior_ppg_per60"] = np.where(toi_sum > 0, 60.0 * out["_sum_power_play_goals"] / toi_sum, np.nan)
    dates = pd.to_datetime(agg["date"])
    prev = dates.groupby(agg["pid"]).shift(1)
    out["prior_rest_days"] = (dates - prev).dt.days.astype(float).to_numpy()
    out = out.drop(columns=[c for c in out.columns if c.startswith("_sum_")])
    return out


def build_pair_priors(box_sk, target_keys):
    """Compute strictly-prior shared-game stats for target unordered pid pairs."""
    if not target_keys:
        return pd.DataFrame()
    b = box_sk.sort_values(["gid", "team", "pid"]).copy()
    rows = []
    for (gid, team), grp in b.groupby(["gid", "team"], sort=False):
        n = len(grp)
        if n < 2:
            continue
        pids = grp["pid"].astype(str).to_numpy()
        pts = grp["points"].to_numpy(float)
        goals = grp["goals"].to_numpy(float)
        ppg = grp["power_play_goals"].to_numpy(float)
        date = str(grp["date"].iloc[0])
        ii, jj = np.triu_indices(n, 1)
        for i, j in zip(ii, jj):
            a, c = pids[i], pids[j]
            key = a + "|" + c if a < c else c + "|" + a
            if key not in target_keys:
                continue
            both_pts = 1 if (pts[i] >= 1 and pts[j] >= 1) else 0
            both_goal = 1 if (goals[i] >= 1 and goals[j] >= 1) else 0
            both_ppg = 1 if (ppg[i] >= 1 and ppg[j] >= 1) else 0
            shared_pp = 1 if (both_pts and (ppg[i] + ppg[j] >= 1)) else 0
            rows.append((key, date, 1, both_pts, both_goal, both_ppg, shared_pp))
    if not rows:
        return pd.DataFrame()
    ph = pd.DataFrame(rows, columns=["pair_key", "date", "n_shared", "co_pts", "co_goal", "both_ppg", "shared_pp"])
    ph = ph.groupby(["pair_key", "date"], as_index=False).agg(
        n_shared=("n_shared", "sum"), co_pts=("co_pts", "sum"),
        co_goal=("co_goal", "sum"), both_ppg=("both_ppg", "sum"), shared_pp=("shared_pp", "sum"))
    ph = ph.sort_values(["pair_key", "date"]).reset_index(drop=True)
    g = ph.groupby("pair_key", sort=False)
    out = pd.DataFrame({"pair_key": ph["pair_key"], "date": ph["date"]})
    for c in ["n_shared", "co_pts", "co_goal", "both_ppg", "shared_pp"]:
        out["prior_" + c] = (g[c].cumsum() - ph[c]).to_numpy(float)
    out["prior_n_shared"] = out["prior_n_shared"].clip(lower=0)
    n = out["prior_n_shared"].to_numpy(float)
    denom = np.where(n > 0, n, 1.0)
    out["pair_co_pts_rate_prior"] = np.where(n > 0, out["prior_co_pts"] / denom, 0.0)
    out["pair_co_goal_rate_prior"] = np.where(n > 0, out["prior_co_goal"] / denom, 0.0)
    out["pair_both_ppg_rate_prior"] = np.where(n > 0, out["prior_both_ppg"] / denom, 0.0)
    out["pair_shared_pp_co_score_rate_prior"] = np.where(n > 0, out["prior_shared_pp"] / denom, 0.0)
    out["pair_shared_games_prior"] = n
    return out.drop(columns=["prior_n_shared", "prior_co_pts", "prior_co_goal", "prior_both_ppg", "prior_shared_pp"])


def build_team_priors(mp):
    mp = mp.copy()
    mp["gid"] = mp["gameId"].astype(str)
    mp["date"] = pd.to_datetime(mp["gameDate"].astype(str), format="%Y%m%d").dt.strftime("%Y-%m-%d")
    mp = mp[(mp["playoffGame"].fillna(0).astype(int) == 0)]
    mp = mp[~mp["date"].isin(["2026-11-28", "2026-11-29"])]
    mp = mp[mp["date"] <= "2026-12-27"]
    mp = mp.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = mp.groupby("team", sort=False)
    out = pd.DataFrame({"game_id": mp["gid"], "date": mp["date"], "team": mp["team"]})
    mp["surprise_xg_minus_goals"] = mp["xGoalsFor"] - mp["goalsFor"]
    cols = ["xGoalsFor", "goalsFor", "goalsAgainst", "xGoalsAgainst",
            "highDangerShotsFor", "reboundsFor", "surprise_xg_minus_goals"]
    for c in cols:
        out["team_" + c + "_prior10"] = g[c].transform(
            lambda x: x.shift(1).rolling(10, min_periods=1).mean()).to_numpy(float)
    dates = pd.to_datetime(mp["date"])
    prev = dates.groupby(mp["team"]).shift(1)
    out["team_rest_days_prior"] = (dates - prev).dt.days.astype(float).to_numpy()
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f"IN_DIR={IN_DIR} OUT_DIR={OUT_DIR}")
    prereg = json.loads((IN_DIR / "preregistration.json").read_text())
    f3_cov = json.loads((IN_DIR / "f3_coverage_audit.json").read_text())
    split = json.loads((IN_DIR / "fbq911_canonical_dec2026_split.json").read_text())
    f3_folds = split["designs"]["B"]["folds"]

    log("loading box and moneypuck")
    box = pq.read_table(IN_DIR / "nhl_player_box_2022_2027.parquet").to_pandas()
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date"] = box["date"].astype(str)
    box["season"] = box["season"].astype(str)
    box["toi_min"] = box["toi"].map(parse_toi_min)
    box["regular"] = box["gid"].str.slice(4, 6) == "02"
    box = box[box["regular"]].copy()
    # holdout-safe history window
    box = box[~box["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    box = box[box["date"] <= "2026-12-27"].copy()
    box["is_skater"] = box["position"].notna() & (box["toi_min"] > 0)
    box_sk = box[box["is_skater"]].copy()
    # game->opp maps from all rows (two teams per game)
    teams_by_game = box.groupby("gid")["team_abbrev"].apply(lambda s: list(pd.unique(s)))
    game_opp = {}
    for gid, ts in teams_by_game.items():
        if len(ts) >= 2:
            for t in ts:
                other = [x for x in ts if x != t]
                game_opp[gid] = other[0] if other else None
        elif len(ts) == 1:
            game_opp[gid] = None
    log(f"box regular rows={len(box)} skaters={len(box_sk)} games={box_sk.gid.nunique()}")

    mp = pq.read_table(IN_DIR / "nhl_moneypuck_2022_2026.parquet").to_pandas()
    team_prior = build_team_priors(mp)
    log(f"team prior rows={len(team_prior)}")

    # ---------------- historical legs and pairs
    log("building historical player_points main-line legs")
    hist_legs, hist_audit = build_hist_legs(IN_DIR / "fs_nhl_contracts_features.parquet", box, game_opp)
    log(f"hist audit={json.dumps(hist_audit)}")
    player_prior = build_player_priors(box_sk)
    hist_legs = hist_legs.merge(player_prior, on=["pid", "date"], how="left")
    # fill missing prior numerics 0/NaN
    for c in ["prior_n", "prior_pts_mean", "prior_ppg_mean", "prior_toi_mean",
              "prior_pts_per60", "prior_ppg_per60", "prior_goals_mean",
              "prior_assists_mean", "prior_rest_days"]:
        hist_legs[c] = pd.to_numeric(hist_legs[c], errors="coerce").fillna(0.0)
    log(f"hist legs={len(hist_legs)} dates={hist_legs.date.nunique()} games={hist_legs.gid.nunique()}")

    # ---------------- F3 legs
    log("building F3 KXNHLPTS legs")
    box27 = box[box["season"] == "2027"].copy()
    f3_legs, f3_audit = build_f3_legs(IN_DIR / "f3_kxnhlpts_side.parquet", box27, game_opp)
    log(f"f3 audit={json.dumps(f3_audit)}")
    f3_legs = f3_legs.merge(player_prior, left_on=["pid", "date"], right_on=["pid", "date"], how="left")
    for c in ["prior_n", "prior_pts_mean", "prior_ppg_mean", "prior_toi_mean",
              "prior_pts_per60", "prior_ppg_per60", "prior_goals_mean",
              "prior_assists_mean", "prior_rest_days"]:
        f3_legs[c] = pd.to_numeric(f3_legs[c], errors="coerce").fillna(0.0)
    log(f"f3 legs={len(f3_legs)} dates={f3_legs.et_date.nunique()} games={f3_legs.gid.nunique()}")

    # ---------------- pair rows
    log("building teammate pair rows")
    hist_pairs = make_pair_rows(hist_legs, "hist")
    f3_pairs = make_pair_rows(f3_legs, "f3")
    log(f"hist pair-direction rows={len(hist_pairs)} f3 pair-direction rows={len(f3_pairs)}")
    target_keys = set(hist_pairs.get("pair_key", pd.Series(dtype=str)).unique()) | \
        set(f3_pairs.get("pair_key", pd.Series(dtype=str)).unique())
    log(f"target unique teammate pairs={len(target_keys)}")
    pair_prior = build_pair_priors(box_sk, target_keys)
    log(f"pair prior rows={len(pair_prior)}")
    pair_prior_cols = ["pair_key", "date", "pair_co_pts_rate_prior", "pair_co_goal_rate_prior",
                       "pair_both_ppg_rate_prior", "pair_shared_pp_co_score_rate_prior",
                       "pair_shared_games_prior"]
    if len(pair_prior):
        pp = pair_prior[pair_prior_cols]
        for dfp, datecol in [(hist_pairs, "et_date"), (f3_pairs, "et_date")]:
            dfp["date"] = dfp["et_date"].astype(str)
            # merge
            tmp = dfp.merge(pp, on=["pair_key", "date"], how="left")
            for c in pair_prior_cols[2:]:
                tmp[c] = pd.to_numeric(tmp[c], errors="coerce").fillna(0.0)
            for col in list(dfp.columns):
                if col not in tmp.columns:
                    pass
            # copy columns back by index (merge preserves row order when sort=False default and unique pp keys)
            for c in pair_prior_cols[2:]:
                dfp[c] = tmp[c].to_numpy(float)
    else:
        for dfp in [hist_pairs, f3_pairs]:
            for c in pair_prior_cols[2:]:
                dfp[c] = 0.0
    # candidate derived features
    for dfp in [hist_pairs, f3_pairs]:
        dfp["player_pp_goals_rate60_sum_prior"] = dfp["prior_ppg_per60_sum"].astype(float)
        dfp["player_points_rate60_sum_prior"] = dfp["prior_pts_per60_sum"].astype(float)
        dfp["pair_shared_games_prior_log"] = np.log1p(dfp["pair_shared_games_prior"].astype(float))
        # team prior join
        tp = team_prior.rename(columns={
            "game_id": "game_id", "team": "team",
            "team_surprise_xg_minus_goals_prior10": "team_xg_minus_goals_prior10",
            "team_highDangerShotsFor_prior10": "team_high_danger_shots_for_prior10",
            "team_reboundsFor_prior10": "team_rebounds_for_prior10",
            "team_goalsFor_prior10": "team_goals_for_prior10",
            "team_goalsAgainst_prior10": "team_goals_against_prior10",
            "team_xGoalsFor_prior10": "team_x_goals_for_prior10",
            "team_xGoalsAgainst_prior10": "team_x_goals_against_prior10",
            "team_rest_days_prior": "team_rest_days_prior",
        })
        tkeep = ["game_id", "team", "team_xg_minus_goals_prior10",
                 "team_high_danger_shots_for_prior10", "team_rebounds_for_prior10",
                 "team_goals_for_prior10", "team_goals_against_prior10",
                 "team_x_goals_for_prior10", "team_x_goals_against_prior10",
                 "team_rest_days_prior"]
        tp2 = tp[tkeep].copy()
        for c in tkeep[2:]:
            tp2[c] = pd.to_numeric(tp2[c], errors="coerce")
        dfp["game_id"] = dfp["game_id"].astype(str)
        tmp = dfp.merge(tp2, on=["game_id", "team"], how="left")
        for c in tkeep[2:]:
            dfp[c] = tmp[c].to_numpy(float)
        # opponent team priors
        opp_tp = tp2.rename(columns={"team": "opp", **{c: "opp_" + c for c in tkeep[2:]}})
        tmp2 = dfp.merge(opp_tp, on=["game_id", "opp"], how="left")
        dfp["opp_team_xg_minus_goals_prior10"] = tmp2["opp_team_xg_minus_goals_prior10"].to_numpy(float)
        for c in tkeep[2:]:
            dfp[c] = pd.to_numeric(dfp[c], errors="coerce").fillna(0.0)
        dfp["opp_team_xg_minus_goals_prior10"] = pd.to_numeric(
            dfp["opp_team_xg_minus_goals_prior10"], errors="coerce").fillna(0.0)
        dfp["ask_prod"] = dfp["ask_prod"].astype(float)
        dfp["line1"] = dfp["line1"].astype(float)
        dfp["line2"] = dfp["line2"].astype(float)
    log(f"after features hist={len(hist_pairs)} f3={len(f3_pairs)}")
    hist_team_cov = float((hist_pairs["team_xg_minus_goals_prior10"].notna() & (hist_pairs["team_xg_minus_goals_prior10"] != 0)).mean())
    f3_team_cov = float((f3_pairs["team_xg_minus_goals_prior10"].notna() & (f3_pairs["team_xg_minus_goals_prior10"] != 0)).mean()) if len(f3_pairs) else 0.0
    log(f"team feature nonzero coverage hist={hist_team_cov:.3f} f3={f3_team_cov:.3f}")

    candidates = [
        "pair_co_pts_rate_prior",
        "pair_co_goal_rate_prior",
        "pair_both_ppg_rate_prior",
        "player_pp_goals_rate60_sum_prior",
        "player_points_rate60_sum_prior",
        "pair_shared_games_prior_log",
        "team_xg_minus_goals_prior10",
        "opp_team_xg_minus_goals_prior10",
        "team_high_danger_shots_for_prior10",
        "team_rebounds_for_prior10",
        "team_goals_for_prior10",
        "team_goals_against_prior10",
        "team_rest_days_prior",
    ]
    z_state = "pair_shared_pp_co_score_rate_prior"

    # ---------------- model runner
    def fit_predict_fold(train, test, fold_name, panel):
        """Fit static lift, gamma-state, gamma-static, state logistic, candidates on train; predict test."""
        out = test.copy()
        # static pooled pair-direction lift
        L = {}
        for d in ("over", "under"):
            trd = train[train["direction"] == d]
            L[d] = float((trd["y"].sum() + 0.5) / (trd["b"].sum() + 0.5)) if len(trd) else 1.0
        out["L_over"] = L["over"]
        out["L_under"] = L["under"]
        p_static = np.clip(out["b"].to_numpy(float) * np.where(out["direction"].to_numpy() == "over", L["over"], L["under"]), 1e-5, 1.0 - 1e-5)
        out["p_static"] = p_static
        # primary state z standardized train-only
        _, z_test = standardize(train[z_state].to_numpy(float), out[z_state].to_numpy(float))
        tr = train.copy()
        tr["z_state"], _ = standardize(train[z_state].to_numpy(float), train[z_state].to_numpy(float))
        out["z_state"] = z_test
        # gamma state model
        gm = fit_gamma_model(tr, "z_state", "over", use_state=True)
        out["p_gamma"] = predict_gamma(gm, out, "z_state")
        # gamma static model (b=0)
        tr2 = tr.copy()
        tr2["z_zero"] = 0.0
        gm0 = fit_gamma_model(tr2, "z_zero", "over", use_state=False)
        out["p_gamma_static"] = predict_gamma(gm0, out, "z_zero")
        # state logistic on static lift
        beta_state = fit_offset_logistic(logit(tr["b"] * np.where(tr["direction"] == "over", L["over"], L["under"])),
                                         tr["z_state"].to_numpy(float), tr["y"].to_numpy(float))
        out["p_state_logistic"] = pred_offset_logistic(logit(p_static), out["z_state"].to_numpy(float), beta_state)
        fold_info = {
            "fold": fold_name, "panel": panel, "n_train": int(len(tr)), "n_test": int(len(out)),
            "L_over": L["over"], "L_under": L["under"],
            "gamma_state": gm, "gamma_static": gm0, "beta_state_logistic": float(beta_state),
        }
        # candidates
        cand_betas = {}
        base_off_tr = logit(tr["b"] * np.where(tr["direction"].to_numpy() == "over", L["over"], L["under"]))
        base_off_te = logit(p_static)
        for cand in candidates:
            ztr, zte = standardize(tr[cand].to_numpy(float), out[cand].to_numpy(float))
            beta = fit_offset_logistic(base_off_tr, ztr, tr["y"].to_numpy(float))
            out["p_cand_" + cand] = pred_offset_logistic(base_off_te, zte, beta)
            cand_betas[cand] = float(beta)
        # H2 under subset
        tr_u = tr[tr["direction"] == "under"]
        if len(tr_u) > 0:
            off_u = logit(tr_u["b"].to_numpy(float) * L["under"])
            ztr_u, zte_u_all = standardize(tr_u["team_xg_minus_goals_prior10"].to_numpy(float),
                                           out["team_xg_minus_goals_prior10"].to_numpy(float))
            beta_h2 = fit_offset_logistic(off_u, ztr_u, tr_u["y"].to_numpy(float))
        else:
            beta_h2 = 0.0
            zte_u_all = np.zeros(len(out))
        is_u = out["direction"].to_numpy() == "under"
        out["p_h2"] = np.where(is_u, pred_offset_logistic(logit(p_static), zte_u_all, beta_h2), p_static)
        fold_info["beta_h2"] = float(beta_h2)
        fold_info["candidate_betas"] = cand_betas
        out["fold"] = fold_name
        # store fold metrics for primary
        fold_info["delta_gamma_vs_static_logloss"] = float(
            logloss(out["y"], out["p_static"]) - logloss(out["y"], out["p_gamma"])) if len(out) else None
        fold_info["delta_gamma_vs_static_brier"] = float(
            brier(out["y"], out["p_static"]) - brier(out["y"], out["p_gamma"])) if len(out) else None
        return out, fold_info

    # ---------------- historical walk-forward
    log("running historical walk-forward folds")
    hist_folds = [
        ("2024-25", ["2023-24"], "2024-25"),
        ("2025-26", ["2023-24", "2024-25"], "2025-26"),
        ("2026-27", ["2023-24", "2024-25", "2025-26"], "2026-27"),
    ]
    hist_oos_parts = []
    hist_fold_infos = []
    for fold_name, tr_seasons, te_season in hist_folds:
        tr = hist_pairs[hist_pairs["season"].isin(tr_seasons)].copy()
        te = hist_pairs[hist_pairs["season"] == te_season].copy()
        overlap = set(tr["game_id"]) & set(te["game_id"])
        assert len(overlap) == 0, f"game overlap {fold_name}"
        assert len(tr) > 0 and len(te) > 0, f"empty fold {fold_name}"
        log(f"hist fold {fold_name}: train={len(tr)} test={len(te)} games_train={tr.game_id.nunique()} games_test={te.game_id.nunique()}")
        out, info = fit_predict_fold(tr, te, fold_name, "hist")
        hist_oos_parts.append(out)
        hist_fold_infos.append(info)
        log(f"hist fold {fold_name} done: dLL={info['delta_gamma_vs_static_logloss']:.6f} gamma={info['gamma_state']['params']}")
    hist_oos = pd.concat(hist_oos_parts, ignore_index=True)
    log(f"hist OOS rows={len(hist_oos)} dates={hist_oos.et_date.nunique()} games={hist_oos.game_id.nunique()}")

    # ---------------- F3 Design B walk-forward
    log("running F3 Design B folds")
    f3_oos_parts = []
    f3_fold_infos = []
    hist_all = hist_pairs.copy()
    for fdef in f3_folds:
        fold_name = f"f3_fold{fdef['fold']}"
        tr_f3 = f3_pairs[f3_pairs["et_date"].between(fdef["train_start"], fdef["train_end"])].copy()
        te_f3 = f3_pairs[f3_pairs["et_date"].between(fdef["test_start"], fdef["test_end"])].copy()
        tr = pd.concat([hist_all, tr_f3], ignore_index=True)
        overlap = set(tr_f3["game_id"]) & set(te_f3["game_id"])
        assert len(overlap) == 0, f"f3 game overlap {fold_name}"
        if len(te_f3) == 0:
            log(f"f3 fold {fold_name}: no test rows")
            continue
        log(f"f3 fold {fold_name}: train={len(tr)} (f3train={len(tr_f3)}) test={len(te_f3)} test_dates={te_f3.et_date.nunique()}")
        out, info = fit_predict_fold(tr, te_f3, fold_name, "f3")
        f3_oos_parts.append(out)
        f3_fold_infos.append(info)
        log(f"f3 fold {fold_name} done: dLL={info['delta_gamma_vs_static_logloss']:.6f} gamma={info['gamma_state']['params']}")
    f3_oos = pd.concat(f3_oos_parts, ignore_index=True) if f3_oos_parts else pd.DataFrame()
    log(f"f3 OOS rows={len(f3_oos)} dates={f3_oos.et_date.nunique() if len(f3_oos) else 0} games={f3_oos.game_id.nunique() if len(f3_oos) else 0}")

    # ---------------- summaries & contrasts
    ledger = []
    summaries = {}
    for panel_name, df in [("hist", hist_oos), ("f3", f3_oos)]:
        if len(df) == 0:
            continue
        mkt_p = df["b"].to_numpy(float)  # hist fair product / f3 Kalshi mid product
        models = {
            "static_pooled": df["p_static"].to_numpy(float),
            "gamma_state_primary": df["p_gamma"].to_numpy(float),
            "gamma_static": df["p_gamma_static"].to_numpy(float),
            "state_logistic": df["p_state_logistic"].to_numpy(float),
            "market_indep_b": mkt_p,
        }
        pan = {}
        for name, pv in models.items():
            pan[name] = calib_summary(df["y"].to_numpy(float), pv)
        pan["by_direction"] = {}
        pan["by_fold"] = {}
        for dname in ("over", "under"):
            mask = df["direction"].to_numpy() == dname
            if mask.any():
                pan["by_direction"][dname] = {
                    name: calib_summary(df["y"].to_numpy(float)[mask], pv[mask])
                    for name, pv in models.items()
                }
        for fname, grp in df.groupby("fold"):
            idx = grp.index.to_numpy()
            fdf = df.loc[idx]
            pan["by_fold"][str(fname)] = {
                "n": int(len(fdf)), "dates": int(fdf["et_date"].nunique()),
                "gamma_state_params": None,
                "contrasts": {
                    "gamma_vs_static_logloss": float(logloss(fdf["y"], fdf["p_static"]) - logloss(fdf["y"], fdf["p_gamma"])),
                    "gamma_vs_static_brier": float(brier(fdf["y"], fdf["p_static"]) - brier(fdf["y"], fdf["p_gamma"])),
                },
            }
        summaries[panel_name] = pan

    # bootstrap draws for OOS panels
    boot_cache = {}
    for panel_name, df in [("hist", hist_oos), ("f3", f3_oos)]:
        if len(df) == 0:
            continue
        gd, dd, ng, nd = make_draws(df)
        boot_cache[panel_name] = (gd, dd, ng, nd)
        y = df["y"].to_numpy(float)
        # primary logloss & brier cells
        l_static = -np.where(y > 0, np.log(np.clip(df["p_static"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - df["p_static"], 1e-7, 1 - 1e-7)))
        l_gamma = -np.where(y > 0, np.log(np.clip(df["p_gamma"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - df["p_gamma"], 1e-7, 1 - 1e-7)))
        l_gamma0 = -np.where(y > 0, np.log(np.clip(df["p_gamma_static"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - df["p_gamma_static"], 1e-7, 1 - 1e-7)))
        l_state = -np.where(y > 0, np.log(np.clip(df["p_state_logistic"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - df["p_state_logistic"], 1e-7, 1 - 1e-7)))
        l_mkt = -np.where(y > 0, np.log(np.clip(df["b"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - df["b"], 1e-7, 1 - 1e-7)))
        b_static = (y - df["p_static"].to_numpy(float)) ** 2
        b_gamma = (y - df["p_gamma"].to_numpy(float)) ** 2
        b_gamma0 = (y - df["p_gamma_static"].to_numpy(float)) ** 2
        b_state = (y - df["p_state_logistic"].to_numpy(float)) ** 2
        b_mkt = (y - df["b"].to_numpy(float)) ** 2
        ledger.append(contrast_cell(df, gd, dd, l_static, l_gamma, f"{panel_name}_gamma_state_vs_static_logloss", panel_name))
        ledger.append(contrast_cell(df, gd, dd, b_static, b_gamma, f"{panel_name}_gamma_state_vs_static_brier", panel_name, metric="brier"))
        ledger.append(contrast_cell(df, gd, dd, l_static, l_gamma0, f"{panel_name}_gamma_static_vs_static_logloss", panel_name))
        ledger.append(contrast_cell(df, gd, dd, l_static, l_state, f"{panel_name}_state_logistic_vs_static_logloss", panel_name))
        # vs market mid/fair
        ledger.append(contrast_cell(df, gd, dd, l_mkt, l_gamma, f"{panel_name}_gamma_state_vs_market_mid_logloss", panel_name))
        ledger.append(contrast_cell(df, gd, dd, b_mkt, b_gamma, f"{panel_name}_gamma_state_vs_market_mid_brier", panel_name, metric="brier"))
        # H2 under cell
        mask_u = (df["direction"] == "under").to_numpy()
        if mask_u.any():
            dfu = df[mask_u]
            if len(dfu) > 0:
                y_u = dfu["y"].to_numpy(float)
                l_su = -np.where(y_u > 0, np.log(np.clip(dfu["p_static"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - dfu["p_static"], 1e-7, 1 - 1e-7)))
                l_h2 = -np.where(y_u > 0, np.log(np.clip(dfu["p_h2"], 1e-7, 1 - 1e-7)), np.log(np.clip(1 - dfu["p_h2"], 1e-7, 1 - 1e-7)))
                # build subset draws properly
                gcu, gun = pd.factorize(dfu["game_id"].astype(str), sort=True)
                dcu, dun = pd.factorize(dfu["et_date"].astype(str), sort=True)
                gd_u = ClusterDraw(gcu, len(gun), B_BOOT, RNG_SEED + 11)
                dd_u = ClusterDraw(dcu, len(dun), B_BOOT, RNG_SEED + 29)
                ledger.append(contrast_cell(dfu, gd_u, dd_u, l_su, l_h2,
                                            f"{panel_name}_h2_team_xg_surprise_under_logloss", panel_name,
                                            metric="logloss_under"))
        # candidates
        for cand in candidates:
            pc = df["p_cand_" + cand].to_numpy(float)
            lc = -np.where(y > 0, np.log(np.clip(pc, 1e-7, 1 - 1e-7)), np.log(np.clip(1 - pc, 1e-7, 1 - 1e-7)))
            ledger.append(contrast_cell(df, gd, dd, l_static, lc,
                                        f"{panel_name}_cand_{cand}_logloss", panel_name, metric="logloss"))

        # price-matched placebo (permute primary p within fold x ask_prod decile bins)
        rng = np.random.default_rng(RNG_SEED + 101)
        p_placebo = df["p_gamma"].to_numpy(float).copy()
        for fname, grp in df.groupby("fold"):
            idx = grp.index.to_numpy()
            ask = grp["ask_prod"].to_numpy(float)
            try:
                bins = pd.qcut(pd.Series(ask), q=10, duplicates="drop")
            except Exception:
                bins = pd.Series(np.zeros(len(grp)), index=grp.index)
            for bval in pd.unique(bins):
                loc = grp.index[(bins == bval).to_numpy()]
                if len(loc) > 1:
                    p_placebo[loc] = rng.permutation(p_placebo[loc])
        lp = -np.where(y > 0, np.log(np.clip(p_placebo, 1e-7, 1 - 1e-7)), np.log(np.clip(1 - p_placebo, 1e-7, 1 - 1e-7)))
        ledger.append(contrast_cell(df, gd, dd, lp, l_gamma, f"{panel_name}_gamma_state_vs_price_matched_placebo_logloss", panel_name))
        # ROI diagnostic
        fee = np.ceil(FEE_RATE * df["ask_prod"].to_numpy(float) * (1.0 - df["ask_prod"].to_numpy(float)) * 100.0) / 100.0
        cost = df["ask_prod"].to_numpy(float) + fee
        p_model = df["p_gamma"].to_numpy(float)
        sel_mask = (p_model > cost) & (df["spread_ok"].to_numpy(bool))
        dsel = df[sel_mask].copy()
        roi_info = {"n_selected": int(sel_mask.sum()), "diagnostic_only": True,
                    "note": "product of single-leg real asks diagnostic only; not executable combo ROI"}
        if len(dsel) > 0:
            ysel = dsel["y"].to_numpy(float)
            csel = cost[sel_mask]
            ret = ysel - csel
            roi = float(np.sum(ret) / np.sum(csel))
            gc, guc = pd.factorize(dsel["game_id"].astype(str), sort=True)
            dc, duc = pd.factorize(dsel["et_date"].astype(str), sort=True)
            gd_r = ClusterDraw(gc, len(guc), B_BOOT, RNG_SEED + 11)
            dd_r = ClusterDraw(dc, len(duc), B_BOOT, RNG_SEED + 29)
            bg_r = gd_r.boot_ratio(ret, csel)
            bd_r = dd_r.boot_ratio(ret, csel)
            cg = ci_summary(roi, bg_r)
            cd = ci_summary(roi, bd_r)
            p_roi = float(max(cg["p_one_sided"], cd["p_one_sided"]))
            roi_info.update({
                "n": int(len(dsel)), "dates": int(dsel["et_date"].nunique()),
                "games": int(dsel["game_id"].nunique()),
                "hit_rate": float(np.mean(ysel)),
                "mean_cost": float(np.mean(csel)),
                "roi": roi,
                "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
                "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
                "p": p_roi,
            })
            ledger.append({
                "cell": f"{panel_name}_roi_diagnostic",
                "panel": panel_name, "metric": "roi_diagnostic",
                "n": int(len(dsel)), "dates": int(dsel["et_date"].nunique()),
                "games": int(dsel["game_id"].nunique()),
                "delta": roi,
                "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
                "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
                "p": p_roi, "p_game": cg["p_one_sided"], "p_date": cd["p_one_sided"],
            })
            # placebo ROI
            sel_p = (p_placebo > cost) & (df["spread_ok"].to_numpy(bool))
            roi_p = None
            if sel_p.any():
                yp = df["y"].to_numpy(float)[sel_p]
                cp = cost[sel_p]
                roi_p = float(np.sum(yp - cp) / np.sum(cp))
            roi_info["placebo_selected_n"] = int(sel_p.sum())
            roi_info["placebo_roi"] = roi_p
        summaries[panel_name]["roi_diagnostic"] = roi_info

    # ---------------- H3 descriptive cross-team vs teammate under residual
    log("running H3 descriptive dependence")
    h3_info = {"pricing_feasibility": "INCONCLUSIVE: no NHL goalie-saves market in odds_hist/quote panels; saves_dabble 60 rows over 5 ET dates Nov10-14 2026 (35 games) << 15 date quote coverage and no overlapping points NO quotes",
               "line_used_for_descriptive": SAVES_LINE,
               "line_source": "modal saves line 24.5 in saves_dabble (20/60 rows)"}
    # goalie starts
    gk = box[(box["saves"].notna()) & (box["starter"] == True)].copy()
    gk["saves"] = pd.to_numeric(gk["saves"], errors="coerce")
    gk = gk.dropna(subset=["saves"])
    gk_map = gk[["gid", "date", "team_abbrev", "saves"]].drop_duplicates(["gid", "team_abbrev"], keep="first")
    # base P(saves>=24.5) by season from box goalie starts
    gk["season"] = gk["season"].astype(str)
    save_season = gk.groupby("season")["saves"].apply(lambda s: float((s >= SAVES_LINE).mean())).to_dict()
    # H3 use hist_legs test seasons only; legs are over rows with fair/ask etc
    h3_legs = hist_legs.copy()
    h3_legs["y_no"] = 1.0 - h3_legs["y_over"].astype(float)
    h3_legs["fair_no"] = 1.0 - h3_legs["p_over"].astype(float)
    h3_legs["spread_no_ok"] = h3_legs["spread_under_ok"].astype(bool)
    h3_legs["gid"] = h3_legs["gid"].astype(str)
    h3_legs = h3_legs.merge(gk_map, left_on=["gid", "opp"], right_on=["gid", "team_abbrev"],
                            how="left", suffixes=("", "_gk"))
    h3_legs = h3_legs[h3_legs["saves"].notna() & h3_legs["spread_no_ok"] & h3_legs["fair_no"].between(1e-4, 1 - 1e-4)].copy()
    h3_legs["y_goal"] = (h3_legs["saves"] >= SAVES_LINE).astype(float)
    h3_legs["residual_cross"] = h3_legs["y_no"] * h3_legs["y_goal"] - h3_legs["fair_no"] * h3_legs["season"].map(save_season).fillna(0.0)
    # same fold test seasons
    test_seasons = ["2024-25", "2025-26", "2026-27"]
    h3_test = h3_legs[h3_legs["season"].isin(test_seasons)].copy()
    # teammate under rows from hist_oos (same test seasons and games)
    under_oos = hist_oos[hist_oos["direction"] == "under"].copy()
    under_oos["residual_under"] = under_oos["y"].astype(float) - under_oos["b"].astype(float)
    # compare paired at game level
    cross_game = h3_test.groupby(["gid", "date"]).agg(residual_cross=("residual_cross", "mean")).reset_index()
    under_game = under_oos.groupby(["game_id", "et_date"]).agg(residual_under=("residual_under", "mean")).reset_index()
    cross_game = cross_game.rename(columns={"gid": "game_id", "date": "et_date"})
    paired = cross_game.merge(under_game, on=["game_id", "et_date"], how="inner")
    h3_info["n_cross_legs"] = int(len(h3_test))
    h3_info["n_under_pair_rows"] = int(len(under_oos))
    h3_info["n_paired_games"] = int(len(paired))
    h3_info["n_paired_dates"] = int(paired["et_date"].nunique()) if len(paired) else 0
    h3_info["mean_residual_cross_team"] = float(cross_game["residual_cross"].mean()) if len(cross_game) else None
    h3_info["mean_residual_same_side_under"] = float(under_game["residual_under"].mean()) if len(under_game) else None
    if len(paired) > 1:
        diff = (paired["residual_cross"] - paired["residual_under"]).to_numpy(float)
        obs = float(np.mean(diff))
        gc, guc = pd.factorize(paired["game_id"].astype(str), sort=True)
        dc, duc = pd.factorize(paired["et_date"].astype(str), sort=True)
        gd_h = ClusterDraw(gc, len(guc), B_BOOT, RNG_SEED + 11)
        dd_h = ClusterDraw(dc, len(duc), B_BOOT, RNG_SEED + 29)
        bg = gd_h.boot_mean(diff)
        bd = dd_h.boot_mean(diff)
        cg = ci_summary(obs, bg)
        cd = ci_summary(obs, bd)
        p_h3 = float(max(cg["p_one_sided"], cd["p_one_sided"]))
        h3_info.update({
            "contrast_cross_minus_under_residual": obs,
            "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
            "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
            "p": p_h3,
            "observed_cross_joint": float((h3_test["y_no"] * h3_test["y_goal"]).mean()),
            "indep_cross_joint": float((h3_test["fair_no"] * h3_test["season"].map(save_season)).mean()),
            "observed_under_joint": float(under_oos["y"].mean()),
            "indep_under_joint": float(under_oos["b"].mean()),
        })
        ledger.append({
            "cell": "h3_descriptive_cross_team_vs_teammate_under_residual",
            "panel": "hist_h3", "metric": "residual_dependence",
            "n": int(len(paired)), "dates": int(paired["et_date"].nunique()),
            "games": int(paired["game_id"].nunique()),
            "delta": obs,
            "ci_game_lo": cg["ci_lo"], "ci_game_hi": cg["ci_hi"],
            "ci_date_lo": cd["ci_lo"], "ci_date_hi": cd["ci_hi"],
            "p": p_h3, "p_game": cg["p_one_sided"], "p_date": cd["p_one_sided"],
        })
    else:
        h3_info["contrast_cross_minus_under_residual"] = None

    # ---------------- B1 close coverage audit on F3 OOS
    log("B1 close coverage audit")
    b1_info = {"available": False, "note": "B1_market_close unavailable in historical panels"}
    try:
        sc = pq.read_table(IN_DIR / "sharp_cons_f3.parquet").to_pandas()
        sc["player_norm"] = sc["player_norm"].map(norm_full_name)
        sc["et_date"] = sc["et_date"].astype(str)
        sc = sc[sc["market"].astype(str).str.contains("player_points")].copy()
        # match per F3 leg: use f3 legs table
        fl = f3_legs.copy()
        fl["player_norm"] = fl["player"].map(norm_full_name)
        fl["et_date"] = fl["et_date"].astype(str)
        scm = sc[["et_date", "player_norm", "line", "cons_fair_over", "n_books_close"]].drop_duplicates(
            ["et_date", "player_norm", "line"], keep="first")
        flm = fl.merge(scm, on=["et_date", "player_norm", "line"], how="left")
        leg_cov = float(flm["cons_fair_over"].notna().mean()) if len(flm) else 0.0
        # pair coverage on F3 OOS: need map both pids to cons fair
        # attach cons fair to f3 legs then rebuild minimal pair match via leg table keys
        flm_by_key = flm[["et_date", "gid", "pid", "cons_fair_over", "n_books_close"]].drop_duplicates(
            ["et_date", "gid", "pid"], keep="first")
        joined = f3_oos.merge(flm_by_key.rename(columns={"gid": "game_id", "pid": "pid1", "cons_fair_over": "cons1", "n_books_close": "nb1"}),
                              on=["et_date", "game_id", "pid1"], how="left")
        joined = joined.merge(flm_by_key.rename(columns={"gid": "game_id", "pid": "pid2", "cons_fair_over": "cons2", "n_books_close": "nb2"}),
                              on=["et_date", "game_id", "pid2"], how="left")
        mask_both = joined["cons1"].notna() & joined["cons2"].notna() & (joined["nb1"] >= 1) & (joined["nb2"] >= 1)
        cov_pairs = float(mask_both.mean()) if len(joined) else 0.0
        b1_info = {
            "available": cov_pairs >= 0.5,
            "quote_dates": sorted(sc["et_date"].unique().tolist()),
            "leg_coverage_on_f3_legs": leg_cov,
            "pair_direction_coverage_on_f3_oos": cov_pairs,
            "matched_pair_rows": int(mask_both.sum()),
            "total_f3_oos_rows": int(len(joined)),
            "coverage_gate_ge_50pct": bool(cov_pairs >= 0.5),
        }
        if cov_pairs >= 0.5 and mask_both.sum() > 0:
            sub = joined[mask_both].copy()
            p_b1 = np.where(sub["direction"] == "over", sub["cons1"] * sub["cons2"],
                            (1 - sub["cons1"]) * (1 - sub["cons2"]))
            sub["p_b1"] = np.clip(p_b1, 1e-7, 1 - 1e-6)
            b1_info["model_vs_b1_logloss"] = float(logloss(sub["y"], sub["p_b1"]) - logloss(sub["y"], sub["p_gamma"]))
            b1_info["model_vs_b1_brier"] = float(brier(sub["y"], sub["p_b1"]) - brier(sub["y"], sub["p_gamma"]))
            b1_info["b1_beats_model_logloss"] = bool(brier(sub["y"], sub["p_b1"]) < brier(sub["y"], sub["p_gamma"]))
    except Exception as e:
        b1_info["error"] = str(e)

    # ---------------- multiplicity and verdict
    add_multiplicity(ledger)
    ledger_df = pd.DataFrame(ledger)

    def find_cell(name):
        rows = ledger_df[ledger_df["cell"] == name]
        return rows.iloc[0].to_dict() if len(rows) else None

    prim = find_cell("hist_gamma_state_vs_static_logloss")
    prim_b = find_cell("hist_gamma_state_vs_static_brier")
    f3_prim = find_cell("f3_gamma_state_vs_static_logloss")
    hist_fold_deltas = [fi["delta_gamma_vs_static_logloss"] for fi in hist_fold_infos]
    f3_fold_deltas = [fi["delta_gamma_vs_static_logloss"] for fi in f3_fold_infos]
    fold_consistent = bool(len(hist_fold_deltas) == 3 and all(x is not None and np.isfinite(x) and x > 0 for x in hist_fold_deltas))
    primary_pass = bool(
        prim is not None and prim["delta"] > 0 and prim["ci_game_lo"] > 0 and prim["ci_date_lo"] > 0
        and prim["bh_q"] <= 0.05 and prim["holm_p"] <= 0.05 and fold_consistent
    )
    # check ROI gate / executable combo quote panel
    executable_combo_quote_panel = False
    b1_available = bool(b1_info.get("available", False))
    f3_roi = summaries.get("f3", {}).get("roi_diagnostic", {})
    hist_roi = summaries.get("hist", {}).get("roi_diagnostic", {})
    n_bets = int(f3_roi.get("n", 0)) if f3_roi else 0
    dates_bets = int(f3_roi.get("dates", 0)) if f3_roi else 0
    edge_checks = {
        "executable_combo_quote_panel": executable_combo_quote_panel,
        "roi_positive_hist_diag": bool(hist_roi.get("roi", 0) > 0) if hist_roi else False,
        "roi_positive_f3_diag": bool(f3_roi.get("roi", 0) > 0) if f3_roi else False,
        "roi_ci_both_positive_f3": bool(f3_roi.get("ci_game_lo", -1) > 0 and f3_roi.get("ci_date_lo", -1) > 0) if f3_roi else False,
        "n_ge_50_f3": bool(n_bets >= 50),
        "dates_ge_15_f3": bool(dates_bets >= 15),
        "f3_oos_dates_ge_15": bool(len(f3_oos) > 0 and f3_oos["et_date"].nunique() >= 15),
        "b1_market_close_available": b1_available,
        "model_beats_b1_brier": bool(b1_info.get("model_vs_b1_brier", -1) > 0) if b1_available else False,
        "model_beats_b1_logloss": bool(b1_info.get("model_vs_b1_logloss", -1) > 0) if b1_info.get("model_vs_b1_logloss") is not None else False,
        "model_beats_kalshi_mid_logloss": None,
    }
    # set model beats market mid from cell
    cell_mid = find_cell("f3_gamma_state_vs_market_mid_logloss")
    edge_checks["model_beats_kalshi_mid_logloss"] = bool(cell_mid is not None and cell_mid["delta"] > 0)
    edge_checks["model_beats_kalshi_mid_brier"] = bool(
        find_cell("f3_gamma_state_vs_market_mid_brier") is not None
        and find_cell("f3_gamma_state_vs_market_mid_brier")["delta"] > 0)
    edge_pass = bool(
        executable_combo_quote_panel and b1_available
        and edge_checks["roi_positive_f3_diag"] and edge_checks["roi_ci_both_positive_f3"]
        and edge_checks["n_ge_50_f3"] and edge_checks["dates_ge_15_f3"]
        and edge_checks["model_beats_b1_brier"] and edge_checks["model_beats_b1_logloss"]
        and edge_checks["model_beats_kalshi_mid_logloss"]
        and edge_checks["model_beats_kalshi_mid_brier"]
        and prim is not None and prim["bh_q"] <= 0.05 and prim["holm_p"] <= 0.05
        and fold_consistent
    )
    if edge_pass:
        verdict = "EDGE"
    elif primary_pass:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if (len(hist_oos) >= 1000 and len(f3_oos) >= 100) else "INCONCLUSIVE"
    verdict_reason_parts = []
    if prim is None:
        verdict_reason_parts.append("primary contrast missing")
    else:
        verdict_reason_parts.append(f"primary hist gamma_state vs static logloss delta={prim['delta']:.6f} CI[game {prim['ci_game_lo']:.6f},{prim['ci_game_hi']:.6f}] [date {prim['ci_date_lo']:.6f},{prim['ci_date_hi']:.6f}] BHq={prim['bh_q']:.4f} Holm={prim['holm_p']:.4f}")
    verdict_reason_parts.append(f"fold_consistent={fold_consistent} hist_fold_deltas={hist_fold_deltas} f3_fold_deltas={f3_fold_deltas}")
    verdict_reason_parts.append(f"EDGE blocked: executable_combo_quote_panel={executable_combo_quote_panel}, b1_available={b1_available}, f3_oos_dates={int(f3_oos.et_date.nunique()) if len(f3_oos) else 0}<15")
    verdict_reason = "; ".join(verdict_reason_parts)

    # ---------------- compact predictions CSV (will be removed later if not winner)
    pred_cols = ["panel", "fold", "et_date", "game_id", "team", "opp", "pid1", "pid2", "direction",
                 "line1", "line2", "y", "b", "p_market", "ask_prod", "p_static", "p_gamma",
                 "p_gamma_static", "p_state_logistic", "p_h2"]
    pred_frames = []
    for dfp in [hist_oos, f3_oos]:
        if len(dfp) == 0:
            continue
        p = dfp.copy()
        p["p_market"] = p["b"]  # historical fair product / F3 Kalshi mid product
        keep = [c for c in pred_cols if c in p.columns]
        pred_frames.append(p[keep])
    if pred_frames:
        pred = pd.concat(pred_frames, ignore_index=True)
        pred.to_csv(OUT_DIR / "fbq993_oos_predictions.csv", index=False)
        log(f"wrote predictions rows={len(pred)}")

    # ---------------- results JSON
    results = {
        "study": STUDY,
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "confidence": ("moderate-high for NO EDGE on evaluated historical real-vig and F3 panels; B1 close unavailable and no executable same-game combo quote panel, so EDGE cannot be certified even if calibration passes"
                       if verdict == "NO EDGE" else "see verdict_reason"),
        "preregistered_primary_test": prereg["primary_test"],
        "preregistration_file": "research/freebuff_runs/fbq993_work/preregistration.json",
        "strongest_counterargument": prereg["strongest_counterargument"],
        "data_verification": {
            "historical": hist_audit,
            "f3": f3_audit,
            "f3_global_coverage_audit": f3_cov,
            "f3_coverage_gate_pass": f3_cov.get("global_gate_pass"),
            "team_feature_nonzero_coverage_hist": hist_team_cov,
            "team_feature_nonzero_coverage_f3": f3_team_cov,
            "team_prior_rows": int(len(team_prior)),
            "pair_prior_rows": int(len(pair_prior)),
            "target_unique_pairs": int(len(target_keys)),
            "historical_pairs": int(len(hist_pairs)),
            "f3_pairs": int(len(f3_pairs)),
            "pbp_coverage_audit": {"nhl_pbp_dates": 2, "dates": ["2026-03-28", "2026-03-29"], "games": 21,
                                   "note": "local PBP cannot support multi-season walk-forward feature tests"},
            "real_kalshi_combos_audit": {
                "records": 2986, "records_with_nhl_legs": 284,
                "same_game_same_team_kxnhlpts_multileg_records": 168,
                "exactly_two_leg_pair_records": 0,
                "isolated_pair_fill_quotes": 0,
                "note": "recorded multi-leg RFQ stacks only; no isolated 2-leg teammate pair fills; cannot certify executable pair ROI",
            },
            "saves_market_audit": {
                "odds_hist_prop_lines": "NHL player_points 23032 rows, player_shots_on_goal 41796 rows, player_saves 0 rows (read-only URI mode=ro)",
                "quote_time_log_results_nhl_series": "KXNHLPTS only",
                "saves_dabble": "60 rows, 35 games, 5 ET dates 2026-11-10..14; line mode 24.5",
                "priced_h3_conclusion": "INCONCLUSIVE (no >=15 date saves quote panel / no overlapping points NO quotes)",
            },
        },
        "historical_oos": {
            "summaries": summaries.get("hist", {}),
            "folds": hist_fold_infos,
        },
        "f3_dec2026": {
            "summaries": summaries.get("f3", {}),
            "folds": f3_fold_infos,
            "oos_dates": int(f3_oos.et_date.nunique()) if len(f3_oos) else 0,
            "oos_rows": int(len(f3_oos)),
            "b1_market_close": b1_info,
            "gate_checks": edge_checks,
        },
        "h2_team_xg_surprise": {
            "cells": [r for r in ledger if r["cell"].endswith("h2_team_xg_surprise_under_logloss")],
            "note": "incremental logistic on under rows vs static pooled under lift; candidate also in feature discovery ledger",
        },
        "h3_goalie_saves": h3_info,
        "feature_discovery": {
            "candidates": candidates,
            "cells": [r for r in ledger if "_cand_" in r["cell"]],
            "pbp_note": "local PBP only 2 ET dates; all candidates from DuckDB-readable player_box/moneypuck",
        },
        "multiple_testing": {
            "ledger_rows": len(ledger),
            "ledger": ledger,
            "bh_le_0_05": int(sum(1 for r in ledger if r["bh_q"] <= 0.05)),
            "holm_le_0_05": int(sum(1 for r in ledger if r["holm_p"] <= 0.05)),
        },
        "gate_checks": {
            "primary_pass": primary_pass,
            "fold_consistent": fold_consistent,
            "hist_fold_deltas": hist_fold_deltas,
            "f3_fold_deltas": f3_fold_deltas,
            "edge_pass": edge_pass,
            "executable_combo_quote_panel": executable_combo_quote_panel,
            "b1_available": b1_available,
            "f3_oos_dates_ge_15": bool(len(f3_oos) and f3_oos.et_date.nunique() >= 15),
            "edge_checks": edge_checks,
        },
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "sqlite_opens": 0,
            "no_bets_or_trading_apis": True,
            "nov_28_29_fit_rows": 0,
            "holdout_dec_28_29_scored_rows": 0,
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100 on diagnostic ask_product",
            "spread_max": 0.05,
            "product_of_asks_is_diagnostic_only": True,
            "note": "same-game products of single-leg real asks are diagnostics, not executable combo ROI",
        },
        "artifacts": {
            "script": "research/freebuff_runs/fbq993_corr_nhl_teammate_scoring_zero_clusters.py",
            "report": "research/freebuff_runs/fbq993_corr_nhl_teammate_scoring_zero_clusters.md",
            "metrics_json": "research/freebuff_runs/fbq993_corr_nhl_teammate_scoring_zero_clusters.json",
        },
    }
    (OUT_DIR / "fbq993_results.json").write_text(json.dumps(results, indent=2, default=str))
    log(f"verdict={verdict}")
    log(f"verdict_reason={verdict_reason}")
    log("DONE")


if __name__ == "__main__":
    main()
