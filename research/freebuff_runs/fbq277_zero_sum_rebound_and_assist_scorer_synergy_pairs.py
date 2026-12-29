#!/usr/bin/env python3
"""FBQ-277: Same-player & cross-team zero-sum negative-correlation pairs.

Structural K=2 pair families (NBA):
  (a) PG_AST_YES x Scorer_PTS_YES        same team
  (b) PG_AST_NO  x Scorer_PTS_NO         same team
  (c) Big1_REB_YES x Teammate_Big2_REB_NO same team
  (d) Big1_REB_YES x Opponent_Big_REB_NO  opposing team

Read-only inputs:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/corr_legs.parquet
  research/freebuff_runs/fs_parlay_forward_legs.parquet
  research/freebuff_runs/rfq_fills.csv (observed Kalshi RFQ haircut)
  data/real_kalshi_combos.jsonl (read-only; observed cross-player RFQ context)

Fixed walk-forward folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3: Dec 2026 real-ask zero-refit execution sanity check

No SQLite opened. No live endpoints. No secrets. No git commit/push.
Writes only fbq277_zero_sum_rebound_and_assist_scorer_synergy_pairs.{json,md}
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
COMBO_JSONL = Path('/workspace/master-betting/data/real_kalshi_combos.jsonl')
OUT_JSON = HERE / 'fbq277_zero_sum_rebound_and_assist_scorer_synergy_pairs.json'
OUT_MD = HERE / 'fbq277_zero_sum_rebound_and_assist_scorer_synergy_pairs.md'
MASTER = HERE / 'MASTER_FINDINGS.md'

SEED = 2772026
B = 1000
WINDOW = 10
MIN_APPS = 3
MIN_N = 30
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FAMILIES = [
    ("pg_ast_yes_scorer_pts_yes", "playmaker", "ast", "yes", "scorer", "pts", "yes"),
    ("pg_ast_no_scorer_pts_no", "playmaker", "ast", "no", "scorer", "pts", "no"),
    ("big1_reb_yes_teammate_big2_reb_no", "big1", "reb", "yes", "big2", "reb", "no"),
    ("big1_reb_yes_opp_big_reb_no", "big1", "reb", "yes", "opp_big", "reb", "no"),
]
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
    k2 = rf[rf.n_legs == 2]
    # Observed real combo ledger context (read-only), no rewrite.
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
# Historical F1/F2 panel and lagged roles
# ---------------------------------------------------------------------------
def load_historical():
    b = pd.read_parquet(HERE / 'fs_nba_base.parquet')
    b["date"] = b["date_et"].astype(str)
    nov = b.date.str[5:10].isin(["11-28", "11-29"])
    n_nov = int(nov.sum())
    b = b[~nov].copy()
    b = b[b.stat.isin(["pts", "reb", "ast"])].copy()
    # one leg row per (gid,pid,stat)
    legs = b[["gid", "pid", "date", "season", "team", "opp", "stat", "line",
              "nv_over", "po", "pu", "over", "mean_stat", "n_prior"]].copy()
    for c in ["nv_over", "po", "pu", "over"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    legs = legs.dropna(subset=["nv_over", "po", "pu", "over", "date"])
    legs["over"] = legs.over.astype(int).clip(0, 1)
    # player-game box values (identical across stat rows)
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
        g_reb = g.dropna(subset=["lag_reb"]).sort_values(["lag_reb", "pid"], ascending=[False, True])
        if len(g_reb) < 2 or len(g_pts) == 0:
            continue
        big1 = g_reb.iloc[0]
        big2 = g_reb.iloc[1]
        scorer = g_pts.iloc[0]
        rows.append({
            "gid": gid, "date": str(g.iloc[0].date), "season": g.iloc[0].season,
            "team": team, "opp": g.iloc[0].opp,
            "playmaker": play.pid, "scorer": scorer.pid,
            "big1": big1.pid, "big2": big2.pid,
            "lag_ast_play": float(play.lag_ast),
            "lag_pts_scorer": float(scorer.lag_pts),
            "lag_reb_big1": float(big1.lag_reb),
            "lag_reb_big2": float(big2.lag_reb),
        })
    rt = pd.DataFrame(rows)
    # opponent big1: same game, opposing team
    opp_map = {}
    for r in rt.itertuples(index=False):
        opp_map[(r.gid, r.team)] = r.opp
    b1_map = {(r.gid, r.team): r.big1 for r in rt.itertuples(index=False)}
    rt["opp_big"] = [b1_map.get((r.gid, opp_map.get((r.gid, r.team)))) for r in rt.itertuples(index=False)]
    return rt, opp_map, b1_map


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


def build_pairs(rt, lk, fam, role1, stat1, side1, role2, stat2, side2):
    rows = []
    for r in rt.itertuples(index=False):
        p1 = getattr(r, role1)
        p2 = getattr(r, role2)
        if not isinstance(p1, (int, np.integer, str)) or not isinstance(p2, (int, np.integer, str)):
            continue
        if pd.isna(p1) or pd.isna(p2) or p1 == p2:
            continue
        l1 = lk.get((r.gid, p1, stat1))
        l2 = lk.get((r.gid, p2, stat2))
        if l1 is None or l2 is None:
            continue
        rows.append({
            "family": fam, "gid": r.gid, "date": r.date, "season": r.season, "team": r.team,
            "pid1": str(p1), "pid2": str(p2),
            "y1": l1[f"hit_{side1}"], "y2": l2[f"hit_{side2}"],
            "fair1": l1[f"fair_{side1}"], "fair2": l2[f"fair_{side2}"],
            "ask1": l1[f"ask_{side1}"], "ask2": l2[f"ask_{side2}"],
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

    res = {
        "n": n, "games": int(test.gid.nunique()), "dates": int(test.date.nunique()),
        "obs_joint_hit_rate": safe_float(obs),
        "expected_independent_joint": safe_float(exp_cal),
        "raw_fair_independent_joint": safe_float(float(fair_prod.mean())),
        "lift": safe_float(lift), "lift_raw_fair": safe_float(lift_raw),
        "mean_marginal_p1": safe_float(float(p1.mean())),
        "mean_marginal_p2": safe_float(float(p2.mean())),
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
    }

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
    return res


# ---------------------------------------------------------------------------
# F3 Dec 2026 real-ask sanity check (zero-refit)
# ---------------------------------------------------------------------------
def load_f3(legs_hist):
    c = pd.read_parquet(HERE / 'corr_legs.parquet')
    cn = c[c.sport == "nba"].copy()
    cn["date"] = cn.date.astype(str)
    cn = cn[cn.date >= "2026-12-01"].copy()
    cn["side"] = cn.side.str.upper()
    cn = cn[cn.market.isin(["points", "rebounds", "assists"])].copy()
    cn["p"] = pd.to_numeric(cn.p, errors="coerce")
    cn["ask"] = pd.to_numeric(cn.ask, errors="coerce")
    cn["hit"] = pd.to_numeric(cn.hit, errors="coerce")
    cn = cn.dropna(subset=["p", "ask", "hit"])
    # canonical main line per (game, player_key, market, side): closest to p=0.5
    cn["_even"] = (cn.p - 0.5).abs()
    cn = cn.sort_values(["game", "player_key", "market", "side", "_even", "line"])
    cn = cn.drop_duplicates(["game", "player_key", "market", "side"])
    # lagged priors carried from end of 2025-26 season (strictly prior, zero-refit)
    h = pd.read_parquet(HERE / 'fs_nba_base.parquet',
                        columns=['gid', 'pid', 'season', 'player', 'team', 'pts', 'reb', 'ast'])
    h = h[h.season == "2025-26"].copy()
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

    # map corr legs players to priors
    cn["nk"] = cn.player.apply(norm_name)
    cn["prior_pts"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("pts"))
    cn["prior_reb"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("reb"))
    cn["prior_ast"] = cn.nk.map(lambda k: prior_mean.get(k, {}).get("ast"))
    cn["team"] = cn.team.astype(str)
    matched = cn.dropna(subset=["prior_pts", "prior_reb", "prior_ast"]).copy()

    lk = {}
    for r in cn.itertuples(index=False):
        side = r.side.lower()
        lk[(r.game, r.team, r.nk, r.market, side)] = {
            "fair": float(r.p), "ask": float(r.ask), "hit": int(r.hit),
            "line": float(r.line),
        }
    # role table per game/team from priors among players present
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
            "game": game, "date": g.date.iloc[0], "team": team,
            "opp": g.opp.iloc[0], "playmaker": play.nk, "scorer": g_pts.iloc[0].nk,
            "big1": g_reb.iloc[0].nk, "big2": g_reb.iloc[1].nk,
        })
    rt = pd.DataFrame(role_rows)
    if len(rt):
        opp_map = {(r.game, r.team): r.opp for r in rt.itertuples(index=False)}
        b1_map = {(r.game, r.team): r.big1 for r in rt.itertuples(index=False)}
        rt["opp_big"] = [b1_map.get((r.game, opp_map.get((r.game, r.team)))) for r in rt.itertuples(index=False)]
    else:
        rt = pd.DataFrame(columns=["game", "date", "team", "opp", "playmaker", "scorer",
                                   "big1", "big2", "opp_big"])

    fam_specs = [
        ("pg_ast_yes_scorer_pts_yes", "playmaker", "assists", "yes", "scorer", "points", "yes"),
        ("pg_ast_no_scorer_pts_no", "playmaker", "assists", "no", "scorer", "points", "no"),
        ("big1_reb_yes_teammate_big2_reb_no", "big1", "rebounds", "yes", "big2", "rebounds", "no"),
        ("big1_reb_yes_opp_big_reb_no", "big1", "rebounds", "yes", "opp_big", "rebounds", "no"),
    ]
    frames = {}
    for fam, role1, mkt1, side1, role2, mkt2, side2 in fam_specs:
        rows = []
        for r in rt.itertuples(index=False):
            p1 = getattr(r, role1)
            p2 = getattr(r, role2)
            if not isinstance(p1, str) or not isinstance(p2, str) or p1 == p2:
                continue
            team2 = r.opp if role2 == "opp_big" else r.team
            l1 = lk.get((r.game, r.team, p1, mkt1, side1))
            l2 = lk.get((r.game, team2, p2, mkt2, side2))
            if l1 is None or l2 is None:
                continue
            rows.append({
                "family": fam, "gid": r.game, "date": r.date, "season": "2026-27",
                "team": r.team, "pid1": p1, "pid2": p2,
                "y1": l1["hit"], "y2": l2["hit"],
                "fair1": l1["fair"], "fair2": l2["fair"],
                "ask1": l1["ask"], "ask2": l2["ask"],
            })
        df = pd.DataFrame(rows)
        if len(df):
            df["y_joint"] = df.y1.astype(int) * df.y2.astype(int)
            df["fair_prod"] = df.fair1 * df.fair2
            df["ask_prod"] = df.ask1 * df.ask2
        frames[fam] = df
    chk = {
        "nba_rows": int(len(cn)),
        "games": int(cn.game.nunique()),
        "dates": int(cn.date.nunique()),
        "players_matched_prior_share": safe_float(cn.nk.isin(prior_mean).mean()),
    }
    return frames, chk


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    h_emp, rfq_summary = load_rfq()
    log(f"RFQ h_emp(small<=10)={h_emp:.4f} tax_mult={1/h_emp:.4f}")
    legs, pg, data_chk = load_historical()
    log(f"Historical legs={len(legs)} player_games={len(pg)} seasons={data_chk['rows_by_season']}")
    rt, _, _ = build_role_table(pg)
    log(f"Role table rows={len(rt)} games={rt.gid.nunique() if len(rt) else 0}")
    lk = leg_lookup(legs)

    # Platt calibration per fold on all leg sides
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
        tr_g = set(legs[legs.season.isin(fold["train"])].gid.astype(str))
        te_g = set(legs[legs.season == fold["test"]].gid.astype(str))
        cal[fname] = {
            "a": a, "b": b, "n_train_sides": int(len(tr)),
            "train_hit_rate": safe_float(tr.y.mean()),
            "train_mean_fair": safe_float(tr.fair.mean()),
            "gid_overlap_train_test": int(len(tr_g & te_g)),
            "n_train_gid": int(len(tr_g)), "n_test_gid": int(len(te_g)),
        }
    data_chk["calibration"] = cal

    family_results = {}
    all_tests = []
    frames = {}
    for fi, (fam, role1, stat1, side1, role2, stat2, side2) in enumerate(FAMILIES):
        df = build_pairs(rt, lk, fam, role1, stat1, side1, role2, stat2, side2)
        frames[fam] = df
        fres = {
            "family": fam, "definition": f"{role1}_{stat1}_{side1} x {role2}_{stat2}_{side2}",
            "rows_all_seasons": int(len(df)),
            "rows_by_season": {str(k): int(v) for k, v in df.groupby("season").size().items()} if len(df) else {},
            "folds": {},
        }
        for fold in FOLDS:
            fname = fold["fold"]
            test = df[df.season == fold["test"]].copy() if len(df) else pd.DataFrame()
            a, b = cal[fname]["a"], cal[fname]["b"]
            if len(test) < MIN_N:
                fres["folds"][fname] = {"n": int(len(test)), "evaluated": False,
                                        "skip_reason": f"n<{MIN_N}"}
                continue
            res = evaluate_cell(test, h_emp, a, b,
                                SEED + fi * 100 + (0 if fname == "F1" else 5000))
            fres["folds"][fname] = res
            for cl in ["gid", "date"]:
                p = res.get(f"p_lift_{cl}")
                if p is not None:
                    all_tests.append({
                        "test_id": f"{fam}|{fname}|lift>1|{cl}", "family": fam, "fold": fname,
                        "metric": "lift", "cluster": cl, "estimate": res.get("lift"),
                        "p": p, "null": 1.0})
                for key, label, null in [("roi_taker", "taker", 0.0), ("roi_maker", "maker", 0.0)]:
                    p = res.get(f"p_{key}_{cl}")
                    if p is not None:
                        all_tests.append({
                            "test_id": f"{fam}|{fname}|{label}_roi>0|{cl}",
                            "family": fam, "fold": fname, "metric": key, "cluster": cl,
                            "estimate": res.get(key), "p": p, "null": null})
            log(f"{fam} {fname}: n={res['n']} lift={res['lift']:.4f} "
                f"roi_taker={res['roi_taker_h_emp']:.4f} h_crit={res['h_crit_taker']}")
        family_results[fam] = fres

    bp, hp = bh_holm(all_tests)
    for t, b, h in zip(all_tests, bp, hp):
        t["q_bh"] = safe_float(b)
        t["p_holm"] = safe_float(h)
    min_bh = min([t["q_bh"] for t in all_tests if t["q_bh"] is not None], default=None)
    min_holm = min([t["p_holm"] for t in all_tests if t["p_holm"] is not None], default=None)
    n_bh = int(sum(1 for t in all_tests if t["q_bh"] is not None and t["q_bh"] <= 0.05))
    n_holm = int(sum(1 for t in all_tests if t["p_holm"] is not None and t["p_holm"] <= 0.05))

    # Gate evaluation per family
    gates = {}
    edge = False
    for fam, *_ in FAMILIES:
        f = family_results[fam]["folds"]
        ok = True
        reasons = []
        for fname in ["F1", "F2"]:
            r = f.get(fname, {})
            if not r.get("evaluated"):
                ok = False; reasons.append(f"{fname}:not_evaluated"); continue
            lift_ok = r.get("lift") is not None and r["lift"] > 1.0
            roi_ok = r.get("roi_taker_h_emp") is not None and r["roi_taker_h_emp"] > 0
            ci_g = r.get("roi_taker_ci_gid") or [None, None]
            ci_d = r.get("roi_taker_ci_date") or [None, None]
            ci_ok = (ci_g[0] is not None and ci_g[0] > 0 and
                     ci_d[0] is not None and ci_d[0] > 0)
            q_ok = True
            for t in all_tests:
                if t["family"] == fam and t["fold"] == fname and t["metric"] == "roi_taker":
                    if t["q_bh"] is None or t["q_bh"] > 0.05:
                        q_ok = False
            if not lift_ok: reasons.append(f"{fname}:lift<=1")
            if not roi_ok: reasons.append(f"{fname}:roi<=0")
            if not ci_ok: reasons.append(f"{fname}:ci_not>0")
            if not q_ok: reasons.append(f"{fname}:bh>0.05")
            ok = ok and lift_ok and roi_ok and ci_ok and q_ok
        gates[fam] = {"pass": bool(ok), "reasons": reasons}
        edge = edge or ok

    # F3 sanity
    f3_frames, f3_chk = load_f3(legs)
    a2, b2 = cal["F2"]["a"], cal["F2"]["b"]
    f3_res = {}
    for fam, *_ in FAMILIES:
        df = f3_frames.get(fam, pd.DataFrame())
        if len(df) < MIN_N:
            f3_res[fam] = {"n": int(len(df)), "evaluated": False, "skip_reason": f"n<{MIN_N}"}
            continue
        r = evaluate_cell(df, h_emp, a2, b2, SEED + 90000 + FAMILIES.index(next(x for x in FAMILIES if x[0] == fam)) * 31)
        f3_res[fam] = r
        log(f"[F3] {fam}: n={r['n']} lift={r['lift']:.4f} roi_taker={r['roi_taker_h_emp']:.4f}")
    log(f"Multiplicity: {len(all_tests)} tests min_bh={min_bh} bh<=0.05={n_bh} holm<=0.05={n_holm}")

    result = {
        "study": "FBQ-277",
        "title": "Same-player & cross-team zero-sum negative-correlation pairs",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "seed": SEED, "B": B,
        "read_only": True,
        "data": {
            "sources": ["fs_nba_base.parquet", "corr_legs.parquet",
                        "fs_parlay_forward_legs.parquet", "rfq_fills.csv",
                        "data/real_kalshi_combos.jsonl"],
            "historical": data_chk,
            "f3": f3_chk,
            "excluded_dates": ["11-28", "11-29"],
            "folds": {f["fold"]: {"train": f["train"], "test": f["test"]} for f in FOLDS},
        },
        "rfq_haircut": rfq_summary,
        "fee_formulas": {
            "taker": "ceil(0.07*p*(1-p)*100)/100",
            "maker": "ceil(0.0175*p*(1-p)*100)/100",
            "price_rule": "combo_price = clip(ask_prod / h, 0.01, 0.99)",
        },
        "families": family_results,
        "f3_dec2026_secondary": f3_res,
        "multiplicity": {
            "n_tests": len(all_tests), "min_bh_q": min_bh, "min_holm_p": min_holm,
            "n_bh_le_0.05": n_bh, "n_holm_le_0.05": n_holm,
        },
        "gates": gates,
        "EDGE": bool(edge),
        "verdict": "EDGE" if edge else "NO EDGE",
        "all_tests": all_tests,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(result, fh, indent=2)

    # Build markdown report
    lines = []
    lines.append("# FBQ-277: Same-Player & Cross-Team Zero-Sum Negative-Correlation Pairs")
    lines.append("")
    lines.append(f"- Generated: {result['generated_at']} | seed={SEED} | B={B}")
    lines.append("- Read-only sources: `fs_nba_base.parquet`, `corr_legs.parquet`, "
                 "`fs_parlay_forward_legs.parquet`, `rfq_fills.csv`, "
                 "`data/real_kalshi_combos.jsonl`.")
    lines.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> "
                 "test 2025-26; F3 Dec-2026 real-ask zero-refit sanity. Nov 28-29 excluded.")
    lines.append(f"- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = {h_emp:.4f} "
                 f"(tax multiplier {1/h_emp:.4f}x); combo price = ask_prod / h.")
    lines.append("- Roles assigned from lagged t<game_date rolling stats (W=10, min=3 apps): "
                 "playmaker=max lag AST, scorer=max lag PTS (distinct), "
                 "big1/big2=top-2 lag REB.")
    lines.append("")
    lines.append("## Primary F1/F2 results")
    lines.append("")
    lines.append("| Family | Fold | n | games | obs q | exp prod | lift | lift 95% CI (gid / date) | taker ROI | taker CI (gid / date) | maker ROI | h_crit |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|")
    for fam, *_ in FAMILIES:
        for fname in ["F1", "F2"]:
            r = family_results[fam]["folds"].get(fname, {})
            if not r.get("evaluated"):
                lines.append(f"| {fam} | {fname} | {r.get('n', 0)} | - | - | - | - | - | - | - | - | - |")
                continue
            lines.append(
                f"| {fam} | {fname} | {r['n']} | {r['games']} | {r['obs_joint_hit_rate']:.4f} | "
                f"{r['expected_independent_joint']:.4f} | {r['lift']:.4f} | "
                f"[{r['lift_ci_gid'][0]:.3f},{r['lift_ci_gid'][1]:.3f}] / "
                f"[{r['lift_ci_date'][0]:.3f},{r['lift_ci_date'][1]:.3f}] | "
                f"{r['roi_taker_h_emp']:.4f} | "
                f"[{r['roi_taker_ci_gid'][0]:.3f},{r['roi_taker_ci_gid'][1]:.3f}] / "
                f"[{r['roi_taker_ci_date'][0]:.3f},{r['roi_taker_ci_date'][1]:.3f}] | "
                f"{r['roi_maker_h_emp']:.4f} | {r['h_crit_taker']:.4f} |")
    lines.append("")
    lines.append("## F3 Dec-2026 real-ask sanity check (zero-refit, secondary)")
    lines.append("")
    lines.append("| Family | n | games | lift | taker ROI | h_crit |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for fam, *_ in FAMILIES:
        r = f3_res.get(fam, {})
        if not r.get("evaluated"):
            lines.append(f"| {fam} | {r.get('n', 0)} | - | - | - | - |")
            continue
        lines.append(f"| {fam} | {r['n']} | {r['games']} | {r['lift']:.4f} | "
                     f"{r['roi_taker_h_emp']:.4f} | {r['h_crit_taker']:.4f} |")
    lines.append("")
    lines.append("## Multiplicity and gate")
    lines.append("")
    lines.append(f"- Tests: {len(all_tests)}; BH q<=0.05: {n_bh}; Holm p<=0.05: {n_holm}; "
                 f"min BH q={min_bh:.4f}; min Holm p={min_holm:.4f}.")
    for fam, *_ in FAMILIES:
        g = gates[fam]
        lines.append(f"- {fam}: pass={g['pass']}" +
                     (f" ({'; '.join(g['reasons'])})" if g["reasons"] else ""))
    lines.append(f"- Verdict: **{result['verdict']}** (EDGE={edge}).")
    lines.append("")
    lines.append("## Notes")
    lines.append("- F3 uses `corr_legs.parquet` Dec-2026 NBA legs; for each "
                 "(game, player, market, side) the line with p closest to 0.5 is used. "
                 "Role priors are carried from end-of-2025-26 season (strictly prior, zero-refit).")
    lines.append("- No prediction dumps were written; only this JSON/MD report and script.")
    lines.append("- No SQLite opened, no live endpoints, no bets, no credentials, no git push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")

    # Append 5-line summary to MASTER_FINDINGS.md once
    marker = "FBQ-277"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        # headline numbers
        best = None
        for fam, *_ in FAMILIES:
            for fname in ["F1", "F2"]:
                r = family_results[fam]["folds"].get(fname, {})
                if r.get("evaluated"):
                    if best is None or r["lift"] > best[1]:
                        best = (f"{fam}/{fname}", r["lift"], r["roi_taker_h_emp"])
        summary = []
        summary.append(f"\n## {marker} — Zero-sum rebound and assist-scorer synergy pairs (2026-12-23)")
        summary.append(f"1. **OOS metric:** 4 cross-player K=2 pair families, lagged t<game_date role "
                       f"ranking; F1/F2 zero gid overlap, Nov 28-29 excluded; observed K=2 RFQ haircut "
                       f"h={h_emp:.4f} (tax {1/h_emp:.4f}x), exact taker/maker fees.")
        best_fams = [fam for fam, *_ in FAMILIES if gates[fam]["pass"]]
        summary.append(f"2. **Lift/ROI:** highest lift cell {best[0] if best else 'n/a'} "
                       f"L={best[1]:.4f} ROI_taker={best[2]:.4f}; "
                       f"passing families={best_fams if best_fams else 'none'}.")
        summary.append(f"3. **Multiplicity:** {len(all_tests)} tests (date+gid clusters each), "
                       f"BH q<=0.05={n_bh}, Holm p<=0.05={n_holm}, min BH q={min_bh:.4f}, "
                       f"min Holm p={min_holm:.4f}.")
        summary.append(f"4. **Verdict:** **{result['verdict']}** (EDGE={edge}); F3 Dec-2026 "
                       f"real-ask zero-refit sanity secondary only.")
        summary.append(f"5. **Artifacts:** `fbq277_zero_sum_rebound_and_assist_scorer_synergy_pairs.py`, "
                       f"`.json`, `.md`; no SQLite opened, no prediction dumps retained, "
                       f"no bets/APIs/secrets, no pushes.")
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
    log("Wrote JSON/MD and appended MASTER_FINDINGS summary.")


if __name__ == "__main__":
    main()
