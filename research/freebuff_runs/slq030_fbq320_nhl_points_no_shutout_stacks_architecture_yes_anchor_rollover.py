#!/usr/bin/env python3
"""SLQ-030: FBQ-320 NHL same-team Points-NO stacks -- ticket architecture,
YES-anchor no_share dilution under H29 cuts, and East/West sequential rollover.

Research only. All inputs are read-only. Outputs stay in research/freebuff_runs/.
No SQLite is opened, no bets/APIs/secrets/live processes are touched, no git push.
"""
from __future__ import annotations

import itertools
import json
import math
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
STUDY = "SLQ-030"
PREFIX = "slq030_fbq320_nhl_points_no_shutout_stacks_architecture_yes_anchor_rollover"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
DATASET = HERE / "fs_nhl_dataset.parquet"
RFQ_CSV = HERE / "rfq_fills.csv"
NHL_GAMES = PROJ / "research" / "nhl_factors" / "games_analysis.pkl"
H29_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
OUT_JSON = HERE / f"{PREFIX}.json"
REPORT = HERE / f"{PREFIX}.md"

SEED = 30302026
B = 1000
N_PATHS = 5000
TAKER = 0.07
MAKER = 0.0175
NOV_EXCL = ["2026-11-28", "2026-11-29"]
MIN_N_GATE = 50
MIN_DAYS_GATE = 14

# H29 reduced power-law surface from SLQ-028 (H_M1) + full-model no_share coefficient.
H29_M1_A = -1.0503803419522302
H29_M1_B = 0.31395021566147685
H29_NO_SHARE_B = 0.8832253832585338

H_GRID = [0.75, 0.85, 0.90, 0.966]
ALPHA_GRID = [0.0, 0.25, 0.50, 0.75, 1.0]
MODELS = ["H0.75", "H0.85", "H0.90", "H0.966", "H29_cut_M", "H29_cut_M_no_share"]
CONFIGS = [(m, a) for m in MODELS for a in ALPHA_GRID]
CONFIG_KEYS = [f"{m}_a{a:.2f}" for m, a in CONFIGS]
PRIMARY_KEY = "H29_cut_M_no_share_a0.00"

FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25", "primary": True},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26", "primary": True},
    {"fold": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27", "primary": False},
]
REGIMES = [
    ("all", "All games"),
    ("road_underdog", "Away team and home close_p_ml > 0.5"),
    ("low_total", "close_tot <= 6.0"),
    ("low_total_tight", "close_tot <= 5.5"),
]
ANCHORS = [
    ("K2_OppML_YES", 2, "opp_ml"),
    ("K2_Under_YES", 2, "under"),
    ("K3_OppML_YES", 3, "opp_ml"),
]

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe_float(o)
    if isinstance(o, float):
        return safe_float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def kalshi_fee(p, rate):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def h29_cut(M, no_share=None):
    """H29 maker-cut multiplier on quoted probability: cut >= 1."""
    M = np.maximum(np.asarray(M, dtype=float), 1.01)
    raw = H29_M1_A + H29_M1_B * np.log(M)
    if no_share is not None:
        raw = raw + H29_NO_SHARE_B * float(no_share)
    return np.maximum(1.0, np.exp(raw))


def bh_holm(tests):
    p = np.array([t["p"] if t.get("p") is not None else np.nan for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return 0, 0, 0, None, None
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
    for i, t in enumerate(tests):
        if np.isfinite(bh[i]):
            t["bh_q"] = float(bh[i])
            t["holm_p"] = float(holm[i])
    return (m, int(np.sum(bh <= 0.05)), int(np.sum(holm <= 0.05)),
            float(np.nanmin(bh)) if m else None, float(np.nanmin(holm)) if m else None)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def load_team_points():
    need = ["gid", "pid", "stat", "line", "date", "season", "y", "market_p",
            "over_decimal", "under_decimal", "toi_prior", "pp_share_prior",
            "pp_unit_prior", "home", "close_p_ml", "close_tot"]
    c = pd.read_parquet(CONTRACTS, columns=need)
    c = c[c["stat"].astype(str).str.lower().str.strip() == "points"].copy()
    c = c[c["line"].isin([0.5, 1.5])].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(str)
    c["gid"] = c["gid"].astype(str)
    c["pid"] = c["pid"].astype(str)
    c = c[~c.date.isin(NOV_EXCL)].copy()
    for col in ["line", "y", "market_p", "over_decimal", "under_decimal", "toi_prior",
                "pp_share_prior", "pp_unit_prior", "home", "close_p_ml", "close_tot"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c.dropna(subset=["gid", "pid", "date", "season", "y", "market_p", "under_decimal",
                         "toi_prior", "home", "close_p_ml", "close_tot"])
    c["y_yes"] = c.y.clip(0, 1).astype(int)
    c["y_no"] = 1 - c.y_yes
    c["market_p"] = c.market_p.clip(0.01, 0.99)
    c["m_no"] = (1.0 - c.market_p).clip(0.01, 0.99)
    c["ask_no"] = (1.0 / c.under_decimal.where(c.under_decimal > 1.0)).clip(0.01, 0.99)

    # Roster, team goals, and start timestamps from the verified skater dataset.
    d = pd.read_parquet(DATASET, columns=["gid", "pid", "team", "opp", "y_goals", "start_dt"])
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    roster = d.rename(columns={"team": "team_ds", "opp": "opp_ds"}).drop_duplicates(["gid", "pid"])
    c = c.merge(roster[["gid", "pid", "team_ds", "opp_ds"]], on=["gid", "pid"], how="left",
                validate="many_to_one")
    c = c.dropna(subset=["team_ds"]).rename(columns={"team_ds": "team", "opp_ds": "opp"})

    tg = (d.groupby(["gid", "team"], sort=False)
          .agg(team_goals=("y_goals", "sum"), start_dt=("start_dt", "first"))
          .reset_index())
    c = c.merge(tg, on=["gid", "team"], how="left", validate="many_to_one")
    c["team_goals"] = c.team_goals.fillna(-1)
    c["team_shutout"] = (c.team_goals == 0).astype(int)
    c["start_dt"] = pd.to_datetime(c.start_dt, utc=True, errors="coerce")
    et = c.start_dt.dt.tz_convert("America/New_York")
    c["hour_et"] = et.dt.hour
    c["east_west"] = np.where(c.hour_et <= 19, "east", np.where(c.hour_et >= 22, "west", "mid"))

    # Game anchors from the local derived games_analysis.pkl (actual closing ML/total odds).
    gcols = ["gid", "close_p_ml", "close_d_ml_h", "close_d_ml_a", "close_p_over",
             "close_d_under", "y_ml", "total", "ot"]
    g = pd.read_pickle(NHL_GAMES)[gcols].copy()
    g["gid"] = g["gid"].astype(str)
    g = g.drop_duplicates("gid")
    c = c.merge(g, on="gid", how="left", suffixes=("", "_g"), validate="many_to_one")
    c["opp_home"] = (c.home == 0).astype(int)
    # close_p_ml is devigged home win probability.
    c["opp_ml_fair"] = np.where(c.opp_home == 1, c.close_p_ml_g, 1.0 - c.close_p_ml_g)
    c["opp_ml_ask"] = np.where(c.opp_home == 1, 1.0 / c.close_d_ml_h, 1.0 / c.close_d_ml_a)
    c["opp_ml_hit"] = np.where(c.opp_home == 1, c.y_ml, 1.0 - c.y_ml)
    c["under_fair"] = 1.0 - c.close_p_over
    c["under_ask"] = 1.0 / c.close_d_under
    c["under_hit"] = (c.total < c.close_tot).astype(float)
    for col in ["opp_ml_fair", "opp_ml_ask", "opp_ml_hit", "under_fair", "under_ask", "under_hit"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
        c.loc[~np.isfinite(c[col]), col] = np.nan

    c["reg_all"] = True
    c["reg_road_underdog"] = (c.home == 0) & (c.close_p_ml > 0.5)
    c["reg_low_total"] = c.close_tot <= 6.0
    c["reg_low_total_tight"] = c.close_tot <= 5.5

    c = c.sort_values(["line", "gid", "team", "toi_prior", "pid"],
                      ascending=[True, True, True, False, True], kind="mergesort")
    c["usage_rank"] = c.groupby(["line", "gid", "team"], sort=False).cumcount() + 1
    return c, g


def build_stacks(c, line, k):
    """FBQ-320-compatible stack grid.
    K=2 and K=3 use all combinations of the top-3 prior-TOI players (FBQ-320 rule).
    K=4 uses the top-4 prior-TOI players (one combination)."""
    need = 3 if k in (2, 3) else 4
    s = c[(c.line == line) & (c.usage_rank <= need)].copy()
    rows = []
    letters = "abcd"[:k]
    for (gid, team), g in s.groupby(["gid", "team"], sort=False):
        if len(g) < need:
            continue
        g = g.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
        for comb in itertools.combinations(range(need), k):
            r = g.iloc[list(comb)]
            rec = {
                "gid": gid, "date": r.date.iloc[0], "season": r.season.iloc[0],
                "line": float(line), "k": int(k), "team": team, "opp": r.opp.iloc[0],
                "home": int(r.home.iloc[0]), "opp_home": int(r.opp_home.iloc[0]),
                "close_p_ml": float(r.close_p_ml.iloc[0]), "close_tot": float(r.close_tot.iloc[0]),
                "team_goals": float(r.team_goals.iloc[0]), "team_shutout": int(r.team_shutout.iloc[0]),
                "start_dt": r.start_dt.iloc[0], "hour_et": float(r.hour_et.iloc[0]),
                "east_west": str(r.east_west.iloc[0]),
                "reg_all": True,
                "reg_road_underdog": bool(r.reg_road_underdog.iloc[0]),
                "reg_low_total": bool(r.reg_low_total.iloc[0]),
                "reg_low_total_tight": bool(r.reg_low_total_tight.iloc[0]),
                "no_share": 1.0, "n_legs": int(k),
                "opp_ml_fair": float(r.opp_ml_fair.iloc[0]) if np.isfinite(r.opp_ml_fair.iloc[0]) else np.nan,
                "opp_ml_ask": float(r.opp_ml_ask.iloc[0]) if np.isfinite(r.opp_ml_ask.iloc[0]) else np.nan,
                "opp_ml_hit": float(r.opp_ml_hit.iloc[0]) if np.isfinite(r.opp_ml_hit.iloc[0]) else np.nan,
                "under_fair": float(r.under_fair.iloc[0]) if np.isfinite(r.under_fair.iloc[0]) else np.nan,
                "under_ask": float(r.under_ask.iloc[0]) if np.isfinite(r.under_ask.iloc[0]) else np.nan,
                "under_hit": float(r.under_hit.iloc[0]) if np.isfinite(r.under_hit.iloc[0]) else np.nan,
            }
            y_j = 1.0
            p_f = 1.0
            p_a = 1.0
            for j, letter in enumerate(letters):
                rec[f"y_{letter}"] = int(r.y_no.iloc[j])
                rec[f"m_{letter}"] = float(r.m_no.iloc[j])
                rec[f"ask_{letter}"] = float(r.ask_no.iloc[j])
                rec[f"pid_{letter}"] = str(r.pid.iloc[j])
                y_j *= int(r.y_no.iloc[j])
                p_f *= float(r.m_no.iloc[j])
                p_a *= float(r.ask_no.iloc[j])
            rec["y_joint"] = float(y_j)
            rec["prod_fair"] = float(p_f)
            rec["prod_ask"] = float(p_a)
            rec["m_cols"] = letters
            rows.append(rec)
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def add_anchor(sdf, anchor_type):
    if len(sdf) == 0:
        return pd.DataFrame()
    x = sdf.copy()
    suffix = "ml" if anchor_type == "opp_ml" else "under"
    fair = x[f"{anchor_type}_fair"].to_numpy(float)
    ask = x[f"{anchor_type}_ask"].to_numpy(float)
    hit = x[f"{anchor_type}_hit"].to_numpy(float)
    ok = np.isfinite(fair) & np.isfinite(ask) & np.isfinite(hit) & (ask > 0) & (fair > 0)
    x = x.loc[ok].copy()
    if len(x) == 0:
        return x
    x["stack_only_y"] = x["y_joint"].to_numpy(float)
    x["y_z"] = hit[ok].astype(float)
    x["m_z"] = np.clip(fair[ok], 0.01, 0.99)
    x["ask_z"] = np.clip(ask[ok], 0.01, 0.99)
    k = int(x.k.iloc[0])
    x["y_joint"] = x["y_joint"].to_numpy(float) * x["y_z"].to_numpy(float)
    x["prod_fair"] = x["prod_fair"].to_numpy(float) * x["m_z"].to_numpy(float)
    x["prod_ask"] = x["prod_ask"].to_numpy(float) * x["ask_z"].to_numpy(float)
    x["no_share"] = float(k) / float(k + 1)
    x["n_legs"] = int(k + 1)
    x["m_cols"] = [list(m) + ["z"] for m in x["m_cols"].tolist()]
    x["anchor_type"] = anchor_type
    return x.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Pricing / evaluation
# ---------------------------------------------------------------------------
def price_for(model, alpha, p_ask, L_train, no_share):
    base = np.clip(p_ask * (L_train ** alpha), 0.01, 0.99)
    if model.startswith("H") and model not in ("H29_cut_M", "H29_cut_M_no_share"):
        H = float(model[1:])
        return np.clip(base / H, 0.01, 0.99)
    M = 1.0 / base
    if model == "H29_cut_M":
        cut = h29_cut(M, None)
    elif model == "H29_cut_M_no_share":
        cut = h29_cut(M, no_share)
    else:
        raise ValueError(model)
    return np.clip(base * cut, 0.01, 0.99)


def solve_root(fn, lo, hi, increasing=True, n_iter=70):
    flo, fhi = fn(lo), fn(hi)
    if not np.isfinite(flo) or not np.isfinite(fhi):
        return None
    if increasing:
        if flo >= 0:
            return lo
        if fhi <= 0:
            return hi
    else:
        if flo <= 0:
            return lo
        if fhi >= 0:
            return hi
    for _ in range(n_iter):
        mid = 0.5 * (lo + hi)
        fm = fn(mid)
        if (fm > 0 and increasing) or (fm < 0 and not increasing):
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def hcrit_exact(y, p_ask, rate, alpha=0.0, L=1.0):
    ysum = float(np.sum(y))
    if ysum <= 0:
        return None

    def f(H):
        price = np.clip(p_ask * (L ** alpha) / H, 0.01, 0.99)
        cost = price + kalshi_fee(price, rate)
        return float(cost.sum() - ysum)

    # f is decreasing in H.
    return solve_root(f, 0.05, 10.0, increasing=False)


def alpha_crit_exact(y, p_ask, L, no_share, rate, model="nocut", hi=1.5):
    ysum = float(np.sum(y))
    if ysum <= 0 or L <= 1.0:
        return 0.0

    def f(a):
        if model == "nocut":
            price = np.clip(p_ask * (L ** a), 0.01, 0.99)
        else:
            price = price_for("H29_cut_M_no_share", a, p_ask, L, no_share)
        cost = price + kalshi_fee(price, rate)
        return float(cost.sum() - ysum)

    # f(0) <= 0 means positive ROI at alpha=0; crossing to f>0 as alpha rises.
    f0 = f(0.0)
    if f0 >= 0:
        return 0.0
    fhi = f(hi)
    if fhi <= 0:
        return hi
    lo, high = 0.0, hi
    for _ in range(70):
        mid = 0.5 * (lo + high)
        if f(mid) > 0:
            high = mid
        else:
            lo = mid
    return 0.5 * (lo + high)


def cluster_index(vals):
    uniq, inv = np.unique(np.asarray(vals), return_inverse=True)
    return uniq, inv, len(uniq)


def boot_roi_lift(y, mcols, cost_t, cost_m, inv, k, B, seed):
    rng = np.random.default_rng(seed)
    n = len(y)
    idx = rng.integers(0, k, size=(B, k))
    y_cl = np.zeros(k); np.add.at(y_cl, inv, y)
    nd_cl = np.zeros(k); np.add.at(nd_cl, inv, np.ones(n))
    m_cl = np.zeros((k, len(mcols)))
    for j, m in enumerate(mcols):
        np.add.at(m_cl[:, j], inv, m)
    cost_cl_t = np.zeros((k, cost_t.shape[1])); np.add.at(cost_cl_t, inv, cost_t)
    cost_cl_m = np.zeros((k, cost_m.shape[1])); np.add.at(cost_cl_m, inv, cost_m)
    sy = y_cl[idx].sum(axis=1)
    nd = nd_cl[idx].sum(axis=1)
    sm = m_cl[idx].sum(axis=1)  # B x nlegs
    mmean = sm / nd[:, None]
    prod_m = np.prod(mmean, axis=1)
    lift_d = (sy / nd) / np.maximum(prod_m, 1e-12)
    sct = cost_cl_t[idx].sum(axis=1)
    scm = cost_cl_m[idx].sum(axis=1)
    roi_t = (sy[:, None] - sct) / np.maximum(sct, 1e-12)
    roi_m = (sy[:, None] - scm) / np.maximum(scm, 1e-12)
    p_floor = 1.0 / (B + 1.0)
    p_lift = float(max(p_floor, (np.sum(lift_d <= 1.0) + 1.0) / (B + 1.0)))
    p_roi_t = np.maximum(p_floor, (np.sum(roi_t <= 0.0, axis=0) + 1.0) / (B + 1.0))
    p_roi_m = np.maximum(p_floor, (np.sum(roi_m <= 0.0, axis=0) + 1.0) / (B + 1.0))
    out = {
        "lift_ci": [float(np.quantile(lift_d, 0.025)), float(np.quantile(lift_d, 0.975))],
        "p_lift": p_lift,
        "roi_t_ci_lo": np.quantile(roi_t, 0.025, axis=0),
        "roi_t_ci_hi": np.quantile(roi_t, 0.975, axis=0),
        "roi_m_ci_lo": np.quantile(roi_m, 0.025, axis=0),
        "roi_m_ci_hi": np.quantile(roi_m, 0.975, axis=0),
        "p_roi_t": p_roi_t,
        "p_roi_m": p_roi_m,
    }
    return out


def boot_crit(y, p_ask, L, no_share, inv, k, B, seed, kind):
    """Bootstrap CI for H_crit, alpha_crit(nocut), or alpha_crit(H29 no_share).
    Uses grid crossing + linear interpolation on each bootstrap draw."""
    rng = np.random.default_rng(seed)
    n = len(y)
    idx = rng.integers(0, k, size=(B, k))
    y_cl = np.zeros(k); np.add.at(y_cl, inv, y)
    sy = y_cl[idx].sum(axis=1)
    if kind == "H":
        grid = np.geomspace(0.2, 3.0, 61)
        cost_rows = np.empty((n, len(grid)))
        for j, H in enumerate(grid):
            price = np.clip(p_ask / H, 0.01, 0.99)
            cost_rows[:, j] = price + kalshi_fee(price, TAKER)
        cost_cl = np.zeros((k, len(grid))); np.add.at(cost_cl, inv, cost_rows)
        sc = cost_cl[idx].sum(axis=1)  # B x G, decreasing with H
        mask = sc <= sy[:, None]
        has = mask.any(axis=1)
        j1 = np.argmax(mask, axis=1)
        j0 = np.maximum(j1 - 1, 0)
        ar = np.arange(B)
        c0 = sc[ar, j0]; c1 = sc[ar, j1]
        a = grid[j0]; b = grid[j1]
        den = np.where(np.abs(c0 - c1) > 1e-12, c0 - c1, 1.0)
        frac = np.clip((c0 - sy) / den, 0.0, 1.0)
        crit = np.where(j1 == 0, grid[0], a + frac * (b - a))
        crit = crit[has]
    else:
        grid = np.linspace(0.0, 1.5, 61)
        cost_rows = np.empty((n, len(grid)))
        for j, al in enumerate(grid):
            if kind == "alpha_nocut":
                price = np.clip(p_ask * (L ** al), 0.01, 0.99)
            else:
                price = price_for("H29_cut_M_no_share", al, p_ask, L, no_share)
            cost_rows[:, j] = price + kalshi_fee(price, TAKER)
        cost_cl = np.zeros((k, len(grid))); np.add.at(cost_cl, inv, cost_rows)
        sc = cost_cl[idx].sum(axis=1)  # B x G, increasing with alpha
        mask = sc > sy[:, None]
        has = mask.any(axis=1)
        j1 = np.argmax(mask, axis=1)
        j0 = np.maximum(j1 - 1, 0)
        ar = np.arange(B)
        c0 = sc[ar, j0]; c1 = sc[ar, j1]
        a = grid[j0]; b = grid[j1]
        den = np.where(np.abs(c1 - c0) > 1e-12, c1 - c0, 1.0)
        frac = np.clip((sy - c0) / den, 0.0, 1.0)
        crit = np.where(j1 == 0, grid[0], a + frac * (b - a))
        crit = crit[has]
    if len(crit) < 10:
        return [None, None]
    return [float(np.quantile(crit, 0.025)), float(np.quantile(crit, 0.975))]


def evaluate_cell(df_train, df_test, cell, fold, tests):
    if df_test is None or len(df_test) == 0:
        return {"n": 0, "TOO_SHORT": True, "below_min_n_gate": True}
    n = int(len(df_test))
    y = df_test.y_joint.to_numpy(float)
    p_ask = np.clip(df_test.prod_ask.to_numpy(float), 0.01, 0.99)
    p_fair = np.clip(df_test.prod_fair.to_numpy(float), 0.01, 0.99)
    mcols_names = list(df_test.m_cols.iloc[0])
    mcols = [df_test[f"m_{c}"].to_numpy(float) for c in mcols_names]
    no_share = float(cell["no_share"])
    k_legs = len(mcols)
    dates = df_test.date.astype(str).to_numpy()
    gids = df_test.gid.astype(str).to_numpy()
    n_days = int(len(np.unique(dates)))
    n_gids = int(len(np.unique(gids)))
    date_min, date_max = str(min(dates)), str(max(dates))
    too_short = bool(n_days < MIN_DAYS_GATE)

    # Train lift (strictly prior seasons; no test leakage).
    if df_train is not None and len(df_train) > 0:
        L_train = float(df_train.y_joint.mean() / max(np.prod([df_train[f"m_{c}"].mean() for c in mcols_names]), 1e-12))
        n_train = int(len(df_train))
    else:
        L_train = 1.0
        n_train = 0

    prod_mean_m = float(np.prod([m.mean() for m in mcols]))
    joint_rate = float(y.mean())
    lift = joint_rate / prod_mean_m if prod_mean_m > 0 else np.nan

    # Stack-only lift (same rows, before adding anchor) to measure anchor synergy.
    stack_only_lift = None
    anchor_conditional_lift = None
    if cell.get("anchor_type") and "stack_only_y" in df_test.columns:
        so_y = df_test.stack_only_y.to_numpy(float)
        base_letters = [c for c in mcols_names if c != "z"]
        p_s = float(np.prod([df_test[f"m_{c}"].mean() for c in base_letters]))
        stack_only_lift = float(so_y.mean() / max(p_s, 1e-12)) if p_s > 0 else None
        anchor_conditional_lift = float(lift / stack_only_lift) if stack_only_lift and stack_only_lift > 0 else None

    # Average pairwise correlation from leg outcomes.
    phis = []
    for i, j in itertools.combinations(range(k_legs), 2):
        ya = df_test[f"y_{mcols_names[i]}"].to_numpy(float)
        yb = df_test[f"y_{mcols_names[j]}"].to_numpy(float)
        pa, pb = ya.mean(), yb.mean()
        den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-12))
        phis.append(float((ya * yb).mean() - pa * pb) / den)
    phi = float(np.mean(phis)) if phis else None

    # Point ROI for all configs.
    C = len(CONFIGS)
    cost_t = np.empty((n, C)); cost_m = np.empty((n, C))
    price_mat = np.empty((n, C))
    roi_t = np.empty(C); roi_m = np.empty(C)
    for ci, (model, alpha) in enumerate(CONFIGS):
        price = price_for(model, alpha, p_ask, L_train, no_share)
        price_mat[:, ci] = price
        ct = price + kalshi_fee(price, TAKER)
        cm = price + kalshi_fee(price, MAKER)
        cost_t[:, ci] = ct
        cost_m[:, ci] = cm
        roi_t[ci] = float((y.sum() - ct.sum()) / max(ct.sum(), 1e-12))
        roi_m[ci] = float((y.sum() - cm.sum()) / max(cm.sum(), 1e-12))

    hcrit_t = hcrit_exact(y, p_ask, TAKER, 0.0, 1.0)
    hcrit_m = hcrit_exact(y, p_ask, MAKER, 0.0, 1.0)
    alpha_nocut = alpha_crit_exact(y, p_ask, L_train, no_share, TAKER, "nocut")
    alpha_h29ns = alpha_crit_exact(y, p_ask, L_train, no_share, TAKER, "h29ns")

    # Median H29 cuts at alpha=0.
    base0 = np.clip(p_ask, 0.01, 0.99)
    cut_M_med = float(np.median(h29_cut(1.0 / base0, None)))
    cut_ns_med = float(np.median(h29_cut(1.0 / base0, no_share)))

    rec = {
        "n": n, "n_games": n_gids, "n_days": n_days,
        "date_min": date_min, "date_max": date_max,
        "TOO_SHORT": too_short, "below_min_n_gate": n < MIN_N_GATE,
        "n_train": n_train, "L_train": safe_float(L_train),
        "joint_hit_rate": safe_float(joint_rate),
        "mean_marginals": [safe_float(m.mean()) for m in mcols],
        "independent_product": safe_float(prod_mean_m),
        "lift": safe_float(lift), "phi": safe_float(phi),
        "stack_only_lift": safe_float(stack_only_lift),
        "anchor_conditional_lift": safe_float(anchor_conditional_lift),
        "supermultiplicative": bool(anchor_conditional_lift is not None and anchor_conditional_lift > 1.0),
        "no_share": no_share, "n_legs": k_legs,
        "h29_cut_M_median_alpha0": cut_M_med,
        "h29_cut_M_no_share_median_alpha0": cut_ns_med,
        "h29_no_share_overhead_factor": float(math.exp(H29_NO_SHARE_B * no_share)),
        "h_crit_taker": safe_float(hcrit_t), "h_crit_maker": safe_float(hcrit_m),
        "alpha_crit_nocut_taker": safe_float(alpha_nocut),
        "alpha_crit_H29ns_taker": safe_float(alpha_h29ns),
        "team_shutout_freq": safe_float(df_test.team_shutout.mean()) if "team_shutout" in df_test else None,
        "hit_rate_shutout": safe_float(y[df_test.team_shutout.to_numpy() == 1].mean()) if ("team_shutout" in df_test and (df_test.team_shutout == 1).any()) else None,
        "roi": {},
        "roi_grid": {},
    }
    for ci, key in enumerate(CONFIG_KEYS):
        rec["roi_grid"][key] = {"taker": safe_float(roi_t[ci]), "maker": safe_float(roi_m[ci])}
    rec["roi_primary_taker"] = safe_float(roi_t[CONFIG_KEYS.index(PRIMARY_KEY)])
    rec["roi_primary_maker"] = safe_float(roi_m[CONFIG_KEYS.index(PRIMARY_KEY)])
    rec["roi"] = {"primary_taker": rec["roi_primary_taker"], "primary_maker": rec["roi_primary_maker"]}

    # Bootstrap by gid and date.
    for cluster_name, vals, off in [("gid", gids, 1), ("date", dates, 2)]:
        uniq, inv, kcl = cluster_index(vals)
        if kcl < 2 or n < 2:
            rec[f"lift_ci_{cluster_name}"] = [None, None]
            rec[f"h_crit_taker_ci_{cluster_name}"] = [None, None]
            rec[f"alpha_nocut_ci_{cluster_name}"] = [None, None]
            rec[f"alpha_H29ns_ci_{cluster_name}"] = [None, None]
            continue
        seed = SEED + off + (zlib.crc32(f"{fold}|{cell['cell_id']}|{cluster_name}".encode()) % 100000)
        bo = boot_roi_lift(y, mcols, cost_t, cost_m, inv, kcl, B, seed)
        rec[f"lift_ci_{cluster_name}"] = bo["lift_ci"]
        rec[f"p_lift_gt1_{cluster_name}"] = safe_float(bo["p_lift"])
        rec[f"n_clusters_{cluster_name}"] = int(kcl)
        tests.append({"test_id": f"{fold}|{cell['cell_id']}|lift_gt1|{cluster_name}",
                      "fold": fold, "cell": cell["cell_id"], "family": cell["family"],
                      "metric": "lift_gt1", "cluster": cluster_name, "p": bo["p_lift"],
                      "estimate": safe_float(lift), "null": 1.0})
        for ci, key in enumerate(CONFIG_KEYS):
            ent = rec["roi_grid"][key]
            ent[f"taker_ci_{cluster_name}"] = [safe_float(bo["roi_t_ci_lo"][ci]),
                                                safe_float(bo["roi_t_ci_hi"][ci])]
            ent[f"maker_ci_{cluster_name}"] = [safe_float(bo["roi_m_ci_lo"][ci]),
                                                safe_float(bo["roi_m_ci_hi"][ci])]
            ent[f"p_taker_{cluster_name}"] = safe_float(bo["p_roi_t"][ci])
            ent[f"p_maker_{cluster_name}"] = safe_float(bo["p_roi_m"][ci])
            # Full-family tests across every config, both fee models and both clusters.
            tests.append({"test_id": f"{fold}|{cell['cell_id']}|{key}|roi_taker_gt0|{cluster_name}",
                          "fold": fold, "cell": cell["cell_id"], "family": cell["family"],
                          "metric": "roi_taker_gt0", "config": key, "cluster": cluster_name,
                          "p": float(bo["p_roi_t"][ci]), "estimate": safe_float(roi_t[ci]), "null": 0.0})
            tests.append({"test_id": f"{fold}|{cell['cell_id']}|{key}|roi_maker_gt0|{cluster_name}",
                          "fold": fold, "cell": cell["cell_id"], "family": cell["family"],
                          "metric": "roi_maker_gt0", "config": key, "cluster": cluster_name,
                          "p": float(bo["p_roi_m"][ci]), "estimate": safe_float(roi_m[ci]), "null": 0.0})
        # Critical-value bootstrap CIs.
        rec[f"h_crit_taker_ci_{cluster_name}"] = boot_crit(y, p_ask, L_train, no_share, inv, kcl, B,
                                                           seed + 101, "H")
        rec[f"alpha_nocut_ci_{cluster_name}"] = boot_crit(y, p_ask, L_train, no_share, inv, kcl, B,
                                                          seed + 202, "alpha_nocut")
        rec[f"alpha_H29ns_ci_{cluster_name}"] = boot_crit(y, p_ask, L_train, no_share, inv, kcl, B,
                                                          seed + 303, "alpha_h29ns")
    return rec


# ---------------------------------------------------------------------------
# Architecture / rollover / compounding
# ---------------------------------------------------------------------------
def ticket_from_rows(rows, no_share=1.0):
    """Combine one or more all-NO core rows into one RFQ ticket under H29 no_share, alpha=0."""
    y = float(np.prod(rows.y_joint.to_numpy(float)))
    base = float(np.clip(np.prod(rows.prod_ask.to_numpy(float)), 0.01, 0.99))
    cut = float(h29_cut(1.0 / base, no_share))
    price = float(np.clip(base * cut, 0.01, 0.99))
    cost = price + float(kalshi_fee(price, TAKER))
    M = 1.0 / base
    return {"y": y, "cost": cost, "price": price, "posted_mult": M, "cut": cut}


def build_arch_date_table(df_cell, test_dates, C=1, cap25=False):
    """One ticket per date (top-probability cores, distinct gids)."""
    out = {"date": list(test_dates), "cost": np.full(len(test_dates), np.nan),
           "hit": np.full(len(test_dates), np.nan), "posted_mult": np.full(len(test_dates), np.nan),
           "eligible": np.zeros(len(test_dates), dtype=bool)}
    idx = {d: i for i, d in enumerate(test_dates)}
    if len(df_cell) == 0:
        return out
    for d, g in df_cell.groupby("date", sort=False):
        if d not in idx:
            continue
        g = g.sort_values(["prod_fair", "gid", "team"], ascending=[False, True, True], kind="mergesort")
        if C == 1:
            sel = g.iloc[[0]]
        else:
            picked = []
            seen = set()
            for _, row in g.iterrows():
                if row.gid not in seen:
                    picked.append(row)
                    seen.add(row.gid)
                if len(picked) == C:
                    break
            if len(picked) < C:
                continue
            sel = pd.DataFrame(picked)
        t = ticket_from_rows(sel, 1.0)
        if cap25 and not (t["posted_mult"] < 25.0):
            continue
        i = idx[d]
        out["cost"][i] = t["cost"]; out["hit"][i] = t["y"]
        out["posted_mult"][i] = t["posted_mult"]; out["eligible"][i] = True
    return out


def build_rollover_date_table(df_cell, test_dates):
    """Same-date East (<=19 ET) core rolled into West (>=22 ET) core, distinct gids."""
    out = {"date": list(test_dates),
           "cost1": np.full(len(test_dates), np.nan), "hit1": np.full(len(test_dates), np.nan),
           "cost2": np.full(len(test_dates), np.nan), "hit2": np.full(len(test_dates), np.nan),
           "eligible": np.zeros(len(test_dates), dtype=bool)}
    idx = {d: i for i, d in enumerate(test_dates)}
    if len(df_cell) == 0:
        return out
    for d, g in df_cell.groupby("date", sort=False):
        if d not in idx:
            continue
        east = g[g.east_west == "east"].sort_values(["prod_fair", "gid", "team"], ascending=[False, True, True])
        west = g[g.east_west == "west"].sort_values(["prod_fair", "gid", "team"], ascending=[False, True, True])
        if len(east) == 0 or len(west) == 0:
            continue
        chosen = None
        for _, e in east.iterrows():
            w2 = west[(west.gid != e.gid) & (west.start_dt > e.start_dt)]
            if len(w2):
                chosen = (e, w2.iloc[0])
                break
        if chosen is None:
            continue
        e, w = chosen
        t1 = ticket_from_rows(pd.DataFrame([e]), 1.0)
        t2 = ticket_from_rows(pd.DataFrame([w]), 1.0)
        i = idx[d]
        out["cost1"][i] = t1["cost"]; out["hit1"][i] = t1["y"]
        out["cost2"][i] = t2["cost"]; out["hit2"][i] = t2["y"]
        out["eligible"][i] = True
    return out


def simulate_compounding(dates, cost1, hit1, cost2=None, hit2=None, B0=10.0, n_paths=N_PATHS, seed=1):
    nD = len(dates)
    if nD == 0:
        return {"B0": B0, "terminal_median": B0, "terminal_mean": B0, "ruin_rate": 0.0,
                "eligible_days": 0, "mean_log10_growth": 0.0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nD, size=(n_paths, nD))
    idx.sort(axis=1)
    bank = np.full(n_paths, float(B0))
    for j in range(nD):
        di = idx[:, j]
        c1 = cost1[di]; h1 = hit1[di]
        valid = np.isfinite(c1) & (c1 > 0) & (c1 <= 1.0)
        can = valid & (bank >= c1)
        if can.any():
            ncon = np.zeros(n_paths)
            ncon[can] = np.floor(bank[can] / c1[can])
            newbank = bank.copy()
            newbank[can] = bank[can] - ncon[can] * c1[can] + ncon[can] * h1[can]
            bank = newbank
        if cost2 is not None:
            c2 = cost2[di]; h2 = hit2[di]
            valid2 = np.isfinite(c2) & (c2 > 0) & (c2 <= 1.0)
            can2 = valid2 & (bank >= c2)
            if can2.any():
                ncon2 = np.zeros(n_paths)
                ncon2[can2] = np.floor(bank[can2] / c2[can2])
                newbank = bank.copy()
                newbank[can2] = bank[can2] - ncon2[can2] * c2[can2] + ncon2[can2] * h2[can2]
                bank = newbank
    logg = np.log10(np.maximum(bank, 1e-12) / B0)
    return {
        "B0": float(B0),
        "terminal_median": float(np.median(bank)),
        "terminal_mean": float(np.mean(bank)),
        "terminal_p10": float(np.quantile(bank, 0.10)),
        "terminal_p90": float(np.quantile(bank, 0.90)),
        "median_multiple": float(np.median(bank) / B0),
        "ruin_rate": float(np.mean(bank < 1.0)),
        "mean_log10_growth": float(np.mean(logg)),
        "eligible_days": int(np.sum(np.isfinite(cost1))),
    }


def eval_arch_roi(date_tab):
    elig = date_tab["eligible"]
    if elig.sum() == 0:
        return {"n_tickets": 0, "n_days": 0, "TOO_SHORT": True, "roi": None}
    y = date_tab["hit"][elig]; c = date_tab["cost"][elig]
    d = np.asarray(date_tab["date"])[elig]
    return {"n_tickets": int(elig.sum()), "n_days": int(len(np.unique(d))),
            "date_min": str(min(d)), "date_max": str(max(d)),
            "TOO_SHORT": bool(len(np.unique(d)) < MIN_DAYS_GATE),
            "hit_rate": safe_float(np.mean(y)), "mean_cost": safe_float(np.mean(c)),
            "posted_mult_median": safe_float(np.nanmedian(date_tab["posted_mult"][elig])),
            "roi": safe_float((y.sum() - c.sum()) / max(c.sum(), 1e-12))}


def eval_rollover_roi(tab):
    elig = tab["eligible"]
    if elig.sum() == 0:
        return {"n_tickets": 0, "n_days": 0, "TOO_SHORT": True, "roi": None}
    # Non-compounded one-unit two-stage growth factor per eligible date.
    g = (1.0 - tab["cost1"][elig] + tab["hit1"][elig]) * (1.0 - tab["cost2"][elig] + tab["hit2"][elig]) - 1.0
    d = np.asarray(tab["date"])[elig]
    return {"n_tickets": int(elig.sum()), "n_days": int(len(np.unique(d))),
            "date_min": str(min(d)), "date_max": str(max(d)),
            "TOO_SHORT": bool(len(np.unique(d)) < MIN_DAYS_GATE),
            "roi": safe_float(np.mean(g)),
            "both_stage_hit_rate": safe_float(np.mean((tab["hit1"][elig] > 0) & (tab["hit2"][elig] > 0)))}


def eval_pure_singles(df_cell, tests_family):
    if len(df_cell) == 0:
        return {"n_legs": 0, "roi": None}
    rows = []
    for letter in "abc":
        ask = df_cell[f"ask_{letter}"].to_numpy(float)
        y = df_cell[f"y_{letter}"].to_numpy(float)
        price = np.clip(ask, 0.01, 0.99)
        cost = price + kalshi_fee(price, TAKER)
        for i in range(len(y)):
            rows.append((y[i], cost[i], df_cell.gid.iloc[i], df_cell.date.iloc[i]))
    arr = pd.DataFrame(rows, columns=["y", "cost", "gid", "date"])
    yv = arr.y.to_numpy(float); cv = arr.cost.to_numpy(float)
    roi = float((yv.sum() - cv.sum()) / max(cv.sum(), 1e-12))
    out = {"n_legs": int(len(arr)), "n_days": int(arr.date.nunique()),
           "roi": safe_float(roi), "mean_cost": safe_float(cv.mean()),
           "hit_rate": safe_float(yv.mean()), "TOO_SHORT": bool(arr.date.nunique() < MIN_DAYS_GATE)}
    # Bootstrap ROI CIs by gid and date.
    rng = np.random.default_rng(SEED + 777)
    for cname, col in [("gid", "gid"), ("date", "date")]:
        uniq, inv, kcl = cluster_index(arr[col].astype(str).to_numpy())
        if kcl < 2:
            out[f"roi_ci_{cname}"] = [None, None]
            continue
        y_cl = np.zeros(kcl); c_cl = np.zeros(kcl)
        np.add.at(y_cl, inv, yv); np.add.at(c_cl, inv, cv)
        idx = rng.integers(0, kcl, size=(B, kcl))
        sy = y_cl[idx].sum(axis=1); sc = c_cl[idx].sum(axis=1)
        rd = (sy - sc) / np.maximum(sc, 1e-12)
        out[f"roi_ci_{cname}"] = [float(np.quantile(rd, 0.025)), float(np.quantile(rd, 0.975))]
        p = float(max(1.0 / (B + 1.0), (np.sum(rd <= 0.0) + 1.0) / (B + 1.0)))
        tests_family.append({"test_id": f"pure_singles|{out.get('fold','')}|roi|{cname}",
                             "fold": out.get("fold"), "cell": "pure_orderbook_singles",
                             "family": "architecture", "metric": "roi_taker_gt0",
                             "config": "pure_single_NO_orderbook", "cluster": cname,
                             "p": p, "estimate": roi, "null": 0.0})
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading contracts and game anchors (read-only)")
    c, games = load_team_points()
    log(f"contract rows line0.5/1.5 points={len(c)} seasons={c.season.value_counts().sort_index().to_dict()}")

    # Data audit.
    anchor_cov = {}
    for a in ["opp_ml", "under"]:
        ok = np.isfinite(c[f"{a}_fair"]) & np.isfinite(c[f"{a}_ask"]) & np.isfinite(c[f"{a}_hit"])
        anchor_cov[a] = {"finite_rows": int(ok.sum()), "total_rows": int(len(c)),
                         "coverage": float(ok.mean())}
    cover = c[c.stat == "points"] if "stat" in c else c
    gid_per_date = {}
    for s, g in c.groupby("season"):
        gd = g.groupby("date").gid.nunique()
        gid_per_date[s] = {"n_dates": int(len(gd)), "n_gids": int(g.gid.nunique()),
                           "median_gids_per_date": float(gd.median()),
                           "max_gids_per_date": int(gd.max()),
                           "dates_with_ge2_gids": int((gd >= 2).sum()),
                           "dates_with_ge3_gids": int((gd >= 3).sum())}
    data_audit = {
        "contract_rows_used": int(len(c)),
        "points_rows_line05_15": int(len(c)),
        "seasons": {str(k): int(v) for k, v in c.season.value_counts().sort_index().items()},
        "gid_coverage_by_season": gid_per_date,
        "anchor_source": "research/nhl_factors/games_analysis.pkl (closing ML decimal odds h/a; closing total under decimal; devigged close_p_ml/close_p_over; y_ml; total)",
        "anchor_coverage": anchor_cov,
        "anchor_pricing_note": "YES anchor uses actual closing book decimal asks (1/decimal), not a synthetic fair price. Player NO asks are reciprocal historical book under decimals, as in FBQ-320; they are not executable Kalshi RFQ combo asks.",
        "nov_28_29_excluded": NOV_EXCL,
        "low_total_rule": "close_tot <= 6.0; low_total_tight = close_tot <= 5.5",
        "k_stack_rule": "K=2,3: all combinations of top-3 prior-TOI players per (line,gid,team), FBQ-320 rule; K=4: top-4 prior-TOI players.",
        "f3_note": "F3 2026-27 contracts cover 2026-10-07..2026-10-20 only (14 dates); flagged TOO SHORT where n_days<14.",
    }

    # Build stack frames.
    stacks = {}
    for line in (0.5, 1.5):
        for k in (2, 3, 4):
            stacks[(line, k)] = build_stacks(c, line, k)
            log(f"stacks line={line} K={k} rows={len(stacks[(line,k)])}")

    # Anchor variants.
    anchors = {}
    for tag, k, anchor_type in ANCHORS:
        sdf = add_anchor(stacks[(0.5, k)], anchor_type)
        anchors[tag] = sdf
        log(f"anchor {tag} rows={len(sdf)}")

    # Fold audit on contracts.
    folds_meta = []
    for spec in FOLDS:
        tr = c[c.season.isin(spec["train"])]
        te = c[c.season == spec["test"]]
        overlap = len(set(tr.gid) & set(te.gid))
        assert overlap == 0, f"gid overlap in {spec['fold']}"
        if len(tr) and len(te):
            assert str(tr.date.max()) < str(te.date.min()), f"date order violated in {spec['fold']}"
        assert not te.date.isin(NOV_EXCL).any(), f"Nov 28-29 leaked into {spec['fold']}"
        folds_meta.append({
            "fold": spec["fold"], "primary": spec["primary"],
            "train_seasons": spec["train"], "test_season": spec["test"],
            "gid_overlap": int(overlap), "train_rows": int(len(tr)), "test_rows": int(len(te)),
            "train_date_max": str(tr.date.max()) if len(tr) else None,
            "test_date_min": str(te.date.min()) if len(te) else None,
            "test_date_max": str(te.date.max()) if len(te) else None,
            "test_games": int(te.gid.nunique()), "test_dates": int(te.date.nunique()),
            "nov_28_29_rows_test": int(te.date.isin(NOV_EXCL).sum()),
        })

    # Cell definitions.
    cells = []
    for line in (0.5, 1.5):
        for k in (2, 3, 4):
            for reg, desc in REGIMES:
                cells.append({
                    "cell_id": f"line{line}_K{k}_{reg}", "family": "stack",
                    "line": float(line), "k": int(k), "regime": reg, "regime_desc": desc,
                    "anchor_type": None, "no_share": 1.0, "source": (line, k),
                    "m_cols": list("abcd"[:k]),
                })
    for tag, k, anchor_type in ANCHORS:
        for reg, desc in REGIMES:
            cells.append({
                "cell_id": f"line0.5_{tag}_{reg}", "family": "yes_anchor",
                "line": 0.5, "k": int(k), "regime": reg, "regime_desc": desc,
                "anchor_type": anchor_type, "no_share": float(k) / float(k + 1),
                "source": ("anchor", tag),
                "m_cols": list("abc"[:k]) + ["z"],
            })

    results = {cd["cell_id"]: {} for cd in cells}
    tests = []
    tests_primary = []

    for cd in cells:
        cid = cd["cell_id"]
        if cd["family"] == "stack":
            sdf = stacks[(cd["line"], cd["k"])]
        else:
            sdf = anchors[cd["source"][1]]
        if len(sdf):
            sdf = sdf[sdf[f"reg_{cd['regime']}"]].copy()
        else:
            sdf = pd.DataFrame()
        for spec in FOLDS:
            fold = spec["fold"]
            tr = sdf[sdf.season.isin(spec["train"])].copy() if len(sdf) else pd.DataFrame()
            te = sdf[sdf.season == spec["test"]].copy() if len(sdf) else pd.DataFrame()
            rec = evaluate_cell(tr, te, cd, fold, tests)
            if rec.get("n", 0) > 0:
                rec["k"] = cd["k"]; rec["line"] = cd["line"]; rec["regime"] = cd["regime"]
                rec["family"] = cd["family"]; rec["anchor_type"] = cd["anchor_type"]
            results[cid][fold] = rec
        log(f"evaluated {cid}")

    # Full-family BH/Holm over every lift + config ROI test (both clusters and fee models).
    m_tests, n_bh, n_holm, min_bh, min_holm = bh_holm(tests)
    log(f"full-family multiplicity tests={m_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm} minBH={min_bh}")
    full_map = {t["test_id"]: t.get("bh_q") for t in tests}
    by_metric_bh = {}
    for t in tests:
        if t.get("bh_q") is not None and t["bh_q"] <= 0.05:
            key = f"{t['metric']}|{t.get('family','')}|{t.get('config','lift') if t['metric'].startswith('roi') else 'lift'}"
            by_metric_bh[key] = by_metric_bh.get(key, 0) + 1

    # Primary-config family for readable q-values (official is full family above).
    for t in tests:
        if (t.get("config") == PRIMARY_KEY and t.get("metric") == "roi_taker_gt0") or t.get("metric") == "lift_gt1":
            tests_primary.append({"p": t["p"], "test_id": t["test_id"]})
    # Recompute q on primary family and map back.
    p_arr = np.array([x["p"] for x in tests_primary], dtype=float)
    mask_ok = np.isfinite(p_arr)
    prim_bh = np.full(len(p_arr), np.nan); prim_holm = np.full(len(p_arr), np.nan)
    idx = np.where(mask_ok)[0]
    if len(idx):
        order = idx[np.argsort(p_arr[idx], kind="mergesort")]
        m = len(idx); prev = 1.0
        for rank in range(m, 0, -1):
            i = order[rank - 1]; val = min(prev, p_arr[i] * m / rank); prim_bh[i] = min(1.0, val); prev = val
        prev = 0.0
        for rank, i in enumerate(order):
            val = min(1.0, p_arr[i] * (m - rank)); prim_holm[i] = max(prev, val); prev = prim_holm[i]
    prim_map = {}
    for i, x in enumerate(tests_primary):
        prim_map[x["test_id"]] = {"bh_q": safe_float(prim_bh[i]), "holm_p": safe_float(prim_holm[i])}

    # Attach primary q-values and gates.
    test_map_primary = {t["test_id"]: t for t in tests_primary}
    for cd in cells:
        cid = cd["cell_id"]
        for fold in results[cid]:
            rec = results[cid][fold]
            if rec.get("n", 0) == 0:
                continue
            for metric in ["lift_gt1", "roi_taker_gt0"]:
                for cl in ["gid", "date"]:
                    tid = f"{fold}|{cid}|{metric}|{cl}"
                    if metric == "roi_taker_gt0":
                        tid = f"{fold}|{cid}|{PRIMARY_KEY}|roi_taker_gt0|{cl}"
                    rec[f"q_{metric}_{cl}"] = full_map.get(tid)
                    rec[f"q_primary_{metric}_{cl}"] = prim_map.get(tid, {}).get("bh_q")

    # ---- Architecture comparison on FBQ-320 headline cell and all-games cell ----
    arch_cell_ids = ["line0.5_K3_low_total_tight", "line0.5_K3_all"]
    arch_results = {}
    arch_tests = []
    for arch_cell_id in arch_cell_ids:
        regime = "low_total_tight" if arch_cell_id.endswith("tight") else "all"
        arch_df = stacks[(0.5, 3)].copy()
        arch_df = arch_df[arch_df[f"reg_{regime}"]].copy()
        arch_results[arch_cell_id] = {"regime": regime, "folds": {}}
        for spec in FOLDS:
            fold = spec["fold"]
            te = arch_df[arch_df.season == spec["test"]].copy()
            all_dates = sorted(c[c.season == spec["test"]].date.unique())
            fold_out = {"n_test_core_rows": int(len(te)), "n_dates_all": int(len(all_dates))}
            tab_c1 = build_arch_date_table(te, all_dates, C=1, cap25=False)
            fold_out["C1"] = eval_arch_roi(tab_c1)
            for C in (2, 3):
                for cap in (False, True):
                    key = f"C{C}_{'cap25' if cap else 'uncapped'}"
                    tab = build_arch_date_table(te, all_dates, C=C, cap25=cap)
                    fold_out[key] = eval_arch_roi(tab)
                    fold_out.setdefault("_tables", {})[key] = tab
            tab_ro = build_rollover_date_table(te, all_dates)
            fold_out["EastWest_rollover_2stage"] = eval_rollover_roi(tab_ro)
            fold_out["_tables"]["C1"] = tab_c1
            fold_out["_tables"]["EastWest_rollover_2stage"] = tab_ro
            # Pure orderbook singles (zero RFQ cut) on all legs of the test core rows.
            singles = eval_pure_singles(te, arch_tests)
            singles["fold"] = fold
            fold_out["pure_orderbook_singles_zero_rfq"] = singles
            # Compounding for B0 grid.
            comp = {}
            for key, tab in fold_out["_tables"].items():
                if key == "EastWest_rollover_2stage":
                    c1, h1, c2, h2 = tab["cost1"], tab["hit1"], tab["cost2"], tab["hit2"]
                else:
                    c1, h1, c2, h2 = tab["cost"], tab["hit"], None, None
                comp[key] = {}
                for B0 in (10, 50, 250):
                    comp[key][str(B0)] = simulate_compounding(
                        all_dates, c1, h1, c2, h2, B0=B0, n_paths=N_PATHS,
                        seed=SEED + 9000 + int(B0))
            fold_out["compounding"] = comp
            fold_out.pop("_tables")
            arch_results[arch_cell_id]["folds"][fold] = fold_out
            log(f"architecture {arch_cell_id} fold {fold} done")

    # ---- Verdict gates ----
    def roi_gate(rec, use_q=True):
        if rec.get("n", 0) < MIN_N_GATE:
            return False
        rt = rec.get("roi_primary_taker")
        cg = rec.get("roi_grid", {}).get(PRIMARY_KEY, {}).get("taker_ci_gid", [None, None])
        cd_ = rec.get("roi_grid", {}).get(PRIMARY_KEY, {}).get("taker_ci_date", [None, None])
        return bool(rt is not None and rt > 0 and cg and cg[0] is not None and cg[0] > 0
                    and cd_ and cd_[0] is not None and cd_[0] > 0
                    and (not use_q or (rec.get("q_roi_taker_gt0_gid") is not None and rec["q_roi_taker_gt0_gid"] <= 0.05
                                       and rec.get("q_roi_taker_gt0_date") is not None and rec["q_roi_taker_gt0_date"] <= 0.05)))

    def fix_gate(rec):
        if rec.get("n", 0) < MIN_N_GATE:
            return False
        lg = rec.get("lift_ci_gid") or [None, None]
        ld = rec.get("lift_ci_date") or [None, None]
        return bool(rec.get("lift") is not None and rec["lift"] > 1.0
                    and lg[0] is not None and lg[0] > 1.0 and ld[0] is not None and ld[0] > 1.0
                    and rec.get("q_lift_gt1_gid") is not None and rec["q_lift_gt1_gid"] <= 0.05
                    and rec.get("q_lift_gt1_date") is not None and rec["q_lift_gt1_date"] <= 0.05)

    edge_candidates, fix_candidates = [], []
    for cd in cells:
        cid = cd["cell_id"]
        r1, r2 = results[cid].get("F1", {}), results[cid].get("F2", {})
        if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
            continue
        if roi_gate(r1) and roi_gate(r2):
            edge_candidates.append({"cell_id": cid, "F1": r1.get("roi_primary_taker"), "F2": r2.get("roi_primary_taker")})
        if fix_gate(r1) and fix_gate(r2):
            fix_candidates.append({"cell_id": cid, "F1": r1.get("lift"), "F2": r2.get("lift")})

    EDGE = len(edge_candidates) > 0
    DEPLOYABLE_FIX = len(fix_candidates) > 0
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    payload = {
        "study": STUDY,
        "hypothesis": "YES-anchor dilution can cut H29 no_share penalty without losing positive correlation lift, and sub-25x cross-game stacking or East/West rollover can improve discrete compounding vs single-core RFQ tickets.",
        "config": {
            "seed": SEED, "B_bootstrap": B, "B_paths": N_PATHS,
            "taker_fee_rate": TAKER, "maker_fee_rate": MAKER,
            "H_constants": H_GRID, "alpha_grid": ALPHA_GRID,
            "H29_cut_M_coef": [H29_M1_A, H29_M1_B],
            "H29_no_share_coef": H29_NO_SHARE_B,
            "primary_config": PRIMARY_KEY,
            "primary_fee": "taker",
            "min_n_gate": MIN_N_GATE, "min_days_gate": MIN_DAYS_GATE,
            "nov_28_29_excluded": NOV_EXCL,
        },
        "data_audit": data_audit,
        "folds": folds_meta,
        "cells": cells,
        "results": results,
        "architecture": {
            "primary_cell": "line0.5_K3_low_total_tight",
            "pricing": "H29 cut(M, no_share=1) alpha=0, taker fee, RFQ ticket per date; pure singles use book NO ask with zero RFQ cut.",
            "cells": arch_results,
        },
        "multiplicity": {
            "full_family": {"m_tests": m_tests, "bh_q_le_0_05": n_bh, "holm_p_le_0_05": n_holm,
                            "min_bh_q": min_bh, "min_holm_p": min_holm,
                            "bh_q_le_0_05_by_metric_config": by_metric_bh,
                            "note": "Full family includes every cell x fold x 30 pricing configs x {taker,maker} x {gid,date} ROI test plus lift tests. With B=1000 the minimum p is 1/1001; BH can pass only in the tied minimum-p block, while Holm passes none."},
            "primary_config_family": {"m_tests": len(tests_primary),
                                      "bh_q_le_0_05": int(np.sum(prim_bh <= 0.05)),
                                      "holm_p_le_0_05": int(np.sum(prim_holm <= 0.05))},
        },
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "edge_candidates": edge_candidates, "fix_candidates": fix_candidates,
        "notes": [
            "Strict walk-forward: F1 2023-24->2024-25, F2 2023-24..24-25->2025-26, F3 2023-24..25-26->early 2026-27; zero gid overlap and strict date order verified; Nov 28-29 excluded.",
            "Train-fold lift L_train prices the correlation-pricing stress p_prod * L_train^alpha; test lift is never used to set test prices.",
            "H29 cut(M) = max(1, exp(-1.050380 + 0.313950*ln M)); H29 cut(M,no_share) adds +0.883225*no_share log-points. This is the SLQ-028 reduced H_M1 power law plus the full-model no_share coefficient.",
            "YES anchors use actual closing book decimal asks for opponent ML and game Under from games_analysis.pkl; no synthetic anchor fair is used for cost. Outcomes use y_ml and total<close_tot (push loses for integer totals).",
            "Historical contracts cover only one game per date in F1/F2, so same-date C=2/C=3 stacking and East/West rollover are structurally unavailable in F1/F2; F3 offers multiple games per date but is TOO SHORT.",
            "Player NO asks are reciprocal historical book under decimals (FBQ-320 proxy), not executable Kalshi RFQ combo asks. No claim of executable live RFQ edge is made.",
            "No raw prediction CSV/parquet dumps are written.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=2))
    log(f"wrote {OUT_JSON.name}")

    # Report generation uses the exact payload values.
    build_report(payload, OUT_JSON, REPORT)
    log(f"wrote {REPORT.name}")
    print(json.dumps({"verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
                      "m_tests": m_tests, "bh_le_005": n_bh, "holm_le_005": n_holm,
                      "min_bh": min_bh, "primary_m": len(tests_primary)}, indent=2))


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def fmt_ci(ci, nd=3):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    return f"[{ci[0]:.{nd}f},{ci[1]:.{nd}f}]"


def build_report(P, out_json, report_path):
    R = P["results"]
    cells = P["cells"]
    L = []
    A = L.append
    A("# SLQ-030 — FBQ-320 NHL Points-NO Stacks: Ticket Architecture, YES-Anchor Dilution, and East/West Rollover")
    A("")
    A("## Strongest counterargument first")
    A("The base result is fragile. FBQ-320 found zero Holm-significant cells, and its headline ROI used a historical book-ask proxy scaled by a constant haircut, not an executable Kalshi RFQ combo ask. In F1/F2 the verified contracts contain only **one game per date**, so same-date cross-game stacking and same-night East->West rollover cannot be tested on the primary folds. Any apparent anchor improvement also has to survive the H29 `posted_mult^0.314` term, because adding a YES leg lowers the ticket probability and raises the posted multiple. The analysis below tests these failure modes directly; it does not assume the hypothesis is true.")
    A("")
    A("## Bottom line")
    A(f"**Verdict: {P['verdict']}** (EDGE={P['EDGE']}, DEPLOYABLE_FIX={P['DEPLOYABLE_FIX']}).")
    A("")
    A(f"- Full-family multiplicity: {P['multiplicity']['full_family']['m_tests']} tests; BH q<=0.05 = {P['multiplicity']['full_family']['bh_q_le_0_05']}; Holm p<=0.05 = {P['multiplicity']['full_family']['holm_p_le_0_05']}; min BH q = {fmt(P['multiplicity']['full_family']['min_bh_q'])}.")
    A(f"- Primary-config family (lift + `{P['config']['primary_config']}` taker ROI): m={P['multiplicity']['primary_config_family']['m_tests']}, BH q<=0.05={P['multiplicity']['primary_config_family']['bh_q_le_0_05']}, Holm p<=0.05={P['multiplicity']['primary_config_family']['holm_p_le_0_05']}.")
    A(f"- DEPLOYABLE_FIX candidates (lift gate only, no ROI gate): {[x['cell_id'] for x in P['fix_candidates']] or 'none'}.")
    A(f"- EDGE candidates (ROI gate with both-cluster CIs and full-family q<=0.05): {[x['cell_id'] for x in P['edge_candidates']] or 'none'}.")
    A("- Confidence: **HIGH** on the data/coverage audit and on the H29 cut arithmetic; **MODERATE** on the historical proxy lift results; **LOW/UNKNOWN** on any executable RFQ edge, because no live combo asks exist and F3 is too short.")
    A("")
    A("## Data, folds, and validation audit")
    A(f"- Contract rows used (Points, lines 0.5/1.5): {P['data_audit']['contract_rows_used']}.")
    A(f"- Anchor coverage: Opponent ML YES {P['data_audit']['anchor_coverage']['opp_ml']['finite_rows']}/{P['data_audit']['anchor_coverage']['opp_ml']['total_rows']}; Game Under YES {P['data_audit']['anchor_coverage']['under']['finite_rows']}/{P['data_audit']['anchor_coverage']['under']['total_rows']}.")
    A("- Anchor source: closing ML and total decimal odds in `research/nhl_factors/games_analysis.pkl`; YES anchor ask = `1/decimal`, fair = devigged close probability; outcomes use `y_ml` and `total < close_tot`.")
    A(f"- Nov 28-29 excluded from every fold; zero gid overlap verified in all folds.")
    A("")
    A("| Fold | Train | Test | gid overlap | test games | test dates | test date range |")
    A("|---|---|---|---:|---:|---:|---|")
    for f in P["folds"]:
        A(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['gid_overlap']} | {f['test_games']} | {f['test_dates']} | {f['test_date_min']}..{f['test_date_max']} |")
    A("")
    A("**Contract game coverage by season (critical limitation):**")
    A("")
    A("| Season | n dates | n gids | median gids/date | max gids/date | dates with >=2 gids | dates with >=3 gids |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for s, x in P["data_audit"]["gid_coverage_by_season"].items():
        A(f"| {s} | {x['n_dates']} | {x['n_gids']} | {x['median_gids_per_date']:.1f} | {x['max_gids_per_date']} | {x['dates_with_ge2_gids']} | {x['dates_with_ge3_gids']} |")
    A("")
    A("## FBQ-320 reproduction and core stack grid (line 0.5)")
    A("`lift` is joint hit rate divided by the product of mean marginal market probabilities. `H29 ns ROI` is taker post-fee ROI at `H29 cut(M,no_share)`, alpha=0. `p_prod` uses mean marginals. BOOT CI is gid/date cluster bootstrap, B=1000.")
    A("")
    A("| Cell | Fold | n | days | TOO SHORT | lift [gid CI] | H29 cut M / ns med | ROI H29 ns taker | H_crit taker | alpha_crit (H29 ns) |")
    A("|---|---|---:|---:|---|---:|---|---:|---:|---:|")
    for cid in ["line0.5_K2_all", "line0.5_K3_all", "line0.5_K2_road_underdog", "line0.5_K3_road_underdog",
                "line0.5_K2_low_total", "line0.5_K3_low_total", "line0.5_K2_low_total_tight", "line0.5_K3_low_total_tight",
                "line0.5_K4_low_total_tight"]:
        for fold in ["F1", "F2", "F3"]:
            r = R.get(cid, {}).get(fold, {})
            if r.get("n", 0) == 0:
                A(f"| {cid} | {fold} | 0 | 0 | NA | NA | NA | NA | NA | NA |")
                continue
            A(f"| {cid} | {fold} | {r['n']} | {r['n_days']} | {r['TOO_SHORT']} | {fmt(r['lift'],4)} {fmt_ci(r.get('lift_ci_gid'))} | {fmt(r.get('h29_cut_M_median_alpha0'),3)} / {fmt(r.get('h29_cut_M_no_share_median_alpha0'),3)} | {fmt(r.get('roi_primary_taker'),4)} | {fmt(r.get('h_crit_taker'),3)} | {fmt(r.get('alpha_crit_H29ns_taker'),3)} |")
    A("")
    A("## YES-anchor dilution under H29 no_share cuts (line 0.5)")
    A("`no_share` falls from 1.0 (all NO) to 0.667 (K=2 + 1 YES) or 0.75 (K=3 + 1 YES). `anchor conditional lift` is total lift divided by the same-row stack-only lift; >1 means the YES anchor is positively correlated with the NO stack. `H_crit` is the constant-H break-even haircut (alpha=0, taker fee); `alpha_crit` is the correlation-pricing break-even alpha under `H29 cut(M,no_share)`.")
    A("")
    A("| Cell | Fold | n | days | no_share | lift | anchor cond. lift | supermult? | H29 ns overhead exp(.883*no_share) | H29 ns cut med | H_crit | alpha_crit H29ns | ROI H29 ns taker |")
    A("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    for cid in ["line0.5_K3_OppML_YES_all", "line0.5_K3_OppML_YES_road_underdog",
                "line0.5_K3_OppML_YES_low_total", "line0.5_K3_OppML_YES_low_total_tight",
                "line0.5_K2_OppML_YES_all", "line0.5_K2_OppML_YES_road_underdog",
                "line0.5_K2_OppML_YES_low_total", "line0.5_K2_OppML_YES_low_total_tight",
                "line0.5_K2_Under_YES_all", "line0.5_K2_Under_YES_road_underdog",
                "line0.5_K2_Under_YES_low_total", "line0.5_K2_Under_YES_low_total_tight"]:
        for fold in ["F1", "F2", "F3"]:
            r = R.get(cid, {}).get(fold, {})
            if r.get("n", 0) == 0:
                A(f"| {cid} | {fold} | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
                continue
            A(f"| {cid} | {fold} | {r['n']} | {r['n_days']} | {fmt(r['no_share'],3)} | {fmt(r['lift'],4)} | {fmt(r.get('anchor_conditional_lift'),3)} | {r.get('supermultiplicative')} | {fmt(r.get('h29_no_share_overhead_factor'),3)} | {fmt(r.get('h29_cut_M_no_share_median_alpha0'),3)} | {fmt(r.get('h_crit_taker'),3)} | {fmt(r.get('alpha_crit_H29ns_taker'),3)} | {fmt(r.get('roi_primary_taker'),4)} |")
    A("")
    A("## H29 haircut and correlation-pricing stress summary")
    A("For every cell and fold, the JSON stores all 30 pricing configurations = 6 cut models (`H=0.75,0.85,0.90,0.966`, `H29 cut(M)`, `H29 cut(M,no_share)`) x 5 `alpha` values, for taker and maker fees. The table below shows the headline `line0.5_K3_low_total_tight` F1/F2 across constant H and H29 models at alpha=0 and alpha=0.5.")
    A("")
    A("| Cell | Fold | Config | Taker ROI | Maker ROI | H_crit taker CI (gid / date) | alpha_crit H29ns CI (gid / date) |")
    A("|---|---|---|---:|---:|---|---|")
    for cid in ["line0.5_K3_low_total_tight", "line0.5_K3_OppML_YES_low_total_tight", "line0.5_K2_OppML_YES_low_total_tight", "line0.5_K2_Under_YES_low_total_tight"]:
        for fold in ["F1", "F2"]:
            r = R.get(cid, {}).get(fold, {})
            if r.get("n", 0) == 0:
                continue
            for key in ["H0.75_a0.00", "H0.85_a0.00", "H0.90_a0.00", "H0.966_a0.00",
                        "H29_cut_M_a0.00", "H29_cut_M_no_share_a0.00", "H29_cut_M_no_share_a0.50"]:
                g = r["roi_grid"][key]
                A(f"| {cid} | {fold} | {key} | {fmt(g['taker'],4)} | {fmt(g['maker'],4)} | {fmt_ci(r.get('h_crit_taker_ci_gid'))} / {fmt_ci(r.get('h_crit_taker_ci_date'))} | {fmt_ci(r.get('alpha_H29ns_ci_gid'))} / {fmt_ci(r.get('alpha_H29ns_ci_date'))} |")
    A("")
    A("## Cross-game stacking, sub-25x cap, East/West rollover, and pure orderbook singles")
    A(f"Primary architecture cells: `line0.5_K3_low_total_tight` and `line0.5_K3_all`. All combo tickets are priced at `H29 cut(M,no_share=1)` alpha=0, taker fee. Pure singles pay the book NO ask with zero RFQ cut. Compounding uses discrete $1 integer contracts over {N_PATHS} date-block paths, B0 in {{$10,$50,$250}}.")
    A("")
    A("| Cell | Fold | Architecture | n tickets | days | TOO SHORT | ticket ROI | B0=$10 median / ruin | B0=$50 median / ruin | B0=$250 median / ruin |")
    A("|---|---|---|---:|---:|---|---:|---|---|---|")
    for cell_id, cell_arch in P["architecture"]["cells"].items():
        for fold in ["F1", "F2", "F3"]:
            fa = cell_arch["folds"][fold]
            for key in ["C1", "C2_uncapped", "C2_cap25", "C3_uncapped", "C3_cap25", "EastWest_rollover_2stage"]:
                ro = fa.get(key, {})
                comp = fa["compounding"].get(key, {})
                c10 = comp.get("10", {}); c50 = comp.get("50", {}); c250 = comp.get("250", {})
                A(f"| {cell_id} | {fold} | {key} | {ro.get('n_tickets','NA')} | {ro.get('n_days','NA')} | {ro.get('TOO_SHORT','NA')} | {fmt(ro.get('roi'),4)} | {fmt(c10.get('terminal_median'),2)} / {fmt(c10.get('ruin_rate'),3)} | {fmt(c50.get('terminal_median'),2)} / {fmt(c50.get('ruin_rate'),3)} | {fmt(c250.get('terminal_median'),2)} / {fmt(c250.get('ruin_rate'),3)} |")
            singles = fa.get("pure_orderbook_singles_zero_rfq", {})
            A(f"| {cell_id} | {fold} | pure_singles_NO (leg-level, zero RFQ) | {singles.get('n_legs','NA')} legs | {singles.get('n_days','NA')} | {singles.get('TOO_SHORT','NA')} | {fmt(singles.get('roi'),4)} | n/a | n/a | n/a |")
    A("")
    A("## Interpretation and direct answers")
    A("- **Does YES-anchor dilution slash the H29 no_share penalty?** It reduces the explicit `exp(0.883*no_share)` overhead from ~2.42x at no_share=1.0 to ~1.80x at 0.667 or ~1.94x at 0.75. But the anchor also lowers the ticket probability and raises the posted multiple M, which increases the `M^0.314` cut. The net effect must be read from the H29 no_share ROI and `alpha_crit` columns, not from the no_share coefficient alone.")
    A("- **Does the YES anchor preserve positive correlation?** The `anchor conditional lift` column measures whether the anchor is positively correlated with the stack beyond the product of marginals. Values near 1 mean no extra correlation; values below 1 mean the anchor dilutes the stack's co-movement.")
    A("- **Sub-25x stacking vs rollover:** Cross-game C=2/C=3 stacking and same-night East->West rollover have **zero eligible dates in F1/F2** because the verified contract panel has one game per date. F3 has multiple games per date but only 14 contract dates; the `low_total_tight` stacking cells and every rollover cell are `TOO SHORT`. The only full-14-date stacking slice is `line0.5_K3_all` F3 C2_uncapped (n=14), still a single early-season slice; rollover there is eligible on only 6 dates (`TOO SHORT`). None of this supports a deployable conclusion.")
    A("- **Pure orderbook singles (zero RFQ cut):** leg-level NO singles avoid the RFQ cut entirely, but they also lose the same-team points-NO joint correlation and pay the book ask on every leg. The architecture table gives the direct ROI comparison on the same test rows.")
    A("")
    A("## Verdict and confidence")
    A(f"- **Verdict: {P['verdict']}**.")
    A(f"- **High confidence:** the historical contract panel has one game per date in F1/F2, so same-date stacking and East/West rollover are unavailable there; the H29 no_share dilution arithmetic is exact; full-family BH q<=0.05 = {P['multiplicity']['full_family']['bh_q_le_0_05']} tests, while Holm p<=0.05 = {P['multiplicity']['full_family']['holm_p_le_0_05']} and no cell passes the ROI edge gate.")
    A("- **Moderate confidence:** the historical proxy lifts and ROIs are directionally reproducible from FBQ-320, but they rely on reciprocal book asks and closing anchor odds, not live Kalshi RFQ asks.")
    A("- **Low / unknown confidence:** any live executable RFQ edge. F3 is too short, no live combo asks are used, Holm p<=0.05 is 0 across the full grid, and the bootstrap p-value resolution (B=1000, minimum p=1/1001) is coarse relative to the full-family BH correction.")
    A("")
    A("## Limitations")
    A("- Player NO asks are reciprocal historical sportsbook decimals (same proxy as FBQ-320), not executable Kalshi RFQ combo asks.")
    A("- Anchor markets (opponent ML YES, game Under YES) use actual closing book decimals from `games_analysis.pkl`, but these are still closing book prices, not live Kalshi RFQ quotes.")
    A("- Historical contract coverage is one game per date in F1/F2; full-slate stacking and rollover can only be evaluated on the early F3 slice.")
    A("- The H29 surface used here applies the SLQ-028 reduced `cut(M)` power law plus the full-model no_share coefficient, not the collinear 8-predictor H_M2_full equation.")
    A("- No raw prediction dumps are retained; only this report, JSON, and script are written.")
    A("")
    A(f"Artifacts: `{out_json.name}`, `{Path(report_path).name}`, and `{Path(__file__).name}`.")
    report_path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
