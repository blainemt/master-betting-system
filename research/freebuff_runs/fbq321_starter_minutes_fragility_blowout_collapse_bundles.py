#!/usr/bin/env python3
"""FBQ-321: Starter-Minutes-Fragility Conditioned Blowout Collapse Bundles.

K=2 / K=3 underdog collapse bundles conditioned on a strictly causal (t < d)
starter-minutes-fragility index.

Bundles per underdog team-game:
  k2_ats: Underdog ATS loss  + Lead Scorer PTS NO
  k2_ml:  Underdog ML  loss  + Lead Scorer PTS NO
  k3:     Underdog ATS loss  + Playmaker AST NO + Lead Scorer PTS NO

Fragility (strictly from prior games, W=10, min=3 apps):
  f_min_mean      rolling prior minutes mean; starter requires f_min_mean >= 33
  f_min_sd        rolling prior minutes sd
  blowout_min_drop = mean prior non-blowout min - mean prior blowout-loss min
                    (team margin_actual <= -15); positive = minutes drop in
                    blowout losses.
  fragility score = z(f_min_mean) + z(f_min_sd) + z(blowout_min_drop)
  high vs low split at the train-fold median of the bundle fragility score.

Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_legs.parquet   (validation of f_min_*)
  research/freebuff_runs/fbq189_games_clean.csv   (NBA spread / outcome lines)
  research/freebuff_runs/rfq_fills.csv            (derived from real combos)
  data/real_kalshi_combos.jsonl                   (read-only RFQ hair-deal check)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (F3 Dec-2026 sanity)

No SQLite opened. No live endpoints. No secrets. No bets. No git commit/push.
Writes only fbq321_*.json and fbq321_*.md, and appends a 5-line summary to
MASTER_FINDINGS.md (once). No raw prediction dumps are written.
"""
from __future__ import annotations

import json
import math
import os
import time
import unicodedata
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path('/workspace/master-betting/research/freebuff_runs')
COMBO_JSONL = Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
OUT_JSON = HERE / 'fbq321_starter_minutes_fragility_blowout_collapse_bundles.json'
OUT_MD = HERE / 'fbq321_starter_minutes_fragility_blowout_collapse_bundles.md'
MASTER = HERE / 'MASTER_FINDINGS.md'

SEED = 3212026
B = 1000
WINDOW = 10
MIN_APPS = 3
MIN_N = 8
SMALL_N = 30
ASK_A = 110.0 / 210.0           # historical NBA ATS/ML ask proxy (-110/-110)
ML_VIG = 0.02                   # ML NO ask = clip(fair + 0.02, .01, .99)
H_OBS = 0.9660                  # observed RFQ haircut (combos calibration)
H_GRID = [0.85, 0.90, 0.9660]
H_PRIMARY = 0.9660
BLOWOUT_MARGIN = 15.0
STARTER_MIN_MEAN = 33.0
TAKER = 0.07
MAKER = 0.0175
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = ["k2_ats", "k2_ml", "k3"]
STRATA = ["moderate", "heavy"]
GROUPS = ["high_frag", "low_frag"]
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None


def kalshi_fee(p, liquidity="taker"):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    rate = TAKER if liquidity == "taker" else MAKER
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def platt_fit(fair, y):
    x = logit(np.clip(np.asarray(fair, float), 0.01, 0.99))
    yy = np.asarray(y, float)

    def loss(theta):
        z = theta[0] + theta[1] * x
        p = expit(np.clip(z, -35, 35))
        return -np.mean(yy * np.log(np.clip(p, 1e-9, 1)) +
                        (1 - yy) * np.log(np.clip(1 - p, 1e-9, 1))) + 1e-4 * theta[1] ** 2

    res = minimize(loss, np.array([0.0, 1.0]), method="L-BFGS-B",
                   bounds=[(-5, 5), (0, 5)])
    return float(res.x[0]), float(res.x[1])


def platt_apply(fair, a, b):
    x = logit(np.clip(np.asarray(fair, float), 0.01, 0.99))
    return expit(np.clip(a + b * x, -35, 35))


def fit_logistic_1d(x, y, center=0.0):
    x = np.asarray(x, float) - center
    y = np.asarray(y, float)
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2)
    for _ in range(60):
        eta = np.clip(X @ beta, -35, 35)
        mu = expit(eta)
        w = np.clip(mu * (1 - mu), 1e-6, None)
        H = X.T @ (X * w[:, None]) + 1e-6 * np.eye(2)
        step = np.linalg.solve(H, X.T @ (y - mu) - 1e-6 * beta)
        beta += step
        if np.max(np.abs(step)) < 1e-9:
            break
    return float(beta[0]), float(beta[1]), float(center)


def apply_logistic_1d(x, params):
    b0, b1, center = params
    return expit(np.clip(b0 + b1 * (np.asarray(x, float) - center), -35, 35))


def bh_holm(tests):
    p = np.array([t["p"] if t["p"] is not None else np.nan for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return bh, holm
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    return bh, holm


def norm_name(name):
    n = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[^a-z ]", " ", n)
    toks = [t for t in n.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    if not toks:
        return ""
    return toks[0][0] + "".join(toks[1:])


# ---------------------------------------------------------------------------
# RFQ haircut calibration (read-only)
# ---------------------------------------------------------------------------
def load_rfq():
    # Scan the raw combos jsonl read-only for audit counts.
    raw_n, raw_fill_n = 0, 0
    try:
        with open(COMBO_JSONL, "r") as fh:
            for line in fh:
                raw_n += 1
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("cost") is not None and d.get("contracts") is not None:
                    raw_fill_n += 1
    except Exception:
        pass
    # Derived calibration artifact from the same real combos.
    rf = pd.read_csv(HERE / 'rfq_fills.csv')
    rf = rf[~rf.slate_date.astype(str).str[5:10].isin(["11-28", "11-29"])].copy()
    if "credible" in rf:
        rf = rf[rf.credible == True]  # noqa: E712
    rf["ff"] = pd.to_numeric(rf.fill_fair_a, errors="coerce")
    rf = rf[np.isfinite(rf.ff) & (rf.ff > 0)]
    small = rf[rf.n_legs <= 10]
    h_emp = float(small.ff.median()) if len(small) else float(rf.ff.median())
    k3 = rf[rf.n_legs == 3]
    return h_emp, {
        "raw_combos_jsonl_records": int(raw_n),
        "raw_combos_with_cost_contracts": int(raw_fill_n),
        "n_credible_rfq_fills": int(len(rf)),
        "n_small_le10": int(len(small)),
        "n_k3_fills": int(len(k3)),
        "h_obs_small_le10_median": safe_float(h_emp),
        "h_obs_requested": H_OBS,
        "tax_multiplier_le10": safe_float(1.0 / h_emp) if h_emp else None,
        "pricing_rule": "combo_price = clip(ask_prod / H, 0.01, 0.99)",
    }


# ---------------------------------------------------------------------------
# Historical data: player games, causal fragility, roles
# ---------------------------------------------------------------------------
def load_historical():
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    b["date"] = b["date_et"].astype(str)
    b["gid"] = b.gid.astype(str)
    nov = b.date.str[5:10].isin(["11-28", "11-29"])
    n_nov = int(nov.sum())
    b = b[~nov].copy()
    b["pid"] = b.pid.astype(str)

    # Player prop legs (pts / ast) for role selection and bundle legs.
    legs = b[b.stat.isin(["pts", "ast"])][
        ["gid", "pid", "date", "season", "team", "opp", "stat", "line",
         "nv_over", "po", "pu", "over"]].copy()
    for c in ["nv_over", "po", "pu", "over"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs.dropna(subset=["nv_over", "po", "pu", "over", "date"])
    legs["over"] = legs.over.astype(int).clip(0, 1)
    legs = legs.sort_values(["gid", "pid", "stat", "date"])
    legs = legs.drop_duplicates(["gid", "pid", "stat"]).reset_index(drop=True)

    # One row per player-game with minutes, scoring, assists, team margin.
    pg = b.sort_values(["pid", "date", "gid"]).drop_duplicates(["gid", "pid"]).copy()
    pg = pg[["gid", "pid", "date", "season", "team", "opp", "home",
             "pts", "ast", "min", "margin_actual"]].copy()
    for s in ["pts", "ast", "min", "margin_actual"]:
        pg[s] = pd.to_numeric(pg[s], errors="coerce")
    pg = pg.dropna(subset=["min", "pts", "ast", "margin_actual", "date"])
    pg = pg.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)

    # Strictly causal rolling features: shift(1) then rolling over prior games.
    W, M = WINDOW, MIN_APPS
    g = pg.groupby("pid", sort=False)
    pg["f_min_mean"] = g["min"].transform(
        lambda x: x.shift(1).rolling(W, min_periods=M).mean())
    pg["f_min_sd"] = g["min"].transform(
        lambda x: x.shift(1).rolling(W, min_periods=M).std())
    pg["lag_pts"] = g["pts"].transform(
        lambda x: x.shift(1).rolling(W, min_periods=M).mean())
    pg["lag_ast"] = g["ast"].transform(
        lambda x: x.shift(1).rolling(W, min_periods=M).mean())

    def blowout_drop(x):
        mg = x.margin_actual.to_numpy(float)
        mins = x["min"].to_numpy(float)
        flag_loss = (mg <= -BLOWOUT_MARGIN).astype(float)
        flag_nb = (np.abs(mg) < BLOWOUT_MARGIN).astype(float)

        def prior_cum(v):
            return np.concatenate([[0.0], np.cumsum(v)[:-1]])

        s_loss = prior_cum(mins * flag_loss)
        c_loss = prior_cum(flag_loss)
        s_nb = prior_cum(mins * flag_nb)
        c_nb = prior_cum(flag_nb)
        with np.errstate(divide="ignore", invalid="ignore"):
            m_loss = np.where(c_loss > 0, s_loss / np.maximum(c_loss, 1), np.nan)
            m_nb = np.where(c_nb > 0, s_nb / np.maximum(c_nb, 1), np.nan)
        return pd.Series(m_nb - m_loss, index=x.index)

    pg["blowout_min_drop"] = pg.groupby("pid", group_keys=False).apply(blowout_drop)

    chk = {
        "legs_rows": int(len(legs)),
        "nov2829_excluded_rows": n_nov,
        "player_games": int(len(pg)),
        "rows_by_season": {k: int(v) for k, v in legs.groupby("season").size().items()},
        "unique_gid": int(legs.gid.nunique()),
        "starter_share_f_min_mean_ge_33": safe_float((pg.f_min_mean >= STARTER_MIN_MEAN).mean()),
        "blowout_drop_coverage_starters": safe_float(
            pg.loc[pg.f_min_mean >= STARTER_MIN_MEAN, "blowout_min_drop"].notna().mean()),
    }
    return legs, pg, chk


def build_role_table(pg):
    rows = []
    for (gid, team), g in pg.groupby(["gid", "team"], sort=False):
        g_ast = g.dropna(subset=["lag_ast"]).sort_values(["lag_ast", "pid"], ascending=[False, True])
        if len(g_ast) == 0:
            continue
        play = g_ast.iloc[0]
        g_pts = g.dropna(subset=["lag_pts"])
        g_pts = g_pts[g_pts.pid != play.pid].sort_values(["lag_pts", "pid"], ascending=[False, True])
        if len(g_pts) == 0:
            continue
        scorer = g_pts.iloc[0]
        rows.append({
            "gid": gid, "date": str(g.iloc[0].date), "season": g.iloc[0].season,
            "team": team, "opp": g.iloc[0].opp,
            "playmaker": play.pid, "scorer": scorer.pid,
            "lag_ast_play": float(play.lag_ast), "lag_pts_scorer": float(scorer.lag_pts),
            # fragility attributes of the two featured players
            "sc_min_mean": float(scorer.f_min_mean) if pd.notna(scorer.f_min_mean) else np.nan,
            "sc_min_sd": float(scorer.f_min_sd) if pd.notna(scorer.f_min_sd) else np.nan,
            "sc_drop": float(scorer.blowout_min_drop) if pd.notna(scorer.blowout_min_drop) else np.nan,
            "pg_min_mean": float(play.f_min_mean) if pd.notna(play.f_min_mean) else np.nan,
            "pg_min_sd": float(play.f_min_sd) if pd.notna(play.f_min_sd) else np.nan,
            "pg_drop": float(play.blowout_min_drop) if pd.notna(play.blowout_min_drop) else np.nan,
        })
    return pd.DataFrame(rows)


def load_games():
    g = pd.read_csv(HERE / 'fbq189_games_clean.csv', dtype={'gid': str})
    g["date"] = g["date"].astype(str)
    nov = g.date.str[5:10].isin(["11-28", "11-29"])
    g = g[~nov].copy()
    for c in ["total", "home_score", "away_score", "hs", "margin", "z"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["actual_total"] = g.home_score + g.away_score
    g["abs_spread"] = g["hs"].abs()
    g = g.dropna(subset=["hs", "margin", "z", "abs_spread", "date"]).copy()
    g = g[g["z"] != 0].copy()      # ATS pushes removed
    g["home_ats_win"] = (g["z"] > 0).astype(int)
    g["away_ats_win"] = (g["z"] < 0).astype(int)
    g = g.drop_duplicates("gid").reset_index(drop=True)
    return g


def leg_lookup(legs):
    out = {}
    for r in legs.itertuples(index=False):
        out[(r.gid, r.pid, r.stat)] = {
            "fair_yes": float(r.nv_over), "fair_no": float(1.0 - r.nv_over),
            "ask_yes": float(r.po), "ask_no": float(r.pu),
            "hit_yes": int(r.over), "hit_no": int(1 - r.over),
            "line": float(r.line),
        }
    return out


def build_bundle_rows(rt, lk, games):
    gmap = games.set_index("gid")
    rows = []
    for r in rt.itertuples(index=False):
        if r.gid not in gmap.index:
            continue
        if pd.isna(r.playmaker) or pd.isna(r.scorer) or r.playmaker == r.scorer:
            continue
        l_pm = lk.get((r.gid, r.playmaker, "ast"))
        l_sc = lk.get((r.gid, r.scorer, "pts"))
        if l_pm is None or l_sc is None:
            continue
        gr = gmap.loc[r.gid]
        if isinstance(gr, pd.DataFrame):
            gr = gr.iloc[0]
        if gr.hs > 0:
            dog_team, dog_is_home = gr.home_team, True
        elif gr.hs < 0:
            dog_team, dog_is_home = gr.away_team, False
        else:
            continue
        if dog_team != r.team:
            continue  # only the underdog team's collapse bundle
        if dog_is_home:
            dog_ats_loss = int(gr.home_ats_win == 0)
            dog_ml_loss = int(gr.margin < 0)
        else:
            dog_ats_loss = int(gr.away_ats_win == 0)
            dog_ml_loss = int(gr.margin > 0)
        rows.append({
            "gid": r.gid, "date": r.date, "season": r.season, "team": r.team,
            "abs_spread": float(gr.abs_spread), "hs": float(gr.hs),
            "dog_ats_loss": dog_ats_loss, "dog_ml_loss": dog_ml_loss,
            # scorer + playmaker NO legs
            "sc_hit_no": l_sc["hit_no"], "sc_hit_yes": l_sc["hit_yes"],
            "sc_fair_no": l_sc["fair_no"], "sc_fair_yes": l_sc["fair_yes"],
            "sc_ask_no": l_sc["ask_no"], "sc_ask_yes": l_sc["ask_yes"],
            "pm_hit_no": l_pm["hit_no"], "pm_hit_yes": l_pm["hit_yes"],
            "pm_fair_no": l_pm["fair_no"], "pm_fair_yes": l_pm["fair_yes"],
            "pm_ask_no": l_pm["ask_no"], "pm_ask_yes": l_pm["ask_yes"],
            "sc_min_mean": r.sc_min_mean, "sc_min_sd": r.sc_min_sd, "sc_drop": r.sc_drop,
            "pg_min_mean": r.pg_min_mean, "pg_min_sd": r.pg_min_sd, "pg_drop": r.pg_drop,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Cell evaluation + cluster bootstrap
# ---------------------------------------------------------------------------
def solve_h_crit(joint, ask_prod, liq="taker"):
    def f(h):
        price = np.clip(ask_prod / h, 0.01, 0.99)
        fee = kalshi_fee(price, liq)
        return float(np.sum(joint - price - fee))

    lo, hi = 0.05, 5.0
    flo, fhi = f(lo), f(hi)
    if not (np.isfinite(flo) and np.isfinite(fhi)):
        return None
    if flo * fhi > 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if fm == 0:
            return float(mid)
        if fm * flo <= 0:
            hi = mid
        else:
            lo = mid
            flo = fm
    return float(0.5 * (lo + hi))


def _roi_arrays(df, H):
    y = df.y1.to_numpy(float) * df.y2.to_numpy(float) * df.y3.to_numpy(float)
    price = np.clip(df.ask_prod.to_numpy(float) / H, 0.01, 0.99)
    fee_t = kalshi_fee(price, "taker")
    fee_m = kalshi_fee(price, "maker")
    return {
        "joint": y,
        "num_t": y - price - fee_t, "den_t": price + fee_t,
        "num_m": y - price - fee_m, "den_m": price + fee_m,
        "p123": df.p1.to_numpy(float) * df.p2.to_numpy(float) * df.p3.to_numpy(float),
        "y1": df.y1.to_numpy(float), "y2": df.y2.to_numpy(float), "y3": df.y3.to_numpy(float),
        "p1": df.p1.to_numpy(float), "p2": df.p2.to_numpy(float), "p3": df.p3.to_numpy(float),
        "one": np.ones(len(df)),
    }


def eval_cell(test, seed):
    n = int(len(test))
    if n == 0:
        return {"n": 0, "evaluated": False}
    q = _roi_arrays(test, H_PRIMARY)
    joint = q["joint"]
    exp3 = q["p123"]
    obs = float(joint.mean())
    exp_cal = float(exp3.mean())
    lift = obs / exp_cal if exp_cal > 0 else None
    L1 = float(q["y1"].mean() / q["p1"].mean()) if q["p1"].mean() > 0 else None
    L2 = float(q["y2"].mean() / q["p2"].mean()) if q["p2"].mean() > 0 else None
    L3 = float(q["y3"].mean() / q["p3"].mean()) if q["p3"].mean() > 0 else None
    prodL = None
    if all(v is not None and v > 0 for v in (L1, L2, L3)):
        prodL = (L1 * L2 * L3) ** (1.0 / 3.0)
    super_ratio = float(lift / prodL) if (lift is not None and prodL) else None

    # pairwise lifts
    def pair_lift(ya, yb, pa, pb):
        den = float(np.mean(pa * pb))
        return float(np.mean(ya * yb) / den) if den > 0 else None
    L12 = pair_lift(q["y1"], q["y2"], q["p1"], q["p2"])
    L13 = pair_lift(q["y1"], q["y3"], q["p1"], q["p3"])
    L23 = pair_lift(q["y2"], q["y3"], q["p2"], q["p3"])
    super_pair = None
    if lift is not None and all(v is not None and v > 0 for v in (L12, L13, L23)):
        super_pair = float(lift / math.sqrt(L12 * L13 * L23))

    # Point ROIs at all haircuts
    roi_pts = {}
    for H in H_GRID:
        price = np.clip(test.ask_prod.to_numpy(float) / H, 0.01, 0.99)
        fee_t = kalshi_fee(price, "taker")
        fee_m = kalshi_fee(price, "maker")
        rt = float(np.sum(joint - price - fee_t) / np.sum(price + fee_t))
        rm = float(np.sum(joint - price - fee_m) / np.sum(price + fee_m))
        roi_pts[H] = (rt, rm)

    ask_prod = test.ask_prod.to_numpy(float)
    h_crit_t = solve_h_crit(joint, ask_prod, "taker")
    h_crit_m = solve_h_crit(joint, ask_prod, "maker")

    res = {
        "n": n, "games": int(test.gid.nunique()), "dates": int(test.date.nunique()),
        "small_sample": bool(n < SMALL_N),
        "obs_joint_hit_rate": safe_float(obs),
        "expected_independent_joint": safe_float(exp_cal),
        "lift": safe_float(lift),
        "marginal_lift_1": safe_float(L1), "marginal_lift_2": safe_float(L2),
        "marginal_lift_3": safe_float(L3),
        "L12": safe_float(L12), "L13": safe_float(L13), "L23": safe_float(L23),
        "superlinearity_ratio": safe_float(super_ratio),
        "superlinearity_ratio_pairwise": safe_float(super_pair),
        "mean_marginal_p1": safe_float(float(q["p1"].mean())),
        "mean_marginal_p2": safe_float(float(q["p2"].mean())),
        "mean_marginal_p3": safe_float(float(q["p3"].mean())),
        "hit_rate_marginal_1": safe_float(float(q["y1"].mean())),
        "hit_rate_marginal_2": safe_float(float(q["y2"].mean())),
        "hit_rate_marginal_3": safe_float(float(q["y3"].mean())),
        "mean_ask_prod": safe_float(float(ask_prod.mean())),
        "roi_taker_h085": safe_float(roi_pts[0.85][0]),
        "roi_taker_h090": safe_float(roi_pts[0.90][0]),
        "roi_taker_h0966": safe_float(roi_pts[0.9660][0]),
        "roi_maker_h085": safe_float(roi_pts[0.85][1]),
        "roi_maker_h090": safe_float(roi_pts[0.90][1]),
        "roi_maker_h0966": safe_float(roi_pts[0.9660][1]),
        "roi_taker_h_emp": safe_float(roi_pts[0.9660][0]),
        "roi_maker_h_emp": safe_float(roi_pts[0.9660][1]),
        "h_crit_taker": safe_float(h_crit_t),
        "h_crit_maker": safe_float(h_crit_m),
        "tax_multiplier_crit_taker": safe_float(1.0 / h_crit_t) if h_crit_t else None,
        "tax_multiplier_crit_maker": safe_float(1.0 / h_crit_m) if h_crit_m else None,
    }

    # Cluster bootstrap (gid and date separately)
    nulls = {"lift": 1.0, "superlinearity_ratio": 1.0,
             "roi_taker_h0966": 0.0, "roi_maker_h0966": 0.0}
    qnames = list(q.keys())
    for tag, col, s_off in [("gid", "gid", 1), ("date", "date", 2)]:
        codes, uniq = pd.factorize(test[col])
        k = len(uniq)
        if k < 2:
            for m in nulls:
                res[f"{m}_ci_{tag}"] = [None, None]
                res[f"p_{m}_{tag}"] = None
            continue
        S = np.zeros((len(qnames), k), dtype=float)
        for i, qn in enumerate(qnames):
            S[i] = np.bincount(codes.astype(int), weights=q[qn], minlength=k)
        rng = np.random.default_rng(seed + s_off)
        ix = rng.integers(0, k, size=(B, k))
        vals = {m: [] for m in nulls}
        step = 200
        for a in range(0, B, step):
            sub = ix[a:a + step]
            sums = np.zeros((len(qnames), sub.shape[0]), dtype=float)
            for i in range(len(qnames)):
                sums[i] = S[i][sub].sum(axis=1)
            d = {qn: sums[i] for i, qn in enumerate(qnames)}
            with np.errstate(divide="ignore", invalid="ignore"):
                lift_b = (d["joint"]) / np.where(d["p123"] > 0, d["p123"], np.nan)
                l1 = d["y1"] / np.where(d["p1"] > 0, d["p1"], np.nan)
                l2 = d["y2"] / np.where(d["p2"] > 0, d["p2"], np.nan)
                l3 = d["y3"] / np.where(d["p3"] > 0, d["p3"], np.nan)
                prod_b = (l1 * l2 * l3) ** (1.0 / 3.0)
                sup_b = lift_b / np.where(prod_b > 0, prod_b, np.nan)
                roi_t_b = d["num_t"] / np.where(d["den_t"] > 0, d["den_t"], np.nan)
                roi_m_b = d["num_m"] / np.where(d["den_m"] > 0, d["den_m"], np.nan)
            vals["lift"].append(lift_b)
            vals["superlinearity_ratio"].append(sup_b)
            vals["roi_taker_h0966"].append(roi_t_b)
            vals["roi_maker_h0966"].append(roi_m_b)
        for m in nulls:
            arr = np.concatenate(vals[m])
            arr = arr[np.isfinite(arr)]
            if not len(arr):
                res[f"{m}_ci_{tag}"] = [None, None]
                res[f"p_{m}_{tag}"] = None
                continue
            lo, hi = np.percentile(arr, [2.5, 97.5])
            p = float((np.count_nonzero(arr <= nulls[m]) + 1) / (len(arr) + 1))
            res[f"{m}_ci_{tag}"] = [float(lo), float(hi)]
            res[f"p_{m}_{tag}"] = p
    res["evaluated"] = True
    return res


def eval_high_low_diff(combined, H=H_PRIMARY, seed=0):
    """Paired cluster bootstrap of high_frag minus low_frag metrics."""
    if len(combined) == 0:
        return {"evaluated": False, "n": 0}
    is_high = (combined.frag_group == "high_frag").to_numpy(float)
    is_low = 1.0 - is_high
    q = _roi_arrays(combined, H)
    out = {"n": int(len(combined)),
           "n_high": int(is_high.sum()), "n_low": int(is_low.sum()),
           "lift_high": safe_float(_lift_of(q, is_high)),
           "lift_low": safe_float(_lift_of(q, is_low)),
           "roi_taker_high": safe_float(_roi_of(q, is_high)),
           "roi_taker_low": safe_float(_roi_of(q, is_low))}
    out["diff_lift_point"] = safe_float((out["lift_high"] or 0) - (out["lift_low"] or 0))
    out["diff_roi_taker_point"] = safe_float((out["roi_taker_high"] or 0) - (out["roi_taker_low"] or 0))
    qnames = ["joint", "p123", "num_t", "den_t"]
    for tag, col, s_off in [("gid", "gid", 11), ("date", "date", 12)]:
        codes, uniq = pd.factorize(combined[col])
        k = len(uniq)
        if k < 2:
            for m in ["diff_lift", "diff_roi_taker"]:
                out[f"{m}_ci_{tag}"] = [None, None]
                out[f"p_{m}_{tag}"] = None
            continue
        # per cluster sums for high and low
        S_high = np.zeros((len(qnames), k), dtype=float)
        S_low = np.zeros((len(qnames), k), dtype=float)
        for i, qn in enumerate(qnames):
            S_high[i] = np.bincount(codes.astype(int), weights=q[qn] * is_high, minlength=k)
            S_low[i] = np.bincount(codes.astype(int), weights=q[qn] * is_low, minlength=k)
        rng = np.random.default_rng(seed + s_off)
        ix = rng.integers(0, k, size=(B, k))
        vals = {"diff_lift": [], "diff_roi_taker": []}
        step = 200
        for a in range(0, B, step):
            sub = ix[a:a + step]
            sh = {qn: S_high[i][sub].sum(axis=1) for i, qn in enumerate(qnames)}
            sl = {qn: S_low[i][sub].sum(axis=1) for i, qn in enumerate(qnames)}
            with np.errstate(divide="ignore", invalid="ignore"):
                lh = sh["joint"] / np.where(sh["p123"] > 0, sh["p123"], np.nan)
                ll = sl["joint"] / np.where(sl["p123"] > 0, sl["p123"], np.nan)
                rh = sh["num_t"] / np.where(sh["den_t"] > 0, sh["den_t"], np.nan)
                rl = sl["num_t"] / np.where(sl["den_t"] > 0, sl["den_t"], np.nan)
            vals["diff_lift"].append(lh - ll)
            vals["diff_roi_taker"].append(rh - rl)
        for m in vals:
            arr = np.concatenate(vals[m])
            arr = arr[np.isfinite(arr)]
            if not len(arr):
                out[f"{m}_ci_{tag}"] = [None, None]
                out[f"p_{m}_{tag}"] = None
                continue
            lo, hi = np.percentile(arr, [2.5, 97.5])
            p = float((np.count_nonzero(arr <= 0.0) + 1) / (len(arr) + 1))
            out[f"{m}_ci_{tag}"] = [float(lo), float(hi)]
            out[f"p_{m}_{tag}"] = p
    out["evaluated"] = True
    return out


def _lift_of(q, mask):
    m = mask > 0
    if m.sum() == 0:
        return None
    den = q["p123"][m].mean()
    return float(q["joint"][m].mean() / den) if den > 0 else None


def _roi_of(q, mask):
    m = mask > 0
    if m.sum() == 0:
        return None
    den = q["den_t"][m].sum()
    return float(q["num_t"][m].sum() / den) if den > 0 else None


# ---------------------------------------------------------------------------
# F3 Dec-2026 zero-refit sanity (player prop-pair proxy only)
# ---------------------------------------------------------------------------
def load_f3_pair():
    f = pd.read_parquet(HERE / 'fs_parlay_forward_legs.parquet')
    f = f[(f.sport == "NBA") & (f.season == "2026-27-Dec")].copy()
    f["date"] = f.date.astype(str)
    for c in ["ask", "fair", "hit", "line", "alt_dist"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f.dropna(subset=["ask", "fair", "hit", "player_key"])
    f["side"] = f.side.astype(str).str.upper()
    f = f[f.market.isin(["points", "assists", "pts", "ast"])].copy()
    # historical player prior means from 2025-26
    h = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                        columns=['season', 'player', 'pts', 'ast'])
    h = h[h.season == "2025-26"].copy()
    hm = h.groupby("player")[["pts", "ast"]].mean().reset_index()
    hm["nk"] = hm.player.apply(norm_name)
    pmap = {(r.nk): (float(r.pts), float(r.ast)) for r in hm.itertuples(index=False)}
    f["nk"] = f.player_key.apply(norm_name)
    f["prior_pts"] = f.nk.map(lambda k: pmap.get(k, (np.nan, np.nan))[0])
    f["prior_ast"] = f.nk.map(lambda k: pmap.get(k, (np.nan, np.nan))[1])
    f = f.dropna(subset=["prior_pts", "prior_ast"]).copy()
    # choose one leg per (gid,nk,market,side): smallest line distance
    f["_even"] = (f.line - f.groupby(["gid", "nk", "market", "side"]).line.transform("median")).abs()
    f = f.sort_values(["gid", "nk", "market", "side", "_even"])
    f = f.drop_duplicates(["gid", "nk", "market", "side"])
    lk = {}
    for r in f.itertuples(index=False):
        mk = "ast" if r.market in ("assists", "ast") else "pts"
        lk[(r.gid, r.nk, mk, str(r.side).lower())] = {
            "fair": float(r.fair), "ask": float(r.ask), "hit": int(r.hit)}
    rows = []
    for gid, g in f.groupby("gid", sort=False):
        # gid-level proxy: top prior scorer and distinct top prior playmaker
        gp = g.drop_duplicates("nk")
        if len(gp) < 2:
            continue
        play = gp.sort_values(["prior_ast", "nk"], ascending=[False, True]).iloc[0]
        sc = gp[gp.nk != play.nk].sort_values(["prior_pts", "nk"], ascending=[False, True]).iloc[0]
        l1 = lk.get((gid, play.nk, "ast", "no"))
        l2 = lk.get((gid, sc.nk, "pts", "no"))
        if l1 is None or l2 is None:
            continue
        rows.append({
            "gid": gid, "date": g.date.iloc[0], "team": None,
            "y1": l1["hit"], "y2": l2["hit"],
            "fair1": l1["fair"], "fair2": l2["fair"],
            "ask1": l1["ask"], "ask2": l2["ask"]})
    df = pd.DataFrame(rows)
    chk = {"nba_rows": int(len(f)), "games": int(f.gid.nunique()),
           "dates": int(f.date.nunique()),
           "note": "NBA Dec-2026 forward schema has no team field and no spread/ML leg; "
                   "gid-level prop-pair proxy sanity only (PG AST NO x Scorer PTS NO)."}
    return df, chk


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def derive_family_frame(base, family, fold_cal, train_seasons, test_season):
    d = base.copy()
    d["frag_drop"] = d.sc_drop.fillna(0.0)
    d["frag_pg_drop"] = d.pg_drop.fillna(0.0)
    a, b = fold_cal["platt_a"], fold_cal["platt_b"]
    # Conditioning player = the bundle's focal lead scorer (high-minute starter).
    d = d[(d.sc_min_mean >= STARTER_MIN_MEAN)].copy()
    d = d[np.isfinite(d.sc_min_sd) & np.isfinite(d.sc_min_mean)].copy()
    d["frag_drop"] = d.sc_drop.fillna(0.0)
    z_mean = (d.sc_min_mean - fold_cal["frag_mean"]["min_mean"]) / fold_cal["frag_std"]["min_mean"]
    z_sd = (d.sc_min_sd - fold_cal["frag_mean"]["min_sd"]) / fold_cal["frag_std"]["min_sd"]
    z_drop = (d.frag_drop - fold_cal["frag_mean"]["drop"]) / fold_cal["frag_std"]["drop"]
    d["frag_score"] = z_mean + z_sd + z_drop

    if family in ("k2_ats", "k2_ml"):
        d["y2"] = d.sc_hit_no
        d["p2"] = platt_apply(d.sc_fair_no, a, b)
        d["fair2"] = d.sc_fair_no
        d["ask2"] = d.sc_ask_no
        d["y3"] = 1
        d["p3"] = 1.0
        d["fair3"] = 1.0
        d["ask3"] = 1.0
        if family == "k2_ats":
            d["y1"] = d.dog_ats_loss.astype(int)
            d["p1"] = apply_logistic_1d(d.abs_spread, fold_cal["dog_ats_logit"])
            d["ask1"] = ASK_A
        else:
            d["y1"] = d.dog_ml_loss.astype(int)
            p1 = apply_logistic_1d(d.abs_spread, fold_cal["dog_ml_logit"])
            d["p1"] = p1
            d["ask1"] = np.clip(p1 + ML_VIG, 0.01, 0.99)
    else:  # k3
        d["y1"] = d.dog_ats_loss.astype(int)
        d["p1"] = apply_logistic_1d(d.abs_spread, fold_cal["dog_ats_logit"])
        d["ask1"] = ASK_A
        d["y2"] = d.pm_hit_no
        d["p2"] = platt_apply(d.pm_fair_no, a, b)
        d["fair2"] = d.pm_fair_no
        d["ask2"] = d.pm_ask_no
        d["y3"] = d.sc_hit_no
        d["p3"] = platt_apply(d.sc_fair_no, a, b)
        d["fair3"] = d.sc_fair_no
        d["ask3"] = d.sc_ask_no

    d["fair_prod"] = d.fair1 * d.fair2 * d.fair3 if "fair1" in d else d.p1 * d.fair2 * d.fair3
    d["ask_prod"] = d.ask1 * d.ask2 * d.ask3
    # threshold from train seasons only (causal)
    tr = d[d.season.isin(train_seasons)]
    thr = float(tr.frag_score.median()) if len(tr) else np.nan
    d["frag_group"] = np.where(d.frag_score > thr, "high_frag", "low_frag")
    out = d[d.season == test_season].copy() if test_season else d
    return out, thr, int(len(tr))


def main():
    h_emp, rfq_summary = load_rfq()
    log(f"RFQ calibration: h_emp={h_emp:.5f} (requested {H_OBS:.4f}), raw_records={rfq_summary['raw_combos_jsonl_records']}")
    h_use = H_OBS if abs(H_OBS - h_emp) < 0.05 else h_emp
    legs, pg, data_chk = load_historical()
    log(f"Historical legs={len(legs)} player_games={len(pg)} seasons={data_chk['rows_by_season']}")

    # Validate our causal f_min features against fs_parlay_legs (read-only)
    try:
        pl = pd.read_parquet(HERE / 'fs_parlay_legs.parquet',
                             columns=['sport', 'season', 'date', 'gid', 'player_key',
                                      'market', 'side', 'f_min_mean', 'f_min_sd'])
        pl = pl[(pl.sport == 'NBA') & (pl.market == 'pts') & (pl.side.astype(str).str.upper() == 'YES')].copy()
        pl['date'] = pl.date.astype(str); pl['gid'] = pl.gid.astype(str)
        pgx = pg.copy(); pgx['player_key'] = pgx.pid.map(lambda p: None)  # placeholder
        # map via legs player names
        names = legs[['gid', 'pid', 'stat']].merge(
            pg[['gid', 'pid', 'f_min_mean', 'f_min_sd']], on=['gid', 'pid'], how='left')
        # use fs_nba_base player name map for validation
        bnames = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                                 columns=['gid', 'pid', 'player', 'stat'])
        bnames = bnames.drop_duplicates(['gid', 'pid'])
        def pkey(s):
            s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
            return re.sub(r"[^a-z0-9 ]", " ", s).split()
        pv = pg[['gid', 'pid', 'f_min_mean', 'f_min_sd']].merge(bnames, on=['gid', 'pid'], how='left')
        pv['player_key'] = pv.player.apply(lambda s: " ".join(pkey(s)))
        pv = pv.merge(pl[['gid', 'player_key', 'f_min_mean', 'f_min_sd']],
                      on=['gid', 'player_key'], how='inner', suffixes=['_ours', '_parlay'])
        if len(pv) > 5:
            corr_m = float(pv['f_min_mean_ours'].corr(pv['f_min_mean_parlay'], method='spearman'))
            corr_s = float(pv['f_min_sd_ours'].corr(pv['f_min_sd_parlay'], method='spearman'))
            val = {'overlap_rows': int(len(pv)), 'spearman_f_min_mean': safe_float(corr_m),
                   'spearman_f_min_sd': safe_float(corr_s),
                   'note': 'ours computed strictly shift(1) from fs_nba_base prior games; '
                           'parlay f_min_* reported by fs_parlay_legs'}
        else:
            val = {'overlap_rows': int(len(pv)), 'note': 'insufficient overlap'}
    except Exception as e:
        val = {'error': str(e)}
    data_chk['fs_parlay_legs_feature_validation'] = val

    rt = build_role_table(pg)
    log(f"Role table rows={len(rt)} games={rt.gid.nunique() if len(rt) else 0}")
    lk = leg_lookup(legs)
    games = load_games()
    log(f"Games rows={len(games)} seasons={games.groupby('season').size().to_dict()}")
    bundles = build_bundle_rows(rt, lk, games)
    log(f"Underdog bundle base rows={len(bundles)} games={bundles.gid.nunique() if len(bundles) else 0} "
        f"seasons={bundles.groupby('season').size().to_dict() if len(bundles) else {}}")
    data_chk['bundle_rows_by_season'] = {str(k): int(v) for k, v in bundles.groupby("season").size().items()}
    data_chk['bundle_games'] = int(bundles.gid.nunique()) if len(bundles) else 0

    # Per-fold causal calibration + fragility standardization + thresholds
    sides = pd.DataFrame({
        "season": np.concatenate([legs.season.values, legs.season.values]),
        "fair": np.concatenate([legs.nv_over.values, 1.0 - legs.nv_over.values]),
        "y": np.concatenate([legs.over.values, 1 - legs.over.values]),
    })
    cal = {}
    for fold in FOLDS:
        fname = fold["fold"]
        tr_sides = sides[sides.season.isin(fold["train"])]
        a, b = platt_fit(tr_sides.fair.values, tr_sides.y.values)
        gtr = games[games.season.isin(fold["train"])].copy()
        # dog ATS loss logistic
        dog_rows = []
        for r in gtr.itertuples(index=False):
            if r.hs > 0:
                dog_rows.append((float(r.abs_spread), int(r.home_ats_win == 0)))
            elif r.hs < 0:
                dog_rows.append((float(r.abs_spread), int(r.away_ats_win == 0)))
        dd = pd.DataFrame(dog_rows, columns=["s", "y"])
        dog_ats_logit = fit_logistic_1d(dd["s"].values, dd["y"].values, center=6.0)
        # dog ML loss logistic
        ml_rows = []
        for r in gtr.itertuples(index=False):
            if r.hs > 0:
                ml_rows.append((float(r.abs_spread), int(r.margin < 0)))
            elif r.hs < 0:
                ml_rows.append((float(r.abs_spread), int(r.margin > 0)))
        dm = pd.DataFrame(ml_rows, columns=["s", "y"])
        dog_ml_logit = fit_logistic_1d(dm["s"].values, dm["y"].values, center=6.0)
        # fragility standardization on train starter player-games
        pgt = pg[pg.season.isin(fold["train"])].copy()
        pgt = pgt[pgt.f_min_mean >= STARTER_MIN_MEAN].copy()
        pgt = pgt[np.isfinite(pgt.f_min_sd) & np.isfinite(pgt.f_min_mean)].copy()
        pgt["drop_fill"] = pgt.blowout_min_drop.fillna(0.0)
        frag_mean = {
            "min_mean": float(pgt.f_min_mean.mean()),
            "min_sd": float(pgt.f_min_sd.mean()),
            "drop": float(pgt.drop_fill.mean()),
        }
        frag_std = {
            "min_mean": float(pgt.f_min_mean.std(ddof=0)) or 1.0,
            "min_sd": float(pgt.f_min_sd.std(ddof=0)) or 1.0,
            "drop": float(pgt.drop_fill.std(ddof=0)) or 1.0,
        }
        tr_g = set(bundles[bundles.season.isin(fold["train"])].gid.astype(str))
        te_g = set(bundles[bundles.season == fold["test"]].gid.astype(str))
        cal[fname] = {
            "platt_a": a, "platt_b": b,
            "dog_ats_logit": dog_ats_logit, "dog_ml_logit": dog_ml_logit,
            "frag_mean": frag_mean, "frag_std": frag_std,
            "n_train_sides": int(len(tr_sides)),
            "train_hit_rate": safe_float(tr_sides.y.mean()),
            "train_mean_fair": safe_float(tr_sides.fair.mean()),
            "n_train_starter_player_games": int(len(pgt)),
            "gid_overlap_train_test": int(len(tr_g & te_g)),
            "n_train_gid": int(len(tr_g)), "n_test_gid": int(len(te_g)),
        }
        assert cal[fname]["gid_overlap_train_test"] == 0, f"gid leakage in {fname}"
        log(f"Calibration {fname}: plat=({a:.3f},{b:.3f}) "
            f"dog_ats={dog_ats_logit} dog_ml={dog_ml_logit} gid_overlap=0")
    data_chk["calibration"] = cal

    cell_results = {}
    all_tests = []
    diff_results = {}
    for fi, fam in enumerate(FAMILIES):
        for fj, fold in enumerate(FOLDS):
            fname = fold["fold"]
            d, thr, n_tr = derive_family_frame(bundles, fam, cal[fname], fold["train"], fold["test"])
            cal[fname][f"frag_threshold_{fam}"] = safe_float(thr)
            cal[fname][f"n_train_eligible_{fam}"] = int(n_tr)
            if len(d) == 0:
                continue
            for si, stratum in enumerate(STRATA):
                if stratum == "moderate":
                    smask = ((d.abs_spread >= 5.0) & (d.abs_spread < 10.0)).to_numpy()
                else:
                    smask = (d.abs_spread >= 10.0).to_numpy()
                ds = d[smask].copy()
                for gi, grp in enumerate(GROUPS):
                    test = ds[ds.frag_group == grp].copy()
                    cell_key = f"{fam}|{stratum}|{grp}"
                    cell_results.setdefault(cell_key, {"family": fam, "stratum": stratum,
                                                       "frag_group": grp, "folds": {}})
                    if len(test) < MIN_N:
                        cell_results[cell_key]["folds"][fname] = {
                            "n": int(len(test)), "evaluated": False,
                            "skip_reason": f"n<{MIN_N}"}
                        continue
                    res = eval_cell(test, SEED + fi * 1000 + fj * 100 + si * 31 + gi * 7)
                    cell_results[cell_key]["folds"][fname] = res
                    metric_map = [
                        ("lift", "lift"),
                        ("superlinearity_ratio", "superlinearity_ratio"),
                        ("roi_taker_h0966", "roi_taker_h0966"),
                        ("roi_maker_h0966", "roi_maker_h0966"),
                    ]
                    for metric, key in metric_map:
                        for cl in ["gid", "date"]:
                            p = res.get(f"p_{metric}_{cl}")
                            if p is not None:
                                all_tests.append({
                                    "test_id": f"{cell_key}|{fname}|{metric}|{cl}",
                                    "family": fam, "stratum": stratum, "frag_group": grp,
                                    "fold": fname, "metric": metric, "cluster": cl,
                                    "estimate": res.get(key),
                                    "p": p,
                                    "null": 0.0 if metric.startswith("roi") else 1.0,
                                })
                    log(f"{fam}/{stratum}/{grp} {fname}: n={res['n']} L={res['lift']:.4f} "
                        f"super={res['superlinearity_ratio']} roi_t={res['roi_taker_h0966']:.4f} "
                        f"h_crit={res['h_crit_taker']}")
                # paired high-low diff on full stratum universe
                if len(ds) > 0:
                    both = ds[ds.frag_group.isin(GROUPS)].copy()
                    dr = eval_high_low_diff(both, H=H_PRIMARY,
                                            seed=SEED + fi * 500 + fj * 50 + si * 9)
                    dkey = f"{fam}|{stratum}"
                    diff_results.setdefault(dkey, {"family": fam, "stratum": stratum, "folds": {}})
                    diff_results[dkey]["folds"][fname] = dr
                    for metric in ["diff_lift", "diff_roi_taker"]:
                        for cl in ["gid", "date"]:
                            p = dr.get(f"p_{metric}_{cl}")
                            if p is not None:
                                all_tests.append({
                                    "test_id": f"{dkey}|{fname}|{metric}|{cl}",
                                    "family": fam, "stratum": stratum, "frag_group": "high_minus_low",
                                    "fold": fname, "metric": metric, "cluster": cl,
                                    "estimate": dr.get(metric.replace("_roi_taker", "_roi_taker_point")
                                                       .replace("diff_lift", "diff_lift_point")
                                                       if metric == "diff_lift" else "diff_roi_taker_point"),
                                    "p": p, "null": 0.0,
                                })

    bp, hp = bh_holm(all_tests)
    for t, b, h in zip(all_tests, bp, hp):
        t["q_bh"] = safe_float(b)
        t["p_holm"] = safe_float(h)
    min_bh = min([t["q_bh"] for t in all_tests if t["q_bh"] is not None], default=None)
    min_holm = min([t["p_holm"] for t in all_tests if t["p_holm"] is not None], default=None)
    n_bh = int(sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["p_holm"] is not None and t["p_holm"] <= 0.05))

    # Gate evaluation
    gates = {}
    edge = False
    passing_cells = []
    for cell_key, cr in cell_results.items():
        ok = True
        reasons = []
        for fname in ["F1", "F2"]:
            r = cr["folds"].get(fname, {})
            if not r.get("evaluated"):
                ok = False
                reasons.append(f"{fname}:not_evaluated")
                continue
            roi_ok = r.get("roi_taker_h0966") is not None and r["roi_taker_h0966"] > 0
            ci_g = r.get("roi_taker_h0966_ci_gid") or [None, None]
            ci_d = r.get("roi_taker_h0966_ci_date") or [None, None]
            ci_ok = (ci_g[0] is not None and ci_g[0] > 0 and
                     ci_d[0] is not None and ci_d[0] > 0)
            q_ok = True
            for t in all_tests:
                if (t["family"] == cr["family"] and t["stratum"] == cr["stratum"] and
                        t["frag_group"] == cr["frag_group"] and t["fold"] == fname and
                        t["metric"] == "roi_taker_h0966"):
                    if t["q_bh"] is None or t["q_bh"] > 0.05:
                        q_ok = False
            if not roi_ok:
                reasons.append(f"{fname}:roi<=0")
            if not ci_ok:
                reasons.append(f"{fname}:ci_not>0")
            if not q_ok:
                reasons.append(f"{fname}:bh>0.05")
            ok = ok and roi_ok and ci_ok and q_ok
        gates[cell_key] = {"pass": bool(ok), "reasons": reasons}
        if ok:
            edge = True
            passing_cells.append(cell_key)

    # DEPLOYABLE FIX: high_frag improvement over low_frag baseline on full stratum universe
    deployable = False
    deployable_cells = []
    for dkey, dr in diff_results.items():
        ok = True
        reasons = []
        for fname in ["F1", "F2"]:
            r = dr["folds"].get(fname, {})
            if not r.get("evaluated"):
                ok = False
                reasons.append(f"{fname}:not_evaluated")
                continue
            diff_ok = (r.get("diff_roi_taker_point") or -1) > 0
            ci_g = r.get("diff_roi_taker_ci_gid") or [None, None]
            ci_d = r.get("diff_roi_taker_ci_date") or [None, None]
            ci_ok = (ci_g[0] is not None and ci_g[0] > 0 and
                     ci_d[0] is not None and ci_d[0] > 0)
            q_ok = True
            for t in all_tests:
                if (t["family"] == dr["family"] and t["stratum"] == dr["stratum"] and
                        t["frag_group"] == "high_minus_low" and t["fold"] == fname and
                        t["metric"] == "diff_roi_taker"):
                    if t["q_bh"] is None or t["q_bh"] > 0.05:
                        q_ok = False
            if not diff_ok:
                reasons.append(f"{fname}:diff<=0")
            if not ci_ok:
                reasons.append(f"{fname}:ci_not>0")
            if not q_ok:
                reasons.append(f"{fname}:bh>0.05")
            ok = ok and diff_ok and ci_ok and q_ok
        gates[f"deployable|{dkey}"] = {"pass": bool(ok), "reasons": reasons}
        if ok:
            deployable = True
            deployable_cells.append(dkey)

    # F3 Dec-2026 zero-refit prop-pair proxy sanity
    f3_res = {}
    try:
        f3df, f3_chk = load_f3_pair()
        a2, b2 = cal["F2"]["platt_a"], cal["F2"]["platt_b"]
        if len(f3df):
            y1 = f3df.y1.to_numpy(float); y2 = f3df.y2.to_numpy(float)
            p1 = platt_apply(f3df.fair1.to_numpy(float), a2, b2)
            p2 = platt_apply(f3df.fair2.to_numpy(float), a2, b2)
            joint = y1 * y2
            exp = p1 * p2
            ask_prod = f3df.ask1.to_numpy(float) * f3df.ask2.to_numpy(float)
            price = np.clip(ask_prod / h_use, 0.01, 0.99)
            fee = kalshi_fee(price, "taker")
            roi = float(np.sum(joint - price - fee) / np.sum(price + fee))
            f3_res = {
                "n": int(len(f3df)),
                "games": int(f3df.gid.nunique()),
                "lift": safe_float(float(joint.mean() / exp.mean()) if exp.mean() > 0 else None),
                "roi_taker_h_obs": safe_float(roi),
                "note": f3_chk["note"],
            }
        else:
            f3_res = {"n": 0, "evaluated": False, "note": f3_chk["note"]}
        data_chk["f3"] = f3_chk
    except Exception as e:
        f3_res = {"error": str(e)}
        data_chk["f3"] = {"error": str(e)}

    log(f"Multiplicity: {len(all_tests)} tests, min_bh={min_bh}, bh<=0.05={n_bh}, holm<=0.05={n_holm}")
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    result = {
        "study": "FBQ-321",
        "title": "Starter-Minutes-Fragility Conditioned Blowout Collapse Bundles",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B, "read_only": True,
        "data": {
            "sources": ["fs_nba_base.parquet", "fs_parlay_legs.parquet",
                        "fbq189_games_clean.csv", "rfq_fills.csv",
                        "real_kalshi_combos.jsonl", "fs_parlay_forward_legs.parquet"],
            "historical": data_chk,
            "excluded_dates": ["11-28", "11-29"],
            "folds": {f["fold"]: {"train": f["train"], "test": f["test"]} for f in FOLDS},
            "spread_regimes": {
                "moderate": "5 <= |hs| < 10",
                "heavy": "|hs| >= 10",
                "source": "fbq189_games_clean.csv hs (home spread)",
            },
                        "fragility": {
                "window": WINDOW, "min_apps": MIN_APPS,
                "conditioning_player": "lead scorer (focal high-minute starter) of the underdog bundle",
                "starter_rule": f"causal f_min_mean >= {STARTER_MIN_MEAN}",
                "blowout_loss": f"team margin_actual <= -{BLOWOUT_MARGIN}",
                "drop_definition": "mean prior non-blowout min - mean prior blowout-loss min",
                "index": "z(f_min_mean)+z(f_min_sd)+z(blowout_min_drop), train-fold stats",
                "split": "train-fold median of eligible bundle frag score",
                "min_n_evaluated": MIN_N, "small_n_warning_below": SMALL_N,
            },
            "bundle_definitions": {
                "k2_ats": "Underdog ATS loss + Lead Scorer PTS NO",
                "k2_ml": "Underdog ML loss + Lead Scorer PTS NO",
                "k3": "Underdog ATS loss + Playmaker AST NO + Lead Scorer PTS NO",
            },
            "game_leg_pricing": {
                "ats_ask": ASK_A,
                "ml_ask": f"clip(calibrated fair + {ML_VIG}, 0.01, 0.99)",
                "note": "no local historical NBA ATS/ML ask in fs_parlay_legs; "
                        "ATS uses -110/-110 proxy consistent with FBQ-301; ML uses vig proxy",
            },
        },
        "rfq_haircut": rfq_summary,
        "fee_formulas": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
            "price_rule": "combo_price = clip(ask_prod / H, 0.01, 0.99)",
            "H_grid": H_GRID, "H_primary": H_PRIMARY,
        },
        "cells": cell_results,
        "high_minus_low": diff_results,
        "f3_dec2026_secondary": f3_res,
        "multiplicity": {
            "n_tests": len(all_tests), "min_bh_q": min_bh, "min_holm_p": min_holm,
            "n_bh_le_0.05": n_bh, "n_holm_le_0.05": n_holm,
        },
        "gates": gates,
        "passing_cells": passing_cells,
        "deployable_cells": deployable_cells,
        "EDGE": bool(edge),
        "DEPLOYABLE_FIX": bool(deployable),
        "verdict": verdict,
        "all_tests": all_tests,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2)

    # Markdown report
    L = []
    L.append("# FBQ-321: Starter-Minutes-Fragility Conditioned Blowout Collapse Bundles")
    L.append("")
    L.append(f"- Generated: {result['generated_at']} | seed={SEED} | B={B}")
    L.append("- Read-only sources: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, "
             "`fbq189_games_clean.csv`, `rfq_fills.csv`, `data/real_kalshi_combos.jsonl`, "
             "`fs_parlay_forward_legs.parquet`. No SQLite opened.")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
             "test 2025-26; Nov 28-29 excluded; zero train/test gid overlap asserted.")
    L.append(f"- RFQ haircut: observed h_emp={h_emp:.4f} (tax {1/h_emp:.4f}x); "
             f"H grid {H_GRID}; primary H={H_PRIMARY:.4f}; combo price = ask_prod / H.")
    L.append("- Fragility strictly causal (prior games, W=10, min=3 apps): "
             "conditioning on the bundle's lead scorer, starter `f_min_mean >= 33`, "
             "`f_min_sd`, `blowout_min_drop`; z-index with train-fold stats; "
             "high/low split at train-fold median; cells n>=" + str(MIN_N) + " evaluated.")
    L.append("- Bundles: k2_ats (Underdog ATS loss + Scorer PTS NO), "
             "k2_ml (Underdog ML loss + Scorer PTS NO), "
             "k3 (Underdog ATS loss + PG AST NO + Scorer PTS NO).")
    L.append("- Spread strata: moderate 5 <= |hs| < 10; heavy |hs| >= 10.")
    L.append("")
    L.append("## Primary F1/F2 results by family, stratum, fragility group")
    L.append("")
    L.append("| Family | Stratum | Group | Fold | n | games | obs q | L | super | "
             "ROI_t H.85 | ROI_t H.90 | ROI_t H.966 | taker CI gid / date (H.966) | "
             "maker H.966 | h_crit |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for fam in FAMILIES:
        for stratum in STRATA:
            for grp in GROUPS:
                key = f"{fam}|{stratum}|{grp}"
                for fname in ["F1", "F2"]:
                    r = cell_results.get(key, {}).get("folds", {}).get(fname, {})
                    if not r.get("evaluated"):
                        L.append(f"| {fam} | {stratum} | {grp} | {fname} | {r.get('n', 0)} | "
                                 f"- | - | - | - | - | - | - | - | - | - |")
                        continue
                    cg = r.get("roi_taker_h0966_ci_gid") or [None, None]
                    cd = r.get("roi_taker_h0966_ci_date") or [None, None]
                    ci_s = (f"[{cg[0]:.3f},{cg[1]:.3f}] / [{cd[0]:.3f},{cd[1]:.3f}]"
                            if cg[0] is not None and cd[0] is not None else "-")
                    L.append(
                        f"| {fam} | {stratum} | {grp} | {fname} | {r['n']} | {r['games']} | "
                        f"{r['obs_joint_hit_rate']:.4f} | {r['lift']:.4f} | "
                        f"{r['superlinearity_ratio']:.4f} | {r['roi_taker_h085']:.4f} | "
                        f"{r['roi_taker_h090']:.4f} | {r['roi_taker_h0966']:.4f} | {ci_s} | "
                        f"{r['roi_maker_h0966']:.4f} | {r['h_crit_taker']:.4f} |")
    L.append("")
    L.append("## High-fragility minus low-fragility (full stratum universe, H=0.966)")
    L.append("")
    L.append("| Family | Stratum | Fold | n high | n low | lift high | lift low | "
             "rho_t high | rho_t low | diff ROI_t | diff ROI CI gid / date | p gid / p date | "
             "diff lift | q_BH diff ROI (min) |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for fam in FAMILIES:
        for stratum in STRATA:
            key = f"{fam}|{stratum}"
            for fname in ["F1", "F2"]:
                r = diff_results.get(key, {}).get("folds", {}).get(fname, {})
                if not r.get("evaluated"):
                    L.append(f"| {fam} | {stratum} | {fname} | - | - | - | - | - | - | - | - | - | - | - |")
                    continue
                cg = r.get("diff_roi_taker_ci_gid") or [None, None]
                cd = r.get("diff_roi_taker_ci_date") or [None, None]
                ci_s = (f"[{cg[0]:.3f},{cg[1]:.3f}] / [{cd[0]:.3f},{cd[1]:.3f}]"
                        if cg[0] is not None and cd[0] is not None else "-")
                qvals = [t["q_bh"] for t in all_tests
                         if t["family"] == fam and t["stratum"] == stratum and
                         t["frag_group"] == "high_minus_low" and t["fold"] == fname and
                         t["metric"] == "diff_roi_taker" and t["q_bh"] is not None]
                qmin = min(qvals) if qvals else None
                L.append(
                    f"| {fam} | {stratum} | {fname} | {r.get('n_high', 0)} | {r.get('n_low', 0)} | "
                    f"{r.get('lift_high') or float('nan'):.4f} | {r.get('lift_low') or float('nan'):.4f} | "
                    f"{r.get('roi_taker_high') or float('nan'):.4f} | "
                    f"{r.get('roi_taker_low') or float('nan'):.4f} | "
                    f"{r.get('diff_roi_taker_point') or float('nan'):.4f} | {ci_s} | "
                    f"{r.get('p_diff_roi_taker_gid')} / {r.get('p_diff_roi_taker_date')} | "
                    f"{r.get('diff_lift_point') or float('nan'):.4f} | "
                    f"{qmin if qmin is not None else '-'} |")
    L.append("")
    L.append("## F3 Dec-2026 zero-refit sanity (secondary)")
    L.append("")
    for k, v in f3_res.items():
        L.append(f"- {k}: {v}")
    L.append("")
    L.append("## Multiplicity and gate")
    L.append("")
    L.append(f"- Tests in full family: {len(all_tests)}; BH q<=0.05: {n_bh}; "
             f"Holm p<=0.05: {n_holm}; min BH q={min_bh}; min Holm p={min_holm}.")
    L.append(f"- EDGE passing cells: {passing_cells if passing_cells else 'none'}.")
    L.append(f"- DEPLOYABLE FIX cells: {deployable_cells if deployable_cells else 'none'}.")
    L.append(f"- Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}).")
    L.append("")
    L.append("## Notes")
    L.append("- EDGE gate: positive post-fee taker ROI in both F1 and F2, both gid- and "
             "date-clustered 95% CI > 0, and BH q<=0.05 on the full test family.")
    L.append("- DEPLOYABLE FIX gate: high-frag minus low-frag OOS ROI improvement positive "
             "in both folds, both cluster CIs > 0, and BH q<=0.05.")
    L.append("- Super-additivity ratio = lift / geometric mean of marginal lifts.")
    L.append("- No prediction dumps written; only this JSON/MD report and script.")
    L.append("- No SQLite opened, no live endpoints, no bets, no credentials, no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")

    # Append 5-line summary to MASTER_FINDINGS.md once
    marker = "FBQ-321"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        best = None
        for key, cr in cell_results.items():
            for fname in ["F1", "F2"]:
                r = cr["folds"].get(fname, {})
                if r.get("evaluated") and r.get("lift") is not None:
                    if best is None or r["lift"] > best[1]:
                        best = (f"{key}/{fname}", r["lift"], r["roi_taker_h0966"],
                                r["superlinearity_ratio"])
        summary = []
        summary.append(f"\n## {marker} — starter-minutes-fragility blowout-collapse bundles (2026-12-23)")
        summary.append("1. **OOS metric:** causal starter-minutes fragility "
                       "(f_min_mean>=33, f_min_sd, blowout-loss minutes drop) x K=2 "
                       "(Underdog ATS/ML loss + Scorer PTS NO) and K=3 (Underdog ATS loss + "
                       "PG AST NO + Scorer PTS NO) in moderate/heavy spread games; F1/F2 "
                       "zero gid overlap, Nov 28-29 excluded; observed RFQ h=0.9660; "
                       "exact taker/maker fees; H grid 0.85/0.90/0.9660.")
        summary.append(f"2. **Lift/ROI:** highest L cell {best[0] if best else 'n/a'} "
                       f"L={best[1]:.4f} super={best[3]:.4f} ROI_taker={best[2]:.4f}; "
                       f"EDGE cells={passing_cells if passing_cells else 'none'}; "
                       f"DEPLOYABLE FIX cells={deployable_cells if deployable_cells else 'none'}.")
        summary.append(f"3. **Multiplicity:** {len(all_tests)} tests (date+gid clusters each, "
                       f"incl. high-low diffs), BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, "
                       f"min BH q={min_bh}, min Holm p={min_holm}.")
        summary.append(f"4. **Verdict:** **{verdict}** (EDGE={edge}, "
                       f"DEPLOYABLE_FIX={deployable}); F3 Dec-2026 prop-pair proxy sanity "
                       f"(no NBA spread/ML leg in forward schema).")
        summary.append(f"5. **Artifacts:** `fbq321_starter_minutes_fragility_blowout_collapse_bundles.py`, "
                       f"`.json`, `.md`; no SQLite opened, no prediction dumps retained, "
                       f"no bets/APIs/secrets, no pushes.")
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    log("Wrote JSON/MD and appended MASTER_FINDINGS summary.")


if __name__ == "__main__":
    main()
