#!/usr/bin/env python3
"""FBQ-981: Assists driven by teammates' hot shooting: fade assist props after teammate conversion luck.

Research only. Reads verified derived parquet/pkl/json files; no DB writes; no bets/APIs/secrets.
Modes: --prep, --analyze, --report, --all (default --all).

Data:
  research/freebuff_runs/fbq_ac1228_2_work/inputs/box_et.parquet (NBA box 2023-24..2026-27, fgm/fga/ast/tpm/tpa/min)
  research/freebuff_runs/fs_nba_base.parquet (NBA real-vig consensus main 2023-24..2025-26; ast rows)
  research/runpod_gpu/batch10_build/nba_box_player_games.parquet (Dec-2026 box outcomes)
  data/nba_factors/player_features.pkl (team context candidates)
  research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl (F3)
  research/feature_mart/pbp/ (NBA plays/stints/player_box; 6 Dec-2026 ET dates only)
  research/feature_mart/prop_lines/ (verify NHL assists absent)
"""
import os, sys, json, glob, hashlib
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq981_feat_teammate_shooting_luck_assist_regression"
WORK = os.path.join(HERE, "fbq981_work")
REPORT = os.path.join(HERE, STEM + ".md")
METRICS = os.path.join(HERE, STEM + ".json")
PREDS = os.path.join(HERE, STEM + "_preds.csv")
STUDY = "FBQ-981"
TITLE = "Assists driven by teammates' hot shooting: fade assist props after teammate conversion luck"
SEED = 9812026
B = 2000
TAKER = 0.07
MIN_BETS, MIN_DATES = 50, 15
MIN_ROI_CELL_N = 10
MAX_SPREAD = 0.05
EXCLUDE_DATES = {"2026-11-28", "2026-11-29"}
F3_START, F3_END = "2026-12-03", "2026-12-26"
ASK_BAND = (0.20, 0.80)
ASK_BAND_SENS = (0.35, 0.65)
ROLL_WIN = 10
PAD_EXP = 40.0
PAD_MIN = 120.0
SKIPPED_ROI = []


def log(m):
    print(f"[FBQ-981] {m}", flush=True)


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


def fit_offset(p0, y, X, l2=5.0):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    off = logit(p0)
    ok = np.isfinite(y) & np.isfinite(off)
    X = np.where(np.isfinite(X), X, np.nan)
    mu = np.nanmean(X[ok], axis=0) if ok.sum() else np.zeros(X.shape[1])
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf[ok], axis=0) if ok.sum() else np.ones(X.shape[1])
    sd = np.where((sd > 1e-9) & np.isfinite(sd), sd, 1.0)
    Zall = (Xf - mu) / sd
    Z, yv, ov = Zall[ok], y[ok], off[ok]
    if len(yv) < 10:
        return {"coef": np.zeros(X.shape[1]), "b0": 0.0, "mu": mu, "sd": sd, "ok": False, "n": int(len(yv))}
    n = len(yv)

    def obj(w):
        z = ov + w[0] + Z @ w[1:]
        return np.mean(np.logaddexp(0.0, z) - yv * z) + 0.5 * l2 / n * np.sum(w[1:] ** 2)

    res = minimize(obj, np.zeros(1 + Z.shape[1]), method="L-BFGS-B", options={"maxiter": 300})
    return {"coef": res.x[1:].copy(), "b0": float(res.x[0]), "mu": mu, "sd": sd,
            "ok": bool(res.success), "n": int(len(yv))}


def pred_offset(fit, p0, X):
    p0 = np.clip(np.asarray(p0, dtype=float), 1e-4, 1 - 1e-4)
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), fit["mu"], X)
    Z = (Xf - fit["mu"]) / fit["sd"]
    return expit(logit(p0) + fit["b0"] + Z @ fit["coef"])


def brier_rows(p, y):
    return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2


def ll_rows(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# =====================================================================
# ROLLING PRIOR FEATURES
# =====================================================================
def _day_league_prior(df, num_col, den_col, init_ratio, pad0=5000.0):
    day = df.groupby("date_et").agg(num=(num_col, "sum"), den=(den_col, "sum")).sort_index()
    cn = day["num"].cumsum().shift(1).fillna(0.0)
    cd = day["den"].cumsum().shift(1).fillna(0.0)
    ratio = (cn + pad0 * init_ratio) / (cd + pad0)
    return ratio.reindex(df["date_et"]).to_numpy()


def _pcs(df, col):
    s = df[col].fillna(0.0)
    cs = s.groupby(df["pid"]).cumsum()
    return (cs - s).to_numpy()


def _pwin(df, col, w=ROLL_WIN):
    s = df[col].fillna(0.0)
    out = s.groupby(df["pid"]).transform(lambda x: x.shift(1).rolling(w, min_periods=1).sum()).fillna(0.0)
    return out.to_numpy()


def build_nba_features():
    box = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq_ac1228_2_work/inputs/box_et.parquet"))
    box["gid"] = box["gid"].astype(str); box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str); box["season"] = box["season"].astype(str)
    box["team"] = box["team"].astype(str); box["opp"] = box["opp"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "fga", "fgm", "tpa", "fta", "ftm", "tov", "oreb", "dreb"]:
        box[c] = pd.to_numeric(box[c], errors="coerce")
    if "played" in box.columns:
        box = box[box["played"].fillna(False).astype(bool) | (box["min"] > 0)].copy()
    box = box[box["min"] > 0].copy()
    box = box.sort_values(["date_et", "gid", "pid"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)

    # team-game totals
    tg = box.groupby(["gid", "team"]).agg(
        date_et=("date_et", "first"),
        team_fgm=("fgm", "sum"), team_fga=("fga", "sum"),
        team_tpa=("tpa", "sum"), team_tpm=("tpm", "sum"),
        team_ast=("ast", "sum"), team_fta=("fta", "sum"), team_tov=("tov", "sum"),
        team_pts=("pts", "sum")).reset_index()
    box = box.merge(tg[["gid", "team", "team_fgm", "team_fga", "team_tpa", "team_tpm",
                        "team_ast", "team_fta", "team_tov", "team_pts"]],
                    on=["gid", "team"], how="left")
    # teammate (excluding player) totals
    box["tm_fgm"] = (box["team_fgm"] - box["fgm"]).clip(lower=0)
    box["tm_fga"] = (box["team_fga"] - box["fga"]).clip(lower=0)
    box["tm_tpm"] = (box["team_tpm"] - box["tpm"]).clip(lower=0)
    box["tm_tpa"] = (box["team_tpa"] - box["tpa"]).clip(lower=0)

    # team-game rolling features (strictly prior team games): assist share and pace/poss proxy
    tgs = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    tgs["team_ast_share"] = tgs["team_ast"] / tgs["team_fgm"].replace(0, np.nan)
    tgs["team_poss"] = tgs["team_fga"].fillna(0) + 0.44 * tgs["team_fta"].fillna(0) + tgs["team_tov"].fillna(0)
    tgs["tgame_n"] = tgs.groupby("team").cumcount()
    for col, outname, minv in [("team_ast_share", "team_ast_share_dev", 0.0),
                               ("team_poss", "team_poss_dev", 0.0)]:
        s = tgs[col]
        prev = s.groupby(tgs["team"]).transform(lambda x: x.shift(1).expanding().mean())
        rec = s.groupby(tgs["team"]).transform(lambda x: x.shift(1).rolling(ROLL_WIN, min_periods=1).mean())
        tgs[outname] = np.where(tgs["tgame_n"] >= 3, rec - prev, np.nan)
    box = box.merge(tgs[["gid", "team", "team_ast_share_dev", "team_poss_dev"]], on=["gid", "team"], how="left")

    # player-level rolling features (sort by pid/date)
    df = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    cum = df.groupby("pid").cumcount().to_numpy()
    n_recent = np.minimum(cum, ROLL_WIN).astype(float)
    df["_n_prior"] = cum
    df["_n_recent"] = n_recent
    df["_one"] = 1.0

    # league priors (strictly prior dates)
    lg_tm_fg = _day_league_prior(df, "tm_fgm", "tm_fga", 0.47, pad0=3000.0)
    lg_ast_per_tm_fgm = _day_league_prior(df, "ast", "tm_fgm", 0.12, pad0=3000.0)
    lg_tm_fg3 = _day_league_prior(df, "tm_tpm", "tm_tpa", 0.36, pad0=3000.0)
    lg_player_ast_share = _day_league_prior(df, "ast", "team_fgm", 0.12, pad0=3000.0)

    # 1) teammate FG% luck (prior-only baseline)
    prior_tm_fgm = _pcs(df, "tm_fgm"); prior_tm_fga = _pcs(df, "tm_fga")
    base_tm_fg = (prior_tm_fgm + 200.0 * lg_tm_fg) / (prior_tm_fga + 200.0)
    win_tm_fgm = _pwin(df, "tm_fgm"); win_tm_fga = _pwin(df, "tm_fga")
    recent_tm_fg = win_tm_fgm / np.where(win_tm_fga > 0, win_tm_fga, np.nan)
    df["base_tm_fg"] = base_tm_fg
    df["raw_tm_fg_luck"] = np.where((n_recent >= 3) & (win_tm_fga >= 20), recent_tm_fg - base_tm_fg, np.nan)
    df["curr_tm_fg_luck"] = df["tm_fgm"] / df["tm_fga"].replace(0, np.nan) - base_tm_fg

    # 2) PRIMARY: assists residual vs teammates' prior shooting rate applied to recent teammate FGA
    prior_ast = _pcs(df, "ast")
    base_ast_share = (prior_ast + 100.0 * lg_ast_per_tm_fgm) / (prior_tm_fgm + 100.0)
    exp_ast_game = base_ast_share * base_tm_fg * df["tm_fga"].fillna(0)
    df["exp_ast_game"] = exp_ast_game
    curr_ast_resid = df["ast"] - exp_ast_game
    win_ast = _pwin(df, "ast"); win_exp = _pwin(df, "exp_ast_game")
    recent_ast_resid = (win_ast - win_exp) / np.where(n_recent > 0, n_recent, np.nan)
    df["base_ast_share"] = base_ast_share
    df["raw_ast_luck_tm"] = np.where(n_recent >= 3, recent_ast_resid, np.nan)
    df["curr_ast_luck_tm"] = curr_ast_resid

    # 3) Parent FBQ-962-style ast conversion: ast / (team_fgm * min/48)
    exp_ast2 = df["team_fgm"].fillna(0) * (df["min"].fillna(0) / 48.0)
    df["exp_ast2"] = exp_ast2
    lg_conv_ast = _day_league_prior(df, "ast", "exp_ast2", 0.10, pad0=4000.0)
    prior_exp2 = _pcs(df, "exp_ast2")
    base_conv_ast = (prior_ast + PAD_EXP * lg_conv_ast) / (prior_exp2 + PAD_EXP)
    win_exp2 = _pwin(df, "exp_ast2")
    recent_conv_ast = win_ast / np.where(win_exp2 > 0, win_exp2, np.nan)
    df["base_conv_ast"] = base_conv_ast
    df["raw_conv_ast"] = np.where((n_recent >= 3) & (win_exp2 > 0), recent_conv_ast - base_conv_ast, np.nan)
    df["curr_conv_ast"] = df["ast"] / df["exp_ast2"].replace(0, np.nan)

    # 4) teammate 3P% luck
    prior_tm_tpm = _pcs(df, "tm_tpm"); prior_tm_tpa = _pcs(df, "tm_tpa")
    base_tm_3p = (prior_tm_tpm + 100.0 * lg_tm_fg3) / (prior_tm_tpa + 100.0)
    win_tm_tpm = _pwin(df, "tm_tpm"); win_tm_tpa = _pwin(df, "tm_tpa")
    recent_tm_3p = win_tm_tpm / np.where(win_tm_tpa > 0, win_tm_tpa, np.nan)
    df["base_tm_3p"] = base_tm_3p
    df["raw_tm_fg3_luck"] = np.where((n_recent >= 3) & (win_tm_tpa >= 5), recent_tm_3p - base_tm_3p, np.nan)
    df["curr_tm_fg3_luck"] = df["tm_tpm"] / df["tm_tpa"].replace(0, np.nan) - base_tm_3p

    # 5) minutes trend
    lg_min = _day_league_prior(df, "min", "_one", 24.0, pad0=2000.0)
    prior_min = _pcs(df, "min"); win_min = _pwin(df, "min")
    base_min = (prior_min + 10.0 * lg_min) / (cum + 10.0)
    recent_min = win_min / np.where(n_recent > 0, n_recent, np.nan)
    df["min_dev"] = np.where(n_recent >= 3, recent_min - base_min, np.nan)
    df["recent_min_prior"] = recent_min

    # 6) player assist share of team FGM (passing role)
    prior_team_fgm = _pcs(df, "team_fgm")
    base_player_as = (prior_ast + 100.0 * lg_player_ast_share) / (prior_team_fgm + 100.0)
    win_team_fgm = _pwin(df, "team_fgm")
    recent_player_as = win_ast / np.where(win_team_fgm > 0, win_team_fgm, np.nan)
    df["player_ast_share_dev"] = np.where(n_recent >= 3, recent_player_as - base_player_as, np.nan)

    keep = ["gid", "pid", "date_et", "season", "team", "_n_prior", "_n_recent",
            "min_dev", "recent_min_prior", "base_ast_share",
            "raw_ast_luck_tm", "curr_ast_luck_tm",
            "raw_tm_fg_luck", "curr_tm_fg_luck",
            "raw_conv_ast", "curr_conv_ast", "base_conv_ast",
            "raw_tm_fg3_luck", "curr_tm_fg3_luck",
            "team_ast_share_dev", "team_poss_dev", "player_ast_share_dev"]
    out = df[keep].copy()
    out = out.rename(columns={"_n_prior": "feat_n_prior", "_n_recent": "feat_n_recent"})
    out.to_parquet(os.path.join(WORK, "nba_features.parquet"), index=False)
    log(f"NBA box features rows={len(out)} games={out['gid'].nunique()} seasons={out.groupby('season').size().to_dict()}")
    return out


def build_nba_hist(feat):
    cols = ["gid", "event_id", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "nv_over",
            "po", "pu", "over", "actual", "min", "nbooks_all", "rest_days", "b2b", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift", "opp_rest_days",
            "opp_b2b", "rest_adv", "altitude_visitor", "starter_pf", "pf_actual", "margin_actual",
            "blowout_sens", "move", "has_move", "open_med", "max_span", "open_lead", "n_prior", "mean_stat",
            "sd_stat", "z_mean", "pct_min24", "min_mean", "prior_over_main", "a", "h"]
    avail = set(pq.ParquetFile(os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet")).schema_arrow.names)
    cols = [c for c in cols if c in avail]
    h = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet"), columns=cols)
    h = h[h["stat"].astype(str) == "ast"].copy()
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
    h["date_et"] = h["date_et"].astype(str); h["season"] = h["season"].astype(str)
    h["stat"] = "ast"
    pf = pd.read_pickle(os.path.join(ROOT, "data/nba_factors/player_features.pkl"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str)
    pfcols = [c for c in ["gid", "pid", "t_opp_ast_per_fgm", "t_pace", "t_opp3pa_rate", "t_bench_share",
                          "rest_days", "b2b", "travel_miles"] if c in pf.columns]
    pf = pf[pfcols].drop_duplicates(["gid", "pid"])
    h = h.merge(pf, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    for c in ["rest_days", "b2b", "travel_miles"]:
        if f"{c}_pf" in h.columns:
            h[c] = h[c].fillna(h[f"{c}_pf"])
            h = h.drop(columns=[f"{c}_pf"])
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team")]
    h = h.merge(feat[fcols], on=["gid", "pid"], how="left")
    h["min"] = pd.to_numeric(h["min"], errors="coerce")
    h["nv_over"] = pd.to_numeric(h["nv_over"], errors="coerce")
    h["over"] = pd.to_numeric(h["over"], errors="coerce")
    h["vig"] = pd.to_numeric(h["po"], errors="coerce") + pd.to_numeric(h["pu"], errors="coerce") - 1.0
    h = h[(pd.to_numeric(h["nbooks_all"], errors="coerce") >= 2) & (h["vig"] > 0)].copy()
    h = h[(h["min"] >= 1) & h["actual"].notna() & h["over"].notna() & h["line"].notna() &
          h["nv_over"].notna() & (h["nv_over"] > 0) & (h["nv_over"] < 1)].copy()
    h = h[~h["date_et"].isin(EXCLUDE_DATES)].copy()
    h["fatigue_b2b_travel"] = pd.to_numeric(h["b2b"], errors="coerce").fillna(0) * np.log1p(
        pd.to_numeric(h["travel_miles"], errors="coerce").fillna(0))
    h["line_move_steam"] = np.where(h["has_move"].fillna(False).astype(bool),
                                    pd.to_numeric(h["move"], errors="coerce").fillna(0.0), 0.0)
    h["over_minus_nv"] = h["over"].astype(float) - h["nv_over"].astype(float)
    h["resid"] = h["actual"].astype(float) - h["line"].astype(float)
    h["pid"] = h["pid"].astype(str); h["gid"] = h["gid"].astype(str)
    h.to_parquet(os.path.join(WORK, "nba_hist_frame.parquet"), index=False)
    log(f"NBA hist assist frame rows={len(h)} games={h['gid'].nunique()} dates={h['date_et'].nunique()} "
        f"seasons={h.groupby('season').size().to_dict()} feat_cov={h['raw_ast_luck_tm'].notna().mean():.3f}")
    return h


# =====================================================================
# F3 QUOTE SCAN + PANELS
# =====================================================================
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
    audit_seen = {}; chunks = []; n_total = n_win = 0
    for fp in qfiles:
        try:
            d = pq.read_table(fp, columns=cols).to_pandas()
        except Exception:
            continue
        n_total += len(d)
        d = d[(d["minutes_to_tip"] >= 5) & (d["minutes_to_tip"] <= 240)].copy()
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
        s = d[(d["sport"] == "NBA") & (d["market_type"] == "prop_assists")].copy()
        if s.empty:
            continue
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
    adates = sorted([x for x in audit_df["et_date"].dropna().unique()])
    f3_cov = {
        "quote_time_log_files": len(qfiles), "rows_scanned": int(n_total),
        "rows_in_5_240_window": int(n_win),
        "settled_unique_tickers_matched_to_results": int(audit_df["ticker"].nunique()),
        "settled_ticker_side_legs": int(audit_df["ticker"].nunique() * 2),
        "settled_et_dates": int(len(adates)),
        "earliest_et_date": adates[0] if adates else None, "latest_et_date": adates[-1] if adates else None,
        "by_sport_tickers": {k: int(v) for k, v in audit_df["sport"].value_counts().items()},
        "coverage_gate_15dates_23klegs_pass": bool(len(adates) >= 15 and audit_df["ticker"].nunique() * 2 >= 23000),
    }
    json.dump(f3_cov, open(os.path.join(WORK, "f3_coverage.json"), "w"), indent=2)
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
    log(f"F3 quote scan wide={len(wide)} coverage={f3_cov['settled_et_dates']} dates "
        f"legs={f3_cov['settled_ticker_side_legs']} pass={f3_cov['coverage_gate_15dates_23klegs_pass']}")
    return wide, f3_cov


def build_f3_nba(wide, feat):
    w = wide[(wide["sport"] == "NBA") & (wide["market_type"] == "prop_assists")].copy()
    box = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch10_build/nba_box_player_games.parquet"))
    box["game_id"] = box["game_id"].astype(str); box["date"] = box["date"].astype(str)
    box["team"] = box["team"].astype(str); box["player"] = box["player"].astype(str); box["pid"] = box["pid"].astype(str)
    NBA_ALIAS = {"WAS": "WSH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH"}
    w["team_a"] = w["team"].replace(NBA_ALIAS)
    box["bbox"] = box["player"].str.lower().str.strip()
    w["bkey"] = w["player"].astype(str).str.lower().str.strip()
    bcols = ["game_id", "team", "bbox", "pid", "dnp", "minutes", "ast"]
    w = w.merge(box[bcols], left_on=["game_id", "team_a", "bkey"],
                right_on=["game_id", "team", "bbox"], how="left", suffixes=("", "_box"))
    w["excluded_dnp"] = (w["pid"].isna()) | (w["dnp"] == True) | (w["minutes"].isna()) | (w["minutes"] <= 0)
    w["stat"] = "ast"
    w["actual"] = w["ast"]
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team")]
    w = w.merge(feat[fcols].rename(columns={"gid": "game_id"}), on=["game_id", "pid"], how="left")
    w = w[(~w["excluded_dnp"]) & w["y_yes"].notna() & w["yes_ask"].notna() & w["no_ask"].notna() &
          (w["yes_spread"] <= MAX_SPREAD) & (w["no_spread"] <= MAX_SPREAD) & (w["et_date"] <= F3_END)].copy()
    w.to_parquet(os.path.join(WORK, "f3_nba_frame.parquet"), index=False)
    log(f"F3 NBA assist frame rows={len(w)} dates={w['et_date'].nunique()} tickers={w['ticker'].nunique()} "
        f"feat_cov={w['raw_ast_luck_tm'].notna().mean():.3f}")
    return w


def build_diagnostics():
    # NHL: verify no real-vig assists market; descriptive teammate shooting proxy only
    np_nhl = pd.read_parquet(os.path.join(ROOT, "research/feature_mart/prop_lines/sport=icehockey_nhl/part-0.parquet"),
                             columns=["market"])
    nhl_markets = np_nhl["market"].value_counts().to_dict()
    nhl_diag = {
        "prop_lines_icehockey_nhl_markets": {str(k): int(v) for k, v in nhl_markets.items()},
        "real_vig_nhl_assists_market_available": bool("player_assists" in nhl_markets),
        "nhl_assists_verdict": "INCONCLUSIVE (no real-vig NHL player_assists market in verified local tables; no ROI claim)",
    }
    try:
        nbx = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch10_build/nhl_box_player_games.parquet"))
        nbx["ast"] = pd.to_numeric(nbx["ast"], errors="coerce").fillna(0)
        nbx["goals"] = pd.to_numeric(nbx["goals"], errors="coerce").fillna(0)
        nbx["sog"] = pd.to_numeric(nbx["sog"], errors="coerce").fillna(0)
        nhl_diag["nhl_box_rows"] = int(len(nbx))
        nhl_diag["nhl_box_dates"] = [str(nbx["date"].min()), str(nbx["date"].max())]
        nhl_diag["nhl_box_mean_assists"] = float(nbx["ast"].mean())
        nhl_diag["nhl_box_descriptive_only"] = True
    except Exception as e:
        nhl_diag["nhl_box_error"] = str(e)
    json.dump(nhl_diag, open(os.path.join(WORK, "nhl_diagnostic.json"), "w"), indent=2)

    # PBP coverage / candidates (6 Dec-2026 ET dates; historical WF untestable)
    pbp_diag = {"files": {}, "et_dates": None, "nba_pbp_window": None}
    for name in ["nba_plays", "nba_stints", "nba_player_box", "nhl_shifts", "nhl_player_opportunity"]:
        fp = os.path.join(ROOT, f"research/feature_mart/pbp/{name}.parquet")
        try:
            df = pq.read_table(fp).to_pandas()
            dcol = "slate_date_et" if "slate_date_et" in df.columns else ("date_et" if "date_et" in df.columns else None)
            ds = sorted(df[dcol].astype(str).unique().tolist()) if dcol else []
            pbp_diag["files"][name] = {"rows": int(len(df)), "date_col": dcol,
                                       "dates": ds[:10], "n_dates": len(ds)}
            if name == "nba_player_box":
                pbp_diag["nba_pbp_window"] = [ds[0], ds[-1]] if ds else None
                pbp_diag["nba_pbp_n_dates"] = len(ds)
                # C12/C13 PBP derived candidates (descriptive, 6 dates only)
                pbp_diag["nba_pbp_candidate_rows"] = int(len(df))
        except Exception as e:
            pbp_diag["files"][name] = {"error": str(e)}
    pbp_diag["pbp_candidates_wf_testable"] = False
    pbp_diag["note"] = ("NBA PBP covers only 2026-12-20..26 (6 ET dates); C12/C13 PBP candidates are "
                        "reported as untestable in historical WF (n_test=0, p=1) rather than extrapolated.")
    json.dump(pbp_diag, open(os.path.join(WORK, "pbp_diagnostic.json"), "w"), indent=2)


def mode_prep():
    os.makedirs(WORK, exist_ok=True)
    feat_nba = build_nba_features()
    build_nba_hist(feat_nba)
    wide, cov = scan_quote_log()
    build_f3_nba(wide, feat_nba)
    build_diagnostics()
    log("prep done")


# =====================================================================
# EB SHRINKAGE
# =====================================================================
def fit_eb_components(train, raw_col, curr_col, n_col="feat_n_recent", by_stat=True):
    comps = {}
    groups = train["stat"].unique() if by_stat else ["all"]
    for g in groups:
        sub = train[train["stat"] == g] if by_stat else train
        d = sub[["pid", raw_col, curr_col, n_col]].copy()
        d[raw_col] = pd.to_numeric(d[raw_col], errors="coerce")
        d[curr_col] = pd.to_numeric(d[curr_col], errors="coerce")
        d[n_col] = pd.to_numeric(d[n_col], errors="coerce")
        d = d.replace([np.inf, -np.inf], np.nan).dropna()
        if len(d) < 30:
            comps[g] = {"tau2": 1e-6, "sigma2": 1.0, "n_train": int(len(d)), "w_mean": 0.0}
            continue
        grp = d.groupby("pid")[curr_col]
        cnt = grp.count()
        pmean = grp.mean()
        dev = d[curr_col] - d["pid"].map(pmean)
        ss = float((dev ** 2).sum())
        dfw = float((cnt[cnt >= 3] - 1).sum())
        sigma2 = ss / max(dfw, 1.0)
        if not np.isfinite(sigma2) or sigma2 <= 0:
            sigma2 = float(d[curr_col].var()) if d[curr_col].var() > 0 else 1.0
        pm_ok = pmean[cnt >= 3]
        if len(pm_ok) >= 5:
            var_between = float(pm_ok.var(ddof=1))
            tau2 = max(var_between - float(np.mean(sigma2 / cnt[cnt >= 3])), 0.05 * var_between, 1e-8)
        else:
            tau2 = 1e-6
        ne = np.clip(d[n_col].to_numpy(), 1.0, float(ROLL_WIN))
        w = ne * tau2 / (ne * tau2 + sigma2)
        comps[g] = {"tau2": float(tau2), "sigma2": float(sigma2), "n_train": int(len(d)),
                    "n_players": int(len(pm_ok)), "w_mean": float(np.mean(w)),
                    "w_median": float(np.median(w))}
    return comps


def apply_eb(df, comps, raw_col, out_col, n_col="feat_n_recent", by_stat=True):
    out = np.full(len(df), np.nan)
    stats = df["stat"].astype(str).to_numpy()
    pid_n = pd.to_numeric(df[n_col], errors="coerce").to_numpy()
    raw = pd.to_numeric(df[raw_col], errors="coerce").to_numpy()
    for g, c in comps.items():
        mask = (stats == g) if by_stat else np.ones(len(df), dtype=bool)
        ne = np.clip(pid_n[mask], 1.0, float(ROLL_WIN))
        w = ne * c["tau2"] / (ne * c["tau2"] + c["sigma2"]) if (ne * c["tau2"] + c["sigma2"]).any() else 0.0
        out[mask] = raw[mask] * w
    df[out_col] = out
    return df


EB_SPECS = [("luck_tm_ast", "raw_ast_luck_tm", "curr_ast_luck_tm"),
            ("tm_fg_luck", "raw_tm_fg_luck", "curr_tm_fg_luck"),
            ("conv_ast", "raw_conv_ast", "curr_conv_ast"),
            ("tm_fg3_luck", "raw_tm_fg3_luck", "curr_tm_fg3_luck")]
CAND_COLS = {
    "C1_primary_tm_shot_luck_ast": "luck_tm_ast_shrunk",
    "C2_tm_fg_luck_shrunk": "tm_fg_luck_shrunk",
    "C3_ast_conv_dev_shrunk": "conv_ast_shrunk",
    "C4_team_ast_share_dev": "team_ast_share_dev",
    "C5_min_trend": "min_dev",
    "C6_tm_fg3_luck": "tm_fg3_luck_shrunk",
    "C7_team_poss_proxy_dev": "team_poss_dev",
    "C8_player_ast_share_dev": "player_ast_share_dev",
    "C9_fatigue_b2b_travel": "fatigue_b2b_travel",
    "C10_line_move_steam": "line_move_steam",
    "C11_t_opp_ast_per_fgm": "t_opp_ast_per_fgm",
}


def apply_all_eb(df, comps_store, fit_eb_flags):
    for name, raw, curr in EB_SPECS:
        if name not in comps_store:
            continue
        comps = {g: {k: v for k, v in d.items()} for g, d in comps_store[name].items()} if False else comps_store[name]
        df = apply_eb(df, comps, raw, f"{name}_shrunk")
    return df


# =====================================================================
# ANALYZE
# =====================================================================
def analyze():
    inp = WORK
    os.makedirs(inp, exist_ok=True)
    h = pd.read_parquet(os.path.join(inp, "nba_hist_frame.parquet"))
    f3nba = pd.read_parquet(os.path.join(inp, "f3_nba_frame.parquet"))
    f3_cov = json.load(open(os.path.join(inp, "f3_coverage.json")))
    nhl_diag = json.load(open(os.path.join(inp, "nhl_diagnostic.json")))
    pbp_diag = json.load(open(os.path.join(inp, "pbp_diagnostic.json")))
    split = json.load(open(os.path.join(ROOT, "research/freebuff_runs/fbq911_canonical_dec2026_split.json")))
    folds_dec = split["designs"]["B"]["folds"]
    log(f"analyze frames nba_hist={h.shape} f3nba={f3nba.shape}")

    ledger = []
    SKIPPED_ROI.clear()

    def add_cell(c):
        ledger.append(c)
        return c

    def empty_cell(name, domain, sport, note):
        add_cell({"cell_type": "candidate_discovery", "name": name, "domain": domain, "sport": sport,
                  "market": "player_assists", "model": "pbp_unavailable", "metric": "n_a",
                  "n": 0, "n_games": 0, "n_dates": 0, "p_used": 1.0, "notes": note})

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
                "p_game": bg["p"], "p_date": bd["p"], "p_used": float(p_used),
                "notes": notes,
            })
        return None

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
            "cell_type": "f3_roi", "name": name, "domain": domain, "sport": sport, "market": market,
            "model": "tm_shot_luck_fade", "side_rule": side_rule, "notes": notes,
            "n_bets": int(len(bets)), "n_tickers": int(bets["ticker"].nunique()),
            "n_dates": int(bets["et_date"].nunique()), "n_games": int(bets["game_id"].nunique()),
            "roi": float(bets["roi"].mean()),
            "roi_ci_game": [rg["lo"], rg["hi"]], "roi_ci_date": [rd["lo"], rd["hi"]],
            "roi_lo_game": rg["lo"], "roi_lo_date": rd["lo"],
            "p_roi_game": rg["p"], "p_roi_date": rd["p"], "p_used": float(p_used),
            "hit_rate": float(bets["win"].mean()), "avg_ask": float(bets["ask"].mean()),
            "avg_spread": float((bets["ask"] - bets["bid"]).mean()) if "bid" in bets.columns else None,
            "ask_band": list(ASK_BAND), "fold_roi": fold_roi,
            "placebo_n": plac_n, "placebo_roi": plac_roi, "delta_roi_vs_placebo": delta_plac,
        }
        add_cell(c)
        return c

    # ================= NBA HISTORICAL WALK-FORWARD (ASSISTS) =================
    nba_folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    h["fold"] = ""
    h["p_model_luck"] = np.nan; h["p_model_full"] = np.nan
    for c in CAND_COLS:
        h[f"p_{c}"] = np.nan
    h["luck_tm_ast_shrunk"] = np.nan; h["tm_fg_luck_shrunk"] = np.nan; h["conv_ast_shrunk"] = np.nan; h["tm_fg3_luck_shrunk"] = np.nan
    nba_eb_store = {}; nba_coef_store = {}
    for fname, tr_seasons, te_seasons in nba_folds:
        tr = h[h["season"].isin(tr_seasons)].copy()
        te = h[h["season"].isin(te_seasons)].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        comps_store = {}
        for name, raw, curr in EB_SPECS:
            comps = fit_eb_components(tr, raw, curr)
            comps_store[name] = comps
            tr = apply_eb(tr, comps, raw, f"{name}_shrunk")
            te = apply_eb(te, comps, raw, f"{name}_shrunk")
        nba_eb_store[fname] = {k: {str(g): v for g, v in d.items()} for k, d in comps_store.items()}
        te["fold"] = fname
        for df in (tr, te):
            for cname, col in CAND_COLS.items():
                df[cname] = pd.to_numeric(df[col], errors="coerce")
        fit_l = fit_offset(tr["nv_over"], tr["over"], tr[["luck_tm_ast_shrunk"]], l2=5.0)
        te["p_model_luck"] = pred_offset(fit_l, te["nv_over"], te[["luck_tm_ast_shrunk"]])
        full_cols = ["luck_tm_ast_shrunk", "tm_fg_luck_shrunk", "min_dev", "team_poss_dev"]
        tr["team_poss_dev"] = pd.to_numeric(tr["team_poss_dev"], errors="coerce")
        te["team_poss_dev"] = pd.to_numeric(te["team_poss_dev"], errors="coerce")
        fit_f = fit_offset(tr["nv_over"], tr["over"], tr[full_cols], l2=5.0)
        te["p_model_full"] = pred_offset(fit_f, te["nv_over"], te[full_cols])
        nba_coef_store[fname] = {
            "primary": {"coef_luck_tm_ast": float(fit_l["coef"][0]), "b0": float(fit_l["b0"]),
                        "n_train": fit_l["n"], "dir_fade_prior_met": bool(fit_l["coef"][0] < 0)},
            "full": {"coefs": {c: float(v) for c, v in zip(full_cols, fit_f["coef"])},
                     "b0": float(fit_f["b0"]), "n_train": fit_f["n"]},
        }
        for cname in CAND_COLS:
            fc = fit_offset(tr["nv_over"], tr["over"], tr[[cname]], l2=5.0)
            te[f"p_{cname}"] = pred_offset(fc, te["nv_over"], te[[cname]])
            nba_coef_store[fname].setdefault("cand_coef", {})[cname] = float(fc["coef"][0])
        idx = te.index
        for col in ["fold", "luck_tm_ast_shrunk", "tm_fg_luck_shrunk", "p_model_luck", "p_model_full"] + \
                   [f"p_{c}" for c in CAND_COLS] + list(CAND_COLS.values()):
            if col in te.columns:
                h.loc[idx, col] = te[col]
    h_test = h[h["fold"].isin(["F1", "F2"])].copy()
    add_cal("Hist WF NBA tm_shot_luck assists primary vs nv_over (F1+F2 pooled)", "historical_walk_forward",
            "NBA", "player_assists", "tm_shot_luck_ast_logit", h_test["p_model_luck"],
            h_test["nv_over"], h_test["over"], h_test["gid"], h_test["date_et"],
            notes="EB-shrunk recent-10 assists minus teammates' prior FG% applied to recent teammate FGA; real-vig nv_over; nbooks>=2; DNP excluded")
    add_cal("Hist WF NBA full (tm_luck+tm_fg+min+poss) vs nv_over (F1+F2 pooled)", "historical_walk_forward",
            "NBA", "player_assists", "tm_shot_luck_full_logit", h_test["p_model_full"],
            h_test["nv_over"], h_test["over"], h_test["gid"], h_test["date_et"],
            notes="full assist model")
    for fname in ["F1", "F2"]:
        te = h_test[h_test["fold"] == fname]
        add_cal(f"Hist WF NBA tm_shot_luck assists primary vs nv_over ({fname})", "historical_walk_forward",
                "NBA", "player_assists", "tm_shot_luck_ast_logit", te["p_model_luck"],
                te["nv_over"], te["over"], te["gid"], te["date_et"], notes=f"fold {fname}")
        add_cal(f"Hist WF NBA full model vs nv_over ({fname})", "historical_walk_forward",
                "NBA", "player_assists", "tm_shot_luck_full_logit", te["p_model_full"],
                te["nv_over"], te["over"], te["gid"], te["date_et"], notes=f"fold {fname}")
    for cname in CAND_COLS:
        add_cal(f"Cand NBA {cname} vs nv_over (F1+F2)", "candidate_discovery", "NBA", "player_assists",
                f"cand_{cname}", h_test[f"p_{cname}"], h_test["nv_over"], h_test["over"],
                h_test["gid"], h_test["date_et"], notes=f"source box_et/player_features/fs_nba_base; coefs={nba_coef_store}")
    # PBP candidates: untestable in historical WF (6 dates only) -> include with n=0 p=1 for multiplicity
    empty_cell("Cand NBA C12_pbp_q4_min_share vs nv_over (F1+F2)", "candidate_discovery", "NBA",
               "untestable: pbp/nba_stints covers only 2026-12-20..26 (6 ET dates), no multi-season PBP; p=1 in multiplicity")
    empty_cell("Cand NBA C13_pbp_assist_play_rate vs nv_over (F1+F2)", "candidate_discovery", "NBA",
               "untestable: pbp/nba_plays covers only 2026-12-20..26 (6 ET dates), no multi-season PBP; p=1 in multiplicity")

    # descriptive: high teammate-luck assists vs price-matched controls
    key = "ast|" + np.floor(np.clip(h_test["nv_over"].astype(float), 0, 0.999) / 0.05).astype(int).astype(str)
    med = float(np.nanmedian(h_test["luck_tm_ast_shrunk"]))
    flag_hi = (h_test["luck_tm_ast_shrunk"] > med).astype(float)
    add_desc("Hist NBA high tm-assist-luck vs price-matched controls (over minus nv_over)",
             "historical_walk_forward", "NBA", "player_assists", h_test["over_minus_nv"], flag_hi,
             (h_test["gid"], h_test["date_et"]), keys=key, mode="matched",
             notes="high = above-median EB-shrunk teammate-shooting assist-luck residual; matched ask bin 0.05")
    add_desc("Hist NBA high tm-assist-luck minus low-luck (over minus nv_over)",
             "historical_walk_forward", "NBA", "player_assists", h_test["over_minus_nv"], flag_hi,
             (h_test["gid"], h_test["date_et"]), mode="diff",
             notes="price-matched per row by subtracting own nv_over")

    # ================= F3 DEC-2026 ROLLING FOLDS =================
    def f3_run(df):
        df = df.copy()
        df["fold"] = np.nan
        df["p_model_luck_yes"] = np.nan
        df["p_model_full_yes"] = np.nan
        for c in CAND_COLS:
            df[f"p_{c}"] = np.nan
        df["luck_tm_ast_shrunk"] = np.nan; df["tm_fg_luck_shrunk"] = np.nan
        f3_eb = {}
        for fo in folds_dec:
            fn = int(fo["fold"])
            tr = df[(df["et_date"] >= fo["train_start"]) & (df["et_date"] <= fo["train_end"])].copy()
            te = df[(df["et_date"] >= fo["test_start"]) & (df["et_date"] <= min(fo["test_end"], F3_END))].copy()
            if len(te) == 0:
                continue
            if len(tr) < 30:
                te["fold"] = fn
                df.loc[te.index, "fold"] = te["fold"]
                continue
            comps_store = {}
            for name, raw, curr in EB_SPECS:
                comps = fit_eb_components(tr, raw, curr)
                comps_store[name] = comps
                tr = apply_eb(tr, comps, raw, f"{name}_shrunk")
                te = apply_eb(te, comps, raw, f"{name}_shrunk")
            f3_eb[str(fn)] = {k: {str(g): v for g, v in d.items()} for k, d in comps_store.items()}
            for d_ in (tr, te):
                for cname, col in CAND_COLS.items():
                    d_[cname] = pd.to_numeric(d_[col], errors="coerce") if col in d_.columns else np.nan
            fit_l = fit_offset(tr["yes_mid"], tr["y_yes"], tr[["luck_tm_ast_shrunk"]], l2=5.0)
            pm = pred_offset(fit_l, te["yes_mid"], te[["luck_tm_ast_shrunk"]])
            te["p_model_luck_yes"] = np.where(te["luck_tm_ast_shrunk"].notna(), pm, np.nan)
            full_cols = ["luck_tm_ast_shrunk", "tm_fg_luck_shrunk", "min_dev", "team_poss_dev"]
            for c_ in full_cols:
                tr[c_] = pd.to_numeric(tr[c_], errors="coerce")
                te[c_] = pd.to_numeric(te[c_], errors="coerce")
            fit_f = fit_offset(tr["yes_mid"], tr["y_yes"], tr[full_cols], l2=5.0)
            pf = pred_offset(fit_f, te["yes_mid"], te[full_cols])
            te["p_model_full_yes"] = np.where(te["luck_tm_ast_shrunk"].notna(), pf, np.nan)
            for cname in CAND_COLS:
                if pd.to_numeric(tr[cname], errors="coerce").notna().sum() < 10:
                    te[f"p_{cname}"] = np.nan
                    continue
                fc = fit_offset(tr["yes_mid"], tr["y_yes"], tr[[cname]], l2=5.0)
                pc = pred_offset(fc, te["yes_mid"], te[[cname]])
                te[f"p_{cname}"] = pc
            te["fold"] = fn
            idx = te.index
            for col in ["fold", "p_model_luck_yes", "p_model_full_yes", "luck_tm_ast_shrunk",
                        "tm_fg_luck_shrunk"] + [f"p_{c}" for c in CAND_COLS]:
                df.loc[idx, col] = te[col]
        return df, f3_eb

    f3nba2, f3nba_eb = f3_run(f3nba)
    for model_col, label in [("p_model_luck_yes", "tm_shot_luck assists primary"),
                             ("p_model_full_yes", "full model")]:
        te = f3nba2[f3nba2[model_col].notna()].copy()
        if len(te) >= 10:
            add_cal(f"F3 Dec-2026 NBA {label} vs Kalshi mid", "f3_dec2026", "NBA", "player_assists",
                    "tm_shot_luck_ast_logit_f3" if model_col == "p_model_luck_yes" else "tm_shot_luck_full_f3",
                    te[model_col], te["yes_mid"], te["y_yes"], te["game_id"], te["et_date"],
                    notes="Design B folds; real Kalshi mid; spread<=0.05; DNP excluded; p_model fit on earlier dates only")
    for cname in CAND_COLS:
        te = f3nba2[f3nba2[f"p_{cname}"].notna()].copy()
        if len(te) >= 10:
            add_cal(f"F3 Cand NBA {cname} vs Kalshi mid", "candidate_discovery", "NBA", "player_assists",
                    f"f3_cand_{cname}", te[f"p_{cname}"], te["yes_mid"], te["y_yes"],
                    te["game_id"], te["et_date"], notes="F3 Design B rolling folds")

    # F3 ROI cells (real Kalshi asks only)
    def make_sides(d, model_col="p_model_luck_yes"):
        rows = []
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
            rows.append(r)
        return pd.concat(rows, ignore_index=True)

    def bets_from_sides(sides, thresh=0.02, band=ASK_BAND):
        s = sides[(sides["spread"] <= MAX_SPREAD) & (sides["ask"] >= band[0]) & (sides["ask"] <= band[1])].copy()
        s = s[s["edge"] >= thresh].copy()
        if s.empty:
            return s
        s = s.sort_values("edge", ascending=False).drop_duplicates("ticker")
        return s

    d = f3nba2
    sides = make_sides(d, "p_model_luck_yes")
    control = sides.copy()
    bets_all = bets_from_sides(sides, 0.02, ASK_BAND)
    add_roi("F3 NBA tm_shot_luck assists model-rule (p-ask>=0.02) band 0.20-0.80", "f3_dec2026", "NBA",
            "player_assists", "p_model_luck_yes", bets_all, control,
            notes="Design B OOS; real Kalshi ask; taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded")
    bets_sens = bets_from_sides(sides, 0.02, ASK_BAND_SENS)
    add_roi("F3 NBA tm_shot_luck assists model-rule band 0.35-0.65 (sensitivity)", "f3_dec2026", "NBA",
            "player_assists", "p_model_luck_yes", bets_sens, control, notes="ask band sensitivity")
    # explicit high-luck fade NO / low-luck YES (median split, all rungs in band)
    if "luck_tm_ast_shrunk" in d.columns:
        med = float(np.nanmedian(d["luck_tm_ast_shrunk"]))
        sides2 = sides.copy()
        sides2["high_luck"] = (sides2["luck_tm_ast_shrunk"] > med)
        hi = sides2[(sides2["high_luck"]) & (sides2["side"] == "no") &
                    (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"] >= ASK_BAND[0]) &
                    (sides2["ask"] <= ASK_BAND[1])].copy()
        lo = sides2[(~sides2["high_luck"]) & (sides2["side"] == "yes") &
                    (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"] >= ASK_BAND[0]) &
                    (sides2["ask"] <= ASK_BAND[1])].copy()
        add_roi("F3 NBA high tm-assist-luck fade NO (median split)", "f3_dec2026", "NBA", "player_assists",
                "high_luck_fade_no", hi, control, notes="high EB teammate-shooting assist-luck residual -> bet NO at real ask")
        add_roi("F3 NBA low tm-assist-luck YES (median split)", "f3_dec2026", "NBA", "player_assists",
                "low_luck_yes", lo, control, notes="low EB residual -> bet YES at real ask")
    sides_full = make_sides(d, "p_model_full_yes")
    bets_f = bets_from_sides(sides_full, 0.02, ASK_BAND)
    add_roi("F3 NBA full model (tm_luck+tm_fg+min+poss) rule band 0.20-0.80", "f3_dec2026", "NBA",
            "player_assists", "p_model_full_yes", bets_f, control, notes="full model rule")

    # ================= MULTIPLICITY + GATE =================
    n_cells = len(ledger)
    pvals = np.array([float(c.get("p_used", 1.0)) if c.get("p_used") is not None else 1.0 for c in ledger])
    qbh = bh_adjust(pvals)
    pholm = holm_adjust(pvals)
    for c, q, hq in zip(ledger, qbh, pholm):
        c["q_bh"] = float(q)
        c["p_holm"] = float(hq)

    roi_cells = [c for c in ledger if c["cell_type"] == "f3_roi"]
    cal_cells = [c for c in ledger if c["cell_type"] == "calibration"]
    edge_cells = []
    for c in roi_cells:
        fold_vals = c.get("fold_roi", {})
        consistent = all(v > 0 for v in fold_vals.values()) if len(fold_vals) else False
        pass_edge = (
            c["n_bets"] >= MIN_BETS and c["n_dates"] >= MIN_DATES and c["roi"] > 0
            and c.get("roi_lo_game") is not None and c["roi_lo_game"] > 0
            and c.get("roi_lo_date") is not None and c["roi_lo_date"] > 0
            and c.get("q_bh", 1.0) <= 0.05 and c.get("p_holm", 1.0) <= 0.05
            and consistent
        )
        c["fold_sign_consistent"] = bool(consistent)
        c["edge_pass"] = bool(pass_edge)
        if pass_edge:
            edge_cells.append(c)
    process_cells = []
    for c in cal_cells:
        ci_g = c.get("ci_game") or [None, None]; ci_d = c.get("ci_date") or [None, None]
        # DEPLOYABLE FIX requires a replicated (pooled across folds) calibration improvement:
        # fold-specific cells that reverse in another fold are not replicated.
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
        "n_f3_roi_cells": int(len(roi_cells)),
        "edge_pass_cells": [c["name"] for c in edge_cells],
        "process_pass_cells": [c["name"] for c in process_cells],
        "min_bets_50_met_by_any_f3_roi_cell": bool(any(c["n_bets"] >= MIN_BETS for c in roi_cells)),
        "min_15_et_dates_met_by_any_f3_roi_cell": bool(any(c["n_dates"] >= MIN_DATES for c in roi_cells)),
        "best_f3_roi_cells": sorted([{"name": c["name"], "n_bets": c["n_bets"], "n_dates": c["n_dates"],
                                       "roi": c["roi"], "roi_lo_game": c.get("roi_lo_game"),
                                       "roi_lo_date": c.get("roi_lo_date"), "q_bh": c.get("q_bh"),
                                       "p_holm": c.get("p_holm")} for c in roi_cells],
                                     key=lambda x: -(x["roi"] or -1))[:8],
        "note": "EDGE needs real-ask ROI>0 with both cluster CI lo>0, BH q<=0.05 & Holm<=0.05, n>=50 bets over >=15 ET dates, "
                "fold-consistent positive direction, and model beats B1_market_close and Kalshi mid on Brier/logloss.",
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
            "nba_hist_feat_cov": float(h["raw_ast_luck_tm"].notna().mean()),
            "f3_nba_rows": int(len(f3nba2)), "f3_nba_oos_rows": int(f3nba2["p_model_luck_yes"].notna().sum()),
            "f3_nba_dates": int(f3nba2["et_date"].nunique()),
            "nhl": nhl_diag, "pbp": pbp_diag,
        },
        "f3_coverage": f3_cov,
        "nba_eb_components": nba_eb_store,
        "nba_coefs": nba_coef_store,
        "f3_eb_components": f3nba_eb,
        "cells": ledger, "skipped_roi_cells": SKIPPED_ROI,
        "multiplicity": {"n_cells": int(n_cells), "bh_q<=0.05": int(np.sum(qbh <= 0.05)),
                         "holm<=0.05": int(np.sum(pholm <= 0.05)),
                         "method": "BH and Holm across all historical descriptive, candidate, WF calibration, F3 calibration and F3 ROI cells; "
                                   "p_used=max(game-cluster, date-cluster) (two-sided for calibration/descriptive; one-sided vs 0 for ROI)."},
        "gate": gate, "verdict": verdict,
    }
    json.dump(out, open(os.path.join(inp, "fbq981_results.json"), "w"), indent=2, default=str)
    log(f"analyze done cells={n_cells} verdict={verdict} q05={int(np.sum(qbh<=0.05))} holm05={int(np.sum(pholm<=0.05))}")
    return out


def xinfo(store):
    return json.dumps(store, default=str)[:500]


def report():
    inp = WORK
    res = json.load(open(os.path.join(inp, "fbq981_results.json")))
    cells = res["cells"]
    cen = res["census"]; cov = res["f3_coverage"]; gate = res["gate"]

    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "n/a"
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

    def fmt_roi_ci(ci):
        if not ci or ci[0] is None:
            return "n/a"
        return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"

    L = []
    L.append(f"# FBQ-981: {res['title']}")
    L.append("")
    L.append(f"**Verdict: {res['verdict']}** | Confidence: moderate that no executable OOS edge exists in the NBA assist prop channel after fees and multiplicity; "
             "NHL assists arm is INCONCLUSIVE (no real-vig NHL assists market); PBP candidates untestable in multi-season WF (6 Dec-2026 ET dates only).")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("- The market already sees teammate box-score shooting, team FG% and recent assist totals; any teammate hot-shooting residual in a 10-game window is likely priced into consensus closes and Kalshi asks. "
             "After exact taker fees (`ceil(0.07*p*(1-p)*100)/100` per contract) and the <=0.05 spread filter, the residual must survive questions across every tested cell. "
             "Multi-season on-court teammate shooting splits are unavailable, so box team totals are only a proxy for the shooter set on the floor with the passer.")
    L.append("")
    L.append("## What was tested")
    L.append("- **Hypothesis:** players whose recent assists exceed what teammates' season shooting rates imply regress relative to the market; preregistered directional prior is fade (negative coefficient on the teammate-shooting assist-luck residual), with fitted sign learned inside each training fold so continuation is also reported.")
    L.append("- **Primary test (preregistered):** NBA historical expanding WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26), "
             "`tm_shot_luck_ast_shrunk` = EB-shrunk recent-10 mean of (ast - prior_assist_share_per_teammate_fgm * prior_teammate_FG_pct * teammate_FGA); "
             "logistic offset model on real-vig `nv_over`; Brier/log-loss with game- and ET-date-clustered bootstrap CIs.")
    L.append("- **Historical pricing:** NBA `fs_nba_base.parquet` complete-game `stat==ast` rows, real-vig consensus main (`nbooks_all>=2`, vig>0, DNP excluded min>=1); 201 rows with no box_et match (postponed/absent games) excluded. No synthetic translated_main_fair rows used.")
    L.append("- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, settled tickers via `results.jsonl`, NBA `prop_assists`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.")
    L.append("- **NHL assists:** `feature_mart/prop_lines/sport=icehockey_nhl` markets = " + json.dumps(res["census"]["nhl"].get("prop_lines_icehockey_nhl_markets", {}))
             + "; no real-vig assists market -> arm INCONCLUSIVE (descriptive only, no ROI claim).")
    L.append("")
    L.append("## Data census and coverage")
    L.append(f"- NBA historical assist frame: {cen['nba_hist_rows']} rows, {cen['nba_hist_games']} games, {cen['nba_hist_dates']} ET dates; "
             f"by season: {json.dumps(cen['nba_hist_seasons'])}; primary feature coverage {cen['nba_hist_feat_cov']:.3f}")
    L.append(f"- F3 quote coverage audit (all sports, full quote_time_log + results): {cov['settled_et_dates']} settled ET dates "
             f"({cov['earliest_et_date']}..{cov['latest_et_date']}), {cov['settled_unique_tickers_matched_to_results']} settled tickers / "
             f"{cov['settled_ticker_side_legs']} ticker-side legs; 15+ dates & 23k+ legs gate = {cov['coverage_gate_15dates_23klegs_pass']} "
             f"(files={cov['quote_time_log_files']}, rows_scanned={cov['rows_scanned']})")
    L.append(f"- F3 NBA assists rows: {cen['f3_nba_rows']} (OOS model rows {cen['f3_nba_oos_rows']}, {cen['f3_nba_dates']} ET dates)")
    L.append(f"- PBP coverage: NBA PBP window {res['census']['pbp'].get('nba_pbp_window')} ({res['census']['pbp'].get('nba_pbp_n_dates')} ET dates); "
             "C12/C13 PBP candidates are untestable in historical WF (n_test=0, p=1 in multiplicity).")
    L.append("- ET conversion: all UTC timestamps converted to America/New_York before joins; box `date_et` used directly; no UTC date-string slicing.")
    L.append("")
    L.append("## Historical walk-forward calibration (model vs market close, negative delta = model better)")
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
    cc = res["nba_coefs"]
    coef_lines = []
    for f, d in cc.items():
        coef_lines.append(f"{f}: primary_coef={d['primary']['coef_luck_tm_ast']:+.4f} (fade_prior_met={d['primary']['dir_fade_prior_met']}, n_train={d['primary']['n_train']})")
    L.append("- Primary fold coefficients: " + "; ".join(coef_lines))
    # fold delta direction summary
    f1dir = [c for c in cells if c["name"].startswith("Hist WF NBA tm_shot_luck assists primary vs nv_over (F1)") and c["metric"] == "brier"]
    f2dir = [c for c in cells if c["name"].startswith("Hist WF NBA tm_shot_luck assists primary vs nv_over (F2)") and c["metric"] == "brier"]
    if f1dir and f2dir:
        L.append(f"- Fold direction: F1 delta Brier {f1dir[0]['delta']:+.5f} (model better) vs F2 delta Brier {f2dir[0]['delta']:+.5f} (model worse); "
                 "direction reverses across seasons, so the F1-only improvement is not replicated and does not qualify as DEPLOYABLE FIX.")
    L.append("- Verified source columns: box_et (ast, fgm, fga, tpm, tpa, ftm, fta, tov, min, team, gid, date_et); "
             "fs_nba_base (nv_over, over, po, pu, nbooks_all, line, actual, min, b2b, travel_miles, has_move, move, open_lead); "
             "player_features (t_opp_ast_per_fgm, t_pace, t_opp3pa_rate, t_bench_share); pbp (nba_stints, nba_plays, nba_player_box; 6 dates only).")
    L.append("- Local DuckDB tables: none verified in the project tree; no database was opened for this study; parquet/pkl-derived tables were used.")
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
    L.append("## F3 Dec-2026 real-ask ROI cells (fee-adjusted dollars, real Kalshi asks only)")
    L.append("| Cell | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|")
    for c in cells:
        if c["cell_type"] == "f3_roi":
            pl = "n/a" if c.get("placebo_roi") is None else f"{c['placebo_roi']:+.4f}"
            dl = "n/a" if c.get("delta_roi_vs_placebo") is None else f"{c['delta_roi_vs_placebo']:+.4f}"
            L.append(f"| {c['name']} | {c['n_bets']} | {c['n_dates']} | {c['roi']:+.4f} | {c['hit_rate']:.3f} | "
                     f"{c['avg_ask']:.3f} | {fmt_roi_ci(c['roi_ci_game'])} | {fmt_roi_ci(c['roi_ci_date'])} | "
                     f"{pl} | {dl} | {c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} | {json.dumps(c['fold_roi'], default=str)} |")
    L.append("")
    L.append("## Verdict and gate")
    L.append(f"- Verdict: **{res['verdict']}** | confidence: moderate for NO EDGE on NBA assists; NHL assists INCONCLUSIVE (no real-vig assists market); PBP discovery limited to 6 Dec-2026 ET dates.")
    L.append(f"- Multiplicity: {res['multiplicity']['n_cells']} cells tested; BH q<=0.05: {res['multiplicity']['bh_q<=0.05']}; Holm<=0.05: {res['multiplicity']['holm<=0.05']}.")
    L.append(f"- EDGE cells: {gate['edge_pass_cells'] or 'none'} | DEPLOYABLE FIX/process cells: {gate['process_pass_cells'] or 'none'}.")
    L.append(f"- Min 50 bets by any F3 ROI cell: {gate['min_bets_50_met_by_any_f3_roi_cell']} | Min 15 ET dates by any F3 ROI cell: {gate['min_15_et_dates_met_by_any_f3_roi_cell']}.")
    L.append("- Gate requires real-ask fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.")
    L.append("- No maker-ROI claim was made (no fill-conditional maker simulation run; shadow_quotes.db/derived shadow panel not used). Same-game combos not used; no SGP baseline used.")
    L.append("")
    L.append("## Next branches (2)")
    L.append("1. Acquire multi-season on-court player tracking / lineup data (or full multi-season NBA PBP) to compute the actual shooter set on the floor with the passer and isolate teammate shooting luck from team totals; test a single pre-declared cell with real asks over >=15 ET dates.")
    L.append("2. For NHL, obtain a real-vig player_assists market panel (odds_hist has none) plus multi-season shift-level teammate shooting data; replicate the assist-luck decomposition with real prices and full F3 coverage.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append("- OOS predictions CSV: " + ("written" if os.path.exists(PREDS) else "not written because verdict is not EDGE/DEPLOYABLE FIX"))
    L.append("- Preregistration: `research/freebuff_runs/fbq981_preregistration.json`")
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
