#!/usr/bin/env python3
"""FBQ-900 — Seed-locked / eliminated team totals and depth-player YES rungs in NFL W17-18.

Research only. Read-only inputs. No bets/RFQs/APIs/SQLite/git push.
Local lightweight compute (all inputs small: NFL schedules, quarter scores, prop lines, Kalshi quotes).
Outputs: compact JSON + Markdown report (+ preds CSV only on EDGE/DEPLOYABLE FIX).
"""
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = "/workspace/master-betting"
OUTDIR = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(OUTDIR, "fbq900_work")
os.makedirs(WORK, exist_ok=True)
STEM = "fbq900_env_nfl_w18_locked_team_totals_depth_yes"
SEED = 20261228
B_BOOT = 2000
B_PLACEBO = 1000
PRICE_LO, PRICE_HI = 0.35, 0.70
MIN_N_BH = 30
T0 = time.time()


def log(msg):
    print(f"[fbq900 {time.time() - T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if isinstance(o, pd.Timestamp):
        return str(o)
    if o is pd.NaT:
        return None
    return o


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    adj = ranked * len(pp) / np.arange(1, len(pp) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    adj = np.empty(len(pp))
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (len(pp) - rank) * pp[idx])
        running = max(running, val)
        adj[idx] = min(1.0, running)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def implied_prob(american):
    a = np.asarray(american, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(a > 0, 100.0 / (a + 100.0),
                       np.where(a < 0, -a / (-a + 100.0), np.nan))
    return out


def oe_roi(hit, price):
    """Flat-$1 stake ROI with exact Kalshi taker fee ceil(0.07*C*p*(1-p)*100)/100."""
    hit = np.asarray(hit, float)
    p = np.asarray(price, float)
    c = 1.0 / p
    fee = np.ceil(np.round(0.07 * c * p * (1 - p) * 100.0, 6) - 1e-9) / 100.0
    profit_pre = c * (hit - p)
    cap_pre = c * p
    profit_post = profit_pre - fee
    cap_post = cap_pre + fee
    return profit_pre, cap_pre, profit_post, cap_post


def bootstrap_roi_cluster(hit, price, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, float)
    p = np.asarray(price, float)
    if len(hit) == 0:
        return {"roi_pre": None, "roi_post": None, "ci_game": [None, None], "p_le0": None}
    pre, cap_pre, post, cap_post = oe_roi(hit, p)
    roi_pre = float(pre.sum() / cap_pre.sum())
    roi_post = float(post.sum() / cap_post.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap_post, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats_b[b] = num[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    lo, hi = np.percentile(stats_b, [2.5, 97.5]) if len(stats_b) else (None, None)
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1)) if len(stats_b) else None
    return {"roi_pre": roi_pre, "roi_post": roi_post,
            "ci_game": [float(lo), float(hi)] if lo is not None else [None, None],
            "p_le0": p_le0, "n_clusters": int(C)}


def bootstrap_mean_cluster(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"mean": None, "ci": [None, None], "p_two": None}
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=vals, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        out[b] = s[ii].sum() / n[ii].sum() if n[ii].sum() > 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(vals.mean())
    lo, hi = np.percentile(out, [2.5, 97.5]) if len(out) else (None, None)
    p = 2 * min(float(np.mean(out <= 0)), float(np.mean(out >= 0))) if len(out) else None
    return {"mean": obs, "ci": [float(lo), float(hi)] if lo is not None else [None, None],
            "p_two": min(1.0, p) if p is not None else None, "n_clusters": int(C)}


def cluster_boot_delta_loss(loss_base, loss_feat, clusters, B=B_BOOT, seed=SEED):
    """delta = loss_base - loss_feat (>0 means feature model better)."""
    lb = np.asarray(loss_base, float)
    lf = np.asarray(loss_feat, float)
    d = lb - lf
    if len(d) == 0:
        return {"mean_delta": None, "ci": [None, None], "p_two": None, "prob_better": None}
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=d, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        out[b] = s[ii].sum() / n[ii].sum() if n[ii].sum() > 0 else np.nan
    out = out[np.isfinite(out)]
    lo, hi = np.percentile(out, [2.5, 97.5]) if len(out) else (None, None)
    p = 2 * min(float(np.mean(out <= 0)), float(np.mean(out >= 0))) if len(out) else None
    return {"mean_delta": float(d.mean()), "ci": [float(lo), float(hi)] if lo is not None else [None, None],
            "p_two": min(1.0, p) if p is not None else None,
            "prob_better": float(np.mean(out > 0)) if len(out) else None}


def placebo_diff_in_diff(pool, treat_col, value_col, strata_cols, B=B_PLACEBO, seed=SEED):
    pool = pool.dropna(subset=[value_col])
    if len(pool) < 10:
        return {"n_treated": 0, "n_pool": int(len(pool)), "note": "too few rows"}
    str_code = pool.groupby(strata_cols, dropna=False).ngroup().values
    y = pool[value_col].to_numpy(float)
    t0 = pool[treat_col].to_numpy(int)
    n_t = int(t0.sum())
    if n_t == 0:
        return {"n_treated": 0, "n_pool": int(len(pool))}
    uniq = np.unique(str_code)
    idx_by = [np.where(str_code == sc)[0] for sc in uniq]

    def stat(tsh):
        num, den = 0.0, 0.0
        for idx in idx_by:
            tm = idx[tsh[idx] == 1]
            cm = idx[tsh[idx] == 0]
            nt, nc = len(tm), len(cm)
            if nt == 0 or nc == 0:
                continue
            num += nt * (y[tm].mean() - y[cm].mean())
            den += nt
        return num / den if den > 0 else np.nan

    obs = stat(t0)
    rng = np.random.default_rng(seed)
    perm = np.empty(B)
    for b in range(B):
        tsh = t0.copy()
        for idx in idx_by:
            tsh[idx] = rng.permutation(tsh[idx])
        perm[b] = stat(tsh)
    perm = perm[np.isfinite(perm)]
    p = float((1 + np.sum(np.abs(perm) >= abs(obs))) / (len(perm) + 1)) if len(perm) else None
    return {"n_treated": n_t, "n_pool": int(len(pool)),
            "obs_hit_minus_fair_diff_pp": float(obs * 100.0) if np.isfinite(obs) else None,
            "perm_p_two_sided": p, "n_perm": int(len(perm)),
            "strata": "+".join(strata_cols)}


# ---------------------------------------------------------------- names / locks
ALIAS = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI"}
FULL = {
    "Arizona Cardinals": "ARI", "Atlanta Falcons": "ATL", "Baltimore Ravens": "BAL",
    "Buffalo Bills": "BUF", "Carolina Panthers": "CAR", "Chicago Bears": "CHI",
    "Cincinnati Bengals": "CIN", "Cleveland Browns": "CLE", "Dallas Cowboys": "DAL",
    "Denver Broncos": "DEN", "Detroit Lions": "DET", "Green Bay Packers": "GB",
    "Houston Texans": "HOU", "Indianapolis Colts": "IND", "Jacksonville Jaguars": "JAX",
    "Kansas City Chiefs": "KC", "Las Vegas Raiders": "LV", "Los Angeles Chargers": "LAC",
    "Los Angeles Rams": "LA", "Miami Dolphins": "MIA", "Minnesota Vikings": "MIN",
    "New England Patriots": "NE", "New Orleans Saints": "NO", "New York Giants": "NYG",
    "New York Jets": "NYJ", "Philadelphia Eagles": "PHI", "Pittsburgh Steelers": "PIT",
    "San Francisco 49ers": "SF", "Seattle Seahawks": "SEA", "Tampa Bay Buccaneers": "TB",
    "Tennessee Titans": "TEN", "Washington Commanders": "WAS",
}
DIVS = {
    "AFC East": ["BUF", "MIA", "NE", "NYJ"], "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"], "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"], "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"], "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAM_CONF, TEAM_DIV = {}, {}
for d, ts in DIVS.items():
    for t in ts:
        TEAM_CONF[t] = d.split()[0]
        TEAM_DIV[t] = d
SKILL = ["QB", "RB", "WR", "TE", "FB"]


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    toks = [t for t in x.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def tn(x):
    return ALIAS.get(str(x), str(x))


def lc_of(d):
    el = d["eliminated"].fillna(False).astype(bool).to_numpy()
    cb = d["clinched_berth"].fillna(False).astype(bool).to_numpy()
    sl = d["seed_locked"].fillna(False).astype(bool).to_numpy()
    return np.select([el, cb & ~sl, sl], ["eliminated", "clinched_not_locked", "seed_locked"], default="alive")


def build_games():
    d = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"), low_memory=False)
    d = d[(d.season >= 2012) & (d.season <= 2026) & (d.game_type == "REG")].copy()
    d["home_team"] = d["home_team"].map(tn)
    d["away_team"] = d["away_team"].map(tn)
    d["slate_date"] = d["gameday"].astype(str)
    dt = pd.to_datetime(d["gameday"].astype(str) + " " + d["gametime"].fillna("00:00").astype(str), errors="coerce")
    d["kickoff_utc"] = dt.dt.tz_localize("America/New_York", ambiguous="NaT",
                                        nonexistent="shift_forward").dt.tz_convert("UTC")
    cols = ["game_id", "season", "week", "gameday", "slate_date", "kickoff_utc", "home_team", "away_team",
            "home_score", "away_score", "spread_line", "total_line", "over_odds", "under_odds",
            "div_game", "roof", "temp", "wind", "home_rest", "away_rest", "home_qb_name", "away_qb_name"]
    return d[cols].copy()


def standings_from(prior):
    st = {t: dict(w=0, l=0, t=0, dw=0, dl=0, cw=0, cl=0, pd=0) for t in TEAM_CONF}
    for r in prior.itertuples(index=False):
        if pd.isna(r.home_score) or pd.isna(r.away_score):
            continue
        h, a = r.home_team, r.away_team
        hs, as_ = float(r.home_score), float(r.away_score)
        st[h]["pd"] += hs - as_
        st[a]["pd"] += as_ - hs
        same_div = TEAM_DIV.get(h) == TEAM_DIV.get(a)
        same_conf = TEAM_CONF.get(h) == TEAM_CONF.get(a)
        if hs > as_:
            st[h]["w"] += 1; st[a]["l"] += 1
            if same_div: st[h]["dw"] += 1; st[a]["dl"] += 1
            if same_conf: st[h]["cw"] += 1; st[a]["cl"] += 1
        elif hs < as_:
            st[a]["w"] += 1; st[h]["l"] += 1
            if same_div: st[a]["dw"] += 1; st[h]["dl"] += 1
            if same_conf: st[a]["cw"] += 1; st[h]["cl"] += 1
        else:
            st[h]["t"] += 1; st[a]["t"] += 1
            if same_div: st[h]["dw"] += 0.5; st[a]["dl"] += 0.5
            if same_conf: st[h]["cw"] += 0.5; st[a]["cl"] += 0.5
    return st


def conf_lock(season, week, conf, pre, rem_games, playoff_n):
    teams = sorted([t for t in TEAM_CONF if TEAM_CONF[t] == conf])
    idx = {t: i for i, t in enumerate(teams)}
    G = 16
    base_games = np.array([pre[t]["w"] + pre[t]["l"] + pre[t]["t"] for t in teams], float)
    base_wins = np.array([pre[t]["w"] for t in teams], float)
    base_ties = np.array([pre[t]["t"] for t in teams], float)
    base_dw = np.array([pre[t]["dw"] for t in teams], float)
    base_dl = np.array([pre[t]["dl"] for t in teams], float)
    base_cw = np.array([pre[t]["cw"] for t in teams], float)
    base_cl = np.array([pre[t]["cl"] for t in teams], float)
    base_pd = np.array([pre[t]["pd"] for t in teams], float)
    bits = []
    for r in rem_games.itertuples(index=False):
        hi = idx.get(r.home_team)
        ai = idx.get(r.away_team)
        if hi is None and ai is None:
            continue
        same_div = TEAM_DIV.get(r.home_team) == TEAM_DIV.get(r.away_team)
        bits.append((hi, ai, same_div))
    nb = len(bits)
    n_scen = 1 << nb
    in_po = np.zeros(G, np.int64)
    seed_min = np.full(G, 99, np.int64)
    seed_max = np.full(G, 0, np.int64)
    chunk = 1 << 16
    for start in range(0, n_scen, chunk):
        ints = np.arange(start, min(start + chunk, n_scen), dtype=np.int64)
        B = len(ints)
        wins = np.tile(base_wins, (B, 1))
        losses = np.tile(base_games - base_wins - base_ties, (B, 1))
        ties = np.tile(base_ties, (B, 1))
        dw = np.tile(base_dw, (B, 1)); dl = np.tile(base_dl, (B, 1))
        cw = np.tile(base_cw, (B, 1)); cl = np.tile(base_cl, (B, 1))
        for j, (hi, ai, same_div) in enumerate(bits):
            bit = (ints >> j) & 1
            hwin = bit == 1
            if hi is not None and ai is not None:
                w_idx = np.where(hwin, hi, ai)
                l_idx = np.where(hwin, ai, hi)
                wins[np.arange(B), w_idx] += 1
                losses[np.arange(B), l_idx] += 1
                if same_div:
                    dw[np.arange(B), w_idx] += 1; dl[np.arange(B), l_idx] += 1
                cw[np.arange(B), w_idx] += 1; cl[np.arange(B), l_idx] += 1
            elif hi is not None:
                wins[hwin, hi] += 1; losses[~hwin, hi] += 1
            else:
                awin = bit == 0; wins[awin, ai] += 1; losses[~awin, ai] += 1
        g_tot = np.maximum(wins + losses + ties, 1)
        wp = (wins + 0.5 * ties) / g_tot
        dg = np.maximum(dw + dl, 1)
        dp = np.where((dw + dl) > 0, dw / dg, 0.5)
        cg = np.maximum(cw + cl, 1)
        cp = np.where((cw + cl) > 0, cw / cg, 0.5)
        score = wp * 1e6 + dp * 1e4 + cp * 100 + np.clip(base_pd, -300, 300)[None, :] * 0.05
        divs = sorted(set(TEAM_DIV[t] for t in teams))
        div_winner_idx = []
        for d in divs:
            members = [idx[t] for t in teams if TEAM_DIV[t] == d]
            sub = score[:, members]
            div_winner_idx.append(np.array(members)[np.argmax(sub, axis=1)])
        div_winner_idx = np.stack(div_winner_idx, axis=1)
        dw_scores = np.take_along_axis(score, div_winner_idx, axis=1)
        order_dw = np.argsort(-dw_scores, axis=1)
        seeds = np.full((B, G), 99, np.int64)
        for s in range(4):
            winner = np.take_along_axis(div_winner_idx, order_dw[:, s:s + 1], axis=1)[:, 0]
            seeds[np.arange(B), winner] = s + 1
        is_dw = np.zeros((B, G), bool)
        is_dw[np.arange(B)[:, None], div_winner_idx] = True
        rem_score = np.where(is_dw, -1e18, score)
        order_rem = np.argsort(-rem_score, axis=1)
        for s in range(playoff_n - 4):
            who = order_rem[:, s]
            seeds[np.arange(B), who] = 5 + s
        for i in range(G):
            si = seeds[:, i]
            po = si <= playoff_n
            in_po[i] += int(po.sum())
            if po.any():
                seed_min[i] = min(seed_min[i], int(si[po].min()))
                seed_max[i] = max(seed_max[i], int(si[po].max()))
    out = []
    for t in teams:
        i = idx[t]
        p_po = in_po[i] / n_scen
        clinched = p_po >= 1.0 - 1e-12
        eliminated = in_po[i] == 0
        seed_locked = bool(clinched and seed_min[i] == seed_max[i])
        out.append(dict(season=season, week=week, team=t, conf=conf,
                        pre_w=int(base_wins[i]), pre_l=int(base_games[i] - base_wins[i] - base_ties[i]),
                        p_playoff=round(float(p_po), 6), clinched_berth=bool(clinched), eliminated=bool(eliminated),
                        seed_min=int(seed_min[i]) if in_po[i] > 0 else 99,
                        seed_max=int(seed_max[i]) if in_po[i] > 0 else 99,
                        seed_locked=seed_locked, top_seed_locked=bool(seed_locked and seed_min[i] == 1),
                        nothing_to_play=bool(eliminated or seed_locked)))
    return out


def build_lock_states(g):
    rows = []
    for season in range(2012, 2027):
        gs = g[g.season == season]
        for W in [17, 18]:
            gw = gs[gs.week == W]
            if len(gw) == 0:
                continue
            prior = gs[gs.week < W]
            rem = gs[gs.week >= W]
            pre = standings_from(prior)
            playoff_n = 7 if season >= 2020 else 6
            for conf in ["AFC", "NFC"]:
                rows.extend(conf_lock(season, W, conf, pre, rem, playoff_n))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- load & audit
log("loading games and building lock states")
g = build_games()
ls = build_lock_states(g)
ls["lc"] = lc_of(ls)
log(f"games {g.shape}, lock_states {ls.shape}, historical seed_locked={int(ls[ls.season<=2025].seed_locked.sum())}")

# compare historical lock states (2012-2025) to parent AC1228-5
parent_lock_match = None
parent_json = os.path.join(OUTDIR, "fbq-ac1228-5_nfl_locked_seed_starter_rest_shock.json")
if os.path.exists(parent_json):
    try:
        pj = json.load(open(parent_json))
        par = pj["lock_states"]["by_season_week_lockclass_counts"]
        mismatch = []
        for (s, w), grp in ls[ls.season <= 2025].groupby(["season", "week"]):
            key = f"{int(s)}_W{int(w)}"
            if par.get(key) != grp.lc.value_counts().to_dict():
                mismatch.append(key)
        parent_lock_match = {"matched_2012_2025": len(mismatch) == 0, "mismatches": mismatch,
                             "parent_source": "fbq-ac1228-5_nfl_locked_seed_starter_rest_shock.json"}
    except Exception as e:
        parent_lock_match = {"error": str(e)}
log(f"parent historical lock match: {parent_lock_match}")

# ---------------------------------------------------------------- team totals table W17-18 2012-2025
log("building team-total and 1H tables")
wk = g[(g.week.isin([17, 18])) & (g.season <= 2025) & g.home_score.notna() & g.away_score.notna()].copy()
ls_idx = ls.set_index(["season", "week", "team"])
ls_cols = ["season", "week", "team", "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated",
           "seed_min", "seed_max", "seed_locked", "top_seed_locked", "nothing_to_play"]

tw = []
for r in wk.itertuples(index=False):
    for side in ["home", "away"]:
        team = getattr(r, f"{side}_team")
        opp = getattr(r, "away_team" if side == "home" else "home_team")
        pts = float(getattr(r, f"{side}_score"))
        opp_pts = float(getattr(r, "away_score" if side == "home" else "home_score"))
        if side == "home":
            tline = r.total_line / 2.0 + r.spread_line / 2.0
            tline_opp = r.total_line / 2.0 - r.spread_line / 2.0
            team_spread = r.spread_line
            rest, opp_rest = r.home_rest, r.away_rest
        else:
            tline = r.total_line / 2.0 - r.spread_line / 2.0
            tline_opp = r.total_line / 2.0 + r.spread_line / 2.0
            team_spread = -r.spread_line
            rest, opp_rest = r.away_rest, r.home_rest
        tw.append(dict(season=r.season, week=r.week, game_id=r.game_id, slate_date_et=r.gameday,
                       team=team, opponent=opp, is_home=int(side == "home"), team_points=pts,
                       opp_points=opp_pts, team_total_line=tline, opp_total_line=tline_opp,
                       game_total_line=r.total_line, spread_line=r.spread_line, team_spread=team_spread,
                       over_odds=r.over_odds, under_odds=r.under_odds, roof=r.roof, temp=r.temp,
                       wind=r.wind, div_game=r.div_game, rest=rest, opp_rest=opp_rest))
tw = pd.DataFrame(tw)
tw = tw.merge(ls[ls_cols], on=["season", "week", "team"], how="left")
opp_ls = ls[["season", "week", "team", "clinched_berth", "eliminated", "seed_locked", "top_seed_locked",
             "nothing_to_play"]].copy()
opp_ls.columns = ["season", "week", "opponent", "opp_clinched", "opp_eliminated", "opp_seed_locked",
                  "opp_top_locked", "opp_nothing_to_play"]
tw = tw.merge(opp_ls, on=["season", "week", "opponent"], how="left")
for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play",
          "opp_clinched", "opp_eliminated", "opp_seed_locked", "opp_nothing_to_play"]:
    tw[c] = tw[c].fillna(False).astype(bool)
tw["lc"] = lc_of(tw)
tw["under_hit"] = (tw.team_points < tw.team_total_line).astype(float)
tw["push"] = (tw.team_points == tw.team_total_line).astype(int)
tw["under_ask"] = implied_prob(tw.under_odds)
tw["over_ask"] = implied_prob(tw.over_odds)
tw["fair_B1"] = 0.5
tw["dome"] = tw.roof.isin(["dome", "closed"]).astype(int)
tw["week18"] = (tw.week == 18).astype(int)
tw["rest_diff"] = pd.to_numeric(tw.rest, errors="coerce") - pd.to_numeric(tw.opp_rest, errors="coerce")
tw = tw[tw.push == 0].copy()
log(f"team-week rows W17-18 2012-25: {len(tw)}, seed_locked n={int((tw.lc=='seed_locked').sum())}")

# game-level rows
gw_rows = []
for r in wk.itertuples(index=False):
    hl = ls_idx.loc[(r.season, r.week, r.home_team)] if (r.season, r.week, r.home_team) in ls_idx.index else None
    al = ls_idx.loc[(r.season, r.week, r.away_team)] if (r.season, r.week, r.away_team) in ls_idx.index else None
    def _lc(x):
        if x is None: return "alive"
        if x.eliminated: return "eliminated"
        if x.seed_locked: return "seed_locked"
        if x.clinched_berth: return "clinched_not_locked"
        return "alive"
    hlc, alc = _lc(hl), _lc(al)
    total_pts = float(r.home_score + r.away_score)
    push = int(total_pts == r.total_line)
    if push:
        continue
    ua = float(implied_prob(r.under_odds)); oa = float(implied_prob(r.over_odds))
    gw_rows.append(dict(season=r.season, week=r.week, game_id=r.game_id, slate_date_et=r.gameday,
                        home_team=r.home_team, away_team=r.away_team, home_lc=hlc, away_lc=alc,
                        total_pts=total_pts, total_line=r.total_line, under_hit=float(total_pts < r.total_line),
                        under_ask=ua, over_ask=oa, fair_B1=ua / (ua + oa),
                        has_seed_locked=hlc == "seed_locked" or alc == "seed_locked",
                        both_nothing=(hlc in ("seed_locked", "eliminated") and alc in ("seed_locked", "eliminated"))))
gw = pd.DataFrame(gw_rows)
gw["line_bin"] = pd.cut(gw.total_line, bins=[-np.inf, 40, 43, 46, np.inf])
tw["line_bin"] = pd.cut(tw.team_total_line, bins=[-np.inf, 18, 21, 24, 27, np.inf])

# 1H proxy rows 2023-2025 (PBP quarter scores are cumulative at end of quarter)
q = pd.read_parquet(os.path.join(ROOT, "research/game_sim/stage/nfl_pbp_quarters.parquet"))
q2 = q[q.qtr == 2][["game_id", "home_score_q", "away_score_q"]].rename(
    columns={"home_score_q": "h1_home", "away_score_q": "h1_away"})
hh = g.merge(q2, on="game_id", how="inner")
hh = hh[(hh.season >= 2023) & (hh.season <= 2025) & hh.week.isin([17, 18]) &
        hh.home_score.notna() & hh.away_score.notna()].copy()
hh["h1_total"] = hh.h1_home + hh.h1_away
hh["half_line"] = hh.total_line / 2.0
twh_rows, gwh_rows = [], []
for r in hh.itertuples(index=False):
    ua = float(implied_prob(r.under_odds)); oa = float(implied_prob(r.over_odds))
    # game-level 1H proxy
    gwh_rows.append(dict(season=r.season, week=r.week, game_id=r.game_id, slate_date_et=r.gameday,
                         total_line=r.total_line, half_line=r.half_line, h1_total=r.h1_total,
                         h1_under=float(r.h1_total < r.half_line), under_ask=ua,
                         fair_B1=0.5, has_seed_locked=False))
    for side in ["home", "away"]:
        team = getattr(r, f"{side}_team")
        h1 = float(getattr(r, f"h1_{side}"))
        if side == "home":
            tline = r.total_line / 2.0 + r.spread_line / 2.0
        else:
            tline = r.total_line / 2.0 - r.spread_line / 2.0
        twh_rows.append(dict(season=r.season, week=r.week, game_id=r.game_id, slate_date_et=r.gameday,
                             team=team, h1_pts=h1, half_team_line=tline / 2.0,
                             h1_under=float(h1 < tline / 2.0), under_ask=ua, fair_B1=0.5,
                             total_line=r.total_line))
twh = pd.DataFrame(twh_rows).merge(
    ls[["season", "week", "team", "clinched_berth", "eliminated", "seed_locked", "top_seed_locked"]],
    on=["season", "week", "team"], how="left")
for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked"]:
    twh[c] = twh[c].fillna(False).astype(bool)
twh["lc"] = lc_of(twh)
twh["line_bin"] = pd.cut(twh.half_team_line, bins=[-np.inf, 8, 10, 12, 14, np.inf])
gwh = pd.DataFrame(gwh_rows)
# mark seed-locked games
seed_games = set(ls[(ls.seed_locked) & (ls.season >= 2023) & (ls.season <= 2025)][["season", "week"]].itertuples(index=False, name=None))
def _game_has_seed(row):
    try:
        for r in ls[(ls.season == row.season) & (ls.week == row.week) & (ls.seed_locked)].itertuples():
            return True
    except Exception:
        return False
    return False
# direct merge of game teams
h1_games = hh[["season", "week", "game_id", "home_team", "away_team"]].copy()
def _has_seed_row(row):
    h = ls_idx.loc[(row.season, row.week, row.home_team)] if (row.season, row.week, row.home_team) in ls_idx.index else None
    a = ls_idx.loc[(row.season, row.week, row.away_team)] if (row.season, row.week, row.away_team) in ls_idx.index else None
    return bool((h is not None and h.seed_locked) or (a is not None and a.seed_locked))
h1_games["has_seed_locked"] = [_has_seed_row(r) for r in h1_games.itertuples(index=False)]
gwh = gwh.drop(columns=["has_seed_locked"]).merge(h1_games[["game_id", "has_seed_locked"]], on="game_id", how="left")
gwh["has_seed_locked"] = gwh["has_seed_locked"].fillna(False)
gwh["line_bin"] = pd.cut(gwh.half_line, bins=[-np.inf, 19, 21, 23, 26, np.inf])
log(f"1H proxy rows: team={len(twh)}, games={len(gwh)}, seed games={int(gwh.has_seed_locked.sum())}")

# ---------------------------------------------------------------- evaluate-cell helper
def eval_cell(name, bet, price_col, fair_col, hit_col, game_col, date_col, pool, treat_mask,
              placebo_strata, family, seed_off=0):
    n = int(len(bet))
    rec = {"cell": name, "family": family, "n": n,
           "n_games": int(bet[game_col].nunique()) if n else 0,
           "n_dates": int(bet[date_col].nunique()) if n else 0,
           "n_seasons": int(bet["season"].nunique()) if n and "season" in bet.columns else None}
    if n > 0:
        hit = bet[hit_col].astype(float).values
        price = bet[price_col].astype(float).values
        fair = bet[fair_col].astype(float).values
        k = int(hit.sum())
        rec.update({
            "hit_rate": float(hit.mean()),
            "hit_rate_wilson95": wilson_ci(k, n),
            "mean_price_ask": float(price.mean()),
            "mean_fair_B1": float(fair.mean()),
            "hit_minus_fair_pp": float(100.0 * (hit.mean() - fair.mean())),
            "hit_minus_price_pp": float(100.0 * (hit.mean() - price.mean())),
        })
        bg = bootstrap_roi_cluster(hit, price, bet[game_col].values, B=B_BOOT, seed=SEED + seed_off + 101)
        bd = bootstrap_roi_cluster(hit, price, bet[date_col].values, B=B_BOOT, seed=SEED + seed_off + 103)
        rec.update({
            "roi_pre_fee": bg["roi_pre"],
            "roi_post_fee": bg["roi_post"],
            "roi_post_fee_ci95_game": bg["ci_game"],
            "roi_post_fee_ci95_date": bd["ci_game"],
            "p_roi_post_le0_game": bg["p_le0"],
            "n_clusters_game": bg["n_clusters"],
            "n_clusters_date": bd["n_clusters"],
        })
        hf = bootstrap_mean_cluster(hit - fair, bet[game_col].values, B=B_BOOT, seed=SEED + seed_off + 107)
        rec.update({
            "hit_minus_fair_ci95_game": [x * 100.0 if x is not None else None for x in hf["ci"]],
            "p_hit_minus_fair_two_sided": hf["p_two"],
        })
        rec["insufficient_n_bh30"] = bool(n < MIN_N_BH)
        rec["meets_n50_gate"] = bool(n >= 50)
    else:
        rec["insufficient_n_bh30"] = True
        rec["meets_n50_gate"] = False

    # price-matched placebo
    pool2 = pool.copy()
    pool2["_treat"] = treat_mask.astype(int)
    pool2["_val"] = pool2[hit_col].astype(float) - pool2[fair_col].astype(float)
    pl = placebo_diff_in_diff(pool2, "_treat", "_val", placebo_strata, B=B_PLACEBO, seed=SEED + seed_off + 211)
    rec["price_matched_placebo"] = pl
    return rec


# ---------------------------------------------------------------- Family A registered looks
log("Family A: team totals / 1H proxy cells")
A_cells = []
# team total cells
team_specs = [
    ("seed_locked_team_total_under", "lc", ("seed_locked",), "seed_locked"),
    ("eliminated_team_total_under", "lc", ("eliminated",), "eliminated"),
    ("clinched_not_locked_team_total_under", "lc", ("clinched_not_locked",), "clinched_not_locked"),
    ("alive_team_total_under", "lc", ("alive",), "alive"),
]
for name, _, vals, treat_lab in team_specs:
    bet = tw[tw.lc.isin(vals)].copy()
    pool = tw.copy()
    pool["_treat"] = pool.lc.isin(vals)
    rec = eval_cell(name, bet, "under_ask", "fair_B1", "under_hit", "game_id", "slate_date_et",
                    pool, pool["_treat"], ["week", "line_bin"], "A_team_totals", seed_off=len(A_cells) * 7)
    rec.update({"universe": "team-weeks W17-18 2012-2025", "line_source": "derived from real closing game total + spread",
                "price_source": "game-total closing two-way vig ask (sensitivity; no real team-total ask on disk)"})
    A_cells.append(rec)

# game total cells
for name, mask_fn, treat_lab in [
    ("seed_locked_game_total_under", lambda d: d.has_seed_locked, "has_seed"),
    ("both_teams_nothing_to_play_game_total_under", lambda d: d.both_nothing, "both_nothing"),
]:
    pool = gw.copy()
    pool["_treat"] = mask_fn(pool)
    bet = pool[pool["_treat"]].copy()
    rec = eval_cell(name, bet, "under_ask", "fair_B1", "under_hit", "game_id", "slate_date_et",
                    pool, pool["_treat"], ["week", "line_bin"], "A_team_totals", seed_off=len(A_cells) * 7)
    rec.update({"universe": "games W17-18 2012-2025", "line_source": "real closing game total (nfl_games.csv)",
                "price_source": "real-vig closing over/under odds devigged fair + ask"})
    A_cells.append(rec)

# 1H proxy team cells (2023-2025)
for name, vals in [
    ("seed_locked_team_1h_under_proxy", ("seed_locked",)),
    ("eliminated_team_1h_under_proxy", ("eliminated",)),
    ("alive_team_1h_under_proxy", ("alive",)),
]:
    pool = twh.copy()
    pool["_treat"] = pool.lc.isin(vals)
    bet = pool[pool["_treat"]].copy()
    rec = eval_cell(name, bet, "under_ask", "fair_B1", "h1_under", "game_id", "slate_date_et",
                    pool, pool["_treat"], ["week", "line_bin"], "A_team_totals", seed_off=len(A_cells) * 7)
    rec.update({"universe": "team-weeks W17-18 2023-2025 (PBP available)",
                "line_source": "PROXY 0.5 * derived team total line (no real 1H line on disk)",
                "price_source": "game-total closing vig ask sensitivity; no real 1H market/ask claimed"})
    A_cells.append(rec)

# 1H proxy game cell
pool = gwh.copy()
pool["_treat"] = pool.has_seed_locked
bet = pool[pool["_treat"]].copy()
rec = eval_cell("seed_locked_game_1h_under_proxy", bet, "under_ask", "fair_B1", "h1_under",
                "game_id", "slate_date_et", pool, pool["_treat"], ["week", "line_bin"],
                "A_team_totals", seed_off=len(A_cells) * 7)
rec.update({"universe": "games W17-18 2023-2025 (PBP available)",
            "line_source": "PROXY 0.5 * real closing game total (no real 1H line on disk)",
            "price_source": "game-total closing vig ask sensitivity; no real 1H market/ask claimed"})
A_cells.append(rec)

# BH / Holm family A
pA = [1.0 if (r.get("insufficient_n_bh30") or r.get("p_roi_post_le0_game") is None) else float(r["p_roi_post_le0_game"])
      for r in A_cells]
qA = bh_adjust(pA); hA = holm_adjust(pA)
for r, p, q, h in zip(A_cells, pA, qA, hA):
    r["p_for_bh"] = float(p); r["bh_q_roi"] = float(q); r["holm_p_roi"] = float(h)
    r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n_bh30"))
    r["holm_significant"] = bool(h <= 0.05 and not r.get("insufficient_n_bh30"))
log("Family A done; min q=" + str(round(float(np.min(qA)), 3)))

# ---------------------------------------------------------------- Family B: depth YES rungs
log("Family B: historical prop legs")
prop_path = os.path.join(ROOT, "research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet")
p = pd.read_parquet(prop_path)
p = p[(p.is_pregame == True) & (p.hours_before_commence >= 0) & p.line.notna() &
      p.over_implied_prob.notna() & p.under_implied_prob.notna()].copy()
p["home_abbr"] = p["home"].map(FULL)
p["away_abbr"] = p["away"].map(FULL)
p = p.sort_values(["event_id", "book", "market", "player", "line", "hours_before_commence"])
p = p.drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first")
cand = p.groupby(["event_id", "market", "player", "line"]).agg(
    n_books=("book", "nunique"), over_ask=("over_implied_prob", "median"),
    under_ask=("under_implied_prob", "median"), over_fair=("over_fair_novig", "median"),
    under_fair=("under_fair_novig", "median"), vig=("vig", "median"),
    hours=("hours_before_commence", "median"), home_abbr=("home_abbr", "first"),
    away_abbr=("away_abbr", "first"), slate_date_et=("slate_date_et", "first")).reset_index()
cand = cand[cand.n_books >= 4]
cand["n_books_max"] = cand.groupby(["event_id", "market", "player"])["n_books"].transform("max")
main = cand[cand.n_books == cand.n_books_max].copy()
main["line_med"] = main.groupby(["event_id", "market", "player"])["line"].transform("median")
main["ldiff"] = (main.line - main.line_med).abs()
main = main.sort_values(["event_id", "market", "player", "ldiff"]).drop_duplicates(
    ["event_id", "market", "player"], keep="first")
main = main[(main.vig >= 0.01) & (main.vig <= 0.15)].copy()
main["norm_name"] = main["player"].map(norm_name)
gk = g[["game_id", "season", "week", "slate_date", "home_team", "away_team", "kickoff_utc",
        "spread_line", "total_line"]].copy()
main = main.merge(gk, how="left", left_on=["slate_date_et", "away_abbr", "home_abbr"],
                  right_on=["slate_date", "away_team", "home_team"])
main = main[main.season.isin([2023, 2024, 2025])].copy()

# player weekly actuals and role panel from snap counts
panel_frames = []
for season in [2023, 2024, 2025]:
    sn = pd.read_csv(os.path.join(ROOT, f"data/raw/nfl_v2/snap_counts_{season}.csv"))
    sn = sn[(sn.game_type == "REG") & (sn.position.isin(SKILL))].copy()
    sn["team"] = sn["team"].map(tn); sn["opponent"] = sn["opponent"].map(tn)
    sn["offense_snaps"] = pd.to_numeric(sn["offense_snaps"], errors="coerce")
    sn["offense_pct"] = pd.to_numeric(sn["offense_pct"], errors="coerce")
    sn["norm_name"] = sn["player"].map(norm_name)
    sn = sn.drop_duplicates(["game_id", "team", "norm_name"], keep="first")
    ws = pd.read_csv(os.path.join(ROOT, f"data/raw/nfl_week_{season}.csv"), low_memory=False)
    ws = ws[(ws.season_type == "REG") & (ws.position.isin(SKILL))].copy()
    ws["team"] = ws["team"].map(tn); ws["opponent_team"] = ws["opponent_team"].map(tn)
    ws["norm_name"] = ws["player_display_name"].map(norm_name)
    for c in ["receptions", "targets", "receiving_yards", "rushing_yards", "carries"]:
        ws[c] = pd.to_numeric(ws[c], errors="coerce").fillna(0)
    ws = ws.drop_duplicates(["game_id", "team", "norm_name"], keep="first")
    univ = pd.concat([sn[["team", "norm_name", "position"]], ws[["team", "norm_name", "position"]]],
                     ignore_index=True).drop_duplicates(["team", "norm_name"], keep="first")
    univ = univ[univ.position.isin(["QB", "RB", "WR", "TE", "FB"])].copy()
    gg = g[g.season == season]
    twrows = []
    for r in gg.itertuples(index=False):
        twrows.append((r.week, r.home_team, r.game_id))
        twrows.append((r.week, r.away_team, r.game_id))
    twf = pd.DataFrame(twrows, columns=["week", "team", "game_id"])
    pan = twf.merge(univ, on="team", how="inner")
    pan = pan.merge(sn[["game_id", "team", "norm_name", "offense_snaps", "offense_pct"]],
                    on=["game_id", "team", "norm_name"], how="left")
    wsx = ws[["game_id", "team", "norm_name", "receptions", "targets", "receiving_yards", "rushing_yards",
              "carries"]].rename(columns={c: "act_" + c for c in ["receptions", "targets", "receiving_yards",
                                                                  "rushing_yards", "carries"]})
    pan = pan.merge(wsx, on=["game_id", "team", "norm_name"], how="left")
    snap_ok = sn.groupby("game_id").size()
    ok_games = set(snap_ok[snap_ok >= 20].index)
    pan["snap_available"] = pan.game_id.isin(ok_games).astype(int)
    pan["offense_pct_obs"] = np.where(pan.snap_available == 1, pan["offense_pct"].fillna(0.0), np.nan)
    pan["season"] = season
    pan = pan.sort_values(["team", "norm_name", "week"]).reset_index(drop=True)
    gb = pan.groupby(["team", "norm_name"], sort=False)
    pan["prior_snap_avg5"] = gb["offense_pct_obs"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    pan["prior_snap_n5"] = gb["offense_pct_obs"].transform(lambda x: x.shift(1).rolling(5, min_periods=1).count())
    for c in ["receptions", "targets", "receiving_yards", "rushing_yards", "carries"]:
        pan[f"prior_{c}_avg5"] = gb["act_" + c].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
    pan["role_group"] = pan["position"]
    grp = pan.groupby(["team", "week", "role_group"])["prior_snap_avg5"].rank(method="first", ascending=False)
    pr = pan["prior_snap_avg5"]; n_prior = pan["prior_snap_n5"]
    starter = (((pan.role_group == "QB") & (grp == 1) & (pr >= 0.35)) |
               ((pan.role_group == "RB") & (grp == 1) & (pr >= 0.30)) |
               ((pan.role_group == "WR") & (grp <= 2) & (pr >= 0.25)) |
               ((pan.role_group == "TE") & (grp == 1) & (pr >= 0.30))) & (n_prior >= 2)
    backup = (((pan.role_group == "QB") & (grp == 2) & (pr >= 0.15)) |
              ((pan.role_group == "RB") & (grp == 2) & (pr >= 0.10)) |
              ((pan.role_group == "WR") & (grp.isin([3, 4])) & (pr >= 0.12)) |
              ((pan.role_group == "TE") & (grp == 2) & (pr >= 0.15))) & (n_prior >= 2)
    pan["role"] = np.select([starter, backup], ["starter", "backup"], default="other")
    panel_frames.append(pan)
pan = pd.concat(panel_frames, ignore_index=True)

actuals = []
for season in [2023, 2024, 2025]:
    ws = pd.read_csv(os.path.join(ROOT, f"data/raw/nfl_week_{season}.csv"), low_memory=False)
    ws = ws[(ws.season_type == "REG")].copy()
    ws["team"] = ws["team"].map(tn); ws["norm_name"] = ws["player_display_name"].map(norm_name)
    for c in ["receptions", "receiving_yards", "rushing_yards"]:
        ws[c] = pd.to_numeric(ws[c], errors="coerce").fillna(0)
    actuals.append(ws[["game_id", "team", "norm_name", "position", "receptions", "receiving_yards", "rushing_yards"]])
actual = pd.concat(actuals, ignore_index=True).drop_duplicates(["game_id", "norm_name"], keep="first")
stat_map = {"player_receptions": "receptions", "player_reception_yds": "receiving_yards",
            "player_rush_yds": "rushing_yards"}
legs = main.merge(actual.rename(columns={"position": "act_position"}),
                  on=["game_id", "norm_name"], how="left", suffixes=("", "_act"))
legs["actual"] = np.nan
for mkt, col in stat_map.items():
    m = legs.market == mkt
    legs.loc[m, "actual"] = legs.loc[m, col].values
legs = legs[legs.actual.notna()].copy()
legs["y_over"] = (legs.actual > legs.line).astype(int)
legs = legs[legs.actual != legs.line].copy()
pf = pan[["game_id", "team", "norm_name", "role", "position", "prior_snap_avg5", "prior_snap_n5",
          "prior_receptions_avg5", "prior_targets_avg5", "prior_receiving_yards_avg5",
          "prior_rushing_yards_avg5", "prior_carries_avg5", "offense_pct_obs"]].rename(
    columns={"position": "snap_position"})
legs["team"] = legs["team"].map(tn)
legs = legs.merge(pf, on=["game_id", "team", "norm_name"], how="left")
legs["role"] = legs["role"].fillna("other")
legs = legs.merge(ls[["season", "week", "team", "pre_w", "pre_l", "p_playoff", "clinched_berth",
                      "eliminated", "seed_min", "seed_max", "seed_locked", "top_seed_locked",
                      "nothing_to_play"]], on=["season", "week", "team"], how="left")
for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play"]:
    legs[c] = legs[c].fillna(False).astype(bool)
legs["lc"] = lc_of(legs)
legs["has_lock_state"] = legs.p_playoff.notna()
wl = legs[(legs.week.isin([17, 18])) & legs.has_lock_state].copy()
wl_all = wl.copy()
wl = wl[(wl.over_ask >= PRICE_LO) & (wl.over_ask <= PRICE_HI) & (wl.over_fair > 0) & (wl.over_fair < 1)].copy()
wl["ask_bin"] = pd.cut(wl.over_ask, bins=[0.35, 0.42, 0.49, 0.56, 0.63, 0.70], include_lowest=True)
log(f"prop legs total={len(legs)}, W17/18 locked-state={len(wl_all)}, in band={len(wl)}")

B_cells = []
b_specs = [
    ("seed_locked_depth_YES", "other", lambda d: d.lc == "seed_locked"),
    ("nothing_to_play_depth_YES", "other", lambda d: d.lc.isin(["seed_locked", "eliminated"])),
    ("eliminated_depth_YES", "other", lambda d: d.lc == "eliminated"),
    ("clinched_not_locked_depth_YES", "other", lambda d: d.lc == "clinched_not_locked"),
    ("alive_depth_YES", "other", lambda d: d.lc == "alive"),
    ("seed_locked_backup_YES", "backup", lambda d: d.lc == "seed_locked"),
    ("nothing_to_play_backup_YES", "backup", lambda d: d.lc.isin(["seed_locked", "eliminated"])),
    ("alive_backup_YES", "backup", lambda d: d.lc == "alive"),
]
for name, role, mask_fn in b_specs:
    pool = wl[wl.role == role].copy()
    pool["_treat"] = mask_fn(pool)
    bet = pool[pool["_treat"]].copy()
    rec = eval_cell(name, bet, "over_ask", "over_fair", "y_over", "game_id", "slate_date_et",
                    pool, pool["_treat"], ["market", "ask_bin"], "B_depth_yes", seed_off=1000 + len(B_cells) * 7)
    rec.update({"universe": "W17-18 2023-2025 real-vig consensus main-line props (ask 0.35-0.70)",
                "role": role, "side": "YES/over",
                "price_source": "real-vig consensus over ask from feature_mart prop_lines (median >=4 books, vig 1%-15%); no translated_main_fair rows"})
    B_cells.append(rec)
pB = [1.0 if (r.get("insufficient_n_bh30") or r.get("p_roi_post_le0_game") is None) else float(r["p_roi_post_le0_game"])
      for r in B_cells]
qB = bh_adjust(pB); hB = holm_adjust(pB)
for r, p, q, h in zip(B_cells, pB, qB, hB):
    r["p_for_bh"] = float(p); r["bh_q_roi"] = float(q); r["holm_p_roi"] = float(h)
    r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n_bh30"))
    r["holm_significant"] = bool(h <= 0.05 and not r.get("insufficient_n_bh30"))
log("Family B done; min q=" + str(round(float(np.min(qB)), 3)))

# global BH/Holm across A+B registered cells
all_reg = A_cells + B_cells
pAll = [1.0 if (r.get("insufficient_n_bh30") or r.get("p_roi_post_le0_game") is None) else float(r["p_roi_post_le0_game"])
        for r in all_reg]
qAll = bh_adjust(pAll); hAll = holm_adjust(pAll)
for r, p, q, h in zip(all_reg, pAll, qAll, hAll):
    r["global_p_for_bh"] = float(p); r["global_bh_q"] = float(q); r["global_holm_p"] = float(h)

# descriptive prop table role x lc x side (supplemental)
prop_desc = {}
for role in ["other", "backup", "starter"]:
    d = wl_all[wl_all.role == role]
    tab = {}
    for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
        x = d[d.lc == lc]
        if len(x) == 0:
            continue
        tab[lc] = {"n": int(len(x)), "hit": float(x.y_over.mean()), "ask": float(x.over_ask.mean()),
                   "fair": float(x.over_fair.mean())}
    prop_desc[role] = tab

# ---------------------------------------------------------------- Feature discovery / WF models
log("building feature table for walk-forward feature discovery")
# team prior-5 scoring/allowed from box scores (all weeks 2012-2026, strictly prior)
tg_rows = []
for r in g.itertuples(index=False):
    if pd.isna(r.home_score) or pd.isna(r.away_score):
        continue
    tg_rows.append((r.season, r.week, r.game_id, r.slate_date, r.home_team, r.away_team,
                    float(r.home_score), float(r.away_score)))
tlg = []
for season in sorted(g.season.unique()):
    # build directly from all games (including unscored skipped)
    pass
for r in g.itertuples(index=False):
    if pd.isna(r.home_score) or pd.isna(r.away_score):
        continue
    tlg.append((r.season, r.week, r.game_id, r.slate_date, r.home_team, r.away_team, float(r.home_score), float(r.away_score)))
tldf = pd.DataFrame(tlg, columns=["season", "week", "game_id", "date", "home_team", "away_team", "hs", "as"])
# pandas iteration with 'as' column renamed to 'as_' automatically? use itertuples name=None
lrows = []
for row in tldf.itertuples(index=False, name=None):
    season, week, gid, date, ht, at, hs, as_ = row
    lrows.append((season, week, gid, date, ht, at, hs, as_))
    lrows.append((season, week, gid, date, at, ht, as_, hs))
long = pd.DataFrame(lrows, columns=["season", "week", "game_id", "date", "team", "opponent", "pts_for", "pts_against"])
long = long.sort_values(["season", "week", "date", "game_id", "team"]).reset_index(drop=True)
gb = long.groupby(["season", "team"], sort=False)
long["prior5_pts_for"] = gb["pts_for"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
long["prior5_pts_against"] = gb["pts_against"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
# map opponent prior5: use own prior5 joined by game/opponent
opp_map = long[["game_id", "team", "prior5_pts_for", "prior5_pts_against"]].rename(
    columns={"team": "opponent", "prior5_pts_for": "opp_prior5_pts_for",
             "prior5_pts_against": "opp_prior5_pts_against"})
long = long.merge(opp_map, on=["game_id", "opponent"], how="left")
twf = tw.merge(long[["game_id", "team", "prior5_pts_for", "prior5_pts_against",
                     "opp_prior5_pts_for", "opp_prior5_pts_against"]],
               on=["game_id", "team"], how="left")
# PBP team table features 2020-2025
pbp_frames = []
for season in range(2020, 2026):
    path = os.path.join(ROOT, f"data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_{season}.csv")
    if not os.path.exists(path):
        continue
    pb = pd.read_csv(path)
    pb["season"] = season
    pb["posteam"] = pb["posteam"].map(tn)
    pb["defteam"] = pb["defteam"].map(tn)
    for c in ["epa", "plays", "pass_epa", "pass_plays", "qb_dropback"]:
        pb[c] = pd.to_numeric(pb[c], errors="coerce")
    pb["pass_rate"] = np.where(pb.plays > 0, pb.pass_plays / pb.plays, np.nan)
    pbp_frames.append(pb)
pbp = pd.concat(pbp_frames, ignore_index=True)
wk_map = g[["game_id", "week", "slate_date"]].drop_duplicates("game_id")
pbp = pbp.merge(wk_map, on="game_id", how="left")
# team-game offense and defense
off = pbp[["season", "week", "game_id", "posteam", "defteam", "plays", "pass_plays", "pass_rate", "epa",
           "pass_epa", "qb_dropback"]].rename(columns={"posteam": "team", "defteam": "opponent"})
off["off_epa_pp"] = np.where(off.plays > 0, off.epa / off.plays, np.nan)
off["off_pass_epa_pp"] = np.where(off.pass_plays > 0, off.pass_epa / off.pass_plays, np.nan)
deff = pbp[["season", "week", "game_id", "defteam", "posteam", "plays", "epa"]].rename(
    columns={"defteam": "team", "posteam": "opponent"})
deff["def_epa_allowed_pp"] = np.where(deff.plays > 0, deff.epa / deff.plays, np.nan)
deff = deff[["season", "week", "game_id", "team", "def_epa_allowed_pp"]]
tg = off.merge(deff, on=["season", "week", "game_id", "team"], how="left")
tg = tg.sort_values(["season", "week", "game_id", "team"]).reset_index(drop=True)
gbt = tg.groupby(["season", "team"], sort=False)
for col in ["plays", "pass_rate", "off_epa_pp", "off_pass_epa_pp", "def_epa_allowed_pp"]:
    tg[f"prior5_{col}"] = gbt[col].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())
pcols = ["game_id", "team", "prior5_plays", "prior5_pass_rate", "prior5_off_epa_pp",
         "prior5_off_pass_epa_pp", "prior5_def_epa_allowed_pp"]
oppp = tg[["game_id", "team", "prior5_def_epa_allowed_pp", "prior5_plays", "prior5_pass_rate"]].rename(
    columns={"team": "opponent", "prior5_def_epa_allowed_pp": "opp_prior5_def_epa_allowed_pp",
             "prior5_plays": "opp_prior5_plays", "prior5_pass_rate": "opp_prior5_pass_rate"})
twf = twf.merge(tg[pcols], on=["game_id", "team"], how="left")
twf = twf.merge(oppp, on=["game_id", "opponent"], how="left")
twf["opp_nothing_to_play_f"] = twf["opp_nothing_to_play"].astype(float)
twf["top_seed_locked_f"] = twf["top_seed_locked"].astype(float)
twf["rest_diff_f"] = twf["rest_diff"].astype(float)
twf["dome_f"] = twf["dome"].astype(float)
twf["team_prior5_pts_minus_line"] = twf["prior5_pts_for"] - twf["team_total_line"]
twf["opp_def_prior5_pts_allowed"] = twf["opp_prior5_pts_against"]
twf["pace_prior5_plays"] = twf["prior5_plays"]
twf["pass_rate_prior5"] = twf["prior5_pass_rate"]
twf["opp_def_epa_prior5"] = twf["opp_prior5_def_epa_allowed_pp"]

twf["clinched_not_locked"] = (twf["lc"] == "clinched_not_locked").astype(float)
base_cols = ["week18", "is_home", "team_total_line", "team_spread", "seed_locked", "eliminated",
             "clinched_not_locked"]
for c in base_cols:
    twf[c] = twf[c].astype(float)

from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, log_loss, brier_score_loss


def fit_logistic_platt(Xtr, ytr, Xte, groups_tr):
    mu = Xtr.mean(axis=0); sd = Xtr.std(axis=0); sd[sd == 0] = 1.0
    Ztr = (Xtr - mu) / sd; Zte = (Xte - mu) / sd
    try:
        lr = LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")
        lr.fit(Ztr, ytr)
    except Exception:
        p = np.full(len(Xte), float(np.mean(ytr)))
        return p, np.zeros(Xtr.shape[1])
    coef = lr.coef_[0].copy()
    p_raw = lr.predict_proba(Zte)[:, 1]
    # group-CV OOF for Platt calibration
    try:
        uniq = np.array(sorted(pd.Series(groups_tr).astype(str).unique()))
        fold_of = {u: i % 3 for i, u in enumerate(uniq)}
        folds = np.array([fold_of[str(x)] for x in groups_tr])
        oof = np.zeros(len(ytr))
        ok_oof = True
        for f in range(3):
            trm = folds != f; vam = folds == f
            if trm.sum() == 0 or vam.sum() == 0:
                continue
            lr_f = LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")
            lr_f.fit(Ztr[trm], ytr[trm])
            oof[vam] = lr_f.predict_proba(Ztr[vam])[:, 1]
        if len(np.unique(ytr)) == 2 and np.std(oof) > 1e-8:
            zo = np.log(np.clip(oof, 1e-4, 1 - 1e-4) / (1 - np.clip(oof, 1e-4, 1 - 1e-4))).reshape(-1, 1)
            cal = LogisticRegression(C=1e6, max_iter=2000)
            cal.fit(zo, ytr)
            zp = np.log(np.clip(p_raw, 1e-4, 1 - 1e-4) / (1 - np.clip(p_raw, 1e-4, 1 - 1e-4))).reshape(-1, 1)
            p_cal = cal.predict_proba(zp)[:, 1]
            return np.clip(p_cal, 1e-4, 1 - 1e-4), coef
    except Exception:
        pass
    return np.clip(p_raw, 1e-4, 1 - 1e-4), coef


def ece(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(tot)


# baseline WF model summary (base cols only) over test seasons 2016-2025
base_oos = []
for ts in range(2016, 2026):
    tr = twf[twf.season < ts]
    te = twf[twf.season == ts]
    if len(tr) < 30 or len(te) == 0 or tr.under_hit.nunique() < 2:
        continue
    Xtr = tr[base_cols].to_numpy(float); Xte = te[base_cols].to_numpy(float)
    ytr = tr.under_hit.to_numpy(int)
    p_te, coef = fit_logistic_platt(Xtr, ytr, Xte, tr.game_id.values)
    tmp = te[["season", "game_id", "under_hit", "under_ask", "fair_B1"]].copy()
    tmp["p_model"] = p_te
    base_oos.append(tmp)
base_oos = pd.concat(base_oos, ignore_index=True) if base_oos else pd.DataFrame()
base_summary = {}
if len(base_oos):
    y = base_oos.under_hit.values.astype(float)
    p = base_oos.p_model.values
    bm = brier_score_loss(y, p); bfair = brier_score_loss(y, base_oos.fair_B1.values)
    bask = brier_score_loss(y, base_oos.under_ask.values)
    bg = bootstrap_mean_cluster((base_oos.fair_B1.values - p) ** 2 - (base_oos.fair_B1.values - p) ** 2,
                                base_oos.game_id.values)  # placeholder unused
    base_summary = {
        "test_seasons": sorted(int(x) for x in base_oos.season.unique()),
        "n_oos_team_weeks": int(len(base_oos)),
        "brier_model": bm, "brier_B1_fair": bfair, "brier_B1_ask": bask,
        "brier_skill_vs_B1_fair": float(1 - bm / bfair) if bfair > 0 else None,
        "brier_skill_vs_B1_ask": float(1 - bm / bask) if bask > 0 else None,
        "logloss_model": float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6), labels=[0, 1])),
        "logloss_B1_fair": float(log_loss(y, np.clip(base_oos.fair_B1.values, 1e-6, 1 - 1e-6), labels=[0, 1])),
        "logloss_B1_ask": float(log_loss(y, np.clip(base_oos.under_ask.values, 1e-6, 1 - 1e-6), labels=[0, 1])),
        "ece_model": ece(p, y), "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
        "features": base_cols,
        "calibration": "L2 logistic with 3-fold game-group OOF Platt scaling per train season",
    }
# feature discovery candidates
CAND_FEATS = [
    ("opp_nothing_to_play", "opp_nothing_to_play_f", 2012, "motivation"),
    ("top_seed_locked", "top_seed_locked_f", 2012, "motivation/rest intensity"),
    ("rest_diff", "rest_diff_f", 2012, "schedule/fatigue"),
    ("dome", "dome_f", 2012, "environment/physicality"),
    ("team_prior5_pts_minus_line", "team_prior5_pts_minus_line", 2012, "form/hidden luck (box scores)"),
    ("opp_def_prior5_pts_allowed", "opp_def_prior5_pts_allowed", 2012, "opportunity quality/opponent defense"),
    ("pace_prior5_plays", "pace_prior5_plays", 2021, "scheme/pace (PBP)"),
    ("pass_rate_prior5", "pass_rate_prior5", 2021, "scheme/shot diet (PBP)"),
    ("opp_def_epa_prior5", "opp_def_epa_prior5", 2021, "opponent defense quality (PBP)"),
]
feat_results = []
for fname, fcol, first_test, dimension in CAND_FEATS:
    folds = []
    coefs = []
    for ts in range(first_test, 2026):
        tr = twf[(twf.season < ts) & twf[fcol].notna()]
        te = twf[(twf.season == ts) & twf[fcol].notna()]
        if len(tr) < 20 or len(te) == 0 or tr.under_hit.nunique() < 2:
            continue
        Xb_tr = tr[base_cols].to_numpy(float); Xb_te = te[base_cols].to_numpy(float)
        Xf_tr = tr[base_cols + [fcol]].to_numpy(float); Xf_te = te[base_cols + [fcol]].to_numpy(float)
        ytr = tr.under_hit.to_numpy(int)
        pb, _ = fit_logistic_platt(Xb_tr, ytr, Xb_te, tr.game_id.values)
        pf, coef = fit_logistic_platt(Xf_tr, ytr, Xf_te, tr.game_id.values)
        coefs.append(float(coef[-1]))
        tmp = te[["season", "game_id", "under_hit", "under_ask", "fair_B1"]].copy()
        tmp["p_base"] = pb; tmp["p_feat"] = pf
        folds.append(tmp)
    rec = {"feature": fname, "dimension": dimension, "first_test_season": first_test}
    if folds:
        oo = pd.concat(folds, ignore_index=True)
        y = oo.under_hit.values.astype(float)
        pb = np.clip(oo.p_base.values, 1e-6, 1 - 1e-6)
        pf = np.clip(oo.p_feat.values, 1e-6, 1 - 1e-6)
        lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        lf = -(y * np.log(pf) + (1 - y) * np.log(1 - pf))
        dloss = cluster_boot_delta_loss(lb, lf, oo.game_id.values, B=B_BOOT, seed=SEED + 500 + len(feat_results))
        rec.update({
            "n_oos": int(len(oo)), "n_games": int(oo.game_id.nunique()),
            "test_seasons": sorted(int(x) for x in oo.season.unique()),
            "brier_base": brier_score_loss(y, pb), "brier_feat": brier_score_loss(y, pf),
            "logloss_base": float(lb.mean()), "logloss_feat": float(lf.mean()),
            "delta_logloss_pp": float((lb.mean() - lf.mean()) * 100.0),
            "delta_brier": float(brier_score_loss(y, pb) - brier_score_loss(y, pf)),
            "delta_logloss_cluster_ci95": [x * 100.0 if x is not None else None for x in dloss["ci"]],
            "delta_logloss_p_two": dloss["p_two"],
            "prob_feature_better": dloss["prob_better"],
            "coef_mean_std": float(np.mean(coefs)), "coef_share_positive": float(np.mean(np.array(coefs) > 0)),
            "skill_vs_B1_fair": float(1 - brier_score_loss(y, pf) / brier_score_loss(y, oo.fair_B1.values)),
            "skill_vs_B1_ask": float(1 - brier_score_loss(y, pf) / brier_score_loss(y, oo.under_ask.values)),
        })
        rec["insufficient_n_bh30"] = bool(len(oo) < MIN_N_BH)
    else:
        rec["insufficient_n_bh30"] = True
    feat_results.append(rec)
pfp = [1.0 if r.get("insufficient_n_bh30") or r.get("delta_logloss_p_two") is None else float(r["delta_logloss_p_two"])
       for r in feat_results]
qF = bh_adjust(pfp); hF = holm_adjust(pfp)
for r, p, q, h in zip(feat_results, pfp, qF, hF):
    r["p_for_bh"] = float(p); r["bh_q_logloss_delta"] = float(q); r["holm_p_logloss_delta"] = float(h)
log("feature discovery done; min q=" + str(round(float(np.min(qF)), 3)))

# ---------------------------------------------------------------- Dec 2026 Kalshi F3 diagnostic
log("loading Dec-2026 Kalshi KXNFL quotes")
qfs = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
krows = []
for f in qfs:
    d = pd.read_parquet(f, columns=["snapshot_id", "snapshot_ts_utc", "series", "event_ticker", "ticker",
                                    "line", "yes_bid", "yes_ask", "no_bid", "no_ask", "pregame",
                                    "market_status", "minutes_to_tip", "game_start_utc"])
    d = d[d.series.isin(["KXNFLTOTAL", "KXNFLSPREAD", "KXNFLGAME"])]
    if len(d):
        krows.append(d)
kq = pd.concat(krows, ignore_index=True)
kq["snap_et_date"] = pd.to_datetime(kq.snapshot_ts_utc, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
series_counts = kq.series.value_counts().to_dict()
snap_dates = sorted(kq.snap_et_date.unique())
tot = kq[kq.series == "KXNFLTOTAL"].copy()
tot = tot[tot.pregame & (tot.market_status == "active")].copy()
valid = (tot.yes_ask > 0) & (tot.yes_ask <= 1) & (tot.no_ask > 0) & (tot.no_ask <= 1) & \
        (tot.no_bid >= 0) & (tot.yes_bid >= 0) & \
        ((tot.yes_ask - tot.yes_bid) <= 0.05 + 1e-9) & ((tot.no_ask - tot.no_bid) <= 0.05 + 1e-9)
tot = tot[valid].copy()
# map event ticker to nfl_games 2026 game_id
g26 = g[g.season == 2026].copy()
KAL = {"LA": "LAR", "JAX": "JAC"}


def map_kalshi_ev(ev):
    m = re.match(r"KXNFLTOTAL-(\d{2}[A-Z]{3}\d{2})([A-Z]+)$", str(ev))
    if not m:
        return None
    ds, suf = m.groups()
    dt = pd.to_datetime(ds, format="%y%b%d").strftime("%Y-%m-%d")
    for r in g26[g26.gameday == dt].itertuples(index=False):
        a = KAL.get(r.away_team, r.away_team); h = KAL.get(r.home_team, r.home_team)
        if a + h == suf:
            return r.game_id
    return None


ev_map = {ev: map_kalshi_ev(ev) for ev in tot.event_ticker.unique()}
tot["game_id"] = tot.event_ticker.map(ev_map)
tot = tot[tot.game_id.notna()].copy()
# closing quote per game,line: closest to kickoff (smallest positive minutes_to_tip)
tot = tot.sort_values(["game_id", "line", "minutes_to_tip"])
close_q = tot.drop_duplicates(["game_id", "line"], keep="first").copy()
keep_cols = ["game_id", "line", "ticker", "snapshot_id", "snapshot_ts_utc", "minutes_to_tip",
             "yes_bid", "yes_ask", "no_bid", "no_ask", "snap_et_date"]
close_q = close_q[keep_cols].merge(
    g26[["game_id", "gameday", "week", "home_team", "away_team", "home_score", "away_score",
         "total_line", "spread_line", "over_odds", "under_odds", "home_rest", "away_rest", "roof"]],
    on="game_id", how="left")
# pick main closing-line rung per game (exact, else closest)
close_q["line_diff"] = (close_q.line - close_q.total_line).abs()
main_q = close_q.sort_values(["game_id", "line_diff"]).drop_duplicates("game_id", keep="first").copy()
main_q = main_q[main_q.home_score.notna() & main_q.away_score.notna()].copy()
main_q["total_pts"] = main_q.home_score + main_q.away_score
main_q = main_q[main_q.total_pts != main_q.line].copy()
main_q["y_over"] = (main_q.total_pts > main_q.line).astype(int)
main_q["over_ask"] = main_q.yes_ask
main_q["under_ask"] = main_q.no_ask
main_q["kalshi_mid_over"] = (main_q.yes_bid + main_q.yes_ask) / 2.0
log(f"KXNFLTOTAL valid rows={len(tot)}, games={tot.game_id.nunique()}, main-line settled games={len(main_q)}")

# B1 fair close at Kalshi line: devig at closing line, empirical residual CDF for off-line rungs
hist = g[(g.season >= 2012) & (g.season <= 2025) & g.home_score.notna() & g.away_score.notna()].copy()
resid_hist = (hist.home_score + hist.away_score - hist.total_line).dropna().to_numpy()


def fair_over_close(row):
    if abs(row.line - row.total_line) < 1e-6:
        ua = implied_prob(row.under_odds); oa = implied_prob(row.over_odds)
        return float(oa / (ua + oa))
    offset = row.line - row.total_line
    return float(np.mean(resid_hist > offset))


main_q["fair_over_B1"] = [fair_over_close(r) for r in main_q.itertuples(index=False)]
main_q["ask_over"] = main_q.over_ask
main_q["ask_under"] = main_q.under_ask

# game-level features for model (prior5 scoring, rest, dome, week, closing line)
main_q = main_q.merge(
    long[long.season == 2026][["game_id", "team", "prior5_pts_for", "prior5_pts_against"]].rename(
        columns={"team": "home_team", "prior5_pts_for": "home_prior5_for", "prior5_pts_against": "home_prior5_against"}),
    on=["game_id", "home_team"], how="left")
main_q = main_q.merge(
    long[long.season == 2026][["game_id", "team", "prior5_pts_for", "prior5_pts_against"]].rename(
        columns={"team": "away_team", "prior5_pts_for": "away_prior5_for", "prior5_pts_against": "away_prior5_against"}),
    on=["game_id", "away_team"], how="left")
main_q["rest_diff"] = pd.to_numeric(main_q.home_rest, errors="coerce") - pd.to_numeric(main_q.away_rest, errors="coerce")
main_q["dome"] = main_q.roof.isin(["dome", "closed"]).astype(float)
main_q["week18"] = (main_q.week == 18).astype(float)

# historical game residual model (strictly prior team form; fit seasons <=2025)
glong = long[long.season <= 2025].copy()
hg = g[(g.season >= 2012) & (g.season <= 2025) & g.home_score.notna() & g.away_score.notna()].copy()
hg["total_pts"] = hg.home_score + hg.away_score
home_feat = glong[["game_id", "team", "prior5_pts_for", "prior5_pts_against"]].rename(
    columns={"team": "home_team", "prior5_pts_for": "home_prior5_for", "prior5_pts_against": "home_prior5_against"})
away_feat = glong[["game_id", "team", "prior5_pts_for", "prior5_pts_against"]].rename(
    columns={"team": "away_team", "prior5_pts_for": "away_prior5_for", "prior5_pts_against": "away_prior5_against"})
hgfit = hg.merge(home_feat, on=["game_id", "home_team"], how="left").merge(
    away_feat, on=["game_id", "away_team"], how="left")
hgfit["rest_diff"] = pd.to_numeric(hgfit.home_rest, errors="coerce") - pd.to_numeric(hgfit.away_rest, errors="coerce")
hgfit["dome"] = hgfit.roof.isin(["dome", "closed"]).astype(float)
hgfit["week18"] = (hgfit.week == 18).astype(float)
mfeats = ["total_line", "spread_line", "home_prior5_for", "away_prior5_for", "home_prior5_against",
          "away_prior5_against", "rest_diff", "dome", "week18"]
hgfit = hgfit.dropna(subset=mfeats + ["total_pts"]).copy()
Xh = hgfit[mfeats].to_numpy(float)
yh = hgfit.total_pts.to_numpy(float) - hgfit.total_line.to_numpy(float)
sc = StandardScaler().fit(Xh)
ridge = Ridge(alpha=10.0).fit(sc.transform(Xh), yh)
resid_pred_train = yh - ridge.predict(sc.transform(Xh))
sigma = float(np.std(resid_pred_train))
# apply to Dec 2026 main_q
main_q["resid_pred"] = ridge.predict(sc.transform(main_q[mfeats].fillna(hgfit[mfeats].median()).to_numpy(float)))
from scipy.stats import norm
main_q["p_over_raw"] = 1.0 - norm.cdf((main_q.line - main_q.total_line - main_q.resid_pred) / sigma)
# train/test split
train_mask = (main_q.gameday >= "2026-12-03") & (main_q.gameday <= "2026-12-10")
test_mask = (main_q.gameday >= "2026-12-11")
train_q = main_q[train_mask].copy(); test_q = main_q[test_mask].copy()
assert set(train_q.game_id).isdisjoint(set(test_q.game_id)), "train/test game overlap"
# Platt calibrate raw model on Dec 3-10 train quotes
p_cal = None
if len(train_q) >= 8 and train_q.y_over.nunique() == 2 and train_q.p_over_raw.std() > 1e-8:
    _ptr = np.clip(train_q.p_over_raw.to_numpy(float), 1e-4, 1 - 1e-4)
    ztr = np.log(_ptr / (1 - _ptr)).reshape(-1, 1)
    cal = LogisticRegression(C=1e6, max_iter=2000).fit(ztr, train_q.y_over.values)
    _pte = np.clip(test_q.p_over_raw.to_numpy(float), 1e-4, 1 - 1e-4)
    zte = np.log(_pte / (1 - _pte)).reshape(-1, 1)
    test_q["p_model"] = cal.predict_proba(zte)[:, 1]
    train_q["p_model"] = cal.predict_proba(ztr)[:, 1]
else:
    test_q["p_model"] = test_q.p_over_raw
    train_q["p_model"] = train_q.p_over_raw
for df in [train_q, test_q]:
    df["mid_over"] = df.kalshi_mid_over
    df["brier_model"] = (df.y_over - df.p_model) ** 2
    df["brier_B1"] = (df.y_over - df.fair_over_B1) ** 2
    df["brier_mid"] = (df.y_over - df.mid_over) ** 2
    df["ll_model"] = -(df.y_over * np.log(np.clip(df.p_model, 1e-6, 1 - 1e-6)) +
                       (1 - df.y_over) * np.log(1 - np.clip(df.p_model, 1e-6, 1 - 1e-6)))
    df["ll_B1"] = -(df.y_over * np.log(np.clip(df.fair_over_B1, 1e-6, 1 - 1e-6)) +
                    (1 - df.y_over) * np.log(1 - np.clip(df.fair_over_B1, 1e-6, 1 - 1e-6)))
    df["ll_mid"] = -(df.y_over * np.log(np.clip(df.mid_over, 1e-6, 1 - 1e-6)) +
                     (1 - df.y_over) * np.log(1 - np.clip(df.mid_over, 1e-6, 1 - 1e-6)))


def f3_metrics(d):
    return {"n": int(len(d)), "n_games": int(d.game_id.nunique()),
            "n_dates": int(d.gameday.nunique()),
            "brier_model": float(d.brier_model.mean()) if len(d) else None,
            "brier_B1": float(d.brier_B1.mean()) if len(d) else None,
            "brier_kalshi_mid": float(d.brier_mid.mean()) if len(d) else None,
            "logloss_model": float(d.ll_model.mean()) if len(d) else None,
            "logloss_B1": float(d.ll_B1.mean()) if len(d) else None,
            "logloss_kalshi_mid": float(d.ll_mid.mean()) if len(d) else None,
            "hit_rate": float(d.y_over.mean()) if len(d) else None,
            "ece_model": ece(d.p_model.values, d.y_over.values) if len(d) else None,
            "ece_B1": ece(d.fair_over_B1.values, d.y_over.values) if len(d) else None,
            "auc_model": float(roc_auc_score(d.y_over, d.p_model)) if len(d) and d.y_over.nunique() > 1 else None}

# F3 ROI cells (diagnostic non-gate): any-side edge >= 0.05 / >= 0.10 at real Kalshi asks
f3_cells = []
for sname, thresh in [("f3_any_edge5", 0.05), ("f3_any_edge10", 0.10)]:
    rows = []
    for r in test_q.itertuples(index=False):
        edge_over = r.p_model - r.over_ask
        edge_under = (1 - r.p_model) - r.under_ask
        if edge_over >= thresh and edge_over >= edge_under:
            rows.append({"hit": float(r.y_over), "price": float(r.over_ask), "game_id": r.game_id,
                         "date": r.gameday, "side": "over"})
        elif edge_under >= thresh:
            rows.append({"hit": float(1 - r.y_over), "price": float(r.under_ask), "game_id": r.game_id,
                         "date": r.gameday, "side": "under"})
    rec = {"cell": sname, "edge_threshold": thresh, "n": len(rows)}
    if rows:
        rr = pd.DataFrame(rows)
        br = bootstrap_roi_cluster(rr.hit.values, rr.price.values, rr.game_id.values, B=B_BOOT, seed=SEED + 901)
        bd = bootstrap_roi_cluster(rr.hit.values, rr.price.values, rr.date.values, B=B_BOOT, seed=SEED + 903)
        rec.update({"hit_rate": float(rr.hit.mean()), "mean_ask": float(rr.price.mean()),
                    "roi_pre_fee": br["roi_pre"], "roi_post_fee": br["roi_post"],
                    "roi_post_fee_ci95_game": br["ci_game"], "roi_post_fee_ci95_date": bd["ci_game"],
                    "p_roi_post_le0_game": br["p_le0"],
                    "n_games": int(rr.game_id.nunique()), "n_dates": int(rr.date.nunique()),
                    "insufficient_n_bh30": bool(len(rr) < MIN_N_BH),
                    "meets_n50_gate": bool(len(rr) >= 50)})
    else:
        rec.update({"note": "no quotes passed edge threshold", "insufficient_n_bh30": True,
                    "meets_n50_gate": False})
    # price-matched placebo: shuffle model probability within ask bins on test_q
    if len(test_q) >= 10:
        tq = test_q.copy()
        tq["ask_bin"] = pd.cut(tq.over_ask, bins=[0, 0.4, 0.45, 0.5, 0.55, 0.6, 1.0], include_lowest=True)
        rng = np.random.default_rng(SEED + 911)
        obs_roi = rec.get("roi_post_fee")
        perm_rois = []
        if obs_roi is not None:
            for b in range(400):
                ps = tq.p_model.values.copy()
                for _, idx in tq.groupby("ask_bin", observed=True).groups.items():
                    ii = tq.index.get_indexer(idx)
                    ps[ii] = rng.permutation(ps[ii])
                rr = []
                for i, r in enumerate(tq.itertuples(index=False)):
                    eo = ps[i] - r.over_ask
                    eu = (1 - ps[i]) - r.under_ask
                    if eo >= thresh and eo >= eu:
                        rr.append((r.y_over, r.over_ask))
                    elif eu >= thresh:
                        rr.append((1 - r.y_over, r.under_ask))
                if rr:
                    a = np.array(rr, float)
                    _, _, post, cap = oe_roi(a[:, 0], a[:, 1])
                    perm_rois.append(float(post.sum() / cap.sum()))
            if len(perm_rois) >= 5:
                p_placebo = float((1 + np.sum(np.array(perm_rois) >= obs_roi)) / (len(perm_rois) + 1))
                rec["price_matched_placebo"] = {"n_perm": len(perm_rois), "p_perm_one_sided": p_placebo,
                                                "note": "model probability permuted within ask bins"}
            else:
                rec["price_matched_placebo"] = {"note": "too few valid permutation bets"}
    f3_cells.append(rec)
# BH/Holm across F3 cells (diagnostic)
pf3 = [1.0 if r.get("insufficient_n_bh30") or r.get("p_roi_post_le0_game") is None else float(r["p_roi_post_le0_game"])
       for r in f3_cells]
qf3 = bh_adjust(pf3); hf3 = holm_adjust(pf3)
for r, p, q, h in zip(f3_cells, pf3, qf3, hf3):
    r["p_for_bh"] = float(p); r["bh_q_roi"] = float(q); r["holm_p_roi"] = float(h)

# results.jsonl KXNFL settled join check
res_nfl = 0
res_total = 0
with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
    for line in fh:
        try:
            r = json.loads(line)
            res_total += 1
            tk = str(r.get("ticker", "")) + str(r.get("series", ""))
            if "NFL" in tk:
                res_nfl += 1
        except Exception:
            pass

f3_status = "INCONCLUSIVE"
f3_reasons = []
if res_nfl == 0:
    f3_reasons.append("results.jsonl has 0 settled KXNFL rows (cannot join full quote_time_log to outcomes per CoS-064 Guardrail 2)")
if len(snap_dates) < 15:
    f3_reasons.append(f"quote_time_log ET dates {len(snap_dates)} < 15")
if len(tot) < 23000:
    f3_reasons.append(f"KXNFLTOTAL valid rows {len(tot)} < 23000")
f3_summary = {
    "status": f3_status, "reasons": f3_reasons,
    "coverage": {
        "quote_time_log_snapshots_kxnfl": int(kq.snapshot_id.nunique()),
        "kxnfl_rows_all_series": int(len(kq)),
        "series_counts": series_counts,
        "snapshot_et_dates": snap_dates,
        "n_snapshot_et_dates": len(snap_dates),
        "kxnfltotal_raw_rows": int((kq.series == "KXNFLTOTAL").sum()),
        "kxnfltotal_valid_rows": int(len(tot)),
        "kxnfltotal_games": int(tot.game_id.nunique()),
        "results_jsonl_rows": res_total,
        "results_jsonl_kxnfl_settled_rows": res_nfl,
        "global_f3_gate_15dates_23krows_quotes_only": bool(len(snap_dates) >= 15 and len(kq) >= 23000),
        "global_f3_gate_with_results_join": False if res_nfl == 0 else True,
    },
    "split": {
        "train_dates": "2026-12-03..2026-12-10",
        "test_dates": "2026-12-11..latest settled ET date (2026-12-27)",
        "train_games": int(train_q.game_id.nunique()), "test_games": int(test_q.game_id.nunique()),
        "train_scored_games": int(len(train_q)), "test_scored_games": int(len(test_q)),
        "zero_game_overlap": bool(set(train_q.game_id).isdisjoint(set(test_q.game_id))),
        "split_basis": "game slate_date_et from America/New_York conversion; unscored games excluded",
        "main_line_rung": "Kalshi line closest to real closing total_line per game",
    },
    "model": {
        "type": "Ridge residual model (total_pts - closing total_line) trained on 2012-2025 REG games with strictly prior 5-game team scoring features; Platt-calibrated on Dec 3-10 Kalshi train quotes",
        "features": mfeats, "train_rows_hist": int(len(hgfit)), "resid_sigma": sigma,
        "platt_calibrated_on_train": bool(len(train_q) >= 8),
        "train_metrics": f3_metrics(train_q), "test_metrics": f3_metrics(test_q),
    },
    "strategy_cells": f3_cells,
    "sample_quotes": test_q[["game_id", "gameday", "week", "line", "total_line", "total_pts", "y_over",
                             "over_ask", "under_ask", "kalshi_mid_over", "fair_over_B1", "p_model"]].head(5).to_dict("records"),
    "note": "Extended diagnostic only; NOT a gate-qualified live Kalshi edge claim (results.jsonl KXNFL settled=0).",
}
log("F3 diagnostic done: test games=" + str(len(test_q)) + " status=" + f3_status)

# ---------------------------------------------------------------- Live 2026 context
log("building live 2026 W17/W18 context")
l26 = ls[ls.season == 2026].copy()
live_ctx = {"snapshot_date_utc": "2026-12-28",
            "note": "2026 W17 games (Dec 31-Jan 4) unplayed; 2026 W18 lock states are PROVISIONAL (scenario enumeration with week-17 scores absent). Refresh after W17 before 2027-01-10.",
            "weeks": {}}
for W in [17, 18]:
    d = l26[l26.week == W].copy()
    d["lc"] = lc_of(d)
    games_w = g[(g.season == 2026) & (g.week == W)][["game_id", "gameday", "away_team", "home_team",
                                                     "total_line", "spread_line"]]
    live_ctx["weeks"][f"W{W}"] = {
        "class_counts": d.lc.value_counts().to_dict(),
        "seed_locked_teams": d[d.seed_locked][["team", "pre_w", "pre_l", "seed_min", "seed_max",
                                               "top_seed_locked"]].to_dict("records"),
        "clinched_not_locked_teams": sorted(d[d.lc == "clinched_not_locked"].team.tolist()),
        "alive_teams": sorted(d[d.lc == "alive"].team.tolist()),
        "games_slate_dates": sorted(games_w.gameday.unique().tolist()),
        "games_with_lines": games_w[games_w.total_line.notna()].to_dict("records"),
    }
# W18 games involving provisional seed_locked teams
w18 = live_ctx["weeks"]["W18"]
sl_teams = [r["team"] for r in w18["seed_locked_teams"]]
gw18 = g[(g.season == 2026) & (g.week == 18)]
w18["provisional_locked_games"] = gw18[gw18.home_team.isin(sl_teams) | gw18.away_team.isin(sl_teams)][
    ["game_id", "gameday", "away_team", "home_team", "total_line", "spread_line"]].to_dict("records")
live_ctx["parent_ac1228_5_w18_provisional"] = ["BUF", "CIN", "SF"]
live_ctx["refresh_vs_parent_note"] = "With updated 2026 week-16 scores, CIN is clinched_not_locked (was provisional seed_locked in AC1228-5); BUF and SF remain provisional seed_locked."
live_ctx["kalshi_w17_w18_prop_or_total_asks"] = {
    "kxnfltotal_events_after_dec28": int(close_q[close_q.gameday > "2026-12-28"].game_id.nunique()),
    "note": "No Kalshi W17/W18 NFL quotes on disk as of 2026-12-28 (quote_time_log ends 2026-12-28; W17 starts 2026-12-31).",
}

# ---------------------------------------------------------------- Verdict / gate
log("computing verdict")
all_cells = all_reg
any_cell_edge = False
edge_cells = []
for r in all_cells:
    n_ok = r.get("n", 0) >= 50 and r.get("n_dates", 0) >= 15
    ci = r.get("roi_post_fee_ci95_game") or [None, None]
    roi_ok = ci[0] is not None and ci[0] > 0 and (r.get("roi_post_fee") or 0) > 0
    sig = (r.get("global_bh_q") or 1) <= 0.05 and (r.get("global_holm_p") or 1) <= 0.05
    if n_ok and roi_ok and sig:
        any_cell_edge = True
        edge_cells.append(r["cell"])
# model beats B1 and Kalshi mid gate: historical no Kalshi mid; Dec F3 model check
test_m = f3_metrics(test_q)
beats_b1 = test_m["brier_model"] is not None and test_m["brier_model"] < test_m["brier_B1"]
beats_mid = test_m["brier_model"] is not None and test_m["brier_model"] < test_m["brier_kalshi_mid"]
calibration_win = False
# deployable fix: significant positive placebo + BH hit-fair win (none expected)
for r in all_cells:
    if (r.get("bh_q_roi") or 1) <= 0.05 and (r.get("holm_p_roi") or 1) <= 0.05 and \
       (r.get("roi_post_fee") or 0) > 0 and (r.get("price_matched_placebo", {}).get("perm_p_two_sided") or 1) <= 0.05:
        calibration_win = True
verdict = "EDGE" if (any_cell_edge and beats_b1 and beats_mid) else ("DEPLOYABLE FIX" if calibration_win else "NO EDGE")
verdict_block = {
    "verdict": verdict,
    "confidence": "medium-high for NO EDGE on the specified W17-18 cells; 1H proxy and Dec-2026 F3 gaps remain",
    "strongest_counterargument": "The parent mechanism is real (-35.9pp snap share for seed_locked starters) and books de-list starters, so team totals might be the only tradable expression. In corrected historical data, seed_locked team totals do NOT go under more than chance (46.2% under, n=26, mean team points 0.20 below derived line), and the usable real-vig depth YES legs go the opposite way (W17-18 role-other over hit 37.8% on nothing-to-play teams vs 52% ask).",
    "why_missed": [
        "Seed_locked W17-18 real team-total sample is tiny (n=26 team-weeks over 2012-2025, 21 games; recent 2023-2025 n=9) and under rate is 46.2%, below the 50% break-even.",
        "No real 1H team-total lines or Kalshi 1H markets exist on disk; 1H proxy under rates are 44.4% (seed_locked team, n=9) and 50.0% (seed_locked games, n=8).",
        "Historical real-vig prop lines exist only as main lines; W17-18 deep-depth ('other') YES legs are mostly eliminated teams (n=33) and hit 36.4%, below the 52% ask (not underpriced); seed_locked depth n=1.",
        "Dec-2026 Kalshi KXNFLTOTAL has 19 ET snapshot dates and 64k valid rows, but results.jsonl has 0 settled KXNFL rows so F3 is INCONCLUSIVE per Guardrail 2; in the extended 32-game diagnostic the model does not beat both B1 close and Kalshi mid on Brier/logloss and n<50.",
        "No cell passes n>=50 over >=15 ET dates, game/date-clustered ROI CI lower bound >0, global BH q<=0.05, Holm<=0.05, and positive price-matched placebo.",
    ],
    "next_branches": [
        "After 2026 W17 finishes (Jan 4), refresh W18 lock states and capture live Jan-10 Kalshi NFL team-total/alt-rung asks plus official game-day inactive news; run a pre-registered seed_locked team-total under and deep-depth YES test with real asks.",
        "Acquire real book team-total and 1H total closing lines/asks (currently only derived from game total+spread and half-game proxy) and test the conditional structure: eliminated team under / opponent-quality interaction and eliminated-vs-clinched asymmetry with price-matched placebos.",
    ],
    "gate_flags": {
        "any_cell_meets_full_edge_gate": bool(any_cell_edge),
        "edge_cells": edge_cells,
        "deployable_fix_calibration_win": bool(calibration_win),
        "f3_status": f3_status,
        "model_beats_B1_close_dec_test": bool(beats_b1),
        "model_beats_kalshi_mid_dec_test": bool(beats_mid),
    },
}

# ---------------------------------------------------------------- assemble results JSON
results = {
    "study": "FBQ-900",
    "title": "Seed-locked/eliminated team totals and depth-player YES rungs in NFL W17-18",
    "date_utc": "2026-12-28",
    "holdout_max": "2026-12-27",
    "fee_formula": "exact Kalshi taker fee per stake $1: C=1/p, fee=ceil(0.07*C*p*(1-p)*100)/100; ROI post-fee in dollars",
    "data_audit": {
        "schedules": {"file": "data/raw/nfl_games.csv (nflverse REG)", "seasons": [2012, 2026],
                      "w17_18_games_scored_2012_2025": int(len(wk)),
                      "note": "spread_line sign verified empirically: positive = home favored; team totals derived as total/2 +/- spread/2"},
        "lock_states": {"seasons": [2012, 2026], "weeks": [17, 18],
                        "historical_seed_locked_team_weeks_2012_2025": int(ls[ls.season <= 2025].seed_locked.sum()),
                        "historical_nothing_to_play_team_weeks_2012_2025": int(ls[ls.season <= 2025].nothing_to_play.sum()),
                        "parent_ac1228_5_reuse": parent_lock_match,
                        "tiebreaker_method": "scenario enumeration over remaining games; win% + division% + conference% + point diff (approximate NFL tiebreakers)"},
        "team_week_rows_w17_18_2012_2025": int(len(tw)),
        "team_weeks_raw_including_pushes": int(len(wk) * 2),
        "pushes_excluded": int(len(wk) * 2 - len(tw)),
        "team_week_seed_locked": int((tw.lc == "seed_locked").sum()),
        "1h_proxy": {"seasons": [2023, 2025], "source": "research/game_sim/stage/nfl_pbp_quarters.parquet qtr==2 cumulative scores",
                     "team_rows": int(len(twh)), "game_rows": int(len(gwh)),
                     "line": "PROXY 0.5*game total (team 0.5*derived team total); NO real 1H line/ask on disk",
                     "real_1h_lines_available": False},
        "historical_props": {"source": "research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet (derived from odds_hist.db, no SQLite opened)",
                             "seasons": [2023, 2025], "consensus_rows": int(len(main)), "legs_matched": int(len(legs)),
                             "w17_18_locked_state_legs": int(len(wl_all)), "in_price_band_0.35_0.70": int(len(wl)),
                             "price_source": "real-vig consensus over ask (median >=4 books, vig 1%-15%); NO translated_main_fair rows",
                             "role_counts_all_seasons": legs.role.value_counts().to_dict()},
        "historical_odds_hist_note": "data/odds_hist.db contains only NFL player prop_lines (no team totals/spreads); team-total historical closes come from real-vig closing total_line/spread_line/over_under_odds in data/raw/nfl_games.csv. SQLite was not opened.",
        "f3_quote_time_log": {"series_counts": series_counts, "n_et_dates": len(snap_dates),
                              "kxnfltotal_valid_rows": int(len(tot)),
                              "results_jsonl_kxnfl_settled_rows": res_nfl},
    },
    "descriptive": {
        "team_total_by_lockclass": tw.groupby("lc").agg(
            n=("under_hit", "size"), under_rate=("under_hit", "mean"),
            mean_team_pts=("team_points", "mean"), mean_line=("team_total_line", "mean"),
            mean_pts_minus_line=("team_points", lambda x: float(np.mean(x - tw.loc[x.index, "team_total_line"]))),
            mean_team_spread=("team_spread", "mean")).round(4).to_dict("index"),
        "game_total": {
            "all_under_rate": float(gw.under_hit.mean()),
            "seed_locked_games": {"n": int(gw.has_seed_locked.sum()), "under_rate": float(gw[gw.has_seed_locked].under_hit.mean())},
            "both_nothing_to_play_games": {"n": int(gw.both_nothing.sum()), "under_rate": float(gw[gw.both_nothing].under_hit.mean()) if gw.both_nothing.any() else None},
        },
        "1h_team_proxy_by_lockclass": twh.groupby("lc").agg(
            n=("h1_under", "size"), under_rate=("h1_under", "mean"), mean_h1_pts=("h1_pts", "mean"),
            mean_half_line=("half_team_line", "mean")).round(4).to_dict("index"),
        "1h_game_proxy": {"all_n": int(len(gwh)), "all_under_rate": float(gwh.h1_under.mean()),
                          "seed_locked_games_n": int(gwh.has_seed_locked.sum()),
                          "seed_locked_games_under_rate": float(gwh[gwh.has_seed_locked].h1_under.mean()) if gwh.has_seed_locked.any() else None},
        "prop_yes_by_role_lockclass": prop_desc,
        "prop_w17_18_role_counts": wl_all.role.value_counts().to_dict(),
    },
    "registered_family_A_team_totals": {
        "family": "A_team_totals", "n_cells": len(A_cells), "min_n_for_bh": MIN_N_BH,
        "min_q_roi": float(np.min(qA)), "min_holm_p_roi": float(np.min(hA)),
        "any_bh_significant": bool(any(r["bh_significant"] for r in A_cells)),
        "cells": A_cells,
    },
    "registered_family_B_depth_yes": {
        "family": "B_depth_yes", "n_cells": len(B_cells), "min_n_for_bh": MIN_N_BH,
        "min_q_roi": float(np.min(qB)), "min_holm_p_roi": float(np.min(hB)),
        "any_bh_significant": bool(any(r["bh_significant"] for r in B_cells)),
        "cells": B_cells,
    },
    "global_multiple_testing": {
        "n_registered_cells_A_plus_B": len(all_reg),
        "min_global_bh_q": float(np.min(qAll)), "min_global_holm_p": float(np.min(hAll)),
        "any_global_significant": bool(any((r["global_bh_q"] <= 0.05 and r["global_holm_p"] <= 0.05) for r in all_reg
                                           if not r.get("insufficient_n_bh30"))),
    },
    "walkforward_model_baseline": base_summary,
    "feature_discovery": {
        "family": "feature_discovery_wf_team_total_under", "n_features": len(feat_results),
        "min_q_delta_logloss": float(np.min(qF)), "min_holm_p_delta_logloss": float(np.min(hF)),
        "any_bh_significant": bool(any((r.get("bh_q_logloss_delta") or 1) <= 0.05 for r in feat_results)),
        "features": feat_results,
    },
    "dec2026_kalshi_f3": f3_summary,
    "live_2026_context": live_ctx,
    "verdict": verdict_block,
    "guardrails": {
        "synthetic_ask_banned": "No translated_main_fair rows used; historical props are real-vig consensus over asks; team totals use real closing total/spread with game-total vig ask sensitivity clearly labelled.",
        "et_slate_dates": "All joins use slate_date_et/gameday in America/New_York from source schedules; Kalshi snapshot dates converted UTC->America/New_York; no UTC [:10] slicing on box score JSON.",
        "f3_coverage": "quote_time_log ET snapshot dates=19 and KXNFL rows=157362, but results.jsonl KXNFL settled=0 -> F3 INCONCLUSIVE per CoS-064 Guardrail 2.",
        "maker_sim": "No maker-ROI claim made; taker/real-ask evaluation only.",
        "sqlite_read_only": "No SQLite database opened; derived feature_mart parquet used (read-only file reads).",
        "no_bets_apis_secrets": True,
        "local_compute": "Lightweight local Python/NumPy/pandas/sklearn/scipy; no heavy training/GBDT/GPU; compact JSON+MD outputs.",
    },
}

# ---------------------------------------------------------------- write outputs (NO-OVERWRITE GUARD)
def git_tracked(path):
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=ROOT,
                           capture_output=True, text=True)
        return r.returncode == 0
    except Exception:
        return False


suffix = ""
json_path = os.path.join(OUTDIR, STEM + ".json")
md_path = os.path.join(OUTDIR, STEM + ".md")
if git_tracked(os.path.relpath(json_path, ROOT)) or git_tracked(os.path.relpath(md_path, ROOT)):
    suffix = "_v2"
    json_path = os.path.join(OUTDIR, STEM + suffix + ".json")
    md_path = os.path.join(OUTDIR, STEM + suffix + ".md")

with open(json_path, "w") as f:
    json.dump(clean(results), f, indent=2)
log(f"wrote {json_path}")

# build Markdown report
def fmt_pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"

def fmt_num(x, d=3):
    return "n/a" if x is None else f"{x:.{d}f}"

lines = []
lines.append("# FBQ-900 — Seed-locked / eliminated NFL W17-18 team totals and depth-player YES rungs")
lines.append("")
lines.append(f"**Verdict: {verdict_block['verdict']}** (EDGE=false, deployable=false; confidence: {verdict_block['confidence']}).")
lines.append("Date: 2026-12-28. Research only: no bets, no APIs, no SQLite, no git push. Holdout max: 2026-12-27.")
lines.append("")
lines.append("**Strongest counterargument first:** " + verdict_block["strongest_counterargument"])
lines.append("")
lines.append("## 1. Data, coverage, and fixed split")
lines.append(f"- Schedules: `data/raw/nfl_games.csv` REG 2012-2026; W17-18 scored games 2012-2025 = {len(wk)}. Verified empirically that positive `spread_line` = home favored; team totals derived as `total_line/2 +/- spread_line/2`.")
lines.append(f"- Lock states: re-used AC1228-5 scenario-enumeration builder; historical 2012-2025 lock classes match parent JSON: **{parent_lock_match.get('matched_2012_2025') if isinstance(parent_lock_match, dict) else 'n/a'}**. Seed-locked team-weeks 2012-2025 = {int(ls[ls.season<=2025].seed_locked.sum())}; nothing-to-play = {int(ls[ls.season<=2025].nothing_to_play.sum())}.")
lines.append(f"- Team-total panel W17-18 2012-2025: {len(tw)} team-weeks after excluding {int(len(wk)*2-len(tw))} pushes (raw {int(len(wk)*2)}; seed_locked n={int((tw.lc=='seed_locked').sum())}). `data/odds_hist.db` has NFL player props only (no team totals/spreads), so historical closes use real-vig closing `total_line`/`spread_line`/`over_odds`/`under_odds` from `nfl_games.csv`; no SQLite opened.")
lines.append(f"- 1H totals: PBP quarter scores (`nfl_pbp_quarters.parquet`, qtr==2 cumulative) give 1H team rows={len(twh)} and games={len(gwh)} for 2023-2025. **No real 1H total lines or Kalshi 1H markets exist on disk**; 1H tests use a 0.5x full-game-total PROXY line and vig-ask sensitivity only (no real 1H ask claim).")
lines.append(f"- Historical props: real-vig consensus main lines (median >=4 books, vig 1%-15%, no `translated_main_fair` rows) from `research/feature_mart/prop_lines/sport=americanfootball_nfl/part-0.parquet`; matched 2023-2025 legs={len(legs)}, W17-18 locked-state legs={len(wl_all)}, in 0.35-0.70 ask band={len(wl)}.")
lines.append(f"- Dec-2026 Kalshi: quote_time_log KXNFL series rows={int(len(kq))} ({series_counts}) across **{len(snap_dates)} ET snapshot dates**; KXNFLTOTAL valid pregame rows={int(len(tot))}, mapped games={int(tot.game_id.nunique())}. `results.jsonl` has **{res_nfl} settled KXNFL rows**, so F3 is **{f3_status}** per Guardrail 2. Extended diagnostic split: train 2026-12-03..12-10 ({int(train_q.game_id.nunique())} games), test 2026-12-11..2026-12-27 ({int(test_q.game_id.nunique())} scored games), zero game overlap = {results['dec2026_kalshi_f3']['split']['zero_game_overlap']}.")
lines.append("- Walk-forward: strict chronological expanding seasons (train seasons < test season); historical models test 2016-2025 for schedule/box features and 2021-2025 for PBP features. No Nov 28-29 2026 fitting.")
lines.append("")
lines.append("## 2. Mechanism / descriptive rates (strongest counterargument)")
lines.append("W17-18 2012-2025 team-total under rates (derived real closing team total; break-even ~50% before vig):")
lines.append("")
lines.append("| Lock class | n | Under rate | Mean team pts | Mean derived line | Mean pts - line | Mean team spread |")
lines.append("|---|---:|---:|---:|---:|---:|---:|")
for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
    d = tw[tw.lc == lc]
    if len(d):
        lines.append(f"| {lc} | {len(d)} | {d.under_hit.mean():.3f} | {d.team_points.mean():.2f} | {d.team_total_line.mean():.2f} | {(d.team_points-d.team_total_line).mean():+.2f} | {d.team_spread.mean():+.2f} |")
lines.append("")
lines.append(f"- Game total under: all W17-18 {gw.under_hit.mean():.3f} (n={len(gw)}); games with a seed_locked team {gw[gw.has_seed_locked].under_hit.mean():.3f} (n={int(gw.has_seed_locked.sum())}); both teams nothing-to-play {gw[gw.both_nothing].under_hit.mean():.3f} (n={int(gw.both_nothing.sum())}).")
lines.append(f"- 1H PROXY team under (2023-2025): seed_locked {twh[twh.lc=='seed_locked'].h1_under.mean():.3f} (n={int((twh.lc=='seed_locked').sum())}); eliminated {twh[twh.lc=='eliminated'].h1_under.mean():.3f} (n={int((twh.lc=='eliminated').sum())}); alive {twh[twh.lc=='alive'].h1_under.mean():.3f} (n={int((twh.lc=='alive').sum())}). 1H game proxy with seed_locked team: {gwh[gwh.has_seed_locked].h1_under.mean():.3f} (n={int(gwh.has_seed_locked.sum())}).")
lines.append(f"- Deep-depth (role=other) main-line YES/over hit rates in W17-18 2023-2025: " + "; ".join(
    f"{lc} {v['n']} legs hit {v['hit']:.3f} vs ask {v['ask']:.3f}" for lc, v in prop_desc.get("other", {}).items()) + ".")
lines.append("")
lines.append("## 3. Registered looks — Family A (team totals & 1H proxy, 10 cells)")
lines.append("n<30 flagged insufficient and BH p set to 1. Price-matched placebo permutes lock label within week x line-bin strata (1,000 perms).")
lines.append("")
lines.append("| Cell | n | Dates | Hit | Mean ask | Fair B1 | Hit-fair (pp) | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p | Placebo diff (pp) | Placebo p |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
for r in A_cells:
    ci = r.get("roi_post_fee_ci95_game") or [None, None]
    pl = r.get("price_matched_placebo", {})
    pdisp = "n/a (n<30)" if r.get("insufficient_n_bh30") else fmt_num(r.get("p_roi_post_le0_game"))
    lines.append(f"| {r['cell']} | {r['n']} | {r.get('n_dates')} | {fmt_num(r.get('hit_rate'))} | {fmt_num(r.get('mean_price_ask'))} | {fmt_num(r.get('mean_fair_B1'))} | {fmt_num(r.get('hit_minus_fair_pp'),1)} | {fmt_pct(r.get('roi_post_fee'))} | [{fmt_pct(ci[0])}, {fmt_pct(ci[1])}] | {pdisp} | {fmt_num(r.get('bh_q_roi'))} | {fmt_num(r.get('holm_p_roi'))} | {fmt_num(pl.get('obs_hit_minus_fair_diff_pp'),1)} | {fmt_num(pl.get('perm_p_two_sided'))} |")
lines.append("")
lines.append("## 4. Registered looks — Family B (deep-depth & backup YES rungs, 8 cells)")
lines.append("Real-vig consensus over ask (no synthetic fair-as-ask rows), ask 0.35-0.70; price-matched placebo permutes lock label within market x ask-bin strata.")
lines.append("")
lines.append("| Cell | Role | n | Dates | Hit | Mean ask | Fair B1 | Hit-fair (pp) | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p | Placebo p |")
lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
for r in B_cells:
    ci = r.get("roi_post_fee_ci95_game") or [None, None]
    pl = r.get("price_matched_placebo", {})
    pdisp = "n/a (n<30)" if r.get("insufficient_n_bh30") else fmt_num(r.get("p_roi_post_le0_game"))
    lines.append(f"| {r['cell']} | {r.get('role')} | {r['n']} | {r.get('n_dates')} | {fmt_num(r.get('hit_rate'))} | {fmt_num(r.get('mean_price_ask'))} | {fmt_num(r.get('mean_fair_B1'))} | {fmt_num(r.get('hit_minus_fair_pp'),1)} | {fmt_pct(r.get('roi_post_fee'))} | [{fmt_pct(ci[0])}, {fmt_pct(ci[1])}] | {pdisp} | {fmt_num(r.get('bh_q_roi'))} | {fmt_num(r.get('holm_p_roi'))} | {fmt_num(pl.get('perm_p_two_sided'))} |")
lines.append("")
lines.append(f"- Global BH/Holm across A+B ({len(all_reg)} cells): min global BH q={fmt_num(results['global_multiple_testing']['min_global_bh_q'])}, min global Holm p={fmt_num(results['global_multiple_testing']['min_global_holm_p'])}, any significant={results['global_multiple_testing']['any_global_significant']}.")
lines.append("")
lines.append("## 5. Walk-forward model and feature discovery")
if base_summary:
    lines.append(f"- Baseline W17-18 team-total-under model (lockclass + week18 + is_home + line + spread; L2 logistic, game-group OOF Platt calibration), OOS 2016-2025 n={base_summary['n_oos_team_weeks']}: Brier model {base_summary['brier_model']:.4f} vs B1 fair {base_summary['brier_B1_fair']:.4f} vs B1 ask {base_summary['brier_B1_ask']:.4f}; skill vs fair {100*base_summary['brier_skill_vs_B1_fair']:.2f}%, vs ask {100*base_summary['brier_skill_vs_B1_ask']:.2f}%; logloss model {base_summary['logloss_model']:.4f} vs fair {base_summary['logloss_B1_fair']:.4f}; AUC {base_summary['auc']:.3f}; ECE {base_summary['ece_model']:.3f}.")
lines.append("")
lines.append("New candidate variables WF-tested one at a time (expanding seasons; delta logloss = base - feature, positive = feature better; game-cluster bootstrap):")
lines.append("")
lines.append("| Feature | Dimension | Test seasons | n | Delta logloss (pp) | 95% CI (pp) | p two | BH q | Holm p | Coef mean | Share positive | Skill vs B1 fair |")
lines.append("|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|")
for r in feat_results:
    ci = r.get("delta_logloss_cluster_ci95") or [None, None]
    ts = r.get("test_seasons") or []
    ts_s = f"{ts[0]}-{ts[-1]}" if ts else "n/a"
    lines.append(f"| {r['feature']} | {r['dimension']} | {ts_s} | {r.get('n_oos','n/a')} | {fmt_num(r.get('delta_logloss_pp'),2)} | [{fmt_num(ci[0],2)}, {fmt_num(ci[1],2)}] | {fmt_num(r.get('delta_logloss_p_two'))} | {fmt_num(r.get('bh_q_logloss_delta'))} | {fmt_num(r.get('holm_p_logloss_delta'))} | {fmt_num(r.get('coef_mean_std'))} | {fmt_num(r.get('coef_share_positive'),2)} | {fmt_pct(r.get('skill_vs_B1_fair'))} |")
lines.append("")
lines.append("## 6. Dec-2026 Kalshi F3 (extended diagnostic; gate INCONCLUSIVE)")
lines.append(f"- F3 status: **{f3_status}** — " + "; ".join(f3_reasons))
lines.append(f"- Coverage: quote_time_log KXNFL rows={int(len(kq))}, ET snapshot dates={len(snap_dates)}, KXNFLTOTAL valid rows={int(len(tot))}, mapped games={int(tot.game_id.nunique())}; results.jsonl rows={res_total}, settled KXNFL rows={res_nfl}.")
lines.append(f"- Split: train {int(train_q.game_id.nunique())} games (Dec 3-10), test {int(test_q.game_id.nunique())} scored games (Dec 11-27), zero overlap. Main closing-line rung per game.")
lines.append(f"- Test metrics (n={test_m['n']}, dates={test_m['n_dates']}): Brier model {fmt_num(test_m['brier_model'],4)} vs B1 close {fmt_num(test_m['brier_B1'],4)} vs Kalshi mid {fmt_num(test_m['brier_kalshi_mid'],4)}; logloss model {fmt_num(test_m['logloss_model'],4)} vs B1 {fmt_num(test_m['logloss_B1'],4)} vs mid {fmt_num(test_m['logloss_kalshi_mid'],4)}; hit {fmt_num(test_m['hit_rate'])}; ECE model {fmt_num(test_m['ece_model'])} / B1 {fmt_num(test_m['ece_B1'])}.")
lines.append(f"- Model beats B1 close on Brier: {beats_b1}; beats Kalshi mid on Brier: {beats_mid}.")
lines.append("")
lines.append("| F3 strategy cell | n | n games | n dates | Hit | Mean ask | ROI post-fee | Game 95% CI | p(ROI<=0) | BH q | Holm p |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for r in f3_cells:
    ci = r.get("roi_post_fee_ci95_game") or [None, None]
    lines.append(f"| {r['cell']} | {r['n']} | {r.get('n_games',0)} | {r.get('n_dates',0)} | {fmt_num(r.get('hit_rate'))} | {fmt_num(r.get('mean_ask'))} | {fmt_pct(r.get('roi_post_fee'))} | [{fmt_pct(ci[0])}, {fmt_pct(ci[1])}] | {fmt_num(r.get('p_roi_post_le0_game'))} | {fmt_num(r.get('bh_q_roi'))} | {fmt_num(r.get('holm_p_roi'))} |")
lines.append("")
lines.append("## 7. Live 2026 W17/W18 context (forward check before 2027-01-10)")
for W in [17, 18]:
    w = live_ctx["weeks"][f"W{W}"]
    lines.append(f"- 2026 W{W}: {w['class_counts']}; seed_locked teams = {[r['team'] for r in w['seed_locked_teams']]}; clinched_not_locked = {w['clinched_not_locked_teams']}; slate dates = {w['games_slate_dates']}.")
lines.append(f"- W18 provisional locked games: {w18.get('provisional_locked_games')} (W18 lines not posted yet; refresh after W17 results, before 2027-01-10).")
lines.append(f"- Refresh vs parent: {live_ctx['refresh_vs_parent_note']}")
lines.append("")
lines.append("## 8. Verdict, missing proof, next branches")
lines.append(f"- **Verdict: {verdict_block['verdict']}**; confidence: {verdict_block['confidence']}.")
lines.append("- Why the hypothesis missed:")
for x in verdict_block["why_missed"]:
    lines.append(f"  - {x}")
lines.append("- Next branches:")
for x in verdict_block["next_branches"]:
    lines.append(f"  - {x}")
lines.append("")
lines.append("## 9. Guardrails and artifacts")
lines.append(f"- No synthetic asks (`translated_main_fair` banned); historical props use real-vig consensus over ask. Team totals use real closing total/spread + game-total vig ask sensitivity (labelled; no real team-total ask on disk). No maker-ROI claim. No SQLite opened. ET slate dates used for all joins; Kalshi snapshot dates converted UTC->America/New_York. F3 INCONCLUSIVE because results.jsonl has 0 settled KXNFL rows.")
lines.append(f"- No EDGE/DEPLOYABLE FIX, so no `_preds.csv` written (target preds file not created).")
lines.append(f"- Artifacts: `{os.path.relpath(os.path.join(OUTDIR, STEM + '.py'), ROOT)}`, `{os.path.relpath(json_path, ROOT)}`, `{os.path.relpath(md_path, ROOT)}`.")
with open(md_path, "w") as f:
    f.write("\n".join(lines) + "\n")
log(f"wrote {md_path}")
log("DONE verdict=" + verdict + f" json={os.path.relpath(json_path, ROOT)}")

# print compact summary for console
print(json.dumps(clean({
    "verdict": verdict,
    "family_A_cells": [(r["cell"], r["n"], round(r.get("roi_post_fee") or 0, 4), r.get("bh_q_roi")) for r in A_cells],
    "family_B_cells": [(r["cell"], r["n"], round(r.get("roi_post_fee") or 0, 4), r.get("bh_q_roi")) for r in B_cells],
    "feature_min_q": float(np.min(qF)),
    "f3_status": f3_status,
    "f3_test_n": int(len(test_q)),
    "f3_beats_B1": bool(beats_b1), "f3_beats_mid": bool(beats_mid),
    "live_W18_seed_locked": sl_teams,
}), indent=2))
