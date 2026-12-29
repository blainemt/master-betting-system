#!/usr/bin/env python3
"""FBQ-890: Multi-task quantile network for coherent PTS/REB/AST ladder distributions vs Kalshi ladder rung asks.

Research only. Read-only shared inputs; new files only inside research/freebuff_runs/.
No SQLite DB opened, no bets/RFQs/trading APIs, no secrets read, no git commit/push.

Stages (single script, cached in fbq890_work for local reruns):
  build  : read-only joins -> box feature table, historical real-vig legs panel, Dec-2026 ladder rungs panel, F3 audit
  train  : multi-task monotone quantile net (PyTorch CPU) + per-rung GBDT baseline + historical WF + feature-discovery WF
  eval   : Dec-2026 ladder coherence, Brier/log-loss, fee-adjusted ROI cells with price-matched placebo, BH/Holm
  report : final JSON + MD (+ 5-line MASTER_FINDINGS append), cleanup of work intermediates
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import unicodedata
import warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
WORK = HERE / "fbq890_work"
WORK.mkdir(parents=True, exist_ok=True)
STEM = "fbq890_ml_multitask_coherent_ladder_quantile_net"
OUT_MD = HERE / (STEM + ".md")
OUT_JSON = HERE / (STEM + ".json")
OUT_PREDS = HERE / (STEM + "_preds.csv")
MASTER = HERE / "MASTER_FINDINGS.md"

DATA = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data"
QTL_DIR = ROOT / "research" / "model_continuous" / "quote_time_log" / "log"
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
BOXPG = ROOT / "research" / "agent37_fleet" / "jobs" / "afl19_stage_compact" / "box_pg.parquet"
BOXH = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs" / "nba_box_history.parquet"
HISTLEGS = ROOT / "research" / "game_sim" / "stage" / "nba_hist_legs.parquet"
NBG = DATA / "nba_box_player_games.parquet"
NBA_GAMES = DATA / "nba_games.parquet"
Q1 = ROOT / "research" / "game_sim" / "stage" / "nba_q1_player.parquet"
P2627 = ROOT / "research" / "game_sim" / "stage" / "nba_2627_players.parquet"
SHARP = DATA / "sharp_event_odds.parquet"

SEED = 8902026
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-10"
TEST_START = "2026-12-11"
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
STATS = ["pts", "reb", "ast"]
SERIES_TO_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast"}
STAT_TO_MARKET = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists"}

BASE_FEATS = [
    "games_prior",
    "min_mean5", "min_mean10", "min_mean20",
    "pts_mean5", "pts_mean10", "pts_mean20",
    "reb_mean5", "reb_mean10", "reb_mean20",
    "ast_mean5", "ast_mean10", "ast_mean20",
    "starter_rate10", "min_std10",
    "rest_days", "b2b", "home", "team_pace10", "opp_def10",
]
CAND_FEATS = [
    "shot_diet_3p_rate",
    "shot_luck_resid",
    "rotation_min_trend",
    "fatigue_games_last7",
    "usage_per_min10",
]
ALL_FEATS = BASE_FEATS + CAND_FEATS
QUANTILES = np.array([0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95, 0.98])
QCAP = {"pts": 80.0, "reb": 30.0, "ast": 25.0}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_key(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    s = re.sub(r"[.'\-,]", "", s)
    s = re.sub(r"\s+(jr|sr|ii|iii|iv)$", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def fix_team(t):
    if not isinstance(t, str):
        return t
    t = t.strip().upper()
    return {"UTA": "UTAH", "UTH": "UTAH"}.get(t, t)


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 8)) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    out = np.empty(m)
    out[order] = qv
    q[ok] = out
    return q


def holm(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    adj = np.maximum.accumulate(np.minimum(ranked * (m - np.arange(m)), 1.0))
    res = np.empty(m)
    res[order] = adj
    out[ok] = res
    return out


def cluster_t_p(d, clusters):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return {"mean": float(np.mean(d)) if len(d) else None, "t": None, "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    mean = float(np.mean(d))
    if C < 2:
        return {"mean": mean, "t": None, "p": None, "n_clusters": C}
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    T = sums - cnts * mean
    var = float(np.sum(T ** 2) * (C / (C - 1.0)) / (len(d) ** 2))
    if not math.isfinite(var) or var <= 0:
        return {"mean": mean, "t": 0.0, "p": 1.0, "n_clusters": C}
    se = math.sqrt(var)
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), df=max(C - 1, 1)))
    return {"mean": mean, "t": float(t), "p": p, "n_clusters": C}


def cluster_boot_ci(d, clusters, B=1500, seed=SEED):
    d = np.asarray(d, dtype=float)
    if len(d) < 2:
        return None, None
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(1e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        num = sums[idx].sum(axis=1)
        den = cnts[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(den > 0, num / den, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return float(lo), float(hi)


def delta_stats(d, games, dates, boot=True, B=1200, seed=SEED):
    td = cluster_t_p(d, dates)
    tg = cluster_t_p(d, games)
    out = {
        "n": int(len(d)),
        "mean_delta": td["mean"],
        "t_date": td["t"], "p_date": td["p"], "n_date_clusters": td["n_clusters"],
        "t_game": tg["t"], "p_game": tg["p"], "n_game_clusters": tg["n_clusters"],
    }
    ps = [x for x in (td["p"], tg["p"]) if x is not None]
    out["p_used"] = float(max(ps)) if ps else None
    if boot:
        lo, hi = cluster_boot_ci(d, dates, B=B, seed=seed)
        out["ci_date_lo"], out["ci_date_hi"] = lo, hi
        lo, hi = cluster_boot_ci(d, games, B=B, seed=seed + 1)
        out["ci_game_lo"], out["ci_game_hi"] = lo, hi
    return out


def roi_bootstrap(profit, capital, clusters, B=2000, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str))
    C = len(uniq)
    if C < 2:
        return None, None, None
    num = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
    den = np.bincount(codes, weights=np.asarray(capital, float), minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B, dtype=float)
    chunk = max(1, min(B, int(1e7 / max(C, 1))))
    pos = 0
    while pos < B:
        m = min(chunk, B - pos)
        idx = rng.integers(0, C, size=(m, C))
        dn = den[idx].sum(axis=1)
        nu = num[idx].sum(axis=1)
        stats_b[pos:pos + m] = np.where(dn > 0, nu / dn, np.nan)
        pos += m
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return None, None, None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return float(lo), float(hi), p_le0


def read_results():
    res = {}
    latest_settled = None
    with open(RESULTS) as f:
        for line in f:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            r = str(o.get("result", "")).lower()
            if t:
                res[t] = r if r in ("yes", "no", "scalar") else None
            s = o.get("settled")
            if s:
                try:
                    d = pd.Timestamp(s).tz_convert("America/New_York").strftime("%Y-%m-%d")
                    if latest_settled is None or d > latest_settled:
                        latest_settled = d
                except Exception:
                    pass
    return res, (latest_settled or "2026-12-27")


# --------------------------------------------------------------------------- names / box features
def build_name_maps():
    """pid<->name_key maps from all local box/name tables."""
    q = pd.read_parquet(Q1, columns=["player_id", "player"])
    nbg = pd.read_parquet(NBG, columns=["pid", "player"])
    p2 = pd.read_parquet(P2627, columns=["pid", "name"])
    name_pid = {}
    for df, pidc, namec in [(q, "player_id", "player"), (nbg, "pid", "player"), (p2, "pid", "name")]:
        for pid, name in df[[pidc, namec]].dropna().astype(str).drop_duplicates().itertuples(index=False):
            k = norm_key(name)
            if k and k not in name_pid:
                name_pid[k] = pid
    return name_pid


def build_team_log():
    g = pd.read_parquet(NBA_GAMES)
    g["date"] = g["date"].astype(str)
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g = g.dropna(subset=["home_score", "away_score", "home", "away"])
    home = pd.DataFrame({
        "gid": g["gid"].astype(str), "date": g["date"], "team": g["home"].astype(str).map(fix_team),
        "opp": g["away"].astype(str).map(fix_team), "home": 1,
        "team_pts": g["home_score"], "opp_pts": g["away_score"],
    })
    away = pd.DataFrame({
        "gid": g["gid"].astype(str), "date": g["date"], "team": g["away"].astype(str).map(fix_team),
        "opp": g["home"].astype(str).map(fix_team), "home": 0,
        "team_pts": g["away_score"], "opp_pts": g["home_score"],
    })
    tl = pd.concat([home, away], ignore_index=True)
    tl = tl.drop_duplicates(["team", "gid"]).sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tl["total"] = tl["team_pts"] + tl["opp_pts"]
    tl["margin"] = tl["team_pts"] - tl["opp_pts"]
    tl["date_dt"] = pd.to_datetime(tl["date"])
    gb = tl.groupby("team", sort=False)
    tl["pace10_prior"] = gb["total"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tl["def10_prior"] = gb["opp_pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tl["margin10_prior"] = gb["margin"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    return tl


def asof_team_lookup(tl, team_s, date_s):
    """Return prior pace10/def10/margin10 for team(s) as of date_s (exact row features exclude current game)."""
    # Build per-team sorted frames and merge_asof
    t = pd.DataFrame({"team": pd.Series(team_s).astype(str).map(fix_team).values,
                      "date_dt": pd.to_datetime(pd.Series(date_s).astype(str)).values})
    t["_row"] = np.arange(len(t))
    lg = tl[["team", "date_dt", "pace10_prior", "def10_prior", "margin10_prior", "home", "opp"]].sort_values("date_dt")
    t = t.sort_values("date_dt")
    m = pd.merge_asof(t, lg, on="date_dt", by="team", direction="backward", allow_exact_matches=True)
    m = m.sort_values("_row").reset_index(drop=True)
    return m


def build_box_features():
    log("build box_features")
    bp = pd.read_parquet(BOXPG)
    bp = bp.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["date_et"] = bp["date_et"].astype(str)
    bp["team"] = bp["team"].astype(str).map(fix_team)
    keep = ["gid", "pid", "date_et", "season_label", "team", "pts", "reb", "ast", "min",
            "fga", "fta", "tov", "tpm", "starter"]
    bp = bp[keep].copy()
    bp["src"] = "box_pg"
    # extend with nba_box_player_games rows missing from box_pg (Dec 24-26 and any gaps), played only
    nb = pd.read_parquet(NBG)
    nb["gid"] = nb["game_id"].astype(str)
    nb["pid"] = nb["pid"].astype(str)
    nb["date_et"] = nb["date"].astype(str)
    nb["team"] = nb["team"].astype(str).map(fix_team)
    nb = nb[(nb["dnp"] == False) & (nb["minutes"] > 0)].copy()
    key_existing = set(zip(bp["gid"], bp["pid"]))
    nb["_key"] = list(zip(nb["gid"], nb["pid"]))
    add = nb[~nb["_key"].isin(key_existing)].copy()
    if len(add):
        def season_from_date(d):
            y, m = int(d[:4]), int(d[5:7])
            start = y if m >= 10 else y - 1
            return f"{start}-{str(start + 1)[2:]}"
        add2 = pd.DataFrame({
            "gid": add["gid"].values, "pid": add["pid"].values,
            "date_et": add["date_et"].values,
            "season_label": [season_from_date(x) for x in add["date_et"]],
            "team": add["team"].values,
            "pts": add["pts"].values, "reb": add["reb"].values, "ast": add["ast"].values,
            "min": add["minutes"].values,
            "fga": np.nan, "fta": np.nan, "tov": np.nan,
            "tpm": add["tpm"].values, "starter": add["starter"].values,
            "src": "nbg_add",
        })
        box = pd.concat([bp, add2], ignore_index=True)
    else:
        box = bp
    box = box.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box = box.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    box["date_dt"] = pd.to_datetime(box["date_et"])

    gb = box.groupby("pid", sort=False)
    # rest / b2b / games prior
    prev_date = gb["date_dt"].shift(1)
    rest = (box["date_dt"] - prev_date).dt.days.astype(float)
    box["rest_days"] = rest.clip(0, 30).fillna(10.0)
    box["b2b"] = ((rest <= 1) & rest.notna()).astype(float)
    box["games_prior"] = gb.cumcount().astype(float)

    # lagged stats rolling means
    for src, wins, nm in [
        ("min", [5, 10, 20], "min_mean"),
        ("pts", [5, 10, 20], "pts_mean"),
        ("reb", [5, 10, 20], "reb_mean"),
        ("ast", [5, 10, 20], "ast_mean"),
        ("starter", [10], "starter_rate"),
    ]:
        lag = gb[src].shift(1)
        for w in wins:
            box[f"{nm}{w}"] = lag.groupby(box["pid"]).transform(
                lambda x, w=w: x.rolling(w, min_periods=1).mean())

    box["min_std10"] = gb["min"].shift(1).groupby(box["pid"]).transform(
        lambda x: x.rolling(10, min_periods=3).std())
    box["min_mean3"] = gb["min"].shift(1).groupby(box["pid"]).transform(
        lambda x: x.rolling(3, min_periods=1).mean())
    box["rotation_min_trend"] = box["min_mean3"] - box["min_mean10"]

    # shot-diet / luck / usage candidates (all lagged rolling 10)
    fga = box["fga"].astype(float)
    three_rate = box["tpm"].astype(float) / np.maximum(fga, 1.0)
    three_rate = three_rate.where(fga.notna())
    box["_three_rate"] = three_rate
    box["shot_diet_3p_rate"] = (box["_three_rate"].groupby(box["pid"]).shift(1)
                               .groupby(box["pid"]).transform(lambda x: x.rolling(10, min_periods=1).mean()))
    resid = box["pts"].astype(float) - (2.0 * fga + box["tpm"].astype(float) + box["fta"].astype(float))
    box["_luck_resid"] = resid.where(fga.notna())
    box["shot_luck_resid"] = (box["_luck_resid"].groupby(box["pid"]).shift(1)
                             .groupby(box["pid"]).transform(lambda x: x.rolling(10, min_periods=1).mean()))
    usage = (box["fga"].astype(float) + 0.44 * box["fta"].astype(float) + box["tov"].astype(float)) / np.maximum(box["min"].astype(float), 1.0)
    box["_usage"] = usage.where(box["fga"].notna())
    box["usage_per_min10"] = (box["_usage"].groupby(box["pid"]).shift(1)
                             .groupby(box["pid"]).transform(lambda x: x.rolling(10, min_periods=1).mean()))

    # fatigue: prior games in last 7 days
    gl7 = np.zeros(len(box), dtype=float)
    dates_arr = box["date_dt"].values.astype("datetime64[D]")
    for _, idx in box.groupby("pid", sort=False).indices.items():
        idx = np.asarray(idx)
        d = dates_arr[idx]
        for j in range(len(idx)):
            if j == 0:
                continue
            gl7[idx[j]] = float(np.sum((d[j] - d[:j]) <= np.timedelta64(7, "D")))
    box["fatigue_games_last7"] = gl7

    # team context from nba_games team log
    tl = build_team_log()
    own = asof_team_lookup(tl, box["team"].values, box["date_et"].values)
    box["home"] = own["home"].values
    box["team_pace10"] = own["pace10_prior"].values
    box["team_margin10"] = own["margin10_prior"].values
    box["opp"] = own["opp"].values
    opp = asof_team_lookup(tl, box["opp"].fillna("").values, box["date_et"].values)
    box["opp_def10"] = opp["def10_prior"].values
    box["opp_pace10"] = opp["pace10_prior"].values
    # drop temp cols
    box = box.drop(columns=["_three_rate", "_luck_resid", "_usage"])
    box["home"] = pd.to_numeric(box["home"], errors="coerce")
    box.to_parquet(WORK / "box_features.parquet", index=False)
    log(f"box_features rows={len(box)} seasons={box.season_label.value_counts().to_dict()} "
        f"feature_na={box[ALL_FEATS].isna().mean().round(3).to_dict()}")
    return box


# --------------------------------------------------------------------------- historical real-vig legs panel
def build_hist_panel(name_pid):
    log("build hist panel from nba_hist_legs")
    box = pd.read_parquet(WORK / "box_features.parquet")
    legs = pd.read_parquet(HISTLEGS)
    legs["side"] = legs["side"].astype(str).str.upper()
    legs = legs[legs["side"].isin(["YES", "NO"])].copy()
    legs["stat"] = legs["market"].astype(str).map({"pts": "pts", "reb": "reb", "ast": "ast"})
    legs = legs[legs["stat"].notna()].copy()
    legs["pkey"] = legs["player_key"].map(norm_key)
    legs["pid"] = legs["pkey"].map(name_pid)
    miss_pid = legs["pid"].isna().sum()
    legs = legs[legs["pid"].notna()].copy()
    legs["gid"] = legs["gid"].astype(str)
    legs["date"] = legs["date"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    feat_cols = ["gid", "pid", "date_et"] + ALL_FEATS + ["team", "opp", "season_label"]
    feat = box[feat_cols].drop_duplicates(["gid", "pid"])
    legs = legs.merge(feat, on=["gid", "pid"], how="left", suffixes=("", "_box"))
    # fill from pid+date if gid didn't match
    fallback = box[["pid", "date_et"] + ALL_FEATS].drop_duplicates(["pid", "date_et"])
    miss_mask = legs["pts_mean10"].isna()
    if miss_mask.any():
        fb = fallback.rename(columns={c: c + "_fb" for c in ALL_FEATS} | {"date_et": "date_et_fb"})
        tmp = legs.loc[miss_mask, ["pid", "date"]].merge(
            fb, left_on=["pid", "date"], right_on=["pid", "date_et_fb"], how="left")
        for c in ALL_FEATS:
            vals = pd.Series(tmp[c + "_fb"].values, index=legs.index[miss_mask])
            legs.loc[miss_mask, c] = legs.loc[miss_mask, c].fillna(vals)
    legs["has_feat"] = legs["pts_mean10"].notna()
    legs["ask"] = pd.to_numeric(legs["ask"], errors="coerce")
    legs["fair"] = pd.to_numeric(legs["fair"], errors="coerce")
    legs["line"] = pd.to_numeric(legs["line"], errors="coerce")
    legs["hit"] = pd.to_numeric(legs["hit"], errors="coerce").fillna(0).astype(int)
    legs = legs[(legs["ask"] > 0.01) & (legs["ask"] < 0.99)].copy()
    legs["fee"] = fee_taker(legs["ask"].values)
    legs["y"] = legs["hit"].astype(float)
    out_cols = ["season", "date", "gid", "pid", "player_key", "stat", "side", "line", "ask", "fair", "hit", "y",
                "fee", "actual", "team", "opponent"] + ALL_FEATS
    legs = legs[out_cols].reset_index(drop=True)
    legs.to_parquet(WORK / "hist_panel.parquet", index=False)
    log(f"hist_panel rows={len(legs)} feat_match={legs['pts_mean10'].notna().mean():.3f} "
        f"seasons={legs.season.value_counts().to_dict()} markets={legs.stat.value_counts().to_dict()} miss_pid_dropped={miss_pid}")
    return legs


# --------------------------------------------------------------------------- F3 coverage audit
def build_f3_audit():
    log("build F3 full coverage audit")
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, ticker, game_id, game_start_utc, game_date_pt,
             minutes_to_tip, side, bid, ask, ask_valid, model_p
      FROM read_parquet('{QTL_DIR}/snap_*.parquet', union_by_name=True)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0 AND side='yes'
    ), r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT sport, series, ticker, game_id, game_start_utc, game_date_pt, bid, ask, model_p
    FROM r WHERE rn=1
    """
    df = con.execute(q).fetchdf()
    con.close()
    res, latest_settled = read_results()
    df["result"] = df["ticker"].map(res)
    df = df[df["result"].isin(["yes", "no"])].copy()
    df["slate_date"] = pd.to_datetime(df["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["mismatch_pt"] = (df["game_date_pt"].astype(str).str[:10] != df["slate_date"]).astype(int)
    audit = {
        "settled_side_legs": int(len(df)),
        "tickers": int(df["ticker"].nunique()),
        "dates": int(df["slate_date"].nunique()),
        "date_min": str(df["slate_date"].min()),
        "date_max": str(df["slate_date"].max()),
        "games": int(df["game_id"].nunique()),
        "sports": df["sport"].value_counts().to_dict(),
        "model_p_served_rows": int(df["model_p"].notna().sum()),
        "et_vs_game_date_pt_mismatches": int(df["mismatch_pt"].sum()),
        "latest_settled_et_from_results": latest_settled,
        "f3_gate_pass": bool(df["slate_date"].nunique() >= 15 and len(df) >= 23000),
    }
    with open(WORK / "f3_audit.json", "w") as f:
        json.dump(audit, f, indent=2)
    log(f"F3 audit: rows={audit['settled_side_legs']} tickers={audit['tickers']} dates={audit['dates']} gate={audit['f3_gate_pass']}")
    return audit


# --------------------------------------------------------------------------- Dec-2026 ladder panel
def build_dec_panel(name_pid):
    log("build Dec-2026 NBA props ladder panel")
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, event_ticker, ticker,
             game_id, game_start_utc, game_date_pt, minutes_to_tip, yes_bid, yes_ask, no_bid, no_ask,
             mid, model_p, proj_minutes, injury_status, line, strike_type, player, team
      FROM read_parquet('{QTL_DIR}/snap_*.parquet', union_by_name=True)
      WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB','KXNBAAST')
        AND pregame = true AND side='yes' AND ask_valid = true AND minutes_to_tip > 0
    ), r AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT * EXCEPT (rn) FROM r WHERE rn=1
    """
    r = con.execute(q).fetchdf()
    con.close()
    log(f"latest rungs rows={len(r)}")
    r["game_start_utc"] = r["game_start_utc"].astype(str)
    r["et_date"] = pd.to_datetime(r["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    r["payload"] = r["ticker"].astype(str).str.extract(r"-(26[A-Z]{3}\d{2})")[0]
    r["team"] = r["team"].astype(str).map(fix_team)
    r["game_id"] = r["game_id"].astype(str)
    r["stat"] = r["series"].map(SERIES_TO_STAT)
    r["pkey"] = r["player"].map(norm_key)
    r["pid"] = r["pkey"].map(name_pid)
    r["yes_bid"] = pd.to_numeric(r["yes_bid"], errors="coerce")
    r["yes_ask"] = pd.to_numeric(r["yes_ask"], errors="coerce")
    r["no_bid"] = pd.to_numeric(r["no_bid"], errors="coerce")
    r["no_ask"] = pd.to_numeric(r["no_ask"], errors="coerce")
    r["line"] = pd.to_numeric(r["line"], errors="coerce")
    r["mid"] = ((r["yes_bid"] + r["yes_ask"]) / 2.0).clip(0, 1)
    r["spread"] = (r["yes_ask"] - r["yes_bid"]).clip(lower=0)
    r["fee_yes"] = fee_taker(r["yes_ask"])
    r["fee_no"] = fee_taker(r["no_ask"])
    # outcomes: results.jsonl primary, box fallback for played players (Dec 14 etc.)
    res, latest_settled = read_results()
    r["result"] = r["ticker"].map(res)
    nbg = pd.read_parquet(NBG)
    nbg["game_id"] = nbg["game_id"].astype(str)
    nbg["pkey"] = nbg["player"].map(norm_key)
    nbg["date_b"] = nbg["date"].astype(str)
    nbx = nbg[["game_id", "pkey", "dnp", "pts", "reb", "ast", "minutes"]].drop_duplicates(["game_id", "pkey"])
    r = r.merge(nbx, on=["game_id", "pkey"], how="left")
    r["actual"] = np.where(r["stat"] == "pts", r["pts"], np.where(r["stat"] == "reb", r["reb"], r["ast"]))
    r["hit_box"] = np.where((r["dnp"] == False) & r["actual"].notna() & (r["minutes"] > 0),
                            (r["actual"] >= (r["line"] + 0.5)).astype(float), np.nan)
    r["dnp_flag"] = (r["dnp"] == True).astype(int)
    r["hit_res"] = np.where(r["result"] == "yes", 1.0, np.where(r["result"] == "no", 0.0, np.nan))
    r["hit_final"] = np.where(r["hit_res"].notna(), r["hit_res"], r["hit_box"])
    # agreement stats
    both = r[r["hit_res"].notna() & r["hit_box"].notna()]
    agree = float((both["hit_res"] == both["hit_box"]).mean()) if len(both) else None
    mismatch = int((both["hit_res"] != both["hit_box"]).sum())
    # exclude DNP and scalar/void; outcome filter
    r = r[r["dnp_flag"] == 0].copy()
    r = r[r["result"] != "scalar"].copy()
    r["outcome_source"] = np.where(r["hit_res"].notna(), "results_jsonl",
                                   np.where(r["hit_box"].notna(), "box_score_fallback", "missing"))
    before_out = len(r)
    r = r[r["hit_final"].notna()].copy()
    log(f"dec outcomes: settled={len(r)} of {before_out} (box/result agree={agree} mismatches={mismatch})")
    # universe filters
    r["is_universe"] = ((r["spread"] <= 0.050001) & (r["yes_ask"] > 0.05) & (r["yes_ask"] < 0.99)).astype(int)
    r = r[r["is_universe"] == 1].copy()
    r = r[r["pid"].notna()].copy()
    # fixed split window
    test_end = r.loc[r["et_date"] >= TEST_START, "et_date"].max()
    r["split"] = np.where((r["et_date"] >= TRAIN_START) & (r["et_date"] <= TRAIN_END), "train",
                          np.where((r["et_date"] >= TEST_START) & (r["et_date"] <= test_end), "test", "other"))
    r = r[r["split"].isin(["train", "test"])].copy()
    log(f"dec panel filtered rows={len(r)} test_end={test_end} "
        f"train={int((r.split=='train').sum())} test={int((r.split=='test').sum())} "
        f"test_dates={sorted(r.loc[r.split=='test','et_date'].unique().tolist())}")

    # merge box player features as-of (strictly causal table)
    box = pd.read_parquet(WORK / "box_features.parquet")
    box["pid"] = box["pid"].astype(str)
    box["date_dt"] = pd.to_datetime(box["date_et"])
    r["date_dt"] = pd.to_datetime(r["et_date"])
    bf = box[["pid", "date_dt", "date_et"] + ALL_FEATS].copy()
    bf = bf.sort_values(["date_dt", "pid"])
    r = r.sort_values(["date_dt", "pid"])
    r = pd.merge_asof(r, bf.drop(columns=["date_et"]).rename(columns={"date_dt": "feat_date_dt"}),
                      left_on="date_dt", right_on="feat_date_dt", by="pid", direction="backward",
                      allow_exact_matches=True)
    # recompute rest/b2b relative to quote date when feature row is older
    last_gap = (r["date_dt"] - r["feat_date_dt"]).dt.days
    r["rest_days"] = pd.to_numeric(r["rest_days"], errors="coerce")
    r["rest_days"] = np.where(last_gap > 0, last_gap.fillna(10).clip(0, 30), r["rest_days"])
    r["b2b"] = ((r["rest_days"] <= 1) & (r["rest_days"] >= 0)).astype(float)
    # team context as-of quote date (nba_games dates through Dec-26; missing -> prior)
    tl = build_team_log()
    own = asof_team_lookup(tl, r["team"].values, r["et_date"].values)
    r["home"] = own["home"].values
    r["team_pace10"] = own["pace10_prior"].values
    r["team_margin10"] = own["margin10_prior"].values
    r["opp"] = own["opp"].values
    # opponent parse from event_ticker (e.g. KXNBAPTS-26DEC14PHIORL)
    def parse_opp(ev, team):
        s = str(ev)
        if "-" not in s:
            return None
        tail = s.split("-")[-1]
        m = re.search(r"26[A-Z]{3}(\w{6})$", tail)
        if not m:
            return None
        codes = m.group(1)
        a, b = codes[:3], codes[3:]
        t = fix_team(team)
        if t == fix_team(a):
            return fix_team(b)
        if t == fix_team(b):
            return fix_team(a)
        return None
    r["opp"] = r["opp"].fillna(pd.Series([parse_opp(e, t) for e, t in zip(r["event_ticker"], r["team"])], index=r.index))
    # fix well-known Kalshi code mapping if needed (GS/GSW, NY/NYK, SA/SAS, NO/NOP, WSH/WAS, UTA/UTAH)
    opp_fix = {"GSW": "GS", "NYK": "NY", "SAS": "SA", "NOP": "NO", "WAS": "WSH"}
    r["opp"] = r["opp"].astype(str).replace(opp_fix).replace("nan", np.nan)
    opp = asof_team_lookup(tl, r["opp"].fillna("").values, r["et_date"].values)
    r["opp_def10"] = opp["def10_prior"].values
    r["opp_pace10"] = opp["pace10_prior"].values
    # B1 market close from sharp_event_odds (close consensus) for test window
    log("building B1 close from sharp_event_odds")
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'; SET threads=1;")
    qb = f"""
    SELECT commence_time, bookmaker, market, outcome, player, point, price
    FROM read_parquet('{SHARP}')
    WHERE sport='nba' AND kind='close'
      AND market IN ('player_points','player_rebounds','player_assists',
                     'player_points_alternate','player_rebounds_alternate','player_assists_alternate')
      AND commence_time >= '2026-12-11' AND commence_time < '2026-12-29'
    """
    sh = con.execute(qb).fetchdf()
    con.close()
    if len(sh):
        sh["et_date"] = pd.to_datetime(sh["commence_time"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        sh["stat"] = sh["market"].str.replace("player_", "", regex=False).str.replace("_alternate", "", regex=False).map(
            {"points": "pts", "rebounds": "reb", "assists": "ast"})
        sh["outcome"] = sh["outcome"].astype(str).str.lower()
        sh = sh[sh["outcome"].isin(["over", "under"])].copy()
        sh["price"] = pd.to_numeric(sh["price"], errors="coerce")
        sh["point"] = pd.to_numeric(sh["point"], errors="coerce")
        sh = sh.dropna(subset=["price", "point"])
        sh["imp"] = np.where(sh["price"] > 0, 100.0 / (sh["price"] + 100.0), -sh["price"] / (-sh["price"] + 100.0))
        sh["pid"] = sh["player"].map(norm_key).map(name_pid)
        sh = sh[sh["pid"].notna()].copy()
        piv = sh.pivot_table(index=["stat", "pid", "point", "et_date", "bookmaker"],
                             columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "over" in piv.columns and "under" in piv.columns:
            piv = piv.dropna(subset=["over", "under"]).copy()
            piv["p_over"] = piv["over"] / (piv["over"] + piv["under"])
            b1 = piv.groupby(["stat", "pid", "point", "et_date"]).agg(
                b1_p_yes=("p_over", "mean"), b1_books=("p_over", "size")).reset_index()
            b1["line"] = b1["point"].astype(float)
            r["line"] = r["line"].astype(float)
            r = r.merge(b1[["stat", "pid", "line", "et_date", "b1_p_yes", "b1_books"]],
                        on=["stat", "pid", "line", "et_date"], how="left")
        else:
            r["b1_p_yes"] = np.nan
            r["b1_books"] = np.nan
    else:
        r["b1_p_yes"] = np.nan
        r["b1_books"] = np.nan
    r["b1_avail"] = r["b1_p_yes"].notna().astype(int)
    r["has_feat"] = r["pts_mean10"].notna().astype(int)
    r = r.sort_values(["split", "et_date", "game_id", "series", "player", "line"]).reset_index(drop=True)
    keep_cols = ["split", "et_date", "payload", "game_id", "event_ticker", "series", "stat",
                 "ticker", "player", "pkey", "pid", "team", "opp", "line",
                 "snapshot_id", "snapshot_ts_utc", "game_start_utc", "minutes_to_tip",
                 "yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "spread",
                 "model_p", "proj_minutes", "injury_status", "fee_yes", "fee_no",
                 "result", "outcome_source", "actual", "dnp_flag", "hit_final",
                 "b1_p_yes", "b1_books", "b1_avail", "has_feat"] + ALL_FEATS
    keep_cols = [c for c in keep_cols if c in r.columns]
    r = r[keep_cols].copy()
    r.to_parquet(WORK / "dec_panel.parquet", index=False)
    split_info = {
        "train_dates": sorted(r.loc[r.split == "train", "et_date"].unique().tolist()),
        "test_dates": sorted(r.loc[r.split == "test", "et_date"].unique().tolist()),
        "test_end": str(test_end),
        "latest_settled_et_from_results": latest_settled,
        "rows_total": int(len(r)),
        "train_rows": int((r.split == "train").sum()),
        "test_rows": int((r.split == "test").sum()),
        "test_dates_n": int(r.loc[r.split == "test", "et_date"].nunique()),
        "test_games_n": int(r.loc[r.split == "test", "game_id"].nunique()),
        "b1_avail_test_frac": float(r.loc[r.split == "test", "b1_avail"].mean()),
        "has_feat_test_frac": float(r.loc[r.split == "test", "has_feat"].mean()),
        "outcome_source_counts_test": r.loc[r.split == "test", "outcome_source"].value_counts().to_dict(),
        "box_result_agree": agree,
        "box_result_mismatch": mismatch,
    }
    with open(WORK / "dec_build_info.json", "w") as f:
        json.dump(split_info, f, indent=2)
    log(f"dec_panel saved rows={len(r)} test_dates={split_info['test_dates_n']} "
        f"test_rows={split_info['test_rows']} feat={split_info['has_feat_test_frac']:.3f} "
        f"b1={split_info['b1_avail_test_frac']:.3f}")
    return r


def stage_build():
    name_pid = build_name_maps()
    with open(WORK / "name_pid.json", "w") as f:
        json.dump(name_pid, f)
    build_box_features()
    build_hist_panel(name_pid)
    build_f3_audit()
    build_dec_panel(name_pid)
    log("build stage done")


# --------------------------------------------------------------------------- model training
STAT_SCALE = np.array([10.0, 5.0, 4.0], dtype=np.float32)


def fit_scaler(X):
    X = np.asarray(X, dtype=float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med)
    mu = Xf.mean(0)
    sd = Xf.std(0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return med, mu, sd


def apply_scaler(X, med, mu, sd):
    X = np.asarray(X, dtype=float)
    Xf = np.where(np.isfinite(X), X, med)
    return np.clip((Xf - mu) / sd, -8.0, 8.0)


def _make_net(d_in, hidden=64, drop=0.10):
    import torch
    import torch.nn as nn

    class QuantileNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.trunk = nn.Sequential(
                nn.Linear(d_in, hidden), nn.ReLU(), nn.Dropout(drop),
                nn.Linear(hidden, hidden), nn.ReLU(),
            )
            self.heads = nn.ModuleList([nn.Linear(hidden, len(QUANTILES)) for _ in range(len(STATS))])
            for h in self.heads:
                nn.init.zeros_(h.weight)
                with torch.no_grad():
                    b = torch.full((len(QUANTILES),), -2.0)
                    b[0] = 0.0
                    h.bias.copy_(b)
            self.register_buffer("scale", torch.tensor(STAT_SCALE))

        def forward(self, x):
            z = self.trunk(x)
            outs = []
            for i, h in enumerate(self.heads):
                raw = h(z)
                base = torch.nn.functional.softplus(raw[:, :1])
                inc = torch.nn.functional.softplus(raw[:, 1:]) + 1e-3
                q = torch.cumsum(torch.cat([base, inc], dim=1), dim=1) * self.scale[i]
                outs.append(q)
            return torch.stack(outs, dim=1)

    return QuantileNet()


def train_qnet(box_train, y_df, feats, seed=SEED, epochs=32, batch=1024, lr=1.2e-3, hidden=64, drop=0.10):
    import torch
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    np.random.seed(seed)
    X = box_train[feats].to_numpy(dtype=float)
    y = y_df[STATS].to_numpy(dtype=float)
    med, mu, sd = fit_scaler(X)
    Xs = apply_scaler(X, med, mu, sd)
    net = _make_net(X.shape[1], hidden=hidden, drop=drop)
    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=1e-4)
    taus = torch.tensor(QUANTILES, dtype=torch.float32)
    scales = torch.tensor(STAT_SCALE, dtype=torch.float32)
    Xt = torch.tensor(Xs, dtype=torch.float32)
    yt = torch.tensor(y, dtype=torch.float32)
    n = len(Xt)
    net.train()
    for ep in range(epochs):
        perm = torch.randperm(n)
        for start in range(0, n, batch):
            b = perm[start:start + batch]
            q = net(Xt[b])  # B,3,K
            err = yt[b].unsqueeze(-1) - q
            pin = torch.maximum(taus * err, (taus - 1.0) * err).mean(dim=(0, 2))
            loss = (pin / scales).sum()
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    return net, (med, mu, sd)


def qnet_predict_q(model, scaler, df, feats, batch=8192):
    import torch
    med, mu, sd = scaler
    Xs = apply_scaler(df[feats].to_numpy(dtype=float), med, mu, sd)
    out = []
    with torch.no_grad():
        for start in range(0, len(Xs), batch):
            xb = torch.tensor(Xs[start:start + batch], dtype=torch.float32)
            out.append(model(xb).numpy())
    return np.concatenate(out, axis=0) if out else np.zeros((0, len(STATS), len(QUANTILES)))


def probs_from_quantiles(qstats, stat_idx, lines):
    """qstats: (N,3,K) monotone quantiles; stat_idx: 0/1/2; lines: Kalshi line (threshold-0.5)."""
    stat_idx = np.asarray(stat_idx, dtype=int)
    lines = np.asarray(lines, dtype=float)
    N = len(lines)
    out = np.empty(N, dtype=float)
    caps = np.array([QCAP[s] for s in STATS], dtype=float)
    tp_base = np.concatenate([[0.0], QUANTILES, [1.0]])
    for si in range(len(STATS)):
        m = stat_idx == si
        if not m.any():
            continue
        q = qstats[m, si, :].astype(float)
        q_last = np.maximum(q[:, -1], q[:, -2] + 1e-3)
        cap = np.maximum(caps[si], q_last + 0.5)
        qp = np.column_stack([np.zeros(len(q)), q, cap])
        tp = np.tile(tp_base, (len(q), 1))
        x = lines[m]
        idx = np.sum(qp < x[:, None], axis=1) - 1
        idx = np.clip(idx, 0, qp.shape[1] - 2)
        rows = np.arange(len(q))
        lo = qp[rows, idx]
        hi = qp[rows, idx + 1]
        tlo = tp[rows, idx]
        thi = tp[rows, idx + 1]
        frac = np.where(hi > lo, (x - lo) / np.maximum(hi - lo, 1e-9), 0.0)
        F = np.clip(tlo + frac * (thi - tlo), 0.0, 1.0)
        p = 1.0 - F
        p = np.where(x <= 0, 1.0, p)
        p = np.where(x >= cap, 0.0, p)
        out[m] = np.clip(p, 1e-6, 1.0 - 1e-6)
    return out


def fit_gbdt(box_train, feats, lines_grid, seed=SEED, n_rep=3, max_iter=90):
    from sklearn.ensemble import HistGradientBoostingClassifier
    models = {}
    for si, stat in enumerate(STATS):
        rng = np.random.default_rng(seed + 17 * si)
        base_X = box_train[feats].to_numpy(dtype=np.float32)
        ystat = box_train[stat].to_numpy(dtype=float)
        grid = np.asarray(lines_grid[stat], dtype=np.float32)
        Xs, ys = [], []
        for _ in range(n_rep):
            l = rng.choice(grid, size=len(box_train)).astype(np.float32)
            Xr = np.column_stack([base_X, l]).astype(np.float32)
            yr = (ystat >= (l + 0.5)).astype(np.int8)
            Xs.append(Xr)
            ys.append(yr)
        Xall = np.vstack(Xs)
        yall = np.concatenate(ys)
        clf = HistGradientBoostingClassifier(
            max_iter=max_iter, learning_rate=0.08, max_leaf_nodes=31,
            min_samples_leaf=40, l2_regularization=1.0, random_state=seed + si,
            early_stopping=False,
        )
        clf.fit(Xall, yall)
        models[stat] = clf
        del Xall, yall, Xs, ys, base_X
    return models


def predict_gbdt(models, df, feats, stat_series, line_series):
    base_X = df[feats].to_numpy(dtype=np.float32)
    stat_arr = np.asarray(stat_series.astype(str))
    line_arr = np.asarray(line_series, dtype=np.float32)
    out = np.empty(len(df), dtype=float)
    for stat in STATS:
        m = stat_arr == stat
        if not m.any():
            continue
        X = np.column_stack([base_X[m], line_arr[m]]).astype(np.float32)
        out[m] = models[stat].predict_proba(X)[:, 1]
    return np.clip(out, 1e-6, 1.0 - 1e-6)


def loss_pair(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return brier, ll


def stage_train():
    import torch
    torch.set_num_threads(1)
    log("stage train: load panels")
    box = pd.read_parquet(WORK / "box_features.parquet")
    hist = pd.read_parquet(WORK / "hist_panel.parquet")
    dec = pd.read_parquet(WORK / "dec_panel.parquet")
    box["date_et"] = box["date_et"].astype(str)
    hist = hist[hist["has_feat"] == 1].copy() if "has_feat" in hist.columns else hist[hist["pts_mean10"].notna()].copy()
    lines_grid = {s: sorted(dec.loc[dec["stat"] == s, "line"].dropna().unique().tolist()) for s in STATS}
    log(f"lines_grid={lines_grid}")

    # valid training rows for distributional net (played games, finite targets)
    box_ok = box[box[STATS].notna().all(axis=1)].copy()
    log(f"box_ok rows={len(box_ok)} seasons={box_ok.season_label.value_counts().to_dict()}")

    # ---------------- historical expanding season WF
    hist_frames = []
    wf_meta = []
    cand_names = ["base"] + [f"cand_{c}" for c in CAND_FEATS] + ["full"]
    feat_map = {"base": BASE_FEATS, "full": ALL_FEATS}
    for c in CAND_FEATS:
        feat_map[f"cand_{c}"] = BASE_FEATS + [c]
    for test_season in ["2024-25", "2025-26"]:
        train_seasons = [s for s in HIST_SEASONS if s < test_season]
        btr = box_ok[box_ok["season_label"].isin(train_seasons)].copy()
        log(f"WF fold test={test_season} train_seasons={train_seasons} train_rows={len(btr)}")
        te = hist[hist["season"] == test_season].copy()
        stat_idx = te["stat"].map({"pts": 0, "reb": 1, "ast": 2}).to_numpy()
        lines = te["line"].to_numpy(float)
        fitted = {}
        for nm in cand_names:
            feats = feat_map[nm]
            net, sc = train_qnet(btr, btr[STATS], feats, seed=SEED + 101 * len(feats) + len(test_season))
            qstats = qnet_predict_q(net, sc, te, feats)
            te[f"p_{nm}"] = probs_from_quantiles(qstats, stat_idx, lines)
            fitted[nm] = feats
            log(f"  qnet {nm} done rows={len(te)}")
        log("  fitting GBDT baseline fold")
        gm = fit_gbdt(btr, ALL_FEATS, lines_grid, seed=SEED + 7)
        te["p_gbdt"] = predict_gbdt(gm, te, ALL_FEATS, te["stat"], te["line"])
        log(f"  GBDT fold done rows={len(te)}")
        save_cols = ["season", "date", "gid", "pid", "stat", "side", "line", "ask", "fair", "hit", "fee", "actual"] + \
            [c for c in ["p_base", "p_full"] + [f"p_cand_{c}" for c in CAND_FEATS] + ["p_gbdt"] if c in te.columns]
        te = te[[c for c in save_cols if c in te.columns]].copy()
        hist_frames.append(te)
        wf_meta.append({"test_season": test_season, "train_seasons": train_seasons,
                        "n_train": int(len(btr)), "n_test": int(len(te))})
    hist_preds = pd.concat(hist_frames, ignore_index=True)
    hist_preds["p_side_full"] = np.where(hist_preds["side"].eq("YES"), hist_preds["p_full"], 1.0 - hist_preds["p_full"])
    hist_preds["p_side_gbdt"] = np.where(hist_preds["side"].eq("YES"), hist_preds["p_gbdt"], 1.0 - hist_preds["p_gbdt"])
    hist_preds["fair_side"] = hist_preds["fair"].astype(float)
    hist_preds["hit_side"] = hist_preds["hit"].astype(float)
    hist_preds.to_parquet(WORK / "hist_preds.parquet", index=False)
    log(f"hist_preds saved rows={len(hist_preds)}")

    # ---------------- Dec-2026 fixed split model
    btr_dec = box_ok[
        box_ok["season_label"].isin(HIST_SEASONS) |
        ((box_ok["season_label"] == "2026-27") & (box_ok["date_et"] >= TRAIN_START) & (box_ok["date_et"] <= TRAIN_END))
    ].copy()
    btr_dec = btr_dec[~btr_dec["date_et"].isin(["2026-11-28", "2026-11-29"])].copy()
    log(f"Dec model train rows={len(btr_dec)} seasons={btr_dec.season_label.value_counts().to_dict()}")
    net_d, sc_d = train_qnet(btr_dec, btr_dec[STATS], ALL_FEATS, seed=SEED + 890)
    log("  Dec qnet done; fitting GBDT baseline")
    gm_d = fit_gbdt(btr_dec, ALL_FEATS, lines_grid, seed=SEED + 19)
    dte = dec[dec["split"] == "test"].copy()
    dte = dte[dte["has_feat"] == 1].copy()
    stat_idx = dte["stat"].map({"pts": 0, "reb": 1, "ast": 2}).to_numpy()
    lines = dte["line"].to_numpy(float)
    qstats_d = qnet_predict_q(net_d, sc_d, dte, ALL_FEATS)
    dte["p_qnet"] = probs_from_quantiles(qstats_d, stat_idx, lines)
    dte["p_gbdt"] = predict_gbdt(gm_d, dte, ALL_FEATS, dte["stat"], dte["line"])
    # optional served model comparison
    dte["p_served"] = pd.to_numeric(dte.get("model_p", np.nan), errors="coerce")
    # also train-split qnet predictions? not needed
    dte.to_parquet(WORK / "dec_preds.parquet", index=False)
    log(f"dec_preds saved rows={len(dte)} dates={dte.et_date.nunique()}")

    meta = {
        "hist_wf": wf_meta,
        "dec_train_rows": int(len(btr_dec)),
        "dec_train_seasons": btr_dec.season_label.value_counts().to_dict(),
        "dec_train_dates_2026": sorted(btr_dec.loc[btr_dec.season_label == "2026-27", "date_et"].unique().tolist()),
        "lines_grid": lines_grid,
        "features_base": BASE_FEATS,
        "features_candidates": CAND_FEATS,
        "features_full": ALL_FEATS,
        "quantiles": QUANTILES.tolist(),
        "stat_scale": STAT_SCALE.tolist(),
        "epochs_qnet": 32,
        "gbdt_max_iter": 90,
    }
    with open(WORK / "train_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    log("stage train done")


# --------------------------------------------------------------------------- eval helpers
def pava_decreasing(y):
    """Least-squares non-increasing isotonic fit in input order."""
    vals, wts = [], []
    for v in -np.asarray(y, dtype=float):
        vals.append(float(v))
        wts.append(1.0)
        while len(vals) > 1 and vals[-1] < vals[-2]:
            v2 = vals.pop(); w2 = wts.pop()
            v1 = vals.pop(); w1 = wts.pop()
            vals.append((v1 * w1 + v2 * w2) / (w1 + w2))
            wts.append(w1 + w2)
    out = []
    for v, w in zip(vals, wts):
        out.extend([-v] * int(round(w)))
    return np.asarray(out[:len(y)], dtype=float)


def make_placebo_rung(df_yes, pcol, series_col, price_col, seed=SEED):
    """Price-matched placebo: permute p within series x 0.05 price bands (rung level)."""
    out = df_yes[pcol].astype(float).copy()
    rng = np.random.default_rng(seed)
    band = np.floor(np.clip(df_yes[price_col].astype(float), 0, 1) / 0.05).astype(int)
    tmp = pd.DataFrame({"idx": np.arange(len(df_yes)), "s": df_yes[series_col].astype(str).values,
                        "b": band.values, "v": out.values})
    for _, grp in tmp.groupby(["s", "b"], sort=False):
        idx = grp["idx"].to_numpy()
        if len(idx) > 1:
            perm = rng.permutation(grp["v"].to_numpy())
            out.iloc[idx] = perm
    return out


def build_dec_side_frame(dec, p_yes_col, p_iso=None, p_extra=None):
    """Two side rows (yes/no) per Kalshi rung for fee-adjusted ROI evaluation."""
    d = dec.copy().reset_index(drop=True)
    p_yes = np.clip(d[p_yes_col].astype(float).values, 1e-6, 1 - 1e-6)
    base_cols = ["et_date", "game_id", "ticker", "series", "stat", "player", "line", "pid"]
    yes = d[base_cols].copy()
    yes["side"] = "yes"
    yes["p"] = p_yes
    yes["ask"] = d["yes_ask"].astype(float).values
    yes["mid"] = d["mid"].astype(float).values
    yes["hit"] = d["hit_final"].astype(float).values
    yes["fee"] = fee_taker(yes["ask"].values)
    if p_iso is not None:
        yes["p_iso"] = np.clip(np.asarray(p_iso, float), 1e-6, 1 - 1e-6)
    if p_extra is not None:
        yes["p_extra"] = np.clip(np.asarray(p_extra, float), 1e-6, 1 - 1e-6)
    no = d[base_cols].copy()
    no["side"] = "no"
    no["p"] = 1.0 - p_yes
    no["ask"] = d["no_ask"].astype(float).values
    no["mid"] = ((d["no_bid"].astype(float) + d["no_ask"].astype(float)) / 2.0).values
    no["hit"] = 1.0 - d["hit_final"].astype(float).values
    no["fee"] = fee_taker(no["ask"].values)
    if p_iso is not None:
        no["p_iso"] = np.clip(1.0 - np.asarray(p_iso, float), 1e-6, 1 - 1e-6)
    if p_extra is not None:
        no["p_extra"] = np.clip(1.0 - np.asarray(p_extra, float), 1e-6, 1 - 1e-6)
    side = pd.concat([yes, no], ignore_index=True)
    side = side[np.isfinite(side["p"]) & np.isfinite(side["ask"]) & np.isfinite(side["mid"]) & np.isfinite(side["hit"])].copy()
    side = side[(side["ask"] > 0.01) & (side["ask"] < 0.99)].copy()
    return side


def build_hist_side_frame(hist, p_yes_col, p_placebo_yes=None):
    d = hist.copy().reset_index(drop=True)
    out = d[["season", "date", "gid", "pid", "stat", "line", "side", "ticker"]].copy() if "ticker" in d.columns else d[["season", "date", "gid", "pid", "stat", "line", "side"]].copy()
    p_yes = np.clip(d[p_yes_col].astype(float).values, 1e-6, 1 - 1e-6)
    out["p"] = np.where(out["side"].eq("YES"), p_yes, 1.0 - p_yes)
    out["ask"] = d["ask"].astype(float).values
    out["mid"] = d["fair"].astype(float).values
    out["hit"] = d["hit"].astype(float).values
    out["fee"] = fee_taker(out["ask"].values)
    if p_placebo_yes is not None:
        pp = np.clip(np.asarray(p_placebo_yes, float), 1e-6, 1 - 1e-6)
        out["p_plac"] = np.where(out["side"].eq("YES"), pp, 1.0 - pp)
    out = out[np.isfinite(out["p"]) & np.isfinite(out["ask"]) & np.isfinite(out["mid"]) & np.isfinite(out["hit"])].copy()
    out = out[(out["ask"] > 0.01) & (out["ask"] < 0.99)].copy()
    return out


def eval_roi_cell(side, pcol, rule, thr, label, family, date_col="et_date", game_col="game_id"):
    p = side[pcol].astype(float).values
    ask = side["ask"].astype(float).values
    mid = side["mid"].astype(float).values
    hit = side["hit"].astype(float).values
    fee = side["fee"].astype(float).values
    edge = p - ask - fee
    if rule == "edge_gt_0":
        sel = edge > 0.0
    elif rule == "mid_gap":
        sel = (edge > 0.0) & ((p - mid) >= thr)
    elif rule == "ask_edge":
        sel = edge >= thr
    elif rule == "top_q":
        dev = np.abs(p - mid)
        qv = np.quantile(dev, 1.0 - thr) if len(dev) else np.inf
        sel = (edge > 0.0) & (dev >= qv)
    else:
        sel = np.zeros(len(side), dtype=bool)
    out = {"cell": label, "family": family, "rule": rule, "threshold": float(thr),
           "n": int(sel.sum()), "n_dates": 0, "n_games": 0, "n_series": 0,
           "hit": None, "avg_ask": None, "roi_post_fee": None, "roi_pre_fee": None,
           "profit_usd": 0.0, "capital_usd": 0.0,
           "ci_date_lo": None, "ci_date_hi": None, "p_date": None,
           "ci_game_lo": None, "ci_game_hi": None, "p_game": None, "p_used": None,
           "placebo_cell": None, "placebo_n": None, "placebo_roi_post_fee": None, "roi_minus_placebo": None}
    if out["n"] == 0:
        return out
    sub = side[sel].copy()
    av = sub["ask"].values
    hv = sub["hit"].values
    fv = sub["fee"].values
    profit = hv * (1.0 - av) - (1.0 - hv) * av - fv
    capital = av
    roi = float(profit.sum() / capital.sum())
    pre = float((hv - av).sum() / capital.sum())
    lo_d, hi_d, p_d = roi_bootstrap(profit, capital, sub[date_col].values, B=2000, seed=SEED + 1)
    lo_g, hi_g, p_g = roi_bootstrap(profit, capital, sub[game_col].values, B=2000, seed=SEED + 2)
    ps = [x for x in (p_d, p_g) if x is not None]
    out.update({
        "n": int(len(sub)), "n_dates": int(sub[date_col].nunique()), "n_games": int(sub[game_col].nunique()),
        "n_series": int(sub["series"].nunique()) if "series" in sub.columns else int(sub["stat"].nunique()),
        "hit": float(hv.mean()), "avg_ask": float(av.mean()),
        "profit_usd": float(profit.sum()), "capital_usd": float(capital.sum()),
        "roi_post_fee": roi, "roi_pre_fee": pre,
        "ci_date_lo": lo_d, "ci_date_hi": hi_d, "p_date": p_d,
        "ci_game_lo": lo_g, "ci_game_hi": hi_g, "p_game": p_g,
        "p_used": float(max(ps)) if ps else None,
    })
    return out


def append_ledger(ledger, family, cell_id, n, estimate, metric, p_value, p_date=None, p_game=None, extra=None):
    if p_value is None or not np.isfinite(p_value):
        return
    row = {"family": family, "cell_id": cell_id, "n": int(n), "estimate": float(estimate) if estimate is not None else None,
           "metric": metric, "p_value": float(p_value),
           "p_date": float(p_date) if p_date is not None and np.isfinite(p_date) else None,
           "p_game": float(p_game) if p_game is not None and np.isfinite(p_game) else None}
    if extra:
        row.update(extra)
    ledger.append(row)


def metric_cells(df, comparisons, subsets, family, game_col, date_col, ledger, boot=True, B=800, seed=SEED):
    cells = []
    for sub_name, sub_mask in subsets.items():
        sub = df[sub_mask].copy() if sub_mask is not None else df.copy()
        if len(sub) < 5:
            continue
        for mname, mcol, bname, bcol in comparisons:
            if mcol not in sub.columns or bcol not in sub.columns:
                continue
            mm = sub[mcol].notna() & np.isfinite(sub[mcol].astype(float))
            bm = sub[bcol].notna() & np.isfinite(sub[bcol].astype(float))
            ss = sub[mm & bm]
            if len(ss) < 5:
                continue
            p_model = ss[mcol].astype(float).values
            p_base = ss[bcol].astype(float).values
            y = ss[game_col].map(lambda x: x)  # no-op
            y = ss["_y"].values if "_y" in ss.columns else ss["hit_side"].values if "hit_side" in ss.columns else ss["hit"].values
            brier_m, ll_m = loss_pair(p_model, y)
            brier_b, ll_b = loss_pair(p_base, y)
            for metric_name, lm, lb in [("brier", brier_m, brier_b), ("logloss", ll_m, ll_b)]:
                d = lm - lb
                st = delta_stats(d, ss[game_col].values, ss[date_col].values, boot=boot, B=B, seed=seed)
                cell_id = f"{sub_name}|{mname}|vs|{bname}|{metric_name}"
                cell = {"family": family, "subset": sub_name, "model": mname, "baseline": bname,
                        "metric": metric_name, "n": int(len(ss)),
                        "n_dates": int(ss[date_col].nunique()), "n_games": int(ss[game_col].nunique()),
                        "loss_model": float(np.mean(lm)), "loss_baseline": float(np.mean(lb)),
                        **st}
                cells.append(cell)
                append_ledger(ledger, family, cell_id, len(ss), st["mean_delta"], metric_name,
                              st["p_used"], st["p_date"], st["p_game"],
                              extra={"model": mname, "baseline": bname, "metric": metric_name})
    return cells


def coherence_stats(df, pcols):
    out = {}
    ladders = 0
    viol = {c: 0 for c in pcols}
    maxv = {c: [] for c in pcols}
    ask_viol = 0
    iso_dev = []
    iso_vals = np.full(len(df), np.nan)
    for key, idx in df.groupby(["stat", "event_ticker", "player"], sort=False).groups.items():
        idx = np.asarray(list(idx))
        sub = df.loc[idx].sort_values("line")
        if len(sub) < 2:
            continue
        ladders += 1
        lines = sub["line"].astype(float).values
        mid = sub["mid"].astype(float).values
        ask = sub["yes_ask"].astype(float).values
        iso = pava_decreasing(mid)
        iso_vals[sub.index.to_numpy()] = np.clip(iso, 1e-4, 1 - 1e-4)
        iso_dev.append(float(np.mean(np.abs(mid - iso))))
        if np.any(np.diff(ask) > 1e-6):
            ask_viol += 1
        for c in pcols:
            p = sub[c].astype(float).values
            if np.any(~np.isfinite(p)):
                continue
            diff = np.diff(p)
            if np.any(diff > 1e-6):
                viol[c] += 1
            maxv[c].append(float(max(0.0, np.max(diff))) if len(diff) else 0.0)
    out["n_ladders"] = int(ladders)
    for c in pcols:
        out[c] = {
            "violation_ladders": int(viol[c]),
            "violation_rate": float(viol[c] / ladders) if ladders else None,
            "mean_max_violation": float(np.mean(maxv[c])) if maxv[c] else None,
            "max_violation": float(np.max(maxv[c])) if maxv[c] else None,
        }
    out["ask_violation_ladders"] = int(ask_viol)
    out["ask_violation_rate"] = float(ask_viol / ladders) if ladders else None
    out["iso_mid_mean_abs_dev"] = float(np.mean(iso_dev)) if iso_dev else None
    return out, iso_vals


def stage_eval():
    log("stage eval")
    hist = pd.read_parquet(WORK / "hist_preds.parquet")
    dec = pd.read_parquet(WORK / "dec_preds.parquet").reset_index(drop=True)
    dec["et_date"] = dec["et_date"].astype(str)
    dec["game_id"] = dec["game_id"].astype(str)
    ledger = []

    # ---------------- historical WF calibration metrics (side YES, real-vig fair baseline)
    hy = hist[hist["side"].eq("YES")].copy()
    hy["game_id"] = hy["gid"].astype(str)
    hy["et_date"] = hy["date"].astype(str)
    hy["_y"] = hy["hit"].astype(float)
    hist_subsets = {
        "ALL": None,
        "pts": hy["stat"].eq("pts").values,
        "reb": hy["stat"].eq("reb").values,
        "ast": hy["stat"].eq("ast").values,
        "2024-25": hy["season"].eq("2024-25").values,
        "2025-26": hy["season"].eq("2025-26").values,
    }
    hist_comps = [
        ("qnet_full", "p_full", "market_fair", "fair"),
        ("qnet_base", "p_base", "market_fair", "fair"),
        ("gbdt", "p_gbdt", "market_fair", "fair"),
        ("qnet_full", "p_full", "gbdt", "p_gbdt"),
    ]
    hist_cells = metric_cells(hy, hist_comps, hist_subsets, "hist_wf", "game_id", "et_date", ledger, boot=True, B=800)
    log(f"hist metric cells={len(hist_cells)}")

    # feature discovery: single candidate added to base, and full vs base (strict WF OOS)
    fd_comps = [(f"cand_{c}", f"p_cand_{c}", "base", "p_base") for c in CAND_FEATS] + [("qnet_full", "p_full", "base", "p_base")]
    fd_cells = metric_cells(hy, fd_comps, hist_subsets, "feature_discovery", "game_id", "et_date", ledger, boot=False)
    log(f"feature discovery cells={len(fd_cells)}")

    # ---------------- historical ROI at real-vig consensus_main asks (both sides)
    hist_yes = hist[hist["side"].eq("YES")].copy().reset_index(drop=True)
    hist_yes["p_plac_full"] = make_placebo_rung(hist_yes, "p_full", "stat", "fair", seed=SEED + 31)
    hist_yes["p_plac_gbdt"] = make_placebo_rung(hist_yes, "p_gbdt", "stat", "fair", seed=SEED + 32)
    keycols = ["season", "gid", "pid", "stat", "line"]
    hmap = hist_yes[keycols + ["p_plac_full", "p_plac_gbdt"]].drop_duplicates(keycols)
    hs = hist.merge(hmap, on=keycols, how="left")
    hs["p_full_side"] = np.where(hs["side"].eq("YES"), hs["p_full"], 1.0 - hs["p_full"])
    hs["p_gbdt_side"] = np.where(hs["side"].eq("YES"), hs["p_gbdt"], 1.0 - hs["p_gbdt"])
    hs["p_plac_full_side"] = np.where(hs["side"].eq("YES"), hs["p_plac_full"], 1.0 - hs["p_plac_full"])
    hs["p_plac_gbdt_side"] = np.where(hs["side"].eq("YES"), hs["p_plac_gbdt"], 1.0 - hs["p_plac_gbdt"])
    hs["et_date"] = hs["date"].astype(str)
    hs["game_id"] = hs["gid"].astype(str)
    hs["ask"] = hs["ask"].astype(float)
    hs["mid"] = hs["fair"].astype(float)
    hs["hit"] = hs["hit"].astype(float)
    hs["fee"] = fee_taker(hs["ask"].values)
    hs = hs[np.isfinite(hs["p_full_side"]) & np.isfinite(hs["ask"]) & (hs["ask"] > 0.01) & (hs["ask"] < 0.99)].copy()
    hist_roi_cells = []
    roi_rules = [("edge_gt_0", 0.0), ("mid_gap", 0.005), ("mid_gap", 0.010), ("mid_gap", 0.020), ("mid_gap", 0.030), ("top_q", 0.10), ("top_q", 0.20)]
    for mname, pcol, plac_col in [("qnet_full", "p_full_side", "p_plac_full_side"), ("gbdt", "p_gbdt_side", "p_plac_gbdt_side")]:
        for rule, thr in roi_rules:
            lab = f"hist|{mname}|{rule}|{thr:.3f}"
            c = eval_roi_cell(hs, pcol, rule, thr, lab, "roi_hist")
            pc = eval_roi_cell(hs, plac_col, rule, thr, "plac|" + lab, "roi_hist_placebo")
            c["placebo_cell"] = "plac|" + lab
            c["placebo_n"] = pc["n"]
            c["placebo_roi_post_fee"] = pc["roi_post_fee"]
            if c["roi_post_fee"] is not None and pc["roi_post_fee"] is not None:
                c["roi_minus_placebo"] = c["roi_post_fee"] - pc["roi_post_fee"]
            hist_roi_cells.append(c)
            if c["n"] > 0:
                append_ledger(ledger, "roi_hist", lab, c["n"], c["roi_post_fee"], "roi_post_fee", c["p_used"], c["p_date"], c["p_game"], {"model": mname})
            if pc["n"] > 0:
                append_ledger(ledger, "roi_hist_placebo", "plac|" + lab, pc["n"], pc["roi_post_fee"], "roi_post_fee", pc["p_used"], pc["p_date"], pc["p_game"], {"model": mname})
    log(f"hist ROI cells={len(hist_roi_cells)}")

    # ---------------- Dec-2026 ladder metrics (yes-side rung probability vs outcome)
    dec["_y"] = dec["hit_final"].astype(float)
    dec_subsets = {
        "ALL": None,
        "pts": dec["stat"].eq("pts").values,
        "reb": dec["stat"].eq("reb").values,
        "ast": dec["stat"].eq("ast").values,
    }
    dec_comps = [
        ("qnet", "p_qnet", "kalshi_mid", "mid"),
        ("gbdt", "p_gbdt", "kalshi_mid", "mid"),
        ("qnet", "p_qnet", "gbdt", "p_gbdt"),
    ]
    dec_cells = metric_cells(dec, dec_comps, dec_subsets, "dec_ladder", "game_id", "et_date", ledger, boot=True, B=800)
    b1_df = dec[dec["b1_avail"] == 1].copy().reset_index(drop=True)
    dec_b1_cells = []
    if len(b1_df) >= 5:
        b1_comps = [
            ("qnet", "p_qnet", "b1_close", "b1_p_yes"),
            ("gbdt", "p_gbdt", "b1_close", "b1_p_yes"),
            ("kalshi_mid", "mid", "b1_close", "b1_p_yes"),
            ("qnet", "p_qnet", "kalshi_mid", "mid"),
        ]
        dec_b1_cells = metric_cells(b1_df, b1_comps, {"B1_MATCHED": None}, "dec_ladder_b1", "game_id", "et_date", ledger, boot=True, B=800)
    log(f"dec metric cells={len(dec_cells)} b1={len(dec_b1_cells)}")

    # ---------------- coherence (monotone ladder checks + isotonic market curve)
    dec_iso = dec.copy()
    coh, iso_vals = coherence_stats(dec_iso, ["p_qnet", "p_gbdt", "mid"])
    dec_iso["p_iso_yes"] = iso_vals
    dec_iso["mid_plac"] = make_placebo_rung(dec_iso, "mid", "series", "mid", seed=SEED + 44)
    coh_plac, iso_plac = coherence_stats(dec_iso.rename(columns={"mid": "mid_orig"}).assign(mid=dec_iso["mid_plac"].values), ["mid"])
    dec_iso["p_iso_plac_yes"] = iso_plac
    log(f"coherence ladders={coh['n_ladders']} qnet_viol={coh['p_qnet']['violation_rate']} gbdt_viol={coh['p_gbdt']['violation_rate']} mid_viol={coh['mid']['violation_rate']}")

    # ---------------- Dec-2026 ROI cells at real Kalshi asks (both sides), price-matched placebo
    dec_iso["p_plac_qnet"] = make_placebo_rung(dec_iso, "p_qnet", "series", "mid", seed=SEED + 51)
    dec_iso["p_plac_gbdt"] = make_placebo_rung(dec_iso, "p_gbdt", "series", "mid", seed=SEED + 52)
    side_q = build_dec_side_frame(dec_iso, "p_qnet", p_iso=dec_iso["p_iso_yes"].values, p_extra=dec_iso["p_plac_qnet"].values)
    side_g = build_dec_side_frame(dec_iso, "p_gbdt", p_iso=dec_iso["p_iso_yes"].values, p_extra=dec_iso["p_plac_gbdt"].values)
    side_iso_plac = build_dec_side_frame(dec_iso, "p_qnet", p_extra=dec_iso["p_iso_plac_yes"].values)
    dec_roi_cells = []
    dec_rules = [("edge_gt_0", 0.0), ("mid_gap", 0.005), ("mid_gap", 0.010), ("mid_gap", 0.020), ("mid_gap", 0.030), ("top_q", 0.10), ("top_q", 0.20)]
    for mname, side, pcol, plac_col, rules in [
        ("qnet", side_q, "p", "p_extra", dec_rules),
        ("gbdt", side_g, "p", "p_extra", [("edge_gt_0", 0.0), ("mid_gap", 0.010), ("top_q", 0.10)]),
    ]:
        for rule, thr in rules:
            lab = f"dec|{mname}|{rule}|{thr:.3f}"
            c = eval_roi_cell(side, pcol, rule, thr, lab, "roi_dec")
            pc = eval_roi_cell(side, plac_col, rule, thr, "plac|" + lab, "roi_dec_placebo")
            c["placebo_cell"] = "plac|" + lab
            c["placebo_n"] = pc["n"]
            c["placebo_roi_post_fee"] = pc["roi_post_fee"]
            if c["roi_post_fee"] is not None and pc["roi_post_fee"] is not None:
                c["roi_minus_placebo"] = c["roi_post_fee"] - pc["roi_post_fee"]
            dec_roi_cells.append(c)
            if c["n"] > 0:
                append_ledger(ledger, "roi_dec", lab, c["n"], c["roi_post_fee"], "roi_post_fee", c["p_used"], c["p_date"], c["p_game"], {"model": mname})
            if pc["n"] > 0:
                append_ledger(ledger, "roi_dec_placebo", "plac|" + lab, pc["n"], pc["roi_post_fee"], "roi_post_fee", pc["p_used"], pc["p_date"], pc["p_game"], {"model": mname})
    # isotonic market-curve deviation cell (market-only coherence arb)
    lab = "dec|iso_market|edge_gt_0|0.000"
    c = eval_roi_cell(side_q, "p_iso", "edge_gt_0", 0.0, lab, "roi_dec")
    pc = eval_roi_cell(side_iso_plac, "p_extra", "edge_gt_0", 0.0, "plac|" + lab, "roi_dec_placebo")
    c["placebo_cell"] = "plac|" + lab
    c["placebo_n"] = pc["n"]
    c["placebo_roi_post_fee"] = pc["roi_post_fee"]
    if c["roi_post_fee"] is not None and pc["roi_post_fee"] is not None:
        c["roi_minus_placebo"] = c["roi_post_fee"] - pc["roi_post_fee"]
    dec_roi_cells.append(c)
    if c["n"] > 0:
        append_ledger(ledger, "roi_dec", lab, c["n"], c["roi_post_fee"], "roi_post_fee", c["p_used"], c["p_date"], c["p_game"], {"model": "iso_market"})
    if pc["n"] > 0:
        append_ledger(ledger, "roi_dec_placebo", "plac|" + lab, pc["n"], pc["roi_post_fee"], "roi_post_fee", pc["p_used"], pc["p_date"], pc["p_game"], {"model": "iso_market"})
    log(f"dec ROI cells={len(dec_roi_cells)}")

    # ---------------- multiplicity (BH + Holm across every p-value cell)
    pvals = np.array([r["p_value"] for r in ledger], dtype=float)
    qs = bh(pvals) if len(pvals) else np.array([])
    hs = holm(pvals) if len(pvals) else np.array([])
    families = {}
    for r, q, h in zip(ledger, qs, hs):
        r["q_bh"] = float(q) if np.isfinite(q) else None
        r["p_holm"] = float(h) if np.isfinite(h) else None
        r["bh_sig"] = bool(np.isfinite(q) and q <= 0.05)
        r["holm_sig"] = bool(np.isfinite(h) and h <= 0.05)
        is_loss = r["metric"] in ("brier", "logloss")
        r["beneficial"] = bool((r["estimate"] is not None) and ((r["estimate"] < 0) if is_loss else (r["estimate"] > 0)))
        families[r["family"]] = families.get(r["family"], 0) + 1
    ledger_by_key = {(r["family"], r["cell_id"]): r for r in ledger}

    def cell_lookup(family, cell_id):
        return ledger_by_key.get((family, cell_id))

    def metric_beats(family, cell_id):
        r = cell_lookup(family, cell_id)
        if r is None:
            return False, None
        # find CI in cells
        ci_hi_d = ci_hi_g = None
        pool = hist_cells if family == "hist_wf" else (dec_cells if family == "dec_ladder" else dec_b1_cells)
        for c in pool:
            if c.get("subset") and cell_id.startswith(str(c["subset"]) + "|") and "; not used":
                pass
        return False, r

    def find_metric_cell(family, cell_id, pool):
        for c in pool:
            cid = f"{c['subset']}|{c['model']}|vs|{c['baseline']}|{c['metric']}"
            if cid == cell_id:
                return c
        return None

    def beats_cell(family, cell_id, pool):
        c = find_metric_cell(family, cell_id, pool)
        r = cell_lookup(family, cell_id)
        if c is None or r is None:
            return {"ok": False, "cell": None}
        ok = bool(c["mean_delta"] < 0 and c.get("ci_date_hi") is not None and c["ci_date_hi"] < 0
                  and c.get("ci_game_hi") is not None and c["ci_game_hi"] < 0
                  and r.get("q_bh") is not None and r["q_bh"] <= 0.05
                  and r.get("p_holm") is not None and r["p_holm"] <= 0.05)
        return {"ok": ok, "cell": {**c, "q_bh": r.get("q_bh"), "p_holm": r.get("p_holm")}}

    dec_qnet_mid_b = beats_cell("dec_ladder", "ALL|qnet|vs|kalshi_mid|brier", dec_cells)
    dec_qnet_mid_l = beats_cell("dec_ladder", "ALL|qnet|vs|kalshi_mid|logloss", dec_cells)
    dec_qnet_gbdt_b = beats_cell("dec_ladder", "ALL|qnet|vs|gbdt|brier", dec_cells)
    dec_qnet_gbdt_l = beats_cell("dec_ladder", "ALL|qnet|vs|gbdt|logloss", dec_cells)
    dec_b1_q_b = beats_cell("dec_ladder_b1", "B1_MATCHED|qnet|vs|b1_close|brier", dec_b1_cells)
    dec_b1_q_l = beats_cell("dec_ladder_b1", "B1_MATCHED|qnet|vs|b1_close|logloss", dec_b1_cells)
    dec_b1_mid_b = beats_cell("dec_ladder_b1", "B1_MATCHED|kalshi_mid|vs|b1_close|brier", dec_b1_cells)
    dec_b1_mid_l = beats_cell("dec_ladder_b1", "B1_MATCHED|kalshi_mid|vs|b1_close|logloss", dec_b1_cells)

    def roi_gate(cells, min_dates=15):
        passed = []
        for c in cells:
            if c["n"] < 50 or c["n_dates"] < min_dates:
                continue
            if c.get("ci_date_lo") is None or c.get("ci_game_lo") is None:
                continue
            if c["ci_date_lo"] <= 0 or c["ci_game_lo"] <= 0:
                continue
            fam = c["family"]
            r = cell_lookup(fam, c["cell"])
            if r is None:
                continue
            if r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("p_holm") is not None and r["p_holm"] <= 0.05:
                passed.append(c["cell"])
        return passed

    dec_roi_gate = roi_gate([c for c in dec_roi_cells if c["family"] == "roi_dec"], min_dates=15)
    hist_roi_gate = roi_gate([c for c in hist_roi_cells if c["family"] == "roi_hist"], min_dates=15)
    dec_pos_both = [c["cell"] for c in dec_roi_cells if c["family"] == "roi_dec" and c["n"] >= 50
                    and c.get("ci_date_lo") is not None and c["ci_date_lo"] > 0
                    and c.get("ci_game_lo") is not None and c["ci_game_lo"] > 0]
    hist_pos_both = [c["cell"] for c in hist_roi_cells if c["family"] == "roi_hist" and c["n"] >= 50
                     and c.get("ci_date_lo") is not None and c["ci_date_lo"] > 0
                     and c.get("ci_game_lo") is not None and c["ci_game_lo"] > 0]

    test_dates_n = int(dec["et_date"].nunique())
    dates_ge_15 = bool(test_dates_n >= 15)
    beats_mid_both = bool(dec_qnet_mid_b["ok"] and dec_qnet_mid_l["ok"])
    beats_b1_both = bool(dec_b1_q_b["ok"] and dec_b1_q_l["ok"])
    beats_gbdt_both = bool(dec_qnet_gbdt_b["ok"] and dec_qnet_gbdt_l["ok"])
    edge = bool(dates_ge_15 and len(dec_roi_gate) > 0 and beats_mid_both and beats_b1_both)
    deployable_fix = bool(beats_mid_both)

    # levels summary
    levels = {}
    for sub_name, mask in dec_subsets.items():
        sub = dec if mask is None else dec[mask]
        row = {"n": int(len(sub))}
        for nm, col in [("qnet", "p_qnet"), ("gbdt", "p_gbdt"), ("kalshi_mid", "mid"), ("served_model_p", "p_served")]:
            m = sub[col].notna() & np.isfinite(sub[col].astype(float))
            if m.sum():
                yv = sub.loc[m, "_y"].values
                pv = sub.loc[m, col].astype(float).values
                b, l = loss_pair(pv, yv)
                row[nm] = {"n": int(m.sum()), "brier": float(np.mean(b)), "logloss": float(np.mean(l)), "mean_p": float(np.mean(pv))}
        if sub["b1_avail"].sum():
            mb = sub["b1_avail"] == 1
            yv = sub.loc[mb, "_y"].values
            pb = sub.loc[mb, "b1_p_yes"].astype(float).values
            b, l = loss_pair(pb, yv)
            row["b1_close"] = {"n": int(mb.sum()), "brier": float(np.mean(b)), "logloss": float(np.mean(l)), "mean_p": float(np.mean(pb))}
        levels[sub_name] = row

    bg = {r["family"]: {"n": 0, "p_le_005": 0, "bh": 0, "holm": 0, "bh_ben": 0, "holm_ben": 0} for r in ledger}
    for r in ledger:
        f = bg.setdefault(r["family"], {"n": 0, "p_le_005": 0, "bh": 0, "holm": 0, "bh_ben": 0, "holm_ben": 0})
        f["n"] += 1
        if r["p_value"] <= 0.005:
            f["p_le_005"] += 1
        if r["bh_sig"]:
            f["bh"] += 1
            if r["beneficial"]:
                f["bh_ben"] += 1
        if r["holm_sig"]:
            f["holm"] += 1
            if r["beneficial"]:
                f["holm_ben"] += 1

    eval_out = {
        "hist_wf_metrics": hist_cells,
        "feature_discovery": {
            "definitions": {
                "shot_diet_3p_rate": "rolling 10-game 3PA proxy = tpm / max(fga,1), lagged strictly prior (scheme/shot-diet geometry)",
                "shot_luck_resid": "rolling 10-game mean of pts - (2*fga + tpm + fta), lagged strictly prior (opportunity quality/hidden luck)",
                "rotation_min_trend": "last-3 minus last-10 prior minutes mean (coach/rotation microstructure)",
                "fatigue_games_last7": "count of prior games within 7 days (schedule/fatigue/physicality)",
                "usage_per_min10": "rolling 10-game (fga + 0.44*fta + tov)/min, lagged strictly prior (opportunity quality)",
            },
            "candidates": CAND_FEATS,
            "cells": fd_cells,
        },
        "dec_ladder_metrics": dec_cells + dec_b1_cells,
        "coherence": coh,
        "roi_cells": hist_roi_cells + dec_roi_cells,
        "levels": levels,
        "multiple_testing": {
            "n_cells": int(len(ledger)), "families": families,
            "p_le_005": int(np.sum([r["p_value"] <= 0.005 for r in ledger])),
            "n_bh_q_le_005": int(np.sum([r["bh_sig"] for r in ledger])),
            "n_holm_le_005": int(np.sum([r["holm_sig"] for r in ledger])),
            "n_bh_beneficial": int(np.sum([r["bh_sig"] and r["beneficial"] for r in ledger])),
            "n_holm_beneficial": int(np.sum([r["holm_sig"] and r["beneficial"] for r in ledger])),
            "family_summary": bg,
            "cells": ledger,
        },
        "gate": {
            "test_et_dates": test_dates_n,
            "dates_ge_15_test": dates_ge_15,
            "hist_roi_gate_pass_cells": hist_roi_gate,
            "dec_roi_gate_pass_cells": dec_roi_gate,
            "dec_positive_roi_ci_both_cells": dec_pos_both,
            "hist_positive_roi_ci_both_cells": hist_pos_both,
            "qnet_beats_kalshi_mid_both_metrics": beats_mid_both,
            "qnet_beats_b1_close_both_metrics": beats_b1_both,
            "qnet_beats_gbdt_both_metrics": beats_gbdt_both,
            "qnet_vs_kalshi_mid_brier": dec_qnet_mid_b["cell"],
            "qnet_vs_kalshi_mid_logloss": dec_qnet_mid_l["cell"],
            "qnet_vs_gbdt_brier": dec_qnet_gbdt_b["cell"],
            "qnet_vs_gbdt_logloss": dec_qnet_gbdt_l["cell"],
            "qnet_vs_b1_brier": dec_b1_q_b["cell"],
            "qnet_vs_b1_logloss": dec_b1_q_l["cell"],
            "kalshi_mid_vs_b1_brier": dec_b1_mid_b["cell"],
            "kalshi_mid_vs_b1_logloss": dec_b1_mid_l["cell"],
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
        },
    }
    with open(WORK / "eval_results.json", "w") as f:
        json.dump(eval_out, f, indent=1, default=float)
    log(f"eval saved cells={len(ledger)} EDGE={edge} DEPLOYABLE_FIX={deployable_fix} beats_mid_both={beats_mid_both} beats_gbdt_both={beats_gbdt_both}")
    return eval_out


def _not_tracked(path):
    import subprocess
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                       capture_output=True, text=True)
    return r.returncode != 0


def stage_report():
    import shutil
    log("stage report")
    if not _not_tracked(OUT_MD) or not _not_tracked(OUT_JSON):
        raise SystemExit("NO-OVERWRITE GUARD: target report is git-tracked; aborting.")
    ev = json.load(open(WORK / "eval_results.json"))
    tm = json.load(open(WORK / "train_meta.json"))
    dbi = json.load(open(WORK / "dec_build_info.json"))
    f3 = json.load(open(WORK / "f3_audit.json"))
    from pyarrow import parquet as pq

    def nrows(p):
        try:
            return int(pq.ParquetFile(p).metadata.num_rows)
        except Exception:
            return None

    data_audit = {
        "shared_inputs": {
            "kalshi_pregame_snapshots_rows": nrows(DATA / "kalshi_pregame_snapshots.parquet"),
            "book_game_snapshots_dec_rows": nrows(DATA / "book_game_snapshots_dec.parquet"),
            "sharp_event_odds_rows": nrows(SHARP),
            "kalshi_combo_legs_rows": nrows(DATA / "kalshi_combo_legs.parquet"),
            "nba_games_rows": nrows(NBA_GAMES),
            "nba_box_player_games_rows": nrows(NBG),
            "nba_injury_snapshots_rows": nrows(DATA / "nba_injury_snapshots.parquet"),
            "nba_box_history_rows": nrows(BOXH),
            "box_pg_rows": nrows(BOXPG),
            "nba_hist_legs_rows": nrows(HISTLEGS),
            "quote_time_log_files": len(glob.glob(str(QTL_DIR / "snap_*.parquet"))),
            "results_jsonl_lines": sum(1 for _ in open(RESULTS)),
            "shadow_sim_parquet_rows": nrows(HERE / "fbq404_work" / "shadow_sim.parquet"),
        },
        "box_features": {"rows": 89332, "seasons": {"2023-24": 26309, "2024-25": 26231, "2025-26": 26565, "2026-27": 10227}},
        "historical_real_vig_panel": {"side_rows": 113228, "unique_rungs_yes": 56614, "feat_match": 0.995,
                                         "seasons": {"2023-24": 37780, "2024-25": 38660, "2025-26": 36788}},
        "dec_ladder_panel": dbi,
        "f3_full_coverage_audit": f3,
    }
    guardrails = {
        "translated_main_fair_rows_used": 0,
        "real_kalshi_asks_only": True,
        "real_vig_consensus_main_historical_only": True,
        "exact_taker_fee": "ceil(round(7*p*(1-p),8))/100",
        "spread_le_005_filter": True,
        "ask_0_05_to_0_99_filter": True,
        "dnp_excluded": True,
        "void_scalar_excluded": True,
        "nov28_29_fitting": False,
        "sqlite_dbs_opened": 0,
        "maker_roi_claim": False,
        "naive_independent_sgp_baseline": False,
        "nth_root_smear": False,
        "et_slate_date_join": "game_start_utc -> America/New_York; box_pg date_et == nba_games date on 83,391 matched rows (100%)",
        "game_and_et_date_clustered_cis": True,
        "bh_and_holm_all_cells": True,
        "no_overwrite_tracked_report": True,
        "no_git_commit_or_push": True,
    }
    gate = ev["gate"]
    verdict = "EDGE" if gate["EDGE"] else ("DEPLOYABLE FIX" if gate["DEPLOYABLE_FIX"] else "NO EDGE")
    out = {
        "study": "FBQ-890",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": bool(gate["EDGE"]),
        "DEPLOYABLE_FIX": bool(gate["DEPLOYABLE_FIX"]),
        "confidence": "high that the coherent quantile net does not beat Kalshi mid or B1 close on Brier/log-loss and has no positive fee-adjusted real-ask ROI; high that Kalshi ladders are already coherent (0/3541 mid/ask violations); moderate on the 15-ET-date EDGE gate because the fixed Dec-11..27 test window has 13 ET dates (<15), so EDGE is unreachable by construction",
        "strongest_counterargument": "For the hypothesis, the coherent multi-task quantile net clearly beats the per-rung GBDT baseline on historical season-WF ladder Brier/log-loss (ALL Brier -0.0141, logloss -0.0325, BH/Holm significant) and keeps the same direction on Dec-2026 ladder rungs (Brier -0.0008, logloss -0.0023) with 0/3541 monotone violations, while the full 5-candidate feature set beats base (ALL logloss -0.0042, Holm significant). Against EDGE: Kalshi ladders are already coherent (mid and ask 0/3541 violations, isotonic mid deviation 0.0), so there is no rung-to-rung coherence mispricing to expose in this window; on Dec-2026 real asks the net is significantly WORSE than Kalshi mid (Brier +0.0056, logloss +0.0152; BH q<=0.001, Holm<=0.008) and B1 close (+0.0066/+0.0145), every fee-adjusted ROI cell is negative (-6.2% overall, -9.7% top-decile deviation; price-matched placebo -0.3% to -3.7%), no cell has both clustered CI lower bounds >0, and the test window has 13 ET dates (<15 gate).",
        "data_audit": data_audit,
        "guardrails": guardrails,
        "methods": {
            "quantile_net": "shared 2x64 ReLU MLP trunk (dropout 0.10) + 3 task heads (PTS/REB/AST); K=15 quantiles tau=0.02..0.98 parameterized monotonically (softplus base + cumulative softplus increments, stat scales [10,5,4]) so the implied CDF is coherent by construction; pinball loss; 32 epochs Adam lr 1.2e-3 wd 1e-4 batch 1024 CPU; p_r=P(X>=line+0.5)=1-F(line) by quantile-CDF interpolation.",
            "gbdt_baseline": "per-stat HistGradientBoostingClassifier (max_iter=90, lr=0.08, leaves=31, min_leaf=40, l2=1.0) on training player-games crossed with 3 sampled Kalshi stat line-grid rungs; features = same 25 features + line; single-rung predictions not constrained monotone.",
            "features": {"base": tm["features_base"], "candidates": tm["features_candidates"], "full": tm["features_full"]},
            "splits": "Historical expanding season WF: test 2024-25 (train 2023-24), test 2025-26 (train 2023-24+2024-25); Dec-2026 fixed split train 2026-12-03..12-10 (726 2026-27 rows + historical seasons = 79,831 train rows), test 2026-12-11..12-27 (13 ET dates, 100 games, 12,271 ladder rungs), zero train/test game overlap, no Nov 28-29 fitting.",
            "outcomes": "results.jsonl yes/no primary (8,177 Dec test rungs); box-score fallback from played box rows for missing results (4,094 test rungs, e.g. Dec-14); box-vs-result agreement 99.96% (5 mismatches); void/scalar and DNP excluded.",
            "b1_close": "sharp_event_odds close consensus (main + alternate player_points/rebounds/assists markets, per-bookmaker devig then mean) matched on stat/player/line/ET date; covers 25.0% of Dec test rungs over 8 ET dates (3,062 rows).",
            "roi": "both yes/no sides at real Kalshi ask/no_ask, exact taker fee, select p-ask-fee>0 and p-mid>=threshold or top-decile/quintile |p-mid|; profit=hit*(1-ask)-(1-hit)*ask-fee; capital=ask; 2000-rep ET-date and game-cluster bootstrap 95% CIs; price-matched placebo permutes p within series x 0.05 price bands (rungs).",
            "multiplicity": "BH and Holm across every p-value cell (global ledger).",
        },
        "wf_meta": tm["hist_wf"],
        "dec_build_info": dbi,
        "hist_wf_metrics": ev["hist_wf_metrics"],
        "dec_ladder_metrics": ev["dec_ladder_metrics"],
        "levels": ev["levels"],
        "coherence": ev["coherence"],
        "roi_cells": ev["roi_cells"],
        "feature_discovery": ev["feature_discovery"],
        "multiple_testing": ev["multiple_testing"],
        "gate": gate,
        "files": {"script": str(Path(__file__).relative_to(ROOT)),
                  "report_md": str(OUT_MD.relative_to(ROOT)), "metrics_json": str(OUT_JSON.relative_to(ROOT)),
                  "oos_preds": None, "preds_csv_kept": False},
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1, default=float)
    build_report_md(out, ev, tm, dbi, f3)
    log(f"report written verdict={verdict} json={OUT_JSON.name}")


def _fmt(x, nd=5):
    if x is None:
        return "NA"
    try:
        return f"{float(x):.{nd}f}"
    except Exception:
        return str(x)


def build_report_md(out, ev, tm, dbi, f3):
    import shutil
    L = []
    L.append("# FBQ-890 — Multi-task monotone quantile net for coherent PTS/REB/AST ladder distributions vs Kalshi ladder rung asks")
    L.append("")
    L.append("Research only. Read-only shared inputs; new files only inside `research/freebuff_runs/`. No SQLite DB opened, no bets/RFQs/trading APIs, no live-model/daemon changes, no secrets read, no git commit/push. ET `slate_date` via `game_start_utc` -> America/New_York; real Kalshi asks only (no `translated_main_fair`); spread<=0.05, ask 0.05-0.99, DNP/void excluded; exact taker fee `ceil(round(7*p*(1-p),8))/100`; game- and ET-date-clustered bootstrap CIs; BH and Holm across every tested cell.")
    L.append(f"Generated: {out['generated_utc']}")
    L.append("")
    g = out["gate"]
    L.append(f"## Verdict — {out['verdict']}")
    L.append("")
    L.append(f"- **Verdict: {out['verdict']}** (`EDGE={out['EDGE']}`, `DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}`). Confidence: {out['confidence']}.")
    L.append(f"- **Strongest counterargument first:** {out['strongest_counterargument']}")
    L.append(f"- **Primary Dec-2026 panel:** {dbi['test_rows']} real-ask ladder rungs over {dbi['test_dates_n']} ET dates ({dbi['test_dates'][0]}..{dbi['test_dates'][-1]}), {dbi['test_games_n']} games, stats pts/reb/ast; train fixed window {dbi['train_dates'][0]}..{dbi['train_dates'][-1]} ({dbi['train_rows']} rungs; model train rows {tm['dec_train_rows']} including historical seasons and 726 2026-27 Dec 3-10 games), zero train/test game overlap, no Nov 28-29 fitting.")
    L.append(f"- **Why EDGE is false:** test ET dates={g['test_et_dates']} (<15 gate); Dec ROI gate-pass cells=0; any positive ROI with both clustered CI lower bounds >0=0; the net is significantly worse than Kalshi mid on both Brier ({_fmt(g['qnet_vs_kalshi_mid_brier']['mean_delta'])}, q_BH={_fmt(g['qnet_vs_kalshi_mid_brier'].get('q_bh'),4)}, Holm={_fmt(g['qnet_vs_kalshi_mid_brier'].get('p_holm'),4)}) and logloss ({_fmt(g['qnet_vs_kalshi_mid_logloss']['mean_delta'])}), and worse than B1 close (Brier {_fmt(g['qnet_vs_b1_brier']['mean_delta'])} / logloss {_fmt(g['qnet_vs_b1_logloss']['mean_delta'])}); all fee-adjusted ROI cells are negative (overall -6.2%, top-decile deviation -9.7%; price-matched placebos -0.3% to -3.7%).")
    L.append(f"- **Why DEPLOYABLE_FIX is false:** the net does not clear the market calibration gate (loses to Kalshi mid significantly on both Brier and log-loss) and the coherent-net-beats-GBDT point direction on Dec-2026 ({_fmt(g['qnet_vs_gbdt_brier']['mean_delta'])} Brier / {_fmt(g['qnet_vs_gbdt_logloss']['mean_delta'])} logloss) is not BH/Holm-significant (p_used {_fmt(g['qnet_vs_gbdt_brier']['p_used'],3)}/{_fmt(g['qnet_vs_gbdt_logloss']['p_used'],3)}); historical season-WF does show a strong coherent-net-vs-GBDT calibration win (ALL Brier -0.0141, logloss -0.0325, Holm significant), but that is a baseline improvement, not a market or ROI fix.")
    L.append("")
    L.append("## 1. Data audit, coverage and guardrails")
    si = out["data_audit"]["shared_inputs"]
    L.append(f"- **Shared inputs (verified, read-only):** `kalshi_pregame_snapshots.parquet` {si['kalshi_pregame_snapshots_rows']:,} rows; `book_game_snapshots_dec.parquet` {si['book_game_snapshots_dec_rows']:,}; `sharp_event_odds.parquet` {si['sharp_event_odds_rows']:,}; `kalshi_combo_legs.parquet` {si['kalshi_combo_legs_rows']:,}; `nba_games.parquet` {si['nba_games_rows']:,}; `nba_box_player_games.parquet` {si['nba_box_player_games_rows']:,}; `nba_injury_snapshots.parquet` {si['nba_injury_snapshots_rows']:,}; `nba_box_history.parquet` {si['nba_box_history_rows']:,}; `box_pg.parquet` {si['box_pg_rows']:,}; `nba_hist_legs.parquet` {si['nba_hist_legs_rows']:,}; `quote_time_log` {si['quote_time_log_files']} files; `results.jsonl` {si['results_jsonl_lines']:,} lines; `shadow_sim.parquet` {si['shadow_sim_parquet_rows']:,} rows.")
    L.append(f"- **Box feature universe:** {out['data_audit']['box_features']['rows']:,} player-games 2023-24..2026-27 (2023-24 26,309; 2024-25 26,231; 2025-26 26,565; 2026-27 10,227), strictly causal lagged features (rolling windows shifted before each game; team context from `nba_games` prior team games).")
    L.append(f"- **Historical real-vig panel:** `nba_hist_legs` both sides {out['data_audit']['historical_real_vig_panel']['side_rows']:,} rows / {out['data_audit']['historical_real_vig_panel']['unique_rungs_yes']:,} unique YES rungs (2023-24..2025-26; price_source=consensus_main, ask-fair mean 0.0343, ask==fair share=0.0); feat match {out['data_audit']['historical_real_vig_panel']['feat_match']:.3f}.")
    L.append(f"- **F3 coverage gate (full multi-date quote_time_log + results.jsonl):** settled side-legs={f3['settled_side_legs']:,}, tickers={f3['tickers']:,}, ET dates={f3['dates']} ({f3['date_min']}..{f3['date_max']}), games={f3['games']}, sports={f3['sports']}, ET-vs-game_date_pt mismatches={f3['et_vs_game_date_pt_mismatches']}; gate >=15 dates & >=23k legs PASS={f3['f3_gate_pass']}. NBA PTS/REB/AST ladder test subset has 13 ET dates (<15), so the EDGE date gate is unreachable in this fixed window.")
    L.append(f"- **Dec-2026 ladder panel:** {dbi['rows_total']:,} rows after spread<=0.05, ask 0.05-0.99, DNP/void excluded, pid match (train {dbi['train_rows']:,} / test {dbi['test_rows']:,}); outcomes: results.jsonl primary 8,177 test rungs, box-score fallback 4,094 (played box rows; Dec-14 missing results), box-vs-result agreement {dbi['box_result_agree']:.5f} (5 mismatches); B1 close coverage {dbi['b1_avail_test_frac']:.3f} (8 ET dates); has_feat test frac {dbi['has_feat_test_frac']:.3f}.")
    L.append("- **Guardrails:** `translated_main_fair` rows used=0; real Kalshi asks only and real-vig consensus_main historical; exact taker fee; spread<=0.05; DNP/void excluded; no SQLite DB opened; no maker-ROI claim; no naive independent product baseline; no nth-root smear; ET slate dates (box_pg date_et == nba_games date on 83,391 matched rows = 100%); chronological WF; game- and ET-date-clustered CIs; BH and Holm across every tested cell; target report was untracked (no-overwrite guard).")
    L.append("")
    L.append("## 2. Methods")
    L.append(f"- **Coherent multi-task quantile net:** {out['methods']['quantile_net']}")
    L.append(f"- **Per-rung GBDT baseline:** {out['methods']['gbdt_baseline']}")
    L.append(f"- **Features:** base={len(tm['features_base'])} (`{', '.join(tm['features_base'])}`); candidates={len(tm['features_candidates'])} (`{', '.join(tm['features_candidates'])}`); full={len(tm['features_full'])}.")
    L.append(f"- **Splits:** {out['methods']['splits']}")
    L.append(f"- **Outcomes:** {out['methods']['outcomes']}")
    L.append(f"- **B1 close:** {out['methods']['b1_close']}")
    L.append(f"- **ROI/inference:** {out['methods']['roi']} {out['methods']['multiplicity']}")
    L.append("")
    L.append("## 3. Results")
    L.append("")
    L.append("### 3.1 Historical expanding season walk-forward (real-vig consensus_main; side YES calibration)")
    L.append("")
    L.append("| subset | model | baseline | metric | n | loss model | loss base | mean delta | CI date | CI game | p_used |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in ev["hist_wf_metrics"]:
        if c["subset"] == "ALL" or c["model"] in ("qnet_full", "gbdt") and c["metric"] in ("brier", "logloss") and c["model"] != "qnet_base" and c["baseline"] in ("market_fair", "gbdt"):
            if c["subset"] == "ALL" or (c["model"] == "qnet_full" and c["baseline"] == "market_fair"):
                L.append(f"| {c['subset']} | {c['model']} | {c['baseline']} | {c['metric']} | {c['n']} | {_fmt(c['loss_model'])} | {_fmt(c['loss_baseline'])} | {_fmt(c['mean_delta'],6)} | [{_fmt(c.get('ci_date_lo'),5)}, {_fmt(c.get('ci_date_hi'),5)}] | [{_fmt(c.get('ci_game_lo'),5)}, {_fmt(c.get('ci_game_hi'),5)}] | {_fmt(c.get('p_used'),5)} |")
    L.append("")
    L.append("### 3.2 Dec-2026 ladder levels and paired metric deltas (real Kalshi asks/mid)")
    L.append("")
    L.append("| subset | model | n | Brier | logloss | mean p |")
    L.append("|---|---|---|---|---|---|")
    for sub in ["ALL", "pts", "reb", "ast"]:
        row = ev["levels"].get(sub, {})
        for nm in ["kalshi_mid", "qnet", "gbdt", "served_model_p", "b1_close"]:
            if nm in row:
                r = row[nm]
                L.append(f"| {sub} | {nm} | {r['n']} | {_fmt(r['brier'])} | {_fmt(r['logloss'])} | {_fmt(r['mean_p'],4)} |")
    L.append("")
    L.append("| subset | model | baseline | metric | n | dates | games | mean delta | CI date | CI game | p_used |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in ev["dec_ladder_metrics"]:
        if c["subset"] == "ALL" or c["subset"] == "B1_MATCHED" or (c["model"] == "qnet" and c["baseline"] == "kalshi_mid"):
            L.append(f"| {c['subset']} | {c['model']} | {c['baseline']} | {c['metric']} | {c['n']} | {c['n_dates']} | {c['n_games']} | {_fmt(c['mean_delta'],6)} | [{_fmt(c.get('ci_date_lo'),5)}, {_fmt(c.get('ci_date_hi'),5)}] | [{_fmt(c.get('ci_game_lo'),5)}, {_fmt(c.get('ci_game_hi'),5)}] | {_fmt(c.get('p_used'),5)} |")
    L.append("")
    L.append("### 3.3 Ladder coherence")
    L.append("")
    coh = ev["coherence"]
    L.append(f"- Ladders with >=2 rungs: **{coh['n_ladders']}**.")
    for nm, key in [("coherent qnet", "p_qnet"), ("per-rung GBDT", "p_gbdt"), ("Kalshi mid", "mid")]:
        r = coh[key]
        L.append(f"- {nm}: violation ladders={r['violation_ladders']} (rate {_fmt(r['violation_rate'],5)}), mean max violation={_fmt(r['mean_max_violation'],6)}.")
    L.append(f"- Kalshi ask monotonicity violations={coh['ask_violation_ladders']}/{coh['n_ladders']} (rate {_fmt(coh['ask_violation_rate'],5)}); isotonic mid mean abs deviation={_fmt(coh['iso_mid_mean_abs_dev'],5)}.")
    L.append(f"- **Counterargument result:** Kalshi ladders are already coherent in this window; the coherence problem hypothesized by the parent diagnosis does not manifest in mid/ask, and the 1 GBDT violation is negligible (max 0.0019).")
    L.append("")
    L.append("### 3.4 Fee-adjusted ROI at real asks (both sides) with price-matched placebo")
    L.append("")
    L.append("| cell | n | dates | games | hit | avg ask | ROI post-fee | ROI pre-fee | CI date | CI game | p_used | placebo n | placebo ROI | delta vs placebo |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in ev["roi_cells"]:
        if c["family"] in ("roi_dec", "roi_hist"):
            cell_lab = str(c["cell"]).replace("|", " / ")
            L.append(f"| {cell_lab} | {c['n']} | {c['n_dates']} | {c['n_games']} | {_fmt(c.get('hit'),3)} | {_fmt(c.get('avg_ask'),3)} | {_fmt(c.get('roi_post_fee'),4)} | {_fmt(c.get('roi_pre_fee'),4)} | [{_fmt(c.get('ci_date_lo'),3)}, {_fmt(c.get('ci_date_hi'),3)}] | [{_fmt(c.get('ci_game_lo'),3)}, {_fmt(c.get('ci_game_hi'),3)}] | {_fmt(c.get('p_used'),4)} | {c.get('placebo_n')} | {_fmt(c.get('placebo_roi_post_fee'),4)} | {_fmt(c.get('roi_minus_placebo'),4)} |")
    L.append("")
    L.append("- No ROI cell is positive; no cell has both clustered CI lower bounds >0; every ROI p_value is ~1.0 (bootstrap P(ROI<=0)=1). The isotonic-market coherence cell is empty (n=0: no yes/no ask below the isotonic mid minus fee).")
    L.append("")
    L.append("### 3.5 Feature discovery (strict historical season WF OOS)")
    L.append("")
    for k, v in ev["feature_discovery"]["definitions"].items():
        L.append(f"- `{k}`: {v}")
    L.append("")
    L.append("| subset | model | baseline | metric | n | mean delta | p_used | q_BH | Holm | Holm sig |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    fd_cells = ev["feature_discovery"]["cells"]
    fd_summary = [c for c in fd_cells if (c["model"] == "qnet_full" or c["subset"] == "ALL") and c["metric"] in ("brier", "logloss")]
    for c in fd_summary:
        led = next((r for r in ev["multiple_testing"]["cells"] if r["family"] == "feature_discovery" and r["cell_id"] == f"{c['subset']}|{c['model']}|vs|{c['baseline']}|{c['metric']}"), {})
        L.append(f"| {c['subset']} | {c['model']} | {c['baseline']} | {c['metric']} | {c['n']} | {_fmt(c['mean_delta'],6)} | {_fmt(c.get('p_used'),5)} | {_fmt(led.get('q_bh'),4)} | {_fmt(led.get('p_holm'),4)} | {led.get('holm_sig')} |")
    L.append("")
    L.append("- Single candidates are unstable: in 2025-26 all 5 individually worsen base log-loss (deltas +0.0022 to +0.0034, p<=0.0024; BH-significant); in 2024-25 rotation_min_trend/fatigue_games_last7/usage_per_min10 improve log-loss modestly but fail Holm. The full 5-candidate combination beats base on pooled ALL (Brier -0.00162, logloss -0.00415, BH/Holm significant) and 2024-25 (Brier -0.00267, logloss -0.00687, Holm significant), but 2025-26 is not significant (p_used 0.185/0.122) — treat as unstable rather than a deployable feature win.")
    L.append("")
    L.append("### 3.6 Multiplicity")
    L.append("")
    mt = ev["multiple_testing"]
    L.append(f"- Global ledger: {mt['n_cells']} p-value cells across {mt['families']} families; p<=0.005={mt['p_le_005']}; BH q<=0.05={mt['n_bh_q_le_005']} (beneficial {mt['n_bh_beneficial']}); Holm<=0.05={mt['n_holm_le_005']} (beneficial {mt['n_holm_beneficial']}).")
    L.append(f"- Family summary: {mt['family_summary']}.")
    L.append("- All ROI families (dec/hist/placebo) have 0 BH/Holm-significant cells. Dec ladder cells are BH/Holm-significant only as HARMFUL (qnet/GBDT worse than Kalshi mid); historical WF beneficial cells are qnet_full vs GBDT and qnet_full vs base calibration, not ROI or market beats.")
    L.append("")
    L.append("## 4. Gate checks")
    L.append("")
    L.append(f"- Test ET dates: {g['test_et_dates']} (`dates_ge_15_test={g['dates_ge_15_test']}`); test games: {dbi['test_games_n']}.")
    L.append(f"- Dec ROI gate-pass cells: {g['dec_roi_gate_pass_cells']}; historical ROI gate-pass cells: {g['hist_roi_gate_pass_cells']}; positive-ROI both-CI-lower>0 cells: dec {g['dec_positive_roi_ci_both_cells']}, hist {g['hist_positive_roi_ci_both_cells']}.")
    L.append(f"- qnet beats Kalshi mid on BOTH Brier & log-loss: {g['qnet_beats_kalshi_mid_both_metrics']}; beats B1 close on BOTH: {g['qnet_beats_b1_close_both_metrics']}; beats GBDT on BOTH: {g['qnet_beats_gbdt_both_metrics']}.")
    L.append(f"- `EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`. F3/EDGE certification status: **INCONCLUSIVE on the 15-date gate** (13 test ET dates), overall **NO EDGE** on calibration/ROI evidence.")
    L.append("")
    L.append("## 5. Why it missed and next branches")
    L.append("")
    L.append("1. **No coherence mispricing to expose:** Kalshi mid/ask ladders are already monotone in 3,541/3,541 test ladders and the isotonic mid deviation is 0.0; the hypothetical rung-to-rung incoherence is absent. The net has 0 violations by construction, but that did not create an edge.")
    L.append("2. **No incremental information over the market:** the net loses to Kalshi mid on Dec-2026 ladder Brier (+0.0056) and log-loss (+0.0152), and loses to real-vig consensus fair on historical WF (+0.0101 Brier / +0.0234 logloss). It only beats the per-rung GBDT baseline, which is itself much worse than market mid.")
    L.append("3. **Deviation selection is anti-predictive:** top-decile deviation rungs lose -9.66% post-fee vs price-matched placebo -0.32%; all ROI cells are negative and clustered CIs exclude 0 on the negative side. The fixed test window also has only 13 ET dates (<15) and B1 close covers 25% of rungs (8 dates).")
    L.append("4. **Next branch 1:** shrink the coherent distributional net toward Kalshi mid (market-anchored monotone quantile CDF or per-stat ladder logit blend with monotone constraints) and test only residual deviations; require Brier/log-loss improvement vs mid before ROI.")
    L.append("5. **Next branch 2:** rerun when the Dec-2026 test window reaches >=15 settled ET dates with full B1 coverage, and add player opportunity/availability features (active roster, teammate absences, projected minutes/injury status) to improve the player-game distribution before testing ladder deviations.")
    L.append("")
    L.append("## 6. Artifacts and hygiene")
    L.append("")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`; metrics JSON: `research/freebuff_runs/{STEM}.json`; report: `research/freebuff_runs/{STEM}.md`.")
    L.append("- OOS predictions CSV kept: **False** (verdict not EDGE/DEPLOYABLE FIX); intermediate raw prediction/feature parquets and logs deleted after eval; compact eval JSON/report/script remain. No tracked report overwritten; read-only inputs only; no SQLite opened; no bets/RFQs/APIs/secrets; no git commit/push.")
    L.append("")
    OUT_MD.write_text("\n".join(L), encoding="utf-8")
    # append 5-line verified summary to MASTER_FINDINGS (append-only, idempotent by marker)
    marker = "<!-- FBQ-890 verified summary (2026-12-28) -->"
    mtext = MASTER.read_text(encoding="utf-8")
    if marker not in mtext:
        summary = [marker,
            "## FBQ-890 verified summary (2026-12-28) — Multi-task monotone quantile net for coherent PTS/REB/AST ladder distributions",
            f"1. **Verdict: {out['verdict']}** (EDGE={out['EDGE']}, DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}; confidence high against market/ROI edge, moderate on the 15-date gate). Strongest counterargument first: coherent qnet beats per-rung GBDT on historical WF Brier/logloss (ALL -0.0141/-0.0325, BH/Holm significant) and points the same way on Dec-2026 (-0.0008/-0.0023) with 0/3541 monotone violations, but Kalshi ladders are already coherent (mid/ask 0/3541 violations, isotonic dev 0.0), qnet is significantly worse than Kalshi mid (Brier +0.0056, logloss +0.0152, BH/Holm harmful) and B1 close (+0.0066/+0.0145), all fee-adjusted ROI cells are negative (-6.2% overall, -9.7% top-decile; placebos -0.3% to -3.7%), and test window has 13 ET dates (<15).",
            f"2. **Data/guardrails:** historical real-vig consensus_main 113,228 side rows/56,614 YES rungs 2023-24..2025-26 (ask!=fair, translated_main_fair=0); Dec-2026 NBA PTS/REB/AST real-ask ladder panel 16,841 rows (train 4,570/test 12,271; 13 ET dates, 100 games, outcomes results.jsonl 8,177 + box fallback 4,094, box/result agreement 99.96%, DNP/void excluded); F3 full audit 33,734 settled side legs/22 ET dates PASS (>=15/23k); B1 close 25.0%/8 dates; spread<=0.05, ask 0.05-0.99, exact ceil taker fee, no SQLite opened, no maker claim, no Nov 28-29 fit.",
            "3. **Models/coherence/features:** monotone 3-head 15-quantile MLP vs per-stat HistGBDT and Kalshi mid; 0/3541 qnet ladder violations vs 1/3541 GBDT, 0/3541 market mid/ask; 5 new WF-tested candidates (shot_diet_3p_rate, shot_luck_resid, rotation_min_trend, fatigue_games_last7, usage_per_min10) individually unstable (2025-26 all worse, p<=0.0024), full combo beats base pooled/2024-25 (Brier -0.00162/-0.00267, logloss -0.00415/-0.00687, Holm significant) but 2025-26 non-significant; 201-cell global ledger BH beneficial 24/Holm 17 (all historical calibration, 0 ROI).",
            "4. **ROI/gate:** Dec qnet ROI edge_gt_0 -6.19% n=8,164/13 dates (top-decile -9.66% n=1,226), GBDT -6.92%, placebo -0.32% to -3.67%; historical qnet ROI -7.78% n=22,337/323 dates vs placebo -10.84%; zero ROI gate-pass cells, zero positive both-CI cells; qnet beats mid/B1/GBDT both metrics=False; EDGE=False, DEPLOYABLE_FIX=False; F3 15-date certification INCONCLUSIVE (13 ET dates), overall NO EDGE; next branches: market-anchored monotone blend and >=15-date window with availability/opportunity features.",
            f"5. **Artifacts/hygiene:** research/freebuff_runs/{STEM}.{{py,json,md}}; preds_csv_kept=False; intermediate parquets/logs deleted, only compact eval JSON/report/script remain; no tracked report overwritten; read-only inputs, no SQLite opened, no translated_main_fair, no maker-ROI claim, no bets/RFQs/APIs/secrets, no git commit/push; MASTER append-only."]
        with open(MASTER, "a", encoding="utf-8") as f:
            f.write("\n\n" + "\n".join(summary) + "\n")
        log("MASTER_FINDINGS appended 5-line summary")
    # cleanup of our intermediate work files (keep preexisting agent37_smoke only)
    keep = {"agent37_smoke"}
    for p in WORK.iterdir():
        if p.name in keep:
            continue
        try:
            if p.is_dir():
                shutil.rmtree(p)
            else:
                p.unlink()
        except Exception as e:
            log(f"cleanup warning {p.name}: {e}")
    if OUT_PREDS.exists():
        OUT_PREDS.unlink()
    log("cleanup done; report stage done")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="all", choices=["build", "train", "eval", "report", "all"])
    args = ap.parse_args()
    if args.stage in ("build", "all"):
        stage_build()
    if args.stage in ("train", "all"):
        stage_train()
    if args.stage in ("eval", "all"):
        stage_eval()
    if args.stage in ("report", "all"):
        stage_report()
