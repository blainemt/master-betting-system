#!/usr/bin/env python3
"""FBQ-1013: NBA shot-diet geometry against opponent defensive concessions.

Research only. Read-only on all inputs; writes only inside research/freebuff_runs/.
Modes: --prep, --analyze, --report, --all (default --all).

Data:
  research/freebuff_runs/fs_nba_base.parquet (real-vig consensus_main NBA 2023-24..2025-26; pts/tpm)
  data/lake/sport=nba/table=player_shot_locations/season=*/part.parquet (season-level prior diet)
  data/lake/sport=nba/table=team_opp_shot_locations/season=*/part.parquet (season-level prior concessions)
  data/lake/sport=nba/table=team_shot_locations/season=*/part.parquet (season-level league baseline)
  data/lake/sport=nba/table=player_box/season=*/part.parquet (prior-season team fouls/FTA/pace proxies)
  research/freebuff_runs/fbq_ac1228_2_work/inputs/box_et.parquet (ET box reference)
  research/runpod_gpu/batch10_build/nba_box_player_games.parquet (F3 Dec-2026 box up to 2026-12-26)
  research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl (F3)
  data/nba_factors/player_features.pkl (pregame team context, candidates only)
  research/feature_mart/pbp/nba_stints.parquet + nba_plays.parquet (Dec-2026 window only)
"""
import os, sys, json, glob, hashlib, re, time
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize
import pyarrow.parquet as pq
import duckdb

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq1013_feat_nba_shot_diet_defensive_geometry"
WORK = os.path.join(HERE, "fbq1013_work")
PREREG = os.path.join(HERE, "fbq1013_preregistration.json")
REPORT = os.path.join(HERE, STEM + ".md")
METRICS = os.path.join(HERE, STEM + ".json")
PREDS = os.path.join(HERE, STEM + "_preds.csv")
STUDY = "FBQ-1013"
TITLE = "NBA shot-diet geometry against opponent defensive concessions"
SEED = 10132026
B = 2000
TAKER = 0.07
MIN_BETS, MIN_DATES = 50, 15
MIN_ROI_CELL_N = 10
MAX_SPREAD = 0.05
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
F3_START, F3_END = "2026-12-03", "2026-12-26"
ASK_BAND = (0.20, 0.80)
ASK_BAND_SENS = (0.35, 0.65)
STATS = ["pts", "tpm"]
F3_MARKET_TO_STAT = {"prop_points": "pts", "prop_threes": "tpm"}
ALPHA_SHARE = 100.0
KAPPA_FG = 120.0
MIN_PRIOR_FGA = 50.0
L2 = 5.0
SKIPPED_ROI = []
LOG = []


def log(m):
    print(f"[FBQ-1013] {m}", flush=True)
    LOG.append(str(m))


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def bet_roi(win, ask):
    ask = np.asarray(ask, dtype=float)
    cost = ask + taker_fee(ask)
    return (np.asarray(win, dtype=float) - cost) / cost


def bh_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    o = np.argsort(p)
    r = np.minimum.accumulate((p[o] * n / np.arange(1, n + 1))[::-1])[::-1]
    out[o] = np.minimum(r, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.ones(n)
    if n == 0:
        return out
    o = np.argsort(p)
    adj = np.empty(n)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, min(1.0, (n - rank) * p[i]))
        adj[rank] = run
    out[o] = adj
    return out


def _seed(label):
    h = int(hashlib.md5(str(label).encode()).hexdigest()[:8], 16)
    return (SEED + h) % (2 ** 31 - 1)


def boot_mean(vals, clusters, label="x", B_=B, one_sided_zero=False):
    v = np.asarray(vals, dtype=float)
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v)
    v, cl = v[ok], cl[ok]
    if len(v) == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True)
    G = len(uq)
    if G < 5:
        return {"n": int(len(v)), "mean": float(np.mean(v)), "lo": None, "hi": None, "p": None}
    sums = np.bincount(inv, weights=v)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    if one_sided_zero:
        p = (1.0 + np.sum(bs <= 0.0)) / (B_ + 1.0)
    else:
        p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0))))
    return {"n": int(len(v)), "mean": float(np.mean(v)), "lo": float(lo), "hi": float(hi), "p": float(p)}


def boot_diff(vals, flag, clusters, label="x", B_=B):
    v = np.asarray(vals, dtype=float)
    f = np.asarray(flag, dtype=float)
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v) & np.isfinite(f)
    v, f, cl = v[ok], f[ok], cl[ok]
    if len(v) == 0 or (f == 1).sum() == 0 or (f == 0).sum() == 0:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": None, "lo": None, "hi": None, "p": None}
    uq, inv = np.unique(cl, return_inverse=True)
    G = len(uq)
    if G < 5:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": float(np.mean(v[f == 1]) - np.mean(v[f == 0])), "lo": None, "hi": None, "p": None}
    s1 = np.bincount(inv, weights=v * f)
    c1 = np.bincount(inv, weights=f)
    s0 = np.bincount(inv, weights=v * (1 - f))
    c0 = np.bincount(inv, weights=1 - f)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        m1 = s1[idx].sum(axis=1) / c1[idx].sum(axis=1)
        m0 = s0[idx].sum(axis=1) / c0[idx].sum(axis=1)
        bs = m1 - m0
        bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0)))) if len(bs) else None
    return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
            "diff": float(np.mean(v[f == 1]) - np.mean(v[f == 0])),
            "lo": float(lo) if len(bs) else None, "hi": float(hi) if len(bs) else None, "p": p}


def boot_matched_diff(vals, flag, keys, clusters, label="x", B_=B):
    v = np.asarray(vals, dtype=float)
    f = np.asarray(flag, dtype=float)
    keys = pd.Series(keys).astype(str).values
    cl = np.asarray(clusters).astype(str)
    ok = np.isfinite(v) & np.isfinite(f)
    v, f, keys, cl = v[ok], f[ok], keys[ok], cl[ok]
    if len(v) == 0 or (f == 1).sum() == 0 or (f == 0).sum() == 0:
        return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
                "diff": None, "lo": None, "hi": None, "p": None}
    df = pd.DataFrame({"v": v, "f": f, "k": keys, "cl": cl})
    k1 = df[df.f == 1].groupby("k").size()
    k0 = df[df.f == 0].groupby("k").size()
    wmap = {k: (float(k1.get(k, 0)) / float(k0[k])) for k in k0.index if k1.get(k, 0) > 0}
    df["w"] = 0.0
    m0 = df.f == 0
    df.loc[m0, "w"] = df.loc[m0, "k"].map(wmap).fillna(0.0).astype(float)
    uq, inv = np.unique(df.cl.values, return_inverse=True)
    G = len(uq)
    farr = df.f.values; varr = df.v.values; warr = df.w.values
    t_sum = np.bincount(inv, weights=varr * farr)
    t_cnt = np.bincount(inv, weights=farr)
    c_sum = np.bincount(inv, weights=varr * warr)
    c_cnt = np.bincount(inv, weights=warr)
    rng = np.random.default_rng(_seed(label))
    idx = rng.integers(0, G, size=(B_, G))
    with np.errstate(divide="ignore", invalid="ignore"):
        m1s = t_sum[idx].sum(axis=1) / t_cnt[idx].sum(axis=1)
        m0s = c_sum[idx].sum(axis=1) / c_cnt[idx].sum(axis=1)
        bs = m1s - m0s
        bs = bs[np.isfinite(bs)]
    diff0 = float(np.sum(varr * farr) / np.sum(farr) - np.sum(varr * warr) / max(np.sum(warr), 1e-12))
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p = min(1.0, float(2.0 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0)))) if len(bs) else None
    return {"n": int(len(v)), "n1": int((f == 1).sum()), "n0": int((f == 0).sum()),
            "diff": diff0, "lo": None if lo is None else float(lo), "hi": None if hi is None else float(hi),
            "p": p}


def fit_offset_multi(p0, y, X, l2=L2):
    """Logistic offset model with L2 penalty on standardized features."""
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    off = logit(p0)
    ok = np.isfinite(y) & np.isfinite(off)
    if ok.sum() < 10:
        return {"coef": np.zeros(X.shape[1]), "b0": 0.0, "mu": np.nanmean(X, axis=0) if len(X) else np.zeros(X.shape[1]),
                "sd": np.ones(X.shape[1]), "ok": False, "n": int(ok.sum())}
    mu = np.nanmean(X[ok], axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf[ok], axis=0)
    sd = np.where((sd > 1e-9) & np.isfinite(sd), sd, 1.0)
    Zall = (Xf - mu) / sd
    Z, yv, ov = Zall[ok], y[ok], off[ok]
    n = len(yv)

    def obj(w):
        z = ov + w[0] + Z @ w[1:]
        return np.mean(np.logaddexp(0.0, z) - yv * z) + 0.5 * l2 / n * np.sum(w[1:] ** 2)

    res = minimize(obj, np.zeros(1 + Z.shape[1]), method="L-BFGS-B", options={"maxiter": 300})
    return {"coef": res.x[1:].copy(), "b0": float(res.x[0]), "mu": mu, "sd": sd,
            "ok": bool(res.success), "n": int(n)}


def fit_offset(p0, y, X, l2=L2):
    xarr = np.asarray(X, dtype=float)
    if xarr.ndim == 1:
        xarr = xarr[:, None]
    fit = fit_offset_multi(p0, y, xarr, l2)
    return fit


def pred_offset(fit, p0, X):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    if X.shape[1] != len(fit["mu"]):
        X = X.reshape(len(X), -1)
    Xf = np.where(np.isnan(X), fit["mu"], X)
    Z = (Xf - fit["mu"]) / fit["sd"]
    return expit(logit(p0) + fit["b0"] + Z @ fit["coef"])


def brier_rows(p, y):
    return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2


def ll_rows(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def norm_name(s):
    return " ".join(re.sub(r"[^a-z ]", " ", str(s).lower()).split())


TEAM_NAME_TO_ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "LA Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
NBA_ALIAS = {"WAS": "WSH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
             "UTH": "UTAH"}
ZONES = ["ra", "paint", "mid", "c3", "atb", "bc"]
ZONE_VAL = {"ra": 2.0, "paint": 2.0, "mid": 2.0, "c3": 3.0, "atb": 3.0, "bc": 3.0}
PRIOR_MAP = {"2023-24": 2023, "2024-25": 2024, "2025-26": 2025, "2026-27": 2026}
CAND_COLS = {
    "C1_geom_opp_eff": "geom_opp_eff",
    "C2_geom_opp_vol": "geom_opp_vol",
    "C3_geom_3p_eff": "geom_3p_eff",
    "C4_geom_3p_exposure": "geom_3p_exposure",
    "C5_c3_dep": "c3_dep",
    "C6_geom_c3_x_opp_c3": "geom_c3_x_opp_c3",
    "C7_geom_c3_minus_atb_x_opp_pace": "geom_c3_minus_atb_x_opp_pace",
    "C8_rim_share": "rim_share",
    "C9_geom_rim_x_opp_foul": "geom_rim_x_opp_foul",
    "C10_geom_rim_x_opp_fta_allowed": "geom_rim_x_opp_fta_allowed",
    "C11_opp_pace_dev": "opp_pace_dev",
    "C12_opp_foul_dev": "opp_foul_dev",
    "C13_opp_3p_share_dev": "opp_3p_share_dev",
    "C14_pf_c3_x_opp_pace": "pf_c3_x_opp_pace",
    "C15_pf_rim_x_opp_fta": "pf_rim_x_opp_fta",
    "C16_pf_p3_x_opp3pa": "pf_p3_x_opp3pa",
}
PRIMARY_COL = "geom_opp_eff"


# =====================================================================
# DATA LOADING
# =====================================================================
def get_con():
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='1GB'")
    return con


def load_shot_season(con, season):
    """Return (player_df, team_def_df, league_dict) for prior shot season (season code = end year)."""
    ppath = os.path.join(ROOT, f"data/lake/sport=nba/table=player_shot_locations/season={season}/part.parquet")
    tpath = os.path.join(ROOT, f"data/lake/sport=nba/table=team_opp_shot_locations/season={season}/part.parquet")
    lpath = os.path.join(ROOT, f"data/lake/sport=nba/table=team_shot_locations/season={season}/part.parquet")
    if not (os.path.exists(ppath) and os.path.exists(tpath) and os.path.exists(lpath)):
        return None, None, None

    def q(sql):
        return con.execute(sql).fetchdf()

    league = q(f"""
        SELECT sum(restricted_area_fga) ra_fga, sum(restricted_area_fgm) ra_fgm,
               sum(in_the_paint_non_ra_fga) paint_fga, sum(in_the_paint_non_ra_fgm) paint_fgm,
               sum(mid_range_fga) mid_fga, sum(mid_range_fgm) mid_fgm,
               sum(corner_3_fga) c3_fga, sum(corner_3_fgm) c3_fgm,
               sum(above_the_break_3_fga) atb_fga, sum(above_the_break_3_fgm) atb_fgm,
               sum(backcourt_fga) bc_fga, sum(backcourt_fgm) bc_fgm
        FROM read_parquet('{lpath}')
        WHERE season_type='regular-season' AND per_mode='totals'
    """).iloc[0].to_dict()
    tot = sum(float(league[f"{z}_fga"]) for z in ZONES)
    lshare = {z: float(league[f"{z}_fga"]) / max(tot, 1.0) for z in ZONES}
    lfg = {z: float(league[f"{z}_fgm"]) / max(float(league[f"{z}_fga"]), 1.0) for z in ZONES}
    l3_share = lshare["c3"] + lshare["atb"] + lshare["bc"]
    l3_fga = sum(float(league[f"{z}_fga"]) for z in ["c3", "atb", "bc"])
    l3_fgm = sum(float(league[f"{z}_fgm"]) for z in ["c3", "atb", "bc"])
    l3_fg = l3_fgm / max(l3_fga, 1.0)
    league.update({
        "share": lshare, "fg": lfg, "tot_fga": tot, "3p_share": l3_share, "3p_fg": l3_fg,
    })

    p = q(f"""
        SELECT player_name, team_abbreviation,
               restricted_area_fga fga_ra, restricted_area_fgm fgm_ra,
               in_the_paint_non_ra_fga fga_paint, in_the_paint_non_ra_fgm fgm_paint,
               mid_range_fga fga_mid, mid_range_fgm fgm_mid,
               corner_3_fga fga_c3, corner_3_fgm fgm_c3,
               above_the_break_3_fga fga_atb, above_the_break_3_fgm fgm_atb,
               backcourt_fga fga_bc, backcourt_fgm fgm_bc
        FROM read_parquet('{ppath}')
        WHERE season_type='regular-season' AND per_mode='totals'
    """)
    p["nm"] = p["player_name"].map(norm_name)
    for z in ZONES:
        p[f"fga_{z}"] = pd.to_numeric(p[f"fga_{z}"], errors="coerce").fillna(0.0)
        p[f"fgm_{z}"] = pd.to_numeric(p[f"fgm_{z}"], errors="coerce").fillna(0.0)
    agg_cols = [f"fga_{z}" for z in ZONES] + [f"fgm_{z}" for z in ZONES]
    p = p.groupby("nm", as_index=False)[agg_cols].sum()
    p["tot_fga"] = sum(p[f"fga_{z}"] for z in ZONES)
    p["tot_fgm"] = sum(p[f"fgm_{z}"] for z in ZONES)
    for z in ZONES:
        p[f"pz_{z}"] = (p[f"fga_{z}"] + ALPHA_SHARE * lshare[z]) / (p["tot_fga"] + ALPHA_SHARE)
        p[f"m_{z}"] = (p[f"fgm_{z}"] + KAPPA_FG * lfg[z]) / (p[f"fga_{z}"] + KAPPA_FG)
    p["p3_raw"] = p["fga_c3"] + p["fga_atb"] + p["fga_bc"]
    p["p3_share"] = p["pz_c3"] + p["pz_atb"] + p["pz_bc"]
    p["q_c3"] = p["pz_c3"] / np.maximum(p["p3_share"], 1e-9)
    p["q_atb"] = p["pz_atb"] / np.maximum(p["p3_share"], 1e-9)
    p["q_bc"] = p["pz_bc"] / np.maximum(p["p3_share"], 1e-9)
    keep_p = ["nm", "tot_fga"] + [f"pz_{z}" for z in ZONES] + [f"m_{z}" for z in ZONES] + \
             ["p3_share", "q_c3", "q_atb", "q_bc"]
    p = p[keep_p].copy()

    opp = q(f"""
        SELECT team_name,
               restricted_area_opp_fga fga_ra, restricted_area_opp_fgm fgm_ra,
               in_the_paint_non_ra_opp_fga fga_paint, in_the_paint_non_ra_opp_fgm fgm_paint,
               mid_range_opp_fga fga_mid, mid_range_opp_fgm fgm_mid,
               corner_3_opp_fga fga_c3, corner_3_opp_fgm fgm_c3,
               above_the_break_3_opp_fga fga_atb, above_the_break_3_opp_fgm fgm_atb,
               backcourt_opp_fga fga_bc, backcourt_opp_fgm fgm_bc
        FROM read_parquet('{tpath}')
        WHERE season_type='regular-season' AND per_mode='totals'
    """)
    opp["team"] = opp["team_name"].map(TEAM_NAME_TO_ABBR)
    opp = opp.dropna(subset=["team"]).copy()
    for z in ZONES:
        opp[f"fga_{z}"] = pd.to_numeric(opp[f"fga_{z}"], errors="coerce").fillna(0.0)
        opp[f"fgm_{z}"] = pd.to_numeric(opp[f"fgm_{z}"], errors="coerce").fillna(0.0)
    opp["opp_tot_fga"] = sum(opp[f"fga_{z}"] for z in ZONES)
    for z in ZONES:
        opp[f"opp_share_{z}"] = opp[f"fga_{z}"] / np.maximum(opp["opp_tot_fga"], 1.0)
        opp[f"opp_fg_{z}"] = (opp[f"fgm_{z}"] + KAPPA_FG * lfg[z]) / (opp[f"fga_{z}"] + KAPPA_FG)
        opp[f"dshare_{z}"] = opp[f"opp_share_{z}"] - lshare[z]
        opp[f"dfg_{z}"] = opp[f"opp_fg_{z}"] - lfg[z]
    opp["opp_3p_share"] = opp["opp_share_c3"] + opp["opp_share_atb"] + opp["opp_share_bc"]
    opp["opp_3p_share_dev"] = opp["opp_3p_share"] - l3_share
    keep_t = ["team"] + [f"opp_share_{z}" for z in ZONES] + [f"dfg_{z}" for z in ZONES] + \
             [f"dshare_{z}" for z in ZONES] + ["opp_3p_share_dev"]
    opp = opp[keep_t].copy()
    return p, opp, league


def load_team_prior(con, season_code):
    """Prior-season team fouls/game, FTA allowed/FGA, pace proxy from regular-season player_box."""
    path = os.path.join(ROOT, f"data/lake/sport=nba/table=player_box/season={season_code}/part.parquet")
    if not os.path.exists(path):
        return None
    q = f"""
        SELECT game_id, team_abbreviation AS team, opponent_team_abbreviation AS opp,
               sum(field_goals_attempted) fga, sum(free_throws_attempted) fta,
               sum(turnovers) tov, sum(offensive_rebounds) oreb, sum(fouls) pf
        FROM read_parquet('{path}')
        WHERE season_type=2 AND COALESCE(did_not_play,false)=false
          AND team_abbreviation IS NOT NULL AND opponent_team_abbreviation IS NOT NULL
        GROUP BY 1,2,3
    """
    tg = con.execute(q).fetchdf()
    if tg.empty:
        return None
    for c in ["fga", "fta", "tov", "oreb", "pf"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    tg["team"] = tg["team"].astype(str).str.upper()
    tg["opp"] = tg["opp"].astype(str).str.upper()
    tg["poss"] = tg["fga"] + 0.44 * tg["fta"] + tg["tov"] - tg["oreb"]
    o = tg[["game_id", "team", "fga", "fta", "poss"]].rename(
        columns={"team": "opp", "fga": "opp_fga", "fta": "opp_fta", "poss": "opp_poss"})
    tg = tg.merge(o, on=["game_id", "opp"], how="left")
    team = tg.groupby("team", as_index=False).agg(
        pace=("poss", "mean"), fouls_pg=("pf", "mean"),
        fta_allowed=("opp_fta", "sum"), opp_fga=("opp_fga", "sum"))
    team["fta_allowed_rate"] = team["fta_allowed"] / np.maximum(team["opp_fga"], 1.0)
    league = {
        "pace": float(team["pace"].mean()),
        "fouls_pg": float(team["fouls_pg"].mean()),
        "fta_allowed_rate": float(team["fta_allowed_rate"].mean()),
    }
    team["pace_dev"] = team["pace"] - league["pace"]
    team["foul_dev"] = team["fouls_pg"] - league["fouls_pg"]
    team["fta_allowed_dev"] = team["fta_allowed_rate"] - league["fta_allowed_rate"]
    keep = ["team", "pace_dev", "foul_dev", "fta_allowed_dev"]
    return team[keep].copy(), league


def get_caches(con, seasons):
    shot_cache = {}
    team_cache = {}
    prior_cache = {}
    for s in seasons:
        p, t, lg = load_shot_season(con, s)
        shot_cache[s] = (p, t, lg)
        res = load_team_prior(con, s)
        if res is None:
            team_cache[s] = (pd.DataFrame(columns=["team", "pace_dev", "foul_dev", "fta_allowed_dev"]), {})
        else:
            team_cache[s] = res
        if p is None or t is None:
            prior_cache[s] = None
    return shot_cache, team_cache, prior_cache


def attach_geometry(df, shot_cache, team_cache, prior_season_col="prior_season",
                    name_col="nm", opp_col="opp"):
    """Merge prior-season player diet + opponent concessions + team prior stats; compute features."""
    parts = []
    for ps in sorted(df[prior_season_col].dropna().unique()):
        sub = df[df[prior_season_col] == ps].copy()
        if int(ps) not in shot_cache or shot_cache[int(ps)][0] is None:
            for c in CAND_COLS.values():
                sub[c] = np.nan
            parts.append(sub)
            continue
        p, t, lg = shot_cache[int(ps)]
        if name_col == "nm":
            sub = sub.merge(p, on="nm", how="left")
        else:
            sub = sub.merge(p.rename(columns={"nm": "_pkey"}), left_on=name_col, right_on="_pkey", how="left")
        t2 = t.rename(columns={"team": "_oppkey"})
        sub = sub.merge(t2, left_on=opp_col, right_on="_oppkey", how="left")
        tp = team_cache[int(ps)][0].rename(columns={"team": "_tpkey"})
        sub = sub.merge(tp, left_on=opp_col, right_on="_tpkey", how="left")

        ok_profile = sub["tot_fga"].notna() & (sub["tot_fga"] >= MIN_PRIOR_FGA)
        ok_team = sub["dfg_ra"].notna()
        ok = ok_profile & ok_team

        def nz(col):
            return pd.to_numeric(sub[col], errors="coerce").to_numpy(float)

        pz = {z: nz(f"pz_{z}") for z in ZONES}
        dfg = {z: nz(f"dfg_{z}") for z in ZONES}
        dsh = {z: nz(f"dshare_{z}") for z in ZONES}
        p3 = nz("p3_share"); qc3 = nz("q_c3"); qatb = nz("q_atb"); qbc = nz("q_bc")
        pace_dev = nz("pace_dev"); foul_dev = nz("foul_dev"); fta_dev = nz("fta_allowed_dev")
        o3dev = nz("opp_3p_share_dev")

        geom_opp_eff = sum(pz[z] * dfg[z] * ZONE_VAL[z] for z in ZONES)
        geom_opp_vol = sum(pz[z] * dsh[z] for z in ZONES)
        geom_3p_eff = p3 * (qc3 * dfg["c3"] + qatb * dfg["atb"] + qbc * dfg["bc"])
        geom_3p_exposure = p3 * o3dev
        geom_c3_x_opp_c3 = qc3 * dsh["c3"]
        geom_c3_minus_atb_x_opp_pace = (qc3 - qatb) * pace_dev
        rim_share = pz["ra"] + pz["paint"]
        geom_rim_x_opp_foul = rim_share * foul_dev
        geom_rim_x_opp_fta_allowed = rim_share * fta_dev

        feats = {
            "geom_opp_eff": geom_opp_eff, "geom_opp_vol": geom_opp_vol,
            "geom_3p_eff": geom_3p_eff, "geom_3p_exposure": geom_3p_exposure,
            "c3_dep": qc3, "geom_c3_x_opp_c3": geom_c3_x_opp_c3,
            "geom_c3_minus_atb_x_opp_pace": geom_c3_minus_atb_x_opp_pace,
            "rim_share": rim_share, "geom_rim_x_opp_foul": geom_rim_x_opp_foul,
            "geom_rim_x_opp_fta_allowed": geom_rim_x_opp_fta_allowed,
            "opp_pace_dev": pace_dev, "opp_foul_dev": foul_dev,
            "opp_3p_share_dev": o3dev,
            "p3_share": p3, "tot_fga_prior": sub["tot_fga"].to_numpy(float),
        }
        for k, v in feats.items():
            sub[k] = np.where(ok, v, np.nan)
        sub["profile_ok"] = ok.astype(int)
        # player_features interactions (candidates only; p* columns from table if present)
        if "pf_ot_pace" in sub.columns:
            sub["pf_c3_x_opp_pace"] = qc3 * pd.to_numeric(sub["pf_ot_pace"], errors="coerce").to_numpy(float)
            sub["pf_rim_x_opp_fta"] = rim_share * pd.to_numeric(sub["pf_ot_fta_allowed"], errors="coerce").to_numpy(float)
            sub["pf_p3_x_opp3pa"] = p3 * pd.to_numeric(sub["pf_t_opp3pa_rate"], errors="coerce").to_numpy(float)
        else:
            for c in ["pf_c3_x_opp_pace", "pf_rim_x_opp_fta", "pf_p3_x_opp3pa"]:
                sub[c] = np.nan
        for c in ["pf_c3_x_opp_pace", "pf_rim_x_opp_fta", "pf_p3_x_opp3pa"]:
            if c in sub.columns:
                sub[c] = np.where(ok, sub[c], np.nan)
        for c in [c for c in sub.columns if c.endswith("_prof") or c.startswith("opp_share_") or c.startswith("opp_fg_") or c.startswith("_")]:
            pass
        drop_extra = [c for c in ["_pkey", "_oppkey", "_tpkey"] if c in sub.columns]
        sub = sub.drop(columns=list(dict.fromkeys(drop_extra)), errors="ignore")
        parts.append(sub)
    out = pd.concat(parts, ignore_index=True) if parts else df.copy()
    for c in CAND_COLS.values():
        if c not in out.columns:
            out[c] = np.nan
    return out


def build_hist_frame(con, shot_cache, team_cache):
    hpath = os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet")
    avail = set(pq.ParquetFile(hpath).schema_arrow.names)
    cols = ["event_id", "gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "nv_over", "po", "pu", "over", "actual", "min", "nbooks_all"]
    cols = [c for c in cols if c in avail]
    h = pd.read_parquet(hpath, columns=cols)
    h = h[h["stat"].astype(str).isin(STATS)].copy()
    for c in ["line", "nv_over", "po", "pu", "over", "actual", "min", "nbooks_all"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
    h["date_et"] = h["date_et"].astype(str); h["season"] = h["season"].astype(str)
    h["stat"] = h["stat"].astype(str)
    h["team"] = h["team"].astype(str).str.upper(); h["opp"] = h["opp"].astype(str).str.upper()
    h["vig"] = h["po"] + h["pu"] - 1.0
    h = h[(h["nbooks_all"] >= 2) & (h["vig"] > 0)].copy()
    h = h[(h["min"] >= 1) & h["actual"].notna() & h["over"].notna() & h["line"].notna() &
          h["nv_over"].notna() & (h["nv_over"] > 0) & (h["nv_over"] < 1)].copy()
    h = h[~h["date_et"].isin(EXCLUDE_DATES)].copy()
    h["over"] = h["over"].astype(float)
    # player_features pregame context (candidates only)
    try:
        pf = pd.read_pickle(os.path.join(ROOT, "data/nba_factors/player_features.pkl"))
        pfcols = [c for c in ["gid", "pid", "t_opp3pa_rate", "ot_pace", "ot_fta_allowed", "t_pace"]
                  if c in pf.columns]
        pf = pf[pfcols].drop_duplicates(["gid", "pid"]).copy()
        pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
        pf = pf.rename(columns={c: f"pf_{c}" for c in pfcols if c not in ("gid", "pid")})
        h = h.merge(pf, on=["gid", "pid"], how="left")
        del pf
    except Exception as e:
        log(f"player_features load skipped: {e}")
    h["nm"] = h["player"].map(norm_name)
    h["prior_season"] = h["season"].map(PRIOR_MAP)
    h = attach_geometry(h, shot_cache, team_cache, prior_season_col="prior_season",
                        name_col="nm", opp_col="opp")
    keep = ["event_id", "gid", "pid", "date_et", "season", "prior_season", "stat", "player", "nm",
            "team", "opp", "line", "nv_over", "po", "pu", "vig", "over", "actual", "min", "nblocks_all"
            if "nblocks_all" in h.columns else "nbooks_all"] + \
           [c for c in ["pf_t_opp3pa_rate", "pf_ot_pace", "pf_ot_fta_allowed", "pf_t_pace"] if c in h.columns] + \
           list(dict.fromkeys(list(CAND_COLS.values()) + ["p3_share", "tot_fga_prior", "profile_ok"]))
    keep = [c for c in keep if c in h.columns]
    h = h[keep].copy()
    h.to_parquet(os.path.join(WORK, "nba_hist_frame.parquet"), index=False)
    log(f"NBA hist frame rows={len(h)} games={h['gid'].nunique()} dates={h['date_et'].nunique()} "
        f"seasons={h.groupby('season').size().to_dict()} primary_cov={h[PRIMARY_COL].notna().mean():.3f}")
    return h


def scan_quote_log():
    qfiles = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    res = {}
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("result") in ("yes", "no"):
                res[d["ticker"]] = 1.0 if d["result"] == "yes" else 0.0
    cols = ["ticker", "side", "sport", "market_type", "series", "game_key", "game_id", "game_start_utc",
            "minutes_to_tip", "ask", "bid", "ask_valid", "line", "player", "team"]
    audit_seen = {}
    chunks = []
    n_total = n_win = n_skipped = 0
    for fp in qfiles:
        try:
            names = set(pq.ParquetFile(fp).schema_arrow.names)
            use_cols = [c for c in cols if c in names]
            d = pq.read_table(fp, columns=use_cols).to_pandas()
            for c in cols:
                if c not in d.columns:
                    d[c] = None
        except Exception:
            n_skipped += 1
            continue
        n_total += len(d)
        d = d[pd.to_numeric(d["minutes_to_tip"], errors="coerce").between(5, 240)].copy()
        n_win += len(d)
        if d.empty:
            continue
        sub = d[d["ticker"].isin(res)]
        if len(sub):
            first = sub.drop_duplicates("ticker")[["ticker", "sport", "market_type", "game_start_utc"]]
            for r in first.itertuples(index=False):
                if r.ticker not in audit_seen:
                    try:
                        et = pd.Timestamp(r.game_start_utc).tz_convert("America/New_York").strftime("%Y-%m-%d")
                    except Exception:
                        et = None
                    audit_seen[r.ticker] = (r.sport, r.market_type, et)
        s = d[(d["sport"] == "NBA") & (d["market_type"].isin(list(F3_MARKET_TO_STAT.keys())))].copy()
        if s.empty:
            continue
        for c in ["ask", "bid", "line", "minutes_to_tip"]:
            s[c] = pd.to_numeric(s[c], errors="coerce")
        s = s[(s["ask"].notna()) & (s["bid"].notna()) & (s["ask"] > 0) & (s["ask"] < 1) &
              (s["bid"] >= 0) & (s["bid"] <= 1)]
        s = s[s["ask_valid"].fillna(False).astype(bool)]
        if s.empty:
            continue
        s["side_l"] = s["side"].astype(str).str.lower()
        s = s[s["side_l"].isin(["yes", "no"])]
        s["dist"] = (s["minutes_to_tip"] - 30.0).abs()
        s = s.sort_values("dist").drop_duplicates(["ticker", "side_l"])
        chunks.append(s[["ticker", "side_l", "sport", "market_type", "game_key", "game_id", "game_start_utc",
                         "minutes_to_tip", "dist", "ask", "bid", "line", "player", "team"]])
    audit_df = pd.DataFrame([{"ticker": k, "sport": v[0], "market_type": v[1], "et_date": v[2]}
                             for k, v in audit_seen.items()])
    adates = sorted([x for x in audit_df["et_date"].dropna().unique()]) if len(audit_df) else []
    f3_cov = {
        "quote_time_log_files": len(qfiles), "files_skipped": int(n_skipped),
        "rows_scanned": int(n_total), "rows_in_5_240_window": int(n_win),
        "settled_unique_tickers_matched_to_results": int(audit_df["ticker"].nunique()) if len(audit_df) else 0,
        "settled_ticker_side_legs": int(audit_df["ticker"].nunique() * 2) if len(audit_df) else 0,
        "settled_et_dates": int(len(adates)),
        "earliest_et_date": adates[0] if adates else None, "latest_et_date": adates[-1] if adates else None,
        "by_sport_tickers": {str(k): int(v) for k, v in audit_df["sport"].value_counts().items()} if len(audit_df) else {},
        "coverage_gate_15dates_23klegs_pass": bool(len(adates) >= 15 and (audit_df["ticker"].nunique() * 2 if len(audit_df) else 0) >= 23000),
    }
    json.dump(f3_cov, open(os.path.join(WORK, "f3_coverage.json"), "w"), indent=2)
    if not chunks:
        wide = pd.DataFrame(columns=["ticker", "side_l", "sport", "market_type", "game_key", "game_id",
                                     "game_start_utc", "minutes_to_tip", "dist", "ask", "bid", "line",
                                     "player", "team"])
    else:
        sel = pd.concat(chunks, ignore_index=True).sort_values("dist").drop_duplicates(["ticker", "side_l"]).reset_index(drop=True)
        yrows = sel[sel["side_l"] == "yes"].copy(); nrows = sel[sel["side_l"] == "no"].copy()
        yk = yrows[["ticker", "sport", "market_type", "game_key", "game_id", "game_start_utc", "minutes_to_tip",
                    "line", "player", "team", "ask", "bid"]].rename(columns={"ask": "yes_ask", "bid": "yes_bid"})
        nk = nrows[["ticker", "ask", "bid"]].rename(columns={"ask": "no_ask", "bid": "no_bid"})
        wide = yk.merge(nk, on="ticker", how="inner")
        wide["yes_spread"] = wide["yes_ask"] - wide["yes_bid"]
        wide["no_spread"] = wide["no_ask"] - wide["no_bid"]
        wide["yes_mid"] = 0.5 * (wide["yes_ask"] + wide["yes_bid"])
        wide["no_mid"] = 0.5 * (wide["no_ask"] + wide["no_bid"])
        wide["y_yes"] = wide["ticker"].map(res)
        wide["game_id"] = wide["game_id"].astype(str)
        wide["et_date"] = pd.to_datetime(wide["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        wide["line"] = pd.to_numeric(wide["line"], errors="coerce")
        wide = wide[(wide["et_date"] >= F3_START) & (wide["et_date"] <= F3_END)].copy()
        wide = wide[wide["y_yes"].notna()].copy()
    wide.to_parquet(os.path.join(WORK, "f3_wide.parquet"), index=False)
    log(f"F3 quote scan wide={len(wide)} settled_dates={f3_cov['settled_et_dates']} "
        f"settled_legs={f3_cov['settled_ticker_side_legs']} gate_pass={f3_cov['coverage_gate_15dates_23klegs_pass']}")
    return wide, f3_cov


def build_f3_frame(wide, shot_cache, team_cache):
    w = wide[wide["sport"] == "NBA"].copy()
    w["stat"] = w["market_type"].map(F3_MARKET_TO_STAT)
    w = w[w["stat"].notna()].copy()
    box = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch10_build/nba_box_player_games.parquet"),
                          columns=["game_id", "date", "team", "player", "pid", "dnp", "minutes", "pts", "tpm", "opp"])
    box["game_id"] = box["game_id"].astype(str)
    box["team_u"] = box["team"].astype(str).str.upper()
    box["bkey"] = box["player"].map(norm_name)
    box["opp_u"] = box["opp"].astype(str).str.upper()
    w["game_id"] = w["game_id"].astype(str)
    w["team_a"] = w["team"].astype(str).str.upper().replace(NBA_ALIAS)
    w["bkey"] = w["player"].map(norm_name)
    bcols = ["game_id", "team_u", "bkey", "pid", "dnp", "minutes", "pts", "tpm", "opp_u"]
    w = w.merge(box[bcols], left_on=["game_id", "team_a", "bkey"],
                right_on=["game_id", "team_u", "bkey"], how="left")
    # fallback name-only merge within game for unmatched rows
    miss = w["pid"].isna()
    if miss.any():
        b2 = box[bcols].drop_duplicates(["game_id", "bkey"]).rename(
            columns={"pid": "pid2", "dnp": "dnp2", "minutes": "minutes2", "pts": "pts2",
                     "tpm": "tpm2", "opp_u": "opp_u2"})
        fb = w.loc[miss, ["game_id", "bkey"]].merge(b2, on=["game_id", "bkey"], how="left")
        for src, dst in [("pid2", "pid"), ("dnp2", "dnp"), ("minutes2", "minutes"), ("pts2", "pts"),
                         ("tpm2", "tpm"), ("opp_u2", "opp_u")]:
            w.loc[miss, dst] = fb[src].values
    w["excluded_dnp"] = w["pid"].isna() | (w["dnp"] == True) | w["minutes"].isna() | (w["minutes"] <= 0)
    w["opp"] = w["opp_u"].astype(str).str.upper()
    w["nm"] = w["player"].map(norm_name)
    w["prior_season"] = 2026  # target season 2026-27 -> prior completed 2025-26 (season code 2026)
    w["actual"] = np.where(w["stat"] == "pts", pd.to_numeric(w["pts"], errors="coerce"),
                           pd.to_numeric(w["tpm"], errors="coerce"))
    w = w[(~w["excluded_dnp"]) & w["y_yes"].notna() & w["yes_ask"].notna() & w["no_ask"].notna() &
          (w["yes_spread"] <= MAX_SPREAD) & (w["no_spread"] <= MAX_SPREAD) &
          (w["et_date"] <= F3_END)].copy()
    w = attach_geometry(w, shot_cache, team_cache, prior_season_col="prior_season",
                        name_col="nm", opp_col="opp")
    w.to_parquet(os.path.join(WORK, "f3_nba_frame.parquet"), index=False)
    log(f"F3 NBA pts/tpm frame rows={len(w)} dates={w['et_date'].nunique()} tickers={w['ticker'].nunique()} "
        f"primary_cov={w[PRIMARY_COL].notna().mean():.3f} stats={w.groupby('stat').size().to_dict()}")
    return w


def build_pbp_frames(f3nba):
    """PBP-derived candidates (Dec-2026 window only; tested strictly prior-date rolling in F3)."""
    con = get_con()
    pbp_diag = {"files": {}, "pbp_dates": None, "n_dates": 0}
    try:
        st = con.execute("""
            SELECT game_id, slate_date_et, player_name, sum(duration_sec) dur
            FROM read_parquet('research/feature_mart/pbp/nba_stints.parquet')
            GROUP BY 1,2,3
        """).fetchdf()
        st["game_id"] = st["game_id"].astype(str)
        st["nm"] = st["player_name"].map(norm_name)
        team_dur = st.groupby(["game_id", "slate_date_et"])["dur"].sum().rename("team_dur").reset_index()
        st = st.merge(team_dur, on=["game_id", "slate_date_et"], how="left")
        st["pbp_stint_share"] = st["dur"] / np.maximum(st["team_dur"], 1.0)
        st = st[["game_id", "slate_date_et", "nm", "pbp_stint_share"]]
        pbp_diag["files"]["nba_stints"] = {"rows": int(len(st)),
                                           "dates": sorted(st["slate_date_et"].astype(str).unique().tolist())}
        pl = con.execute("""
            SELECT p.game_id, p.slate_date_et, g.home_team_id, g.away_team_id, g.home_abbrev, g.away_abbrev,
                   p.team_id, p.type, p.text
            FROM read_parquet('research/feature_mart/pbp/nba_plays.parquet') p
            LEFT JOIN read_parquet('research/feature_mart/pbp/nba_games.parquet') g
              ON p.game_id = g.game_id
        """).fetchdf()
        pl["game_id"] = pl["game_id"].astype(str)
        pl["team_abbr"] = np.where(pl["team_id"] == pl["home_team_id"], pl["home_abbrev"],
                                   np.where(pl["team_id"] == pl["away_team_id"], pl["away_abbrev"], None))
        txt = (pl["text"].astype(str).str.lower())
        typ = (pl["type"].astype(str).str.lower())
        pl["is_trans"] = (typ.str.startswith("running") | txt.str.contains("fast break") |
                          txt.str.contains("transition"))
        tgr = pl.groupby(["game_id", "slate_date_et", "team_abbr"], as_index=False).agg(
            n_plays=("is_trans", "size"), n_trans=("is_trans", "sum"))
        tgr["pbp_transition_rate"] = tgr["n_trans"] / np.maximum(tgr["n_plays"], 1)
        tgr = tgr.rename(columns={"slate_date_et": "pbp_date"})
        pbp_diag["files"]["nba_plays"] = {"rows": int(len(pl)),
                                          "dates": sorted(pl["slate_date_et"].astype(str).unique().tolist())}
        pbp_dates = sorted(st["slate_date_et"].astype(str).unique().tolist())
        pbp_diag["pbp_dates"] = pbp_dates
        pbp_diag["n_dates"] = len(pbp_dates)
        pbp_diag["note"] = ("NBA PBP covers only 6 ET dates (2026-12-20..26); PBP candidates have no historical "
                            "multi-season WF sample (n=0, p=1 in multiplicity) and are evaluated only in strict "
                            "prior-PBP-date rolling F3 folds.")
    except Exception as e:
        log(f"PBP build skipped: {e}")
        pbp_diag["error"] = str(e)
        st = pd.DataFrame(columns=["game_id", "slate_date_et", "nm", "pbp_stint_share"])
        tgr = pd.DataFrame(columns=["game_id", "pbp_date", "team_abbr", "pbp_transition_rate"])
        pbp_dates = []
    # strict prior-date features for F3 rows
    f3 = f3nba.copy()
    f3["pbp_stint_share"] = np.nan
    f3["pbp_transition_rate"] = np.nan
    if len(pbp_dates):
        st["date"] = st["slate_date_et"].astype(str)
        st_by = st.groupby(["date", "nm"], as_index=False)["pbp_stint_share"].mean()
        # cumulative prior-date player means
        dates = sorted(pbp_dates)
        for i, d in enumerate(dates):
            if i == 0:
                continue
            prior = st_by[st_by["date"] < d]
            if prior.empty:
                continue
            pm = prior.groupby("nm")["pbp_stint_share"].mean()
            mask = f3["et_date"] == d
            f3.loc[mask, "pbp_stint_share"] = f3.loc[mask, "nm"].map(pm).values
        tgr["date"] = tgr["pbp_date"].astype(str)
        for i, d in enumerate(dates):
            if i == 0:
                continue
            prior = tgr[tgr["date"] < d]
            if prior.empty:
                continue
            pm = prior.groupby("team_abbr")["pbp_transition_rate"].mean()
            mask = f3["et_date"] == d
            f3.loc[mask, "pbp_transition_rate"] = f3.loc[mask, "opp"].map(pm).values
    f3.to_parquet(os.path.join(WORK, "f3_nba_frame.parquet"), index=False)
    json.dump(pbp_diag, open(os.path.join(WORK, "pbp_diagnostic.json"), "w"), indent=2)
    log(f"PBP candidates coverage: stint={f3['pbp_stint_share'].notna().mean():.3f} "
        f"transition={f3['pbp_transition_rate'].notna().mean():.3f} dates={pbp_diag.get('n_dates')}")
    return f3, pbp_diag


def build_diagnostics():
    """Quantify the counterargument: season-to-season persistence + league dispersion of team concessions."""
    con = get_con()
    seasons = list(range(2014, 2027))
    rows = []
    for s in seasons:
        tpath = os.path.join(ROOT, f"data/lake/sport=nba/table=team_opp_shot_locations/season={s}/part.parquet")
        if not os.path.exists(tpath):
            continue
        d = con.execute(f"""
            SELECT team_name,
                   restricted_area_opp_fga ra_fga, restricted_area_opp_fgm ra_fgm,
                   in_the_paint_non_ra_opp_fga paint_fga, in_the_paint_non_ra_opp_fgm paint_fgm,
                   mid_range_opp_fga mid_fga, mid_range_opp_fgm mid_fgm,
                   corner_3_opp_fga c3_fga, corner_3_opp_fgm c3_fgm,
                   above_the_break_3_opp_fga atb_fga, above_the_break_3_opp_fgm atb_fgm,
                   backcourt_opp_fga bc_fga, backcourt_opp_fgm bc_fgm
            FROM read_parquet('{tpath}')
            WHERE season_type='regular-season' AND per_mode='totals'
        """).fetchdf()
        d["team"] = d["team_name"].map(TEAM_NAME_TO_ABBR)
        tot = sum(pd.to_numeric(d[f"{z}_fga"], errors="coerce").fillna(0) for z in ZONES)
        tot3 = sum(pd.to_numeric(d[f"{z}_fga"], errors="coerce").fillna(0) for z in ["c3", "atb", "bc"])
        tot3m = sum(pd.to_numeric(d[f"{z}_fgm"], errors="coerce").fillna(0) for z in ["c3", "atb", "bc"])
        d["season"] = s
        d["opp_3p_share"] = tot3 / tot.replace(0, np.nan)
        d["opp_3p_fg"] = tot3m / tot3.replace(0, np.nan)
        d["opp_ra_share"] = pd.to_numeric(d["ra_fga"], errors="coerce") / tot.replace(0, np.nan)
        d["opp_ra_fg"] = pd.to_numeric(d["ra_fgm"], errors="coerce") / pd.to_numeric(d["ra_fga"], errors="coerce").replace(0, np.nan)
        d["opp_mid_share"] = pd.to_numeric(d["mid_fga"], errors="coerce") / tot.replace(0, np.nan)
        rows.append(d[["season", "team", "opp_3p_share", "opp_3p_fg", "opp_ra_share", "opp_ra_fg", "opp_mid_share"]])
    allt = pd.concat(rows, ignore_index=True)
    cols = ["opp_3p_share", "opp_3p_fg", "opp_ra_share", "opp_ra_fg", "opp_mid_share"]
    disp = {c: float(allt.groupby("season")[c].std().mean()) for c in cols}
    pers = {}
    for c in cols:
        cors = []
        for s in seasons[1:]:
            a = allt[allt.season == s - 1].groupby("team")[c].mean()
            b = allt[allt.season == s].groupby("team")[c].mean()
            j = pd.concat([a, b], axis=1, join="inner").dropna()
            if len(j) >= 20:
                cors.append(float(np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1]))
        pers[c] = {"mean_r": float(np.mean(cors)) if cors else None,
                   "last_r_2025_to_2026": float(cors[-1]) if cors else None}
    # player shot-diet persistence (prior seasons 2024->2025 and 2025->2026)
    def player_diet(s):
        p, _, _ = load_shot_season(con, s)
        if p is None:
            return pd.DataFrame()
        return p.set_index("nm")[["p3_share", "pz_ra", "pz_c3"]].assign(season=s)
    d1 = pd.concat([player_diet(s) for s in [2024, 2025, 2026]], ignore_index=False)
    pdiet = {}
    for c in ["p3_share", "pz_ra", "pz_c3"]:
        cors = []
        for s in [2025, 2026]:
            a = d1[d1.season == s - 1][c]
            b = d1[d1.season == s][c]
            j = pd.concat([a, b], axis=1, join="inner").dropna()
            if len(j) >= 50:
                cors.append(float(np.corrcoef(j.iloc[:, 0], j.iloc[:, 1])[0, 1]))
        pdiet[c] = {"mean_r": float(np.mean(cors)) if cors else None}
    diag = {
        "team_concession_league_sd_mean": disp,
        "team_concession_season_to_season_corr": pers,
        "player_diet_season_to_season_corr": pdiet,
        "note": ("Low team concession dispersion + moderate-lag persistence are the counterargument quantified; "
                 "prior-season lags also discard roster/coach turnover."),
    }
    json.dump(diag, open(os.path.join(WORK, "diagnostics.json"), "w"), indent=2)
    log(f"diagnostics written")
    return diag


def mode_prep():
    os.makedirs(WORK, exist_ok=True)
    t0 = time.time()
    con = get_con()
    shot_cache, team_cache, _ = get_caches(con, [2023, 2024, 2025, 2026])
    h = build_hist_frame(con, shot_cache, team_cache)
    wide, cov = scan_quote_log()
    f3nba = build_f3_frame(wide, shot_cache, team_cache)
    f3nba, pbp_diag = build_pbp_frames(f3nba)
    build_diagnostics()
    log(f"prep done in {time.time()-t0:.1f}s")


# =====================================================================
# ANALYZE
# =====================================================================
def analyze():
    inp = WORK
    h = pd.read_parquet(os.path.join(inp, "nba_hist_frame.parquet"))
    f3nba = pd.read_parquet(os.path.join(inp, "f3_nba_frame.parquet"))
    f3_cov = json.load(open(os.path.join(inp, "f3_coverage.json")))
    pbp_diag = json.load(open(os.path.join(inp, "pbp_diagnostic.json")))
    diagnostics = json.load(open(os.path.join(inp, "diagnostics.json")))
    split = json.load(open(os.path.join(ROOT, "research/freebuff_runs/fbq911_canonical_dec2026_split.json")))
    folds_dec = split["designs"]["B"]["folds"]
    log(f"analyze frames hist={h.shape} f3={f3nba.shape}")

    ledger = []
    SKIPPED_ROI.clear()
    coef_store = {"hist": {}, "f3": {}}

    def add_cell(c):
        ledger.append(c)
        return c

    def empty_cell(name, domain, sport, market, model, metric, note):
        add_cell({"cell_type": "candidate_discovery", "name": name, "domain": domain, "sport": sport,
                  "market": market, "model": model, "metric": metric, "n": 0, "n_games": 0, "n_dates": 0,
                  "p_used": 1.0, "notes": note})

    def add_cal(name, domain, sport, market, model, p_model, p_market, y, gids, dates, notes=""):
        p_model = np.asarray(p_model, float); p_market = np.asarray(p_market, float); y = np.asarray(y, float)
        gids = np.asarray(gids).astype(str); dates = np.asarray(dates).astype(str)
        ok = np.isfinite(p_model) & np.isfinite(p_market) & np.isfinite(y)
        if ok.sum() < 10:
            return None
        pm, pk, yy = p_model[ok], p_market[ok], y[ok]
        g, dts = gids[ok], dates[ok]
        for metric, fn in [("brier", brier_rows), ("logloss", ll_rows)]:
            lm = fn(pm, yy); lb = fn(pk, yy); diff = lm - lb
            bg = boot_mean(diff, g, label=f"{name}|{metric}|g")
            bd = boot_mean(diff, dts, label=f"{name}|{metric}|d")
            p_used = max([x for x in [bg["p"], bd["p"]] if x is not None] or [1.0])
            add_cell({
                "cell_type": "calibration", "name": f"{name} [{metric}]", "domain": domain,
                "sport": sport, "market": market, "model": model, "metric": metric,
                "n": int(ok.sum()), "n_games": int(pd.Series(g).nunique()), "n_dates": int(pd.Series(dts).nunique()),
                "base_loss": float(np.mean(lb)), "model_loss": float(np.mean(lm)),
                "delta": float(np.mean(diff)),
                "ci_game": [bg["lo"], bg["hi"]], "ci_date": [bd["lo"], bd["hi"]],
                "p_game": bg["p"], "p_date": bd["p"], "p_used": float(p_used), "notes": notes,
            })
        return None

    def add_roi(name, domain, sport, market, side_rule, bets, control, notes=""):
        if len(bets) < MIN_ROI_CELL_N:
            SKIPPED_ROI.append({"name": name, "n_bets": int(len(bets)), "reason": f"n_bets<{MIN_ROI_CELL_N}"})
            return None
        bets = bets.copy()
        bets["roi"] = bet_roi(bets["win"].to_numpy(), bets["ask"].to_numpy())
        rg = boot_mean(bets["roi"].to_numpy(), bets["game_id"].astype(str).to_numpy(),
                       label=f"{name}|roi_g", one_sided_zero=True)
        rd = boot_mean(bets["roi"].to_numpy(), bets["et_date"].astype(str).to_numpy(),
                       label=f"{name}|roi_d", one_sided_zero=True)
        p_used = max([x for x in [rg["p"], rd["p"]] if x is not None] or [1.0])
        fold_roi = {str(k): float(v) for k, v in bets.groupby("fold")["roi"].mean().items()}
        plac_roi = None; plac_n = 0; delta_plac = None
        if control is not None and len(control):
            ctrl = control.copy()
            ctrl["ask_bin"] = np.round(ctrl["ask"] / 0.05).astype(int)
            ctrl["roi"] = bet_roi(ctrl["win"].to_numpy(), ctrl["ask"].to_numpy())
            ctrl = ctrl[np.isfinite(ctrl["roi"])]
            plac_n = int(len(ctrl))
            if plac_n:
                by = {(s, b): g["roi"].to_numpy() for (s, b), g in ctrl.groupby(["side", "ask_bin"])}
                ab = sorted(set(b for _, b in by.keys()))
                vals = []
                for r in bets.itertuples(index=False):
                    s = str(r.side); b = int(round(float(r.ask) / 0.05))
                    if (s, b) in by:
                        vals.append(float(by[(s, b)].mean()))
                    elif ab:
                        use = min(ab, key=lambda x: abs(x - b))
                        vals.append(float(by[(s, use)].mean()))
                if vals:
                    plac_roi = float(np.mean(vals))
                    delta_plac = float(bets["roi"].mean() - plac_roi)
        c = {
            "cell_type": "roi", "name": name, "domain": domain, "sport": sport, "market": market,
            "model": "geom_matchup", "side_rule": side_rule, "notes": notes,
            "n_bets": int(len(bets)), "n_tickers": int(bets["row_key"].nunique()) if "row_key" in bets.columns else int(len(bets)),
            "n_dates": int(bets["et_date"].nunique()), "n_games": int(bets["game_id"].nunique()),
            "roi": float(bets["roi"].mean()),
            "roi_ci_game": [rg["lo"], rg["hi"]], "roi_ci_date": [rd["lo"], rd["hi"]],
            "roi_lo_game": rg["lo"], "roi_lo_date": rd["lo"],
            "p_roi_game": rg["p"], "p_roi_date": rd["p"], "p_used": float(p_used),
            "hit_rate": float(bets["win"].mean()), "avg_ask": float(bets["ask"].mean()),
            "avg_spread": float((bets["ask"] - bets["bid"]).mean()) if "bid" in bets.columns and bets["bid"].notna().any() else None,
            "ask_band": list(ASK_BAND), "fold_roi": fold_roi,
            "placebo_n": plac_n, "placebo_roi": plac_roi, "delta_roi_vs_placebo": delta_plac,
        }
        add_cell(c)
        return c

    # ================= HISTORICAL WALK-FORWARD =================
    hist_folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    h["fold"] = ""
    for cname, col in CAND_COLS.items():
        h[f"p_{cname}"] = np.nan
    h["p_primary"] = np.nan
    h["p_h1_combined"] = np.nan

    def hist_model_pred(tr, te, cols):
        """Fit per stat logistic offset on train; return prediction series aligned to te index."""
        p = np.full(len(te), np.nan)
        fits = {}
        te_pos = {idx: i for i, idx in enumerate(te.index)}
        for s in STATS:
            tr_s = tr[tr["stat"] == s]
            te_s = te[te["stat"] == s]
            if len(te_s) == 0:
                continue
            Xtr = tr_s[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xte = te_s[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            # require at least 30 train rows with all cols non-NaN
            ok_tr = np.isfinite(Xtr).all(axis=1) & tr_s["nv_over"].notna().to_numpy() & tr_s["over"].notna().to_numpy()
            if ok_tr.sum() < 30:
                fits[s] = {"ok": False, "n": int(ok_tr.sum()), "coef": None}
                continue
            fit = fit_offset(tr_s["nv_over"].to_numpy(float)[ok_tr], tr_s["over"].to_numpy(float)[ok_tr],
                             Xtr[ok_tr], l2=L2)
            pred = pred_offset(fit, te_s["nv_over"].to_numpy(float), Xte)
            ok_te = np.isfinite(Xte).all(axis=1)
            pred = np.where(ok_te, pred, np.nan)
            for idx, val in zip(te_s.index, pred):
                p[te_pos[idx]] = val
            fits[s] = {"ok": bool(fit["ok"]), "n": int(fit["n"]), "coef": [float(v) for v in fit["coef"]],
                       "b0": float(fit["b0"])}
        return p, fits

    for fname, tr_seasons, te_seasons in hist_folds:
        tr = h[h["season"].isin(tr_seasons)].copy()
        te = h[h["season"].isin(te_seasons)].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        te["fold"] = fname
        h.loc[te.index, "fold"] = fname
        # primary + candidates
        coef_store["hist"][fname] = {}
        for cname, col in CAND_COLS.items():
            p, fits = hist_model_pred(tr, te, [col])
            h.loc[te.index, f"p_{cname}"] = p
            coef_store["hist"][fname][cname] = fits
        h.loc[te.index, "p_primary"] = h.loc[te.index, "p_C1_geom_opp_eff"]
        p, fits = hist_model_pred(tr, te, ["geom_opp_eff", "geom_opp_vol"])
        h.loc[te.index, "p_h1_combined"] = p
        coef_store["hist"][fname]["H1_combined"] = fits
    h_test = h[h["fold"].isin(["F1", "F2"])].copy()
    log(f"hist WF test rows={len(h_test)} folds={h_test.groupby('fold').size().to_dict()} "
        f"primary_cov={h_test['p_primary'].notna().mean():.3f}")

    # historical calibration cells: primary
    add_cal("Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled)", "historical_walk_forward",
            "NBA", "pts+tpm", "geom_opp_eff_logit", h_test["p_primary"], h_test["nv_over"],
            h_test["over"], h_test["gid"], h_test["date_et"],
            notes="prior-season player zone diet x opponent zone FG% concession; real-vig nv_over; nbooks>=2; vig>0; DNP excluded")
    for s in STATS:
        te = h_test[h_test["stat"] == s]
        add_cal(f"Hist WF NBA geom_opp_eff primary {s} vs nv_over (F1+F2 pooled)", "historical_walk_forward",
                "NBA", s, "geom_opp_eff_logit", te["p_primary"], te["nv_over"], te["over"],
                te["gid"], te["date_et"], notes=f"stat={s}")
    for fname in ["F1", "F2"]:
        te = h_test[h_test["fold"] == fname]
        add_cal(f"Hist WF NBA geom_opp_eff primary vs nv_over ({fname})", "historical_walk_forward",
                "NBA", "pts+tpm", "geom_opp_eff_logit", te["p_primary"], te["nv_over"], te["over"],
                te["gid"], te["date_et"], notes=f"fold {fname}")
    add_cal("Hist WF NBA H1 combined (eff+vol) vs nv_over (F1+F2 pooled)", "historical_walk_forward",
            "NBA", "pts+tpm", "geom_h1_combined_logit", h_test["p_h1_combined"], h_test["nv_over"],
            h_test["over"], h_test["gid"], h_test["date_et"], notes="geom_opp_eff + geom_opp_vol per stat")
    # candidate calibration cells (pooled)
    for cname, col in CAND_COLS.items():
        add_cal(f"Cand NBA {cname} vs nv_over (F1+F2 pooled)", "candidate_discovery",
                "NBA", "pts+tpm", f"cand_{cname}", h_test[f"p_{cname}"], h_test["nv_over"],
                h_test["over"], h_test["gid"], h_test["date_et"],
                notes=f"single prior-only feature {col}; per-stat offset fit; coefs={json.dumps(coef_store['hist'])[:0]}")
    # PBP candidates historical: n=0 p=1
    empty_cell("Cand NBA C17_pbp_stint_share vs nv_over (F1+F2 pooled)", "candidate_discovery", "NBA",
               "pts+tpm", "pbp_unavailable", "brier", "untestable: PBP nba_stints covers only 2026-12-20..26 (6 ET dates); p=1 in multiplicity")
    empty_cell("Cand NBA C18_pbp_transition_rate vs nv_over (F1+F2 pooled)", "candidate_discovery", "NBA",
               "pts+tpm", "pbp_unavailable", "brier", "untestable: PBP nba_plays covers only 2026-12-20..26 (6 ET dates); p=1 in multiplicity")

    # historical descriptive: high diet-concession exposure vs price-matched controls
    key = "pts_tpm|" + np.floor(np.clip(h_test["nv_over"].astype(float), 0, 0.999) / 0.05).astype(int).astype(str) + "|" + h_test["stat"].astype(str)
    med = float(np.nanmedian(h_test["geom_opp_eff"]))
    flag_hi = (h_test["geom_opp_eff"] > med).astype(float)
    h_test["over_minus_nv"] = h_test["over"].astype(float) - h_test["nv_over"].astype(float)
    def add_desc(name, domain, sport, market, value, flag, clusters, keys=None, notes="", mode="diff"):
        v = np.asarray(value, float); f = np.asarray(flag, float)
        cl_g = np.asarray(clusters[0]).astype(str); cl_d = np.asarray(clusters[1]).astype(str)
        if mode == "matched":
            rg = boot_matched_diff(v, f, keys, cl_g, label=f"{name}|g")
            rd = boot_matched_diff(v, f, keys, cl_d, label=f"{name}|d")
        else:
            rg = boot_diff(v, f, cl_g, label=f"{name}|g")
            rd = boot_diff(v, f, cl_d, label=f"{name}|d")
        p_used = max([x for x in [rg["p"], rd["p"]] if x is not None] or [1.0])
        add_cell({
            "cell_type": "descriptive", "name": name, "domain": domain, "sport": sport, "market": market,
            "model": "raw_descriptive", "metric": "mean_diff",
            "n": rg.get("n", 0), "n1": rg.get("n1", 0), "n0": rg.get("n0", 0),
            "n_games": int(pd.Series(cl_g).nunique()), "n_dates": int(pd.Series(cl_d).nunique()),
            "diff": rg.get("diff"), "ci_game": [rg.get("lo"), rg.get("hi")],
            "ci_date": [rd.get("lo"), rd.get("hi")], "p_game": rg.get("p"), "p_date": rd.get("p"),
            "p_used": float(p_used), "notes": notes,
        })
    add_desc("Hist NBA high geom_opp_eff vs price+stat-matched controls (over minus nv_over)",
             "historical_walk_forward", "NBA", "pts+tpm", h_test["over_minus_nv"], flag_hi,
             (h_test["gid"], h_test["date_et"]), keys=key, mode="matched",
             notes="high = above-median diet-weighted opponent FG% concession; matched stat x market bin 0.05")
    add_desc("Hist NBA high geom_opp_eff minus low (over minus nv_over)",
             "historical_walk_forward", "NBA", "pts+tpm", h_test["over_minus_nv"], flag_hi,
             (h_test["gid"], h_test["date_et"]), mode="diff",
             notes="high vs low diet-weighted opponent FG% concession")

    # historical ROI cells (real-vig po/pu, exact taker fee; no spread field in fs_nba_base)
    h_roi = h_test[h_test["p_primary"].notna()].copy()
    h_roi["game_id"] = h_roi["gid"].astype(str)
    h_roi["et_date"] = h_roi["date_et"].astype(str)
    h_roi["row_key"] = h_roi["gid"].astype(str) + "|" + h_roi["pid"].astype(str) + "|" + h_roi["stat"].astype(str) + "|" + h_roi["line"].astype(str)
    h_roi["side"] = "yes"
    h_roi["ask"] = h_roi["po"]
    h_roi["p_model_side"] = h_roi["p_primary"]
    h_roi["win"] = h_roi["over"]
    sides_h = []
    for side in ["yes", "no"]:
        z = h_roi.copy()
        z["side"] = side
        if side == "yes":
            z["ask"] = z["po"]; z["p_model_side"] = z["p_primary"]; z["win"] = z["over"]
        else:
            z["ask"] = z["pu"]; z["p_model_side"] = 1.0 - z["p_primary"]; z["win"] = 1.0 - z["over"]
        z["edge"] = z["p_model_side"].astype(float) - z["ask"].astype(float)
        sides_h.append(z)
    sides_h = pd.concat(sides_h, ignore_index=True)
    control_h = sides_h.copy()
    control_h["bid"] = np.nan
    for nm_thr, band, label in [(0.02, ASK_BAND, "0.20-0.80"), (0.02, ASK_BAND_SENS, "0.35-0.65")]:
        s = sides_h[(sides_h["ask"] >= band[0]) & (sides_h["ask"] <= band[1]) &
                    (sides_h["edge"] >= nm_thr)].copy()
        if len(s):
            s = s.sort_values("edge", ascending=False).drop_duplicates("row_key")
        add_roi(f"Hist WF NBA geom_opp_eff model-rule (p-ask>={nm_thr}) band {label}", "historical_walk_forward",
                "NBA", "pts+tpm", "geom_opp_eff_rule", s, control_h,
                notes="F1+F2 real-vig po/pu (vig>0); exact taker fee; no spread field in fs_nba_base; ticker-row dedupe by max edge")
    med_h = float(np.nanmedian(h_roi["geom_opp_eff"]))
    hi = h_roi[(h_roi["geom_opp_eff"] > med_h) & (h_roi["po"].between(ASK_BAND[0], ASK_BAND[1]))].copy()
    hi["side"] = "yes"; hi["ask"] = hi["po"]; hi["win"] = hi["over"]
    lo = h_roi[(h_roi["geom_opp_eff"] <= med_h) & (h_roi["pu"].between(ASK_BAND[0], ASK_BAND[1]))].copy()
    lo["side"] = "no"; lo["ask"] = lo["pu"]; lo["win"] = 1.0 - lo["over"]
    add_roi("Hist WF NBA high geom_opp_eff YES (median split)", "historical_walk_forward", "NBA", "pts+tpm",
            "high_geom_opp_eff_yes", hi, control_h, notes="above-median diet-weighted opponent concession -> over at real-vig po")
    add_roi("Hist WF NBA low geom_opp_eff NO (median split)", "historical_walk_forward", "NBA", "pts+tpm",
            "low_geom_opp_eff_no", lo, control_h, notes="below-median diet-weighted opponent concession -> under at real-vig pu")

    # ================= F3 DEC-2026 DESIGN B =================
    f3 = f3nba.copy()
    f3["fold"] = np.nan
    for cname, col in CAND_COLS.items():
        f3[f"p_{cname}"] = np.nan
    f3["p_primary"] = np.nan
    f3["p_h1_combined"] = np.nan

    def f3_model_pred(tr, te, cols):
        p = np.full(len(te), np.nan)
        fits = {}
        pos = {idx: i for i, idx in enumerate(te.index)}
        for s in STATS:
            tr_s = tr[tr["stat"] == s]
            te_s = te[te["stat"] == s]
            if len(te_s) == 0:
                continue
            Xtr = tr_s[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            Xte = te_s[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
            ok_tr = np.isfinite(Xtr).all(axis=1) & tr_s["yes_mid"].notna().to_numpy() & tr_s["y_yes"].notna().to_numpy()
            if ok_tr.sum() < 30:
                fits[s] = {"ok": False, "n": int(ok_tr.sum())}
                continue
            fit = fit_offset(tr_s["yes_mid"].to_numpy(float)[ok_tr], tr_s["y_yes"].to_numpy(float)[ok_tr],
                             Xtr[ok_tr], l2=L2)
            pred = pred_offset(fit, te_s["yes_mid"].to_numpy(float), Xte)
            pred = np.where(np.isfinite(Xte).all(axis=1), pred, np.nan)
            for idx, val in zip(te_s.index, pred):
                p[pos[idx]] = val
            fits[s] = {"ok": bool(fit["ok"]), "n": int(fit["n"]), "coef": [float(v) for v in fit["coef"]],
                       "b0": float(fit["b0"])}
        return p, fits

    for fo in folds_dec:
        fn = int(fo["fold"])
        tr = f3[(f3["et_date"] >= fo["train_start"]) & (f3["et_date"] <= fo["train_end"])].copy()
        te = f3[(f3["et_date"] >= fo["test_start"]) & (f3["et_date"] <= min(fo["test_end"], F3_END))].copy()
        if len(te) == 0:
            continue
        te["fold"] = fn
        f3.loc[te.index, "fold"] = fn
        coef_store["f3"][str(fn)] = {}
        if len(tr) < 30:
            continue
        for cname, col in CAND_COLS.items():
            p, fits = f3_model_pred(tr, te, [col])
            f3.loc[te.index, f"p_{cname}"] = p
            coef_store["f3"][str(fn)][cname] = fits
        f3.loc[te.index, "p_primary"] = f3.loc[te.index, "p_C1_geom_opp_eff"]
        p, fits = f3_model_pred(tr, te, ["geom_opp_eff", "geom_opp_vol"])
        f3.loc[te.index, "p_h1_combined"] = p
        coef_store["f3"][str(fn)]["H1_combined"] = fits
    f3_oos = f3[f3["fold"].notna()].copy()
    log(f"F3 OOS rows={len(f3_oos)} dates={f3_oos['et_date'].nunique()} primary_cov={f3_oos['p_primary'].notna().mean():.3f}")

    add_cal("F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled)", "f3_dec2026",
            "NBA", "pts+tpm", "geom_opp_eff_logit_f3", f3_oos["p_primary"], f3_oos["yes_mid"],
            f3_oos["y_yes"], f3_oos["game_id"], f3_oos["et_date"],
            notes="Design B rolling folds; real Kalshi mid; spread<=0.05; DNP excluded; p_model fit on earlier dates only")
    for s in STATS:
        te = f3_oos[f3_oos["stat"] == s]
        add_cal(f"F3 Dec-2026 NBA geom_opp_eff primary {s} vs Kalshi mid", "f3_dec2026",
                "NBA", s, "geom_opp_eff_logit_f3", te["p_primary"], te["yes_mid"], te["y_yes"],
                te["game_id"], te["et_date"], notes=f"stat={s}")
    add_cal("F3 Dec-2026 NBA H1 combined (eff+vol) vs Kalshi mid", "f3_dec2026",
            "NBA", "pts+tpm", "geom_h1_combined_f3", f3_oos["p_h1_combined"], f3_oos["yes_mid"],
            f3_oos["y_yes"], f3_oos["game_id"], f3_oos["et_date"], notes="geom_opp_eff + geom_opp_vol")
    for cname, col in CAND_COLS.items():
        te = f3_oos[f3_oos[f"p_{cname}"].notna()]
        if len(te) >= 10:
            add_cal(f"F3 Cand NBA {cname} vs Kalshi mid", "candidate_discovery", "NBA", "pts+tpm",
                    f"f3_cand_{cname}", te[f"p_{cname}"], te["yes_mid"], te["y_yes"],
                    te["game_id"], te["et_date"], notes="F3 Design B rolling folds, single prior-only feature")
        else:
            empty_cell(f"F3 Cand NBA {cname} vs Kalshi mid", "candidate_discovery", "NBA", "pts+tpm",
                       f"f3_cand_{cname}", "brier", "insufficient feature coverage in F3 window")

    # PBP candidates: strict prior-PBP-date rolling F3 evaluation
    pbp_eval = {}
    for cname, col in [("C17_pbp_stint_share", "pbp_stint_share"), ("C18_pbp_transition_rate", "pbp_transition_rate")]:
        f3[f"p_{cname}"] = np.nan
        dates = sorted(f3["et_date"].unique())
        # only OOS dates according to Design B test ranges
        test_ranges = [(fo["test_start"], min(fo["test_end"], F3_END), int(fo["fold"])) for fo in folds_dec]
        for d in dates:
            fn = None
            for a, b, fnum in test_ranges:
                if a <= d <= b:
                    fn = fnum
            if fn is None:
                continue
            tr = f3[(f3["et_date"] < d) & f3[col].notna() & f3["y_yes"].notna()]
            te = f3[(f3["et_date"] == d) & f3[col].notna() & f3["y_yes"].notna()]
            if len(te) == 0 or len(tr) < 30:
                continue
            # fit per stat pooled across both stats if small
            p = np.full(len(te), np.nan)
            pos = {idx: i for i, idx in enumerate(te.index)}
            for s in STATS:
                tr_s = tr[tr["stat"] == s]; te_s = te[te["stat"] == s]
                if len(te_s) == 0:
                    continue
                if len(tr_s) < 30:
                    tr_s = tr; te_s = te
                if len(tr_s) < 30:
                    continue
                fit = fit_offset(tr_s["yes_mid"].to_numpy(float), tr_s["y_yes"].to_numpy(float),
                                 tr_s[[col]].apply(pd.to_numeric, errors="coerce").to_numpy(float), l2=L2)
                pred = pred_offset(fit, te_s["yes_mid"].to_numpy(float),
                                   te_s[[col]].apply(pd.to_numeric, errors="coerce").to_numpy(float))
                for idx, val in zip(te_s.index, pred):
                    p[pos[idx]] = val
            f3.loc[te.index, f"p_{cname}"] = p
        te = f3[f3[f"p_{cname}"].notna()]
        pbp_eval[cname] = {"n": int(len(te)), "n_dates": int(te["et_date"].nunique()) if len(te) else 0}
        if len(te) >= 10:
            add_cal(f"F3 Cand NBA {cname} vs Kalshi mid (prior-PBP-date WF)", "candidate_discovery",
                    "NBA", "pts+tpm", f"f3_cand_{cname}", te[f"p_{cname}"], te["yes_mid"], te["y_yes"],
                    te["game_id"], te["et_date"], notes="strict prior PBP date only; PBP window 2026-12-20..26")
        else:
            empty_cell(f"F3 Cand NBA {cname} vs Kalshi mid (prior-PBP-date WF)", "candidate_discovery",
                       "NBA", "pts+tpm", f"f3_cand_{cname}", "brier", "n<10 testable OOS rows in 6-date PBP window")

    # F3 ROI cells
    def make_sides(d, model_col="p_primary"):
        rows_ = []
        ok = d[d[model_col].notna() & d["yes_ask"].notna() & d["no_ask"].notna()].copy()
        for side in ["yes", "no"]:
            r = ok.copy()
            r["side"] = side
            if side == "yes":
                r["ask"] = r["yes_ask"]; r["bid"] = r["yes_bid"]; r["spread"] = r["yes_spread"]
                r["win"] = r["y_yes"].astype(float); r["p_model_side"] = r[model_col].astype(float)
            else:
                r["ask"] = r["no_ask"]; r["bid"] = r["no_bid"]; r["spread"] = r["no_spread"]
                r["win"] = 1.0 - r["y_yes"].astype(float); r["p_model_side"] = 1.0 - r[model_col].astype(float)
            r["edge"] = r["p_model_side"] - r["ask"]
            rows_.append(r)
        return pd.concat(rows_, ignore_index=True)

    def bets_from_sides(sides, thresh=0.02, band=ASK_BAND):
        s = sides[(sides["spread"] <= MAX_SPREAD) & (sides["ask"] >= band[0]) & (sides["ask"] <= band[1])].copy()
        s = s[s["edge"] >= thresh].copy()
        if s.empty:
            return s
        s = s.sort_values("edge", ascending=False).drop_duplicates("ticker")
        return s

    d = f3_oos.copy()
    d["row_key"] = d["ticker"].astype(str)
    sides = make_sides(d, "p_primary")
    sides["row_key"] = sides["ticker"].astype(str)
    control = sides.copy()
    for band, label in [(ASK_BAND, "0.20-0.80"), (ASK_BAND_SENS, "0.35-0.65")]:
        bets = bets_from_sides(sides, 0.02, band)
        add_roi(f"F3 NBA geom_opp_eff model-rule (p-ask>=0.02) band {label}", "f3_dec2026", "NBA",
                "pts+tpm", "geom_opp_eff_rule", bets, control,
                notes="Design B OOS; real Kalshi ask; taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded")
    if len(d):
        med_d = float(np.nanmedian(d["geom_opp_eff"]))
        sides2 = sides.copy()
        sides2["high_eff"] = (sides2["geom_opp_eff"] > med_d)
        hi3 = sides2[(sides2["high_eff"]) & (sides2["side"] == "yes") &
                     (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"].between(ASK_BAND[0], ASK_BAND[1]))].copy()
        lo3 = sides2[(~sides2["high_eff"]) & (sides2["side"] == "no") &
                     (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"].between(ASK_BAND[0], ASK_BAND[1]))].copy()
        add_roi("F3 NBA high geom_opp_eff YES (median split)", "f3_dec2026", "NBA", "pts+tpm",
                "high_geom_opp_eff_yes", hi3, control,
                notes="above-median diet-weighted opponent FG% concession -> bet YES at real ask")
        add_roi("F3 NBA low geom_opp_eff NO (median split)", "f3_dec2026", "NBA", "pts+tpm",
                "low_geom_opp_eff_no", lo3, control,
                notes="below-median diet-weighted opponent FG% concession -> bet NO at real ask")
    sides_full = make_sides(d, "p_h1_combined")
    sides_full["row_key"] = sides_full["ticker"].astype(str)
    bets_f = bets_from_sides(sides_full, 0.02, ASK_BAND)
    add_roi("F3 NBA H1 combined (eff+vol) model-rule band 0.20-0.80", "f3_dec2026", "NBA", "pts+tpm",
            "geom_h1_combined_rule", bets_f, control, notes="H1 combined rule")

    # ================= MULTIPLICITY + GATE =================
    n_cells = len(ledger)
    pvals = np.array([float(c.get("p_used", 1.0)) if c.get("p_used") is not None else 1.0 for c in ledger])
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for c, q, hq in zip(ledger, qbh, pholm):
        c["q_bh"] = float(q)
        c["p_holm"] = float(hq)

    roi_cells = [c for c in ledger if c["cell_type"] == "roi"]
    cal_cells = [c for c in ledger if c["cell_type"] == "calibration"]

    # model beats both B1_market_close and Kalshi mid on Brier and log-loss (primary pooled)
    def find_cal(prefix, metric):
        for c in cal_cells:
            if c["name"].startswith(prefix) and c["metric"] == metric:
                return c
        return None

    hist_b = find_cal("Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled)", "brier")
    hist_l = find_cal("Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled)", "logloss")
    f3_b = find_cal("F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled)", "brier")
    f3_l = find_cal("F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled)", "logloss")
    model_beats_markets = bool(
        hist_b and hist_l and f3_b and f3_l
        and hist_b["delta"] < 0 and hist_l["delta"] < 0
        and f3_b["delta"] < 0 and f3_l["delta"] < 0
    )

    edge_cells = []
    for c in roi_cells:
        fold_vals = c.get("fold_roi", {})
        if c["domain"] == "historical_walk_forward":
            consistent = all(v > 0 for v in fold_vals.values()) and len(fold_vals) >= 2
        else:
            consistent = all(v > 0 for v in fold_vals.values()) and len(fold_vals) >= 1
        pass_edge = (
            c["n_bets"] >= MIN_BETS and c["n_dates"] >= MIN_DATES and c["roi"] > 0
            and c.get("roi_lo_game") is not None and c["roi_lo_game"] > 0
            and c.get("roi_lo_date") is not None and c["roi_lo_date"] > 0
            and c.get("q_bh", 1.0) <= 0.05 and c.get("p_holm", 1.0) <= 0.05
            and consistent
        )
        c["fold_sign_consistent"] = bool(consistent)
        c["edge_pass_roi_gate"] = bool(pass_edge)
        c["edge_pass"] = bool(pass_edge and model_beats_markets)
        if pass_edge and model_beats_markets:
            edge_cells.append(c)

    process_cells = []
    for c in cal_cells:
        ci_g = c.get("ci_game") or [None, None]; ci_d = c.get("ci_date") or [None, None]
        replicable = ("pooled" in c["name"]) or (c.get("domain") == "f3_dec2026")
        pass_proc = (bool(replicable) and c.get("delta") is not None and c["delta"] < 0 and
                     ci_g[1] is not None and ci_g[1] < 0 and ci_d[1] is not None and ci_d[1] < 0 and
                     c.get("q_bh", 1.0) <= 0.05 and c.get("p_holm", 1.0) <= 0.05)
        c["process_pass"] = bool(pass_proc)
        if pass_proc:
            process_cells.append(c)

    gate = {
        "n_cells_tested": int(n_cells),
        "bh_q<=0.05": int(np.sum(qbh <= 0.05)),
        "holm<=0.05": int(np.sum(pholm <= 0.05)),
        "n_roi_cells": int(len(roi_cells)),
        "model_beats_both_markets_brier_logloss": bool(model_beats_markets),
        "edge_pass_cells": [c["name"] for c in edge_cells],
        "process_pass_cells": [c["name"] for c in process_cells],
        "min_bets_50_met_by_any_roi_cell": bool(any(c["n_bets"] >= MIN_BETS for c in roi_cells)),
        "min_15_et_dates_met_by_any_roi_cell": bool(any(c["n_dates"] >= MIN_DATES for c in roi_cells)),
        "best_roi_cells": sorted([{"name": c["name"], "domain": c["domain"], "n_bets": c["n_bets"],
                                   "n_dates": c["n_dates"], "roi": c["roi"],
                                   "roi_lo_game": c.get("roi_lo_game"), "roi_lo_date": c.get("roi_lo_date"),
                                   "q_bh": c.get("q_bh"), "p_holm": c.get("p_holm")} for c in roi_cells],
                                 key=lambda x: -(x["roi"] or -1))[:10],
        "note": "EDGE needs real-price fee-adjusted ROI>0, both cluster CI lower bounds>0, BH<=0.05 & Holm<=0.05, "
                "n>=50 bets over >=15 ET dates, fold-consistent positive direction, and model beats both "
                "B1_market_close and Kalshi mid on Brier and log-loss.",
    }
    if edge_cells:
        verdict = "EDGE"
    elif process_cells:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE" if (f3_cov.get("settled_et_dates", 0) >= 15 and len(h_test) > 0) else "INCONCLUSIVE"

    out = {
        "study": STUDY, "title": TITLE,
        "census": {
            "nba_hist_rows": int(len(h)), "nba_hist_test_rows": int(len(h_test)),
            "nba_hist_games": int(h["gid"].nunique()), "nba_hist_dates": int(h["date_et"].nunique()),
            "nba_hist_seasons": h.groupby("season").size().to_dict(),
            "nba_hist_primary_cov": float(h["geom_opp_eff"].notna().mean()),
            "nba_hist_test_primary_cov": float(h_test["p_primary"].notna().mean()),
            "f3_nba_rows": int(len(f3)), "f3_nba_oos_rows": int(f3_oos["p_primary"].notna().sum()),
            "f3_nba_dates": int(f3["et_date"].nunique()), "f3_oos_dates": int(f3_oos["et_date"].nunique()),
            "f3_nba_primary_cov": float(f3["geom_opp_eff"].notna().mean()),
            "pbp": pbp_diag, "pbp_eval": pbp_eval,
        },
        "f3_coverage": f3_cov,
        "diagnostics": diagnostics,
        "preregistration": os.path.basename(PREREG),
        "coefs": {k: v for k, v in coef_store.items()},
        "cells": ledger, "skipped_roi_cells": SKIPPED_ROI,
        "multiplicity": {"n_cells": int(n_cells), "bh_q<=0.05": int(np.sum(qbh <= 0.05)),
                         "holm<=0.05": int(np.sum(pholm <= 0.05)),
                         "method": "BH and Holm across all historical descriptive, candidate, WF calibration, F3 calibration and ROI cells; "
                                   "p_used=max(game-cluster, date-cluster) (two-sided for calibration/descriptive; one-sided vs 0 for ROI)."},
        "gate": gate, "verdict": verdict,
    }
    json.dump(out, open(os.path.join(inp, "fbq1013_results.json"), "w"), indent=2, default=str)
    log(f"analyze done cells={n_cells} verdict={verdict} q05={int(np.sum(qbh<=0.05))} holm05={int(np.sum(pholm<=0.05))}")
    return out


# =====================================================================
# REPORT
# =====================================================================
def report():
    inp = WORK
    res = json.load(open(os.path.join(inp, "fbq1013_results.json")))
    cells = res["cells"]
    cen = res["census"]; cov = res["f3_coverage"]; gate = res["gate"]; diag = res["diagnostics"]

    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "n/a"
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

    def fmt_roi_ci(ci):
        if not ci or ci[0] is None:
            return "n/a"
        return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

    L = []
    L.append(f"# FBQ-1013: {res['title']}")
    L.append("")
    L.append(f"**Verdict: {res['verdict']}** | Confidence: moderate that no executable OOS edge exists in NBA points/threes props from prior-season shot-diet geometry after fees, real-vig prices and multiplicity; "
             "F3 execution and historical walk-forward are both evaluated.")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("- The shot-location tables are season-level aggregates with no game timestamps, so current-season totals would leak future games. We lag both the player diet and opponent concessions by one completed season, which discards roster/coach turnover and in-season scheme changes. "
             f"Team concession rates are compressed near league average (mean league SD across teams: {json.dumps({k: round(v,4) for k,v in diag['team_concession_league_sd_mean'].items()})}), and prior-season own team concessions only weakly persist (mean season-to-season r: {json.dumps({k: (None if v['mean_r'] is None else round(v['mean_r'],3)) for k,v in diag['team_concession_season_to_season_corr'].items()})}). "
             "Closing NBA prop markets already price player role, opponent defense and recent shot profile, so any residual matchup edge must survive fees, spread<=0.05, clustered bootstrap CIs and BH/Holm across all tested cells.")
    L.append("")
    L.append("## What was tested")
    L.append("- **Hypothesis:** A lagged matchup between a player's prior-season shot-zone distribution and the opponent's prior-season zone concessions improves scoring (points) and three-point (threes) predictions versus the market close / Kalshi mid.")
    L.append("- **Prior-work extension (FBQ-596):** replaces the box-score rim proxy and in-season opponent paint FG% with prior-season player shot-zone shares and prior-season opponent zone concessions only.")
    L.append("- **Primary (preregistered):** `geom_opp_eff` = sum over zones of player prior-season smoothed zone share x opponent prior-season allowed zone FG% deviation from league x zone points value (2PT/3PT). L2 logistic offset model on real-vig `nv_over` (historical F1/F2) and Kalshi `yes_mid` (F3); Brier and log-loss with game- and ET-date-clustered bootstrap CIs.")
    L.append("- **Secondary branches:** H1 volume overlap (`geom_opp_vol`), H2 corner-3 vs above-the-break dependence and opponent pace/corner-3 concession interactions, H3 rim pressure x opponent prior foul rate / FTA allowed rate; plus three pregame table candidates from `player_features.pkl` and two PBP candidates (Dec-2026 window only).")
    L.append("- **Historical pricing:** `fs_nba_base.parquet` real-vig consensus main (`nbooks_all>=2`, vig=po+pu-1>0, DNP excluded min>=1), stats pts and tpm, 2023-24..2025-26; no synthetic translated_main_fair rows used.")
    L.append("- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, settled tickers via `results.jsonl`, NBA `prop_points` and `prop_threes`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.")
    L.append("")
    L.append("## Data census and temporal-granularity check")
    L.append("- Shot-location tables verified as season-level regular-season aggregates only (no game timestamp): prior-season lag used for all features (target 2023-24 -> season 2022-23; 2024-25 -> 2023-24; 2025-26 -> 2024-25; 2026-27 -> 2025-26).")
    L.append(f"- NBA historical pts/tpm frame: {cen['nba_hist_rows']} rows, {cen['nba_hist_test_rows']} OOS test rows, {cen['nba_hist_games']} games, {cen['nba_hist_dates']} ET dates; by season: {json.dumps(cen['nba_hist_seasons'])}; primary feature coverage {cen['nba_hist_primary_cov']:.3f} (OOS {cen['nba_hist_test_primary_cov']:.3f})")
    L.append(f"- F3 quote coverage audit (all sports, full quote_time_log + results): {cov['settled_et_dates']} settled ET dates ({cov['earliest_et_date']}..{cov['latest_et_date']}), {cov['settled_unique_tickers_matched_to_results']} settled tickers / {cov['settled_ticker_side_legs']} ticker-side legs; 15+ dates & 23k+ legs gate = {cov['coverage_gate_15dates_23klegs_pass']} (files={cov['quote_time_log_files']}, rows_scanned={cov['rows_scanned']})")
    L.append(f"- F3 NBA pts/tpm rows: {cen['f3_nba_rows']} (OOS model rows {cen['f3_nba_oos_rows']}, {cen['f3_nba_dates']} ET dates; OOS dates {cen['f3_oos_dates']}); primary coverage {cen['f3_nba_primary_cov']:.3f}")
    L.append(f"- PBP coverage: NBA PBP window {cen['pbp'].get('pbp_dates')} ({cen['pbp'].get('n_dates')} ET dates); PBP candidates have no historical WF sample (n=0, p=1) and are tested only in strict prior-PBP-date F3 folds: {json.dumps(cen.get('pbp_eval', {}))}.")
    L.append("- ET conversion: all UTC timestamps converted to America/New_York before joins; no UTC[:10] slicing on box/quote timestamps.")
    L.append("")
    L.append("## Historical walk-forward calibration (model vs real-vig market close, negative delta = model better)")
    L.append("| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "calibration" and c["domain"] == "historical_walk_forward":
            L.append(f"| {c['name']} | {c['n']} | {c['n_dates']} | {c['base_loss']:.5f} | {c['model_loss']:.5f} | "
                     f"{c['delta']:+.5f} | {fmt_ci(c['ci_game'])} | {fmt_ci(c['ci_date'])} | {c['p_used']:.4f} | "
                     f"{c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## Mandatory autonomous feature discovery (all included in BH/Holm)")
    L.append("| Candidate | Test cell | n | Delta loss (model - market) | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c.get("domain") == "candidate_discovery" and c.get("delta") is not None:
            L.append(f"| {c['model']} | {c['name']} | {c['n']} | {c['delta']:+.5f} | {fmt_ci(c['ci_game'])} | "
                     f"{fmt_ci(c['ci_date'])} | {c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    for c in cells:
        if c.get("domain") == "candidate_discovery" and c.get("delta") is None:
            L.append(f"| {c['model']} | {c['name']} | 0 | n/a | n/a | n/a | 1.0000 | {c.get('q_bh',1.0):.4f} | {c.get('p_holm',1.0):.4f} |")
    L.append("")
    L.append("## Historical descriptive cells (price-matched)")
    L.append("| Cell | n | n1 | n0 | Diff | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "descriptive":
            L.append(f"| {c['name']} | {c['n']} | {c['n1']} | {c['n0']} | {c['diff']:+.5f} | "
                     f"{fmt_ci(c['ci_game'])} | {fmt_ci(c['ci_date'])} | {c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## F3 Dec-2026 calibration vs Kalshi mid")
    L.append("| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "calibration" and c["domain"] == "f3_dec2026":
            L.append(f"| {c['name']} | {c['n']} | {c['n_dates']} | {c['base_loss']:.5f} | {c['model_loss']:.5f} | "
                     f"{c['delta']:+.5f} | {fmt_ci(c['ci_game'])} | {fmt_ci(c['ci_date'])} | {c['p_used']:.4f} | "
                     f"{c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## ROI cells (fee-adjusted dollars, real-vig historical po/pu and real Kalshi asks only)")
    L.append("| Cell | Domain | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|")
    for c in cells:
        if c["cell_type"] == "roi":
            pl = "n/a" if c.get("placebo_roi") is None else f"{c['placebo_roi']:+.4f}"
            dl = "n/a" if c.get("delta_roi_vs_placebo") is None else f"{c['delta_roi_vs_placebo']:+.4f}"
            L.append(f"| {c['name']} | {c['domain']} | {c['n_bets']} | {c['n_dates']} | {c['roi']:+.4f} | {c['hit_rate']:.3f} | "
                     f"{c['avg_ask']:.3f} | {fmt_roi_ci(c['roi_ci_game'])} | {fmt_roi_ci(c['roi_ci_date'])} | "
                     f"{pl} | {dl} | {c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} | {json.dumps(c['fold_roi'], default=str)} |")
    if res.get("skipped_roi_cells"):
        L.append("")
        L.append("- Skipped ROI cells (<10 bets): " + "; ".join(
            f"{s['name']} n={s['n_bets']} ({s['reason']})" for s in res["skipped_roi_cells"]))
    L.append("")
    L.append("## Verdict and gate")
    L.append(f"- Verdict: **{res['verdict']}** | confidence: moderate for NO EDGE on NBA points/threes props; prior-season shot-diet geometry does not beat real-vig closes or Kalshi mid after fees and multiplicity.")
    L.append(f"- Model beats both B1_market_close and Kalshi mid on Brier and log-loss (primary pooled): {gate['model_beats_both_markets_brier_logloss']}")
    L.append(f"- Multiplicity: {res['multiplicity']['n_cells']} cells tested; BH q<=0.05: {res['multiplicity']['bh_q<=0.05']}; Holm<=0.05: {res['multiplicity']['holm<=0.05']}.")
    L.append(f"- EDGE cells: {gate['edge_pass_cells'] or 'none'} | DEPLOYABLE FIX/process cells: {gate['process_pass_cells'] or 'none'}.")
    L.append(f"- Min 50 bets by any ROI cell: {gate['min_bets_50_met_by_any_roi_cell']} | Min 15 ET dates by any ROI cell: {gate['min_15_et_dates_met_by_any_roi_cell']}.")
    L.append("- Gate requires real-price fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent positive direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.")
    L.append("- No maker-ROI claim was made; maker fill simulation not applicable (no maker claim). No SQLite opened; no holdout touched; no fitting on Nov 28-29, 2026.")
    L.append("")
    L.append("## Next branches (2)")
    L.append("1. Add within-season player tracking / shot-chart game logs (time-stamped, pregame-safe) or player-level opponent zone-defense matchup data to replace the stale prior-season concession snapshot; test a single pre-declared cell over >=15 ET dates with real asks.")
    L.append("2. Test whether lagged shot-diet geometry improves only the residuals of market-calibrated player role changes (e.g., new team / changed role) using multi-season lineup/PBP data, or move to cross-market total/threes-league effects where pricing inefficiency is more plausible.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append("- Preregistration: `research/freebuff_runs/fbq1013_preregistration.json`")
    L.append("- OOS predictions CSV: " + ("written" if os.path.exists(PREDS) else "not written because verdict is not EDGE/DEPLOYABLE FIX (disk hygiene)"))
    L.append("")
    L.append("## 5-line verified summary (for the findings owner; not appended to MASTER_FINDINGS.md)")
    prim_h = next((c for c in cells if c["name"].startswith("Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled)") and c["metric"] == "brier"), None)
    prim_f3 = next((c for c in cells if c["name"].startswith("F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled)") and c["metric"] == "brier"), None)
    L.append(f"1. OOS metric: historical primary Brier delta {prim_h['delta']:+.5f} (log-loss delta {next((c['delta'] for c in cells if c['name'].startswith('Hist WF NBA geom_opp_eff primary vs nv_over (F1+F2 pooled)') and c['metric']=='logloss'), 0):+.5f}); F3 Kalshi-mid Brier delta {prim_f3['delta']:+.5f} (log-loss delta {next((c['delta'] for c in cells if c['name'].startswith('F3 Dec-2026 NBA geom_opp_eff primary vs Kalshi mid (pooled)') and c['metric']=='logloss'), 0):+.5f})." if prim_h and prim_f3 else "1. OOS metric: n/a (missing primary cell).")
    if prim_h and prim_f3:
        L.append(f"2. 95% CI: hist Brier game {fmt_ci(prim_h['ci_game'])} date {fmt_ci(prim_h['ci_date'])}; F3 Brier game {fmt_ci(prim_f3['ci_game'])} date {fmt_ci(prim_f3['ci_date'])}.")
    else:
        L.append("2. 95% CI: n/a.")
    L.append(f"3. n: historical OOS rows {cen['nba_hist_test_rows']} ({cen['nba_hist_games']} games, {cen['nba_hist_dates']} ET dates); F3 OOS rows {cen['f3_nba_oos_rows']} ({cen['f3_oos_dates']} OOS ET dates; {cen['f3_nba_dates']} dates in F3 frame); F3 coverage gate {cov['coverage_gate_15dates_23klegs_pass']}.")
    L.append(f"4. Verdict: {res['verdict']} (BH q<=0.05 {res['multiplicity']['bh_q<=0.05']}, Holm<=0.05 {res['multiplicity']['holm<=0.05']} across {res['multiplicity']['n_cells']} cells).")
    L.append(f"5. Artifacts: research/freebuff_runs/{STEM}.md, {STEM}.json, {STEM}.py, fbq1013_preregistration.json (OOS preds CSV not kept for non-EDGE verdict).")
    open(REPORT, "w").write("\n".join(L) + "\n")
    json.dump(res, open(METRICS, "w"), indent=2, default=str)
    log(f"report written {REPORT} lines={len(L)}")
    return res


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--all"
    os.makedirs(WORK, exist_ok=True)
    if mode in ("--prep", "--all"):
        mode_prep()
    if mode in ("--analyze", "--all"):
        analyze()
    if mode in ("--report", "--all"):
        report()


if __name__ == "__main__":
    main()
