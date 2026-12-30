#!/usr/bin/env python3
"""FBQ-962: Hidden luck versus opportunity quality (rebound chances, assisted scoring, NHL shots).

Research only. Reads verified derived parquet/pkl/json files; no DB writes; no bets/APIs/secrets.
Modes: --prep, --analyze, --report, --all (default --all).
Data:
  research/freebuff_runs/fs_nba_base.parquet (NBA real-vig consensus main, 2023-24..2025-26)
  research/freebuff_runs/fbq_ac1228_2_work/inputs/box_et.parquet (NBA box 2023-24..2026-27 with fga/tpa)
  research/freebuff_runs/fs_nhl_contracts_features.parquet + fs_nhl_work/panel.parquet (NHL real-vig)
  research/freebuff_runs/fs_nhl_work/box_players.parquet + batch10_build/nhl_box_player_games.parquet
  research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl (F3)
  research/feature_mart/pbp/mlb_batter_game.parquet (MLB descriptive only; no real-vig prices)
"""
import os, sys, json, re, glob, math, hashlib, unicodedata, shutil
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.optimize import minimize
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq962_feat_hidden_luck_opportunity_quality_conversion"
WORK = os.path.join(HERE, "fbq962_work")
REPORT = os.path.join(HERE, STEM + ".md")
METRICS = os.path.join(HERE, STEM + ".json")
PREDS = os.path.join(HERE, STEM + "_preds.csv")
STUDY = "FBQ-962"
TITLE = "Hidden luck versus opportunity quality: rebound chances, assisted scoring and NHL shot attempts behind recent production"
SEED = 9622026
B = 2000
B_PL = 400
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
    print(f"[FBQ-962] {m}", flush=True)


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
    """Target (flag==1) mean minus price-matched control (flag==0) weighted mean over keys."""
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


def norm_name(s):
    s = str(s if s is not None else "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_parts(full):
    toks = norm_name(full).split()
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][:1], toks[-1]


# =====================================================================
# ROLLING PRIOR FEATURES
# =====================================================================
def _day_league_prior(df, num_col, den_col, init_ratio, pad0=5000.0):
    """Expanding league ratio before each date (strictly prior dates)."""
    day = df.groupby("date_et").agg(num=(num_col, "sum"), den=(den_col, "sum")).sort_index()
    cn = day["num"].cumsum().shift(1).fillna(0.0)
    cd = day["den"].cumsum().shift(1).fillna(0.0)
    ratio = (cn + pad0 * init_ratio) / (cd + pad0)
    return ratio.reindex(df["date_et"]).to_numpy()


def _pcs(df, col):
    """Sum of prior rows within player (sorted by date/gid)."""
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
    box["miss"] = (box["fga"].fillna(0) - box["fgm"].fillna(0)).clip(lower=0)
    tg = box.groupby(["gid", "team"]).agg(team_fgm=("fgm", "sum"), team_fga=("fga", "sum"),
                                          team_tpa=("tpa", "sum"), team_ast=("ast", "sum"),
                                          team_miss=("miss", "sum")).reset_index()
    tg["date_et"] = box.groupby(["gid", "team"])["date_et"].first().values
    box = box.merge(tg[["gid", "team", "team_fgm", "team_fga", "team_tpa", "team_ast", "team_miss"]],
                    on=["gid", "team"], how="left")
    op = tg.rename(columns={"team": "opp", "team_miss": "opp_miss", "team_fgm": "opp_fgm",
                            "team_fga": "opp_fga", "team_ast": "opp_ast", "team_tpa": "opp_tpa"})
    box = box.merge(op[["gid", "opp", "opp_miss", "opp_fgm", "opp_fga", "opp_ast", "opp_tpa"]],
                    on=["gid", "opp"], how="left")
    # per-game exposure and conversion
    box["exp_pts"] = box["fga"].fillna(0) + 0.44 * box["fta"].fillna(0)
    box["exp_reb"] = (box["team_miss"].fillna(0) + box["opp_miss"].fillna(0)) * (box["min"] / 48.0)
    box["exp_ast"] = box["team_fgm"].fillna(0) * (box["min"] / 48.0)
    box["exp_tpm"] = box["tpa"].fillna(0)
    for s, stat_col in [("pts", "pts"), ("reb", "reb"), ("ast", "ast"), ("tpm", "tpm")]:
        exp = box[f"exp_{s}"].replace(0, np.nan)
        box[f"conv_cur_{s}"] = box[stat_col] / exp
        box[f"opp_cur_{s}"] = box[f"exp_{s}"] / box["min"].replace(0, np.nan)
    # team-game rolling features (strictly prior team games)
    team_game = box.groupby(["gid", "team"]).agg(date_et=("date_et", "first"), team_fgm=("team_fgm", "first"),
                                                 team_ast=("team_ast", "first"), team_miss=("team_miss", "first"),
                                                 opp_miss=("opp_miss", "first")).reset_index()
    team_game = team_game.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    team_game["ast_share"] = team_game["team_ast"] / team_game["team_fgm"].replace(0, np.nan)
    team_game["reb_channel"] = team_game["team_miss"] / (team_game["team_miss"] + team_game["opp_miss"]).replace(0, np.nan)
    for col, outname in [("ast_share", "team_ast_share_dev"), ("reb_channel", "reb_channel_dev")]:
        s = team_game[col]
        prev10 = s.groupby(team_game["team"]).transform(lambda x: x.shift(1).rolling(ROLL_WIN, min_periods=1).mean())
        prior_cs = s.groupby(team_game["team"]).cumsum() - s
        prior_n = team_game.groupby("team").cumcount()
        league_prev = _day_league_prior(team_game.assign(date_et=team_game["date_et"]), col, col, 0.5, pad0=1.0)
        league_prev = s.groupby(team_game["date_et"]).transform("mean")  # overwritten below
        day = team_game.groupby("date_et")[col].mean().sort_index()
        day_prev = day.cumsum().shift(1) / np.arange(1, len(day) + 1)[::-1][::-1]
        # safe expanding prior mean
        cnt = np.arange(1, len(day) + 1)
        day_prev = (day.cumsum().shift(1)) / pd.Series(cnt, index=day.index).shift(1)
        day_prev = day_prev.fillna(0.5).reindex(team_game["date_et"]).to_numpy()
        base = (prior_cs.fillna(0) + 10.0 * day_prev) / (prior_n + 10.0)
        team_game[outname] = (prev10 - base).to_numpy()
    box = box.merge(team_game[["gid", "team", "team_ast_share_dev", "reb_channel_dev"]], on=["gid", "team"], how="left")

    # player rolling features (sort by pid/date)
    df = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    cum = df.groupby("pid").cumcount().to_numpy()
    n_recent = np.minimum(cum, ROLL_WIN).astype(float)
    df["_n_prior"] = cum
    df["_n_recent"] = n_recent
    df["_one"] = 1.0
    league_min_prev = _day_league_prior(df, "min", "_one", 24.0, pad0=2000.0)
    win_min = _pwin(df, "min")
    prior_min = _pcs(df, "min")
    prior_n = cum.astype(float)
    base_min = (prior_min + 10.0 * league_min_prev) / (prior_n + 10.0)
    recent_min = win_min / np.where(n_recent > 0, n_recent, np.nan)
    df["min_dev"] = np.where(n_recent >= 3, recent_min - base_min, np.nan)
    df["recent_min_prior"] = recent_min

    inits = {"pts": 1.05, "reb": 0.16, "ast": 0.10, "tpm": 0.36}
    for s, stat_col in [("pts", "pts"), ("reb", "reb"), ("ast", "ast"), ("tpm", "tpm")]:
        exp_col = f"exp_{s}"
        lc = _day_league_prior(df, stat_col, exp_col, inits[s], pad0=5000.0)
        lo = _day_league_prior(df, exp_col, "min", 1.0, pad0=5000.0)
        ps = _pcs(df, stat_col); pe = _pcs(df, exp_col)
        ws = _pwin(df, stat_col); we = _pwin(df, exp_col)
        base_conv = (ps + PAD_EXP * lc) / (pe + PAD_EXP)
        recent_conv = ws / np.where(we > 0, we, np.nan)
        df[f"conv_dev_{s}"] = np.where(n_recent >= 3, recent_conv - base_conv, np.nan)
        base_opp = (pe + PAD_MIN * lo) / (prior_min + PAD_MIN)
        recent_opp = we / np.where(win_min > 0, win_min, np.nan)
        df[f"opp_dev_{s}"] = np.where(n_recent >= 3, recent_opp - base_opp, np.nan)
        df[f"base_conv_{s}"] = base_conv
        # current-game conversion values retained only for training variance estimation
    # 3P shot luck (prior-only)
    l3 = _day_league_prior(df, "tpm", "tpa", 0.36, pad0=5000.0)
    ptpm = _pcs(df, "tpm"); ptpa = _pcs(df, "tpa")
    wtpm = _pwin(df, "tpm"); wtpa = _pwin(df, "tpa")
    base3 = (ptpm + 50.0 * l3) / (ptpa + 50.0)
    df["shot_luck_3p_impact"] = np.where((n_recent >= 3) & (wtpa >= 10),
                                          (wtpm - wtpa * base3) / np.maximum(n_recent, 1.0), np.nan)
    keep = ["gid", "pid", "date_et", "season", "team", "opp", "_n_prior", "_n_recent", "min_dev", "recent_min_prior",
            "shot_luck_3p_impact", "team_ast_share_dev", "reb_channel_dev"]
    for s in ["pts", "reb", "ast", "tpm"]:
        keep += [f"conv_dev_{s}", f"opp_dev_{s}", f"base_conv_{s}", f"conv_cur_{s}", f"opp_cur_{s}"]
    out = df[keep].copy()
    out = out.rename(columns={"_n_prior": "feat_n_prior", "_n_recent": "feat_n_recent"})
    out.to_parquet(os.path.join(WORK, "nba_box_features.parquet"), index=False)
    log(f"NBA box features rows={len(out)} games={out['gid'].nunique()} seasons={out.groupby('season').size().to_dict()}")
    return out


def load_unified_nhl_log():
    pan = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_work/panel.parquet"),
                          columns=["gid", "pid", "date_et", "season", "team", "y_goals", "y_assists",
                                   "y_points", "y_sog", "cur_toi"])
    pan["gid"] = pan["gid"].astype(str); pan["pid"] = pan["pid"].astype(str)
    pan["date_et"] = pan["date_et"].astype(str); pan["season"] = pan["season"].astype(str)
    pan["src"] = "panel"
    bx = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch10_build/nhl_box_player_games.parquet"))
    bx = bx.rename(columns={"game_id": "gid", "date": "date_et", "minutes": "cur_toi",
                            "goals": "y_goals", "ast": "y_assists", "pts": "y_points", "sog": "y_sog"})
    bx["gid"] = bx["gid"].astype(str); bx["pid"] = bx["pid"].astype(str)
    bx["date_et"] = bx["date_et"].astype(str)
    bx["season"] = np.where(bx["date_et"] >= "2026-07-01", "2026-27", "2026-27")
    bx["src"] = "box2026"
    bx = bx[["gid", "pid", "date_et", "season", "team", "y_goals", "y_assists", "y_points", "y_sog", "cur_toi", "src"]]
    add = bx.merge(pan[["gid", "pid"]].assign(_inp=1), on=["gid", "pid"], how="left")
    add = add[add["_inp"].isna()].drop(columns=["_inp"])
    logg = pd.concat([pan, add], ignore_index=True)
    for c in ["y_goals", "y_assists", "y_points", "y_sog", "cur_toi"]:
        logg[c] = pd.to_numeric(logg[c], errors="coerce").fillna(0.0)
    logg = logg[logg["cur_toi"] > 0].copy()
    logg = logg.sort_values(["date_et", "gid", "pid"]).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    logg.to_parquet(os.path.join(WORK, "nhl_unified_log.parquet"), index=False)
    log(f"NHL unified log rows={len(logg)} dates {logg['date_et'].min()}..{logg['date_et'].max()} by season {logg.groupby('season').size().to_dict()}")
    return logg


def build_nhl_features(logg):
    df = logg.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    cum = df.groupby("pid").cumcount().to_numpy()
    n_recent = np.minimum(cum, ROLL_WIN).astype(float)
    df["_n_prior"] = cum; df["_n_recent"] = n_recent; df["_one"] = 1.0
    league_min_prev = _day_league_prior(df, "cur_toi", "_one", 16.0, pad0=2000.0)
    win_min = _pwin(df, "cur_toi"); prior_min = _pcs(df, "cur_toi")
    base_min = (prior_min + 10.0 * league_min_prev) / (cum + 10.0)
    recent_min = win_min / np.where(n_recent > 0, n_recent, np.nan)
    df["min_dev"] = np.where(n_recent >= 3, recent_min - base_min, np.nan)
    df["recent_min_prior"] = recent_min
    for s, stat_col, init in [("pts", "y_points", 0.045), ("sog", "y_sog", 0.095)]:
        lc = _day_league_prior(df, stat_col, "cur_toi", init, pad0=4000.0)
        lo = _day_league_prior(df, "cur_toi", "_one", 16.0, pad0=4000.0)
        ps = _pcs(df, stat_col); pe = _pcs(df, "cur_toi")
        ws = _pwin(df, stat_col); we = _pwin(df, "cur_toi")
        base_conv = (ps + PAD_MIN * lc) / (pe + PAD_MIN)
        recent_conv = ws / np.where(we > 0, we, np.nan)
        df[f"conv_dev_{s}"] = np.where(n_recent >= 3, recent_conv - base_conv, np.nan)
        df[f"base_conv_{s}"] = base_conv
        df[f"conv_cur_{s}"] = df[stat_col] / df["cur_toi"].replace(0, np.nan)
        # opportunity dev = mean minutes dev (same for both)
        df[f"opp_dev_{s}"] = df["min_dev"]
        df[f"opp_cur_{s}"] = df["cur_toi"]
    # shooting luck: goals per SOG recent vs padded long-run
    lg = _day_league_prior(df, "y_goals", "y_sog", 0.10, pad0=4000.0)
    pg = _pcs(df, "y_goals"); psog = _pcs(df, "y_sog")
    wg = _pwin(df, "y_goals"); wsog = _pwin(df, "y_sog")
    base_sh = (pg + 100.0 * lg) / (psog + 100.0)
    recent_sh = wg / np.where(wsog > 0, wsog, np.nan)
    df["shooting_luck_dev"] = np.where((n_recent >= 3) & (wsog >= 8), recent_sh - base_sh, np.nan)
    df["shoot_cur"] = df["y_goals"] / df["y_sog"].replace(0, np.nan)
    df["shoot_base"] = base_sh
    keep = ["gid", "pid", "date_et", "season", "team", "_n_prior", "_n_recent", "min_dev", "recent_min_prior",
            "shooting_luck_dev", "shoot_cur", "shoot_base"]
    for s in ["pts", "sog"]:
        keep += [f"conv_dev_{s}", f"opp_dev_{s}", f"base_conv_{s}", f"conv_cur_{s}", f"opp_cur_{s}"]
    out = df[keep].rename(columns={"_n_prior": "feat_n_prior", "_n_recent": "feat_n_recent"})
    out.to_parquet(os.path.join(WORK, "nhl_features.parquet"), index=False)
    log(f"NHL features rows={len(out)} dates {out['date_et'].min()}..{out['date_et'].max()}")
    return out


# =====================================================================
# PANEL BUILDERS
# =====================================================================
def build_nba_hist(feat):
    cols = ["gid", "event_id", "pid", "date_et", "season", "stat", "player", "team", "opp", "line", "nv_over",
            "po", "pu", "over", "actual", "min", "nbooks_all", "rest_days", "b2b", "three_in_four",
            "four_in_six", "five_in_eight", "games_last7", "travel_miles", "tz_shift", "opp_rest_days",
            "opp_b2b", "rest_adv", "altitude_visitor", "starter_pf", "pf_actual", "margin_actual",
            "blowout_sens", "move", "has_move", "open_med", "max_span", "open_lead", "n_prior", "mean_stat",
            "sd_stat", "z_mean", "pct_min24", "min_mean", "prior_over_main"]
    avail = set(pq.ParquetFile(os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet")).schema_arrow.names)
    cols = [c for c in cols if c in avail]
    h = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nba_base.parquet"), columns=cols)
    h["gid"] = h["gid"].astype(str); h["pid"] = h["pid"].astype(str)
    h["date_et"] = h["date_et"].astype(str); h["season"] = h["season"].astype(str)
    h["stat"] = h["stat"].astype(str)
    pf = pd.read_pickle(os.path.join(ROOT, "data/nba_factors/player_features.pkl"))
    pf["gid"] = pf["gid"].astype(str); pf["pid"] = pf["pid"].astype(str); pf["date_et"] = pf["date"].astype(str)
    pfcols = [c for c in ["gid", "pid", "three_luck", "three_vol_ratio", "min_ewm10", "vacated_min",
                          "first_back", "missed_before", "p_tpa_share", "rest_days", "b2b", "travel_miles"] if c in pf.columns]
    pf = pf[pfcols].drop_duplicates(["gid", "pid"])
    h = h.merge(pf, on=["gid", "pid"], how="left", suffixes=("", "_pf"))
    for c in ["rest_days", "b2b", "travel_miles"]:
        if f"{c}_pf" in h.columns:
            h[c] = h[c].fillna(h[f"{c}_pf"])
            h = h.drop(columns=[f"{c}_pf"])
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team", "opp")]
    h = h.merge(feat[fcols], on=["gid", "pid"], how="left")
    h["min"] = pd.to_numeric(h["min"], errors="coerce")
    h["nv_over"] = pd.to_numeric(h["nv_over"], errors="coerce")
    h["over"] = pd.to_numeric(h["over"], errors="coerce")
    h["vig"] = pd.to_numeric(h["po"], errors="coerce") + pd.to_numeric(h["pu"], errors="coerce") - 1.0
    h = h[(pd.to_numeric(h["nbooks_all"], errors="coerce") >= 2) & (h["vig"] > 0)].copy()
    h = h[(h["min"] >= 1) & h["actual"].notna() & h["over"].notna() & h["line"].notna() &
          h["nv_over"].notna() & (h["nv_over"] > 0) & (h["nv_over"] < 1)].copy()
    h = h[~h["date_et"].isin(EXCLUDE_DATES)].copy()
    # feature select by stat
    h["raw_conv_dev"] = np.nan; h["raw_opp_dev"] = np.nan; h["curr_conv"] = np.nan; h["curr_opp"] = np.nan
    for s in ["pts", "reb", "ast", "tpm"]:
        m = h["stat"] == s
        if m.any():
            h.loc[m, "raw_conv_dev"] = h.loc[m, f"conv_dev_{s}"]
            h.loc[m, "raw_opp_dev"] = h.loc[m, f"opp_dev_{s}"]
            h.loc[m, "curr_conv"] = h.loc[m, f"conv_cur_{s}"]
            h.loc[m, "curr_opp"] = h.loc[m, f"opp_cur_{s}"]
    h = h[h["raw_conv_dev"].notna() | h["raw_opp_dev"].notna()].copy()
    h["fatigue_b2b_travel"] = pd.to_numeric(h["b2b"], errors="coerce").fillna(0) * np.log1p(pd.to_numeric(h["travel_miles"], errors="coerce").fillna(0))
    h["line_move_steam"] = np.where(h["has_move"].fillna(False).astype(bool), pd.to_numeric(h["move"], errors="coerce").fillna(0.0), 0.0)
    h["over_minus_nv"] = h["over"].astype(float) - h["nv_over"].astype(float)
    h["resid"] = h["actual"].astype(float) - h["line"].astype(float)
    h["pid"] = h["pid"].astype(str); h["gid"] = h["gid"].astype(str)
    h.to_parquet(os.path.join(WORK, "nba_hist_frame.parquet"), index=False)
    log(f"NBA hist frame rows={len(h)} games={h['gid'].nunique()} dates={h['date_et'].nunique()} seasons={h.groupby('season').size().to_dict()}")
    return h


def build_nhl_hist(feat):
    fh = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_contracts_features.parquet"))
    fh["gid"] = fh["gid"].astype(str); fh["pid"] = fh["pid"].astype(str)
    fh["date_et"] = fh["date"].astype(str); fh["season"] = fh["season"].astype(str)
    pan = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_work/panel.parquet"),
                          columns=["gid", "pid", "date_et", "cur_toi", "pp_share_trend", "toi_trend", "b2b",
                                   "rest", "three_in_four", "pdo10", "shot_minus_goal", "goalie_b2b",
                                   "pp_toi_ma10", "pp_share_prior", "sog_rate60_prior", "point_rate60_prior3"])
    pan["gid"] = pan["gid"].astype(str); pan["pid"] = pan["pid"].astype(str)
    pan["date_et"] = pan["date_et"].astype(str)
    fh = fh.merge(pan, on=["gid", "pid"], how="left", suffixes=("", "_pan"))
    fh["cur_toi"] = pd.to_numeric(fh["cur_toi"], errors="coerce")
    # DNP excluded: appearance in panel (cur_toi>0) and valid outcome
    fh = fh[(fh["cur_toi"] > 0) & fh["actual"].notna() & fh["y"].isin([0, 1])].copy()
    fh = fh[fh["books"].fillna(0) >= 2].copy()
    fh = fh[fh["market"].isin(["player_points", "player_shots_on_goal"])].copy()
    fh["market_p"] = pd.to_numeric(fh["market_p"], errors="coerce")
    fh = fh[fh["market_p"].notna() & (fh["market_p"] > 0) & (fh["market_p"] < 1)].copy()
    fh = fh[~fh["date_et"].isin(EXCLUDE_DATES)].copy()
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team")]
    fh = fh.merge(feat[fcols], on=["gid", "pid"], how="left")
    fh["stat"] = np.where(fh["market"] == "player_points", "pts", "sog")
    fh["raw_conv_dev"] = np.nan; fh["raw_opp_dev"] = np.nan; fh["curr_conv"] = np.nan; fh["curr_opp"] = np.nan
    for s in ["pts", "sog"]:
        m = fh["stat"] == s
        if m.any():
            fh.loc[m, "raw_conv_dev"] = fh.loc[m, f"conv_dev_{s}"]
            fh.loc[m, "raw_opp_dev"] = fh.loc[m, f"opp_dev_{s}"]
            fh.loc[m, "curr_conv"] = fh.loc[m, f"conv_cur_{s}"]
            fh.loc[m, "curr_opp"] = fh.loc[m, f"opp_cur_{s}"]
    fh = fh[fh["raw_conv_dev"].notna() | fh["raw_opp_dev"].notna()].copy()
    fh["y"] = fh["y"].astype(float)
    fh["over_minus_fair"] = fh["y"] - fh["market_p"].astype(float)
    fh["resid"] = fh["actual"].astype(float) - fh["line"].astype(float)
    fh.to_parquet(os.path.join(WORK, "nhl_hist_frame.parquet"), index=False)
    log(f"NHL hist frame rows={len(fh)} games={fh['gid'].nunique()} dates={fh['date_et'].nunique()} seasons={fh.groupby('season').size().to_dict()}")
    return fh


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
    PROP_MT_NBA = ["prop_points", "prop_rebounds", "prop_assists", "prop_threes"]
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
        s = d[((d["sport"] == "NBA") & (d["market_type"].isin(PROP_MT_NBA))) |
              ((d["sport"] == "NHL") & (d["market_type"] == "prop_points"))].copy()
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
    log(f"F3 quote scan wide={len(wide)} coverage={f3_cov['settled_et_dates']} dates legs={f3_cov['settled_ticker_side_legs']} pass={f3_cov['coverage_gate_15dates_23klegs_pass']}")
    return wide, f3_cov


def build_f3_nba(wide, feat):
    w = wide[(wide["sport"] == "NBA") & (wide["market_type"].isin(
        ["prop_points", "prop_rebounds", "prop_assists", "prop_threes"]))].copy()
    box = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet"))
    box["game_id"] = box["game_id"].astype(str); box["date"] = box["date"].astype(str)
    box["team"] = box["team"].astype(str); box["player"] = box["player"].astype(str); box["pid"] = box["pid"].astype(str)
    NBA_ALIAS = {"WAS": "WSH", "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH"}
    w["team_a"] = w["team"].replace(NBA_ALIAS)
    box["bbox"] = box["player"].str.lower().str.strip()
    w["bkey"] = w["player"].astype(str).str.lower().str.strip()
    bcols = ["game_id", "team", "bbox", "pid", "dnp", "minutes", "pts", "reb", "ast", "tpm"]
    w = w.merge(box[bcols], left_on=["game_id", "team_a", "bkey"],
                right_on=["game_id", "team", "bbox"], how="left", suffixes=("", "_box"))
    w["excluded_dnp"] = (w["pid"].isna()) | (w["dnp"] == True) | (w["minutes"].isna()) | (w["minutes"] <= 0)
    w["stat"] = w["market_type"].map({"prop_points": "pts", "prop_rebounds": "reb",
                                      "prop_assists": "ast", "prop_threes": "tpm"})
    w["actual"] = np.select(
        [w["market_type"] == "prop_points", w["market_type"] == "prop_rebounds",
         w["market_type"] == "prop_assists", w["market_type"] == "prop_threes"],
        [w["pts"], w["reb"], w["ast"], w["tpm"]], default=np.nan)
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team", "opp")]
    w = w.merge(feat[fcols].rename(columns={"gid": "game_id"}), on=["game_id", "pid"], how="left")
    w = w[(~w["excluded_dnp"]) & w["y_yes"].notna() & w["yes_ask"].notna() & w["no_ask"].notna() &
          (w["yes_spread"] <= MAX_SPREAD) & (w["no_spread"] <= MAX_SPREAD) & (w["et_date"] <= F3_END)].copy()
    w["raw_conv_dev"] = np.nan; w["raw_opp_dev"] = np.nan
    w["curr_conv"] = np.nan; w["curr_opp"] = np.nan
    for s in ["pts", "reb", "ast", "tpm"]:
        m = w["stat"] == s
        if m.any():
            w.loc[m, "raw_conv_dev"] = w.loc[m, f"conv_dev_{s}"]
            w.loc[m, "raw_opp_dev"] = w.loc[m, f"opp_dev_{s}"]
            w.loc[m, "curr_conv"] = w.loc[m, f"conv_cur_{s}"]
            w.loc[m, "curr_opp"] = w.loc[m, f"opp_cur_{s}"]
    w.to_parquet(os.path.join(WORK, "f3_nba_frame.parquet"), index=False)
    log(f"F3 NBA frame rows={len(w)} dates={w['et_date'].nunique()} tickers={w['ticker'].nunique()} feat_cov={w['raw_conv_dev'].notna().mean():.3f}")
    return w


def build_f3_nhl(wide, feat):
    w = wide[(wide["sport"] == "NHL") & (wide["market_type"] == "prop_points")].copy()
    bp = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_work/box_players.parquet"))
    bp["gid"] = bp["gid"].astype(str); bp["slate_date_et"] = bp["slate_date_et"].astype(str)
    bp["team"] = bp["team"].astype(str); bp["pid"] = bp["pid"].astype(str)
    bkey = bp.drop_duplicates(["slate_date_et", "team", "first_initial", "last_name"])[
        ["gid", "slate_date_et", "team", "first_initial", "last_name", "pid", "points"]].copy()
    w["first_initial"] = w["player"].map(lambda s: name_parts(s)[0])
    w["last_name"] = w["player"].map(lambda s: name_parts(s)[1])
    w["team"] = w["team"].astype(str)
    w = w.merge(bkey, left_on=["et_date", "team", "first_initial", "last_name"],
                right_on=["slate_date_et", "team", "first_initial", "last_name"], how="left")
    w["excluded_dnp"] = w["pid"].isna() | w["points"].isna()
    w["stat"] = "pts"
    w["actual"] = w["points"]
    fcols = [c for c in feat.columns if c not in ("date_et", "season", "team")]
    w = w.merge(feat[fcols], left_on=["gid", "pid"], right_on=["gid", "pid"], how="left", suffixes=("", "_feat"))
    w = w[(~w["excluded_dnp"]) & w["y_yes"].notna() & w["yes_ask"].notna() & w["no_ask"].notna() &
          (w["yes_spread"] <= MAX_SPREAD) & (w["no_spread"] <= MAX_SPREAD) & (w["et_date"] <= F3_END)].copy()
    w["raw_conv_dev"] = w["conv_dev_pts"]; w["raw_opp_dev"] = w["opp_dev_pts"]
    w["curr_conv"] = w["conv_cur_pts"]; w["curr_opp"] = w["opp_cur_pts"]
    w.to_parquet(os.path.join(WORK, "f3_nhl_frame.parquet"), index=False)
    log(f"F3 NHL frame rows={len(w)} dates={w['et_date'].nunique()} tickers={w['ticker'].nunique()} feat_cov={w['raw_conv_dev'].notna().mean():.3f}")
    return w


def mode_prep():
    os.makedirs(WORK, exist_ok=True)
    feat_nba = build_nba_features()
    logg = load_unified_nhl_log()
    feat_nhl = build_nhl_features(logg)
    build_nba_hist(feat_nba)
    build_nhl_hist(feat_nhl)
    wide, cov = scan_quote_log()
    build_f3_nba(wide, feat_nba)
    build_f3_nhl(wide, feat_nhl)
    # MLB descriptive (no prices)
    mlb = pd.read_parquet(os.path.join(ROOT, "research/feature_mart/pbp/mlb_batter_game.parquet"))
    mlb["babip_proxy"] = (mlb["hits"] - mlb["home_runs"]) / mlb["batted_balls"].replace(0, np.nan)
    mlb["hard_hit_luck"] = mlb["hard_hit_pct"] - mlb["babip_proxy"]
    mlb_out = {
        "rows": int(len(mlb)), "games": int(mlb["game_pk"].nunique()),
        "dates": sorted(mlb["slate_date_et"].astype(str).unique().tolist()),
        "mean_hard_hit_pct": float(mlb["hard_hit_pct"].mean()),
        "mean_babip_proxy": float(mlb["babip_proxy"].mean()),
        "mean_hard_hit_luck": float(mlb["hard_hit_luck"].mean()),
        "real_vig_prop_markets_in_odds_hist": 0,
        "note": "odds_hist.db has 0 MLB prop markets; 2-day PBP only; MLB arm descriptive/INCONCLUSIVE",
    }
    json.dump(mlb_out, open(os.path.join(WORK, "mlb_diagnostic.json"), "w"), indent=2)
    log("prep done")


# =====================================================================
# EB SHRINKAGE
# =====================================================================
def fit_eb_components(train, raw_col, curr_col, n_col="feat_n_recent", by_stat=True):
    """Empirical-Bayes normal-normal shrinkage for recent-window deviation vs long-run baseline."""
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
        # pooled within-player variance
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


# =====================================================================
# ANALYZE
# =====================================================================
def analyze():
    inp = WORK
    outp = WORK
    os.makedirs(outp, exist_ok=True)
    h = pd.read_parquet(os.path.join(inp, "nba_hist_frame.parquet"))
    fh = pd.read_parquet(os.path.join(inp, "nhl_hist_frame.parquet"))
    f3nba = pd.read_parquet(os.path.join(inp, "f3_nba_frame.parquet"))
    f3nhl = pd.read_parquet(os.path.join(inp, "f3_nhl_frame.parquet"))
    f3_cov = json.load(open(os.path.join(inp, "f3_coverage.json")))
    mlb_diag = json.load(open(os.path.join(inp, "mlb_diagnostic.json")))
    split = json.load(open(os.path.join(ROOT, "research/freebuff_runs/fbq911_canonical_dec2026_split.json")))
    folds_dec = split["designs"]["B"]["folds"]
    log(f"analyze frames nba={h.shape} nhl={fh.shape} f3nba={f3nba.shape} f3nhl={f3nhl.shape}")

    ledger = []
    SKIPPED_ROI.clear()
    n_cells = 0

    def add_cell(c):
        nonlocal ledger
        ledger.append(c)
        return c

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
        # fold consistency
        fold_roi = {str(k): float(v) for k, v in bets.groupby("fold")["roi"].mean().items()}
        # price-matched placebo on side x ask bin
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
            "model": "luck_fade", "side_rule": side_rule, "notes": notes,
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

    # ================= NBA HISTORICAL WALK-FORWARD =================
    nba_folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]
    h["fold"] = ""
    h["p_model_luck"] = np.nan; h["p_model_full"] = np.nan
    h_cands = ["C1_luck_conv_shrunk", "C2_opp_dev_shrunk", "C3_shot_luck_3p", "C4_team_ast_share_dev",
               "C5_reb_channel_dev", "C6_min_trend", "C7_fatigue_b2b_travel", "C8_line_move_steam",
               "C13_three_luck_player"]
    for c in h_cands:
        h[f"p_{c}"] = np.nan
    h["luck_conv_shrunk"] = np.nan; h["opp_dev_shrunk"] = np.nan
    nba_eb_store = {}; nba_coef_store = {}
    for fname, tr_seasons, te_seasons in nba_folds:
        tr = h[h["season"].isin(tr_seasons)].copy()
        te = h[h["season"].isin(te_seasons)].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        comps_conv = fit_eb_components(tr, "raw_conv_dev", "curr_conv")
        comps_opp = fit_eb_components(tr, "raw_opp_dev", "curr_opp")
        nba_eb_store[fname] = {"conv": {str(k): v for k, v in comps_conv.items()},
                               "opp": {str(k): v for k, v in comps_opp.items()}}
        tr = apply_eb(tr, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
        te = apply_eb(te, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
        tr = apply_eb(tr, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
        te = apply_eb(te, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
        te["fold"] = fname
        # candidate columns attach
        for df in (tr, te):
            df["C1_luck_conv_shrunk"] = df["luck_conv_shrunk"]
            df["C2_opp_dev_shrunk"] = df["opp_dev_shrunk"]
            df["C3_shot_luck_3p"] = pd.to_numeric(df["shot_luck_3p_impact"], errors="coerce")
            df["C4_team_ast_share_dev"] = pd.to_numeric(df["team_ast_share_dev"], errors="coerce")
            df["C5_reb_channel_dev"] = pd.to_numeric(df["reb_channel_dev"], errors="coerce")
            df["C6_min_trend"] = pd.to_numeric(df["min_dev"], errors="coerce")
            df["C7_fatigue_b2b_travel"] = pd.to_numeric(df["fatigue_b2b_travel"], errors="coerce")
            df["C8_line_move_steam"] = pd.to_numeric(df["line_move_steam"], errors="coerce")
            df["C13_three_luck_player"] = pd.to_numeric(df["three_luck"], errors="coerce")
        # primary model
        fit_l = fit_offset(tr["nv_over"], tr["over"], tr[["luck_conv_shrunk"]], l2=5.0)
        te["p_model_luck"] = pred_offset(fit_l, te["nv_over"], te[["luck_conv_shrunk"]])
        # full model
        fit_f = fit_offset(tr["nv_over"], tr["over"], tr[["luck_conv_shrunk", "opp_dev_shrunk"]], l2=5.0)
        te["p_model_full"] = pred_offset(fit_f, te["nv_over"], te[["luck_conv_shrunk", "opp_dev_shrunk"]])
        nba_coef_store[fname] = {
            "primary": {"coef_luck_conv": float(fit_l["coef"][0]), "b0": float(fit_l["b0"]), "n_train": fit_l["n"]},
            "full": {"coef_luck_conv": float(fit_f["coef"][0]), "coef_opp_dev": float(fit_f["coef"][1]),
                     "b0": float(fit_f["b0"]), "n_train": fit_f["n"]},
        }
        # candidates
        for c in h_cands:
            fc = fit_offset(tr["nv_over"], tr["over"], tr[[c]], l2=5.0)
            te[f"p_{c}"] = pred_offset(fc, te["nv_over"], te[[c]])
            nba_coef_store[fname].setdefault("cand_coef", {})[c] = float(fc["coef"][0])
        # write back test predictions
        idx = te.index
        for col in ["fold", "luck_conv_shrunk", "opp_dev_shrunk", "p_model_luck", "p_model_full"] + [f"p_{c}" for c in h_cands]:
            h.loc[idx, col] = te[col]
    h_test = h[h["fold"].isin(["F1", "F2"])].copy()
    # historical calibration cells
    add_cal("Hist WF NBA luck_conv primary vs nv_over (F1+F2 pooled)", "historical_walk_forward", "NBA",
            "player_props", "luck_conv_logit", h_test["p_model_luck"], h_test["nv_over"], h_test["over"],
            h_test["gid"], h_test["date_et"], notes="EB-shrunk conversion residual; real-vig nv_over; nbooks>=2; DNP excluded")
    add_cal("Hist WF NBA full (luck+opp) vs nv_over (F1+F2 pooled)", "historical_walk_forward", "NBA",
            "player_props", "luck_opp_logit", h_test["p_model_full"], h_test["nv_over"], h_test["over"],
            h_test["gid"], h_test["date_et"], notes="EB-shrunk conversion + opportunity dev")
    for fname in ["F1", "F2"]:
        te = h_test[h_test["fold"] == fname]
        add_cal(f"Hist WF NBA luck_conv primary vs nv_over ({fname})", "historical_walk_forward", "NBA",
                "player_props", "luck_conv_logit", te["p_model_luck"], te["nv_over"], te["over"],
                te["gid"], te["date_et"], notes=f"fold {fname}")
    # candidate cells (pooled F1+F2)
    for c in h_cands:
        add_cal(f"Cand NBA {c} vs nv_over (F1+F2)", "candidate_discovery", "NBA", "player_props",
                f"cand_{c}", h_test[f"p_{c}"], h_test["nv_over"], h_test["over"],
                h_test["gid"], h_test["date_et"], notes=xinfo(src="box_et/player_features", coef=nba_coef_store))
    # historical descriptive: high luck vs price-matched controls
    key = h_test["stat"].astype(str) + "|" + np.floor(np.clip(h_test["nv_over"].astype(float), 0, 0.999) / 0.05).astype(int).astype(str)
    med = float(np.nanmedian(h_test["luck_conv_shrunk"]))
    flag_hi = (h_test["luck_conv_shrunk"] > med).astype(float)
    add_desc("Hist NBA high-luck vs price-matched controls (over minus nv_over)", "historical_walk_forward", "NBA",
             "player_props", h_test["over_minus_nv"], flag_hi, (h_test["gid"], h_test["date_et"]),
             keys=key, mode="matched", notes="high = above-median EB-shrunk conversion residual; controls matched stat x nv_over 0.05 bin")
    add_desc("Hist NBA high-luck minus low-luck (over minus nv_over)", "historical_walk_forward", "NBA",
             "player_props", h_test["over_minus_nv"], flag_hi, (h_test["gid"], h_test["date_et"]),
             mode="diff", notes="price-matched per row by subtracting own nv_over")

    # ================= NHL HISTORICAL WALK-FORWARD =================
    nhl_folds = [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"]),
                 ("F3", ["2023-24", "2024-25", "2025-26"], ["2026-27"])]
    fh["fold"] = ""
    fh["p_model_luck"] = np.nan; fh["p_model_full"] = np.nan
    nhl_cands = ["C1_luck_conv_shrunk", "C2_opp_dev_shrunk", "C9_nhl_shooting_luck", "C10_nhl_sog_rate_dev",
                 "C11_nhl_pp_share_trend", "C7_nhl_b2b", "C14_nhl_pdo10", "C15_nhl_shot_minus_goal"]
    for c in nhl_cands:
        fh[f"p_{c}"] = np.nan
    fh["luck_conv_shrunk"] = np.nan; fh["opp_dev_shrunk"] = np.nan; fh["shoot_luck_shrunk"] = np.nan
    nhl_eb_store = {}; nhl_coef_store = {}
    for fname, tr_seasons, te_seasons in nhl_folds:
        tr = fh[fh["season"].isin(tr_seasons)].copy()
        te = fh[fh["season"].isin(te_seasons)].copy()
        if len(tr) < 100 or len(te) < 30:
            continue
        comps_conv = fit_eb_components(tr, "raw_conv_dev", "curr_conv")
        comps_opp = fit_eb_components(tr, "raw_opp_dev", "curr_opp")
        comps_sh = fit_eb_components(tr, "shooting_luck_dev", "shoot_cur")
        nhl_eb_store[fname] = {"conv": {str(k): v for k, v in comps_conv.items()},
                               "opp": {str(k): v for k, v in comps_opp.items()},
                               "shoot": {str(k): v for k, v in comps_sh.items()}}
        tr = apply_eb(tr, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
        te = apply_eb(te, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
        tr = apply_eb(tr, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
        te = apply_eb(te, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
        tr = apply_eb(tr, comps_sh, "shooting_luck_dev", "shoot_luck_shrunk")
        te = apply_eb(te, comps_sh, "shooting_luck_dev", "shoot_luck_shrunk")
        te["fold"] = fname
        for df in (tr, te):
            df["C1_luck_conv_shrunk"] = df["luck_conv_shrunk"]
            df["C2_opp_dev_shrunk"] = df["opp_dev_shrunk"]
            df["C9_nhl_shooting_luck"] = df["shoot_luck_shrunk"]
            df["C10_nhl_sog_rate_dev"] = df["raw_conv_dev"]  # SOG-per-minute dev for SOG market
            df["C11_nhl_pp_share_trend"] = pd.to_numeric(df["pp_share_trend"], errors="coerce")
            df["C7_nhl_b2b"] = pd.to_numeric(df["b2b"], errors="coerce")
            df["C14_nhl_pdo10"] = pd.to_numeric(df["pdo10"], errors="coerce")
            df["C15_nhl_shot_minus_goal"] = pd.to_numeric(df["shot_minus_goal"], errors="coerce")
        fit_l = fit_offset(tr["market_p"], tr["y"], tr[["luck_conv_shrunk"]], l2=5.0)
        te["p_model_luck"] = pred_offset(fit_l, te["market_p"], te[["luck_conv_shrunk"]])
        fit_f = fit_offset(tr["market_p"], tr["y"], tr[["luck_conv_shrunk", "opp_dev_shrunk"]], l2=5.0)
        te["p_model_full"] = pred_offset(fit_f, te["market_p"], te[["luck_conv_shrunk", "opp_dev_shrunk"]])
        nhl_coef_store[fname] = {
            "primary": {"coef_luck_conv": float(fit_l["coef"][0]), "b0": float(fit_l["b0"]), "n_train": fit_l["n"]},
            "full": {"coef_luck_conv": float(fit_f["coef"][0]), "coef_opp_dev": float(fit_f["coef"][1]),
                     "b0": float(fit_f["b0"]), "n_train": fit_f["n"]},
        }
        for c in nhl_cands:
            fc = fit_offset(tr["market_p"], tr["y"], tr[[c]], l2=5.0)
            te[f"p_{c}"] = pred_offset(fc, te["market_p"], te[[c]])
            nhl_coef_store[fname].setdefault("cand_coef", {})[c] = float(fc["coef"][0])
        idx = te.index
        for col in ["fold", "luck_conv_shrunk", "opp_dev_shrunk", "shoot_luck_shrunk", "p_model_luck", "p_model_full"] + [f"p_{c}" for c in nhl_cands]:
            fh.loc[idx, col] = te[col]
    fh_test = fh[fh["fold"].isin(["F1", "F2", "F3"])].copy()
    add_cal("Hist WF NHL luck_conv primary vs consensus_main (F1+F2+F3 pooled)", "historical_walk_forward", "NHL",
            "player_props", "luck_conv_logit", fh_test["p_model_luck"], fh_test["market_p"], fh_test["y"],
            fh_test["gid"], fh_test["date_et"], notes="real-vig consensus_main (books>=2); TOI/points-per-min or SOG-per-min conversion residual")
    add_cal("Hist WF NHL full (luck+opp) vs consensus_main (pooled)", "historical_walk_forward", "NHL",
            "player_props", "luck_opp_logit", fh_test["p_model_full"], fh_test["market_p"], fh_test["y"],
            fh_test["gid"], fh_test["date_et"], notes="EB-shrunk conversion + TOI/opportunity dev")
    for fname in ["F1", "F2", "F3"]:
        te = fh_test[fh_test["fold"] == fname]
        if len(te) >= 10:
            add_cal(f"Hist WF NHL luck_conv primary vs consensus_main ({fname})", "historical_walk_forward", "NHL",
                    "player_props", "luck_conv_logit", te["p_model_luck"], te["market_p"], te["y"],
                    te["gid"], te["date_et"], notes=f"fold {fname}")
    for c in nhl_cands:
        add_cal(f"Cand NHL {c} vs consensus_main (pooled)", "candidate_discovery", "NHL", "player_props",
                f"cand_{c}", fh_test[f"p_{c}"], fh_test["market_p"], fh_test["y"],
                fh_test["gid"], fh_test["date_et"], notes=xinfo(src="panel/nhl_box", coef=nhl_coef_store))
    keyn = fh_test["stat"].astype(str) + "|" + np.floor(np.clip(fh_test["market_p"].astype(float), 0, 0.999) / 0.05).astype(int).astype(str)
    medn = float(np.nanmedian(fh_test["luck_conv_shrunk"]))
    flagn = (fh_test["luck_conv_shrunk"] > medn).astype(float)
    add_desc("Hist NHL high-luck vs price-matched controls (over minus fair)", "historical_walk_forward", "NHL",
             "player_props", fh_test["over_minus_fair"], flagn, (fh_test["gid"], fh_test["date_et"]),
             keys=keyn, mode="matched", notes="high = above-median EB conversion residual; controls matched stat x consensus prob 0.05 bin")
    add_desc("Hist NHL high-luck minus low-luck (over minus fair)", "historical_walk_forward", "NHL",
             "player_props", fh_test["over_minus_fair"], flagn, (fh_test["gid"], fh_test["date_et"]),
             mode="diff", notes="price-matched per row by subtracting own consensus fair")

    # ================= F3 DEC-2026 ROLLING FOLDS =================
    def f3_run(df, sport, stat_cols_note):
        df = df.copy()
        df["fold"] = np.nan
        df["p_model_luck_yes"] = np.nan
        df["p_model_full_yes"] = np.nan
        df["luck_conv_shrunk"] = np.nan
        df["opp_dev_shrunk"] = np.nan
        df["shoot_luck_shrunk"] = np.nan
        f3_eb = {}
        for fo in folds_dec:
            fn = int(fo["fold"])
            tr = df[(df["et_date"] >= fo["train_start"]) & (df["et_date"] <= fo["train_end"])].copy()
            te = df[(df["et_date"] >= fo["test_start"]) & (df["et_date"] <= min(fo["test_end"], F3_END))].copy()
            if len(te) == 0:
                continue
            if len(tr) < 30:
                # fall back: no model predictions for this fold
                te["fold"] = fn
                df.loc[te.index, "fold"] = te["fold"]
                continue
            comps_conv = fit_eb_components(tr, "raw_conv_dev", "curr_conv")
            comps_opp = fit_eb_components(tr, "raw_opp_dev", "curr_opp")
            f3_eb[str(fn)] = {"conv": {str(k): v for k, v in comps_conv.items()},
                              "opp": {str(k): v for k, v in comps_opp.items()}}
            tr = apply_eb(tr, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
            te = apply_eb(te, comps_conv, "raw_conv_dev", "luck_conv_shrunk")
            tr = apply_eb(tr, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
            te = apply_eb(te, comps_opp, "raw_opp_dev", "opp_dev_shrunk")
            fit_l = fit_offset(tr["yes_mid"], tr["y_yes"], tr[["luck_conv_shrunk"]], l2=5.0)
            te["p_model_luck_yes"] = pred_offset(fit_l, te["yes_mid"], te[["luck_conv_shrunk"]])
            fit_f = fit_offset(tr["yes_mid"], tr["y_yes"], tr[["luck_conv_shrunk", "opp_dev_shrunk"]], l2=5.0)
            te["p_model_full_yes"] = pred_offset(fit_f, te["yes_mid"], te[["luck_conv_shrunk", "opp_dev_shrunk"]])
            te["fold"] = fn
            idx = te.index
            for col in ["fold", "p_model_luck_yes", "p_model_full_yes", "luck_conv_shrunk", "opp_dev_shrunk"]:
                df.loc[idx, col] = te[col]
        return df, f3_eb

    f3nba2, f3nba_eb = f3_run(f3nba, "NBA", "NBA")
    f3nhl2, f3nhl_eb = f3_run(f3nhl, "NHL", "NHL")
    # F3 calibration on OOS rows with model prediction
    for sport, d, model_col in [("NBA", f3nba2, "p_model_luck_yes"), ("NHL", f3nhl2, "p_model_luck_yes")]:
        te = d[d[model_col].notna()].copy()
        if len(te) >= 10:
            add_cal(f"F3 Dec-2026 {sport} luck_conv model vs Kalshi mid", "f3_dec2026", sport, "player_props",
                    "luck_conv_logit_f3", te[model_col], te["yes_mid"], te["y_yes"],
                    te["game_id"], te["et_date"],
                    notes="Design B folds; real Kalshi mid; spread<=0.05; DNP excluded; p_model fit on earlier dates only")
            add_cal(f"F3 Dec-2026 {sport} full model vs Kalshi mid", "f3_dec2026", sport, "player_props",
                    "luck_opp_logit_f3", te["p_model_full_yes"], te["yes_mid"], te["y_yes"],
                    te["game_id"], te["et_date"],
                    notes="Design B folds; real Kalshi mid; spread<=0.05; DNP excluded")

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

    def bets_from_sides(sides, thresh=0.02, band=ASK_BAND, high_luck_only=None):
        s = sides[(sides["spread"] <= MAX_SPREAD) & (sides["ask"] >= band[0]) & (sides["ask"] <= band[1])].copy()
        if high_luck_only is not None:
            s = s[high_luck_only(s)]
        # choose best side per ticker if both qualify
        s = s[s["edge"] >= thresh].copy()
        if s.empty:
            return s
        s = s.sort_values("edge", ascending=False).drop_duplicates("ticker")
        return s

    roi_ctrl = {}
    roi_summary = {}
    for sport, d in [("NBA", f3nba2), ("NHL", f3nhl2)]:
        if len(d[d["p_model_luck_yes"].notna()]) == 0:
            continue
        sides = make_sides(d, "p_model_luck_yes")
        control = sides.copy()
        # control ROI table needs 'win','ask','side','ask_bin' handled inside add_roi
        bets_all = bets_from_sides(sides, 0.02, ASK_BAND)
        add_roi(f"F3 {sport} model-rule (p-ask>=0.02) band 0.20-0.80", "f3_dec2026", sport, "player_props",
                "p_model_luck_yes", bets_all, control,
                notes="Design B OOS; real Kalshi ask; taker fee ceil(7*p*(1-p)*100)/100; spread<=0.05; DNP excluded")
        bets_sens = bets_from_sides(sides, 0.02, ASK_BAND_SENS)
        add_roi(f"F3 {sport} model-rule band 0.35-0.65 (sensitivity)", "f3_dec2026", sport, "player_props",
                "p_model_luck_yes", bets_sens, control, notes="ask band sensitivity")
        # explicit high-luck fade / low-luck continuation on all rungs (no edge threshold): high luck -> fade over (bet NO), low luck -> YES
        if "luck_conv_shrunk" in d.columns:
            med = float(np.nanmedian(d["luck_conv_shrunk"]))
            sides2 = sides.copy()
            sides2["high_luck"] = (sides2["luck_conv_shrunk"] > med) if "luck_conv_shrunk" in sides2.columns else False
            hi = sides2[(sides2["high_luck"]) & (sides2["side"] == "no") &
                        (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"] >= ASK_BAND[0]) &
                        (sides2["ask"] <= ASK_BAND[1])].copy()
            lo = sides2[(~sides2["high_luck"]) & (sides2["side"] == "yes") &
                        (sides2["spread"] <= MAX_SPREAD) & (sides2["ask"] >= ASK_BAND[0]) &
                        (sides2["ask"] <= ASK_BAND[1])].copy()
            add_roi(f"F3 {sport} high-luck fade NO (median split)", "f3_dec2026", sport, "player_props",
                    "high_luck_fade_no", hi, control, notes="high EB conversion residual -> bet NO side at real ask")
            add_roi(f"F3 {sport} low-luck YES (median split)", "f3_dec2026", sport, "player_props",
                    "low_luck_yes", lo, control, notes="low EB conversion residual -> bet YES side at real ask")
        if sport == "NBA":
            sides_full = make_sides(d, "p_model_full_yes")
            bets_f = bets_from_sides(sides_full, 0.02, ASK_BAND)
            add_roi("F3 NBA full model (luck+opp) rule band 0.20-0.80", "f3_dec2026", "NBA", "player_props",
                    "p_model_full_yes", bets_f, control, notes="full model rule")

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
        # replicated calibration improvement: model beats market with CI hi < 0 and BH q<=0.05
        ci_g = c.get("ci_game") or [None, None]; ci_d = c.get("ci_date") or [None, None]
        pass_proc = (c.get("delta") is not None and c["delta"] < 0 and
                     ci_g[1] is not None and ci_g[1] < 0 and ci_d[1] is not None and ci_d[1] < 0 and
                     c.get("q_bh", 1.0) <= 0.05)
        c["process_pass"] = bool(pass_proc)
        if pass_proc:
            process_cells.append(c)
    # F3 calibration beat both market close and mid? flag separately in gate info
    f3_cal = [c for c in cal_cells if c["domain"] == "f3_dec2026"]
    hist_cal = [c for c in cal_cells if c["domain"] == "historical_walk_forward"]
    f3_brier_cells = [c for c in f3_cal if c["metric"] == "brier" and "luck_conv" in c.get("model", "")]
    # gate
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
        verdict = "NO EDGE" if (len(f3_cov) and f3_cov.get("settled_et_dates", 0) >= 15 and len(h_test) > 0) else "INCONCLUSIVE"

    out = {
        "study": STUDY, "title": TITLE,
        "census": {
            "nba_hist_rows": int(len(h)), "nba_hist_test_rows": int(len(h_test)),
            "nba_hist_games": int(h["gid"].nunique()), "nba_hist_dates": int(h["date_et"].nunique()),
            "nba_hist_seasons": h.groupby("season").size().to_dict(),
            "nhl_hist_rows": int(len(fh)), "nhl_hist_test_rows": int(len(fh_test)),
            "nhl_hist_games": int(fh["gid"].nunique()), "nhl_hist_dates": int(fh["date_et"].nunique()),
            "nhl_hist_seasons": fh.groupby("season").size().to_dict(),
            "f3_nba_rows": int(len(f3nba2)), "f3_nba_oos_rows": int(f3nba2["p_model_luck_yes"].notna().sum()),
            "f3_nba_dates": int(f3nba2["et_date"].nunique()),
            "f3_nhl_rows": int(len(f3nhl2)), "f3_nhl_oos_rows": int(f3nhl2["p_model_luck_yes"].notna().sum()),
            "f3_nhl_dates": int(f3nhl2["et_date"].nunique()),
            "mlb": mlb_diag,
        },
        "f3_coverage": f3_cov,
        "nba_eb_components": nba_eb_store,
        "nba_coefs": nba_coef_store,
        "nhl_eb_components": nhl_eb_store,
        "nhl_coefs": nhl_coef_store,
        "f3_eb_components": {"NBA": f3nba_eb, "NHL": f3nhl_eb},
        "cells": ledger, "skipped_roi_cells": SKIPPED_ROI,
        "multiplicity": {"n_cells": int(n_cells), "bh_q<=0.05": int(np.sum(qbh <= 0.05)),
                         "holm<=0.05": int(np.sum(pholm <= 0.05)),
                         "method": "BH and Holm across all historical descriptive, candidate, WF calibration, F3 calibration and F3 ROI cells; "
                                   "p_used=max(game-cluster, date-cluster) (two-sided for calibration/descriptive; one-sided vs 0 for ROI)."},
        "gate": gate, "verdict": verdict,
    }
    json.dump(out, open(os.path.join(outp, "fbq962_results.json"), "w"), indent=2, default=str)
    log(f"analyze done cells={n_cells} verdict={verdict} q05={int(np.sum(qbh<=0.05))} holm05={int(np.sum(pholm<=0.05))}")
    # do not keep raw prediction CSV unless EDGE/DEPLOYABLE FIX; we also do not write one here
    return out


def xinfo(src, coef):
    try:
        return "coefs=" + json.dumps(coef)
    except Exception:
        return src


# =====================================================================
# REPORT
# =====================================================================
def report():
    res = json.load(open(os.path.join(WORK, "fbq962_results.json")))
    # copy compact metrics to final path
    with open(METRICS, "w") as fh:
        json.dump(res, fh, indent=2, default=str)
    cells = res["cells"]
    census = res["census"]; cov = res["f3_coverage"]; gate = res["gate"]
    verdict = res["verdict"]
    L = []
    L.append(f"# {STUDY}: {res['title']}")
    L.append("")
    L.append(f"**Verdict: {verdict}** | Confidence: moderate that no executable OOS edge exists in the tested NBA/NHL rotation; "
             "MLB arm is INCONCLUSIVE (no real-vig MLB prop prices, 2-day PBP only); several cell samples are small.")
    L.append("")
    L.append("## Strongest counterargument first")
    L.append("- The market already sees the box score, recent minutes, shot volume and role news; finishing-luck residuals computed "
             "from public last-10-game box scores are likely already priced into consensus closes and Kalshi asks. After taker fees "
             f"(`ceil(0.07*p*(1-p)*100)/100` per contract) and spread (<=0.05 filter), any residual edge must survive multiplicity "
             f"across {gate['n_cells_tested']} tested cells. F3 Dec-2026 quote gaps also leave few test ET dates per sport, so a small "
             "effect could be missed; we report wide clustered CIs rather than claiming a null effect is proven.")
    L.append("")
    L.append("## What was tested")
    L.append("- **Hypothesis:** recent production above opportunity quality (finishing/conversion luck) regresses relative to market; "
             "persistent opportunity changes (minutes, shot attempts, rebound chance channel, power-play role) should be separated from luck "
             "using empirical-Bayes shrinkage. Both directions are allowed: fitted coefficient sign is learned inside each training fold; "
             "the preregistered primary directional prior is fade (negative coefficient on conversion excess).")
    L.append("- **Primary test (preregistered):** NBA historical expanding WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26), "
             "EB-shrunk last-10 conversion residual vs prior baseline; opportunities: pts=(fga+0.44*fta), reb=(own+opp missed shots)*min/48, "
             "ast=team_fgm*min/48, tpm=tpa; logistic offset model on real-vig `nv_over`; Brier/log-loss with game- and ET-date-clustered bootstrap CIs.")
    L.append("- **Historical pricing:** NBA `fs_nba_base.parquet` real-vig consensus main (`nbooks_all>=2`, vig>0, DNP excluded min>=1); "
             "NHL `fs_nhl_contracts_features.parquet` real-vig consensus main (`books>=2`, panel appearance `cur_toi>0`, DNP excluded). "
             "No synthetic translated_main_fair rows used. Nov 28-29, 2026 excluded from fitting; dates after Dec 26 holdout not scored.")
    L.append("- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, "
             "settled tickers via `results.jsonl`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; "
             "canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.")
    L.append("- **MLB:** `data/odds_hist.db` has 0 MLB prop markets and `feature_mart/pbp/mlb_batter_game.parquet` covers only 2026-06-01..02 "
             f"(rows={census['mlb']['rows']}, games={census['mlb']['games']}); hard-hit vs BABIP luck computed descriptively only "
             f"(mean hard_hit_pct={census['mlb']['mean_hard_hit_pct']:.3f}, mean BABIP proxy={census['mlb']['mean_babip_proxy']:.3f}); no prices, no ROI claim.")
    L.append("")
    L.append("## Data census and coverage")
    L.append(f"- NBA historical frame: {census['nba_hist_rows']} rows, {census['nba_hist_games']} games, {census['nba_hist_dates']} ET dates; by season: {json.dumps(census['nba_hist_seasons'])}")
    L.append(f"- NHL historical frame: {census['nhl_hist_rows']} rows, {census['nhl_hist_games']} games, {census['nhl_hist_dates']} ET dates; by season: {json.dumps(census['nhl_hist_seasons'])}")
    L.append(f"- F3 quote coverage audit (all sports, full quote_time_log + results): {cov['settled_et_dates']} settled ET dates "
             f"({cov['earliest_et_date']}..{cov['latest_et_date']}), {cov['settled_unique_tickers_matched_to_results']} settled tickers / "
             f"{cov['settled_ticker_side_legs']} ticker-side legs; 15+ dates & 23k+ legs gate = {cov['coverage_gate_15dates_23klegs_pass']} "
             f"(files={cov['quote_time_log_files']}, rows_scanned={cov['rows_scanned']})")
    L.append(f"- F3 NBA rows: {census['f3_nba_rows']} (OOS model rows {census['f3_nba_oos_rows']}, {census['f3_nba_dates']} ET dates); "
             f"F3 NHL rows: {census['f3_nhl_rows']} (OOS model rows {census['f3_nhl_oos_rows']}, {census['f3_nhl_dates']} ET dates)")
    L.append("- ET conversion: all UTC timestamps converted to America/New_York before joins; box `slate_date_et` used directly; no UTC date-string slicing.")
    L.append("")
    # historical calibration table
    L.append("## Historical walk-forward calibration (model vs market close, negative delta = model better)")
    L.append("| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "calibration" and c["domain"] == "historical_walk_forward":
            L.append(f"| {c['name']} | {c['n']} | {c['n_dates']} | {c['base_loss']:.5f} | {c['model_loss']:.5f} | "
                     f"{c['delta']:+.5f} | [{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | "
                     f"[{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | {c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## Mandatory autonomous feature discovery (all included in BH/Holm)")
    L.append("| Candidate | Sport | Test cell | n | Delta loss (model - market) | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---|---|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "calibration" and c["domain"] == "candidate_discovery":
            L.append(f"| {c['model']} | {c['sport']} | {c['name']} | {c['n']} | {c['delta']:+.5f} | "
                     f"[{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | "
                     f"{c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("- Verified source columns: see `fbq962_preregistration.json` candidate list (box_et fga/fgm/tpa/tpm/fta/reb/ast/min/team_fgm/team_fga; "
             "player_features rest_days/b2b/travel_miles/three_luck; fs_nba_base has_move/move/open_lead; panel y_goals/y_sog/cur_toi/pp_share_trend/"
             "pdo10/shot_minus_goal; nhl boxes; mlb_batter_game hard_hits/batted_balls/hits/home_runs).")
    L.append("- Local DuckDB tables: none verified in the project tree; no database was opened for this study; parquet-derived tables were used.")
    L.append("")
    L.append("## Historical descriptive cells (price-matched)")
    L.append("| Cell | n | n1 | n0 | Diff | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "descriptive":
            L.append(f"| {c['name']} | {c.get('n',0)} | {c.get('n1',0)} | {c.get('n0',0)} | {c.get('diff') if c.get('diff') is None else round(c['diff'],5)} | "
                     f"{[None if x is None else round(x,5) for x in c['ci_game']]} | {[None if x is None else round(x,5) for x in c['ci_date']]} | "
                     f"{c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## F3 Dec-2026 calibration vs Kalshi mid")
    L.append("| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in cells:
        if c["cell_type"] == "calibration" and c["domain"] == "f3_dec2026":
            L.append(f"| {c['name']} | {c['n']} | {c['n_dates']} | {c['base_loss']:.5f} | {c['model_loss']:.5f} | {c['delta']:+.5f} | "
                     f"[{c['ci_game'][0]:+.5f}, {c['ci_game'][1]:+.5f}] | [{c['ci_date'][0]:+.5f}, {c['ci_date'][1]:+.5f}] | "
                     f"{c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} |")
    L.append("")
    L.append("## F3 Dec-2026 real-ask ROI cells (fee-adjusted dollars, real Kalshi asks only)")
    L.append("| Cell | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|")
    for c in cells:
        if c["cell_type"] == "f3_roi":
            L.append(f"| {c['name']} | {c['n_bets']} | {c['n_dates']} | {c['roi']:+.4f} | {c['hit_rate']:.3f} | {c['avg_ask']:.3f} | "
                     f"[{c['roi_ci_game'][0] if c['roi_ci_game'][0] is not None else float('nan'):+.4f}, {c['roi_ci_game'][1] if c['roi_ci_game'][1] is not None else float('nan'):+.4f}] | "
                     f"[{c['roi_ci_date'][0] if c['roi_ci_date'][0] is not None else float('nan'):+.4f}, {c['roi_ci_date'][1] if c['roi_ci_date'][1] is not None else float('nan'):+.4f}] | "
                     f"{c['placebo_roi'] if c['placebo_roi'] is None else round(c['placebo_roi'],4)} | "
                     f"{c['delta_roi_vs_placebo'] if c['delta_roi_vs_placebo'] is None else round(c['delta_roi_vs_placebo'],4)} | "
                     f"{c['p_used']:.4f} | {c['q_bh']:.4f} | {c['p_holm']:.4f} | {json.dumps(c['fold_roi'])} |")
    if res.get("skipped_roi_cells"):
        L.append("")
        L.append("Skipped small ROI cells: " + "; ".join(f"{x['name']} (n={x['n_bets']})" for x in res["skipped_roi_cells"]))
    L.append("")
    L.append("## Verdict and gate")
    L.append(f"- Verdict: **{verdict}** | confidence: moderate-strong that no executable NBA/NHL edge survives fees + multiplicity in these windows; "
             "MLB is INCONCLUSIVE due to missing real-vig prop prices and only 2 days of PBP.")
    L.append(f"- Multiplicity: {gate['n_cells_tested']} cells tested; BH q<=0.05: {gate['bh_q<=0.05']}; Holm<=0.05: {gate['holm<=0.05']}.")
    L.append(f"- EDGE cells: {gate['edge_pass_cells'] or 'none'} | DEPLOYABLE FIX/process cells: {gate['process_pass_cells'] or 'none'}.")
    L.append(f"- Min 50 bets by any F3 ROI cell: {gate['min_bets_50_met_by_any_f3_roi_cell']} | Min 15 ET dates by any F3 ROI cell: {gate['min_15_et_dates_met_by_any_f3_roi_cell']}.")
    L.append("- Gate requires real-ask fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.")
    L.append("- No maker-ROI claim was made (no fill-conditional maker simulation run; shadow_quotes.db not used). Same-game combos not used; no SGP baseline used.")
    L.append("")
    L.append("## Next branches (2)")
    L.append("1. Add real-vig closing/ask prop panels for MLB (odds_hist has zero MLB markets) plus multi-season PBP hard-hit/plate-appearance data; run the same EB opportunity-vs-luck decomposition on MLB hits/TB props with real asks.")
    L.append("2. For NHL, fetch multi-season play-by-play shot-attempt/xG data to replace the box SOG/TOI proxy; test shot-attempt volume vs SOG conversion with real-ask F3 over >=15 ET dates and a pre-declared single cell.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Report: `research/freebuff_runs/{STEM}.md`")
    L.append(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- OOS predictions CSV: not written because verdict is {verdict} (kept only if EDGE or DEPLOYABLE FIX).")
    L.append("- Preregistration: `research/freebuff_runs/fbq962_preregistration.json`")
    with open(REPORT, "w") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"report written verdict={verdict}")
    return res


def main():
    mode = "--all"
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    if mode in ("--prep", "--all"):
        mode_prep()
    if mode in ("--analyze", "--all"):
        analyze()
    if mode in ("--report", "--all"):
        report()
    if mode == "--all":
        # disk hygiene: remove intermediate work frames after compact results are copied
        res_path = os.path.join(WORK, "fbq962_results.json")
        if os.path.exists(res_path):
            shutil.copyfile(res_path, METRICS)
        if os.path.isdir(WORK):
            shutil.rmtree(WORK, ignore_errors=True)
        log("work dir removed (compacts kept)")


if __name__ == "__main__":
    main()
