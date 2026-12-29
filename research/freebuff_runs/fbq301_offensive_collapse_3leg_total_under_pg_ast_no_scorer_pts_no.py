#!/usr/bin/env python3
"""FBQ-301: 3-Leg Offensive-Collapse Game-Script Bundles.

Bundles per team-game (strictly causal roles t<game_date, W=10, min=3 apps):
  (1) collapse_no:        Game Total UNDER + Playmaker AST NO + Lead Scorer PTS NO
  (2) shootout_yes:       Game Total OVER  + Playmaker AST YES + Lead Scorer PTS YES
  (3) blowout_dog_collapse: Underdog Team ATS Loss + Underdog PG AST NO + Underdog Scorer PTS NO

Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fbq189_games_clean.csv  (NBA game total line T, spread hs, outcome)
  research/freebuff_runs/corr_legs.parquet       (F3 Dec-2026 prop-pair sanity only)
  research/freebuff_runs/rfq_fills.csv           (observed Kalshi RFQ haircut)

Fixed walk-forward folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: Dec-2026 real-ask zero-refit sanity (prop-pair only; no NBA game-total leg).

No SQLite opened. No live endpoints. No secrets. No bets. No git commit/push.
Writes only fbq301_offensive_collapse_3leg_total_under_pg_ast_no_scorer_pts_no.{json,md}
and appends a 5-line summary to MASTER_FINDINGS.md (once).
"""
from __future__ import annotations

import json
import math
import re
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path('/workspace/master-betting/research/freebuff_runs')
OUT_JSON = HERE / 'fbq301_offensive_collapse_3leg_total_under_pg_ast_no_scorer_pts_no.json'
OUT_MD = HERE / 'fbq301_offensive_collapse_3leg_total_under_pg_ast_no_scorer_pts_no.md'
MASTER = HERE / 'MASTER_FINDINGS.md'

SEED = 3012026
B = 1000
WINDOW = 10
MIN_APPS = 3
MIN_N = 30
ASK_A = 110.0 / 210.0  # NBA game total / ATS: no local historical price, -110 both sides
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = ["collapse_no", "shootout_yes", "blowout_dog_collapse"]
STRATA = ["all", "tercile_low", "tercile_mid", "tercile_high", "moderate", "blowout"]
TAKER = 0.07
MAKER = 0.0175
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
# Observed Kalshi RFQ haircut
# ---------------------------------------------------------------------------
def load_rfq():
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
        "n_valid_fills": int(len(rf)),
        "n_small_le10": int(len(small)),
        "n_k3_fills": int(len(k3)),
        "h_emp_partialfill_fair_le10": safe_float(h_emp),
        "h_emp_all": safe_float(rf.ff.median()),
        "h_emp_k3_only": safe_float(k3.ff.median()) if len(k3) else None,
        "tax_multiplier_le10": safe_float(1.0 / h_emp) if h_emp else None,
        "pricing_rule": "combo_price = clip(ask_prod / h, 0.01, 0.99)",
    }


# ---------------------------------------------------------------------------
# Historical panel, lagged roles, game legs
# ---------------------------------------------------------------------------
def load_historical():
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    b["date"] = b["date_et"].astype(str)
    b["gid"] = b.gid.astype(str)
    nov = b.date.str[5:10].isin(["11-28", "11-29"])
    n_nov = int(nov.sum())
    b = b[~nov].copy()
    b = b[b.stat.isin(["pts", "reb", "ast"])].copy()
    legs = b[["gid", "pid", "date", "season", "team", "opp", "stat", "line",
              "nv_over", "po", "pu", "over", "mean_stat", "n_prior"]].copy()
    for c in ["nv_over", "po", "pu", "over"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs.dropna(subset=["nv_over", "po", "pu", "over", "date"])
    legs["over"] = legs.over.astype(int).clip(0, 1)
    # dedupe one leg per (gid,pid,stat) to avoid duplicate prop lines
    legs = legs.sort_values(["gid", "pid", "stat", "date"])
    legs = legs.drop_duplicates(["gid", "pid", "stat"]).reset_index(drop=True)

    pg = b.sort_values(["pid", "date", "gid"]).drop_duplicates(["gid", "pid"]).copy()
    pg = pg[["gid", "pid", "date", "season", "team", "opp", "pts", "reb", "ast"]].copy()
    for s in ["pts", "reb", "ast"]:
        pg[s] = pd.to_numeric(pg[s], errors="coerce")
    pg = pg.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    for s in ["pts", "reb", "ast"]:
        pg[f"lag_{s}"] = (pg.groupby("pid")[s]
                          .transform(lambda x: x.shift(1).rolling(WINDOW, min_periods=MIN_APPS).mean()))
    chk = {
        "legs_rows": int(len(legs)),
        "nov2829_excluded_rows": n_nov,
        "player_games": int(len(pg)),
        "rows_by_season": {k: int(v) for k, v in legs.groupby("season").size().items()},
        "unique_gid": int(legs.gid.nunique()),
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
        })
    rt = pd.DataFrame(rows)
    return rt


def load_games():
    g = pd.read_csv(HERE / 'fbq189_games_clean.csv', dtype={'gid': str})
    g["date"] = g["date"].astype(str)
    g["T"] = pd.to_numeric(g["total"], errors="coerce")
    g["actual_total"] = pd.to_numeric(g.home_score, errors="coerce") + pd.to_numeric(g.away_score, errors="coerce")
    g["hs"] = pd.to_numeric(g["hs"], errors="coerce")
    g["margin"] = pd.to_numeric(g["margin"], errors="coerce")
    g["z"] = pd.to_numeric(g["z"], errors="coerce")
    g["abs_spread"] = g["hs"].abs()
    g = g.dropna(subset=["T", "actual_total", "hs", "margin", "z"]).copy()
    g = g[g.actual_total != g["T"]].copy()      # total pushes
    g["under_hit"] = (g.actual_total < g["T"]).astype(int)
    g["over_hit"] = (g.actual_total > g["T"]).astype(int)
    # home/away ATS margin: z = margin + hs (home); away = -z
    g = g[g["z"] != 0].copy()                    # ATS pushes
    g["home_ats_win"] = (g["z"] > 0).astype(int)
    g["away_ats_win"] = (g["z"] < 0).astype(int)
    g = g.drop_duplicates("gid").reset_index(drop=True)
    # underdog designation: hs > 0 => home dog; hs < 0 => away dog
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
    """One row per team-game with the 3 leg identities (prop legs + game leg)."""
    gmap = games.set_index("gid")
    rows = []
    for r in rt.itertuples(index=False):
        if r.gid not in gmap.index:
            continue
        if pd.isna(r.playmaker) or pd.isna(r.scorer) or r.playmaker == r.scorer:
            continue
        l1 = lk.get((r.gid, r.playmaker, "ast"))
        l2 = lk.get((r.gid, r.scorer, "pts"))
        if l1 is None or l2 is None:
            continue
        gr = gmap.loc[r.gid]
        if isinstance(gr, pd.DataFrame):
            gr = gr.iloc[0]
        # underdog team: home if hs>0, away if hs<0
        if gr.hs > 0:
            dog_team = gr.home_team
            dog_is_home = True
        elif gr.hs < 0:
            dog_team = gr.away_team
            dog_is_home = False
        else:
            dog_team = None
            dog_is_home = None
        is_dog = (dog_team == r.team)
        if dog_is_home is True:
            dog_ats_loss = int(gr.home_ats_win == 0)
            dog_ml_loss = int(gr.margin < 0)
        elif dog_is_home is False:
            dog_ats_loss = int(gr.away_ats_win == 0)
            dog_ml_loss = int(gr.margin > 0)
        else:
            dog_ats_loss = np.nan
            dog_ml_loss = np.nan
        rows.append({
            "gid": r.gid, "date": r.date, "season": r.season, "team": r.team,
            "is_dog": bool(is_dog),
            "T": float(gr["T"]), "actual_total": float(gr.actual_total),
            "hs": float(gr.hs), "abs_spread": float(gr.abs_spread),
            "under_hit": int(gr.under_hit), "over_hit": int(gr.over_hit),
            "dog_ats_loss": dog_ats_loss, "dog_ml_loss": dog_ml_loss,
            # player prop legs
            "pm_hit_no": l1["hit_no"], "pm_hit_yes": l1["hit_yes"],
            "pm_fair_no": l1["fair_no"], "pm_fair_yes": l1["fair_yes"],
            "pm_ask_no": l1["ask_no"], "pm_ask_yes": l1["ask_yes"],
            "sc_hit_no": l2["hit_no"], "sc_hit_yes": l2["hit_yes"],
            "sc_fair_no": l2["fair_no"], "sc_fair_yes": l2["fair_yes"],
            "sc_ask_no": l2["ask_no"], "sc_ask_yes": l2["ask_yes"],
        })
    df = pd.DataFrame(rows)
    if len(df):
        T = df["T"].to_numpy(float)
        df["total_fair_under_prior"] = np.clip(
            1.0 / (1.0 + np.exp(0.03 * (T - 228.5))), 0.01, 0.99)  # placeholder, replaced per fold
        df["total_fair_over_prior"] = 1.0 - df.total_fair_under_prior
        df["dog_spread"] = df["abs_spread"]
    return df


# ---------------------------------------------------------------------------
# Cell evaluation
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
        if f(mid) == 0:
            return float(mid)
        if f(mid) * flo <= 0:
            hi = mid
        else:
            lo = mid
            flo = f(mid)
    return float(0.5 * (lo + hi))


def eval_cell(test, h_emp, seed):
    """test must contain columns y1,y2,y3,p1,p2,p3,fair_prod,ask_prod."""
    n = int(len(test))
    if n == 0:
        return {"n": 0, "evaluated": False}
    y1 = test.y1.to_numpy(float)
    y2 = test.y2.to_numpy(float)
    y3 = test.y3.to_numpy(float)
    p1 = test.p1.to_numpy(float)
    p2 = test.p2.to_numpy(float)
    p3 = test.p3.to_numpy(float)
    joint = y1 * y2 * y3
    exp3 = p1 * p2 * p3
    obs = float(joint.mean())
    exp_cal = float(exp3.mean())
    lift = obs / exp_cal if exp_cal > 0 else None
    fair_prod = test.fair_prod.to_numpy(float)
    lift_raw = obs / float(fair_prod.mean()) if float(fair_prod.mean()) > 0 else None

    # pairwise lifts
    def pair_lift(ya, yb, pa, pb):
        den = float(np.mean(pa * pb))
        return float(np.mean(ya * yb) / den) if den > 0 else None
    L12 = pair_lift(y1, y2, p1, p2)  # game leg x pg
    L13 = pair_lift(y1, y3, p1, p3)  # game leg x scorer
    L23 = pair_lift(y2, y3, p2, p3)  # pg x scorer
    super_ratio = None
    if lift is not None and all(v is not None and v > 0 for v in (L12, L13, L23)):
        super_ratio = float(lift / math.sqrt(L12 * L13 * L23))

    ask_prod = test.ask_prod.to_numpy(float)
    price = np.clip(ask_prod / h_emp, 0.01, 0.99)
    fee_t = kalshi_fee(price, "taker")
    fee_m = kalshi_fee(price, "maker")
    num_t, den_t = joint - price - fee_t, price + fee_t
    num_m, den_m = joint - price - fee_m, price + fee_m
    roi_t = float(num_t.sum() / den_t.sum()) if den_t.sum() > 0 else None
    roi_m = float(num_m.sum() / den_m.sum()) if den_m.sum() > 0 else None
    h_crit_t = solve_h_crit(joint, ask_prod, "taker")
    h_crit_m = solve_h_crit(joint, ask_prod, "maker")

    res = {
        "n": n, "games": int(test.gid.nunique()), "dates": int(test.date.nunique()),
        "obs_joint_hit_rate": safe_float(obs),
        "expected_independent_joint": safe_float(exp_cal),
        "raw_fair_independent_joint": safe_float(float(fair_prod.mean())),
        "lift": safe_float(lift), "lift_raw_fair": safe_float(lift_raw),
        "L12_game_pg": safe_float(L12), "L13_game_scorer": safe_float(L13),
        "L23_pg_scorer": safe_float(L23), "superlinearity_ratio": safe_float(super_ratio),
        "mean_marginal_p1": safe_float(float(p1.mean())),
        "mean_marginal_p2": safe_float(float(p2.mean())),
        "mean_marginal_p3": safe_float(float(p3.mean())),
        "hit_rate_marginal_1": safe_float(float(y1.mean())),
        "hit_rate_marginal_2": safe_float(float(y2.mean())),
        "hit_rate_marginal_3": safe_float(float(y3.mean())),
        "mean_ask_prod": safe_float(float(ask_prod.mean())),
        "mean_combo_price_h_emp": safe_float(float(price.mean())),
        "roi_taker_h_emp": safe_float(roi_t),
        "roi_maker_h_emp": safe_float(roi_m),
        "h_crit_taker": safe_float(h_crit_t),
        "h_crit_maker": safe_float(h_crit_m),
        "tax_multiplier_crit_taker": safe_float(1.0 / h_crit_t) if h_crit_t else None,
        "tax_multiplier_crit_maker": safe_float(1.0 / h_crit_m) if h_crit_m else None,
    }

    # Cluster bootstrap for lift, super, roi_taker, roi_maker
    # Per-row sums needed:
    q = {
        "y123": joint, "p123": p1 * p2 * p3,
        "y12": y1 * y2, "p12": p1 * p2,
        "y13": y1 * y3, "p13": p1 * p3,
        "y23": y2 * y3, "p23": p2 * p3,
        "num_t": num_t, "den_t": den_t, "num_m": num_m, "den_m": den_m,
        "joint": joint, "one": np.ones(n),
    }

    def boot_metrics(codes, k, nulls):
        out = {}
        if k < 2:
            return out
        qnames = list(q.keys())
        S = np.zeros((len(qnames), k), dtype=float)
        for i, qn in enumerate(qnames):
            S[i] = np.bincount(codes, weights=q[qn], minlength=k)
        rng = np.random.default_rng(seed)
        ix = rng.integers(0, k, size=(min(B, 1000), k))
        # chunk to control memory
        vals = {m: [] for m in ["lift", "superlinearity_ratio", "roi_taker", "roi_maker"]}
        step = 200
        for a in range(0, ix.shape[0], step):
            sub = ix[a:a + step]
            # (q, b, k) -> (q, b)
            sums = np.zeros((len(qnames), sub.shape[0]), dtype=float)
            for i in range(len(qnames)):
                sums[i] = S[i][sub].sum(axis=1)
            d = {qn: sums[i] for i, qn in enumerate(qnames)}
            with np.errstate(divide="ignore", invalid="ignore"):
                lift_b = (d["y123"] / d["one"]) / np.where(d["p123"] > 0, d["p123"] / d["one"], np.nan)
                l12 = (d["y12"] / d["one"]) / np.where(d["p12"] > 0, d["p12"] / d["one"], np.nan)
                l13 = (d["y13"] / d["one"]) / np.where(d["p13"] > 0, d["p13"] / d["one"], np.nan)
                l23 = (d["y23"] / d["one"]) / np.where(d["p23"] > 0, d["p23"] / d["one"], np.nan)
                sup_b = lift_b / np.sqrt(l12 * l13 * l23)
                roi_t_b = d["num_t"] / np.where(d["den_t"] > 0, d["den_t"], np.nan)
                roi_m_b = d["num_m"] / np.where(d["den_m"] > 0, d["den_m"], np.nan)
            vals["lift"].append(lift_b)
            vals["superlinearity_ratio"].append(sup_b)
            vals["roi_taker"].append(roi_t_b)
            vals["roi_maker"].append(roi_m_b)
        for m in vals:
            arr = np.concatenate(vals[m])
            arr = arr[np.isfinite(arr)]
            if not len(arr):
                out[m] = ([None, None], None)
                continue
            lo, hi = np.percentile(arr, [2.5, 97.5])
            null = nulls[m]
            p = float((np.count_nonzero(arr <= null) + 1) / (len(arr) + 1))
            out[m] = ([float(lo), float(hi)], p)
        return out

    codes_g, ug = pd.factorize(test.gid)
    codes_d, ud = pd.factorize(test.date)
    nulls = {"lift": 1.0, "superlinearity_ratio": 1.0, "roi_taker": 0.0, "roi_maker": 0.0}

    # run separately with distinct seeds
    for tag, codes, k, s_off in [("gid", codes_g, len(ug), 1), ("date", codes_d, len(ud), 2)]:
        if k < 2:
            for m in nulls:
                res[f"{m}_ci_{tag}"] = [None, None]
                res[f"p_{m}_{tag}"] = None
            continue
        # temporarily patch rng seed by calling a local copy
        rng = np.random.default_rng(seed + s_off)
        qnames = list(q.keys())
        S = np.zeros((len(qnames), k), dtype=float)
        for i, qn in enumerate(qnames):
            S[i] = np.bincount(codes.astype(int), weights=q[qn], minlength=k)
        ix = rng.integers(0, k, size=(B, k))
        vals = {m: [] for m in nulls}
        step = 200
        for a in range(0, ix.shape[0], step):
            sub = ix[a:a + step]
            sums = np.zeros((len(qnames), sub.shape[0]), dtype=float)
            for i in range(len(qnames)):
                sums[i] = S[i][sub].sum(axis=1)
            d = {qn: sums[i] for i, qn in enumerate(qnames)}
            with np.errstate(divide="ignore", invalid="ignore"):
                lift_b = (d["y123"] / d["one"]) / np.where(d["p123"] > 0, d["p123"] / d["one"], np.nan)
                l12 = (d["y12"] / d["one"]) / np.where(d["p12"] > 0, d["p12"] / d["one"], np.nan)
                l13 = (d["y13"] / d["one"]) / np.where(d["p13"] > 0, d["p13"] / d["one"], np.nan)
                l23 = (d["y23"] / d["one"]) / np.where(d["p23"] > 0, d["p23"] / d["one"], np.nan)
                sup_b = lift_b / np.sqrt(l12 * l13 * l23)
                roi_t_b = d["num_t"] / np.where(d["den_t"] > 0, d["den_t"], np.nan)
                roi_m_b = d["num_m"] / np.where(d["den_m"] > 0, d["den_m"], np.nan)
            vals["lift"].append(lift_b)
            vals["superlinearity_ratio"].append(sup_b)
            vals["roi_taker"].append(roi_t_b)
            vals["roi_maker"].append(roi_m_b)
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


# ---------------------------------------------------------------------------
# F3 Dec-2026 prop-pair zero-refit sanity
# ---------------------------------------------------------------------------
def load_f3_pair():
    c = pd.read_parquet(HERE / 'corr_legs.parquet')
    cn = c[c.sport == "nba"].copy()
    cn["date"] = cn.date.astype(str)
    cn = cn[cn.date >= "2026-12-01"].copy()
    cn["side"] = cn.side.str.upper()
    cn = cn[cn.market.isin(["points", "assists"])].copy()
    for col in ["p", "ask", "hit"]:
        cn[col] = pd.to_numeric(cn[col], errors="coerce")
    cn = cn.dropna(subset=["p", "ask", "hit"])
    cn["_even"] = (cn.p - 0.5).abs()
    cn = cn.sort_values(["game", "player_key", "market", "side", "_even", "line"])
    cn = cn.drop_duplicates(["game", "player_key", "market", "side"])

    h = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                        columns=['gid', 'pid', 'season', 'player', 'pts', 'ast'])
    h = h[h.season == "2025-26"].copy()
    pg = h.drop_duplicates(["gid", "pid"])[["player", "pts", "ast"]].copy()
    prior = {}
    for r in pg.itertuples(index=False):
        k = norm_name(r.player)
        if k:
            prior.setdefault(k, {"pts": [], "ast": []})
            prior[k]["pts"].append(float(r.pts)); prior[k]["ast"].append(float(r.ast))
    prior_mean = {k: {"pts": float(np.mean(v["pts"])), "ast": float(np.mean(v["ast"]))}
                  for k, v in prior.items() if len(v["pts"])}
    cn["nk"] = cn.player.apply(norm_name)
    cn["prior_pts"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("pts"))
    cn["prior_ast"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("ast"))
    cn["team"] = cn.team.astype(str)
    matched = cn.dropna(subset=["prior_pts", "prior_ast"]).copy()
    lk = {}
    for r in matched.itertuples(index=False):
        lk[(r.game, r.team, r.nk, r.market, r.side.lower())] = {
            "fair": float(r.p), "ask": float(r.ask), "hit": int(r.hit)}
    rows = []
    for (game, team), g in matched.groupby(["game", "team"], sort=False):
        g = g.drop_duplicates("nk")
        g_ast = g.sort_values(["prior_ast", "nk"], ascending=[False, True])
        play = g_ast.iloc[0]
        g_pts = g[g.nk != play.nk].sort_values(["prior_pts", "nk"], ascending=[False, True])
        if len(g_pts) == 0:
            continue
        scorer = g_pts.iloc[0]
        for side in ["no", "yes"]:
            l1 = lk.get((game, team, play.nk, "assists", side))
            l2 = lk.get((game, team, scorer.nk, "points", side))
            if l1 is None or l2 is None:
                continue
            rows.append({
                "gid": game, "date": g.date.iloc[0], "team": team,
                "y1": l1["hit"], "y2": l2["hit"],
                "fair1": l1["fair"], "fair2": l2["fair"],
                "ask1": l1["ask"], "ask2": l2["ask"], "side": side})
    df = pd.DataFrame(rows)
    chk = {"nba_rows": int(len(cn)), "games": int(cn.game.nunique()),
           "dates": int(cn.date.nunique()),
           "players_matched_prior_share": safe_float(cn.nk.isin(prior_mean).mean())}
    return df, chk


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def build_cell_frame(df, fam, fold_cal, train_games, test_seasons):
    """Apply per-fold calibration and return bundle rows with y1..y3,p1..p3."""
    d = df.copy()
    a, b = fold_cal["platt_a"], fold_cal["platt_b"]
    if fam == "collapse_no":
        d["y1"] = d.under_hit
        d["p1"] = apply_logistic_1d(d["T"], fold_cal["total_logit"])
        d["fair1"] = d.p1
        d["ask1"] = ASK_A
        d["y2"] = d.pm_hit_no
        d["p2"] = platt_apply(d.pm_fair_no, a, b)
        d["fair2"] = d.pm_fair_no
        d["ask2"] = d.pm_ask_no
        d["y3"] = d.sc_hit_no
        d["p3"] = platt_apply(d.sc_fair_no, a, b)
        d["fair3"] = d.sc_fair_no
        d["ask3"] = d.sc_ask_no
    elif fam == "shootout_yes":
        d["y1"] = d.over_hit
        d["p1"] = 1.0 - apply_logistic_1d(d["T"], fold_cal["total_logit"])
        d["fair1"] = d.p1
        d["ask1"] = ASK_A
        d["y2"] = d.pm_hit_yes
        d["p2"] = platt_apply(d.pm_fair_yes, a, b)
        d["fair2"] = d.pm_fair_yes
        d["ask2"] = d.pm_ask_yes
        d["y3"] = d.sc_hit_yes
        d["p3"] = platt_apply(d.sc_fair_yes, a, b)
        d["fair3"] = d.sc_fair_yes
        d["ask3"] = d.sc_ask_yes
    else:  # blowout_dog_collapse
        d = d[d.is_dog & d.dog_ats_loss.notna()].copy()
        d["y1"] = d.dog_ats_loss.astype(int)
        d["p1"] = apply_logistic_1d(d["abs_spread"], fold_cal["dog_logit"])
        d["fair1"] = d.p1
        d["ask1"] = ASK_A
        d["y2"] = d.pm_hit_no
        d["p2"] = platt_apply(d.pm_fair_no, a, b)
        d["fair2"] = d.pm_fair_no
        d["ask2"] = d.pm_ask_no
        d["y3"] = d.sc_hit_no
        d["p3"] = platt_apply(d.sc_fair_no, a, b)
        d["fair3"] = d.sc_fair_no
        d["ask3"] = d.sc_ask_no
    d = d[d.season == test_seasons].copy() if test_seasons else d
    d["fair_prod"] = d.fair1 * d.fair2 * d.fair3
    d["ask_prod"] = d.ask1 * d.ask2 * d.ask3
    return d


def stratum_mask(d, stratum, q33, q67):
    if stratum == "all":
        return np.ones(len(d), dtype=bool)
    if stratum == "tercile_low":
        return (d["T"] <= q33).to_numpy()
    if stratum == "tercile_mid":
        return ((d["T"] > q33) & (d["T"] < q67)).to_numpy()
    if stratum == "tercile_high":
        return (d["T"] >= q67).to_numpy()
    if stratum == "moderate":
        return ((d["abs_spread"] > 3.5) & (d["abs_spread"] < 10.0)).to_numpy()
    if stratum == "blowout":
        return (d["abs_spread"] >= 10.0).to_numpy()
    return np.zeros(len(d), dtype=bool)


def main():
    h_emp, rfq_summary = load_rfq()
    log(f"RFQ h_emp(small<=10)={h_emp:.4f} tax_mult={1/h_emp:.4f}")
    legs, pg, data_chk = load_historical()
    log(f"Historical legs={len(legs)} player_games={len(pg)} seasons={data_chk['rows_by_season']}")
    rt = build_role_table(pg)
    log(f"Role table rows={len(rt)} games={rt.gid.nunique() if len(rt) else 0}")
    lk = leg_lookup(legs)
    games = load_games()
    log(f"Games rows={len(games)} seasons={games.groupby('season').size().to_dict()}")
    bundles = build_bundle_rows(rt, lk, games)
    log(f"Bundle base rows={len(bundles)} games={bundles.gid.nunique() if len(bundles) else 0} "
        f"seasons={bundles.groupby('season').size().to_dict() if len(bundles) else {}}")
    data_chk["bundle_rows_by_season"] = {str(k): int(v) for k, v in bundles.groupby("season").size().items()}
    data_chk["bundle_games"] = int(bundles.gid.nunique()) if len(bundles) else 0
    data_chk["dog_rows"] = int(bundles.is_dog.sum())

    # Per-fold causal calibration + terciles
    sides = pd.DataFrame({
        "season": np.concatenate([legs.season.values, legs.season.values]),
        "fair": np.concatenate([legs.nv_over.values, 1.0 - legs.nv_over.values]),
        "y": np.concatenate([legs.over.values, 1 - legs.over.values]),
    })
    cal = {}
    for fold in FOLDS:
        fname = fold["fold"]
        tr = sides[sides.season.isin(fold["train"])]
        a, b = platt_fit(tr.fair.values, tr.y.values)
        gtr = games[games.season.isin(fold["train"])].copy()
        total_logit = fit_logistic_1d(gtr["T"].values, gtr["under_hit"].values, center=228.5)
        # underdog ATS loss logistic on abs_spread
        dog_rows = []
        for r in gtr.itertuples(index=False):
            if r.hs > 0:
                dog_rows.append((float(r.abs_spread), int(r.home_ats_win == 0)))
            elif r.hs < 0:
                dog_rows.append((float(r.abs_spread), int(r.away_ats_win == 0)))
        dd = pd.DataFrame(dog_rows, columns=["s", "y"])
        dog_logit = fit_logistic_1d(dd["s"].values, dd["y"].values, center=6.0)
        q33, q67 = np.quantile(gtr["T"].values, [1 / 3, 2 / 3])
        tr_g = set(bundles[bundles.season.isin(fold["train"])].gid.astype(str))
        te_g = set(bundles[bundles.season == fold["test"]].gid.astype(str))
        cal[fname] = {
            "platt_a": a, "platt_b": b, "total_logit": total_logit,
            "dog_logit": dog_logit, "q33_total": float(q33), "q67_total": float(q67),
            "n_train_sides": int(len(tr)),
            "train_hit_rate": safe_float(tr.y.mean()),
            "train_mean_fair": safe_float(tr.fair.mean()),
            "gid_overlap_train_test": int(len(tr_g & te_g)),
            "n_train_gid": int(len(tr_g)), "n_test_gid": int(len(te_g)),
        }
        assert cal[fname]["gid_overlap_train_test"] == 0, f"gid leakage in {fname}"
    data_chk["calibration"] = cal

    cell_results = {}
    all_tests = []
    for fi, fam in enumerate(FAMILIES):
        for fj, fold in enumerate(FOLDS):
            fname = fold["fold"]
            d = build_cell_frame(bundles, fam, cal[fname], None, fold["test"])
            q33, q67 = cal[fname]["q33_total"], cal[fname]["q67_total"]
            for stratum in STRATA:
                mask = stratum_mask(d, stratum, q33, q67)
                test = d[mask].copy()
                cell_key = f"{fam}|{stratum}"
                cell_results.setdefault(cell_key, {"family": fam, "stratum": stratum, "folds": {}})
                if len(test) < MIN_N:
                    cell_results[cell_key]["folds"][fname] = {
                        "n": int(len(test)), "evaluated": False, "skip_reason": f"n<{MIN_N}"}
                    continue
                res = eval_cell(test, h_emp,
                                SEED + fi * 1000 + fj * 100 + STRATA.index(stratum) * 7)
                cell_results[cell_key]["folds"][fname] = res
                for metric, null in [("lift", 1.0), ("superlinearity_ratio", 1.0),
                                     ("roi_taker", 0.0), ("roi_maker", 0.0)]:
                    for cl in ["gid", "date"]:
                        p = res.get(f"p_{metric}_{cl}")
                        if p is not None:
                            all_tests.append({
                                "test_id": f"{cell_key}|{fname}|{metric}|{cl}",
                                "family": fam, "stratum": stratum, "fold": fname,
                                "metric": metric, "cluster": cl,
                                "estimate": res.get(metric if metric != "roi_taker" else "roi_taker_h_emp")
                                if metric not in ("roi_taker", "roi_maker") else res.get(
                                    "roi_taker_h_emp" if metric == "roi_taker" else "roi_maker_h_emp"),
                                "p": p, "null": null})
                log(f"{fam}/{stratum} {fname}: n={res['n']} L3={res['lift']:.4f} "
                    f"super={res['superlinearity_ratio']} roi_t={res['roi_taker_h_emp']:.4f}")

    bp, hp = bh_holm(all_tests)
    for t, b, h in zip(all_tests, bp, hp):
        t["q_bh"] = safe_float(b)
        t["p_holm"] = safe_float(h)
    min_bh = min([t["q_bh"] for t in all_tests if t["q_bh"] is not None], default=None)
    min_holm = min([t["p_holm"] for t in all_tests if t["p_holm"] is not None], default=None)
    n_bh = int(sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["p_holm"] is not None and t["p_holm"] <= 0.05))

    # Gate evaluation per family x stratum
    gates = {}
    edge = False
    passing = []
    for cell_key, cr in cell_results.items():
        ok = True
        reasons = []
        for fname in ["F1", "F2"]:
            r = cr["folds"].get(fname, {})
            if not r.get("evaluated"):
                ok = False; reasons.append(f"{fname}:not_evaluated"); continue
            roi_ok = r.get("roi_taker_h_emp") is not None and r["roi_taker_h_emp"] > 0
            ci_g = r.get("roi_taker_ci_gid") or [None, None]
            ci_d = r.get("roi_taker_ci_date") or [None, None]
            ci_ok = (ci_g[0] is not None and ci_g[0] > 0 and
                     ci_d[0] is not None and ci_d[0] > 0)
            q_ok = True
            for t in all_tests:
                if (t["family"] == cr["family"] and t["stratum"] == cr["stratum"]
                        and t["fold"] == fname and t["metric"] == "roi_taker"):
                    if t["q_bh"] is None or t["q_bh"] > 0.05:
                        q_ok = False
            if not roi_ok: reasons.append(f"{fname}:roi<=0")
            if not ci_ok: reasons.append(f"{fname}:ci_not>0")
            if not q_ok: reasons.append(f"{fname}:bh>0.05")
            ok = ok and roi_ok and ci_ok and q_ok
        gates[cell_key] = {"pass": bool(ok), "reasons": reasons}
        if ok:
            edge = True
            passing.append(cell_key)

    # F3 prop-pair sanity (zero-refit, secondary; no NBA game-total leg exists in F3)
    f3_res = {}
    try:
        f3df, f3_chk = load_f3_pair()
        a2, b2 = cal["F2"]["platt_a"], cal["F2"]["platt_b"]
        for side in ["no", "yes"]:
            sub = f3df[(f3df.side == side) & (f3df.y1.notna())].copy() if len(f3df) else pd.DataFrame()
            if len(sub) < MIN_N:
                f3_res[side] = {"n": int(len(sub)), "evaluated": False, "skip_reason": f"n<{MIN_N}"}
                continue
            y1 = sub.y1.to_numpy(float); y2 = sub.y2.to_numpy(float)
            p1 = platt_apply(sub.fair1.to_numpy(float), a2, b2)
            p2 = platt_apply(sub.fair2.to_numpy(float), a2, b2)
            joint = y1 * y2
            exp = p1 * p2
            ask_prod = sub.ask1.to_numpy(float) * sub.ask2.to_numpy(float)
            price = np.clip(ask_prod / h_emp, 0.01, 0.99)
            fee = kalshi_fee(price, "taker")
            roi = float(np.sum(joint - price - fee) / np.sum(price + fee))
            f3_res[side] = {
                "n": int(len(sub)), "games": int(sub.gid.nunique()),
                "lift": safe_float(float(joint.mean() / exp.mean()) if exp.mean() > 0 else None),
                "roi_taker_h_emp": safe_float(roi),
                "note": "prop-pair sanity only; no NBA game-total leg in Dec-2026 corr_legs",
            }
    except Exception as e:
        f3_chk = {"error": str(e)}
    log(f"Multiplicity: {len(all_tests)} tests min_bh={min_bh} bh<=0.05={n_bh} holm<=0.05={n_holm}")

    result = {
        "study": "FBQ-301",
        "title": "3-Leg Offensive-Collapse Game-Script Bundles (Total UNDER + PG AST NO + Scorer PTS NO)",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B, "read_only": True,
        "data": {
            "sources": ["fs_nba_base.parquet", "fbq189_games_clean.csv",
                        "corr_legs.parquet", "rfq_fills.csv"],
            "historical": data_chk,
            "f3": f3_chk,
            "excluded_dates": ["11-28", "11-29"],
            "folds": {f["fold"]: {"train": f["train"], "test": f["test"]} for f in FOLDS},
            "spread_regimes": {
                "blowout": "|spread_proxy_home| >= 10",
                "moderate": "3.5 < |spread_proxy_home| < 10",
                "source": "FBQ-270 thresholds; spread = fbq189 hs (home spread)",
            },
            "total_terciles": "train-season T q33/q67 per fold, applied to test",
            "bundle_definitions": {
                "collapse_no": "Game Total UNDER + Playmaker AST NO + Lead Scorer PTS NO",
                "shootout_yes": "Game Total OVER + Playmaker AST YES + Lead Scorer PTS YES",
                "blowout_dog_collapse": "Underdog ATS Loss + Underdog PG AST NO + Underdog Scorer PTS NO",
            },
            "game_leg_pricing": {
                "ask_proxy": ASK_A, "note": "NBA game total and ATS have no local historical ask; "
                "-110/-110 proxy consistent with FBQ-276; fair from train-fold logistic on T / abs_spread",
            },
            "push_handling": "total and ATS pushes removed (0 total pushes, ats z==0 removed)",
        },
        "rfq_haircut": rfq_summary,
        "fee_formulas": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
            "price_rule": "combo_price = clip(ask_prod / h, 0.01, 0.99)",
        },
        "cells": cell_results,
        "f3_dec2026_secondary": f3_res,
        "multiplicity": {
            "n_tests": len(all_tests), "min_bh_q": min_bh, "min_holm_p": min_holm,
            "n_bh_le_0.05": n_bh, "n_holm_le_0.05": n_holm,
        },
        "gates": gates,
        "passing_cells": passing,
        "EDGE": bool(edge),
        "verdict": "EDGE" if edge else "NO EDGE",
        "all_tests": all_tests,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2)

    # Markdown report
    L = []
    L.append("# FBQ-301: 3-Leg Offensive-Collapse Game-Script Bundles")
    L.append("")
    L.append(f"- Generated: {result['generated_at']} | seed={SEED} | B={B}")
    L.append("- Read-only sources: `fs_nba_base.parquet`, `fbq189_games_clean.csv`, "
             "`corr_legs.parquet`, `rfq_fills.csv`. No SQLite opened.")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
             "test 2025-26; F3 Dec-2026 prop-pair zero-refit sanity only. Nov 28-29 excluded.")
    L.append(f"- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = {h_emp:.4f} "
             f"(tax {1/h_emp:.4f}x); combo price = ask_prod / h.")
    L.append("- Roles from lagged t<game_date rolling stats (W=10, min=3 apps): "
             "playmaker=max lag AST, scorer=max lag PTS (distinct).")
    L.append("- Game-total/ATS legs: -110/-110 ask proxy; fair = train-fold logistic on "
             "total line T / underdog spread; pushes removed.")
    L.append("- Stratification: total terciles (train q33/q67) and spread regimes "
             "(moderate 3.5<|spread|<10, blowout |spread|>=10 per FBQ-270).")
    L.append("")
    L.append("## Primary F1/F2 results")
    L.append("")
    L.append("| Family | Stratum | Fold | n | games | obs q | exp L3 | L3 | super ratio | "
             "taker ROI | taker CI gid / date | maker ROI | h_crit taker |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for fam in FAMILIES:
        for stratum in STRATA:
            key = f"{fam}|{stratum}"
            for fname in ["F1", "F2"]:
                r = cell_results.get(key, {}).get("folds", {}).get(fname, {})
                if not r.get("evaluated"):
                    L.append(f"| {fam} | {stratum} | {fname} | {r.get('n', 0)} | - | - | - | - | - | - | - | - | - |")
                    continue
                L.append(
                    f"| {fam} | {stratum} | {fname} | {r['n']} | {r['games']} | "
                    f"{r['obs_joint_hit_rate']:.4f} | {r['expected_independent_joint']:.4f} | "
                    f"{r['lift']:.4f} | {r['superlinearity_ratio']:.4f} | "
                    f"{r['roi_taker_h_emp']:.4f} | "
                    f"[{r['roi_taker_ci_gid'][0]:.3f},{r['roi_taker_ci_gid'][1]:.3f}] / "
                    f"[{r['roi_taker_ci_date'][0]:.3f},{r['roi_taker_ci_date'][1]:.3f}] | "
                    f"{r['roi_maker_h_emp']:.4f} | {r['h_crit_taker']:.4f} |")
    L.append("")
    L.append("## F3 Dec-2026 real-ask sanity (zero-refit, secondary)")
    L.append("")
    L.append("- No NBA game-total leg exists in `corr_legs.parquet` Dec-2026 (NBA props only), "
             "so the 3-leg bundle cannot be scored in F3. Prop-pair `PG AST x Scorer PTS` sanity:")
    for side, r in f3_res.items():
        if r.get("evaluated") is False:
            L.append(f"- side={side}: n={r.get('n', 0)} ({r.get('skip_reason')})")
        elif "lift" in r:
            L.append(f"- side={side}: n={r['n']}, games={r['games']}, "
                     f"lift={r['lift']:.4f}, taker ROI={r['roi_taker_h_emp']:.4f}")
        else:
            L.append(f"- side={side}: {r}")
    L.append("")
    L.append("## Multiplicity and gate")
    L.append("")
    L.append(f"- Tests: {len(all_tests)}; BH q<=0.05: {n_bh}; Holm p<=0.05: {n_holm}; "
             f"min BH q={min_bh:.4f}; min Holm p={min_holm:.4f}.")
    L.append(f"- Passing cells (EDGE gate): {passing if passing else 'none'}.")
    L.append(f"- Verdict: **{result['verdict']}** (EDGE={edge}).")
    L.append("")
    L.append("## Notes")
    L.append("- EDGE gate: positive post-fee taker ROI in both F1 and F2, both gid- and "
             "date-clustered 95% CI > 0, and BH q<=0.05 on the full test family.")
    L.append("- Super-linearity ratio: L3 / sqrt(L12*L13*L23); >1 indicates positive 3-way interaction.")
    L.append("- No prediction dumps were written; only this JSON/MD report and script.")
    L.append("- No SQLite opened, no live endpoints, no bets, no credentials, no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")

    # Append 5-line summary to MASTER_FINDINGS.md once
    marker = "FBQ-301"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        best = None
        for key, cr in cell_results.items():
            for fname in ["F1", "F2"]:
                r = cr["folds"].get(fname, {})
                if r.get("evaluated") and r.get("lift") is not None:
                    if best is None or r["lift"] > best[1]:
                        best = (f"{key}/{fname}", r["lift"], r["roi_taker_h_emp"],
                                r["superlinearity_ratio"])
        summary = []
        summary.append(f"\n## {marker} — 3-leg offensive-collapse game-script bundles (2026-12-23)")
        summary.append("1. **OOS metric:** 3 bundles (Total UNDER+PG AST NO+Scorer PTS NO; "
                       "Total OVER+PG AST YES+Scorer PTS YES; underdog ATS loss+PG AST NO+Scorer PTS NO) "
                       "x total tercile and spread regime; F1/F2 zero gid overlap, Nov 28-29 excluded; "
                       f"observed RFQ haircut h={h_emp:.4f} (tax {1/h_emp:.4f}x), exact taker/maker fees.")
        summary.append(f"2. **Lift/ROI:** highest L3 cell {best[0] if best else 'n/a'} "
                       f"L3={best[1]:.4f} super={best[3]:.4f} ROI_taker={best[2]:.4f}; "
                       f"passing cells={passing if passing else 'none'}.")
        summary.append(f"3. **Multiplicity:** {len(all_tests)} tests (date+gid clusters each), "
                       f"BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, min BH q={min_bh:.4f}, "
                       f"min Holm p={min_holm:.4f}.")
        summary.append(f"4. **Verdict:** **{result['verdict']}** (EDGE={edge}); F3 Dec-2026 "
                       f"secondary only (no NBA game-total leg in corr_legs).")
        summary.append(f"5. **Artifacts:** `fbq301_offensive_collapse_3leg_total_under_pg_ast_no_scorer_pts_no.py`, "
                       f"`.json`, `.md`; no SQLite opened, no prediction dumps retained, "
                       f"no bets/APIs/secrets, no pushes.")
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    log("Wrote JSON/MD and appended MASTER_FINDINGS summary.")


if __name__ == "__main__":
    main()
