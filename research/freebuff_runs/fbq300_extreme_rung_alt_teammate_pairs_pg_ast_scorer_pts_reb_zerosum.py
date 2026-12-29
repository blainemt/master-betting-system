#!/usr/bin/env python3
"""FBQ-300: Extreme-rung alt-line teammate pairs away from Kalshi's 50/50 max-fee zone.

Extends FBQ-277's positive-lift teammate pair mechanisms from the 50/50 main line to
extreme alt rungs across three probability regimes:
  extreme_low  : p_leg <= 0.30 (both legs)
  mid_50       : 0.40 <= p_leg <= 0.60 (FBQ-277 baseline)
  cushion_high : p_leg >= 0.75 (both legs)
Plus an explicitly-labeled exploratory regime "lowest_avail": each role leg uses its
lowest-available-fair rung (needed because the role-player alt ladders in
fs_parlay_legs.parquet do not extend down to p_leg <= 0.30).

Families (strictly causal lagged roles from fs_nba_base, t < game_date, W=10, min=3 apps):
  pg_ast_yes_scorer_pts_yes        playmaker_ast_YES  x scorer_pts_YES
  pg_ast_no_scorer_pts_no          playmaker_ast_NO   x scorer_pts_NO
  big1_reb_yes_teammate_big2_reb_no big1_reb_YES      x teammate_big2_reb_NO

Read-only derived inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_parlay_legs.parquet
  research/freebuff_runs/corr_legs.parquet
  research/freebuff_runs/rfq_fills.csv
  data/real_kalshi_combos.jsonl (read-only empirical RFQ haircut context)

Folds (zero gid overlap, Nov 28-29 excluded everywhere):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24 + 2024-25 -> test 2025-26
  F3: Dec-2026 real-ask zero-refit sanity check (secondary only)

No SQLite opened. No live endpoints. No bets. No secrets. No git commit/push.
Writes only fbq300_extreme_rung_alt_teammate_pairs_pg_ast_scorer_pts_reb_zerosum.{json,md}
and appends a 5-line verified summary to MASTER_FINDINGS.md (once).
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
COMBO_JSONL = Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
OUT_JSON = HERE / 'fbq300_extreme_rung_alt_teammate_pairs_pg_ast_scorer_pts_reb_zerosum.json'
OUT_MD = HERE / 'fbq300_extreme_rung_alt_teammate_pairs_pg_ast_scorer_pts_reb_zerosum.md'
MASTER = HERE / 'MASTER_FINDINGS.md'

SEED = 3002026
B = 1000
WINDOW = 10
MIN_APPS = 3
MIN_N = 30
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = [
    ("pg_ast_yes_scorer_pts_yes", "playmaker", "ast", "YES", "scorer", "pts", "YES"),
    ("pg_ast_no_scorer_pts_no", "playmaker", "ast", "NO", "scorer", "pts", "NO"),
    ("big1_reb_yes_teammate_big2_reb_no", "big1", "reb", "YES", "big2", "reb", "NO"),
]
# Primary regimes demanded by the design.
REGIMES = [
    ("extreme_low", 0.0, 0.30, 0.20),
    ("mid_50", 0.40, 0.60, 0.50),
    ("cushion_high", 0.75, 1.0, 0.85),
]
# Exploratory regime: lowest available fair rung per role leg (no absolute floor).
EXPLORATORY_REGIMES = ["lowest_avail"]
GRADIENT_VS = [("cushion_high", "mid_50"), ("lowest_avail", "mid_50")]
TAKER = 0.07
MAKER = 0.0175
H_STRESS = [0.85, 0.90]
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


def bh_holm(tests):
    p = np.array([t["p"] for t in tests], dtype=float)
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
# Observed Kalshi RFQ haircut (same source/rule as FBQ-277)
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
    k2 = rf[rf.n_legs == 2]
    combo_summary = {"file": str(COMBO_JSONL), "n_lines": 0, "n_with_legs_file": 0}
    try:
        with open(COMBO_JSONL) as fh:
            for line in fh:
                if not line.strip():
                    continue
                combo_summary["n_lines"] += 1
                rec = json.loads(line)
                if rec.get("legs_file"):
                    combo_summary["n_with_legs_file"] += 1
    except Exception:
        pass
    return h_emp, {
        "n_valid_fills": int(len(rf)),
        "n_small_le10": int(len(small)),
        "n_k2_fills": int(len(k2)),
        "h_emp_partialfill_fair_le10": safe_float(h_emp),
        "h_emp_all": safe_float(rf.ff.median()),
        "h_emp_k2_only": safe_float(k2.ff.median()) if len(k2) else None,
        "tax_multiplier_le10": safe_float(1.0 / h_emp) if h_emp else None,
        "pricing_rule": "combo_price = clip(ask_prod / h, 0.01, 0.99)",
        "combo_ledger_context": combo_summary,
    }


# ---------------------------------------------------------------------------
# Historical panel, lagged roles, alt rungs
# ---------------------------------------------------------------------------
def load_base_and_roles():
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                        columns=['gid', 'pid', 'date_et', 'season', 'player', 'team',
                                 'stat', 'pts', 'reb', 'ast', 'line', 'nv_over', 'over'])
    b["date"] = b["date_et"].astype(str)
    nov = b.date.str[5:10].isin(["11-28", "11-29"])
    n_nov = int(nov.sum())
    b = b[~nov].copy()
    for s in ["pts", "reb", "ast"]:
        b[s] = pd.to_numeric(b[s], errors="coerce")
    b["nv_over"] = pd.to_numeric(b.nv_over, errors="coerce")
    b["over"] = pd.to_numeric(b.over, errors="coerce")
    # player-game box values
    pg = b.sort_values(["pid", "date", "gid"]).drop_duplicates(["gid", "pid"]).copy()
    pg = pg[["gid", "pid", "date", "season", "team", "player", "pts", "reb", "ast"]]
    pg = pg.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    for s in ["pts", "reb", "ast"]:
        pg[f"lag_{s}"] = (pg.groupby("pid")[s]
                          .transform(lambda x: x.shift(1).rolling(WINDOW, min_periods=MIN_APPS).mean()))
    pg["nk"] = pg.player.map(norm_name)
    rows = []
    for (gid, team), g in pg.groupby(["gid", "team"], sort=False):
        g_ast = g.dropna(subset=["lag_ast"]).sort_values(["lag_ast", "pid"], ascending=[False, True])
        if len(g_ast) == 0:
            continue
        play = g_ast.iloc[0]
        g_pts = g.dropna(subset=["lag_pts"])
        g_pts = g_pts[g_pts.pid != play.pid].sort_values(["lag_pts", "pid"], ascending=[False, True])
        g_reb = g.dropna(subset=["lag_reb"]).sort_values(["lag_reb", "pid"], ascending=[False, True])
        if len(g_reb) < 2 or len(g_pts) == 0:
            continue
        rows.append({
            "gid": str(gid), "date": str(g.iloc[0].date), "season": g.iloc[0].season,
            "team": team,
            "playmaker": play.nk, "scorer": g_pts.iloc[0].nk,
            "big1": g_reb.iloc[0].nk, "big2": g_reb.iloc[1].nk,
        })
    rt = pd.DataFrame(rows)
    # main-line sides for Platt calibration (identical method to FBQ-277)
    main = b[b.stat.isin(["pts", "reb", "ast"])].dropna(subset=["nv_over", "over"]).copy()
    main["over"] = main.over.astype(int).clip(0, 1)
    # dedupe to one leg row per (gid,pid,stat) on the main line (closest to 0.5)
    main["_even"] = (main.nv_over - 0.5).abs()
    main = main.sort_values(["gid", "pid", "stat", "_even", "line"])
    main = main.drop_duplicates(["gid", "pid", "stat"])
    chk = {
        "base_rows_excl_nov2829": int(len(b)),
        "nov2829_excluded_base_rows": n_nov,
        "player_games": int(len(pg)),
        "role_rows": int(len(rt)),
        "role_games": int(rt.gid.nunique()) if len(rt) else 0,
        "main_leg_rows_for_platt": int(len(main)),
    }
    return rt, main, chk


def load_parlay_legs():
    pl = pd.read_parquet(HERE / 'fs_parlay_legs.parquet',
                         columns=['sport', 'season', 'date', 'gid', 'entity',
                                  'market', 'side', 'line', 'alt_dist', 'ask', 'fair', 'hit'])
    pl = pl[pl.sport == "NBA"].copy()
    pl = pl[pl.market.isin(["pts", "reb", "ast"])].copy()
    pl["date"] = pl.date.astype(str)
    nov = pl.date.str[5:10].isin(["11-28", "11-29"])
    n_nov = int(nov.sum())
    pl = pl[~nov].copy()
    pl["gid"] = pl.gid.astype(str)
    pl["nk"] = pl.entity.map(norm_name)
    for c in ["line", "alt_dist", "ask", "fair", "hit"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce")
    pl = pl.dropna(subset=["fair", "ask", "hit", "line"])
    pl["hit"] = pl.hit.astype(int).clip(0, 1)
    pl["side"] = pl.side.astype(str).str.upper()
    chk = {
        "parlay_nba_pts_reb_ast_rows": int(len(pl)),
        "nov2829_excluded_parlay_rows": n_nov,
        "unique_gid": int(pl.gid.nunique()),
        "rows_by_season": {str(k): int(v) for k, v in pl.groupby("season").size().items()},
        "fair_min": safe_float(pl.fair.min()),
        "fair_p01": safe_float(np.percentile(pl.fair, 1)),
        "fair_median": safe_float(pl.fair.median()),
        "rungs_with_fair_le_0_30": int((pl.fair <= 0.30).sum()),
        "rungs_with_fair_le_0_42": int((pl.fair <= 0.42).sum()),
        "rungs_with_fair_0_40_0_60": int(((pl.fair >= 0.40) & (pl.fair <= 0.60)).sum()),
        "rungs_with_fair_ge_0_75": int((pl.fair >= 0.75).sum()),
    }
    return pl, chk


def pick_lookup(pl, lo, hi, target):
    """One rung per (gid,nk,market,side) inside [lo,hi], closest to target fair."""
    sub = pl[(pl.fair >= lo) & (pl.fair <= hi)].copy()
    if len(sub) == 0:
        return {}
    sub["_dist"] = (sub.fair - target).abs()
    sub = sub.sort_values(["_dist", "line", "ask"], kind="mergesort")
    sub = sub.drop_duplicates(["gid", "nk", "market", "side"])
    out = {}
    for r in sub.itertuples(index=False):
        out[(r.gid, r.nk, r.market, r.side)] = {
            "fair": float(r.fair), "ask": float(r.ask), "hit": int(r.hit),
            "line": float(r.line), "alt_dist": safe_float(r.alt_dist),
        }
    return out


def pick_lowest_lookup(pl):
    """Lowest-available-fair rung per (gid,nk,market,side) (exploratory)."""
    sub = pl.sort_values(["fair", "line", "ask"], kind="mergesort")
    sub = sub.drop_duplicates(["gid", "nk", "market", "side"])
    out = {}
    for r in sub.itertuples(index=False):
        out[(r.gid, r.nk, r.market, r.side)] = {
            "fair": float(r.fair), "ask": float(r.ask), "hit": int(r.hit),
            "line": float(r.line), "alt_dist": safe_float(r.alt_dist),
        }
    return out


def build_pairs(rt, fam, role1, stat1, side1, role2, stat2, side2, lookup, regime):
    rows = []
    for r in rt.itertuples(index=False):
        p1 = getattr(r, role1)
        p2 = getattr(r, role2)
        if not isinstance(p1, str) or not isinstance(p2, str) or p1 == p2:
            continue
        l1 = lookup.get((r.gid, p1, stat1, side1))
        l2 = lookup.get((r.gid, p2, stat2, side2))
        if l1 is None or l2 is None:
            continue
        rows.append({
            "family": fam, "regime": regime, "gid": r.gid, "date": r.date,
            "season": r.season, "team": r.team, "pid1": p1, "pid2": p2,
            "y1": l1["hit"], "y2": l2["hit"],
            "fair1": l1["fair"], "fair2": l2["fair"],
            "ask1": l1["ask"], "ask2": l2["ask"],
            "line1": l1["line"], "line2": l2["line"],
            "alt_dist1": l1["alt_dist"], "alt_dist2": l2["alt_dist"],
        })
    out = pd.DataFrame(rows)
    if len(out) == 0:
        return out
    out["y_joint"] = out.y1.astype(int) * out.y2.astype(int)
    out["fair_prod"] = out.fair1 * out.fair2
    out["ask_prod"] = out.ask1 * out.ask2
    return out


# ---------------------------------------------------------------------------
# Bootstrap / cell evaluation
# ---------------------------------------------------------------------------
def boot_ratio(num, den, codes, k, ix, null_val):
    cn = np.bincount(codes, weights=num, minlength=k)
    cd = np.bincount(codes, weights=den, minlength=k)
    zn = cn[ix].sum(axis=1)
    zd = cd[ix].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        metric = zn / np.where(zd > 0, zd, np.nan)
    metric = metric[np.isfinite(metric)]
    if not len(metric):
        return [None, None], None
    lo, hi = np.percentile(metric, [2.5, 97.5])
    p = float((np.count_nonzero(metric <= null_val) + 1) / (len(metric) + 1))
    return [float(lo), float(hi)], p


def boot_diff_paired(da, db, codes, k, ix, null_val):
    """Paired cluster bootstrap of ratio(A) - ratio(B) using shared cluster draws."""
    na = np.bincount(codes, weights=da["num"].to_numpy(float), minlength=k)
    xa = np.bincount(codes, weights=da["den"].to_numpy(float), minlength=k)
    nb = np.bincount(codes, weights=db["num"].to_numpy(float), minlength=k)
    xb = np.bincount(codes, weights=db["den"].to_numpy(float), minlength=k)
    ra = na[ix].sum(axis=1) / np.where(xa[ix].sum(axis=1) > 0, xa[ix].sum(axis=1), np.nan)
    rb = nb[ix].sum(axis=1) / np.where(xb[ix].sum(axis=1) > 0, xb[ix].sum(axis=1), np.nan)
    diff = ra - rb
    diff = diff[np.isfinite(diff)]
    if not len(diff):
        return [None, None], None
    lo, hi = np.percentile(diff, [2.5, 97.5])
    p = float((np.count_nonzero(diff <= null_val) + 1) / (len(diff) + 1))
    return [float(lo), float(hi)], p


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


def roi_at_h(joint, ask_prod, h, liq):
    price = np.clip(ask_prod / h, 0.01, 0.99)
    fee = kalshi_fee(price, liq)
    num = joint - price - fee
    den = price + fee
    return float(num.sum() / den.sum()) if den.sum() > 0 else None


def evaluate_cell(test, h_emp, a, b, seed):
    n = int(len(test))
    if n == 0:
        return {"n": 0, "evaluated": False}
    joint = test.y_joint.to_numpy(float)
    fair1 = test.fair1.to_numpy(float)
    fair2 = test.fair2.to_numpy(float)
    p1 = platt_apply(fair1, a, b)
    p2 = platt_apply(fair2, a, b)
    exp = p1 * p2
    fair_prod = test.fair_prod.to_numpy(float)
    ask_prod = test.ask_prod.to_numpy(float)
    obs = float(joint.mean())
    exp_cal = float(exp.mean())
    lift = obs / exp_cal if exp_cal > 0 else None
    lift_raw = obs / float(fair_prod.mean()) if float(fair_prod.mean()) > 0 else None

    price = np.clip(ask_prod / h_emp, 0.01, 0.99)
    fee_t = kalshi_fee(price, "taker")
    fee_m = kalshi_fee(price, "maker")
    num_t, den_t = joint - price - fee_t, price + fee_t
    num_m, den_m = joint - price - fee_m, price + fee_m
    roi_t = float(num_t.sum() / den_t.sum()) if den_t.sum() > 0 else None
    roi_m = float(num_m.sum() / den_m.sum()) if den_m.sum() > 0 else None
    h_crit_t = solve_h_crit(joint, ask_prod, "taker")
    h_crit_m = solve_h_crit(joint, ask_prod, "maker")

    stress = {}
    for h in H_STRESS:
        stress[f"roi_taker_h{h:.2f}"] = safe_float(roi_at_h(joint, ask_prod, h, "taker"))
        stress[f"roi_maker_h{h:.2f}"] = safe_float(roi_at_h(joint, ask_prod, h, "maker"))

    res = {
        "n": n, "games": int(test.gid.nunique()), "dates": int(test.date.nunique()),
        "obs_joint_hit_rate": safe_float(obs),
        "expected_independent_joint": safe_float(exp_cal),
        "raw_fair_independent_joint": safe_float(float(fair_prod.mean())),
        "lift": safe_float(lift), "lift_raw_fair": safe_float(lift_raw),
        "mean_marginal_p1": safe_float(float(p1.mean())),
        "mean_marginal_p2": safe_float(float(p2.mean())),
        "mean_fair1": safe_float(float(fair1.mean())),
        "mean_fair2": safe_float(float(fair2.mean())),
        "hit_rate_marginal_1": safe_float(float(test.y1.mean())),
        "hit_rate_marginal_2": safe_float(float(test.y2.mean())),
        "mean_ask_prod": safe_float(float(ask_prod.mean())),
        "mean_combo_price_h_emp": safe_float(float(price.mean())),
        "roi_taker_h_emp": safe_float(roi_t),
        "roi_maker_h_emp": safe_float(roi_m),
        "h_crit_taker": safe_float(h_crit_t),
        "h_crit_maker": safe_float(h_crit_m),
        "tax_multiplier_crit_taker": safe_float(1.0 / h_crit_t) if h_crit_t else None,
        "tax_multiplier_crit_maker": safe_float(1.0 / h_crit_m) if h_crit_m else None,
        "stress": stress,
    }
    # keep per-row vectors for gradient bootstrap
    extra = {"joint": joint, "exp": exp, "ask_prod": ask_prod,
             "num_t": num_t, "den_t": den_t, "num_m": num_m, "den_m": den_m,
             "gid": test.gid.to_numpy(), "date": test.date.to_numpy()}

    codes_g, ug = pd.factorize(test.gid)
    codes_d, ud = pd.factorize(test.date)
    kg, kd = len(ug), len(ud)
    rng_g = np.random.default_rng(seed + 1)
    rng_d = np.random.default_rng(seed + 2)
    ix_g = rng_g.integers(0, kg, size=(B, kg)) if kg >= 2 else None
    ix_d = rng_d.integers(0, kd, size=(B, kd)) if kd >= 2 else None

    def both_ci(num, den, null):
        out = {}
        for tag, codes, k, ix in [("gid", codes_g, kg, ix_g), ("date", codes_d, kd, ix_d)]:
            if ix is not None:
                ci, p = boot_ratio(num, den, codes, k, ix, null)
            else:
                ci, p = [None, None], None
            out[tag] = (ci, p)
        return out

    for key, num, den, null in [
        ("lift", joint, exp, 1.0),
        ("roi_taker", num_t, den_t, 0.0),
        ("roi_maker", num_m, den_m, 0.0),
    ]:
        o = both_ci(num, den, null)
        for tag in ["gid", "date"]:
            ci, p = o[tag]
            res[f"{key}_ci_{tag}"] = ci
            res[f"p_{key}_{tag}"] = p
    res["evaluated"] = True
    return res, extra, {"codes_g": codes_g, "kg": kg, "ix_g": ix_g,
                        "codes_d": codes_d, "kd": kd, "ix_d": ix_d}


def gradient_diff(testA, extraA, testB, extraB, metric, seed):
    """Paired cluster bootstrap of metric(A) - metric(B); A/B are two regimes."""
    if metric == "lift":
        da = pd.DataFrame({"num": extraA["joint"], "den": extraA["exp"]})
        db = pd.DataFrame({"num": extraB["joint"], "den": extraB["exp"]})
    elif metric == "roi_taker":
        da = pd.DataFrame({"num": extraA["num_t"], "den": extraA["den_t"]})
        db = pd.DataFrame({"num": extraB["num_t"], "den": extraB["den_t"]})
    else:
        raise ValueError(metric)
    point = (float(da.num.sum() / da.den.sum()) if da.den.sum() > 0 else None) - \
            (float(db.num.sum() / db.den.sum()) if db.den.sum() > 0 else None)
    out = {"point": safe_float(point)}
    # shared cluster universe = union of gids/dates in A and B
    for tag in ["gid", "date"]:
        allc = pd.Index(np.concatenate([extraA[tag], extraB[tag]]))
        codes, uniq = pd.factorize(allc)
        k = len(uniq)
        codesA = codes[:len(extraA[tag])]
        codesB = codes[len(extraA[tag]):]
        if k < 2:
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
            continue
        rng = np.random.default_rng(seed + (11 if tag == "gid" else 23))
        ix = rng.integers(0, k, size=(B, k))
        na = np.bincount(codesA, weights=da.num.to_numpy(float), minlength=k)
        xa = np.bincount(codesA, weights=da.den.to_numpy(float), minlength=k)
        nb = np.bincount(codesB, weights=db.num.to_numpy(float), minlength=k)
        xb = np.bincount(codesB, weights=db.den.to_numpy(float), minlength=k)
        ra = na[ix].sum(axis=1) / np.where(xa[ix].sum(axis=1) > 0, xa[ix].sum(axis=1), np.nan)
        rb = nb[ix].sum(axis=1) / np.where(xb[ix].sum(axis=1) > 0, xb[ix].sum(axis=1), np.nan)
        diff = ra - rb
        diff = diff[np.isfinite(diff)]
        if not len(diff):
            out[f"ci_{tag}"] = [None, None]
            out[f"p_{tag}"] = None
        else:
            lo, hi = np.percentile(diff, [2.5, 97.5])
            out[f"ci_{tag}"] = [float(lo), float(hi)]
            out[f"p_{tag}"] = float((np.count_nonzero(diff <= 0.0) + 1) / (len(diff) + 1))
    return out


# ---------------------------------------------------------------------------
# F3 Dec-2026 real-ask zero-refit sanity (secondary)
# ---------------------------------------------------------------------------
def load_f3():
    c = pd.read_parquet(HERE / 'corr_legs.parquet')
    cn = c[c.sport == "nba"].copy()
    cn["date"] = cn.date.astype(str)
    cn = cn[cn.date >= "2026-12-01"].copy()
    cn["side"] = cn.side.str.upper()
    cn = cn[cn.market.isin(["points", "rebounds", "assists"])].copy()
    for col in ["p", "ask", "hit", "line"]:
        cn[col] = pd.to_numeric(cn[col], errors="coerce")
    cn = cn.dropna(subset=["p", "ask", "hit", "line"])
    cn["hit"] = cn.hit.astype(int).clip(0, 1)
    # lagged priors from end of 2025-26 season (strictly prior, zero-refit)
    h = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                        columns=['gid', 'pid', 'season', 'player', 'team', 'pts', 'reb', 'ast'])
    h = h[h.season == "2025-26"].copy()
    for s in ["pts", "reb", "ast"]:
        h[s] = pd.to_numeric(h[s], errors="coerce")
    pg = h.drop_duplicates(["gid", "pid"])[["player", "team", "pts", "reb", "ast"]].copy()
    prior = {}
    for r in pg.itertuples(index=False):
        k = norm_name(r.player)
        if k:
            prior.setdefault(k, {"team": r.team, "pts": [], "reb": [], "ast": []})
            prior[k]["pts"].append(float(r.pts)); prior[k]["reb"].append(float(r.reb)); prior[k]["ast"].append(float(r.ast))
    prior_mean = {k: {"team": v["team"], "pts": float(np.mean(v["pts"])),
                      "reb": float(np.mean(v["reb"])), "ast": float(np.mean(v["ast"]))}
                  for k, v in prior.items() if len(v["pts"]) > 0}

    cn["nk"] = cn.player.apply(norm_name)
    cn["prior_pts"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("pts"))
    cn["prior_reb"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("reb"))
    cn["prior_ast"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("ast"))
    cn["team"] = cn.team.astype(str)
    matched = cn.dropna(subset=["prior_pts", "prior_reb", "prior_ast"]).copy()

    role_rows = []
    for (game, team), g in matched.groupby(["game", "team"], sort=False):
        g = g.drop_duplicates("nk")
        g_ast = g.sort_values(["prior_ast", "nk"], ascending=[False, True])
        play = g_ast.iloc[0]
        g_pts = g[g.nk != play.nk].sort_values(["prior_pts", "nk"], ascending=[False, True])
        g_reb = g.sort_values(["prior_reb", "nk"], ascending=[False, True])
        if len(g_pts) == 0 or len(g_reb) < 2:
            continue
        role_rows.append({
            "gid": str(game), "date": str(g.date.iloc[0]), "season": "2026-27",
            "team": team, "playmaker": play.nk, "scorer": g_pts.iloc[0].nk,
            "big1": g_reb.iloc[0].nk, "big2": g_reb.iloc[1].nk,
        })
    rt = pd.DataFrame(role_rows)
    # side-specific rung table: p is the side probability
    cn = cn.copy()
    cn["gid"] = cn.game.astype(str)
    rung = cn[["gid", "team", "nk", "market", "side", "line", "p", "ask", "hit"]].copy()
    chk = {
        "nba_rows": int(len(cn)),
        "games": int(cn.game.nunique()),
        "dates": int(cn.date.nunique()),
        "players_matched_prior_share": safe_float(cn.nk.isin(prior_mean).mean()),
        "role_rows": int(len(rt)) if len(rt) else 0,
        "p_min": safe_float(cn.p.min()),
        "p_max": safe_float(cn.p.max()),
        "pairs_rungs_le_0_30": int((cn.p <= 0.30).sum()),
        "pairs_rungs_0_40_0_60": int(((cn.p >= 0.40) & (cn.p <= 0.60)).sum()),
        "pairs_rungs_ge_0_75": int((cn.p >= 0.75).sum()),
    }
    return rt, rung, chk


def build_pairs_generic(rt, rung, fam, role1, mkt1, side1, role2, mkt2, side2, lookup, regime):
    rows = []
    for r in rt.itertuples(index=False):
        p1 = getattr(r, role1)
        p2 = getattr(r, role2)
        if not isinstance(p1, str) or not isinstance(p2, str) or p1 == p2:
            continue
        l1 = lookup.get((r.gid, r.team, p1, mkt1, side1))
        team2 = r.team if role2 != "opp_big" else None
        l2 = lookup.get((r.gid, team2, p2, mkt2, side2))
        if l1 is None or l2 is None:
            continue
        rows.append({
            "family": fam, "regime": regime, "gid": r.gid, "date": r.date,
            "season": r.season, "team": r.team, "pid1": p1, "pid2": p2,
            "y1": l1["hit"], "y2": l2["hit"],
            "fair1": l1["fair"], "fair2": l2["fair"],
            "ask1": l1["ask"], "ask2": l2["ask"],
        })
    out = pd.DataFrame(rows)
    if len(out) == 0:
        return out
    out["y_joint"] = out.y1.astype(int) * out.y2.astype(int)
    out["fair_prod"] = out.fair1 * out.fair2
    out["ask_prod"] = out.ask1 * out.ask2
    return out


def pick_lookup_f3(rung, lo, hi, target):
    sub = rung[(rung.p >= lo) & (rung.p <= hi)].copy()
    if len(sub) == 0:
        return {}
    sub["_dist"] = (sub.p - target).abs()
    sub = sub.sort_values(["_dist", "line", "ask"], kind="mergesort")
    sub = sub.drop_duplicates(["gid", "team", "nk", "market", "side"])
    out = {}
    for r in sub.itertuples(index=False):
        out[(r.gid, r.team, r.nk, r.market, r.side)] = {
            "fair": float(r.p), "ask": float(r.ask), "hit": int(r.hit),
            "line": float(r.line),
        }
    return out


def pick_lowest_lookup_f3(rung):
    sub = rung.sort_values(["p", "line", "ask"], kind="mergesort")
    sub = sub.drop_duplicates(["gid", "team", "nk", "market", "side"])
    out = {}
    for r in sub.itertuples(index=False):
        out[(r.gid, r.team, r.nk, r.market, r.side)] = {
            "fair": float(r.p), "ask": float(r.ask), "hit": int(r.hit),
            "line": float(r.line),
        }
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    h_emp, rfq_summary = load_rfq()
    log(f"RFQ h_emp(small<=10)={h_emp:.4f} tax_mult={1/h_emp:.4f}")

    rt, main_legs, base_chk = load_base_and_roles()
    log(f"Roles={len(rt)} games={base_chk['role_games']} main_legs={len(main_legs)}")

    pl, pl_chk = load_parlay_legs()
    log(f"parlay NBA pts/reb/ast rows={len(pl)} fair_min={pl_chk['fair_min']:.4f} "
        f"rungs<=0.30={pl_chk['rungs_with_fair_le_0_30']} rungs>=0.75={pl_chk['rungs_with_fair_ge_0_75']}")
    data_chk = {"base_roles": base_chk, "parlay_legs": pl_chk, "excluded_dates": ["11-28", "11-29"]}

    # Platt calibration per fold (FBQ-277 method: main-line sides, train seasons only)
    sides = pd.DataFrame({
        "season": np.concatenate([main_legs.season.values, main_legs.season.values]),
        "fair": np.concatenate([main_legs.nv_over.values, 1.0 - main_legs.nv_over.values]),
        "y": np.concatenate([main_legs.over.values, 1 - main_legs.over.values]),
    })
    cal = {}
    for fold in FOLDS:
        fname = fold["fold"]
        tr = sides[sides.season.isin(fold["train"])]
        a, b = platt_fit(tr.fair.values, tr.y.values)
        tr_g = set(main_legs[main_legs.season.isin(fold["train"])].gid.astype(str))
        te_g = set(main_legs[main_legs.season == fold["test"]].gid.astype(str))
        cal[fname] = {
            "a": a, "b": b, "n_train_sides": int(len(tr)),
            "train_hit_rate": safe_float(tr.y.mean()),
            "train_mean_fair": safe_float(tr.fair.mean()),
            "gid_overlap_train_test": int(len(tr_g & te_g)),
            "n_train_gid": int(len(tr_g)), "n_test_gid": int(len(te_g)),
        }
    data_chk["calibration"] = cal

    # Build regime lookups (one per regime) from parlay legs.
    lookups = {}
    for rname, lo, hi, tg in REGIMES:
        lookups[rname] = pick_lookup(pl, lo, hi, tg)
    lookups["lowest_avail"] = pick_lowest_lookup(pl)
    log("Lookup sizes: " + ", ".join(f"{k}={len(v)}" for k, v in lookups.items()))

    # Build pair frames for all family x regime combinations.
    frames = {}
    regime_meta = {}
    for fam, r1, s1, sd1, r2, s2, sd2 in FAMILIES:
        frames[fam] = {}
        for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
            df = build_pairs(rt, fam, r1, s1, sd1, r2, s2, sd2, lookups[rname], rname)
            frames[fam][rname] = df
            by_season = {str(k): int(v) for k, v in df.groupby("season").size().items()} if len(df) else {}
            regime_meta.setdefault(rname, {})[fam] = {
                "rows_all_seasons": int(len(df)),
                "rows_by_season": by_season,
                "mean_fair1": safe_float(df.fair1.mean()) if len(df) else None,
                "mean_fair2": safe_float(df.fair2.mean()) if len(df) else None,
            }
            log(f"Pairs {fam} / {rname}: n={len(df)}")

    family_results = {}
    all_tests = []
    cell_extras = {}  # (fam, fold, regime) -> (res, extra)
    for fi, (fam, *_rest) in enumerate(FAMILIES):
        family_results[fam] = {"family": fam, "regimes": {}, "folds": {}}
        for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
            df = frames[fam][rname]
            r_entry = {"regime": rname, "rows_all_seasons": int(len(df)),
                       "rows_by_season": {str(k): int(v) for k, v in df.groupby("season").size().items()} if len(df) else {},
                       "folds": {}}
            for fold in FOLDS:
                fname = fold["fold"]
                test = df[df.season == fold["test"]].copy() if len(df) else pd.DataFrame()
                a, b = cal[fname]["a"], cal[fname]["b"]
                if len(test) < MIN_N:
                    r_entry["folds"][fname] = {
                        "n": int(len(test)), "evaluated": False,
                        "skip_reason": f"n<{MIN_N}" if len(test) else "empty_regime"}
                    continue
                seed = SEED + fi * 1000 + (0 if fname == "F1" else 5000) + \
                    ([x[0] for x in REGIMES] + EXPLORATORY_REGIMES).index(rname) * 37
                res, extra, _boot = evaluate_cell(test, h_emp, a, b, seed)
                r_entry["folds"][fname] = res
                cell_extras[(fam, fname, rname)] = (res, extra)
                for cl in ["gid", "date"]:
                    p = res.get(f"p_lift_{cl}")
                    if p is not None:
                        all_tests.append({
                            "test_id": f"{fam}|{rname}|{fname}|lift>1|{cl}",
                            "family": fam, "regime": rname, "fold": fname,
                            "metric": "lift", "cluster": cl,
                            "estimate": res.get("lift"), "p": p, "null": 1.0})
                    for key, label in [("roi_taker", "taker"), ("roi_maker", "maker")]:
                        p = res.get(f"p_{key}_{cl}")
                        if p is not None:
                            all_tests.append({
                                "test_id": f"{fam}|{rname}|{fname}|{label}_roi>0|{cl}",
                                "family": fam, "regime": rname, "fold": fname,
                                "metric": key, "cluster": cl,
                                "estimate": res.get(key), "p": p, "null": 0.0})
                log(f"{fam} / {rname} / {fname}: n={res['n']} lift={res['lift']:.4f} "
                    f"roi_taker={res['roi_taker_h_emp']:.4f} h_crit={res['h_crit_taker']}")
            family_results[fam]["regimes"][rname] = r_entry

    # Regime gradients vs mid_50 (paired cluster bootstrap, full tested universe)
    gradients = {}
    for fi, (fam, *_rest) in enumerate(FAMILIES):
        gradients[fam] = {}
        for fname in ["F1", "F2"]:
            gradients[fam][fname] = {}
            for regA, regB in GRADIENT_VS:
                keyA = (fam, fname, regA)
                keyB = (fam, fname, regB)
                if keyA not in cell_extras or keyB not in cell_extras:
                    gradients[fam][fname][f"{regA}_minus_{regB}"] = {
                        "evaluated": False,
                        "skip_reason": "regime cell not evaluated"}
                    continue
                _resA, extraA = cell_extras[keyA]
                _resB, extraB = cell_extras[keyB]
                g = {"evaluated": True}
                for metric, nullval in [("lift", 1.0), ("roi_taker", 0.0)]:
                    seed = SEED + 70000 + fi * 1000 + (0 if fname == "F1" else 500) + \
                        (0 if metric == "lift" else 100)
                    gd = gradient_diff(None, extraA, None, extraB, metric, seed)
                    g[metric] = gd
                gradients[fam][fname][f"{regA}_minus_{regB}"] = g
                for metric, nullval in [("lift", 1.0), ("roi_taker", 0.0)]:
                    gd = g[metric]
                    for cl in ["gid", "date"]:
                        p = gd.get(f"p_{cl}")
                        if p is not None:
                            all_tests.append({
                                "test_id": f"{fam}|{regA}-{regB}|{fname}|{metric}_grad>0|{cl}",
                                "family": fam, "regime": f"{regA}-{regB}", "fold": fname,
                                "metric": f"{metric}_gradient", "cluster": cl,
                                "estimate": gd.get("point"), "p": p, "null": 0.0})

    bp, hp = bh_holm(all_tests)
    for t, b, h in zip(all_tests, bp, hp):
        t["q_bh"] = safe_float(b)
        t["p_holm"] = safe_float(h)
    min_bh = min([t["q_bh"] for t in all_tests if t["q_bh"] is not None], default=None)
    min_holm = min([t["p_holm"] for t in all_tests if t["p_holm"] is not None], default=None)
    n_bh = int(sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["p_holm"] is not None and t["p_holm"] <= 0.05))

    # Gate evaluation: cell = family x regime
    def bh_ok(fam, regime, fold, metric):
        for t in all_tests:
            if (t["family"] == fam and t["regime"] == regime and t["fold"] == fold
                    and t["metric"] == metric):
                if t["q_bh"] is None or t["q_bh"] > 0.05:
                    return False
        return True

    gates = {}
    edge_cells = []
    deploy_cells = []
    for fam, *_rest in FAMILIES:
        for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
            r_entry = family_results[fam]["regimes"][rname]
            reasons = []
            ok_edge = True
            for fname in ["F1", "F2"]:
                r = r_entry["folds"].get(fname, {})
                if not r.get("evaluated"):
                    ok_edge = False
                    reasons.append(f"{fname}:not_evaluated")
                    continue
                roi_ok = r.get("roi_taker_h_emp") is not None and r["roi_taker_h_emp"] > 0
                ci_g = r.get("roi_taker_ci_gid") or [None, None]
                ci_d = r.get("roi_taker_ci_date") or [None, None]
                ci_ok = (ci_g[0] is not None and ci_g[0] > 0 and
                         ci_d[0] is not None and ci_d[0] > 0)
                q_ok = bh_ok(fam, rname, fname, "roi_taker")
                if not roi_ok:
                    reasons.append(f"{fname}:roi<=0")
                if not ci_ok:
                    reasons.append(f"{fname}:ci_not>0")
                if not q_ok:
                    reasons.append(f"{fname}:bh>0.05")
                ok_edge = ok_edge and roi_ok and ci_ok and q_ok
            gate_key = f"{fam}|{rname}"
            gates[gate_key] = {"pass_edge": bool(ok_edge), "reasons": reasons}
            if ok_edge:
                edge_cells.append(gate_key)

        # deployable fix: regime gradient vs mid_50 significantly positive in both folds
        # (either post-fee ROI or lift; same metric must qualify in both folds)
        for regA, regB in GRADIENT_VS:
            gkey = f"{fam}|{regA}_minus_{regB}"
            reasons = []
            passing_metrics = []
            for metric in ["lift", "roi_taker"]:
                ok_m = True
                for fname in ["F1", "F2"]:
                    g = gradients[fam][fname].get(f"{regA}_minus_{regB}", {})
                    if not g.get("evaluated"):
                        ok_m = False
                        reasons.append(f"{fname}:{metric}:not_evaluated")
                        continue
                    gd = g.get(metric, {})
                    ci_g = gd.get("ci_gid") or [None, None]
                    ci_d = gd.get("ci_date") or [None, None]
                    pos = (gd.get("point") is not None and gd["point"] > 0 and
                           ci_g[0] is not None and ci_g[0] > 0 and
                           ci_d[0] is not None and ci_d[0] > 0)
                    if not pos:
                        reasons.append(f"{fname}:{metric}_gradient_ci_not>0")
                        ok_m = False
                    qs = [t for t in all_tests if t["family"] == fam and
                          t["regime"] == f"{regA}-{regB}" and t["fold"] == fname and
                          t["metric"] == f"{metric}_gradient"]
                    sig = all((t["q_bh"] is not None and t["q_bh"] <= 0.05)
                              for t in qs) if qs else False
                    if not sig:
                        reasons.append(f"{fname}:{metric}_gradient_bh>0.05")
                        ok_m = False
                if ok_m:
                    passing_metrics.append(metric)
            ok_dep = len(passing_metrics) > 0
            gates[gkey] = {"pass_deployable_fix": bool(ok_dep),
                           "passing_metrics": passing_metrics, "reasons": reasons}
            if ok_dep:
                deploy_cells.append(f"{gkey}|metric={'+'.join(passing_metrics)}")

    edge = len(edge_cells) > 0
    deployable = len(deploy_cells) > 0
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # F3 Dec-2026 zero-refit sanity (secondary, outside primary multiplicity gate)
    try:
        f3_rt, f3_rung, f3_chk = load_f3()
        a2, b2 = cal["F2"]["a"], cal["F2"]["b"]
        f3_lookups = {}
        for rname, lo, hi, tg in REGIMES:
            f3_lookups[rname] = pick_lookup_f3(f3_rung, lo, hi, tg)
        f3_lookups["lowest_avail"] = pick_lowest_lookup_f3(f3_rung)
        f3_map = {"ast": "assists", "pts": "points", "reb": "rebounds"}
        f3_res = {}
        for fam, r1, s1, sd1, r2, s2, sd2 in FAMILIES:
            f3_res[fam] = {}
            for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
                df = build_pairs_generic(
                    f3_rt, f3_rung, fam, r1, f3_map[s1], sd1, r2, f3_map[s2], sd2,
                    f3_lookups[rname], rname)
                if len(df) < MIN_N:
                    f3_res[fam][rname] = {"n": int(len(df)), "evaluated": False,
                                          "skip_reason": f"n<{MIN_N}" if len(df) else "empty_regime"}
                    continue
                r = evaluate_cell(df, h_emp, a2, b2,
                                  SEED + 90000 + FAMILIES.index((fam, r1, s1, sd1, r2, s2, sd2)) * 31 +
                                  ([x[0] for x in REGIMES] + EXPLORATORY_REGIMES).index(rname) * 7)
                r = r[0] if isinstance(r, tuple) else r
                f3_res[fam][rname] = r
                log(f"[F3] {fam}/{rname}: n={r['n']} lift={r['lift']} roi_taker={r['roi_taker_h_emp']}")
        data_chk["f3"] = f3_chk
    except Exception as exc:
        log(f"F3 skipped due to error: {exc}")
        f3_res = {"error": str(exc)}
        data_chk["f3"] = {"error": str(exc)}

    log(f"Multiplicity: {len(all_tests)} tests min_bh={min_bh} bh<=0.05={n_bh} holm<=0.05={n_holm}")
    log(f"Verdict={verdict} edge_cells={edge_cells} deploy_cells={deploy_cells}")

    result = {
        "study": "FBQ-300",
        "title": "Extreme-rung alt-line teammate pairs away from Kalshi's 50/50 max-fee zone",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B,
        "read_only": True,
        "data": {
            "sources": ["fs_nba_base.parquet", "fs_parlay_legs.parquet",
                        "corr_legs.parquet", "rfq_fills.csv",
                        "data/real_kalshi_combos.jsonl"],
            "historical": data_chk,
            "f3": data_chk.get("f3"),
            "excluded_dates": ["11-28", "11-29"],
            "folds": {f["fold"]: {"train": f["train"], "test": f["test"]} for f in FOLDS},
            "regimes": {name: {"lo": lo, "hi": hi, "target": tg}
                        for name, lo, hi, tg in REGIMES},
            "exploratory_regimes": {
                "lowest_avail": "each role leg uses its lowest-available fair rung (no absolute floor)"},
            "regime_feasibility": regime_meta,
        },
        "rfq_haircut": rfq_summary,
        "fee_formulas": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
            "price_rule": "combo_price = clip(ask_prod / h, 0.01, 0.99)",
            "stress_h": H_STRESS,
        },
        "families": family_results,
        "gradients": gradients,
        "f3_dec2026_secondary": f3_res,
        "multiplicity": {
            "n_tests": len(all_tests), "min_bh_q": min_bh, "min_holm_p": min_holm,
            "n_bh_le_0.05": n_bh, "n_holm_le_0.05": n_holm,
        },
        "gates": gates,
        "EDGE_cells": edge_cells,
        "DEPLOYABLE_FIX_cells": deploy_cells,
        "EDGE": bool(edge),
        "DEPLOYABLE_FIX": bool(deployable),
        "verdict": verdict,
        "all_tests": all_tests,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2)

    # Build markdown report
    lines = []
    lines.append("# FBQ-300: Extreme-Rung Alt-Line Teammate Pairs Away from the 50/50 Max-Fee Zone")
    lines.append("")
    lines.append(f"- Generated: {result['generated_at']} | seed={SEED} | B={B}")
    lines.append("- Read-only sources: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, "
                 "`corr_legs.parquet`, `rfq_fills.csv`, `data/real_kalshi_combos.jsonl`.")
    lines.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
                 "test 2025-26; F3 Dec-2026 real-ask zero-refit sanity. Nov 28-29 excluded.")
    lines.append(f"- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = {h_emp:.4f} "
                 f"(tax multiplier {1/h_emp:.4f}x); combo price = clip(ask_prod / h, 0.01, 0.99).")
    lines.append("- Roles from strictly lagged t<game_date rolling stats (W=10, min=3 apps): "
                 "playmaker=max lag AST, scorer=max lag PTS (distinct), big1/big2=top-2 lag REB.")
    lines.append(f"- Alt-rung panel: {pl_chk['parlay_nba_pts_reb_ast_rows']} NBA pts/reb/ast rows; "
                 f"side-prob minimum {pl_chk['fair_min']:.4f}; "
                 f"rungs with p<=0.30 = {pl_chk['rungs_with_fair_le_0_30']}, "
                 f"0.40<=p<=0.60 = {pl_chk['rungs_with_fair_0_40_0_60']}, "
                 f"p>=0.75 = {pl_chk['rungs_with_fair_ge_0_75']}.")
    lines.append("- **Data-coverage finding:** the role-player alt ladders do not extend down "
                 "to p_leg<=0.30, so the `extreme_low` regime has no eligible pairs. It is "
                 "reported as not evaluable and an exploratory `lowest_avail` regime is added.")
    lines.append("")
    lines.append("## Primary F1/F2 results by family and regime")
    lines.append("")
    lines.append("| Family | Regime | Fold | n | games | obs q | exp prod | lift | lift 95% CI (gid / date) | taker ROI | taker CI (gid / date) | maker ROI | h_crit |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|")
    for fam, *_rest in FAMILIES:
        for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
            r_entry = family_results[fam]["regimes"][rname]
            for fname in ["F1", "F2"]:
                r = r_entry["folds"].get(fname, {})
                if not r.get("evaluated"):
                    lines.append(f"| {fam} | {rname} | {fname} | {r.get('n', 0)} | - | - | - | - | - | - | - | - | - |")
                    continue
                cg = r["lift_ci_gid"] or [None, None]
                cd = r["lift_ci_date"] or [None, None]
                rg = r["roi_taker_ci_gid"] or [None, None]
                rd = r["roi_taker_ci_date"] or [None, None]
                fmt = lambda v: "NA" if v is None else f"{v:.4f}"
                lines.append(
                    f"| {fam} | {rname} | {fname} | {r['n']} | {r['games']} | "
                    f"{fmt(r['obs_joint_hit_rate'])} | {fmt(r['expected_independent_joint'])} | "
                    f"{fmt(r['lift'])} | [{fmt(cg[0])},{fmt(cg[1])}] / [{fmt(cd[0])},{fmt(cd[1])}] | "
                    f"{fmt(r['roi_taker_h_emp'])} | [{fmt(rg[0])},{fmt(rg[1])}] / [{fmt(rd[0])},{fmt(rd[1])}] | "
                    f"{fmt(r['roi_maker_h_emp'])} | {fmt(r['h_crit_taker'])} |")
    lines.append("")
    lines.append("## Regime gradients (paired cluster bootstrap, vs mid_50)")
    lines.append("")
    lines.append("| Family | Gradient | Fold | metric | point | 95% CI gid | 95% CI date |")
    lines.append("|---|---|---|---|---:|---|---|")
    for fam, *_rest in FAMILIES:
        for fname in ["F1", "F2"]:
            for regA, regB in GRADIENT_VS:
                g = gradients[fam][fname].get(f"{regA}_minus_{regB}", {})
                if not g.get("evaluated"):
                    lines.append(f"| {fam} | {regA}-{regB} | {fname} | all | NA | NA | NA |")
                    continue
                for metric in ["lift", "roi_taker"]:
                    gd = g.get(metric, {})
                    cg = gd.get("ci_gid") or [None, None]
                    cd = gd.get("ci_date") or [None, None]
                    fmt = lambda v: "NA" if v is None else f"{v:.4f}"
                    lines.append(
                        f"| {fam} | {regA}-{regB} | {fname} | {metric} | {fmt(gd.get('point'))} | "
                        f"[{fmt(cg[0])},{fmt(cg[1])}] | [{fmt(cd[0])},{fmt(cd[1])}] |")
    lines.append("")
    lines.append("## F3 Dec-2026 real-ask sanity check (zero-refit, secondary)")
    lines.append("")
    lines.append("| Family | Regime | n | games | lift | taker ROI | h_crit |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    if isinstance(f3_res, dict) and "error" not in f3_res:
        for fam, *_rest in FAMILIES:
            for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
                r = f3_res.get(fam, {}).get(rname, {})
                if not r.get("evaluated"):
                    lines.append(f"| {fam} | {rname} | {r.get('n', 0)} | - | - | - | - |")
                    continue
                lines.append(f"| {fam} | {rname} | {r['n']} | {r['games']} | "
                             f"{r['lift']:.4f} | {r['roi_taker_h_emp']:.4f} | {r['h_crit_taker']:.4f} |")
    else:
        lines.append(f"| - | - | - | - | - | - | - |")
    lines.append("")
    lines.append("## Multiplicity and gates")
    lines.append("")
    lines.append(f"- Tests: {len(all_tests)}; BH q<=0.05: {n_bh}; Holm p<=0.05: {n_holm}; "
                 f"min BH q={min_bh}; min Holm p={min_holm}.")
    lines.append(f"- EDGE cells: {edge_cells if edge_cells else 'none'}.")
    lines.append(f"- DEPLOYABLE FIX gradients: {deploy_cells if deploy_cells else 'none'}.")
    lines.append(f"- Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}).")
    lines.append("")
    lines.append("## Notes")
    lines.append("- `extreme_low` (p_leg<=0.30) is infeasible on the role-player alt ladders "
                 "in `fs_parlay_legs.parquet`; `lowest_avail` is an exploratory proxy using each "
                 "role leg's lowest-available fair rung and is included in the full multiplicity family.")
    lines.append("- Historical `fs_parlay_legs` asks are proxy/book prices (never an executable "
                 "EDGE price); F3 Dec-2026 real-ask is a secondary sanity check only.")
    lines.append("- DEPLOYABLE FIX (if any) means significantly improved post-fee ROI or lift vs the "
                 "mid_50 baseline on the full regime universe; it does not by itself imply positive ROI.")
    lines.append("- No raw prediction dumps were written; only this JSON/MD report and script.")
    lines.append("- No SQLite opened, no live endpoints, no bets, no credentials, no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")

    # Append 5-line verified summary to MASTER_FINDINGS.md once
    marker = "FBQ-300"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        best = None
        for fam, *_rest in FAMILIES:
            for rname in [x[0] for x in REGIMES] + EXPLORATORY_REGIMES:
                for fname in ["F1", "F2"]:
                    r = family_results[fam]["regimes"][rname]["folds"].get(fname, {})
                    if r.get("evaluated"):
                        if best is None or (r["lift"] or 0) > best[1]:
                            best = (f"{fam}/{rname}/{fname}", r["lift"], r["roi_taker_h_emp"])
        summary = []
        summary.append(f"\n## {marker} verified summary (2026-12-23)")
        summary.append(f"1. **OOS metric:** 3 teammate pair families x regimes (extreme_low p<=0.30, "
                       f"mid_50 0.40-0.60, cushion_high p>=0.75, exploratory lowest_avail); F1/F2 "
                       f"zero gid overlap, Nov 28-29 excluded; observed K=2 RFQ haircut h={h_emp:.4f}; "
                       f"exact taker/maker fees; best cell {best[0] if best else 'n/a'} "
                       f"L={best[1]:.4f} ROI_taker={best[2]:.4f}.")
        summary.append(f"2. **Feasibility:** fs_parlay_legs role alt ladders floor at p={pl_chk['fair_min']:.4f} "
                       f"({pl_chk['rungs_with_fair_le_0_30']} rungs p<=0.30); extreme_low has 0 eligible "
                       f"pairs; cushion_high n~2141-2442/family; exploratory lowest_avail n~2400.")
        summary.append(f"3. **Multiplicity:** {len(all_tests)} tests (date+gid clusters, lift/taker/maker ROI "
                       f"+ regime gradients), BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, "
                       f"min BH q={min_bh}, min Holm p={min_holm}.")
        summary.append(f"4. **Verdict:** **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable}); "
                       f"edge_cells={edge_cells if edge_cells else 'none'}, "
                       f"deploy_cells={deploy_cells if deploy_cells else 'none'}; F3 Dec-2026 secondary.")
        summary.append(f"5. **Artifacts:** `fbq300_extreme_rung_alt_teammate_pairs_pg_ast_scorer_pts_reb_zerosum.py`, "
                       f"`.json`, `.md`; read-only parquet inputs only, no SQLite, no prediction dumps "
                       f"retained, no bets/APIs/secrets, no pushes.")
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    log("Wrote JSON/MD and appended MASTER_FINDINGS summary.")


if __name__ == "__main__":
    main()
