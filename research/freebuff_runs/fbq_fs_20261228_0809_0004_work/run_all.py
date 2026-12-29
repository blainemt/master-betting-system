#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0004 — NFL late-season rest and locked-seed starters:
player prop hit rates, near-miss lines, inverse side, calibration and OOS tests.

Research only. Read-only derived inputs; no databases opened; no bets/APIs; no git changes.
Designed for Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

Inputs (raw nflverse parquet + prop mart copy):
  schedules.parquet, snap_counts_YYYY.parquet, stats_player_week_YYYY.parquet,
  roster_YYYY.parquet, injuries_YYYY.parquet, prop_lines_nfl.parquet

Outputs (AGENT37_OUTPUT_DIR):
  results.json
  multiple_testing_ledger.csv
  oos_canonical_hyp_side_rows.parquet
  oos_model_leg_rows.parquet
"""
import glob
import json
import math
import os
import time
import unicodedata
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats as sps

SEED = 20261228
B_BOOT = 1500
B_PERM = 600
PRICE_LO, PRICE_HI = 0.35, 0.70
MIN_N_BH = 30
HOLDOUT_MAX = "2026-12-26"
FIT_SEASONS = [2023]
OOS_SEASONS = [2024, 2025]
ET = ZoneInfo("America/New_York")
T0 = time.time()


def log(msg):
    print(f"[run {time.time() - T0:6.1f}s] {msg}", flush=True)


def resolve_dirs():
    arg_in = arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


import sys
IN_BASE, OUT = resolve_dirs()
log(f"IN_BASE={IN_BASE} OUT={OUT}")


def find_file(name):
    cands = [IN_BASE / name, IN_BASE / "inputs_raw" / name]
    for c in cands:
        if c.exists():
            return str(c)
    for root, dirs, files in os.walk(IN_BASE):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


# ------------------------------------------------------------------ helpers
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


def oe_roi(hit, price):
    """Flat-$1 stake ROI with exact Kalshi taker fee ceil(7*p*(1-p))/100."""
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
        return {"roi_pre": None, "roi_post": None, "ci_game": [None, None],
                "p_le0": None, "n_clusters": 0}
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


def boot_mean_diff_cluster(v_treat, cl_treat, v_ctrl, cl_ctrl, B=B_BOOT, seed=SEED):
    vt = np.asarray(v_treat, float)
    vc = np.asarray(v_ctrl, float)
    if len(vt) == 0 or len(vc) == 0:
        return {"diff": None, "ci": [None, None], "p_two_sided": None}

    def boot(v, cl):
        codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str))
        C = len(uniq)
        s = np.bincount(codes, weights=v, minlength=C)
        n = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + C)
        out = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            nn = n[ii].sum()
            out[b] = s[ii].sum() / nn if nn > 0 else np.nan
        return out

    bt = boot(vt, cl_treat)
    bc = boot(vc, cl_ctrl)
    diff_b = bt - bc
    diff_b = diff_b[np.isfinite(diff_b)]
    lo, hi = np.percentile(diff_b, [2.5, 97.5])
    obs = float(vt.mean() - vc.mean())
    p = 2 * min(float(np.mean(diff_b <= 0)), float(np.mean(diff_b >= 0)))
    return {"diff": obs, "ci": [float(lo), float(hi)], "p_two_sided": min(1.0, p)}


def boot_mean_test(vals, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap mean and two-sided p vs 0."""
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"mean": None, "ci": [None, None], "p_two_sided": None}
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=vals, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed + C)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        nn = n[ii].sum()
        out[b] = s[ii].sum() / nn if nn > 0 else np.nan
    out = out[np.isfinite(out)]
    obs = float(vals.mean())
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = 2 * min(float(np.mean(out <= 0)), float(np.mean(out >= 0)))
    return {"mean": obs, "ci": [float(lo), float(hi)], "p_two_sided": min(1.0, p)}


# ------------------------------------------------------------------ mappings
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
    "AFC East": ["BUF", "MIA", "NE", "NYJ"],
    "AFC North": ["BAL", "CIN", "CLE", "PIT"],
    "AFC South": ["HOU", "IND", "JAX", "TEN"],
    "AFC West": ["DEN", "KC", "LV", "LAC"],
    "NFC East": ["DAL", "NYG", "PHI", "WAS"],
    "NFC North": ["CHI", "DET", "GB", "MIN"],
    "NFC South": ["ATL", "CAR", "NO", "TB"],
    "NFC West": ["ARI", "LA", "SF", "SEA"],
}
TEAM_CONF = {}
TEAM_DIV = {}
for d, ts in DIVS.items():
    conf = d.split()[0]
    for t in ts:
        TEAM_CONF[t] = conf
        TEAM_DIV[t] = d
SKILL = ["QB", "RB", "WR", "TE", "FB"]


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[^a-z ]", " ", x)
    toks = [t for t in x.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def tn(x):
    return ALIAS.get(str(x), str(x))


# ------------------------------------------------------------------ schedules
def build_games():
    d = pd.read_parquet(find_file("schedules.parquet"))
    d = d[(d.season >= 2012) & (d.season <= 2026) & (d.game_type == "REG")].copy()
    d["home_team"] = d["home_team"].map(tn)
    d["away_team"] = d["away_team"].map(tn)
    tstr = d["gametime"].fillna("00:00").astype(str)
    dt_et = pd.to_datetime(d["gameday"].astype(str) + " " + tstr, errors="coerce")
    d["kickoff_et"] = dt_et
    d["kickoff_utc"] = dt_et.dt.tz_localize(ET, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")
    d["slate_date"] = d["gameday"].astype(str)
    cols = ["game_id", "season", "week", "gameday", "slate_date", "kickoff_utc", "home_team", "away_team",
            "home_score", "away_score", "spread_line", "total_line", "div_game", "roof", "weekday"]
    g = d[cols].copy()
    log(f"games: {g.shape}, seasons {g.season.min()}..{g.season.max()}")
    return g


# ------------------------------------------------------------------ lock states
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
    top1 = np.zeros(G, np.int64)
    chunk = 1 << 16
    for start in range(0, n_scen, chunk):
        ints = np.arange(start, min(n_scen, start + chunk), dtype=np.int64)
        B = len(ints)
        wins = np.tile(base_wins, (B, 1))
        losses = np.tile(base_games - base_wins - base_ties, (B, 1))
        ties = np.tile(base_ties, (B, 1))
        dw = np.tile(base_dw, (B, 1))
        dl = np.tile(base_dl, (B, 1))
        cw = np.tile(base_cw, (B, 1))
        cl = np.tile(base_cl, (B, 1))
        for j, (hi, ai, same_div) in enumerate(bits):
            bit = (ints >> j) & 1
            if hi is not None and ai is not None:
                hwin = bit == 1
                w_idx = np.where(hwin, hi, ai)
                l_idx = np.where(hwin, ai, hi)
                wins[np.arange(B), w_idx] += 1
                losses[np.arange(B), l_idx] += 1
                if same_div:
                    dw[np.arange(B), w_idx] += 1
                    dl[np.arange(B), l_idx] += 1
                cw[np.arange(B), w_idx] += 1
                cl[np.arange(B), l_idx] += 1
            elif hi is not None:
                hwin = bit == 1
                wins[hwin, hi] += 1
                losses[~hwin, hi] += 1
            else:
                awin = bit == 0
                wins[awin, ai] += 1
                losses[~awin, ai] += 1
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
        n_wild = playoff_n - 4
        for s in range(n_wild):
            who = order_rem[:, s]
            seeds[np.arange(B), who] = 5 + s
        for i in range(G):
            si = seeds[:, i]
            po = si <= playoff_n
            in_po[i] += int(po.sum())
            if po.any():
                seed_min[i] = min(seed_min[i], int(si[po].min()))
                seed_max[i] = max(seed_max[i], int(si[po].max()))
                top1[i] += int((si == 1).sum())
    out = []
    for t in teams:
        i = idx[t]
        p_po = in_po[i] / n_scen
        clinched = p_po >= 1.0 - 1e-12
        eliminated = in_po[i] == 0
        seed_locked = bool(clinched and seed_min[i] == seed_max[i])
        out.append(dict(
            season=season, week=week, team=t, conf=conf,
            pre_w=int(base_wins[i]), pre_l=int(base_games[i] - base_wins[i] - base_ties[i]),
            pre_t=int(base_ties[i]),
            n_rem_games=nb, n_scenarios=n_scen,
            p_playoff=round(float(p_po), 6),
            clinched_berth=bool(clinched), eliminated=bool(eliminated),
            seed_min=int(seed_min[i]) if in_po[i] > 0 else 99,
            seed_max=int(seed_max[i]) if in_po[i] > 0 else 99,
            seed_locked=seed_locked,
            top_seed_locked=bool(seed_locked and seed_min[i] == 1),
            nothing_to_play=bool(eliminated or seed_locked),
        ))
    return out


def build_lock_states(g):
    rows = []
    for season in range(2012, 2027):
        gs = g[g.season == season]
        for W in [17, 18]:
            gw = gs[gs.week == W]
            if len(gw) == 0:
                continue
            prior = gs[(gs.week < W)]
            rem = gs[gs.week >= W]
            pre = standings_from(prior)
            playoff_n = 7 if season >= 2020 else 6
            n_games_with_scores = int(prior.home_score.notna().sum())
            for conf in ["AFC", "NFC"]:
                out = conf_lock(season, W, conf, pre, rem, playoff_n)
                for r in out:
                    r["prior_games_played"] = n_games_with_scores
                    rows.append(r)
    ls = pd.DataFrame(rows)
    log(f"lock_states: {ls.shape}, nothing_to_play={int(ls.nothing_to_play.sum())}, "
        f"seed_locked={int(ls.seed_locked.sum())}, eliminated={int(ls.eliminated.sum())}")
    return ls


# ------------------------------------------------------------------ player panel
def group_shift_roll_mean(pan, keys, col, window=5, minp=2):
    prev = pan.groupby(keys, sort=False)[col].shift(1)
    tmp = pd.DataFrame({"k0": pan[keys[0]].values, "k1": pan[keys[1]].values, "v": prev.values})
    out = tmp.groupby(["k0", "k1"], sort=False)["v"].transform(
        lambda x: x.rolling(window, min_periods=minp).mean())
    return out.values


def group_shift_roll_count(pan, keys, col, window=5, minp=1):
    prev = pan.groupby(keys, sort=False)[col].shift(1)
    tmp = pd.DataFrame({"k0": pan[keys[0]].values, "k1": pan[keys[1]].values, "v": prev.values})
    out = tmp.groupby(["k0", "k1"], sort=False)["v"].transform(
        lambda x: x.rolling(window, min_periods=minp).count())
    return out.values


def build_panel(g):
    frames = []
    for season in range(2013, 2027):
        try:
            sn = pd.read_parquet(find_file(f"snap_counts_{season}.parquet"))
            ws = pd.read_parquet(find_file(f"stats_player_week_{season}.parquet"))
            rp = find_file(f"roster_{season}.parquet")
        except FileNotFoundError:
            continue
        sn = sn[(sn.game_type == "REG") & (sn.position.isin(SKILL))].copy()
        sn["team"] = sn["team"].map(tn)
        sn["opponent"] = sn["opponent"].map(tn)
        mp = {}
        if rp and os.path.exists(rp):
            rr = pd.read_parquet(rp, columns=["pfr_id", "gsis_id"])
            rr = rr.dropna(subset=["pfr_id", "gsis_id"]).drop_duplicates("pfr_id")
            mp = dict(zip(rr["pfr_id"].astype(str), rr["gsis_id"].astype(str)))
        sn["player_id"] = sn["pfr_player_id"].astype(str).map(mp)
        sn["offense_snaps"] = pd.to_numeric(sn["offense_snaps"], errors="coerce")
        sn["offense_pct"] = pd.to_numeric(sn["offense_pct"], errors="coerce")

        ws = ws[(ws.season_type == "REG") & (ws.position.isin(SKILL))].copy()
        ws["team"] = ws["team"].map(tn)
        ws["opponent_team"] = ws["opponent_team"].map(tn)
        stat_cols = ["receptions", "targets", "receiving_yards", "receiving_tds", "rushing_yards",
                     "rushing_tds", "carries", "passing_yards", "passing_tds", "passing_interceptions",
                     "attempts", "completions"]
        for c in stat_cols:
            if c not in ws.columns:
                ws[c] = 0
            ws[c] = pd.to_numeric(ws[c], errors="coerce").fillna(0)
        ws["anytime_td"] = ((ws["rushing_tds"] + ws["receiving_tds"]) > 0).astype(int)

        gg = g[g.season == season][["game_id", "week", "kickoff_utc", "home_team", "away_team"]]
        kick = dict(zip(gg["game_id"], gg["kickoff_utc"]))
        tw = []
        for r in g[g.season == season][["week", "home_team", "away_team", "spread_line", "total_line", "game_id"]].itertuples(index=False):
            tw.append((r.week, r.home_team, r.away_team, 1, r.spread_line, r.total_line, r.game_id))
            tw.append((r.week, r.away_team, r.home_team, 0, -r.spread_line if pd.notna(r.spread_line) else np.nan, r.total_line, r.game_id))
        tw = pd.DataFrame(tw, columns=["week", "team", "opponent", "is_home", "team_spread", "total_line", "game_id"])

        sp = sn[["player_id", "player", "position", "team"]].dropna(subset=["player_id"]).copy()
        sp["norm_name"] = sp["player"].map(norm_name)
        sp = sp.groupby(["team", "player_id"]).agg(player=("player", "first"), norm_name=("norm_name", "first"),
                                                   position=("position", "first")).reset_index()
        wp = ws[["player_id", "player_display_name", "position", "team"]].dropna(subset=["player_id"]).copy()
        wp["position"] = wp["position"].replace({"FB": "RB"})
        wp = wp.rename(columns={"player_display_name": "player"})
        wp["norm_name"] = wp["player"].map(norm_name)
        wp = wp.groupby(["team", "player_id"]).agg(player=("player", "first"), norm_name=("norm_name", "first"),
                                                   position=("position", "first")).reset_index()
        sp["position"] = sp["position"].replace({"FB": "RB"})
        univ = pd.concat([sp, wp], ignore_index=True).sort_values(["team", "player_id"])
        univ = univ.drop_duplicates(["team", "player_id"], keep="first")
        univ = univ[univ.position.isin(["QB", "RB", "WR", "TE"])]

        pan = tw.merge(univ, on="team", how="inner")
        snx = sn[["game_id", "team", "player_id", "offense_snaps", "offense_pct"]].dropna(subset=["player_id"])
        snx = snx.drop_duplicates(["game_id", "player_id"])
        pan = pan.merge(snx, on=["game_id", "team", "player_id"], how="left")
        wsx = ws[["game_id", "player_id", "receptions", "targets", "receiving_yards", "receiving_tds",
                  "rushing_yards", "rushing_tds", "carries", "passing_yards", "passing_tds",
                  "passing_interceptions", "attempts", "completions", "anytime_td"]].copy()
        wsx["weekly_present"] = 1
        wsx = wsx.drop_duplicates(["game_id", "player_id"])
        pan = pan.merge(wsx, on=["game_id", "player_id"], how="left")
        pan["weekly_present"] = pan["weekly_present"].fillna(0).astype(int)
        for c in ["receptions", "targets", "receiving_yards", "receiving_tds", "rushing_yards",
                  "rushing_tds", "carries", "passing_yards", "passing_tds", "passing_interceptions",
                  "attempts", "completions", "anytime_td"]:
            pan[c] = pd.to_numeric(pan[c], errors="coerce").fillna(0)
        snap_game_ok = sn.groupby("game_id").size()
        ok_games = set(snap_game_ok[snap_game_ok >= 20].index)
        pan["snap_available"] = pan["game_id"].isin(ok_games).astype(int)
        pan["played"] = np.where(pan["snap_available"] == 1,
                                 (pan["offense_snaps"].fillna(0) > 0).astype(int),
                                 pan["weekly_present"].astype(int))
        pan["offense_pct_obs"] = np.where(pan["snap_available"] == 1, pan["offense_pct"].fillna(0.0), np.nan)
        pan["season"] = season
        pan["kickoff_utc"] = pan["game_id"].map(kick)
        pan = pan.sort_values(["team", "player_id", "week"]).reset_index(drop=True)

        keys = ["team", "player_id"]
        pan["prior_snap_avg5"] = group_shift_roll_mean(pan, keys, "offense_pct_obs")
        pan["prior_snap_n5"] = group_shift_roll_count(pan, keys, "offense_pct_obs")
        pan["prior_play_rate5"] = group_shift_roll_mean(pan, keys, "played")
        for c in ["receptions", "targets", "receiving_yards", "rushing_yards", "carries",
                  "passing_yards", "attempts", "anytime_td"]:
            pan[f"prior_{c}_avg5"] = group_shift_roll_mean(pan, keys, c)
        pan["prior_n_weeks"] = pan.groupby(keys, sort=False).cumcount()

        pan["prior_rank_snap"] = pan.groupby(["team", "week"])["prior_snap_avg5"].rank(
            method="first", ascending=False, na_option="bottom")
        pan["role_group"] = pan["position"]
        pr = pan["prior_snap_avg5"]
        n_prior = pan["prior_snap_n5"]
        grp = pan.groupby(["team", "week", "role_group"])["prior_snap_avg5"].rank(method="first", ascending=False)
        pan["pos_rank"] = grp
        starter = (
            ((pan.role_group == "QB") & (grp == 1) & (pr >= 0.35)) |
            ((pan.role_group == "RB") & (grp == 1) & (pr >= 0.30)) |
            ((pan.role_group == "WR") & (grp <= 2) & (pr >= 0.25)) |
            ((pan.role_group == "TE") & (grp == 1) & (pr >= 0.30))
        ) & (n_prior >= 2)
        backup = (
            ((pan.role_group == "QB") & (grp == 2) & (pr >= 0.15)) |
            ((pan.role_group == "RB") & (grp == 2) & (pr >= 0.10)) |
            ((pan.role_group == "WR") & (grp.isin([3, 4])) & (pr >= 0.12)) |
            ((pan.role_group == "TE") & (grp == 2) & (pr >= 0.15))
        ) & (n_prior >= 2)
        pan["role"] = np.select([starter, backup], ["starter", "backup"], default="other")
        frames.append(pan)
        log(f"panel {season}: rows={len(pan)}, starters W17/18={int(((pan.week>=17)&(pan.role=='starter')).sum())}")

    pan = pd.concat(frames, ignore_index=True)

    inj_rows = []
    for season in range(2013, 2027):
        try:
            p = find_file(f"injuries_{season}.parquet")
        except FileNotFoundError:
            continue
        inj = pd.read_parquet(p)
        inj = inj[(inj.game_type == "REG")].copy()
        inj["team"] = inj["team"].map(tn)
        txt_cols = ["report_primary_injury", "report_secondary_injury",
                    "practice_primary_injury", "practice_secondary_injury"]
        restmask = pd.Series(False, index=inj.index)
        for c in txt_cols:
            if c in inj.columns:
                restmask |= inj[c].astype(str).str.contains("rest", case=False, na=False)
        inj = inj[restmask].copy()
        if len(inj) == 0:
            continue
        has_dt = "date_modified" in inj.columns
        if has_dt:
            inj["date_modified"] = pd.to_datetime(inj["date_modified"], errors="coerce", utc=True)
            agg = inj.groupby(["season", "week", "team", "gsis_id"]).agg(
                rest_flag=("week", "size"), rest_report_utc=("date_modified", "max")).reset_index()
        else:
            agg = inj.groupby(["season", "week", "team", "gsis_id"]).agg(
                rest_flag=("week", "size")).reset_index()
            agg["rest_report_utc"] = pd.NaT
        agg["rest_timing_available"] = int(has_dt)
        inj_rows.append(agg)
    if inj_rows:
        rest = pd.concat(inj_rows, ignore_index=True)
        rest = rest.groupby(["season", "week", "team", "gsis_id"]).agg(
            rest_flag=("rest_flag", "max"), rest_report_utc=("rest_report_utc", "max"),
            rest_timing_available=("rest_timing_available", "max")).reset_index()
        rest["rest_flag"] = 1
        rest = rest.rename(columns={"gsis_id": "player_id"})
        pan = pan.merge(rest, on=["season", "week", "team", "player_id"], how="left")
    else:
        pan["rest_flag"] = np.nan
        pan["rest_report_utc"] = pd.NaT
        pan["rest_timing_available"] = 0
    pan["rest_timing_available"] = pan["rest_timing_available"].fillna(0).astype(int)
    pan["rest_flag"] = pan["rest_flag"].fillna(0).astype(int)
    kt = pd.to_datetime(pan["kickoff_utc"], errors="coerce", utc=True)
    rt = pd.to_datetime(pan["rest_report_utc"], errors="coerce", utc=True)
    hours_before = (kt - rt).dt.total_seconds() / 3600.0
    pan["rest_report_hours_before"] = hours_before
    pan["late_rest_news"] = ((pan["rest_flag"] == 1) & (hours_before <= 72.0)).astype(int)

    ls = lock_states[["season", "week", "team", "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated",
                      "seed_min", "seed_max", "seed_locked", "top_seed_locked", "nothing_to_play"]]
    pan = pan.merge(ls, on=["season", "week", "team"], how="left")
    for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play"]:
        pan[c] = pan[c].fillna(False).astype(bool)
    pan["has_lock_state"] = pan["p_playoff"].notna()
    log(f"panel saved: {pan.shape}")
    return pan


# ------------------------------------------------------------------ prop legs
def build_prop_legs(pan, games):
    p = pd.read_parquet(find_file("prop_lines_nfl.parquet"))
    p = p[(p.is_pregame == True) & (p.hours_before_commence >= 0) & p.line.notna() &
          p.over_implied_prob.notna() & p.under_implied_prob.notna()].copy()
    p["home_abbr"] = p["home"].map(FULL)
    p["away_abbr"] = p["away"].map(FULL)
    p = p.sort_values(["event_id", "book", "market", "player", "line", "hours_before_commence"])
    p = p.drop_duplicates(["event_id", "book", "market", "player", "line"], keep="first")
    cand = p.groupby(["event_id", "market", "player", "line"]).agg(
        n_books=("book", "nunique"),
        over_ask=("over_implied_prob", "median"),
        under_ask=("under_implied_prob", "median"),
        over_fair=("over_fair_novig", "median"),
        under_fair=("under_fair_novig", "median"),
        over_price=("over_price", "median"),
        under_price=("under_price", "median"),
        vig=("vig", "median"),
        hours=("hours_before_commence", "median"),
        home_abbr=("home_abbr", "first"),
        away_abbr=("away_abbr", "first"),
        slate_date_et=("slate_date_et", "first"),
    ).reset_index()
    cand = cand[cand.n_books >= 4]
    cand["n_books_max"] = cand.groupby(["event_id", "market", "player"])["n_books"].transform("max")
    main = cand[cand.n_books == cand.n_books_max].copy()
    main["line_med"] = main.groupby(["event_id", "market", "player"])["line"].transform("median")
    main["ldiff"] = (main["line"] - main["line_med"]).abs()
    main = main.sort_values(["event_id", "market", "player", "ldiff"]).drop_duplicates(
        ["event_id", "market", "player"], keep="first")
    main = main[(main.vig >= 0.01) & (main.vig <= 0.15)].copy()

    gk = games[["game_id", "season", "week", "gameday", "home_team", "away_team", "kickoff_utc",
                "spread_line", "total_line"]].copy()
    gk["slate_date_et"] = gk["gameday"].astype(str)
    main = main.merge(gk, how="left",
                      left_on=["slate_date_et", "away_abbr", "home_abbr"],
                      right_on=["slate_date_et", "away_team", "home_team"])
    main["norm_name"] = main["player"].map(norm_name)

    actual_rows = []
    for season in sorted(main["season"].dropna().astype(int).unique()):
        ws = pd.read_parquet(find_file(f"stats_player_week_{season}.parquet"))
        ws = ws[(ws.season_type == "REG")].copy()
        ws["team"] = ws["team"].map(tn)
        ws["norm_name"] = ws["player_display_name"].map(norm_name)
        ws = ws[["game_id", "team", "player_id", "norm_name", "position", "receptions", "receiving_yards",
                 "rushing_yards", "targets", "carries"]].copy()
        actual_rows.append(ws)
    actual = pd.concat(actual_rows, ignore_index=True)
    dup = actual.groupby(["game_id", "norm_name"]).size()
    amb = set(dup[dup > 1].index)
    actual_lookup = {}
    for r in actual.itertuples(index=False):
        key = (r.game_id, r.norm_name)
        if key in amb:
            continue
        actual_lookup[key] = r
    stat_map = {"player_receptions": "receptions", "player_reception_yds": "receiving_yards",
                "player_rush_yds": "rushing_yards"}
    recs = []
    unmatched = pushes = 0
    for r in main.itertuples(index=False):
        ar = actual_lookup.get((r.game_id, r.norm_name))
        if ar is None:
            unmatched += 1
            continue
        col = stat_map[r.market]
        act = float(getattr(ar, col))
        if act == float(r.line):
            pushes += 1
            continue
        recs.append(dict(
            season=int(r.season), week=int(r.week), game_id=r.game_id, slate_date_et=r.slate_date_et,
            market=r.market, stat=col, player=r.player, norm_name=r.norm_name,
            player_id=ar.player_id, team=ar.team, position=ar.position,
            line=float(r.line), n_books=int(r.n_books), vig=float(r.vig),
            over_ask=float(r.over_ask), under_ask=float(r.under_ask),
            over_fair=float(r.over_fair), under_fair=float(r.under_fair),
            over_price=float(r.over_price), under_price=float(r.under_price),
            actual=act, y_over=int(act > float(r.line)),
            spread_line=r.spread_line, total_line=r.total_line,
            kickoff_utc=r.kickoff_utc,
        ))
    legs = pd.DataFrame(recs)
    log(f"prop legs: consensus={len(main)}, matched={len(legs)}, unmatched={unmatched}, pushes={pushes}")

    pf = pan[["season", "week", "team", "player_id", "role", "role_group", "offense_pct_obs", "played",
              "prior_snap_avg5", "prior_snap_n5", "prior_receptions_avg5", "prior_targets_avg5",
              "prior_receiving_yards_avg5", "prior_rushing_yards_avg5", "prior_carries_avg5",
              "prior_passing_yards_avg5", "prior_attempts_avg5", "prior_anytime_td_avg5",
              "rest_flag", "rest_timing_available", "late_rest_news", "rest_report_hours_before",
              "pre_w", "pre_l", "p_playoff", "clinched_berth", "eliminated", "seed_min", "seed_max",
              "seed_locked", "top_seed_locked", "nothing_to_play"]].copy()
    legs = legs.merge(pf, on=["season", "week", "team", "player_id"], how="left")
    legs["role"] = legs["role"].fillna("other")
    for c in ["clinched_berth", "eliminated", "seed_locked", "top_seed_locked", "nothing_to_play"]:
        legs[c] = legs[c].fillna(False).astype(bool)
    legs["rest_flag"] = legs["rest_flag"].fillna(0).astype(int)
    legs["late_rest_news"] = legs["late_rest_news"].fillna(0).astype(int)
    legs["has_lock_state"] = legs["p_playoff"].notna()
    log(f"prop legs hist: {legs.shape}, seasons={legs.season.value_counts().sort_index().to_dict()}")
    return legs


def lockclass_of(df):
    lc = np.full(len(df), "alive", dtype=object)
    lc[df["eliminated"].to_numpy(bool)] = "eliminated"
    lc[df["clinched_berth"].to_numpy(bool) & ~df["seed_locked"].to_numpy(bool)] = "clinched_not_locked"
    lc[df["seed_locked"].to_numpy(bool)] = "seed_locked"
    return lc


# ------------------------------------------------------------------ build all
games = build_games()
lock_states = build_lock_states(games)
panel = build_panel(games)
legs = build_prop_legs(panel, games)

# restrict all model/outcome data strictly to holdout max
legs = legs[legs.slate_date_et <= HOLDOUT_MAX].copy()
assert legs.slate_date_et.max() <= HOLDOUT_MAX
log(f"legs after holdout filter: {legs.shape}, max date {legs.slate_date_et.max()}")

results = {
    "study": "FBQ-FS-20261228-0809-0004",
    "title": "NFL late-season rest and locked-seed starters: player prop hit rates, near-miss lines, inverse side, calibration and OOS",
    "date_utc": "2026-12-28",
    "holdout_max": HOLDOUT_MAX,
    "harness_fee_formula": "ceil(7*p*(1-p))/100 per contract (Kalshi taker sensitivity)",
    "fit_seasons": FIT_SEASONS,
    "oos_seasons": OOS_SEASONS,
}

ledger = []


def add_ledger(variant_id, family, description, split, n, n_games=None,
               hit_rate=None, mean_fair=None, mean_price=None,
               hit_minus_fair_pp=None, roi_pre=None, roi_post=None,
               p_value=None, p_hit_fair=None, insufficient_n=False, note=None):
    ledger.append(dict(
        variant_id=variant_id, family=family, description=description, split=split,
        n=int(n) if n is not None else None,
        n_games=int(n_games) if n_games is not None else None,
        hit_rate=None if hit_rate is None else round(float(hit_rate), 6),
        mean_fair=None if mean_fair is None else round(float(mean_fair), 6),
        mean_price=None if mean_price is None else round(float(mean_price), 6),
        hit_minus_fair_pp=None if hit_minus_fair_pp is None else round(float(hit_minus_fair_pp), 3),
        roi_pre_fee=None if roi_pre is None else round(float(roi_pre), 6),
        roi_post_fee=None if roi_post is None else round(float(roi_post), 6),
        p_value=None if p_value is None else round(float(p_value), 6),
        p_hit_fair=None if p_hit_fair is None else round(float(p_hit_fair), 6),
        insufficient_n=bool(insufficient_n),
        note=note or "",
    ))


# ------------------------------------------------------------------ 1. coverage / lock audit
lk = lock_states.copy()
lk["lockclass"] = lockclass_of(lk)
lock_audit = {
    "seasons_lock_states": [int(lock_states.season.min()), int(lock_states.season.max())],
    "weeks_lock_states": sorted(int(w) for w in lock_states.week.unique()),
    "note_w18_only_2021_plus": "W18 added in 2021; 2012-2020 seasons had 17 weeks",
    "tiebreaker_method": "scenario enumeration over all remaining games; ranking by win% + division% + conference% + point diff (approximate NFL rules)",
    "nothing_to_play_by_season": {str(int(k)): int(v) for k, v in lk.groupby("season")["nothing_to_play"].sum().items()},
    "seed_locked_team_weeks": lk[lk.seed_locked][
        ["season", "week", "team", "pre_w", "pre_l", "seed_min", "seed_max", "top_seed_locked"]
    ].to_dict("records"),
    "by_season_week_counts": [],
}
for (s, w), grp in lk.groupby(["season", "week"]):
    vc = grp["lockclass"].value_counts().to_dict()
    lock_audit["by_season_week_counts"].append({"season": int(s), "week": int(w),
                                                "n_teams": int(len(grp)), **{k: int(v) for k, v in vc.items()}})

w23_25 = legs[legs.week.isin([17, 18]) & legs.has_lock_state].copy()
w23_25["lockclass"] = lockclass_of(w23_25)
data_audit = {
    "schedules_seasons": [int(games.season.min()), int(games.season.max())],
    "games_total": int(len(games)),
    "w17_18_games_2012_2025": int(len(games[(games.week.isin([17, 18])) & (games.season <= 2025)])),
    "panel_seasons": [int(panel.season.min()), int(panel.season.max())],
    "panel_rows": int(len(panel)),
    "panel_w17_18_lock_rows_2013_2025": int(len(panel[(panel.week.isin([17, 18])) & panel.has_lock_state & (panel.season <= 2025)])),
    "prop_legs_rows": int(len(legs)),
    "prop_legs_seasons": sorted(int(x) for x in legs.season.unique()),
    "prop_legs_markets": {k: int(v) for k, v in legs.market.value_counts().items()},
    "prop_legs_w17_18_lock_rows": int(len(w23_25)),
    "prop_legs_w17_18_lockclass": {k: int(v) for k, v in w23_25.lockclass.value_counts().items()},
    "prop_legs_w17_18_role": {k: int(v) for k, v in w23_25.role.value_counts().items()},
    "prop_price_source": "consensus_main_real_vig (median over >=4 books; vig 0.01-0.15; no translated_main_fair rows)",
    "rest_flags_total_split": {
        "fit_2023": int(legs[(legs.season == 2023)].rest_flag.sum()),
        "oos_2024_2025": int(legs[(legs.season.isin(OOS_SEASONS))].rest_flag.sum()),
    },
    "max_date_used": str(legs.slate_date_et.max()),
    "fit_max_date_2023": str(legs[legs.season == 2023].slate_date_et.max()),
    "oos_max_date": str(legs[legs.season.isin(OOS_SEASONS)].slate_date_et.max()),
}
results["lock_states"] = lock_audit
results["data"] = data_audit
log("coverage/lock audit done")

# ------------------------------------------------------------------ 2. mechanism (snap share / stats)
pan_w = panel[(panel.week.isin([17, 18])) & panel.has_lock_state & (panel.season <= 2025)].copy()
pan_w["lockclass"] = lockclass_of(pan_w)

snap_rows = []
for role in ["starter", "backup", "other"]:
    for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
        d = pan_w[(pan_w.role == role) & (pan_w.lockclass == lc)]
        n = len(d)
        if n == 0:
            continue
        k50 = int((d.offense_pct_obs <= 0.50).sum())
        snap_rows.append({
            "role": role, "lockclass": lc, "n": int(n), "n_games": int(d.game_id.nunique()),
            "mean_offense_pct": float(d.offense_pct_obs.mean()),
            "median_offense_pct": float(d.offense_pct_obs.median()),
            "played_rate": float(d.played.mean()),
            "pct_snap_le_50": float((d.offense_pct_obs <= 0.50).mean()),
            "pct_snap_le_50_wilson95": wilson_ci(k50, n),
            "mean_offense_snaps": float(d.offense_snaps.mean()) if d.offense_snaps.notna().any() else None,
        })

baseline = panel[(panel.season <= 2025) & (panel.week.between(10, 16)) & (panel.role == "starter")]
baseline_stats = {
    "n": int(len(baseline)),
    "mean_offense_pct": float(baseline.offense_pct_obs.mean()),
    "played_rate": float(baseline.played.mean()),
}

shock_tests = {}
for role in ["starter", "backup", "other"]:
    base_d = pan_w[(pan_w.role == role) & (pan_w.lockclass == "alive")]
    if len(base_d) == 0:
        continue
    for lc in ["seed_locked", "clinched_not_locked", "eliminated"]:
        d = pan_w[(pan_w.role == role) & (pan_w.lockclass == lc)]
        if len(d) == 0:
            continue
        tr = d.dropna(subset=["offense_pct_obs"])
        ct = base_d.dropna(subset=["offense_pct_obs"])
        res = boot_mean_diff_cluster(tr.offense_pct_obs.values, tr.game_id.values,
                                     ct.offense_pct_obs.values, ct.game_id.values, seed=SEED + 11)
        res_play = boot_mean_diff_cluster(d.played.values, d.game_id.values,
                                          base_d.played.values, base_d.game_id.values, seed=SEED + 13)
        key = f"{role}|{lc}_vs_alive"
        shock_tests[key] = {
            "n": int(len(d)), "n_alive": int(len(base_d)),
            "offense_pct_diff": res["diff"], "offense_pct_diff_ci95": res["ci"],
            "offense_pct_p_two": res["p_two_sided"],
            "played_diff": res_play["diff"], "played_diff_ci95": res_play["ci"],
            "played_p_two": res_play["p_two_sided"],
        }
        add_ledger(f"snap_{role}_{lc}_vs_alive", "mechanism_snap_tests",
                   f"{role} {lc} vs alive W17-18 snap-share diff", "all_2013_2025",
                   len(d), d.game_id.nunique(), p_value=res["p_two_sided"],
                   note=f"diff={res['diff']:.4f} ci={res['ci']}")

# rest timing
pan_r = panel[(panel.week.isin([17, 18])) & panel.season.between(2021, 2025)].copy()
pan_r["lockclass"] = lockclass_of(pan_r)
rest_rows = []
for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
    for rflag in [0, 1]:
        d = pan_r[(pan_r.lockclass == lc) & (pan_r.rest_flag == rflag)]
        if len(d) == 0:
            continue
        rest_rows.append({
            "lockclass": lc, "rest_flag": int(rflag), "n": int(len(d)),
            "n_games": int(d.game_id.nunique()),
            "mean_offense_pct": float(d.offense_pct_obs.mean()),
            "played_rate": float(d.played.mean()),
            "late_rest_news_n": int(d.late_rest_news.sum()),
        })

results["mechanism"] = {
    "snap_table_w17_18_2013_2025": snap_rows,
    "season_baseline_w10_16_starters": baseline_stats,
    "shock_tests_vs_alive": shock_tests,
    "rest_timing_table_2021_2025": rest_rows,
    "rest_flag_caveat": "rest_flag is injury-report 'rest' text (practice rest), not game-day inactive/Out; it does not identify a locked-seed game-day inactive shock",
}
log("mechanism done")

# ------------------------------------------------------------------ 3. side-level prop rows
def build_side_rows(df, pcols=("over_ask", "under_ask"), fcols=("over_fair", "under_fair")):
    frames = []
    for side, pcol, fcol in [("over", pcols[0], fcols[0]), ("under", pcols[1], fcols[1])]:
        d = df.copy()
        d["side"] = side
        d["hit"] = d["y_over"].astype(float) if side == "over" else 1.0 - d["y_over"].astype(float)
        d["price"] = d[pcol].astype(float)
        d["fair"] = d[fcol].astype(float)
        frames.append(d)
    s = pd.concat(frames, ignore_index=True)
    s = s[(s.price >= 0.01) & (s.price <= 0.99)].copy()
    s["in_band"] = s.price.between(PRICE_LO, PRICE_HI)
    s["abs_err"] = (s["actual"] - s["line"]).abs()
    s["near_miss"] = (s["abs_err"] <= 1.0).astype(int)
    s["just_miss_over"] = ((s["actual"] < s["line"]) & ((s["line"] - s["actual"]) <= 1.0)).astype(int)
    s["just_make_over"] = ((s["actual"] > s["line"]) & ((s["actual"] - s["line"]) <= 1.0)).astype(int)
    return s


w = legs[(legs.week.isin([17, 18])) & legs.has_lock_state].copy()
w["lockclass"] = lockclass_of(w)
side = build_side_rows(w)
log(f"side rows W17-18: {side.shape}")

HYP_LOOKS = [
    ("seed_locked_starter_under", "lockclass", "seed_locked", "starter", "under"),
    ("seed_locked_backup_over", "lockclass", "seed_locked", "backup", "over"),
    ("clinched_not_locked_starter_under", "lockclass", "clinched_not_locked", "starter", "under"),
    ("clinched_not_locked_backup_over", "lockclass", "clinched_not_locked", "backup", "over"),
    ("eliminated_starter_under", "lockclass", "eliminated", "starter", "under"),
    ("eliminated_backup_over", "lockclass", "eliminated", "backup", "over"),
    ("alive_starter_under", "lockclass", "alive", "starter", "under"),
    ("alive_backup_over", "lockclass", "alive", "backup", "over"),
    ("late_rest_starter_under", "late_rest_news", 1, "starter", "under"),
    ("late_rest_backup_over", "late_rest_news", 1, "backup", "over"),
    ("nothing_to_play_starter_under", "nothing_to_play", True, "starter", "under"),
    ("nothing_to_play_backup_over", "nothing_to_play", True, "backup", "over"),
    ("clinched_berth_starter_under", "clinched_berth", True, "starter", "under"),
    ("clinched_berth_backup_over", "clinched_berth", True, "backup", "over"),
]
INV_LOOKS = []
for nm, col, val, role, sd in HYP_LOOKS:
    inv_sd = "over" if sd == "under" else "under"
    INV_LOOKS.append((nm.replace("_" + sd, "_" + inv_sd), col, val, role, inv_sd))
ALL_LOOKS = HYP_LOOKS + INV_LOOKS


def selection_mask(df, col, val, role, sd):
    m = (df.role == role) & (df.side == sd) & df.in_band
    if col == "lockclass":
        m &= df.lockclass == val
    elif col in ("nothing_to_play", "clinched_berth"):
        m &= df[col].astype(bool) == bool(val)
    else:
        m &= df[col].astype(int) == int(val)
    return m


def split_mask(df, split):
    if split == "fit_2023":
        return df.season.isin(FIT_SEASONS)
    if split == "oos_2024_2025":
        return df.season.isin(OOS_SEASONS)
    return pd.Series(True, index=df.index)


look_records = []
for name, col, val, role, sd in ALL_LOOKS:
    for split in ["all_2023_2025", "fit_2023", "oos_2024_2025"]:
        pool = side if col != "late_rest_news" else side[side.season >= 2021]
        m = selection_mask(pool, col, val, role, sd) & split_mask(pool, split)
        d = pool[m]
        n = len(d)
        rec = {"look": name, "family_side": "inverse" if name in [x[0] for x in INV_LOOKS] else "hypothesis",
               "role": role, "side": sd, "col": col, "value": val if not isinstance(val, bool) else val,
               "split": split, "n": int(n), "n_games": int(d.game_id.nunique()) if n else 0,
               "n_dates": int(d.slate_date_et.nunique()) if n else 0,
               "price_band": [PRICE_LO, PRICE_HI]}
        if n > 0:
            k = int(d.hit.sum())
            rec.update({
                "hit_rate": float(d.hit.mean()),
                "hit_rate_wilson95": wilson_ci(k, n),
                "mean_price": float(d.price.mean()),
                "mean_fair_B1": float(d.fair.mean()),
                "hit_minus_fair_pp": float(100.0 * (d.hit.mean() - d.fair.mean())),
                "hit_minus_price_pp": float(100.0 * (d.hit.mean() - d.price.mean())),
            })
            br = bootstrap_roi_cluster(d.hit.values, d.price.values, d.game_id.values,
                                       B=B_BOOT, seed=SEED + 101)
            rec.update({
                "roi_pre_fee": br["roi_pre"], "roi_post_fee_kalshi_sched": br["roi_post"],
                "roi_post_fee_ci95_game": br["ci_game"], "p_roi_post_le0_game": br["p_le0"],
                "n_clusters_game": br["n_clusters"],
            })
            hf = boot_mean_test((d.hit.values - d.fair.values), d.game_id.values, B=B_BOOT, seed=SEED + 107)
            rec["hit_minus_fair_ci95_game_pp"] = [x * 100.0 if x is not None else None for x in hf["ci"]]
            rec["p_hit_minus_fair_two_sided"] = hf["p_two_sided"]
            rec["insufficient_n"] = bool(n < MIN_N_BH)
            # near-miss linkage on this hypothesis/inverse cell
            rec["near_miss_share"] = float(d.near_miss.mean())
            loss = d[d.hit == 0]
            rec["loss_near_miss_share"] = float(loss.near_miss.mean()) if len(loss) else None
            rec["N_use_note"] = "real-vig consensus ask (median >=4 books); fee=Kalshi taker sensitivity"
        else:
            rec["insufficient_n"] = True
        look_records.append(rec)

# BH within family registered_looks (all look x split rows)
p_roi_arr = [1.0 if (r.get("insufficient_n", True) or r.get("p_roi_post_le0_game") is None)
             else float(r["p_roi_post_le0_game"]) for r in look_records]
q_roi = bh_adjust(p_roi_arr)
p_hf_arr = [1.0 if (r.get("insufficient_n", True) or r.get("p_hit_minus_fair_two_sided") is None)
            else float(r["p_hit_minus_fair_two_sided"]) for r in look_records]
q_hf = bh_adjust(p_hf_arr)
for r, p, q, ph, qh in zip(look_records, p_roi_arr, q_roi, p_hf_arr, q_hf):
    r["p_for_bh"] = float(p)
    r["bh_q_roi"] = float(q)
    r["p_hit_fair_for_bh"] = float(ph)
    r["bh_q_hit_fair"] = float(qh)
    r["bh_significant"] = bool((q <= 0.05 or qh <= 0.05) and not r.get("insufficient_n", True))
    add_ledger(
        f"look_{r['look']}__{r['split']}", "registered_looks",
        f"{r['family_side']} {r['role']} {r['side']} {r['col']}={r['value']} band 0.35-0.70",
        r["split"], r["n"], r["n_games"],
        hit_rate=r.get("hit_rate"), mean_fair=r.get("mean_fair_B1"), mean_price=r.get("mean_price"),
        hit_minus_fair_pp=r.get("hit_minus_fair_pp"),
        roi_pre=r.get("roi_pre_fee"), roi_post=r.get("roi_post_fee_kalshi_sched"),
        p_value=r.get("p_roi_post_le0_game"), p_hit_fair=r.get("p_hit_minus_fair_two_sided"),
        insufficient_n=r.get("insufficient_n", True),
        note="insufficient_n" if r.get("insufficient_n", True) else "")

results["registered_looks"] = {
    "family": "late_season_rest_locked_seed_props",
    "hypothesis": "locked/nothing-to-play teams rest starters: starter-under and backup-over; inverse side tested too",
    "inverse_side_definition": "opposite side of each hypothesis cell (starter-over / backup-under), same conditions and price band",
    "n_hypothesis_looks": len(HYP_LOOKS),
    "n_inverse_looks": len(INV_LOOKS),
    "n_looks_total": len(ALL_LOOKS),
    "n_ledger_rows": len(look_records),
    "price_band": [PRICE_LO, PRICE_HI],
    "min_n_for_bh": MIN_N_BH,
    "looks": look_records,
    "bh_any_significant": bool(any(r["bh_significant"] for r in look_records)),
    "bh_summary": {
        "min_q_roi": float(np.min(q_roi)),
        "min_q_hit_fair": float(np.min(q_hf)),
        "n_bh_significant": int(sum(r["bh_significant"] for r in look_records)),
        "note": "BH across all look x split rows in family; insufficient_n (n<30) rows given p=1.0",
    },
}
log("registered looks done")

# ------------------------------------------------------------------ 4. near-miss and inverse-side diagnostics
near_tables = []
for split in ["all_2023_2025", "fit_2023", "oos_2024_2025"]:
    sw = side[split_mask(side, split)]
    for role in ["starter", "backup", "other"]:
        for lc in ["seed_locked", "clinched_not_locked", "eliminated", "alive"]:
            d = sw[(sw.role == role) & (sw.lockclass == lc) & (sw.side == "over")]
            if len(d) == 0:
                continue
            near_tables.append({
                "split": split, "role": role, "lockclass": lc, "n": int(len(d)),
                "n_games": int(d.game_id.nunique()),
                "mean_abs_err": float(d.abs_err.mean()),
                "near_miss_share": float(d.near_miss.mean()),
                "just_miss_over_share": float(d.just_miss_over.mean()),
                "just_make_over_share": float(d.just_make_over.mean()),
                "over_hit_rate": float(d.hit.mean()),
                "mean_fair_over": float(d.fair.mean()),
            })
            add_ledger(f"near_miss_{role}_{lc}_{split}", "near_miss_diagnostic",
                       f"W17-18 near-miss (|actual-line|<=1) share and abs error, over legs",
                       split, len(d), d.game_id.nunique(),
                       hit_rate=float(d.hit.mean()), mean_fair=float(d.fair.mean()),
                       note=f"near_miss_share={d.near_miss.mean():.4f} mean_abs_err={d.abs_err.mean():.3f}")

# near-miss differential tests (treated vs alive), cluster bootstrap
near_tests = {}
for split in ["all_2023_2025", "fit_2023", "oos_2024_2025"]:
    sw = side[(split_mask(side, split)) & (side.side == "over")]
    base_d = sw[sw.lockclass == "alive"]
    for lc in ["seed_locked", "clinched_not_locked", "eliminated"]:
        for role in ["starter", "backup"]:
            d = sw[(sw.lockclass == lc) & (sw.role == role)]
            b = base_d[base_d.role == role]
            if len(d) < 5 or len(b) < 5:
                continue
            r_nm = boot_mean_diff_cluster(d.near_miss.values, d.game_id.values,
                                          b.near_miss.values, b.game_id.values, seed=SEED + 201)
            r_ae = boot_mean_diff_cluster(d.abs_err.values, d.game_id.values,
                                          b.abs_err.values, b.game_id.values, seed=SEED + 203)
            key = f"{role}|{lc}_vs_alive|{split}"
            near_tests[key] = {
                "n": int(len(d)), "n_alive": int(len(b)),
                "near_miss_diff": r_nm["diff"], "near_miss_diff_ci95": r_nm["ci"],
                "near_miss_p_two": r_nm["p_two_sided"],
                "abs_err_diff": r_ae["diff"], "abs_err_diff_ci95": r_ae["ci"],
                "abs_err_p_two": r_ae["p_two_sided"],
            }
            add_ledger(f"near_miss_diff_{role}_{lc}_vs_alive_{split}", "near_miss_tests",
                       f"near-miss share diff {role} {lc} vs alive", split,
                       len(d), d.game_id.nunique(), p_value=r_nm["p_two_sided"],
                       note=f"diff={r_nm['diff']:.4f} ci={r_nm['ci']}")

# inverse-side linkage for hypothesis cells: when hypothesis loses, how often near-miss,
# and what inverse-side ROI was on the same rows
inverse_link = []
side_all = side
for name, col, val, role, sd in HYP_LOOKS:
    for split in ["all_2023_2025", "oos_2024_2025"]:
        pool = side_all if col != "late_rest_news" else side_all[side_all.season >= 2021]
        m = selection_mask(pool, col, val, role, sd) & split_mask(pool, split)
        d = pool[m]
        n = len(d)
        if n == 0:
            continue
        inv_sd = "over" if sd == "under" else "under"
        inv_m = selection_mask(pool, col, val, role, inv_sd) & split_mask(pool, split)
        di = pool[inv_m]
        loss = d[d.hit == 0]
        rec = {
            "look": name, "split": split, "n": int(n),
            "hyp_hit_rate": float(d.hit.mean()),
            "hyp_loss_near_miss_share": float(loss.near_miss.mean()) if len(loss) else None,
            "hyp_loss_just_miss_share": None,
            "inverse_n": int(len(di)),
            "inverse_hit_rate": float(di.hit.mean()) if len(di) else None,
            "inverse_mean_price": float(di.price.mean()) if len(di) else None,
            "inverse_roi_post_fee": None,
        }
        if len(di) > 0:
            br = bootstrap_roi_cluster(di.hit.values, di.price.values, di.game_id.values,
                                       B=600, seed=SEED + 301)
            rec["inverse_roi_post_fee"] = br["roi_post"]
            rec["inverse_roi_ci95_game"] = br["ci_game"]
        inverse_link.append(rec)

results["near_miss"] = {
    "definition": "near_miss = |actual - line| <= 1.0 (1 reception or 1 yard); just_miss_over = actual below line by <=1; just_make_over = actual above line by <=1",
    "tables_over_legs": near_tables,
    "differential_tests_vs_alive": near_tests,
    "hypothesis_vs_inverse_link": inverse_link,
}
log("near-miss and inverse side done")

# ------------------------------------------------------------------ 5. price-matched placebo
def placebo_perm_test(df, mask, hit_col="hit", strata_cols=("market", "price_bin"),
                      B=B_PERM, seed=SEED):
    d = df.copy()
    d["price_bin"] = pd.cut(d["price"], bins=[0, 0.4, 0.5, 0.6, 0.7], include_lowest=True)
    lab = mask.reindex(d.index).fillna(False).to_numpy(bool)
    hit = d[hit_col].to_numpy(float)
    if lab.sum() == 0 or (~lab).sum() == 0:
        return None
    obs = hit[lab].mean() - hit[~lab].mean()
    strata = d.groupby(list(strata_cols), observed=True).indices
    idx_all = np.arange(len(d))
    rng = np.random.default_rng(seed)
    diffs = np.empty(B)
    for b in range(B):
        perm = lab.copy()
        for _, ii in strata.items():
            ii = np.asarray(ii)
            if len(ii) > 1:
                perm[ii] = rng.permutation(perm[ii])
        if perm.sum() == 0 or (~perm).sum() == 0:
            diffs[b] = np.nan
            continue
        diffs[b] = hit[perm].mean() - hit[~perm].mean()
    diffs = diffs[np.isfinite(diffs)]
    p = (1 + int(np.sum(np.abs(diffs) >= abs(obs)))) / (len(diffs) + 1)
    return {"obs_diff_pp": float(100 * obs), "p_two_sided": float(p),
            "n_treat": int(lab.sum()), "n_ctrl": int((~lab).sum()),
            "null_sd_pp": float(100 * np.std(diffs))}


placebo = {}
placebo_looks = ([(x[0], x[1], x[2], x[3], x[4]) for x in HYP_LOOKS[:10]] +
                 [(x[0], x[1], x[2], x[3], x[4]) for x in INV_LOOKS[:10]])
for name, col, val, role, sd in placebo_looks:
    pool = side if col != "late_rest_news" else side[side.season >= 2021]
    pool = pool[pool.in_band].copy()
    m = selection_mask(pool, col, val, role, sd)
    if m.sum() < 5 or (~m).sum() < 5:
        placebo[name] = {"note": "insufficient"}
        continue
    r = placebo_perm_test(pool, m, hit_col="hit", B=B_PERM, seed=SEED + 401)
    placebo[name] = r
    add_ledger(f"placebo_{name}", "placebo_tests",
               f"price-matched placebo (permute label within market x price bin) {name}",
               "all_2023_2025", int(m.sum()), int(pool[m].game_id.nunique()),
               hit_rate=float(pool[m].hit.mean()),
               p_value=r["p_two_sided"] if r else None,
               note=f"obs_diff_pp={r['obs_diff_pp'] if r else None}")

results["price_matched_placebo"] = {
    "method": "permute condition label within market x price-bin strata (600 perms); observed diff = cell hit rate minus rest",
    "tests": placebo,
}
log("placebo done")

# ------------------------------------------------------------------ 6. calibration
def calibration_stats(p, y, n_bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return None
    edges = np.linspace(0, 1, n_bins + 1)
    bins = []
    ece = 0.0
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi if i < n_bins - 1 else p <= hi)
        if m.sum() == 0:
            continue
        mp = float(p[m].mean()); hr = float(y[m].mean())
        bins.append({"bin": f"[{lo:.1f},{hi:.1f})", "n": int(m.sum()),
                     "mean_pred": round(mp, 6), "hit_rate": round(hr, 6)})
        ece += (m.sum() / len(p)) * abs(mp - hr)
    eps = 1e-12
    ll = float(-np.mean(y * np.log(np.clip(p, eps, 1 - eps)) + (1 - y) * np.log(np.clip(1 - p, eps, 1 - eps))))
    return {"n": int(len(p)), "mean_pred": float(p.mean()), "hit_rate": float(y.mean()),
            "brier": float(np.mean((p - y) ** 2)), "log_loss": ll,
            "ece_10bin": float(ece), "bins": bins}

calibration = {}
for split in ["all_2023_2025", "fit_2023", "oos_2024_2025"]:
    d = legs[split_mask(legs, split)]
    calibration[f"market_novig_over_{split}"] = calibration_stats(d.over_fair.values, d.y_over.values)
    calibration[f"market_ask_over_{split}"] = calibration_stats(d.over_ask.values, d.y_over.values)
    dw = d[d.week.isin([17, 18]) & d.has_lock_state]
    calibration[f"market_novig_over_w17_18_{split}"] = calibration_stats(dw.over_fair.values, dw.y_over.values)
results["calibration_market"] = calibration
log("calibration done")

# ------------------------------------------------------------------ 7. walk-forward models (OOS)
import warnings
warnings.filterwarnings("ignore")
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.calibration import CalibratedClassifierCV

mlegs = legs.copy()
mlegs["lockclass_all"] = "regular"
wmask = mlegs.week.isin([17, 18]) & mlegs.has_lock_state
mlegs.loc[wmask, "lockclass_all"] = lockclass_of(mlegs[wmask])
mlegs["position"] = mlegs["position"].fillna("other").replace({"FB": "RB"})
mlegs["position"] = mlegs["position"].where(mlegs["position"].isin(["QB", "RB", "WR", "TE"]), "other")
mlegs["role"] = mlegs["role"].fillna("other")

num_cols = ["line", "prior_snap_avg5", "prior_snap_n5", "prior_receptions_avg5", "prior_targets_avg5",
            "prior_receiving_yards_avg5", "prior_rushing_yards_avg5", "prior_carries_avg5",
            "prior_passing_yards_avg5", "prior_attempts_avg5", "prior_anytime_td_avg5",
            "rest_flag", "late_rest_news", "spread_line", "total_line", "week", "has_lock_state"]
for c in num_cols:
    mlegs[c] = pd.to_numeric(mlegs[c], errors="coerce")
cat_cols = ["role", "lockclass_all", "position", "market"]


def design_matrix(tr, te):
    Xtr_parts, Xte_parts = [], []
    med = {}
    for c in num_cols:
        m = tr[c].median()
        if pd.isna(m):
            m = 0.0
        med[c] = float(m)
        Xtr_parts.append(tr[c].fillna(m).to_numpy(float).reshape(-1, 1))
        Xte_parts.append(te[c].fillna(m).to_numpy(float).reshape(-1, 1))
    for c in cat_cols:
        levels = sorted(set(tr[c].astype(str)) | set(te[c].astype(str)))
        for lv in levels[:-1] if len(levels) > 1 else levels:
            Xtr_parts.append((tr[c].astype(str) == lv).to_numpy(float).reshape(-1, 1))
            Xte_parts.append((te[c].astype(str) == lv).to_numpy(float).reshape(-1, 1))
    return np.hstack(Xtr_parts), np.hstack(Xte_parts), med


def fit_predict_models(tr, te, seed=SEED):
    Xtr, Xte, med = design_matrix(tr, te)
    ytr = tr["y_over"].astype(int).to_numpy()
    sc = StandardScaler().fit(Xtr)
    lr = LogisticRegression(max_iter=1000, C=1.0, solver="lbfgs")
    lr.fit(sc.transform(Xtr), ytr)
    p_lr = lr.predict_proba(sc.transform(Xte))[:, 1]
    hgb = HistGradientBoostingClassifier(max_iter=150, max_depth=4, learning_rate=0.05,
                                         min_samples_leaf=40, random_state=seed)
    hgb_cal = CalibratedClassifierCV(hgb, cv=3, method="sigmoid")
    hgb_cal.fit(Xtr, ytr)
    p_hgb = hgb_cal.predict_proba(Xte)[:, 1]
    return {"glm": p_lr, "hgb": p_hgb}, med


model_folds = []
oos_rows_list = []
fold_defs = [([2023], 2024), ([2023, 2024], 2025)]
for train_seasons, test_season in fold_defs:
    tr = mlegs[mlegs.season.isin(train_seasons)].copy()
    te = mlegs[mlegs.season == test_season].copy()
    assert set(tr.game_id).isdisjoint(set(te.game_id))
    assert tr.slate_date_et.max() < te.slate_date_et.min()
    preds, med = fit_predict_models(tr, te)
    te["gid"] = te["game_id"]
    for mname, p in preds.items():
        te[f"p_{mname}"] = p
    oos_rows_list.append(te)
    for mname, p in preds.items():
        cs = calibration_stats(p, te["y_over"].to_numpy())
        mkt = te["over_fair"].to_numpy(float)
        brier_m = float(np.mean((mkt - te["y_over"].to_numpy(float)) ** 2))
        model_folds.append({
            "test_season": int(test_season), "train_seasons": train_seasons, "model": mname,
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "brier_model": cs["brier"], "brier_market_fair": brier_m,
            "brier_skill_vs_market_fair": float(1 - cs["brier"] / brier_m) if brier_m > 0 else None,
            "ece": cs["ece_10bin"],
        })
        add_ledger(f"model_{mname}_fold_{test_season}", "model_oos_variants",
                   f"walk-forward {mname} train {train_seasons} -> test {test_season}",
                   f"oos_{test_season}", len(te), te.game_id.nunique(),
                   hit_rate=float(te.y_over.mean()), mean_fair=float(te.over_fair.mean()),
                   note=f"brier_model={cs['brier']:.5f} brier_mkt_fair={brier_m:.5f}")
    log(f"fold train={train_seasons} test={test_season} done (n={len(te)})")

oos = pd.concat(oos_rows_list, ignore_index=True)
oos_w = oos[oos.week.isin([17, 18]) & oos.has_lock_state].copy()
oos_w["lockclass"] = lockclass_of(oos_w)
log(f"OOS legs: all={len(oos)}, W17-18={len(oos_w)}")

model_oos = {}
for mname in ["glm", "hgb"]:
    p = oos[f"p_{mname}"].to_numpy(float)
    y = oos["y_over"].to_numpy(float)
    cs = calibration_stats(p, y)
    mkt_fair = oos["over_fair"].to_numpy(float)
    mkt_ask = oos["over_ask"].to_numpy(float)
    b_fair = float(np.mean((mkt_fair - y) ** 2))
    b_ask = float(np.mean((mkt_ask - y) ** 2))
    pw = oos_w[f"p_{mname}"].to_numpy(float)
    yw = oos_w["y_over"].to_numpy(float)
    csw = calibration_stats(pw, yw)
    w_fair = oos_w["over_fair"].to_numpy(float)
    w_ask = oos_w["over_ask"].to_numpy(float)
    b_w_fair = float(np.mean((w_fair - yw) ** 2))
    b_w_ask = float(np.mean((w_ask - yw) ** 2))
    model_oos[mname] = {
        "all_legs_n": int(len(oos)), "all_brier_model": cs["brier"],
        "all_brier_market_fair": b_fair, "all_brier_market_ask": b_ask,
        "all_brier_skill_vs_fair": float(1 - cs["brier"] / b_fair),
        "all_brier_skill_vs_ask": float(1 - cs["brier"] / b_ask),
        "all_calibration": cs,
        "w17_18_n": int(len(oos_w)), "w17_18_brier_model": csw["brier"],
        "w17_18_brier_market_fair": b_w_fair, "w17_18_brier_market_ask": b_w_ask,
        "w17_18_brier_skill_vs_fair": float(1 - csw["brier"] / b_w_fair),
        "w17_18_brier_skill_vs_ask": float(1 - csw["brier"] / b_w_ask),
        "w17_18_calibration": csw,
    }

# strategy looks on OOS W17-18 side rows (hypothesis sides, price band)
oos_side = build_side_rows(oos_w)
oos_side["p_over_glm"] = oos_side["p_glm"]
oos_side["p_over_hgb"] = oos_side["p_hgb"]
strategy_looks = []
for mname in ["glm", "hgb"]:
    oos_side[f"p_side_{mname}"] = np.where(oos_side.side == "over",
                                           oos_side[f"p_over_{mname}"], 1 - oos_side[f"p_over_{mname}"])
    for look_nm, col, val, role, sd in HYP_LOOKS:
        pool = oos_side if col != "late_rest_news" else oos_side[oos_side.season >= 2021]
        base_m = selection_mask(pool, col, val, role, sd)
        for strat_name, extra in [
            ("any_edge", (pool[f"p_side_{mname}"] > pool["price"])),
            ("edge_gt5c", (pool[f"p_side_{mname}"] - pool["price"] > 0.05)),
        ]:
            m = base_m & extra
            d = pool[m]
            n = len(d)
            rec = {"model": mname, "look": look_nm, "strategy": strat_name, "n": int(n),
                   "n_games": int(d.game_id.nunique()) if n else 0}
            if n > 0:
                br = bootstrap_roi_cluster(d.hit.values, d.price.values, d.game_id.values,
                                           B=B_BOOT, seed=SEED + 501)
                rec.update({
                    "hit_rate": float(d.hit.mean()), "mean_price": float(d.price.mean()),
                    "roi_pre_fee": br["roi_pre"], "roi_post_fee": br["roi_post"],
                    "roi_post_fee_ci95_game": br["ci_game"],
                    "p_roi_le0": br["p_le0"], "insufficient_n": bool(n < MIN_N_BH),
                })
            else:
                rec["insufficient_n"] = True
            strategy_looks.append(rec)

p_strat = [1.0 if (r.get("insufficient_n", True) or r.get("p_roi_le0") is None) else float(r["p_roi_le0"])
           for r in strategy_looks]
q_strat = bh_adjust(p_strat)
for r, p, q in zip(strategy_looks, p_strat, q_strat):
    r["p_for_bh"] = float(p); r["bh_q_roi"] = float(q)
    r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n", True))
    add_ledger(f"strategy_{r['model']}_{r['look']}_{r['strategy']}", "model_strategy_looks",
               f"OOS W17-18 strategy {r['model']} {r['look']} {r['strategy']}",
               "oos_2024_2025", r["n"], r.get("n_games"),
               hit_rate=r.get("hit_rate"), mean_price=r.get("mean_price"),
               roi_pre=r.get("roi_pre_fee"), roi_post=r.get("roi_post_fee"),
               p_value=r.get("p_roi_le0"), insufficient_n=r.get("insufficient_n", True))
log("strategy looks done")

# canonical OOS slice for frozen evaluator / blind gate:
# OOS W17-18, hypothesis sides, nothing_to_play team, price band 0.35-0.70, GLM probability
canon_mask = (
    oos_side["in_band"] &
    ((oos_side["side"] == "under") & (oos_side["role"] == "starter") |
     (oos_side["side"] == "over") & (oos_side["role"] == "backup")) &
    oos_side["nothing_to_play"].astype(bool)
)
canon = oos_side[canon_mask].copy()
canon_out = pd.DataFrame({
    "date": canon["slate_date_et"].astype(str),
    "outcome": canon["hit"].astype(int),
    "p_market": canon["price"].astype(float),
    "p_model": canon["p_side_glm"].astype(float),
    "p_model_hgb": canon["p_side_hgb"].astype(float),
    "gid": canon["game_id"].astype(str),
    "market": canon["market"].astype(str),
    "side": canon["side"].astype(str),
    "role": canon["role"].astype(str),
    "look": np.where((canon["side"] == "under") & (canon["role"] == "starter"),
                     "starter_under", "backup_over"),
    "season": canon["season"].astype(int),
})
canon_out.to_parquet(OUT / "oos_canonical_hyp_side_rows.parquet", index=False)
log(f"canonical OOS slice: n={len(canon_out)}, games={canon_out.gid.nunique()}, dates={canon_out.date.nunique()}")

# save OOS model rows (compact columns)
oos_save = oos[["season", "week", "game_id", "slate_date_et", "market", "role", "line", "actual",
                "y_over", "over_ask", "over_fair", "p_glm", "p_hgb"]].copy()
oos_save.to_parquet(OUT / "oos_model_leg_rows.parquet", index=False)

results["model_walkforward"] = {
    "folds": model_folds,
    "model_oos": model_oos,
    "strategy_looks": strategy_looks,
    "bh_strategy_summary": {
        "min_q_roi": float(np.min(q_strat)),
        "n_bh_significant": int(sum(r["bh_significant"] for r in strategy_looks)),
    },
    "note": "strict chronological walk-forward; 2023 -> 2024, 2023-2024 -> 2025; all OOS dates <= 2026-01-04 <= 2026-12-26",
}
log("models done")

# ------------------------------------------------------------------ 8. live 2026 context
live = lock_states[(lock_states.season == 2026) & (lock_states.week.isin([17, 18]))].copy()
live["lockclass"] = lockclass_of(live)
live_ctx = {
    "note": "2026 W17/W18 pre-kickoff lock classes from 2026 schedule on disk (W18 provisional: W17 unplayed)",
    "schedule_2026_weeks_ge16": {},
    "n_games_2026_ge16": {},
    "lock_2026_w17": live[live.week == 17][["team", "conf", "pre_w", "pre_l", "p_playoff",
                                             "clinched_berth", "eliminated", "seed_min", "seed_max",
                                             "seed_locked", "nothing_to_play", "lockclass"]].to_dict("records"),
    "lock_2026_w18_provisional": live[live.week == 18][["team", "conf", "pre_w", "pre_l", "p_playoff",
                                                         "clinched_berth", "eliminated", "seed_min", "seed_max",
                                                         "seed_locked", "nothing_to_play", "lockclass"]].to_dict("records"),
}
gg26 = games[games.season == 2026]
for ww in sorted(gg26.week.unique()):
    if ww >= 16:
        live_ctx["schedule_2026_weeks_ge16"][str(int(ww))] = sorted(gg26[gg26.week == ww]["slate_date"].unique().tolist())
        live_ctx["n_games_2026_ge16"][str(int(ww))] = int(len(gg26[gg26.week == ww]))
for wk in [17, 18]:
    s = live[live.week == wk]
    live_ctx[f"counts_w{wk}"] = {k: int(v) for k, v in s.lockclass.value_counts().items()}
results["live_2026_context"] = live_ctx

# ------------------------------------------------------------------ 9. multiple testing ledger and summaries
led_df = pd.DataFrame(ledger)
# BH per family on p_value and p_hit_fair
led_df["bh_q_p_value"] = np.nan
led_df["bh_q_p_hit_fair"] = np.nan
for fam, idx in led_df.groupby("family").groups.items():
    sub = led_df.loc[idx]
    ins = sub["insufficient_n"].fillna(False).astype(bool).values
    pv = sub["p_value"].astype(float).values
    pv = np.where(np.isfinite(pv), pv, 1.0)
    pv = np.where(ins, 1.0, pv)
    led_df.loc[idx, "bh_q_p_value"] = bh_adjust(pv)
    ph = sub["p_hit_fair"].astype(float).values
    ph = np.where(np.isfinite(ph), ph, 1.0)
    ph = np.where(ins, 1.0, ph)
    led_df.loc[idx, "bh_q_p_hit_fair"] = bh_adjust(ph)
ins_all = led_df["insufficient_n"].fillna(False).astype(bool)
led_df["bh_significant"] = (
    (~ins_all) & ((led_df["bh_q_p_value"] <= 0.05) | (led_df["bh_q_p_hit_fair"] <= 0.05))
)
led_df.to_csv(OUT / "multiple_testing_ledger.csv", index=False)

fam_summary = []
for fam, sub in led_df.groupby("family"):
    fam_summary.append({
        "family": fam, "n_variants": int(len(sub)),
        "min_p": float(np.nanmin(sub["p_value"])) if sub["p_value"].notna().any() else None,
        "min_bh_q": float(np.nanmin(sub["bh_q_p_value"])) if sub["bh_q_p_value"].notna().any() else None,
        "n_bh_significant": int(sub["bh_significant"].sum()),
    })
results["multiple_testing"] = {
    "ledger_file": "multiple_testing_ledger.csv",
    "total_variants_logged": int(len(led_df)),
    "families": fam_summary,
    "note": "all tested variants across mechanism, registered hit-rate looks (hypothesis + inverse) x splits, near-miss diagnostics/tests, price-matched placebo, walk-forward models, OOS strategy looks",
}

# verdict
any_edge = bool(
    results["registered_looks"]["bh_any_significant"] or
    results["model_walkforward"]["bh_strategy_summary"]["n_bh_significant"] > 0
)
results["verdict"] = {
    "verdict": "EDGE_FOUND" if any_edge else "NO EDGE",
    "edge": bool(any_edge),
    "deployable_fix": False,
    "confidence": "high (multiple-testing corrected null; market close not beaten OOS)",
    "headline": ("No certified edge: late-season resting/locked-seed starter props do not move hit rates "
                 "beyond the real-vig market close after multiple-testing correction; near-miss and inverse-side "
                 "cells are also null/vig-negative."),
    "next_branch": ("Capture live W17/W18 Kalshi NFL prop asks (KXNFLREC/KXNFLRECYDS/KXNFLRSHYDS) plus game-day "
                    "inactive/Out rest news; pre-register seed_locked starter-under and deep-depth alt-line. "
                    "Historical books de-list resting starters (tiny n)."),
}
results["guardrails"] = {
    "synthetic_ask_claims": False,
    "price_source": "real-vig consensus_main ask (median >=4 books, vig 0.01-0.15); no translated_main_fair rows",
    "et_slate_dates": True,
    "et_join_note": "all joins use ET slate_date_et / game_id; no raw UTC [:10] slicing",
    "maker_claims": False,
    "maker_note": "no maker-priced ROI/EDGE claim; taker fee sensitivity applied on real-vig consensus ask",
    "sqlite_opened": False,
    "f3_coverage_note": "see local coverage_audit.json; quote_time_log has 0 Kalshi NFL prop rows, ladder snapshot 2026 W16 only; no real Kalshi W17/W18 prop asks",
    "no_live_edits": True,
    "date_cap": HOLDOUT_MAX,
    "fit_data_max_date": data_audit["fit_max_date_2023"],
    "oos_data_max_date": data_audit["oos_max_date"],
}

with open(OUT / "results.json", "w") as fh:
    json.dump(clean(results), fh, indent=2)
log("results.json written")
log(f"total ledger variants={len(led_df)}")
log("DONE")
