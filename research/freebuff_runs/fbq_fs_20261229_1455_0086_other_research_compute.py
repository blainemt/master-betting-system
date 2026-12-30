#!/usr/bin/env python3
"""FBQ-FS-20261229-1455-0086 (other_research): cross-sport near-miss v2.

New variants relative to FBQ-FS-20261229-0729-0062 (all walk-forward):
  A. Prior-game near-miss streak (last-2 consecutive) + true cross-market rules
  B. Line-move follow/fade (book open->close) and F3 Kalshi-vs-book line value
  C. Price-bucket favorite/longshot rules (hist F2, F3 main, F3 all-rungs YES/NO)
  D. Extended-feature GLM/HGB models (true cross-market + 2nd-prior + streak feats)
  E. Canonical F3 model-selected OOS slices (GLM/HGB) for frozen_evaluator

Research only. Reads compact derived parquet inputs only (no SQLite/DBs).
Designed for Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

SEED = 202612291455
CUTOFF_ET = "2026-12-26"
F3_START = "2026-12-03"
PRICE_LO, PRICE_HI = 0.10, 0.90
MAX_SPREAD = 0.0501
T0 = time.time()

FR = Path("/workspace/master-betting/research/freebuff_runs")
DEFAULT_INP = FR / "fbq_fs_20261229_1455_0086_work" / "inputs"
DEFAULT_OUT = FR / "fbq_fs_20261229_1455_0086_work" / "agent37_out"
INP = Path(os.environ.get("AGENT37_INPUT_DIR", str(DEFAULT_INP)))
if not (INP / "hist_games.parquet").exists() and (INP / "inputs" / "hist_games.parquet").exists():
    INP = INP / "inputs"
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(DEFAULT_OUT)))
OUT.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    print(f"[compute {time.time() - T0:6.1f}s] {msg}", flush=True)


# ------------------------------------------------------------------ helpers
def am2dec(x):
    x = np.asarray(pd.to_numeric(x, errors="coerce"), dtype=float)
    a = np.abs(x)
    dec = np.where(x > 0, 1.0 + a / 100.0, 1.0 + 100.0 / a)
    return np.where(np.isfinite(x) & (x != 0), dec, np.nan)


def kalshi_fee(contracts, price):
    c = np.asarray(contracts, dtype=float)
    p = np.asarray(price, dtype=float)
    return np.ceil(0.07 * c * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def ece(y, p, bins=10):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum():
            e += (m.sum() / len(y)) * abs(y[m].mean() - p[m].mean())
    return float(e)


def cluster_mean_test(diff, clusters):
    d = pd.DataFrame({"d": np.asarray(diff, float), "c": np.asarray(clusters).astype(str)})
    d = d[np.isfinite(d["d"])]
    if len(d) == 0:
        return np.nan, np.nan, np.nan, np.nan, np.nan
    N = len(d)
    m = float(d["d"].mean())
    gs = d.assign(r=d["d"] - m).groupby("c")["r"].sum()
    G = len(gs)
    if G < 2:
        return m, np.nan, np.nan, np.nan, np.nan
    var = float((gs ** 2).sum()) * (G / (G - 1.0)) / (N ** 2)
    se = math.sqrt(max(var, 0.0))
    if se <= 1e-12:
        p = 0.0 if abs(m) > 1e-12 else 1.0
        return m, m, m, float(p), (math.inf if m > 0 else (-math.inf if m < 0 else 0.0))
    z = m / se
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return m, m - 1.96 * se, m + 1.96 * se, float(p), float(z)


def one_sided_p(m, p2):
    if not np.isfinite(p2):
        return np.nan
    return p2 / 2.0 if m > 0 else 1.0 - p2 / 2.0


def bh_q(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_p(p):
    p = np.asarray(p, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    idx = np.where(ok)[0]
    pv = p[idx]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    run = 0.0
    for i in range(m):
        run = max(run, (m - i) * ranked[i])
        adj[i] = min(1.0, run)
    tmp = np.empty(m)
    tmp[order] = adj
    out[idx] = tmp
    return out


def metrics(y, p, pm):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    pm = np.clip(np.asarray(pm, float), 1e-6, 1 - 1e-6)
    out = {"n": int(len(y)), "hit_rate": float(y.mean()) if len(y) else np.nan}
    if len(y):
        out.update({
            "brier_model": float(np.mean((p - y) ** 2)),
            "brier_market": float(np.mean((pm - y) ** 2)),
            "brier_skill_vs_market": float(np.mean((pm - y) ** 2) - np.mean((p - y) ** 2)),
            "log_loss_model": float(log_loss(y, p, labels=[0, 1])) if len(np.unique(y)) > 1 else np.nan,
            "log_loss_market": float(log_loss(y, pm, labels=[0, 1])) if len(np.unique(y)) > 1 else np.nan,
            "ece_model": ece(y, p),
            "ece_market": ece(y, pm),
            "auc_model": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else np.nan,
        })
    return out


def sign_nm(d):
    return np.where(np.abs(d - 0.5) < 1e-9, 1.0, np.where(np.abs(d + 0.5) < 1e-9, -1.0, 0.0))


def days_from_epoch(s):
    """Timezone-naive ET date strings -> integer days since 1970 (unit-safe)."""
    return (pd.to_datetime(s) - pd.Timestamp("1970-01-01")).dt.days.astype(float)


# ------------------------------------------------------------------ load inputs
log(f"loading compact inputs from {INP}")
h_raw = pd.read_parquet(INP / "hist_games.parquet")
f3m = pd.read_parquet(INP / "f3_main_games.parquet")
f3t = pd.read_parquet(INP / "f3_tickers.parquet")
nm = pd.read_parquet(INP / "f3_ncaab_games_map.parquet")
nc = pd.read_parquet(INP / "f3_ncaab_code_map.parquet")

h = h_raw.copy()
h["date_et"] = pd.to_datetime(h["date_et"]).dt.strftime("%Y-%m-%d")
for c in ["home_team_key", "away_team_key"]:
    h[c] = h[c].astype(str)
f3m["slate_date"] = pd.to_datetime(f3m["slate_date"]).dt.strftime("%Y-%m-%d")
f3t["slate_date"] = pd.to_datetime(f3t["slate_date"]).dt.strftime("%Y-%m-%d")
code_abbr = nc.set_index(["game_key", "code"])["abbr"].to_dict()
log(f"hist {len(h)} rows; f3_main {len(f3m)}; f3_tickers {len(f3t)}")

# ------------------------------------------------------------------ true team history (both markets)
# One game record per (league, game_id) with total & spread near-miss signs.
tot_h = h[h["market"] == "total"][["league", "game_id", "date_et", "home_team_key", "away_team_key", "result_dist"]].drop_duplicates(["league", "game_id"]).rename(columns={"result_dist": "tot_dist"})
sp_h = h[h["market"] == "spread"][["league", "game_id", "result_dist"]].drop_duplicates(["league", "game_id"]).rename(columns={"result_dist": "h_cover"})
gm = tot_h.merge(sp_h, on=["league", "game_id"], how="outer")
gm["tot_nm"] = sign_nm(pd.to_numeric(gm["tot_dist"], errors="coerce"))
gm["h_ats_nm"] = sign_nm(pd.to_numeric(gm["h_cover"], errors="coerce"))
gm["a_ats_nm"] = -gm["h_ats_nm"]
rec_h = gm[["league", "date_et", "home_team_key", "tot_nm", "h_ats_nm"]].rename(columns={"home_team_key": "team", "h_ats_nm": "ats_nm"})
rec_a = gm[["league", "date_et", "away_team_key", "tot_nm", "a_ats_nm"]].rename(columns={"away_team_key": "team", "a_ats_nm": "ats_nm"})
team_hist = pd.concat([rec_h, rec_a], ignore_index=True).dropna(subset=["team"])
team_hist = team_hist.drop_duplicates(["league", "team", "date_et"], keep="last")
team_hist["d_int"] = days_from_epoch(team_hist["date_et"])
team_hist = team_hist.sort_values(["league", "team", "d_int"])
idx = {}
for (lg, tm), g in team_hist.groupby(["league", "team"], sort=False):
    idx[(lg, tm)] = (g["d_int"].to_numpy(), g["tot_nm"].to_numpy(float), g["ats_nm"].to_numpy(float))
log(f"team history index {len(idx)} team-league keys, rows {len(team_hist)}")


def attach_team_prior(df, league_col, date_col, home_col, away_col):
    d_int = days_from_epoch(df[date_col]).to_numpy()
    leagues = df[league_col].astype(str).to_numpy()
    out = {}
    violations = 0
    for side, col in [("home", home_col), ("away", away_col)]:
        teams = df[col].astype(str).to_numpy()
        tot1 = np.zeros(len(df)); ats1 = np.zeros(len(df))
        tot2 = np.zeros(len(df)); ats2 = np.zeros(len(df))
        rest = np.full(len(df), np.nan); prev_ok = np.zeros(len(df))
        for i in range(len(df)):
            arr = idx.get((leagues[i], teams[i]))
            if arr is None:
                continue
            pos = int(np.searchsorted(arr[0], d_int[i], side="left")) - 1
            if pos >= 0:
                if arr[0][pos] >= d_int[i]:
                    violations += 1
                    continue
                tot1[i] = arr[1][pos]; ats1[i] = arr[2][pos]
                rest[i] = float(d_int[i] - arr[0][pos]); prev_ok[i] = 1.0
                if pos >= 1:
                    tot2[i] = arr[1][pos - 1]; ats2[i] = arr[2][pos - 1]
        out[f"{side}_prev_total_nm"] = tot1
        out[f"{side}_prev_ats_nm"] = ats1
        out[f"{side}_prev_total_nm2"] = tot2
        out[f"{side}_prev_ats_nm2"] = ats2
        out[f"{side}_tot_streak"] = np.where((tot1 == tot2) & (tot1 != 0), tot1, 0.0)
        out[f"{side}_ats_streak"] = np.where((ats1 == ats2) & (ats1 != 0), ats1, 0.0)
        out[f"{side}_rest_raw"] = rest
        out[f"{side}_prev_ok"] = prev_ok
    for k, v in out.items():
        df[k] = v
    return df, violations


# ------------------------------------------------------------------ hist modeling frame
def valid_am_odds(x):
    x = pd.to_numeric(x, errors="coerce")
    return x.notna() & (x.abs() >= 100.0) & (x.abs() <= 20000.0) & (x != 0)


hist = h.copy()
hist["y_target"] = hist["y_a"]
hist["p_fair_target"] = hist["p_fair_a"]
hist["_valid_odds"] = valid_am_odds(hist["book_odds_a"]) & valid_am_odds(hist["book_odds_b"])
invalid_odds_hist = int((~hist["_valid_odds"]).sum())
hist = hist[hist["_valid_odds"]].copy()
hist["market_logit"] = logit(hist["p_fair_target"])
hist["line_signed"] = pd.to_numeric(hist["line"], errors="coerce")
hist["line_move_raw"] = pd.to_numeric(hist["line_move"], errors="coerce")
hist["line_move_f"] = hist["line_move_raw"].clip(-30, 30).fillna(0.0)
hist["game_uid"] = hist["league"] + "|" + hist["game_id"].astype(str) + "|" + hist["market"]
# true cross-market prior features for hist (strictly prior)
hist, hist_prior_violations = attach_team_prior(hist, "league", "date_et", "home_team_key", "away_team_key")
hist["rest_home"] = pd.to_numeric(hist["home_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
hist["rest_away"] = pd.to_numeric(hist["away_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
hist["b2b_home"] = (pd.to_numeric(hist["home_rest_raw"], errors="coerce") == 1).fillna(False).astype(float)
hist["b2b_away"] = (pd.to_numeric(hist["away_rest_raw"], errors="coerce") == 1).fillna(False).astype(float)
hist["has_prior"] = ((hist["home_prev_ok"] > 0) & (hist["away_prev_ok"] > 0)).astype(float)
hist["is_NBA"] = (hist["league"] == "NBA").astype(float)
hist["is_NFL"] = (hist["league"] == "NFL").astype(float)
hist["is_NHL"] = (hist["league"] == "NHL").astype(float)
# validation: rebuilt last-game flags vs stored 0062 flags on matching market only
match_val = {}
for mk, cols, prefix in [("total", ["home_prev_total_nm", "away_prev_total_nm"], "total"),
                         ("spread", ["home_prev_ats_nm", "away_prev_ats_nm"], "ats")]:
    idx_m = hist.index[hist["market"] == mk]
    for c in cols:
        stored = pd.to_numeric(h_raw.loc[idx_m, c], errors="coerce").fillna(0).to_numpy()
        ours = pd.to_numeric(hist.loc[idx_m, c], errors="coerce").fillna(0).to_numpy()
        match_val[f"{prefix}_{c}"] = float((stored == ours).mean()) if len(idx_m) else None
log(f"hist rebuilt prior flags agreement (matching market): {match_val}; violations={hist_prior_violations}")
log(f"hist new feature nonzeros: home_tot_streak={int((hist['home_tot_streak'] != 0).sum())} "
    f"away_tot_streak={int((hist['away_tot_streak'] != 0).sum())} "
    f"home_ats_streak={int((hist['home_ats_streak'] != 0).sum())} "
    f"home_prev_total_nm={int((hist['home_prev_total_nm'] != 0).sum())} "
    f"home_prev_ats_nm={int((hist['home_prev_ats_nm'] != 0).sum())}")

# ------------------------------------------------------------------ game outcome map for F3
f3_games = f3m[["game_key", "sport", "slate_date", "home_team", "away_team",
                 "team_a", "team_b", "score_a", "score_b", "total_score"]].drop_duplicates("game_key").copy()
f3_games = f3_games.merge(
    nm[["game_key", "game_id", "home_abbr", "away_abbr", "home_score", "away_score",
        "home_spread", "away_spread", "total", "home_spread_odds", "away_spread_odds",
        "over_odds", "under_odds"]],
    on="game_key", how="left", suffixes=("", "_map"))
pro_home_score = np.where(f3_games["home_team"] == f3_games["team_a"], f3_games["score_a"],
                          np.where(f3_games["home_team"] == f3_games["team_b"], f3_games["score_b"], np.nan))
pro_away_score = np.where(f3_games["away_team"] == f3_games["team_a"], f3_games["score_a"],
                          np.where(f3_games["away_team"] == f3_games["team_b"], f3_games["score_b"], np.nan))
is_nc = f3_games["sport"] == "NCAAB"
f3_games["home_key"] = np.where(is_nc, f3_games["home_abbr"], f3_games["home_team"])
f3_games["away_key"] = np.where(is_nc, f3_games["away_abbr"], f3_games["away_team"])
f3_games["hs"] = pd.to_numeric(np.where(is_nc, f3_games["home_score"], pro_home_score), errors="coerce")
f3_games["as"] = pd.to_numeric(np.where(is_nc, f3_games["away_score"], pro_away_score), errors="coerce")
f3_games["home_key"] = f3_games["home_key"].astype(str)
f3_games["away_key"] = f3_games["away_key"].astype(str)

# book closing lines join from hist
h_sp = h[h["market"] == "spread"].drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"])
h_tot = h[h["market"] == "total"].drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"])
sp_map = h_sp.set_index(["league", "date_et", "home_team_key", "away_team_key"])
tot_map = h_tot.set_index(["league", "date_et", "home_team_key", "away_team_key"])
_hnc_sp = h[(h["league"] == "NCAAB") & (h["market"] == "spread")].copy()
_hnc_sp["gid_s"] = _hnc_sp["game_id"].astype(str)
h_nc_sp = _hnc_sp.drop_duplicates("gid_s").set_index("gid_s")
_hnc_tot = h[(h["league"] == "NCAAB") & (h["market"] == "total")].copy()
_hnc_tot["gid_s"] = _hnc_tot["game_id"].astype(str)
h_nc_tot = _hnc_tot.drop_duplicates("gid_s").set_index("gid_s")
f3_games["map_gid"] = f3_games["game_id"].astype(str)
book_hs, book_tot, book_phc, book_po, book_hm, book_tm = [], [], [], [], [], []
for r in f3_games.itertuples(index=False):
    key = (r.sport, r.slate_date, str(r.home_key), str(r.away_key))
    hs_val = np.nan; tot_val = np.nan; phc = np.nan; po = np.nan; hm = np.nan; tm = np.nan
    if key in sp_map.index:
        row = sp_map.loc[key]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        hs_val = row["line"]; phc = row["p_fair_a"]; hm = row["line_move"]
    elif r.sport == "NCAAB" and r.map_gid in h_nc_sp.index:
        row = h_nc_sp.loc[r.map_gid]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        hs_val = row["line"]; phc = row["p_fair_a"]; hm = row["line_move"]
    if key in tot_map.index:
        row = tot_map.loc[key]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        tot_val = row["line"]; po = row["p_fair_a"]; tm = row["line_move"]
    elif r.sport == "NCAAB" and r.map_gid in h_nc_tot.index:
        row = h_nc_tot.loc[r.map_gid]
        if isinstance(row, pd.DataFrame):
            row = row.iloc[0]
        tot_val = row["line"]; po = row["p_fair_a"]; tm = row["line_move"]
    book_hs.append(hs_val); book_tot.append(tot_val); book_phc.append(phc); book_po.append(po)
    book_hm.append(hm); book_tm.append(tm)
f3_games["book_home_spread"] = book_hs
f3_games["book_total"] = book_tot
f3_games["book_p_home_cover"] = book_phc
f3_games["book_p_over"] = book_po
f3_games["book_spread_move"] = pd.to_numeric(pd.Series(book_hm), errors="coerce")
f3_games["book_total_move"] = pd.to_numeric(pd.Series(book_tm), errors="coerce")
f3_games["fav_is_home"] = np.where(f3_games["book_home_spread"] < 0, 1.0,
                                   np.where(f3_games["book_home_spread"] > 0, 0.0, np.nan))
f3_games["fav_key"] = np.where(f3_games["fav_is_home"] == 1, f3_games["home_key"],
                               np.where(f3_games["fav_is_home"] == 0, f3_games["away_key"], None))
# true cross-market prior features at game level (strictly prior ET slate date)
f3_games, f3_prior_violations = attach_team_prior(f3_games, "sport", "slate_date", "home_key", "away_key")
log(f"F3 game map: n={len(f3_games)} scores={int(f3_games['hs'].notna().sum())} "
    f"book_sp={int(f3_games['book_home_spread'].notna().sum())} book_tot={int(f3_games['book_total'].notna().sum())}; "
    f"prior violations={f3_prior_violations}")

# per-game feature lookup
game_feat_cols = ["game_key", "home_key", "away_key", "hs", "as", "fav_is_home", "fav_key",
                  "book_home_spread", "book_total", "book_spread_move", "book_total_move",
                  "home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
                  "home_prev_total_nm2", "away_prev_total_nm2", "home_prev_ats_nm2", "away_prev_ats_nm2",
                  "home_tot_streak", "away_tot_streak", "home_ats_streak", "away_ats_streak",
                  "home_rest_raw", "away_rest_raw", "home_prev_ok", "away_prev_ok"]
gfeat = f3_games[["game_key", "home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
                   "home_prev_total_nm2", "away_prev_total_nm2", "home_prev_ats_nm2", "away_prev_ats_nm2",
                   "home_tot_streak", "away_tot_streak", "home_ats_streak", "away_ats_streak",
                   "home_rest_raw", "away_rest_raw", "home_prev_ok", "away_prev_ok"]].drop_duplicates("game_key").copy()

# ------------------------------------------------------------------ F3 ticker outcomes (all rungs)
def ticker_y_frame(df):
    d = df.copy()
    d = d.merge(f3_games[["game_key", "sport", "slate_date", "home_key", "away_key", "hs", "as",
                          "fav_is_home", "fav_key", "book_home_spread", "book_total",
                          "book_spread_move", "book_total_move"]],
                on="game_key", how="left", suffixes=("", "_g"))
    if "slate_date_g" in d.columns:
        d["slate_date"] = d["slate_date"].where(d["slate_date"].notna(), d["slate_date_g"])
    tk = []
    for r in d.itertuples(index=False):
        if r.sport == "NCAAB":
            tk.append(code_abbr.get((r.game_key, r.ticker_team)))
        else:
            tk.append(r.ticker_team)
    d["ticker_team_key"] = tk
    d["ticker_is_home"] = (d["ticker_team_key"].astype(str) == d["home_key"].astype(str)) & d["ticker_team_key"].notna()
    total = d["hs"] + d["as"]
    hm = d["hs"] - d["as"]
    margin_tk = np.where(d["ticker_team_key"].astype(str) == d["home_key"].astype(str), hm,
                         np.where(d["ticker_team_key"].astype(str) == d["away_key"].astype(str), -hm, np.nan))
    dist = np.where(d["market"] == "total", total - d["line"], margin_tk - d["line"])
    y_der = np.where(dist > 0, 1.0, np.where(dist < 0, 0.0, np.nan))
    d["dist"] = pd.to_numeric(dist, errors="coerce")
    d["y_derived"] = y_der
    d["y_final"] = np.where(d["y_derived"].notna(), d["y_derived"], pd.to_numeric(d["y_yes"], errors="coerce"))
    d["home_team_key"] = d["home_key"]
    d["away_team_key"] = d["away_key"]
    d["game_uid"] = d["game_key"].astype(str) + "|" + d["market"].astype(str)
    return d


f3t2 = ticker_y_frame(f3t)
valid_nc = f3t2[(f3t2["sport"] == "NCAAB") & f3t2["y_yes"].notna() & f3t2["y_derived"].notna()]
nc_agree = float((valid_nc["y_yes"] == valid_nc["y_derived"]).mean()) if len(valid_nc) else None
valid_pro = f3t2[(f3t2["sport"] != "NCAAB") & f3t2["y_yes"].notna() & f3t2["y_derived"].notna()]
pro_agree = float((valid_pro["y_yes"] == valid_pro["y_derived"]).mean()) if len(valid_pro) else None
log(f"F3 ticker outcome validation: NCAAB n={len(valid_nc)} agree={nc_agree}; PRO n={len(valid_pro)} agree={pro_agree}")
gs_et = pd.to_datetime(f3t2["game_start_utc"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
et_mismatch = int((gs_et != f3t2["slate_date"]).sum())

# all-rungs frame: attach game-level prior features
f3ar = f3t2.merge(gfeat, on="game_key", how="left")
f3ar["mid_yes"] = (pd.to_numeric(f3ar["yes_bid"], errors="coerce") + pd.to_numeric(f3ar["yes_ask"], errors="coerce")) / 2.0
f3ar["spread_yes"] = pd.to_numeric(f3ar["yes_ask"], errors="coerce") - pd.to_numeric(f3ar["yes_bid"], errors="coerce")
f3ar["line_signed"] = pd.to_numeric(f3ar["line"], errors="coerce")
f3ar["rest_home"] = pd.to_numeric(f3ar["home_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
f3ar["rest_away"] = pd.to_numeric(f3ar["away_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
f3ar["has_prior"] = ((f3ar["home_prev_ok"] > 0) & (f3ar["away_prev_ok"] > 0)).astype(float)
log(f"F3 all-rung frame rows={len(f3ar)} settled={int(f3ar['y_final'].notna().sum())}")

# ------------------------------------------------------------------ F3 main analysis frame
tot = f3m[f3m["market"] == "total"].copy()
tot = tot.merge(f3_games[["game_key", "sport", "slate_date", "home_key", "away_key", "hs", "as",
                          "book_total", "book_p_over", "book_total_move", "fav_is_home"]],
                on="game_key", how="left", suffixes=("", "_g"))
if "slate_date_g" in tot.columns:
    tot["slate_date"] = tot["slate_date"].where(tot["slate_date"].notna(), tot["slate_date_g"])
tot["home_team_key"] = tot["home_key"]
tot["away_team_key"] = tot["away_key"]
tot["ticker_team_key"] = None
tot["ticker_is_home"] = False
tot_actual = tot["hs"] + tot["as"]
tot["dist"] = pd.to_numeric(tot_actual - pd.to_numeric(tot["line"], errors="coerce"), errors="coerce")
tot["y_derived"] = np.where(tot["dist"] > 0, 1.0, np.where(tot["dist"] < 0, 0.0, np.nan))
tot["y_final"] = np.where(tot["y_derived"].notna(), tot["y_derived"], pd.to_numeric(tot["y_yes"], errors="coerce"))
tot["mid_yes"] = (pd.to_numeric(tot["yes_bid"], errors="coerce") + pd.to_numeric(tot["yes_ask"], errors="coerce")) / 2.0
tot["market"] = "total"
tot["line_signed"] = pd.to_numeric(tot["line"], errors="coerce")
tot["y_target"] = tot["y_final"]
tot["p_fair_target"] = tot["mid_yes"]
tot["is_spread_main"] = False
tot["game_uid"] = tot["game_key"].astype(str) + "|total"

tsp = f3t2[f3t2["market"] == "spread"].copy()
tsp["is_fav_ticker"] = (tsp["ticker_team_key"].astype(str) == tsp["fav_key"].astype(str)) & tsp["fav_key"].notna()
favrows = tsp[tsp["is_fav_ticker"]].copy()
favrows["absmtt"] = (favrows["mid_yes"] - 0.5).abs()
spread_main = favrows.sort_values(["game_key", "absmtt", "snapshot_ts_utc"]).drop_duplicates("game_key", keep="first").copy()
spread_main["home_team_key"] = spread_main["home_key"]
spread_main["away_team_key"] = spread_main["away_key"]
spread_main["ticker_is_home"] = spread_main["ticker_team_key"].astype(str) == spread_main["home_team_key"].astype(str)
spread_main["fav_is_home"] = spread_main["ticker_is_home"].astype(float)
spread_main["y_target"] = np.where(spread_main["ticker_is_home"], spread_main["y_final"], 1.0 - spread_main["y_final"])
spread_main["p_fair_target"] = np.where(spread_main["ticker_is_home"], spread_main["mid_yes"], 1.0 - spread_main["mid_yes"])
signed = pd.to_numeric(spread_main["book_home_spread"], errors="coerce")
signed = signed.where(signed.notna(), pd.Series(np.where(spread_main["ticker_is_home"], -spread_main["line"], spread_main["line"]), index=spread_main.index))
spread_main["line_signed"] = signed
spread_main["is_spread_main"] = True
spread_main["game_uid"] = spread_main["game_key"].astype(str) + "|spread"

common = ["ticker", "series", "sport", "market", "game_key", "slate_date", "line", "yes_bid", "yes_ask",
          "no_bid", "no_ask", "minutes_to_tip", "snapshot_ts_utc", "game_start_utc",
          "home_team_key", "away_team_key", "ticker_team_key", "ticker_is_home", "fav_is_home",
          "dist", "y_final", "mid_yes", "line_signed", "y_target", "p_fair_target", "is_spread_main",
          "book_home_spread", "book_total", "book_spread_move", "book_total_move", "game_uid"]
for c in common:
    if c not in tot.columns:
        tot[c] = np.nan
    if c not in spread_main.columns:
        spread_main[c] = np.nan
f3 = pd.concat([tot[common], spread_main[common]], ignore_index=True)
f3 = f3.merge(gfeat, on="game_key", how="left")
f3["y_target"] = pd.to_numeric(f3["y_target"], errors="coerce")
f3["p_fair_target"] = pd.to_numeric(f3["p_fair_target"], errors="coerce")
f3["market_logit"] = logit(f3["p_fair_target"])
f3["line_move_raw"] = np.where(f3["market"] == "total", pd.to_numeric(f3["book_total_move"], errors="coerce"),
                               pd.to_numeric(f3["book_spread_move"], errors="coerce"))
f3["line_move_f"] = f3["line_move_raw"].clip(-30, 30).fillna(0.0)
f3["is_NBA"] = (f3["sport"] == "NBA").astype(float)
f3["is_NFL"] = (f3["sport"] == "NFL").astype(float)
f3["is_NHL"] = (f3["sport"] == "NHL").astype(float)
f3["rest_home"] = pd.to_numeric(f3["home_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
f3["rest_away"] = pd.to_numeric(f3["away_rest_raw"], errors="coerce").clip(0, 10).fillna(7.0)
f3["b2b_home"] = (pd.to_numeric(f3["home_rest_raw"], errors="coerce") == 1).fillna(False).astype(float)
f3["b2b_away"] = (pd.to_numeric(f3["away_rest_raw"], errors="coerce") == 1).fillna(False).astype(float)
f3["has_prior"] = ((f3["home_prev_ok"] > 0) & (f3["away_prev_ok"] > 0)).astype(float)
# distance of Kalshi line vs book close (pregame-observable, F3 only)
f3["kalshi_minus_book"] = np.where(
    f3["market"] == "total",
    pd.to_numeric(f3["line"], errors="coerce") - pd.to_numeric(f3["book_total"], errors="coerce"),
    pd.to_numeric(f3["line"], errors="coerce") - pd.to_numeric(f3["book_home_spread"], errors="coerce").abs(),
)
log(f"F3 main analysis frame rows={len(f3)} (total {int((f3.market=='total').sum())}, spread {int((f3.market=='spread').sum())}); "
    f"settled={int(f3['y_target'].notna().sum())}")

# ------------------------------------------------------------------ coverage
f3_coverage = {
    "rows_main": int(len(f3)),
    "by_market_main": {str(k): int(v) for k, v in f3["market"].value_counts().items()},
    "by_sport_market_main": {f"{k[0]}|{k[1]}": int(v) for k, v in f3.groupby(["sport", "market"]).size().items()},
    "dates_main": [str(f3["slate_date"].min()), str(f3["slate_date"].max())],
    "n_dates_main": int(f3["slate_date"].nunique()),
    "y_target_settled_main": int(f3["y_target"].notna().sum()),
    "rows_allrungs": int(len(f3ar)),
    "settled_allrungs": int(f3ar["y_final"].notna().sum()),
    "dates_allrungs": [str(f3ar["slate_date"].min()), str(f3ar["slate_date"].max())],
    "n_dates_allrungs": int(f3ar["slate_date"].nunique()),
    "prior_feature_coverage_main": float(f3["has_prior"].mean()),
    "prior_feature_coverage_allrungs": float(f3ar["has_prior"].mean()),
    "line_match_book_le1": float(((pd.to_numeric(spread_main["line"], errors="coerce") -
                                   pd.to_numeric(spread_main["book_home_spread"], errors="coerce").abs()).abs() <= 1.0).mean()),
    "kalshi_minus_book_abs_ge05_share": float((f3["kalshi_minus_book"].abs() >= 0.5).mean()),
}

# ------------------------------------------------------------------ near-miss diagnostics
diag_rows = []


def add_hist_diag(df, split, league, market):
    if len(df) == 0:
        return
    rd = pd.to_numeric(df["result_dist"], errors="coerce")
    nm_mask = rd.abs().sub(0.5).abs() < 1e-9
    n = len(df); k = int(nm_mask.sum())
    nr = df[nm_mask]
    if k:
        win_a = (rd[nm_mask] > 0).to_numpy()
        dec_a = am2dec(nr["book_odds_a"]); dec_b = am2dec(nr["book_odds_b"])
        win_dec = np.where(win_a, dec_a, dec_b)
        raw_odds = np.where(win_a, pd.to_numeric(nr["book_odds_a"], errors="coerce"),
                            pd.to_numeric(nr["book_odds_b"], errors="coerce"))
        vok = np.isfinite(win_dec) & np.isfinite(raw_odds) & (np.abs(raw_odds) >= 100) & (np.abs(raw_odds) <= 20000)
        win_dec = win_dec[vok]
        if len(win_dec) == 0:
            inv_roi_pre = np.nan; inv_roi_post = np.nan; inv_mean_dec = np.nan
        else:
            C = win_dec
            p_imp = 1.0 / win_dec
            fee = kalshi_fee(C, p_imp)
            profit_post = (win_dec - 1.0) - fee
            capital = 1.0 + fee
            inv_roi_pre = float(np.nanmean(win_dec - 1.0))
            inv_roi_post = float(np.nanmean(profit_post / capital))
            inv_mean_dec = float(np.nanmean(win_dec))
    else:
        inv_roi_pre = np.nan; inv_roi_post = np.nan; inv_mean_dec = np.nan
    diag_rows.append({
        "split": split, "league": league, "market": market, "n": int(n),
        "near_miss_05_n": k, "near_miss_05_share": float(k / n) if n else np.nan,
        "push_share": float((rd.abs() < 1e-9).mean()),
        "nm_over_home_share": float((rd[nm_mask] > 0).mean()) if k else np.nan,
        "inverse_side_lookahead_roi_pre_fee": inv_roi_pre,
        "inverse_side_lookahead_roi_post_fee": inv_roi_post,
        "inverse_side_mean_odds": inv_mean_dec,
        "note": "post-game-selected diagnostic only; inverse winning side bought at close/ask",
    })


def add_f3_diag(df, split, league, market):
    if len(df) == 0:
        return
    d = df[pd.to_numeric(df["dist"], errors="coerce").notna()].copy()
    if len(d) == 0:
        return
    dist = pd.to_numeric(d["dist"], errors="coerce")
    nm_mask = dist.abs().sub(0.5).abs() < 1e-9
    n = len(d); k = int(nm_mask.sum())
    nr = d[nm_mask]
    if k:
        win_yes = (pd.to_numeric(nr["dist"], errors="coerce") > 0).to_numpy()
        ask = np.where(win_yes, pd.to_numeric(nr["yes_ask"], errors="coerce"), pd.to_numeric(nr["no_ask"], errors="coerce"))
        ask = np.clip(ask, 0.01, 0.99)
        C = 1.0 / ask
        fee = kalshi_fee(C, ask)
        profit_post = C * (1.0 - ask) - fee
        capital = C * ask + fee
        inv_roi_post = float(np.nanmean(profit_post / capital))
        inv_roi_pre = float(np.nanmean((1.0 - ask) / ask))
        inv_mean = float(np.nanmean(1.0 / ask))
    else:
        inv_roi_pre = np.nan; inv_roi_post = np.nan; inv_mean = np.nan
    diag_rows.append({
        "split": split, "league": league, "market": market, "n": int(n),
        "near_miss_05_n": k, "near_miss_05_share": float(k / n) if n else np.nan,
        "push_share": float((dist.abs() < 1e-9).mean()),
        "nm_over_home_share": float((pd.to_numeric(nr["dist"], errors="coerce") > 0).mean()) if k else np.nan,
        "inverse_side_lookahead_roi_pre_fee": inv_roi_pre,
        "inverse_side_lookahead_roi_post_fee": inv_roi_post,
        "inverse_side_mean_odds": inv_mean,
        "note": "F3 real Kalshi ask; post-game-selected lookahead diagnostic only",
    })


for lg in ["NCAAB", "NBA", "NFL", "NHL"]:
    for mk in ["total", "spread"]:
        add_hist_diag(h[(h["league"] == lg) & (h["market"] == mk)], "hist_all", lg, mk)
for lg in ["NCAAB", "NBA", "NFL", "NHL"]:
    for mk in ["total", "spread"]:
        add_f3_diag(f3[(f3["sport"] == lg) & (f3["market"] == mk)], "F3_test_main", lg, mk)
        add_f3_diag(f3ar[(f3ar["sport"] == lg) & (f3ar["market"] == mk)], "F3_test_all_rungs", lg, mk)
diag = pd.DataFrame(diag_rows)
diag.to_csv(OUT / "near_miss_diagnostics.csv", index=False)

# NEW diagnostic: near-miss clustering (prior-game near-miss -> today near-miss)
clust_rows = []
for split, df in [("hist_F2", hist[hist["season_label"] == "2025-26"]), ("hist_F3train", hist[hist["date_et"] <= "2026-11-30"]),
                  ("F3_main", f3[f3["y_target"].notna()]), ("F3_allrungs", f3ar[f3ar["y_final"].notna()])]:
    for mk in ["total", "spread"]:
        d = df[df["market"] == mk]
        if len(d) == 0:
            continue
        prev = (pd.to_numeric(d["home_prev_total_nm"], errors="coerce").fillna(0) != 0) | (pd.to_numeric(d["away_prev_total_nm"], errors="coerce").fillna(0) != 0) if mk == "total" else \
               (pd.to_numeric(d["home_prev_ats_nm"], errors="coerce").fillna(0) != 0) | (pd.to_numeric(d["away_prev_ats_nm"], errors="coerce").fillna(0) != 0)
        if split.startswith("hist"):
            nm = pd.to_numeric(d["result_dist"], errors="coerce").abs().sub(0.5).abs() < 1e-9
        else:
            dd = pd.to_numeric(d["dist"], errors="coerce")
            nm = dd.abs().sub(0.5).abs() < 1e-9
        nm = nm.fillna(False)
        a = nm & prev; b = nm & (~prev)
        clust_rows.append({
            "split": split, "market": mk, "n": int(len(d)),
            "prior_nm_share": float(prev.mean()),
            "nearmiss_share_after_prior_nm": float(a.sum() / max(prev.sum(), 1)),
            "nearmiss_share_after_no_prior_nm": float(b.sum() / max((~prev).sum(), 1)),
            "lift": float((a.sum() / max(prev.sum(), 1)) - (b.sum() / max((~prev).sum(), 1))),
            "n_prior_nm": int(prev.sum()),
        })
pd.DataFrame(clust_rows).to_csv(OUT / "near_miss_clustering.csv", index=False)

# ------------------------------------------------------------------ price bucket diagnostics
PBUCKETS = [(0.05, 0.15), (0.15, 0.30), (0.30, 0.50), (0.50, 0.70), (0.70, 0.85), (0.85, 0.95)]
bdiag_rows = []
for split, df, pcol, ycol in [
    ("hist_F2_total", hist[(hist["season_label"] == "2025-26") & (hist["market"] == "total")], "p_fair_a", "y_a"),
    ("hist_F2_spread", hist[(hist["season_label"] == "2025-26") & (hist["market"] == "spread")], "p_fair_a", "y_a"),
    ("F3_main_total", f3[(f3["y_target"].notna()) & (f3["market"] == "total")], "p_fair_target", "y_target"),
    ("F3_main_spread", f3[(f3["y_target"].notna()) & (f3["market"] == "spread")], "p_fair_target", "y_target"),
]:
    p = pd.to_numeric(df[pcol], errors="coerce"); y = pd.to_numeric(df[ycol], errors="coerce")
    for lo, hi in PBUCKETS:
        m = (p >= lo) & (p < hi) & y.notna()
        if m.sum():
            bdiag_rows.append({"split": split, "side": "A/target", "bucket": f"[{lo:.2f},{hi:.2f})",
                               "n": int(m.sum()), "pred_mean": float(p[m].mean()), "hit_rate": float(y[m].mean()),
                               "gap": float(y[m].mean() - p[m].mean())})
for mk in ["total", "spread"]:
    d = f3ar[(f3ar["market"] == mk) & f3ar["y_final"].notna()]
    for side in ["yes", "no"]:
        ask = pd.to_numeric(d["yes_ask" if side == "yes" else "no_ask"], errors="coerce")
        y = pd.to_numeric(d["y_final"], errors="coerce") if side == "yes" else 1.0 - pd.to_numeric(d["y_final"], errors="coerce")
        for lo, hi in PBUCKETS:
            m = (ask >= lo) & (ask < hi) & y.notna() & ((pd.to_numeric(d["yes_ask"], errors="coerce") - pd.to_numeric(d["yes_bid"], errors="coerce")) <= MAX_SPREAD)
            if m.sum():
                bdiag_rows.append({"split": f"F3_allrungs_{mk}", "side": side, "bucket": f"[{lo:.2f},{hi:.2f})",
                                   "n": int(m.sum()), "pred_mean": float(ask[m].mean()), "hit_rate": float(y[m].mean()),
                                   "gap": float(y[m].mean() - ask[m].mean())})
pd.DataFrame(bdiag_rows).to_csv(OUT / "price_bucket_diagnostics.csv", index=False)

# ------------------------------------------------------------------ folds
train_f1 = hist[(hist["league"] == "NCAAB") & (hist["season_label"] == "2023-24")].copy()
test_f1 = hist[(hist["league"] == "NCAAB") & (hist["season_label"] == "2024-25")].copy()
train_f2 = hist[((hist["league"] == "NCAAB") & (hist["season_label"].isin(["2023-24", "2024-25"]))) |
                ((hist["league"] != "NCAAB") & (hist["season_label"] == "2024-25"))].copy()
test_f2 = hist[hist["season_label"] == "2025-26"].copy()
train_f3 = hist[hist["date_et"] <= "2026-11-30"].copy()
test_f3 = f3[(f3["y_target"].notna()) & (f3["p_fair_target"].notna()) &
             (f3["slate_date"] >= F3_START) & (f3["slate_date"] <= CUTOFF_ET)].copy()
log(f"pandas {pd.__version__}")
log(f"fold sizes: F1 {len(train_f1)}->{len(test_f1)}; F2 {len(train_f2)}->{len(test_f2)}; F3 {len(train_f3)}->{len(test_f3)}")
for nmx, dfx in [("test_f1", test_f1), ("test_f2", test_f2), ("test_f3", test_f3)]:
    log(f"{nmx} feature nonzeros: home_tot_streak={int((dfx['home_tot_streak'] != 0).sum())} "
        f"away_tot_streak={int((dfx['away_tot_streak'] != 0).sum())} "
        f"home_ats_streak={int((dfx['home_ats_streak'] != 0).sum())} "
        f"home_prev_total_nm={int((dfx['home_prev_total_nm'] != 0).sum())} "
        f"home_prev_ats_nm={int((dfx['home_prev_ats_nm'] != 0).sum())}")


def overlap(a, b):
    return int(len(set(a.astype(str)) & set(b.astype(str))))


fold_checks = {}
for nm_fold, tr, te, dtr, dte in [
    ("F1", train_f1, test_f1, "date_et", "date_et"),
    ("F2", train_f2, test_f2, "date_et", "date_et"),
    ("F3", train_f3, test_f3, "date_et", "slate_date"),
]:
    tr_max = str(pd.to_datetime(tr[dtr]).max().date()) if len(tr) else None
    te_min = str(pd.to_datetime(te[dte]).min().date()) if len(te) else None
    fold_checks[nm_fold] = {
        "train_n": int(len(tr)), "test_n": int(len(te)),
        "train_max_date": tr_max, "test_min_date": te_min,
        "train_before_test": bool(tr_max is not None and te_min is not None and tr_max < te_min),
        "train_test_game_overlap": overlap(tr["game_id"] if "game_id" in tr.columns else tr["game_key"],
                                           te["game_id"] if "game_id" in te.columns else te["game_key"]),
    }

FEATS = ["market_logit", "line_signed", "line_move_f",
         "home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
         "home_prev_total_nm2", "away_prev_total_nm2", "home_prev_ats_nm2", "away_prev_ats_nm2",
         "home_tot_streak", "away_tot_streak", "home_ats_streak", "away_ats_streak",
         "rest_home", "rest_away", "b2b_home", "b2b_away", "has_prior",
         "is_NBA", "is_NFL", "is_NHL"]

# ------------------------------------------------------------------ ledger + eval helpers
ledger = []
calib_rows = []


def add_ledger(**kw):
    ledger.append(kw)


def add_empty(variant_id, variant_type, family, market, league_label, fold, scope, note):
    add_ledger(variant_id=variant_id, variant_type=variant_type, family=family, market=market,
               league=league_label, fold=fold, scope=scope, n=0, n_clusters=0,
               metric="roi_post_fee", value=np.nan, value_lo=np.nan, value_hi=np.nan,
               p_value=np.nan, p_type="two_sided_cluster_roi", roi_post_fee=np.nan, roi_pre_fee=np.nan,
               hit_rate=np.nan, fair_hit=np.nan, calib_gap=np.nan, price_mean=np.nan, fee_mean=np.nan,
               note=note + " (0 bets)")


MIN_INFER_N = 20
MIN_INFER_CLUSTERS = 5


def eval_bet_table(bet, variant_id, variant_type, family, market, league_label, fold, scope, note):
    if bet is None or len(bet) < 1:
        add_empty(variant_id, variant_type, family, market, league_label, fold, scope, note)
        return None
    roi_post = float(bet["profit_post"].sum() / bet["capital"].sum())
    roi_pre = float(bet["profit_pre"].sum() / bet["capital"].sum())
    n_cl = int(bet["gid"].nunique())
    inference_ok = (len(bet) >= MIN_INFER_N) and (n_cl >= MIN_INFER_CLUSTERS)
    if inference_ok:
        m, lo, hi, p2, z = cluster_mean_test(bet["profit_post_rate"].to_numpy(), bet["gid"].to_numpy())
        gap = (bet["y"] - bet["p_fair"]).to_numpy()
        gm, glo, ghi, gp2, gz = cluster_mean_test(gap, bet["gid"].to_numpy())
        note2 = note
    else:
        lo = hi = p2 = gm = np.nan
        note2 = note + f"; inference suppressed (n={len(bet)}<{MIN_INFER_N} or clusters={n_cl}<{MIN_INFER_CLUSTERS})"
    add_ledger(variant_id=variant_id, variant_type=variant_type, family=family,
               market=market, league=league_label, fold=fold, scope=scope,
               n=int(len(bet)), n_clusters=n_cl,
               metric="roi_post_fee", value=roi_post, value_lo=lo, value_hi=hi,
               p_value=p2, p_type="two_sided_cluster_roi",
               roi_post_fee=roi_post, roi_pre_fee=roi_pre,
               hit_rate=float(bet["y"].mean()), fair_hit=float(bet["p_fair"].mean()),
               calib_gap=gm, price_mean=float(bet["price_prob"].mean()),
               fee_mean=float(bet["fee"].mean()), note=note2)
    return bet


# ------------------------------------------------------------------ bet-table builders
def bet_hist(df, side, mk, lo=PRICE_LO, hi=PRICE_HI):
    d = df.copy()
    d["_side"] = pd.Series(side, index=d.index, dtype=object)
    d = d[d["_side"].notna()].copy()
    if len(d) == 0:
        return None
    if mk == "total":
        pick_a = (d["_side"] == "over").to_numpy()
    else:
        pick_a = (d["_side"] == "home").to_numpy()
    pfa = pd.to_numeric(d["p_fair_a"], errors="coerce")
    p_fair = np.where(pick_a, pfa, 1.0 - pfa)
    odds = np.where(pick_a, pd.to_numeric(d["book_odds_a"], errors="coerce"),
                    pd.to_numeric(d["book_odds_b"], errors="coerce"))
    ya = pd.to_numeric(d["y_a"], errors="coerce")
    y = np.where(pick_a, ya, 1.0 - ya)
    dec = am2dec(odds)
    ok = np.isfinite(p_fair) & np.isfinite(dec) & np.isfinite(y) & (p_fair >= lo) & (p_fair < hi if hi < 1.0 else p_fair <= hi) & (dec > 1.0)
    d = d[ok].copy()
    if len(d) == 0:
        return None
    p_fair = p_fair[ok]; dec = dec[ok]; y = y[ok]
    p_imp = 1.0 / dec
    win_profit = dec - 1.0
    profit_pre = np.where(y == 1, win_profit, -1.0)
    C = dec
    fee = kalshi_fee(C, p_imp)
    profit_post = profit_pre - fee
    capital = 1.0 + fee
    return pd.DataFrame({
        "gid": d["game_uid"].to_numpy(), "date": d["date_et"].to_numpy(),
        "league": d["league"].to_numpy(), "y": y, "p_fair": p_fair, "price_prob": p_imp,
        "profit_pre": profit_pre, "profit_post": profit_post, "capital": capital, "fee": fee,
        "profit_post_rate": profit_post / capital,
    })


def bet_f3_main(df, side, mk, lo=PRICE_LO, hi=PRICE_HI):
    d = df.copy()
    d["_side"] = pd.Series(side, index=d.index, dtype=object)
    d = d[d["_side"].notna() & pd.to_numeric(d["y_final"], errors="coerce").notna()].copy()
    if len(d) == 0:
        return None
    s = d["_side"].to_numpy()
    if mk == "total":
        pick_yes = s == "over"
    else:
        side_home = s == "home"
        pick_yes = np.where(side_home, d["ticker_is_home"].to_numpy(bool), ~d["ticker_is_home"].to_numpy(bool))
    ask = np.where(pick_yes, pd.to_numeric(d["yes_ask"], errors="coerce"), pd.to_numeric(d["no_ask"], errors="coerce"))
    bid = np.where(pick_yes, pd.to_numeric(d["yes_bid"], errors="coerce"), pd.to_numeric(d["no_bid"], errors="coerce"))
    yf = pd.to_numeric(d["y_final"], errors="coerce").to_numpy()
    y = np.where(pick_yes, yf, 1.0 - yf)
    mid = pd.to_numeric(d["mid_yes"], errors="coerce").to_numpy()
    pf = np.where(pick_yes, mid, 1.0 - mid)
    ok = (np.isfinite(ask) & np.isfinite(bid) & np.isfinite(y) & np.isfinite(pf) &
          (ask >= lo) & ((ask < hi) if hi < 1.0 else (ask <= hi)) & ((ask - bid) <= MAX_SPREAD) &
          (bid >= 0.01) & (ask <= 0.99))
    d = d[ok].copy()
    if len(d) == 0:
        return None
    ask = ask[ok]; bid = bid[ok]; y = y[ok]; pf = pf[ok]
    C = 1.0 / ask
    fee = kalshi_fee(C, ask)
    profit_pre = np.where(y == 1, C * (1.0 - ask), -C * ask)
    profit_post = profit_pre - fee
    capital = C * ask + fee
    return pd.DataFrame({
        "gid": d["game_uid"].to_numpy(), "date": d["slate_date"].to_numpy(),
        "league": d["sport"].to_numpy(), "y": y, "p_fair": pf, "price_prob": ask,
        "profit_pre": profit_pre, "profit_post": profit_post, "capital": capital, "fee": fee,
        "profit_post_rate": profit_post / capital,
    })


def bet_f3_allrungs(df, side, mk, lo=PRICE_LO, hi=PRICE_HI):
    d = df.copy()
    d["_side"] = pd.Series(side, index=d.index, dtype=object)
    d = d[d["_side"].notna() & pd.to_numeric(d["y_final"], errors="coerce").notna()].copy()
    if len(d) == 0:
        return None
    s = d["_side"].to_numpy()
    if mk == "total":
        pick_yes = s == "over"
    else:
        tk = d["ticker_team_key"].astype(str).to_numpy()
        hk = d["home_team_key"].astype(str).to_numpy()
        ak = d["away_team_key"].astype(str).to_numpy()
        pick_yes = np.where(s == "home", tk == hk, np.where(s == "away", tk == ak, False))
    # special yes/no sides for bucket rules
    pick_yes = np.where(s == "yes", True, np.where(s == "no", False, pick_yes))
    ask = np.where(pick_yes, pd.to_numeric(d["yes_ask"], errors="coerce"), pd.to_numeric(d["no_ask"], errors="coerce"))
    bid = np.where(pick_yes, pd.to_numeric(d["yes_bid"], errors="coerce"), pd.to_numeric(d["no_bid"], errors="coerce"))
    yf = pd.to_numeric(d["y_final"], errors="coerce").to_numpy()
    y = np.where(pick_yes, yf, 1.0 - yf)
    mid = pd.to_numeric(d["mid_yes"], errors="coerce").to_numpy()
    pf = np.where(pick_yes, mid, 1.0 - mid)
    ok = (np.isfinite(ask) & np.isfinite(bid) & np.isfinite(y) & np.isfinite(pf) &
          (ask >= lo) & ((ask < hi) if hi < 1.0 else (ask <= hi)) & ((ask - bid) <= MAX_SPREAD) &
          (bid >= 0.01) & (ask <= 0.99))
    d = d[ok].copy()
    if len(d) == 0:
        return None
    ask = ask[ok]; bid = bid[ok]; y = y[ok]; pf = pf[ok]
    C = 1.0 / ask
    fee = kalshi_fee(C, ask)
    profit_pre = np.where(y == 1, C * (1.0 - ask), -C * ask)
    profit_post = profit_pre - fee
    capital = C * ask + fee
    return pd.DataFrame({
        "gid": d["game_uid"].to_numpy(), "date": d["slate_date"].to_numpy(),
        "league": d["sport"].to_numpy(), "y": y, "p_fair": pf, "price_prob": ask,
        "profit_pre": profit_pre, "profit_post": profit_post, "capital": capital, "fee": fee,
        "profit_post_rate": profit_post / capital,
    })


# ------------------------------------------------------------------ Group A rules (near-miss streak + cross-market)
RULES_A = ["T_any_nm2_follow", "T_any_nm2_fade", "S_any_nm2_follow", "S_any_nm2_fade",
           "T_prevats_any_follow", "T_prevats_any_fade", "S_prevtot_any_follow", "S_prevtot_any_fade",
           "T_home_nm2_follow", "T_home_nm2_fade", "S_home_nm2_follow", "S_home_nm2_fade"]
RULES_A_ALLRUNGS = ["T_any_nm2_follow", "T_any_nm2_fade", "S_any_nm2_follow", "S_any_nm2_fade",
                    "T_prevats_any_follow", "T_prevats_any_fade", "S_prevtot_any_follow", "S_prevtot_any_fade"]


def rule_side_new(d, rule):
    out = pd.Series([None] * len(d), index=d.index, dtype=object)
    mk = rule[0]  # T or S
    if mk == "T":
        sub = d[d["market"] == "total"]
    else:
        sub = d[d["market"] == "spread"]
    if len(sub) == 0:
        return out
    ht = pd.to_numeric(sub["home_prev_total_nm"], errors="coerce").fillna(0)
    at = pd.to_numeric(sub["away_prev_total_nm"], errors="coerce").fillna(0)
    ha = pd.to_numeric(sub["home_prev_ats_nm"], errors="coerce").fillna(0)
    aa = pd.to_numeric(sub["away_prev_ats_nm"], errors="coerce").fillna(0)
    hts = pd.to_numeric(sub["home_tot_streak"], errors="coerce").fillna(0)
    ats = pd.to_numeric(sub["away_tot_streak"], errors="coerce").fillna(0)
    has = pd.to_numeric(sub["home_ats_streak"], errors="coerce").fillna(0)
    aas = pd.to_numeric(sub["away_ats_streak"], errors="coerce").fillna(0)
    if mk == "T":
        if rule == "T_home_nm2_follow":
            r = np.where(hts != 0, np.where(hts > 0, "over", "under"), None)
        elif rule == "T_home_nm2_fade":
            r = np.where(hts != 0, np.where(hts > 0, "under", "over"), None)
        elif rule == "T_away_nm2_follow":
            r = np.where(ats != 0, np.where(ats > 0, "over", "under"), None)
        elif rule == "T_away_nm2_fade":
            r = np.where(ats != 0, np.where(ats > 0, "under", "over"), None)
        elif rule in ("T_any_nm2_follow", "T_any_nm2_fade"):
            s = hts + ats
            r = np.where(s != 0, np.where(s > 0, "over", "under") if rule.endswith("follow") else np.where(s > 0, "under", "over"), None)
        elif rule in ("T_prevats_any_follow", "T_prevats_any_fade"):
            s = ha + aa
            r = np.where(s != 0, np.where(s > 0, "over", "under") if rule.endswith("follow") else np.where(s > 0, "under", "over"), None)
        else:
            r = np.array([None] * len(sub), dtype=object)
    else:
        if rule == "S_home_nm2_follow":
            r = np.where(has != 0, np.where(has > 0, "home", "away"), None)
        elif rule == "S_home_nm2_fade":
            r = np.where(has != 0, np.where(has > 0, "away", "home"), None)
        elif rule == "S_away_nm2_follow":
            r = np.where(aas != 0, np.where(aas > 0, "away", "home"), None)
        elif rule == "S_away_nm2_fade":
            r = np.where(aas != 0, np.where(aas > 0, "home", "away"), None)
        elif rule in ("S_any_nm2_follow", "S_any_nm2_fade"):
            s = has + aas
            r = np.where(s != 0, np.where(s > 0, "home", "away") if rule.endswith("follow") else np.where(s > 0, "away", "home"), None)
        elif rule in ("S_prevtot_any_follow", "S_prevtot_any_fade"):
            s = ht + at
            r = np.where(s != 0, np.where(s > 0, "home", "away") if rule.endswith("follow") else np.where(s > 0, "away", "home"), None)
        else:
            r = np.array([None] * len(sub), dtype=object)
    out.loc[sub.index] = r
    return out


log("group A rule evaluations")
for rule in RULES_A:
    mk = "total" if rule.startswith("T_") else "spread"
    mkletter = rule.split("_")[0]
    fam = mkletter + "_near_miss_v2"
    s1 = rule_side_new(test_f1, rule)
    eval_bet_table(bet_hist(test_f1, s1, mk), f"rule_{rule}_F1_NCAAB", "rule", fam, mk, "NCAAB", "F1",
                   "by_league", "hist consensus book close; fee-equivalent exact Kalshi taker fee")
    s2 = rule_side_new(test_f2, rule)
    eval_bet_table(bet_hist(test_f2, s2, mk), f"rule_{rule}_F2_ALL", "rule", fam, mk, "all", "F2",
                   "pooled", "hist consensus book close; fee-equivalent exact Kalshi taker fee")
    s3 = rule_side_new(test_f3, rule)
    eval_bet_table(bet_f3_main(test_f3, s3, mk), f"rule_{rule}_F3_ALL", "rule", fam, mk, "all", "F3",
                   "pooled", "F3 real Kalshi ask; exact taker fee; price 0.10-0.90; spread<=0.05")
    if rule in RULES_A_ALLRUNGS:
        s4 = rule_side_new(f3ar, rule)
        eval_bet_table(bet_f3_allrungs(f3ar, s4, mk), f"rule_{rule}_F3_allrungs", "rule", fam, mk, "all", "F3",
                       "allrungs", "F3 real Kalshi ask all rungs; exact taker fee; price 0.10-0.90; spread<=0.05")

# ------------------------------------------------------------------ Group B line-move & Kalshi-vs-book
RULES_B = ["T_lm_follow_t05", "T_lm_fade_t05", "T_lm_follow_t10", "T_lm_fade_t10",
           "S_lm_follow_t05", "S_lm_fade_t05", "S_lm_follow_t10", "S_lm_fade_t10"]


def lm_side(d, rule):
    mk = "total" if rule.startswith("T_") else "spread"
    thr = 1.0 if rule.endswith("t10") else 0.5
    follow = "_follow_" in rule
    out = pd.Series([None] * len(d), index=d.index, dtype=object)
    sub = d[d["market"] == mk]
    if len(sub) == 0:
        return out
    mv = pd.to_numeric(sub["line_move_raw"], errors="coerce")
    ok = mv.notna() & (mv.abs() >= thr)
    if mk == "total":
        # follow: line up -> over; line down -> under
        r = np.where(mv > 0, "over", "under") if follow else np.where(mv > 0, "under", "over")
    else:
        # home spread close - open; move > 0 = home less favored -> toward away
        r = np.where(mv > 0, "away", "home") if follow else np.where(mv > 0, "home", "away")
    out.loc[sub.index] = np.where(ok, r, None)
    return out


log("group B line-move rule evaluations")
for rule in RULES_B:
    mk = "total" if rule.startswith("T_") else "spread"
    fam = rule.split("_")[0] + "_line_move"
    s2 = lm_side(test_f2, rule)
    eval_bet_table(bet_hist(test_f2, s2, mk), f"rule_{rule}_F2_ALL", "rule", fam, mk, "all", "F2",
                   "pooled", "hist book open->close line move; fee-equivalent exact Kalshi taker fee")
    s3 = lm_side(test_f3, rule)
    eval_bet_table(bet_f3_main(test_f3, s3, mk), f"rule_{rule}_F3_ALL", "rule", fam, mk, "all", "F3",
                   "pooled", "F3 real Kalshi ask; book open->close move; exact taker fee; price 0.10-0.90")

RULES_B2 = ["T_kalshi_total_value_t05", "T_kalshi_total_value_t10",
            "S_kalshi_spread_value_t05", "S_kalshi_spread_value_t10"]


def kalshi_value_side(d, rule):
    mk = "total" if rule.startswith("T_") else "spread"
    thr = 1.0 if rule.endswith("t10") else 0.5
    out = pd.Series([None] * len(d), index=d.index, dtype=object)
    sub = d[d["market"] == mk]
    if len(sub) == 0:
        return out
    diff = pd.to_numeric(sub["kalshi_minus_book"], errors="coerce")
    ok = diff.notna() & (diff.abs() >= thr - 1e-9)
    if mk == "total":
        # Kalshi total lower than book -> over is easier -> bet over
        r = np.where(diff < 0, "over", "under")
    else:
        # Kalshi favorite line smaller than book -> favorite covers easier (yes in main frame)
        # main spread frame ticker = favorite; 'home'/'away' requires ticker_is_home mapping in bet_f3_main
        fav_is_home_side = np.where(sub["ticker_is_home"].astype(bool), "home", "away")
        dog_is_home_side = np.where(sub["ticker_is_home"].astype(bool), "away", "home")
        r = np.where(diff < 0, fav_is_home_side, dog_is_home_side)
    out.loc[sub.index] = np.where(ok, r, None)
    return out


log("group B2 F3 Kalshi-vs-book line value evaluations")
for rule in RULES_B2:
    mk = "total" if rule.startswith("T_") else "spread"
    fam = rule.split("_")[0] + "_book_line_value"
    s3 = kalshi_value_side(test_f3, rule)
    eval_bet_table(bet_f3_main(test_f3, s3, mk), f"rule_{rule}_F3_ALL", "rule", fam, mk, "all", "F3",
                   "pooled", "F3 real Kalshi ask; |Kalshi line - book close| >= 0.5/1.0 value side; exact taker fee")

# ------------------------------------------------------------------ Group C price-bucket rules
log("group C price-bucket rule evaluations")
for mk in ["total", "spread"]:
    sideA = "over" if mk == "total" else "home"
    # hist F2 pooled side A
    d2 = test_f2[test_f2["market"] == mk]
    p2 = pd.to_numeric(d2["p_fair_a"], errors="coerce")
    for lo, hi in PBUCKETS:
        s = pd.Series(np.where((p2 >= lo) & (p2 < hi), sideA, None), index=d2.index, dtype=object)
        eval_bet_table(bet_hist(d2, s, mk, lo=0.0, hi=1.0), f"pricebucket_{mk}_histF2_{lo:.2f}_{hi:.2f}",
                       "rule", "price_bucket", mk, "all", "F2", "pooled",
                       "hist side A (over/home cover) when p_fair_a in bucket; book close; exact taker fee")
    # F3 main pooled side A/target
    d3 = test_f3[test_f3["market"] == mk]
    p3 = pd.to_numeric(d3["p_fair_target"], errors="coerce")
    for lo, hi in PBUCKETS:
        s = pd.Series(np.where((p3 >= lo) & (p3 < hi), sideA, None), index=d3.index, dtype=object)
        eval_bet_table(bet_f3_main(d3, s, mk, lo=0.0, hi=1.0), f"pricebucket_{mk}_F3main_{lo:.2f}_{hi:.2f}",
                       "rule", "price_bucket", mk, "all", "F3", "pooled",
                       "F3 main target side when p_fair_target in bucket; real Kalshi ask; exact taker fee")
    # F3 all-rungs YES and NO
    d4 = f3ar[f3ar["market"] == mk]
    for side in ["yes", "no"]:
        ask = pd.to_numeric(d4["yes_ask" if side == "yes" else "no_ask"], errors="coerce")
        for lo, hi in PBUCKETS:
            s = pd.Series(np.where((ask >= lo) & (ask < hi), side, None), index=d4.index, dtype=object)
            eval_bet_table(bet_f3_allrungs(d4, s, mk, lo=0.0, hi=1.0),
                           f"pricebucket_{mk}_F3allrungs_{side}_{lo:.2f}_{hi:.02f}" if False else
                           f"pricebucket_{mk}_F3allrungs_{side}_{lo:.2f}_{hi:.2f}",
                           "rule", "price_bucket", mk, "all", "F3", "allrungs",
                           f"F3 all rungs {side.upper()} side when ask in bucket; real Kalshi ask; exact taker fee")

# ------------------------------------------------------------------ Group D models
def fit_models(train, test, feats):
    Xtr = train[feats].apply(pd.to_numeric, errors="coerce")
    Xte = test[feats].apply(pd.to_numeric, errors="coerce")
    med = Xtr.median().fillna(0.0)
    Xtr = Xtr.fillna(med); Xte = Xte.fillna(med)
    ytr = pd.to_numeric(train["y_target"], errors="coerce").to_numpy(float)
    ok_tr = np.isfinite(ytr)
    Xtr = Xtr[ok_tr]; ytr = ytr[ok_tr]
    glm = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs"))
    glm.fit(Xtr, ytr)
    p_glm = glm.predict_proba(Xte)[:, 1]
    hgb = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_depth=4,
                                         min_samples_leaf=50, l2_regularization=1.0, random_state=42)
    hgb.fit(Xtr, ytr)
    p_hgb = hgb.predict_proba(Xte)[:, 1]
    return p_glm, p_hgb


def eval_model_scope(train, test, fold, scope, league_label, model_name, market, feats=FEATS):
    if len(train) < 100 or len(test) < 20:
        return None
    p_glm, p_hgb = fit_models(train, test, feats)
    p = p_glm if model_name == "glm" else p_hgb
    y = pd.to_numeric(test["y_target"], errors="coerce").to_numpy(float)
    pm = pd.to_numeric(test["p_fair_target"], errors="coerce").to_numpy(float)
    ok = np.isfinite(y) & np.isfinite(p) & np.isfinite(pm)
    y, p, pm = y[ok], p[ok], pm[ok]
    if len(y) < 20:
        return None
    clus = test["game_uid"].to_numpy()[ok] if "game_uid" in test.columns else test["game_id"].to_numpy()[ok]
    m = metrics(y, p, pm)
    diff = (pm - y) ** 2 - (p - y) ** 2
    dm, dlo, dhi, dp2, z = cluster_mean_test(diff, clus)
    dp = one_sided_p(dm, dp2)
    row = {"fold": fold, "scope": scope, "league": league_label, "market": market, "model": model_name,
           "n": m["n"], "n_clusters": int(pd.Series(clus).nunique()),
           "hit_rate": m["hit_rate"], "brier_model": m["brier_model"], "brier_market": m["brier_market"],
           "brier_skill_vs_market": m["brier_skill_vs_market"], "log_loss_model": m["log_loss_model"],
           "log_loss_market": m["log_loss_market"], "ece_model": m["ece_model"], "ece_market": m["ece_market"],
           "auc_model": m["auc_model"]}
    calib_rows.append(row)
    add_ledger(variant_id=f"model_{model_name}_{market}_{fold}_{scope}_{league_label}",
               variant_type="model", family=f"calibration_{model_name}", market=market, league=league_label,
               fold=fold, scope=scope, n=m["n"], n_clusters=row["n_clusters"],
               metric="brier_skill_vs_market", value=m["brier_skill_vs_market"],
               value_lo=dlo, value_hi=dhi, p_value=dp, p_type="one_sided_cluster_brier",
               roi_post_fee=np.nan, roi_pre_fee=np.nan, hit_rate=m["hit_rate"], fair_hit=np.nan,
               calib_gap=np.nan, price_mean=np.nan, fee_mean=np.nan,
               note="extended features: true cross-market + 2nd-prior + streak; market fair = book de-vig / Kalshi mid")
    return m


log("group D model evaluations")
for fold, tr, te, leagues in [("F1", train_f1, test_f1, ["NCAAB"]),
                              ("F2", train_f2, test_f2, ["ALL", "NCAAB", "NBA", "NFL", "NHL"]),
                              ("F3", train_f3, test_f3, ["ALL", "NCAAB", "NBA", "NFL", "NHL"])]:
    for mk in ["total", "spread"]:
        trm = tr[tr["market"] == mk]
        tem = te[te["market"] == mk]
        for lg in leagues:
            trl = trm if lg == "ALL" else trm[trm["league"] == lg]
            tel = tem if lg == "ALL" else tem[tem["sport"] == lg]
            for mdl in ["glm", "hgb"]:
                eval_model_scope(trl, tel, fold, "pooled" if lg == "ALL" else "by_league",
                                 "all" if lg == "ALL" else lg, mdl, mk)
log(f"models done; calib rows {len(calib_rows)}")

# feature residual tests (new features only)
log("group D feature residual tests")
RES_FEATS = ["home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
             "home_tot_streak", "away_tot_streak", "home_ats_streak", "away_ats_streak"]
for fold, tr, te in [("F2", train_f2, test_f2), ("F3", train_f3, test_f3)]:
    for mk in ["total", "spread"]:
        trm = tr[tr["market"] == mk]
        tem = te[te["market"] == mk].copy()
        if fold == "F3":
            tem["league"] = tem["sport"]
        if len(trm) < 100 or len(tem) < 20:
            continue
        base_feats = ["market_logit", "is_NBA", "is_NFL", "is_NHL"]
        Xtr = trm[base_feats].apply(pd.to_numeric, errors="coerce")
        Xte = tem[base_feats].apply(pd.to_numeric, errors="coerce")
        med = Xtr.median().fillna(0.0); Xtr = Xtr.fillna(med); Xte = Xte.fillna(med)
        ytr = pd.to_numeric(trm["y_target"], errors="coerce").to_numpy(float)
        ok_tr = np.isfinite(ytr)
        yte = pd.to_numeric(tem["y_target"], errors="coerce").to_numpy(float)
        ok_te = np.isfinite(yte)
        glm0 = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        glm0.fit(Xtr[ok_tr], ytr[ok_tr])
        p0 = np.clip(glm0.predict_proba(Xte[ok_te])[:, 1], 1e-6, 1 - 1e-6)
        yte2 = yte[ok_te]
        b0 = (p0 - yte2) ** 2
        clus = tem["game_uid"].to_numpy()[ok_te]
        for f in RES_FEATS:
            feats = base_feats + [f]
            Xtr2 = trm[feats].apply(pd.to_numeric, errors="coerce")
            Xte2 = tem[feats].apply(pd.to_numeric, errors="coerce")
            med2 = Xtr2.median().fillna(0.0)
            Xtr2 = Xtr2.fillna(med2); Xte2 = Xte2.fillna(med2)
            glm1 = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
            try:
                glm1.fit(Xtr2[ok_tr], ytr[ok_tr])
                p1 = np.clip(glm1.predict_proba(Xte2[ok_te])[:, 1], 1e-6, 1 - 1e-6)
            except Exception:
                continue
            diff = b0 - (p1 - yte2) ** 2
            dm, dlo, dhi, dp2, z = cluster_mean_test(diff, clus)
            dp = one_sided_p(dm, dp2)
            add_ledger(variant_id=f"feat_{f}_{mk}_{fold}", variant_type="feature",
                       family="glm_feature_residual", market=mk, league="all", fold=fold, scope="pooled",
                       n=int(len(yte2)), n_clusters=int(pd.Series(clus).nunique()),
                       metric="brier_skill_feature", value=float(dm), value_lo=dlo, value_hi=dhi,
                       p_value=dp, p_type="one_sided_cluster_brier_improvement",
                       roi_post_fee=np.nan, roi_pre_fee=np.nan, hit_rate=np.nan, fair_hit=np.nan,
                       calib_gap=np.nan, price_mean=np.nan, fee_mean=np.nan,
                       note=f"GLM base={base_feats} + {f} (new cross-market/streak feature)")
log("feature residuals done")

# ------------------------------------------------------------------ final F3 models + canonical OOS slices
log("final F3 model fit and canonical OOS slices")
final_models = {}
for mk in ["total", "spread"]:
    trm = train_f3[train_f3["market"] == mk]
    tem = test_f3[test_f3["market"] == mk].copy()
    p_glm, p_hgb = fit_models(trm, tem, FEATS)
    tem["pred_glm"] = p_glm
    tem["pred_hgb"] = p_hgb
    final_models[mk] = {"frame": tem}

canon_cols = ["ticker", "gid", "date", "split", "sport", "market", "line", "side", "outcome",
              "p_market", "p_model", "fair_mid", "edge_vs_mid", "fav_is_home"]
for mdl in ["glm", "hgb"]:
    rows = []
    for mk in ["total", "spread"]:
        tem = final_models[mk]["frame"].copy()
        p_model = pd.to_numeric(tem[f"pred_{mdl}"], errors="coerce")
        p_fair = pd.to_numeric(tem["p_fair_target"], errors="coerce")
        y_t = pd.to_numeric(tem["y_target"], errors="coerce")
        ok0 = p_model.notna() & p_fair.notna() & y_t.notna()
        tem = tem[ok0].copy(); p_model = p_model[ok0]; p_fair = p_fair[ok0]; y_t = y_t[ok0]
        choose_target = (p_model >= 0.5).to_numpy()
        if mk == "total":
            pick_yes = choose_target
            side = np.where(pick_yes, "over", "under")
            ask = np.where(pick_yes, pd.to_numeric(tem["yes_ask"], errors="coerce"), pd.to_numeric(tem["no_ask"], errors="coerce"))
            bid = np.where(pick_yes, pd.to_numeric(tem["yes_bid"], errors="coerce"), pd.to_numeric(tem["no_bid"], errors="coerce"))
            y = np.where(pick_yes, y_t.to_numpy(), 1.0 - y_t.to_numpy())
            pm = np.where(pick_yes, p_model.to_numpy(), 1.0 - p_model.to_numpy())
            pf = np.where(pick_yes, p_fair.to_numpy(), 1.0 - p_fair.to_numpy())
            fm = np.where(pick_yes, pd.to_numeric(tem["mid_yes"], errors="coerce").to_numpy(),
                          1.0 - pd.to_numeric(tem["mid_yes"], errors="coerce").to_numpy())
            eh = np.where(pick_yes, (p_model - p_fair).to_numpy(), (p_fair - p_model).to_numpy())
        else:
            fav_home = tem["ticker_is_home"].to_numpy(bool)
            target_pick_yes = fav_home
            pick_yes = np.where(choose_target, target_pick_yes, ~target_pick_yes)
            side = np.where(choose_target, "home", "away")
            ask = np.where(pick_yes, pd.to_numeric(tem["yes_ask"], errors="coerce"), pd.to_numeric(tem["no_ask"], errors="coerce"))
            bid = np.where(pick_yes, pd.to_numeric(tem["yes_bid"], errors="coerce"), pd.to_numeric(tem["no_bid"], errors="coerce"))
            y = np.where(choose_target, y_t.to_numpy(), 1.0 - y_t.to_numpy())
            pm = np.where(choose_target, p_model.to_numpy(), 1.0 - p_model.to_numpy())
            pf = np.where(choose_target, p_fair.to_numpy(), 1.0 - p_fair.to_numpy())
            fm = pf.copy()
            eh = np.where(choose_target, (p_model - p_fair).to_numpy(), (p_fair - p_model).to_numpy())
        keep = (np.isfinite(ask) & np.isfinite(bid) & np.isfinite(y) & np.isfinite(pm) & np.isfinite(pf) &
                (ask >= PRICE_LO) & (ask <= PRICE_HI) & ((ask - bid) <= MAX_SPREAD))
        if keep.sum() == 0:
            continue
        tmp = pd.DataFrame({
            "ticker": tem["ticker"].to_numpy()[keep],
            "gid": tem["game_uid"].to_numpy()[keep],
            "date": tem["slate_date"].to_numpy()[keep],
            "split": "f3_test",
            "sport": tem["sport"].to_numpy()[keep],
            "market": mk,
            "line": tem["line"].to_numpy()[keep],
            "side": side[keep],
            "outcome": y[keep],
            "p_market": ask[keep],
            "p_model": pm[keep],
            "fair_mid": fm[keep],
            "edge_vs_mid": eh[keep],
            "fav_is_home": np.where(mk == "spread", tem["ticker_is_home"].astype(float).to_numpy()[keep], np.nan),
        })
        rows.append(tmp)
    canon = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=canon_cols)
    canon.to_parquet(OUT / f"canonical_oos_model_selected_{mdl}.parquet", index=False)
    log(f"canonical {mdl} rows {len(canon)} by market {canon['market'].value_counts().to_dict() if len(canon) else {}}")
    # count canonical variants in ledger (using OOS realized ROI on chosen side, exact taker fee)
    if len(canon):
        ask = pd.to_numeric(canon["p_market"], errors="coerce").to_numpy()
        y = pd.to_numeric(canon["outcome"], errors="coerce").to_numpy()
        C = 1.0 / ask
        fee = kalshi_fee(C, ask)
        profit_pre = np.where(y == 1, C * (1.0 - ask), -C * ask)
        profit_post = profit_pre - fee
        capital = C * ask + fee
        bet = pd.DataFrame({"gid": canon["gid"].to_numpy(), "date": canon["date"].to_numpy(),
                            "league": canon["sport"].to_numpy(), "y": y, "p_fair": ask, "price_prob": ask,
                            "profit_pre": profit_pre, "profit_post": profit_post,
                            "capital": capital, "fee": fee, "profit_post_rate": profit_post / capital})
        eval_bet_table(bet, f"canonical_model_selected_{mdl}_F3", "canonical_oos",
                       f"canonical_{mdl}", "both", "all", "F3", "pooled",
                       "canonical F3 model-selected side (GLM/HGB on hist<=2026-11-30, zero refit); real Kalshi ask")
    else:
        add_empty(f"canonical_model_selected_{mdl}_F3", "canonical_oos", f"canonical_{mdl}", "both",
                  "all", "F3", "pooled", "canonical F3 model-selected side")

# ------------------------------------------------------------------ multiple testing correction
led = pd.DataFrame(ledger)
if len(led):
    led["q_bh_global"] = bh_q(led["p_value"].to_numpy(float))
    led["holm_p_global"] = holm_p(led["p_value"].to_numpy(float))
    sig = led[(led["q_bh_global"] < 0.05) & (pd.to_numeric(led["roi_post_fee"], errors="coerce") > 0)]
else:
    sig = pd.DataFrame()
led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
cal_df = pd.DataFrame(calib_rows)
if len(cal_df):
    cal_df.to_csv(OUT / "calibration_summary.csv", index=False)

# ------------------------------------------------------------------ leakage checks
leak = {
    "data_cutoff_et": CUTOFF_ET,
    "hist_date_range": [str(h["date_et"].min()), str(h["date_et"].max())],
    "f3_panel_date_range": [str(f3["slate_date"].min()), str(f3["slate_date"].max())],
    "f3_panel_n_dates": int(f3["slate_date"].nunique()),
    "f3_dates_from_et_conversion": "slate_date from game_start_utc converted to America/New_York; no UTC[:10] slicing",
    "f3_et_recheck_mismatch": et_mismatch,
    "f3_tickers_settled_share": float(f3t2["y_final"].notna().mean()),
    "f3_outcome_validation": {
        "ncaab_n": int(len(valid_nc)), "ncaab_agree": nc_agree,
        "pro_n": int(len(valid_pro)), "pro_agree": pro_agree,
        "pro_source": "results.jsonl y_yes (100% present); scores cross-checked",
        "ncaab_source": "cbb game scores via f3_ncaab_games_map; agreement vs results.jsonl logged",
    },
    "fold_checks": fold_checks,
    "prior_feature_logic": "strictly earlier ET date via searchsorted(side='left')-1; same-date and future games excluded",
    "prior_feature_violations_hist": int(hist_prior_violations),
    "prior_feature_violations_f3": int(f3_prior_violations),
    "hist_outcome_consistency": float((pd.to_numeric(h["y_a"], errors="coerce")[pd.to_numeric(h["y_a"], errors="coerce").notna() & pd.to_numeric(h["result_dist"], errors="coerce").notna()] == (pd.to_numeric(h["result_dist"], errors="coerce")[pd.to_numeric(h["y_a"], errors="coerce").notna() & pd.to_numeric(h["result_dist"], errors="coerce").notna()] > 0).astype(float)).mean()),
    "hist_rebuilt_prior_flag_agreement_matching_market": match_val,
    "no_synthetic_ask": {
        "hist": "real-vig consensus/book closing American odds (p_fair_a de-vig; book_odds_a/b real vig)",
        "f3": "real Kalshi yes/no bid/ask; mid used only as fair baseline",
        "translated_main_fair_used": False,
    },
    "no_maker_roi_claim": True,
    "hist_invalid_american_odds_rows_excluded": invalid_odds_hist,
    "no_sqlite_opened": True,
    "multiple_testing_correction": "global BH-FDR and Holm across all finite p-value ledger rows",
    "results_jsonl_settled_total": 33913,
    "global_f3_gate_reused_from_0033": {
        "source": "FBQ-FS-20261228-1901-0033 coverage_audit.json (Dec-2026 quote_time_log snapshot scan)",
        "n_snapshots": 595, "matched_pregame_leg_rows": 565078,
        "n_et_dates": 18, "date_min": "2026-12-03", "date_max": "2026-12-26",
        "gate_15dates_23klegs": True,
    },
}
with open(OUT / "leakage_checks.json", "w") as fh:
    json.dump(leak, fh, indent=2)

# ------------------------------------------------------------------ results summary
def recs(df, cols=None, limit=None):
    if df is None or len(df) == 0:
        return []
    d = df if cols is None else df[[c for c in cols if c in df.columns]]
    if limit:
        d = d.head(limit)
    return json.loads(d.to_json(orient="records", default_handler=str))


led_f3_rules = led[(led["variant_type"] == "rule") & (led["fold"] == "F3")] if len(led) else pd.DataFrame()
led_f3_best = led_f3_rules.sort_values("p_value").head(15) if len(led_f3_rules) else pd.DataFrame()
top_pos = led[pd.to_numeric(led["roi_post_fee"], errors="coerce") > 0].sort_values("p_value").head(15) if len(led) else pd.DataFrame()
min_pq = {}
if len(led):
    pv = pd.to_numeric(led["p_value"], errors="coerce")
    min_pq = {
        "n_tests": int(len(led)),
        "by_type": {str(k): int(v) for k, v in led["variant_type"].value_counts().items()},
        "n_sig_bh05_global": int((pd.to_numeric(led["q_bh_global"], errors="coerce") < 0.05).sum()),
        "n_sig_holm05_global": int((pd.to_numeric(led["holm_p_global"], errors="coerce") < 0.05).sum()),
        "n_sig_bh05_positive_roi": int(len(sig)),
        "n_rows_inference_suppressed_small_n": int(pd.to_numeric(led["p_value"], errors="coerce").isna().sum()),
        "min_p": float(pv.min()) if pv.notna().any() else None,
        "min_q_bh": float(pd.to_numeric(led["q_bh_global"], errors="coerce").min()),
    }

results = {
    "study_id": "FBQ-FS-20261229-1455-0086",
    "family": "other_research",
    "objective": "Cross-sport near-miss v2: streak/cross-market near-miss rules, line-move & Kalshi-vs-book value rules, price-bucket inverse-side rules, extended-feature GLM/HGB models (ALL sports)",
    "verdict": "NO EDGE" if len(sig) == 0 else "REVIEW_REQUIRED",
    "verdict_reason": "No positive post-fee ROI variant survives global BH-FDR 5%; near-miss/inverse-side conditional returns remain post-game lookahead diagnostics only.",
    "data_cutoff_et": CUTOFF_ET,
    "compute_offload": "Agent37 Tier 2 batch (AGENT37_INPUT_DIR/OUTPUT_DIR); local Python only formatting, frozen_evaluator, blind_recompute",
    "f3_panel_coverage": f3_coverage,
    "hist_summary": {
        "rows": int(len(hist)),
        "by_league_market": {f"{k[0]}|{k[1]}": int(v) for k, v in hist.groupby(["league", "market"]).size().items()},
        "date_range": [str(hist["date_et"].min()), str(hist["date_et"].max())],
        "near_miss_05_share_by_league_market": {f"{k[0]}|{k[1]}": round(float(v), 5) for k, v in h.groupby(["league", "market"])["near_miss_05"].mean().items()},
    },
    "near_miss_diagnostics": recs(diag),
    "near_miss_clustering": recs(pd.DataFrame(clust_rows)),
    "fold_sizes": {"F1_ncaab": {"train": int(len(train_f1)), "test": int(len(test_f1))},
                   "F2": {"train": int(len(train_f2)), "test": int(len(test_f2))},
                   "F3": {"train": int(len(train_f3)), "test": int(len(test_f3))}},
    "leakage_checks": leak,
    "calibration_best": recs(cal_df.sort_values("brier_skill_vs_market", ascending=False).head(15)) if len(cal_df) else [],
    "multiple_testing": min_pq,
    "top_f3_rules_by_p": recs(led_f3_best),
    "top_positive_roi_by_p": recs(top_pos),
    "artifacts": {
        "multiple_testing_ledger": "multiple_testing_ledger.csv",
        "calibration_summary": "calibration_summary.csv",
        "near_miss_diagnostics": "near_miss_diagnostics.csv",
        "near_miss_clustering": "near_miss_clustering.csv",
        "price_bucket_diagnostics": "price_bucket_diagnostics.csv",
        "leakage_checks": "leakage_checks.json",
        "canonical_oos_model_selected_glm": "canonical_oos_model_selected_glm.parquet",
        "canonical_oos_model_selected_hgb": "canonical_oos_model_selected_hgb.parquet",
    },
}
with open(OUT / "results.json", "w") as fh:
    json.dump(results, fh, indent=2, default=str)
log(f"compute done; ledger rows={len(led)} verdict={results['verdict']} "
    f"n_pos={int((pd.to_numeric(led['roi_post_fee'], errors='coerce') > 0).sum()) if len(led) else 0}")
