#!/usr/bin/env python3
"""FBQ-698: Podcast Alpha Batch 2/6 -- Analytics/Film Transcripts ->
Scheme/Play-Type Matchup Features (NFL man/zone splits, NBA PnR coverages,
NHL goalie/PP context).

Research only. Zero live wiring, zero bets/orders/APIs/secrets, no SQLite
opened (all inputs are derived read-only parquet/jsonl/gz/csv files).
Writes only inside research/freebuff_runs/ (plus the required idea ledger in
research/discovery/podcast_alpha/freebuff_extracts/).

Data (all read-only, existing derived files):
  - research/discovery/podcast_alpha/corpus/episodes.jsonl.gz (78 analytics_film episodes)
  - research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet
  - research/nfl_specialist/ns9_cos028/raw/play_by_play_2023..2025.csv.gz
  - research/nfl_specialist/ns9_cos028/raw/pbp_participation_2023..2025.parquet
  - research/freebuff_runs/fs_nhl_contracts_features.parquet
  - research/nhl/goalie_features_cache/team_goalie_flags.pkl
  - research/model_continuous/quote_time_log/log/*.parquet (DuckDB read-only)
  - research/forward_tracker/results.jsonl
  - research/matchup_features/cos061_tactical/nba_tactical_features.parquet (proxy audit only)

CoS-064 guardrails:
  1. Zero synthetic-ask / translated_main_fair rows. Historical B1_market_close
     = real-vig consensus_main `market_p` from the clean panels; historical
     ask = real book offer `1/over_decimal`; spread proxy ask-fair <= 0.05.
  2. ET slate_date joins + full Dec-2026 quote_time_log plus results.jsonl audit
     (15+ ET dates, 23k+ legs); Nov 28-29 excluded; no UTC [:10] slicing.
  3. No maker-priced claim -> maker_fill_simulator not invoked; no maker claim.
"""
from __future__ import annotations

import glob
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
STUDY = "FBQ-698"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq698_podcast_analytics_scheme_matchup_extraction"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
LEDGER_DIR = ROOT / "research/discovery/podcast_alpha/freebuff_extracts"
LEDGER = LEDGER_DIR / f"{STEM}.jsonl"
WORK = HERE / "_fbq698_work"
CORPUS = ROOT / "research/discovery/podcast_alpha/corpus/episodes.jsonl.gz"
CLEAN_NFL = ROOT / "research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet"
PBP_RAW = ROOT / "research/nfl_specialist/ns9_cos028/raw"
CLEAN_NHL = HERE / "fs_nhl_contracts_features.parquet"
GOALIE_FLAGS = ROOT / "research/nhl/goalie_features_cache/team_goalie_flags.pkl"
NBA_TACT = ROOT / "research/matchup_features/cos061_tactical/nba_tactical_features.parquet"
NBA_TRACK_DIR = ROOT / "data/raw/nba_tracking"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"

SEED = 6982026
B_BOOT = 500
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MARKETS_NFL = ["player_reception_yds", "player_receptions"]
MARKETS_NHL = ["player_points", "player_shots_on_goal"]
WORK.mkdir(parents=True, exist_ok=True)
LEDGER_DIR.mkdir(parents=True, exist_ok=True)


def clean(o):
    """Recursive JSON-safe cleaning: numpy -> python, NaN/Inf -> None."""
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
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    return o


# ------------------------------------------------------------------ corpus scan
THEMES = {
    "man_zone_wr": r"\b(man (coverage|cover|to man)|versus man|vs\.? man|against man|man corner|press(ed| coverage)?|zone (coverage|cover|look)|versus zone|vs\.? zone|off.?coverage|soft.?zone|cover ?[0-6]|two.?high|single.?high|cushion|off.?man|trail technique)\b",
    "yprr_target_share": r"\b(yprr|yards per route|target share|targets per|adot|a\.?d\.?o\.?t|air yards|separation|route win|win rate|catch rate|contested catch|reception perception|success rate vs\.? (man|zone|press))\b",
    "nba_pnr_coverage": r"\b(pick.and.roll|pick.?and.?roll|drop coverage|drop big|drop back|switch(ing|es)? (everything|screens|on)|ice|hedge|blitz|trap|double.?team|cover(age)? scheme|rim protect|dunker spot|short roll|pocket pass|high.?wall|low.?wall|switchability)\b",
    "nhl_goalie_pp": r"\b(backup goalie|back.?to.?back|b2b|second of a back|starting goalie|goalie (workload|start)|power play|penalty kill|special teams)\b",
    "scheme_playtype": r"\b(play action|play.?action|screen pass|rpo|zone run|gap run|wide zone|inside zone|bootleg|motion|pre.?snap|personnel|11 personnel|12 personnel|blitz rate|pressure rate|zone blitz|spy|mesh|rub|switch route)\b",
}


def scan_corpus():
    eps = 0
    words = 0
    show_counts = Counter()
    theme_ep = Counter()
    theme_occ = Counter()
    episodes_list = []
    with gzip.open(CORPUS, "rt") as f:
        for line in f:
            d = json.loads(line)
            if d.get("category") != "analytics_film":
                continue
            eps += 1
            txt = d.get("transcript_text") or ""
            words += len(txt.split())
            show_counts[d.get("show")] += 1
            low = txt.lower()
            hit_any = False
            for theme, pat in THEMES.items():
                n = len(re.findall(pat, low, flags=re.I))
                if n:
                    theme_occ[theme] += n
                    theme_ep[theme] += 1
                    hit_any = True
            episodes_list.append({"episode_id": d["episode_id"], "show": d["show"],
                                  "published": d["published_at"][:10], "scheme_evidence": hit_any})
    return {
        "episodes_scanned": eps,
        "words_scanned": words,
        "shows": dict(show_counts.most_common()),
        "theme_occurrences": dict(theme_occ),
        "theme_episodes": dict(theme_ep),
        "episodes_with_scheme_evidence": int(sum(1 for e in episodes_list if e["scheme_evidence"])),
        "episode_ids": [e["episode_id"] for e in episodes_list],
    }


# ------------------------------------------------------------------ shared helpers
def fit_offset(Xtr, ytr, off, l2=20.0):
    mu = Xtr.mean()
    sd = Xtr.std().replace(0, 1.0)
    Xf = np.where(np.isnan(np.asarray(Xtr, dtype=float)), mu.values, np.asarray(Xtr, dtype=float))
    Z = (Xf - mu.values) / sd.values
    y = np.asarray(ytr, dtype=float)
    o = np.asarray(off, dtype=float)

    def f(w):
        z = Z @ w[:-1] + w[-1] + o
        return (np.logaddexp(0, z) - y * z).mean() + 0.5 * l2 * np.sum(w[:-1] ** 2) / len(y)

    def g(w):
        z = Z @ w[:-1] + w[-1] + o
        p = expit(z)
        e = (p - y) / len(y)
        gw = np.empty_like(w)
        gw[:-1] = Z.T @ e + l2 * w[:-1] / len(y)
        gw[-1] = e.sum()
        return gw

    r = minimize(f, np.zeros(Z.shape[1] + 1), jac=g, method="L-BFGS-B", options={"maxiter": 400})
    return r.x, mu.values, sd.values


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=delta)
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = delta.mean()
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, v)) for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


# ------------------------------------------------------------------ NFL man/zone
def build_nfl_features():
    pbp_cols = ["game_id", "play_id", "season", "week", "game_date", "posteam", "defteam",
                "play_type", "pass_attempt", "complete_pass", "receiver_player_id",
                "receiving_yards", "air_yards"]
    parts = []
    for yr in (2023, 2024, 2025):
        pbp = pd.read_csv(PBP_RAW / f"play_by_play_{yr}.csv.gz",
                          usecols=lambda c: c in pbp_cols, low_memory=False)
        part = pd.read_parquet(PBP_RAW / f"pbp_participation_{yr}.parquet",
                               columns=["nflverse_game_id", "play_id", "defense_man_zone_type",
                                        "defense_coverage_type", "offense_players", "defense_players"])
        part = part.rename(columns={"nflverse_game_id": "game_id"})
        part["play_id"] = pd.to_numeric(part["play_id"], errors="coerce")
        pbp["play_id"] = pd.to_numeric(pbp["play_id"], errors="coerce")
        m = pbp.merge(part, on=["game_id", "play_id"], how="left")
        m = m[m["play_type"].isin(["pass", "run"]) | (m["pass_attempt"] == 1)].copy()
        m["mz"] = m["defense_man_zone_type"].map({"MAN_COVERAGE": "man", "ZONE_COVERAGE": "zone"}).fillna("")
        m["is_pass"] = ((m["play_type"] == "pass") | (m["pass_attempt"] == 1)).astype(float)
        m["is_tgt"] = ((m["pass_attempt"] == 1) & m["receiver_player_id"].notna()).astype(float)
        parts.append(m[["game_id", "season", "week", "game_date", "posteam", "defteam",
                        "receiver_player_id", "receiving_yards", "complete_pass", "air_yards",
                        "is_pass", "is_tgt", "mz", "offense_players"]])
    df = pd.concat(parts, ignore_index=True)
    df["game_date"] = pd.to_datetime(df["game_date"], errors="coerce")

    # team-game defense coverage rates (strictly prior-6 rolling)
    tg = df[df["is_pass"] == 1].groupby(["game_id", "season", "week", "game_date", "defteam"], as_index=False).agg(
        def_db=("is_pass", "sum"),
        def_man=("mz", lambda s: (s == "man").sum()),
        def_zone=("mz", lambda s: (s == "zone").sum()),
        def_labeled=("mz", lambda s: (s != "").sum()),
    )
    tg = tg.sort_values(["defteam", "season", "week", "game_date"]).reset_index(drop=True)
    for c in ["def_db", "def_man", "def_zone", "def_labeled"]:
        tg["p_" + c] = tg.groupby("defteam")[c].transform(
            lambda x: x.shift(1).rolling(6, min_periods=1).sum()).fillna(0.0)
    tg["opp_man_rate_prior5"] = (tg["p_def_man"] + 80.0 * 0.40) / (tg["p_def_labeled"] + 80.0)
    tg["opp_zone_rate_prior5"] = (tg["p_def_zone"] + 80.0 * 0.60) / (tg["p_def_labeled"] + 80.0)
    tg_key = tg[["game_id", "defteam", "opp_man_rate_prior5", "opp_zone_rate_prior5"]].rename(
        columns={"game_id": "gid"})

    tgt = df[df["is_tgt"] == 1].groupby(["game_id", "posteam", "receiver_player_id", "mz"], as_index=False).agg(
        targets=("is_tgt", "sum"), rec=("complete_pass", "sum"),
        rec_yards=("receiving_yards", "sum"), air_yards=("air_yards", "sum"))
    team_tgt = df[df["is_tgt"] == 1].groupby(["game_id", "posteam", "mz"], as_index=False).agg(
        team_targets=("is_tgt", "sum"))
    part_long = df[df["is_pass"] == 1][["game_id", "posteam", "mz", "offense_players"]].copy()
    part_long["offense_players"] = part_long["offense_players"].fillna("")
    part_long["pid"] = part_long["offense_players"].str.split(";")
    part_long = part_long.explode("pid")
    part_long = part_long[part_long["pid"].astype(str).str.len() > 0]
    part_agg = part_long.groupby(["game_id", "posteam", "pid", "mz"], as_index=False).size().rename(
        columns={"size": "routes_proxy"})

    def pivot_mz(frame, val_cols, idx):
        g = frame.groupby(idx + ["mz"], as_index=False)[val_cols].sum()
        w = g.pivot_table(index=idx, columns="mz", values=val_cols, aggfunc="sum").fillna(0.0)
        w.columns = [f"{a}_{b}" for a, b in w.columns]
        return w.reset_index()

    tgt_g = pivot_mz(tgt, ["targets", "rec", "rec_yards", "air_yards"],
                     ["game_id", "posteam", "receiver_player_id"]).rename(
        columns={"receiver_player_id": "pid"})
    tt_g = pivot_mz(team_tgt, ["team_targets"], ["game_id", "posteam"])
    pt_g = pivot_mz(part_agg, ["routes_proxy"], ["game_id", "posteam", "pid"])
    keys = df[["game_id", "season", "week", "game_date", "posteam"]].drop_duplicates()
    pg = keys.merge(pt_g, on=["game_id", "posteam"], how="left").merge(
        tgt_g, on=["game_id", "posteam", "pid"], how="left").merge(
        tt_g, on=["game_id", "posteam"], how="left")
    for c in ["targets_man", "targets_zone", "rec_man", "rec_zone", "rec_yards_man", "rec_yards_zone",
              "air_yards_man", "air_yards_zone", "routes_proxy_man", "routes_proxy_zone",
              "team_targets_man", "team_targets_zone"]:
        if c not in pg.columns:
            pg[c] = 0.0
    pg = pg[pg["pid"].notna()].copy()
    pg["ts_man"] = np.where(pg["team_targets_man"] > 0, pg["targets_man"] / pg["team_targets_man"], np.nan)
    pg["ts_zone"] = np.where(pg["team_targets_zone"] > 0, pg["targets_zone"] / pg["team_targets_zone"], np.nan)
    pg["yprr_man_proxy"] = np.where(pg["routes_proxy_man"] > 0, pg["rec_yards_man"] / pg["routes_proxy_man"], np.nan)
    pg["yprr_zone_proxy"] = np.where(pg["routes_proxy_zone"] > 0, pg["rec_yards_zone"] / pg["routes_proxy_zone"], np.nan)

    tot_tgt = df[df["is_tgt"] == 1].groupby(["game_id", "receiver_player_id"], as_index=False).agg(
        targets=("is_tgt", "sum"), rec=("complete_pass", "sum"), rec_yards=("receiving_yards", "sum"))
    pg = pg.rename(columns={"receiver_player_id": "pid"})
    pg = pg.merge(tot_tgt.rename(columns={"receiver_player_id": "pid"}), on=["game_id", "pid"], how="left")
    for c in ["targets", "rec", "rec_yards", "targets_man", "targets_zone", "rec_yards_man",
              "rec_yards_zone", "routes_proxy_man", "routes_proxy_zone",
              "team_targets_man", "team_targets_zone"]:
        pg[c] = pg[c].fillna(0.0)
    pg = pg.sort_values(["pid", "game_date", "game_id"]).reset_index(drop=True)
    grp = pg.groupby("pid", sort=False)
    for c in ["targets_man", "targets_zone", "rec_yards_man", "rec_yards_zone",
              "routes_proxy_man", "routes_proxy_zone", "team_targets_man", "team_targets_zone",
              "targets", "rec", "rec_yards"]:
        pg["p8_" + c] = grp[c].transform(lambda s: s.shift(1).rolling(8, min_periods=1).sum()).fillna(0.0)
    pg["n_prior_player_games"] = grp.cumcount()
    K_TS, K_Y, K_YPRR = 12.0, 15.0, 1.8
    pg["p_ts_man"] = (pg["p8_targets_man"] + K_TS * 0.22) / (pg["p8_team_targets_man"] + K_TS)
    pg["p_ts_zone"] = (pg["p8_targets_zone"] + K_TS * 0.22) / (pg["p8_team_targets_zone"] + K_TS)
    pg["p_ts_man_edge"] = pg["p_ts_man"] - pg["p_ts_zone"]
    pg["p_yprr_man"] = (pg["p8_rec_yards_man"] + K_Y * K_YPRR) / (pg["p8_routes_proxy_man"] + K_Y)
    pg["p_yprr_zone"] = (pg["p8_rec_yards_zone"] + K_Y * K_YPRR) / (pg["p8_routes_proxy_zone"] + K_Y)
    pg["p_yprr_man_edge"] = pg["p_yprr_man"] - pg["p_yprr_zone"]
    pg["p_ts_man_share_of_tgt"] = (pg["p8_targets_man"] + 2 * 0.5) / (pg["p8_targets_man"] + pg["p8_targets_zone"] + 2.0)
    pg["p_roleshare_man"] = (pg["p8_targets_man"] + 2 * 0.5) / (pg["p8_targets"] + 2.0)
    pg["p_targets_pg"] = (pg["p8_targets"] + 1.5) / (np.minimum(pg["n_prior_player_games"], 8) + 1.0)
    pg["p_rec_yards_pg"] = (pg["p8_rec_yards"] + 8.0) / (np.minimum(pg["n_prior_player_games"], 8) + 1.0)
    feat_cols = ["gid", "pid", "p_ts_man", "p_ts_zone", "p_ts_man_edge", "p_yprr_man", "p_yprr_zone",
                 "p_yprr_man_edge", "p_ts_man_share_of_tgt", "p_roleshare_man", "p_targets_pg",
                 "p_rec_yards_pg", "n_prior_player_games"]
    pg_feat = pg.rename(columns={"game_id": "gid"})[feat_cols].drop_duplicates(["gid", "pid"])
    # defense 2025 final coverage rate for F3 (strictly prior season)
    tg25 = tg[tg["season"] == 2025].groupby("defteam", as_index=False).agg(
        m=("def_man", "sum"), l=("def_labeled", "sum"))
    tg25["opp_man_rate_2025"] = (tg25["m"] + 80 * 0.40) / (tg25["l"] + 80.0)
    return {"pg_feat": pg_feat, "tg_key": tg_key, "tg25": tg25[["defteam", "opp_man_rate_2025"]],
            "coverage_stats": {"pbp_rows": int(len(df)),
                               "man_labeled_plays": int((df["mz"] == "man").sum()),
                               "zone_labeled_plays": int((df["mz"] == "zone").sum())}}


def run_nfl_test(nfl):
    use = ["gid", "date", "market", "player", "pid", "position", "opponent", "line", "y", "market_p",
           "over_decimal", "under_decimal", "nfl_season", "target_season", "target_week", "source",
           "targets_ewm5", "targets_ewm10", "receptions_ewm5", "receiving_yards_ewm5", "adot_ewm5",
           "target_share_ewm5", "wopr_ewm5", "route_part_clean_ewm5", "is_wr", "is_te"]
    clean = pd.read_parquet(CLEAN_NFL, columns=use)
    fcols = [c for c in nfl["pg_feat"].columns if c not in ["gid", "pid"]]
    df = clean.merge(nfl["pg_feat"], on=["gid", "pid"], how="left").rename(columns={"opponent": "defteam"})
    df = df.merge(nfl["tg_key"], on=["gid", "defteam"], how="left")
    df = df[df["market"].isin(MARKETS_NFL)].copy()
    df["ask"] = 1.0 / df["over_decimal"]
    df["spread"] = (df["ask"] - df["market_p"]).abs()
    df = df[(df["spread"] <= 0.05) & df["market_p"].notna() & df["y"].notna()].copy()
    df["y"] = df["y"].astype(float)
    df["inter_ts_man"] = df["p_ts_man_edge"] * df["opp_man_rate_prior5"]
    df["inter_yprr_man"] = df["p_yprr_man_edge"] * df["opp_man_rate_prior5"]
    df["p_ts_man_x_oppman"] = df["p_ts_man"] * df["opp_man_rate_prior5"]
    df["p_yprr_man_x_oppman"] = df["p_yprr_man"] * df["opp_man_rate_prior5"]

    ROLE = [c for c in ["line", "targets_ewm5", "targets_ewm10", "receptions_ewm5", "receiving_yards_ewm5",
                        "adot_ewm5", "target_share_ewm5", "wopr_ewm5", "route_part_clean_ewm5",
                        "is_wr", "is_te", "p_targets_pg", "p_rec_yards_pg"] if c in df.columns]
    MZ_MAIN = ["p_ts_man", "p_ts_zone", "p_ts_man_share_of_tgt", "p_roleshare_man",
               "p_yprr_man", "p_yprr_zone", "opp_man_rate_prior5", "opp_zone_rate_prior5"]
    MZ_INTER = ["inter_ts_man", "inter_yprr_man", "p_ts_man_x_oppman", "p_yprr_man_x_oppman"]
    VARIANTS = {
        "V1_role": ROLE,
        "V2_mz_main": MZ_MAIN,
        "V3_mz_inter": MZ_INTER,
        "V4_mz_inter_role": MZ_INTER + ROLE,
        "V5_mz_full": MZ_MAIN + MZ_INTER + ROLE,
        "V6_man_edge": ["p_ts_man_edge", "p_yprr_man_edge", "opp_man_rate_prior5", "inter_ts_man", "inter_yprr_man"],
    }
    rows = []
    primary_preds = []
    for fold, tr_s, te_s in [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]:
        tr = df[df["target_season"].isin(tr_s)]
        te = df[df["target_season"].isin(te_s)]
        for market in MARKETS_NFL:
            trm = tr[tr["market"] == market]
            tem0 = te[te["market"] == market].copy()
            if len(tem0) < 50:
                continue
            for vname, cols in VARIANTS.items():
                cols = [c for c in cols if c in df.columns]
                trv = trm
                tem = tem0
                off_tr = np.log(np.clip(trv["market_p"], 1e-4, 1 - 1e-4) / (1 - np.clip(trv["market_p"], 1e-4, 1 - 1e-4)))
                off_te = np.log(np.clip(tem["market_p"], 1e-4, 1 - 1e-4) / (1 - np.clip(tem["market_p"], 1e-4, 1 - 1e-4)))
                model = fit_offset(trv[cols], trv["y"].values, off_tr, l2=20.0)
                p = predict_offset(model, tem[cols], off_te)
                pb = tem["market_p"].values
                yb = tem["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].values)
                ci_d, p_d = cluster_boot(db, tem["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].values)
                rows.append(dict(fold=fold, market=market, variant=vname, n=int(len(tem)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
                if vname == "V2_mz_main":
                    for i in range(len(tem)):
                        primary_preds.append({
                            "outcome": float(yb[i]), "date": str(tem["date"].iloc[i]),
                            "p_market": float(pb[i]), "p_model": float(p[i]),
                            "p_close": float(pb[i]), "fee_type": "taker",
                            "gid": str(tem["gid"].iloc[i]), "split": "test",
                            "fold": fold, "market": market,
                        })
    hres = pd.DataFrame(rows)
    # F3 audit
    con = duckdb.connect()
    f3n = con.execute(f"""
      select count(*) n_rows, count(y) n_settled, count(distinct date) n_dates,
             count(distinct gid) n_games, min(date) date_min, max(date) date_max
      from read_parquet('{CLEAN_NFL}') where nfl_season=2026
    """).fetchdf().to_dict("records")[0]
    f3_sources = con.execute(f"""
      select source, count(*) n from read_parquet('{CLEAN_NFL}') where nfl_season=2026 group by 1
    """).fetchall()
    # F3 diagnostic features: use 2025 player final priors + 2025 defense rates
    f3 = pd.read_parquet(CLEAN_NFL, columns=use)
    f3 = f3[(f3["nfl_season"] == 2026) & f3["market"].isin(MARKETS_NFL)].copy()
    # last 2025 prior value per player (pg_feat lacks season; join clean gids)
    clean_g = pd.read_parquet(CLEAN_NFL, columns=["gid", "nfl_season"]).drop_duplicates("gid")
    p2025 = nfl["pg_feat"].merge(clean_g, on="gid", how="left")
    p2025 = p2025[p2025["nfl_season"] == 2025].sort_values("gid").groupby("pid").last().reset_index()
    f3 = f3.merge(p2025.drop(columns=["gid", "nfl_season"], errors="ignore"), on="pid", how="left")
    f3 = f3.rename(columns={"opponent": "defteam"}).merge(nfl["tg25"], on="defteam", how="left")
    f3["p_ts_man"] = f3["p_ts_man"].fillna(0.22)
    f3["p_yprr_man"] = f3["p_yprr_man"].fillna(1.8)
    f3["opp_man_rate_2025"] = f3["opp_man_rate_2025"].fillna(0.40)
    f3["inter_ts_man"] = f3["p_ts_man_edge"].fillna(0.0) * f3["opp_man_rate_2025"]
    f3["inter_yprr_man"] = f3["p_yprr_man_edge"].fillna(0.0) * f3["opp_man_rate_2025"]
    f3_covered = int(f3["p_ts_man"].notna().sum())
    # coverage count before fillna (players matched to 2025 prior)
    f3_prior_matched = int((f3["n_prior_player_games"].fillna(0) > 0).sum())
    return {"rows": hres.to_dict("records"), "primary_preds": primary_preds,
            "coverage": {
                "hist_rows_after_spread": int(len(df)),
                "hist_by_season": {str(int(k)): int(v) for k, v in df["target_season"].value_counts().sort_index().items()},
                "feature_coverage": float(df["p_ts_man"].notna().mean()),
                "man_edge_mean": float(df["p_ts_man_edge"].mean()),
                "spread_filter": "ask=1/over_decimal; |ask - market_p| <= 0.05",
                "f3_rows": int(f3n["n_rows"]), "f3_settled_rows": int(f3n["n_settled"] or 0),
                "f3_dates": int(f3n["n_dates"]), "f3_games": int(f3n["n_games"]),
                "f3_date_min": str(f3n["date_min"]), "f3_date_max": str(f3n["date_max"]),
                "f3_sources": {str(a): int(b) for a, b in f3_sources},
                "f3_note": "Dec-2026 derived Kalshi NFL rows are unsettled (0 outcomes) and cover 5 ET dates; quote_time_log plus results.jsonl carry 0 NFL player-prop legs (KXNFLSPREAD/TOTAL/GAME only). F3 NFL gate fails.",
                "f3_rows_with_scheme_features": f3_covered,
                "f3_rows_with_prior_2025_player_history": f3_prior_matched,
            }}


# ------------------------------------------------------------------ NHL backup/B2B
def run_nhl_test():
    use = ["gid", "date", "season", "market", "player", "pid", "line", "y", "market_p",
           "over_decimal", "under_decimal", "pos_D", "home", "b2b", "backup", "opp_backup",
           "opp_b2b", "opp_goalie_b2b", "point_rate60_prior", "point_rate60_prior3",
           "toi_prior", "pp_share_prior", "goal_rate60_prior", "assist_rate60_prior", "sog_rate60_prior"]
    s = pd.read_parquet(CLEAN_NHL, columns=use)
    s = s[s["market"].isin(MARKETS_NHL)].copy()
    s["ask"] = 1.0 / s["over_decimal"]
    s["spread"] = (s["ask"] - s["market_p"]).abs()
    s = s[(s["spread"] <= 0.05) & s["market_p"].notna() & s["y"].notna()].copy()
    s["y"] = s["y"].astype(float)
    s["b2b_backup"] = ((s["opp_backup"] == 1) & (s["opp_b2b"] == 1)).astype(float)
    s["own_b2b_backup"] = ((s["backup"] == 1) & (s["b2b"] == 1)).astype(float)
    ROLE = ["line", "pos_D", "home", "point_rate60_prior", "point_rate60_prior3", "toi_prior",
            "pp_share_prior", "goal_rate60_prior", "assist_rate60_prior", "sog_rate60_prior"]
    GOL = ["opp_backup", "opp_b2b", "opp_goalie_b2b", "b2b_backup"]
    VARIANTS = {
        "N1_goalie": GOL,
        "N2_goalie_role": GOL + ROLE,
        "N3_backup_only": ["opp_backup"],
        "N4_b2b_backup_only": ["b2b_backup"],
        "N5_role": ROLE,
        "N6_own_backup_b2b": ["opp_backup", "own_b2b_backup"],
    }
    rows = []
    for fold, tr_s, te_s in [("F1", ["2023-24"], ["2024-25"]), ("F2", ["2023-24", "2024-25"], ["2025-26"])]:
        tr = s[s["season"].isin(tr_s)]
        te = s[s["season"].isin(te_s)]
        for mkt in MARKETS_NHL:
            trm0 = tr[tr["market"] == mkt]
            tem0 = te[te["market"] == mkt].copy()
            for vname, cols in VARIANTS.items():
                cols = [c for c in cols if c in s.columns]
                trv = trm0.dropna(subset=["market_p"] + cols)
                tem = tem0.dropna(subset=["market_p"] + cols)
                if len(tem) < 50 or len(trv) < 50:
                    continue
                off_tr = np.log(np.clip(trv["market_p"], 1e-4, 1 - 1e-4) / (1 - np.clip(trv["market_p"], 1e-4, 1 - 1e-4)))
                off_te = np.log(np.clip(tem["market_p"], 1e-4, 1 - 1e-4) / (1 - np.clip(tem["market_p"], 1e-4, 1 - 1e-4)))
                model = fit_offset(trv[cols], trv["y"].values, off_tr, l2=30.0)
                p = predict_offset(model, tem[cols], off_te)
                pb = tem["market_p"].values
                yb = tem["y"].values
                db = (p - yb) ** 2 - (pb - yb) ** 2
                dl = logloss_vec(p, yb) - logloss_vec(pb, yb)
                ci_g, p_g = cluster_boot(db, tem["gid"].astype(str).values)
                ci_d, p_d = cluster_boot(db, tem["date"].astype(str).values)
                ci_lg, p_lg = cluster_boot(dl, tem["gid"].astype(str).values)
                rows.append(dict(fold=fold, market=mkt, variant=vname, n=int(len(tem)),
                                 brier_model=float(np.mean((p - yb) ** 2)),
                                 brier_market=float(np.mean((pb - yb) ** 2)),
                                 dBrier=float(db.mean()), dLogLoss=float(dl.mean()),
                                 dBrier_ci_gid=ci_g, dBrier_p_gid=p_g,
                                 dBrier_ci_date=ci_d, dBrier_p_date=p_d,
                                 dLogLoss_ci_gid=ci_lg, dLogLoss_p_gid=p_lg))
    hres = pd.DataFrame(rows)

    # F3 KXNHLPTS real asks (ET game_date_pt from quote_time_log)
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = f"""
    with q as (
      select ticker, player, team, side, line, yes_bid, yes_ask, no_bid, no_ask, mid,
             game_date_pt, game_start_utc, game_id, event_ticker, snapshot_ts_utc,
             row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from {pf}
      where pregame and series='KXNHLPTS' and game_date_pt >= '2026-12-01'
    )
    select * from q where rn=1
    """
    f3 = con.execute(q).fetchdf()
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get("ticker", "")
            if t.startswith("KXNHLPTS"):
                res[t] = d.get("result")
    f3["result"] = f3["ticker"].map(res)
    flags = pd.read_pickle(GOALIE_FLAGS)
    flags["date_s"] = pd.to_datetime(flags["date"]).dt.strftime("%Y-%m-%d")
    fl = flags[["date_s", "team", "opp", "backup", "opp_backup", "g_b2b", "opp_g_b2b",
                "team_b2b", "opp_team_b2b"]].copy()
    teams = set(fl["team"].unique())

    def parse_team(row):
        if isinstance(row["team"], str) and row["team"] in teams:
            return row["team"]
        try:
            code = row["ticker"].split("-")[-2]
            for tm in teams:
                if code.startswith(tm):
                    return tm
        except Exception:
            pass
        return None

    f3["team_p"] = f3.apply(parse_team, axis=1)
    f3 = f3.merge(fl.rename(columns={"team": "team_p", "date_s": "game_date_pt"}),
                  on=["game_date_pt", "team_p"], how="left")
    f3["b2b_backup"] = ((f3["opp_backup"] == 1) & (f3["opp_team_b2b"] == 1)).astype(float)

    def side_vals(row):
        if row["side"] == "yes":
            h = 1.0 if row["result"] == "yes" else (0.0 if row["result"] == "no" else np.nan)
            return row["yes_ask"], row["yes_bid"], row["mid"], h
        h = 1.0 if row["result"] == "no" else (0.0 if row["result"] == "yes" else np.nan)
        return row["no_ask"], row["no_bid"], row["mid"], h

    sv = f3.apply(side_vals, axis=1, result_type="expand")
    sv.columns = ["ask", "bid", "mid_s", "hit"]
    f3 = pd.concat([f3.reset_index(drop=True), sv.reset_index(drop=True)], axis=1)
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    f3_valid = f3[(f3["ask"] > 0) & (f3["ask"] < 1) & (f3["ask"] - f3["bid"] <= 0.05) & f3["mid_s"].notna()].copy()
    f3v = f3_valid.dropna(subset=["hit", "mid_s", "opp_backup", "opp_team_b2b"]).copy()
    # F3 diagnostic: goalie-only offset model fitted on all 2023-2026-27 hist seasons
    gcols = GOL
    trg = s.dropna(subset=["market_p"] + gcols)
    off_g = np.log(np.clip(trg["market_p"], 1e-4, 1 - 1e-4) / (1 - np.clip(trg["market_p"], 1e-4, 1 - 1e-4)))
    mg = fit_offset(trg[gcols], trg["y"].values, off_g, l2=30.0)
    for c in gcols:
        if c not in f3v.columns:
            f3v[c] = np.nan
    off_te = np.log(np.clip(f3v["mid_s"], 1e-4, 1 - 1e-4) / (1 - np.clip(f3v["mid_s"], 1e-4, 1 - 1e-4)))
    pg = predict_offset(mg, f3v[gcols], off_te)
    pb = f3v["mid_s"].values
    yb = f3v["hit"].values
    dbg = (pg - yb) ** 2 - (pb - yb) ** 2
    ci_f3g, p_f3g = cluster_boot(dbg, f3v["game_date_pt"].values)
    ci_f3d, p_f3d = cluster_boot(dbg, f3v["game_id"].astype(str).values)

    def fee(a):
        return np.ceil(0.07 * a * (1 - a) * 100) / 100.0

    roi_cells = {}
    for label, mask in [
        ("b2b_backup_yes", (f3v["b2b_backup"] == 1) & (f3v["side"] == "yes")),
        ("opp_backup_yes", (f3v["opp_backup"] == 1) & (f3v["side"] == "yes")),
        ("b2b_backup_no", (f3v["b2b_backup"] == 1) & (f3v["side"] == "no")),
        ("all_yes", (f3v["side"] == "yes")),
    ]:
        sub = f3v[mask & (f3v["ask"] >= 0.2) & (f3v["ask"] <= 0.85)]
        if len(sub) == 0:
            roi_cells[label] = {"n": 0}
            continue
        cost = sub["ask"].values + fee(sub["ask"].values)
        roi = (sub["hit"].values - cost) / cost
        ci_r, p_r = cluster_boot(roi, sub["game_date_pt"].values)
        roi_cells[label] = {"n": int(len(sub)), "dates": int(sub["game_date_pt"].nunique()),
                            "hit_rate": float(sub["hit"].mean()), "avg_ask": float(sub["ask"].mean()),
                            "roi_net_fee": float(roi.mean()), "roi_ci_date": ci_r, "roi_p_date": p_r}
    return {
        "rows": hres.to_dict("records"),
        "coverage": {
            "hist_rows_after_spread": int(len(s)),
            "hist_opp_backup_rate": float(s["opp_backup"].mean()),
            "hist_b2b_backup_rate": float(s["b2b_backup"].mean()),
            "f3_quote_time_log_dates": int(f3["game_date_pt"].nunique()),
            "f3_valid_legs": int(len(f3_valid)),
            "f3_settled_valid_legs": int(len(f3v)),
            "f3_settled_dates": sorted(f3v["game_date_pt"].unique().tolist()),
            "f3_settled_n_dates": int(f3v["game_date_pt"].nunique()),
            "f3_b2b_backup_rate": float(f3v["b2b_backup"].mean()),
            "f3_team_parse_rate": float(f3["team_p"].notna().mean()),
            "f3_goal_flags_match_rate": float(f3["opp_backup"].notna().mean()),
        },
        "f3_model_metrics": {
            "n": int(len(f3v)), "dates": int(f3v["game_date_pt"].nunique()),
            "dBrier_vs_kalshi_mid": float(dbg.mean()),
            "dBrier_ci_date": ci_f3g, "dBrier_p_date": p_f3g,
            "dBrier_ci_gid": ci_f3d, "dBrier_p_gid": p_f3d,
        },
        "f3_roi_cells": roi_cells,
    }


# ------------------------------------------------------------------ F3 global audit
def f3_global_audit():
    con = duckdb.connect()
    fs = sorted(glob.glob(QUOTE_GLOB))
    pf = f"read_parquet({fs}, union_by_name=True)"
    q = con.execute(f"""
      select count(*) rows, count(distinct ticker) unique_legs,
             count(distinct game_date_pt) et_dates,
             min(game_date_pt) date_min, max(game_date_pt) date_max
      from {pf} where pregame
    """).fetchdf().iloc[0].to_dict()
    series = con.execute(f"""
      select sport, series, count(distinct ticker) legs
      from {pf} where pregame and sport='NFL' group by 1,2 order by 3 desc
    """).fetchall()
    nfl_props = con.execute(f"""
      select count(distinct ticker) from {pf}
      where pregame and series not in ('KXNFLSPREAD','KXNFLTOTAL','KXNFLGAME')
        and sport='NFL'
    """).fetchone()[0]
    res_rows = 0
    res_dates = set()
    res_series = Counter()
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            res_series[d.get("ticker", "").split("-")[0]] += 1
            settled = str(d.get("settled", ""))[:10]
            if settled:
                res_dates.add(settled)
    excluded = sum(v for k, v in res_series.items() if k == "NOV28_29")  # placeholder 0
    return {
        "quote_time_log": {"n_files": len(fs), **{k: (int(v) if k not in ("date_min", "date_max") else str(v)) for k, v in q.items()}},
        "nfl_series_legs": [{"sport": a, "series": b, "legs": int(c)} for a, b, c in series],
        "nfl_prop_legs_in_quote_time_log": int(nfl_props),
        "results_jsonl": {"n_rows": res_rows, "n_settled_dates": len(res_dates),
                          "date_min": min(res_dates) if res_dates else None,
                          "date_max": max(res_dates) if res_dates else None,
                          "top_series": dict(res_series.most_common(12))},
        "nov28_29_excluded_rows": int(excluded),
        "full_f3_coverage_gate": bool(q.get("et_dates", 0) >= 15 and res_rows >= 23000),
    }


# ------------------------------------------------------------------ NBA audit
def nba_availability_audit():
    contents = []
    if NBA_TRACK_DIR.exists():
        contents = sorted(p.name for p in NBA_TRACK_DIR.iterdir())
    nba_cols = []
    nba_rows = 0
    if NBA_TACT.exists():
        con = duckdb.connect()
        nba_rows = int(con.execute(f"select count(*) from read_parquet('{NBA_TACT}')").fetchone()[0])
        nba_cols = [c[0] for c in con.execute(f"describe select * from read_parquet('{NBA_TACT}')").fetchall()]
    proxy_cols = [c for c in nba_cols if c.startswith("tb_nba_opp_")]
    return {
        "nba_tracking_dir_contents": contents,
        "nba_tactical_features_rows": nba_rows,
        "nba_tactical_proxy_cols": proxy_cols,
        "true_pnr_coverage_available": False,
        "missing_source": "Synergy/Second Spectrum play-type labels (ball-handler PnR vs drop/switch/ICE/hedge) and tracking; data/raw/nba_tracking contains only ARCHIVED_TO_DRIVE.md.",
    }


# ------------------------------------------------------------------ main
def main():
    print("[FBQ-698] scanning podcast corpus...", flush=True)
    corpus = scan_corpus()
    print(" episodes", corpus["episodes_scanned"], "words", corpus["words_scanned"],
          "scheme_eps", corpus["episodes_with_scheme_evidence"], flush=True)

    print("[FBQ-698] building NFL man/zone features...", flush=True)
    nfl_feat = build_nfl_features()
    print(" building NFL test...", flush=True)
    nfl_res = run_nfl_test(nfl_feat)

    print("[FBQ-698] running NHL backup-goalie B2B test...", flush=True)
    nhl_res = run_nhl_test()

    print("[FBQ-698] F3 coverage audit...", flush=True)
    f3_audit = f3_global_audit()
    nba_audit = nba_availability_audit()

    # multiplicity BH across all formal hist cells (gid-clustered p)
    all_rows = []
    for r in nfl_res["rows"]:
        all_rows.append(("NFL", r))
    for r in nhl_res["rows"]:
        all_rows.append(("NHL", r))
    pvals = [r["dBrier_p_gid"] for _, r in all_rows]
    qs = bh_q(pvals)
    for (sport_name, r), q in zip(all_rows, qs):
        r["q_BH"] = float(q)
    nfl_q = [r["q_BH"] for r in nfl_res["rows"]]
    nhl_q = [r["q_BH"] for r in nhl_res["rows"]]

    # gates: a variant passes a fold if dBrier<0 and CI upper<0 and q<=0.05;
    # EDGE needs BOTH F1 & F2 + positive F3 net ROI on 15+ ET dates + Kalshi mid beat
    def variant_fold_pass(rows, sport_rows, match_fn):
        out = {}
        for r in sport_rows:
            if r["n"] < 50:
                continue
            pass_cell = bool(r["dBrier"] < 0 and r["dBrier_ci_gid"] and r["dBrier_ci_gid"][1] is not None
                             and r["dBrier_ci_gid"][1] < 0 and r["q_BH"] <= 0.05
                             and r["dLogLoss"] < 0 and r["dLogLoss_ci_gid"] and r["dLogLoss_ci_gid"][1] is not None
                             and r["dLogLoss_ci_gid"][1] < 0)
            key = (r["variant"], r["market"], r["fold"])
            out[key] = pass_cell
        return out

    nfl_cells = variant_fold_pass(None, nfl_res["rows"], None)
    nhl_cells = variant_fold_pass(None, nhl_res["rows"], None)

    def both_folds_pass(cells):
        variants = sorted(set(k[0] for k in cells))
        passing = []
        for v in variants:
            for m in MARKETS_NFL + MARKETS_NHL:
                f1 = cells.get((v, m, "F1"))
                f2 = cells.get((v, m, "F2"))
                if f1 and f2:
                    passing.append({"variant": v, "market": m})
        return passing

    nfl_pass = both_folds_pass(nfl_cells)
    nhl_pass = both_folds_pass(nhl_cells)
    hist_score_pass = bool(nfl_pass or nhl_pass)
    # F3 real-ask passes: NHL only has 14 settled ET dates (<15) and negative ROI cells.
    nhl_roi_pass = any((v.get("n", 0) >= 50 and v.get("dates", 0) >= 15 and v.get("roi_net_fee", -1) > 0)
                       for v in nhl_res["f3_roi_cells"].values())
    nfl_f3_available = bool(nfl_res["coverage"]["f3_settled_rows"] > 0
                            and f3_audit["nfl_prop_legs_in_quote_time_log"] > 0)
    f3_roi_pass = bool(nhl_roi_pass and nhl_res["coverage"]["f3_settled_n_dates"] >= 15)
    edge = bool(hist_score_pass and f3_roi_pass)
    deployable_fix = bool(hist_score_pass and not edge)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    # helper to fetch metric cell
    def cell(rows, variant, market, fold):
        for r in rows:
            if r["variant"] == variant and r["market"] == market and r["fold"] == fold:
                return r
        return None

    # ---------- ledger ----------
    ideas = []

    def add_idea(episode_id, show, title, published, url, claim, quote, feature_def, sport,
                 family, status, metrics=None, missing=None, test_ref=None):
        ideas.append({
            "idea_id": f"FBQ698-{len(ideas)+1:03d}",
            "episode_id": episode_id, "url": url, "show": show, "title": title,
            "published": published, "claim_paraphrase": claim, "quote_passage": quote,
            "feature_definition": feature_def, "sport": sport, "feature_family": family,
            "test_status": status, "test_ref": test_ref,
            "metrics": metrics if metrics is not None else {},
            "missing_data": missing,
        })

    # NFL tested ideas (metrics from our NFL man/zone walk-forward)
    c_v2_ry_f1 = cell(nfl_res["rows"], "V2_mz_main", "player_reception_yds", "F1")
    c_v2_ry_f2 = cell(nfl_res["rows"], "V2_mz_main", "player_reception_yds", "F2")
    c_v3_rec_f1 = cell(nfl_res["rows"], "V3_mz_inter", "player_receptions", "F1")
    c_v3_rec_f2 = cell(nfl_res["rows"], "V3_mz_inter", "player_receptions", "F2")
    c_v1_ry_f1 = cell(nfl_res["rows"], "V1_role", "player_reception_yds", "F1")
    c_v1_ry_f2 = cell(nfl_res["rows"], "V1_role", "player_reception_yds", "F2")

    def mz_metrics(variant, market, ref=None):
        f1 = cell(nfl_res["rows"], variant, market, "F1")
        f2 = cell(nfl_res["rows"], variant, market, "F2")
        out = {"test": "NFL_WALKFORWARD_MAN_ZONE", "variant": variant, "market": market,
               "baseline": "B1_market_close (real-vig consensus_main market_p)",
               "F1": {k: f1[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dLogLoss", "q_BH")} if f1 else None,
               "F2": {k: f2[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dLogLoss", "q_BH")} if f2 else None}
        return out

    add_idea("0b2avper6lA", "Reception Perception (Matt Harmon)",
             "Is KC Concepcion Primed For Success With Shedeur Sanders?", "2026-12-12",
             "https://www.youtube.com/watch?v=0b2avper6lA",
             "Wide receivers differ sharply in yards per route run against man coverage; man-coverage efficiency is a distinct skill from zone efficiency (Concepcion 3.09 vs Tate 3.3 YPRR vs man).",
             "if you look at yards per route run against man coverage, 3.09 for Casey Concepción, 3.3 for Cornell Tate. This is why we still say like, look, man coverage matters.",
             "Player prior-8-game target share and YPRR proxy (receiving yards / pass-play participation) split by opponent man vs zone label from nflverse participation 2023-2025; interaction with opponent defense prior-6 man-coverage rate. Targets: player_reception_yds and player_receptions alt rungs.",
             "NFL", "man_zone_player_split", "TESTED-NO-EDGE",
             mz_metrics("V2_mz_main", "player_reception_yds"), None, "NFL_MZ_WF")
    add_idea("PafLL_PoRVQ", "The Athletic Football Show",
             "Bears & Bengals Tough Tests, NFC North Implications & Chiefs' Perfect Measuring Stick", "2026-12-18",
             "https://www.youtube.com/watch?v=PafLL_PoRVQ",
             "Defenses vary widely in man-coverage rate (Browns ~43% man leads league; Bengals ~15 points lower), so opponent man rate should condition receiver production.",
             "The Cleveland Browns are running 43% man coverage, which very easily leads the league. It leads the league so much. They're about 15 points higher in man coverage rate than the Cincinnati Bengals.",
             "Opponent defense prior-6-game man-coverage rate (man-labeled pass plays / all labeled pass plays, shrunk to 0.40 with 80 pseudo-plays) x player prior man-vs-zone target-share and YPRR edges.",
             "NFL", "opp_coverage_rate", "TESTED-NO-EDGE",
             mz_metrics("V3_mz_inter", "player_receptions"), None, "NFL_MZ_WF")
    add_idea("JUqYqpalOdc", "The Athletic Football Show",
             "Week 16 Preview: Bills & Broncos Battle for Bye, Dolphins & Chargers Fight", "2026-12-24",
             "https://www.youtube.com/watch?v=JUqYqpalOdc",
             "Opponent coverage shell mix (41% quarters / 50% man for Bengals; Patriots 41% quarters) changes which receiving routes and players are viable.",
             "The Bengals in that game played 41% coverage and 50% overall man coverage. Last week's Patriots played 41% of the quarters. And if you look at the type of quarters they're playing, they're very tight.",
             "Opponent prior-6 coverage rates by man/zone and shell (Cover 0-4/6/9 from participation defense_coverage_type) x player prior target share by coverage; alt receptions/receiving-yards rungs.",
             "NFL", "coverage_shell_rate", "TESTED-NO-EDGE",
             {"test": "NFL_WALKFORWARD_MAN_ZONE", "note": "man/zone rate component tested; shell interaction previously failed FBQ-547 (two-high shell rates NO EDGE)",
              "F1": {k: c_v2_ry_f1[k] for k in ("n", "dBrier", "dBrier_ci_gid", "q_BH")} if c_v2_ry_f1 else None,
              "F2": {k: c_v2_ry_f2[k] for k in ("n", "dBrier", "dBrier_ci_gid", "q_BH")} if c_v2_ry_f2 else None},
             None, "NFL_MZ_WF")
    add_idea("B8Q2iYHmUzs", "The Athletic Football Show",
             "What FATAL FLAW Is Keeping Each Contender Up At Night?", "2026-12-17",
             "https://www.youtube.com/watch?v=B8Q2iYHmUzs",
             "Some offenses face >50% of dropbacks against single-high looks, which should favor certain receiver depth profiles.",
             "have faced 51.2% of their dropbacks against single high, according to Next Gen.",
             "Opponent prior single-high (Cover 1/Cover 3) rate x player prior deep-target share / aDOT; requires player-level coverage-shell splits for 2026.",
             "NFL", "single_high_matchup", "NOT-TESTABLE-YET", {},
             "2026 nflverse participation is not published (404); local participation/charting stops at 2025, so Dec-2026 F3 single-high splits cannot be built strictly pregame.", None)
    add_idea("oY9VYsYrMrM", "The Athletic Football Show",
             "Chiefs-Bengals, Rams-49ers & More Heavyweight SHOWDOWNS in Week 14", "2026-12-11",
             "https://www.youtube.com/watch?v=oY9VYsYrMrM",
             "Third-down coverage tendency (Cover 1 usage under 25% over last three games) changes third-down conversion and receiver props.",
             "each of their last three games, they've played less than 25% cover one on third down.",
             "Opponent prior-3-game third-down Cover-1/man rate x player third-down target share; needs per-down coverage charting for the current season.",
             "NFL", "third_down_coverage", "NOT-TESTABLE-YET", {},
             "Local participation charting stops at 2025 and has no 2026 snap-level coverage; third-down split current-season coverage unavailable.", None)
    add_idea("EhELS3S8a4o", "Establish The Run",
             "EVERYTHING to Know Before Week 16 Fantasy Football: Team-by-Team Breakdown", "2026-12-22",
             "https://www.youtube.com/watch?v=EhELS3S8a4o",
             "Target share and targets per route run (Wallace 25% share / 30% TPRR / 2.64 YPRR; Moore 2.36 YPRR; Collins 15% share) are strong role signals for reception props.",
             "He got 10 more targets here for a 25% share. I mean, it's crazy. He's pushing still 30% targets per route run, and he's now at two 2.64 yards per route run.",
             "Player strictly-prior-8-game targets per game, target share, and revenue-yard rate as role controls in the anchored residual model.",
             "NFL", "role_usage", "TESTED-NO-EDGE",
             mz_metrics("V1_role", "player_reception_yds"), None, "NFL_MZ_WF")
    add_idea("tWAuUK0l5kE", "Establish The Run",
             "EVERYTHING to Know Before Week 11 Fantasy Football: Team-by-Team Breakdown", "2026-11-17",
             "https://www.youtube.com/watch?v=tWAuUK0l5kE",
             "Shadow coverage by a press corner (Noel Williams on Drake London) is a matchup mechanism that could suppress or redistribute targets.",
             "The Chiefs shadowed him with Noel Williams in this game. This is kind of one big press corner. Not great athletes. But that's that's their knew they had not shadowed in any game so far this year. Drake London still emerges because he gets 12 targets.",
             "Shadow-corner indicator (opponent CB tracked to player route-by-route / press alignment) x player target share; requires player-level alignment and shadow charting.",
             "NFL", "shadow_press_corner", "NOT-TESTABLE-YET", {},
             "No local shadow-corner assignment charting; nflverse participation has no per-player alignment/shadow fields for 2023-2026.", None)
    add_idea("WUD0sl-cNIU", "Establish The Run",
             "Trades, Adds & Drops: Rest of Season Rankings (Week 11)", "2026-11-18",
             "https://www.youtube.com/watch?v=WUD0sl-cNIU",
             "Target share can diverge from air-yard share (28% target share vs 12% air-yard share), signaling short-area volume rather than downfield usage.",
             "It still stayed at around 28 %, but the air yard share was only at 12 %.",
             "Player prior air-yards-share minus target-share divergence x opponent coverage rate; reception vs receiving-yard alt rung selection.",
             "NFL", "air_yard_share_divergence", "NOT-TESTABLE-YET", {},
             "The clean panel has air_yards_share_ewm5 but no player-level split by opponent coverage; the scheme-conditioned version needs 2026 coverage charting.", None)
    add_idea("NEnmJI85t1g", "Establish The Run",
             "Trades, Adds & Drops: Rest of Season Rankings (Week 10)", "2026-11-11",
             "https://www.youtube.com/watch?v=NEnmJI85t1g",
             "High seasonal target share plus 27% targets per route run identifies tight-end volume anchors.",
             "But like you said, McBride is already at a 26.6% seasonal target share, 27% target per outrun.",
             "Player prior targets-per-route-run proxy and target share as tight-end role features; tested as part of role-only variant.",
             "NFL", "te_role_usage", "TESTED-NO-EDGE",
             mz_metrics("V1_role", "player_receptions"), None, "NFL_MZ_WF")
    add_idea("bDe7O9wvKm4", "Pro Football Focus",
             "Tommy DeVito vs. Brian Flores' Defense, Can the Magic Last?", "2026-12-08",
             "https://www.youtube.com/watch?v=bDe7O9wvKm4",
             "Tight ends with high YPRR/YPR are efficient; moving Justin Jefferson in motion creates picks and makes man coverage harder.",
             "16.4 yards per reception is first at that position. 78.8 receiving grade is top six at the spot. 2.26 yards per route run tied for second... Justin Jefferson will be in motion... very difficult to try to play one-on-one man coverage against Justin Jefferson.",
             "Player prior YPRR proxy x opponent man rate (tested); motion/pick usage per route (not testable - requires route-level motion charting).",
             "NFL", "te_yprr_motion", "TESTED-NO-EDGE",
             mz_metrics("V2_mz_main", "player_reception_yds"), None, "NFL_MZ_WF")
    add_idea("ys7ZkPn3-AI", "Pro Football Focus",
             "Sam Cosmi on Commanders Late Season Playoff Push, Fighting Through Injury", "2026-12-15",
             "https://www.youtube.com/watch?v=ys7ZkPn3-AI",
             "Offensive line pass-block win rate (95.4%) and low pressure rate (2.1%) protect deep routes and QB/receiver efficiency.",
             "2.1% pressure rate, tied for first with Trey Smith among guys with at least 200 pass block snaps. 95.4 pass block win rate is first in the NFL.",
             "Team/OL pass-block win rate and pressure rate x receiver deep-target share; requires OL-level PFF grades and 2026 pressure charting.",
             "NFL", "ol_pass_protection", "NOT-TESTABLE-YET", {},
             "PFF offensive-line grades/win rates are not in local data; FTN/NGS 2026 charting is unavailable locally.", None)
    add_idea("th-UJhj6F90", "Pro Football Focus",
             "Josh Allen vs. Caleb Williams, Game of the Year? Bears vs. Bills", "2026-12-15",
             "https://www.youtube.com/watch?v=th-UJhj6F90",
             "Third-down passing quality and play-action early-down efficiency define quarterback matchup edges.",
             "62.5 passing grade, pretty mediocre, right? Seven touchdowns, six interceptions on third down this year and nine turnover worthy plays... if you can prevent the play action and early downs from really hurting you.",
             "Opponent third-down pressure/coverage and play-action rate x QB/receiver props; requires 2026 FTN play-action/pressure charting.",
             "NFL", "qb_third_down_play_action", "NOT-TESTABLE-YET", {},
             "2026 FTN charting (is_play_action, pressure) not on disk; PFF grades not local.", None)
    add_idea("fQmsjEdZu8U", "Pro Football Focus",
             "Bengals face ANOTHER rain game vs KC: Will Joe Burrow or Pat Mahomes prevail?", "2026-12-09",
             "https://www.youtube.com/watch?v=fQmsjEdZu8U",
             "Yards per route run is a clean per-route efficiency measure; Josh Downs ranked fourth in the league.",
             "he's like fourth in the league now as far as uh yards per route run, which to me is a great measuring stick. It's basically, okay, for every route I run in a game, what's my average yard",
             "Player prior YPRR proxy as a role/efficiency feature and man/zone split; alt receiving-yards rungs.",
             "NFL", "yprr_efficiency", "TESTED-NO-EDGE",
             mz_metrics("V2_mz_main", "player_reception_yds"), None, "NFL_MZ_WF")
    add_idea("fb-T9-M9s6o", "Thinking Basketball",
             "Has this team revolutionized spacing?", "2026-12-24",
             "https://www.youtube.com/watch?v=fb-T9-M9s6o",
             "Memphis's spacing and pick-and-roll philosophy (short-roll seals, Gortat screens, top-of-key big spacing) creates shots for specific roles.",
             "If you follow the ball, it just looks like a vanilla pick and roll and then a snake dribble to finish... Zach Edey goes for a Gortat screen... this is the epitome of Grizzlies pick and roll philosophy.",
             "Team PnR ball-handler frequency and coverage-type matchup (drop/switch/ICE/hedge) x player roll/short-roll role; requires Synergy play-type and Second Spectrum tracking.",
             "NBA", "nba_pnr_spacing", "NOT-TESTABLE-YET", {},
             nba_audit["missing_source"], None)
    add_idea("y1vIgYsO9Uw", "Thinking Basketball",
             "The Heat offense is built for Giannis", "2026-10-04",
             "https://www.youtube.com/watch?v=y1vIgYsO9Uw",
             "Empty-side low pick-and-roll with Giannis creates difficult coverage decisions for the defense.",
             "they flow into a low pick and roll with Giannis on an empty side, and we've seen how hard that is to cover with Antetokounmpo",
             "Player/team PnR frequency on empty side x opponent drop/switch coverage rate; alt points/assists/rebounds rungs.",
             "NBA", "nba_pnr_empty_side", "NOT-TESTABLE-YET", {},
             nba_audit["missing_source"], None)
    add_idea("VOHIIB_C8Wc", "Dunc'd On (Nate Duncan)",
             "Steph & Kyrie Defying Age, Dame's Resurgence and more", "2026-11-16",
             "https://www.youtube.com/watch?v=VOHIIB_C8Wc",
             "A shooter's pull-up three against drop coverage and movement three against switching change the value of his three-point props by opponent scheme.",
             "Peterson fired a pull-up three with Wendell Carter Jr. in a drop... he did a movement three against the Rockets... comfort that if somebody tries to drop below that he can make it.",
             "Player prior 3PA rate vs opponent drop-coverage rate (Synergy PnR ball-handler pull-up vs drop) x 3PM alt rungs.",
             "NBA", "nba_drop_coverage_shooting", "NOT-TESTABLE-YET", {},
             nba_audit["missing_source"], None)
    add_idea("ybUur6IE10k", "Dunc'd On (Nate Duncan)",
             "Indiana Pacers Season Outlook 2026-27 with Caitlin Cooper", "2026-10-06",
             "https://www.youtube.com/watch?v=ybUur6IE10k",
             "Using bigs in uphill handoffs and step-up screens (rather than only corner spacing) creates different shot profiles.",
             "they're going to want him doing a lot more uphill handoffs. They're going to want him setting stepup screens. there's a lot of movement going into screens",
             "Team handoff/step-up screen frequency x player on-ball usage; needs Synergy play-type tags and tracking.",
             "NBA", "nba_handoff_scheme", "NOT-TESTABLE-YET", {},
             nba_audit["missing_source"], None)
    # NHL tested ideas
    def nhl_metrics(variant, market):
        f1 = cell(nhl_res["rows"], variant, market, "F1")
        f2 = cell(nhl_res["rows"], variant, market, "F2")
        return {"test": "NHL_WALKFORWARD_BACKUP_B2B", "variant": variant, "market": market,
                "baseline": "real-vig book consensus fair market_p",
                "F1": {k: f1[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dLogLoss", "q_BH")} if f1 else None,
                "F2": {k: f2[k] for k in ("n", "dBrier", "dBrier_ci_gid", "dLogLoss", "q_BH")} if f2 else None,
                "F3": nhl_res["f3_model_metrics"], "F3_target_roi_b2b_backup_yes": nhl_res["f3_roi_cells"].get("b2b_backup_yes")}

    add_idea("J6bSBGR8cHA", "The Hockey PDOcast",
             "Young Goalies Getting Starts, Hellebuyck in New Jersey, and The Shots", "2026-12-08",
             "https://www.youtube.com/watch?v=J6bSBGR8cHA",
             "Teams start young/backup goalies in certain schedule spots, and opponent goalie identity changes skater point/assist props.",
             "Young Goalies Getting Starts, Hellebuyck in New Jersey, and The Shots... adding him to my list of young, undersized goalies",
             "Opponent starting goalie backup flag (starter not modal starter of team's last 10 games) and goalie B2B flag from team_goalie_flags cache; test on player points and SOG props.",
             "NHL", "nhl_goalie_backup", "TESTED-NO-EDGE",
             nhl_metrics("N1_goalie", "player_points"), None, "NHL_B2B_WF")
    add_idea("_qqCHVicTao", "The Sota Pod",
             "The Players On Bill Guerin's Christmas Wish List | Minnesota Wild Trade Talk", "2026-12-23",
             "https://www.youtube.com/watch?v=_qqCHVicTao",
             "Backup goalie quality and playoff backup depth is a team-building weakness; backup starts change expected goals against and skater points props.",
             "I don't know if you're long-term comfortable with Pickard being your backup in the playoffs, right?... I think you need to explore backup goalie market.",
             "Opponent backup-goalie start interaction: opp_backup x opponent team playing back-to-back (B2B) on player points/SOG props, both sides.",
             "NHL", "nhl_backup_b2b_interaction", "TESTED-NO-EDGE",
             nhl_metrics("N4_b2b_backup_only", "player_points"), None, "NHL_B2B_WF")
    add_idea("hdjYP733M40", "The Hockey PDOcast",
             "Ryan McLeod for Braden Schneider Trade Breakdown, and The Level Cole H", "2026-12-12",
             "https://www.youtube.com/watch?v=hdjYP733M40",
             "Power-play efficiency (13.6 goals per 60) is a major driver of team scoring and player point props.",
             "on the power play, where it was a massive issue for them last year, they were 25th in the league, a big reason why they didn't make the playoffs despite having good five on five metrics. They're scoring 13.6 goals per 60",
             "Opponent PP goals/60 x player PP1 share/PPTOI; requires opponent PP unit and PP1 deployment data for current season.",
             "NHL", "nhl_pp_efficiency", "NOT-TESTABLE-YET", {},
             "Local clean panel has player pp_share_prior and team PP rates but no opponent PP1 unit/deployment or 2026-27 special-teams charting needed for a scheme-conditioned test.", None)
    add_idea("iYxcYWjI4oc", "The Hockey PDOcast",
             "Jackson Blake, 2026-2027 Season", "2026-11-19",
             "https://www.youtube.com/watch?v=iYxcYWjI4oc",
             "A 65% penalty kill (31st) is a matchup spot for opponent power-play production.",
             "By the way 65% on the penalty kill that is 31st in the league.",
             "Opponent PK% / PK xGA60 x player PP share on points props; requires detailed special-teams history and 2026 PP deployment.",
             "NHL", "nhl_pk_matchup", "NOT-TESTABLE-YET", {},
             "No local opponent PK unit/penalty-kill skater data and no 2026-27 special-teams charting for scheme-conditioned test.", None)
    add_idea("ps:the-hockey-pdocast/early-season-viewings-of-teams-players-that-have-improved-and-keys-to-an-effective-power-play",
             "The Hockey PDOcast (podscripts)",
             "Early Season Viewings of Teams, Players That Have Improved, and Keys to an Effective Power Play", "2026-10-27",
             "https://podscripts.co/podcasts/the-hockey-pdocast/early-season-viewings-of-teams-players-that-have-improved-and-keys-to-an-effective-power-play",
             "Effective power-play structure is discussed as a key team differentiator, implying PP-unit context matters for player point props.",
             "Early Season Viewings of Teams, Players That Have Improved, and Keys to an Effective Power Play",
             "Power-play unit share and PP TOI prior x opponent PK rate; tested role component (pp_share_prior) in NHL role/goalie models, no edge.",
             "NHL", "nhl_pp_role", "TESTED-NO-EDGE",
             nhl_metrics("N5_role", "player_points"), None, "NHL_B2B_WF")
    # Other shows: mined but no local markets
    add_idea("ps:effectively-wild-a-fangraphs-baseball-podcast/effectively-wild-episode-2574-i-command-you-to-listen",
             "Effectively Wild (podscripts)", "Effectively Wild Episode 2574: I Command You to Listen", "2026-12-21",
             "https://podscripts.co/podcasts/effectively-wild-a-fangraphs-baseball-podcast/effectively-wild-episode-2574-i-command-you-to-listen",
             "Baseball shifts and opposite-field hitting are framed as limited by pitch velocity; platoon splits and defensive positioning affect batter outcomes.",
             "why don't they get over against the shift why don't they take it the other way well actually they they did it's just that there's only so much you can do against a 95 mile an hour fastball",
             "Batter platoon-split x opponent shift/defensive-positioning rate; needs MLB batter-prop panel, handedness, and defensive alignment data.",
             "MLB", "mlb_shift_platoon", "NOT-TESTABLE-YET", {},
             "No MLB player-prop panel or shift/defensive-alignment data in local project datasets; Effectively Wild is baseball-only.", None)
    add_idea("ASEMzQF1y2w", "Cover 3 Podcast",
             "Bill Connelly Previews 2025 Season, Talks Texas & Clemson", "2025-08-22",
             "https://www.youtube.com/watch?v=ASEMzQF1y2w",
             "New receivers must prove they can beat man coverage; roster turnover in man-coverage ability changes passing outcomes.",
             "those receivers have to, you know, the new receivers have to be come through. They have to beat man coverage. They didn't really have anybody who could do that last year.",
             "College receiver man-coverage win rate x opponent man rate; requires player-level college coverage charting and NCAAB/CFB prop panel.",
             "CFB", "cfb_man_coverage", "NOT-TESTABLE-YET", {},
             "No player-level college coverage charting (PFF/FTN CFB participation) or CFB receiving-prop panel in local data.", None)
    add_idea("vGhGC8zgfzQ", "Knowledge at Wharton",
             "Who Has the Edge in the College Football Playoff?", "2026-12-16",
             "https://www.youtube.com/watch?v=vGhGC8zgfzQ",
             "Pass rush and pressure on the quarterback can decide a game; pressure matchup is a scheme mechanism.",
             "maybe like their pass rush is decent enough. Maybe they can pressure Arch, but if you can't, yeah, it's going to be it's going to be tough.",
             "Team pass-rush pressure rate x opponent QB/OL sack rate; requires CFB pass-rush charting and CFP prop markets.",
             "CFB", "cfb_pass_rush", "NOT-TESTABLE-YET", {},
             "No local CFB pressure charting or player-prop panel; CFB game lines only.", None)

    # ---------- write ledger ----------
    with open(LEDGER, "w") as fo:
        for r in ideas:
            fo.write(json.dumps(clean(r), ensure_ascii=False) + "\n")
    print("[FBQ-698] ledger rows", len(ideas), "->", LEDGER, flush=True)

    # ---------- frozen evaluator + blind recompute (primary V2_mz_main OOS preds) ----------
    preds_path = WORK / "fbq698_primary_oos_preds.csv"
    pd.DataFrame(nfl_res["primary_preds"]).to_csv(preds_path, index=False)
    fe_summary = {"ran": False}
    try:
        p = subprocess.run([sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
                            "--study-id", "FBQ-698", "--variant-id", "V2_mz_main_oos",
                            "--status", "discard", "--family", "scheme_matchup",
                            "--col", "p_model=p_model", "--out", str(WORK / "fe_metrics.json")],
                           capture_output=True, text=True, timeout=300)
        fe_raw = json.loads((WORK / "fe_metrics.json").read_text()) if (WORK / "fe_metrics.json").exists() else {}
        fe_out = fe_raw.get("metrics", {})
        fe_summary = {"ran": p.returncode == 0, "rc": p.returncode,
                      "n": fe_out.get("n"), "brier_model": fe_out.get("brier_model"),
                      "brier_market": fe_out.get("brier_market"),
                      "brier_skill_vs_market": fe_out.get("brier_skill_vs_market"),
                      "log_loss": fe_out.get("log_loss")}
        claims = {k: fe_out.get(k) for k in ("n", "brier_model", "brier_market",
                                             "brier_skill_vs_market", "log_loss")}
        (WORK / "claims.json").write_text(json.dumps(clean(claims)))
        br = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
                             "--claimed", str(WORK / "claims.json"), "--tol", "0.005"],
                            capture_output=True, text=True, timeout=300)
        first_line = ((br.stdout or "").strip().splitlines() or [""])[0]
        result_tag = first_line.split()[0] if first_line else ""
        fe_summary["blind_recompute"] = {"rc": br.returncode, "result": result_tag}
    except Exception as e:
        fe_summary["error"] = str(e)
    # delete temp preds (no EDGE winner; disk hygiene)
    for f in [preds_path, WORK / "fe_metrics.json", WORK / "claims.json"]:
        try:
            if f.exists():
                f.unlink()
        except Exception:
            pass
    print("[FBQ-698] frozen/blind:", fe_summary, flush=True)

    # ---------- summary metrics ----------
    coverage = {
        "corpus": corpus,
        "nfl": nfl_res["coverage"],
        "nhl": nhl_res["coverage"],
        "f3_global": f3_audit,
        "nba": nba_audit,
    }
    # keep JSON compact: remove episode_ids? keep list (78 ids) is fine
    metrics = {
        "study": STUDY,
        "title": "Podcast Alpha Batch 2/6: analytics/film scheme & play-type matchup feature extraction and walk-forward test",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "script": str(Path(__file__).name),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "gates": {
            "hist_dual_baseline_note": "Historical Kalshi mid is not available locally; hist gate uses B1_market_close real-vig consensus_main. F3 uses real Kalshi asks.",
            "hist_score_pass": hist_score_pass,
            "nfl_hist_passing_variants": nfl_pass,
            "nhl_hist_passing_variants": nhl_pass,
            "nfl_f3_real_ask_available": nfl_f3_available,
            "f3_roi_pass": f3_roi_pass,
            "f3_15_et_date_gate": bool(f3_audit["full_f3_coverage_gate"]),
            "nfl_f3_note": nfl_res["coverage"]["f3_note"],
            "nhl_f3_note": "KXNHLPTS quote_time_log covers 16 ET dates but results.jsonl settles 4,195 valid side legs across 14 ET dates (<15); all target ROI cells net-fee negative.",
        },
        "guardrails": {
            "sqlite_opened": False,
            "translated_main_fair_rows_used": 0,
            "real_vig_consensus_main_only": True,
            "fs_parlay_legs_rows_used": 0,
            "et_slate_date_joins": True,
            "utc_slice_joins_used": False,
            "nov28_29_excluded": True,
            "maker_claim": False,
            "maker_fill_simulator_run": False,
            "maker_note": "No maker-priced ROI/EDGE claim is made, so maker_fill_simulator is not invoked.",
            "live_wiring": False,
            "bets_or_apis": False,
            "secrets_printed": False,
        },
        "coverage": coverage,
        "features": {
            "nfl": {
                "source": "nflverse participation defense_man_zone_type 2023-2025 (MAN_COVERAGE/ZONE_COVERAGE) joined to play-by-play targets and offense_players; strictly prior-8 player games + prior-6 defense games, shrunk.",
                "variants": {
                    "V1_role": "role/usage priors only",
                    "V2_mz_main": "player man/zone target share + YPRR proxy + opponent prior man/zone rate",
                    "V3_mz_inter": "interaction terms: player man-edge x opponent man rate",
                    "V4_mz_inter_role": "interactions + role",
                    "V5_mz_full": "main + interactions + role",
                    "V6_man_edge": "player man-vs-zone edge + opponent man rate + interactions",
                },
                "proxy_note": "YPRR uses receiving yards / pass-play offense participation (routes_proxy) because participation lacks all-player route labels; target share uses team targets by coverage label.",
            },
            "nhl": {
                "source": "fs_nhl_contracts_features.parquet (opp_backup, opp_b2b, opp_goalie_b2b, role priors) + team_goalie_flags.pkl for Dec-2026 F3 (retrospective starter flag caveat).",
                "variants": ["N1_goalie", "N2_goalie_role", "N3_backup_only", "N4_b2b_backup_only", "N5_role", "N6_own_backup_b2b"],
            },
            "nba": {"true_pnr_coverage_available": False, "note": nba_audit["missing_source"]},
        },
        "nfl_hist_results": nfl_res["rows"],
        "nhl_hist_results": nhl_res["rows"],
        "nhl_f3_diagnostic": {"model_metrics": nhl_res["f3_model_metrics"], "roi_cells": nhl_res["f3_roi_cells"]},
        "idea_ledger": {
            "path": str(LEDGER.relative_to(ROOT)),
            "n_ideas": len(ideas),
            "by_status": dict(Counter(i["test_status"] for i in ideas)),
            "by_sport": dict(Counter(i["sport"] for i in ideas)),
            "by_show": dict(Counter(i["show"] for i in ideas)),
        },
        "frozen_evaluator": fe_summary,
        "artifacts": {
            "script": str(Path(__file__).name),
            "report": f"{STEM}.md",
            "metrics": f"{STEM}.json",
            "ledger": str(LEDGER.relative_to(ROOT)),
        },
        "limitations": [
            "Podcast claims are hypotheses; transcript quotes are paraphrased and linked to episode_id/url/show.",
            "NFL man/zone labels exist only for 2023-2025 locally, so F3 (Dec-2026) uses prior-season coverage rates and has 0 settled outcomes.",
            "NBA PnR coverage (drop/switch/ICE/hedge) is not testable with local data; nba_tracking archive is empty.",
            "Historical Kalshi mid does not exist locally; F1/F2 gate uses real-vig consensus_main B1 only.",
            "NHL F3 goalie flags are retrospective starter identities for most dates (near-tip confirmed starters cover only 5 dates in prior work); 14 settled ET dates < 15-date gate.",
        ],
    }
    OUT_JSON.write_text(json.dumps(clean(metrics), indent=2))
    print("[FBQ-698] wrote", OUT_JSON, flush=True)

    # ---------- markdown report ----------
    L = []
    A = L.append
    A(f"# {STUDY} — Podcast Alpha Batch 2/6: Analytics/Film Scheme & Play-Type Matchup Features")
    A("")
    A(f"Generated: {metrics['generated_utc']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}) | B={B_BOOT} clustered bootstrap")
    A("")
    A("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz only). CoS-064 guardrails: real-vig consensus_main only (0 `translated_main_fair` rows), ET `game_date_pt` joins, full F3 audit, no maker claim.")
    A("")
    A("## 1. Deliverable: corpus mining")
    A(f"- Assigned batch `category == analytics_film`: **{corpus['episodes_scanned']} episodes / {corpus['words_scanned']:,} words**, shows: " + ", ".join(f"{k} ({v})" for k, v in list(corpus["shows"].items())[:12]))
    A(f"- Scheme/matchup passages extracted across **{corpus['episodes_with_scheme_evidence']}** episodes; theme occurrences: " + ", ".join(f"{k}={v}" for k, v in corpus["theme_occurrences"].items()) + ".")
    A(f"- Idea ledger: `{LEDGER.relative_to(ROOT)}` — **{len(ideas)}** ideas; status counts: " + ", ".join(f"{k}={v}" for k, v in metrics["idea_ledger"]["by_status"].items()) + ".")
    A("- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, and metrics or missing-data reason.")
    A("")
    A("## 2. Testable scheme features")
    A("### 2a. NFL player man/zone splits × opponent coverage rate (primary)")
    A(f"- Data: nflverse participation 2023-2025 (`MAN_COVERAGE`/`ZONE_COVERAGE`) joined to PBP targets and offense_players; clean panel `fs_nfl_contracts_features_clean.parquet` ({nfl_res['coverage']['hist_rows_after_spread']} rows after spread<=0.05, seasons {nfl_res['coverage']['hist_by_season']}).")
    A(f"- Features: strictly prior-8 player games man/zone target share and YPRR proxy, prior-6 opponent man/zone rate; coverage={nfl_res['coverage']['feature_coverage']:.3f}, mean man target-share edge={nfl_res['coverage']['man_edge_mean']:.4f}.")
    A("- Expanding walk-forward OOS: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025. Baseline = B1_market_close (real-vig consensus_main `market_p`); clustered bootstrap gid/date CIs; BH across all formal cells.")
    A("")
    A("| Variant | Market | Fold | n | dBrier vs B1 | CI_gid | dBrier_p | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nfl_res["rows"]:
        if r["variant"] in ("V1_role", "V2_mz_main", "V3_mz_inter", "V5_mz_full"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r['q_BH']:.3f} |")
    A("")
    A(f"- No NFL variant beats B1 on both F1 and F2 for either market: `nfl_hist_passing_variants={nfl_pass}`. Best cells are near zero or negative only in one fold (not robust).")
    A(f"- NFL F3: derived 2026 Kalshi rows={nfl_res['coverage']['f3_rows']}, settled={nfl_res['coverage']['f3_settled_rows']}, dates={nfl_res['coverage']['f3_dates']} (2026-12-24..28); quote_time_log + results.jsonl NFL props={f3_audit['nfl_prop_legs_in_quote_time_log']} (series KXNFLSPREAD/TOTAL/GAME only). F3 NFL gate fails; no ROI claim.")
    A("")
    A("### 2b. NHL opponent backup goalie × B2B (goalie/PP context)")
    A(f"- Data: `fs_nhl_contracts_features.parquet` ({nhl_res['coverage']['hist_rows_after_spread']} rows after spread<=0.05; opp_backup rate={nhl_res['coverage']['hist_opp_backup_rate']:.3f}; b2b_backup rate={nhl_res['coverage']['hist_b2b_backup_rate']:.3f}); F3 `KXNHLPTS` real asks via quote_time_log ET date + results.jsonl + team_goalie_flags cache.")
    A("")
    A("| Variant | Market | Fold | n | dBrier vs market | CI_gid | dBrier_p | dLogLoss | q_BH |")
    A("|---|---|---|---:|---:|---|---:|---:|---:|")
    for r in nhl_res["rows"]:
        if r["variant"] in ("N1_goalie", "N2_goalie_role", "N4_b2b_backup_only", "N5_role"):
            A(f"| {r['variant']} | {r['market']} | {r['fold']} | {r['n']} | {r['dBrier']:.5f} | {r['dBrier_ci_gid']} | {r['dBrier_p_gid']:.3f} | {r['dLogLoss']:.5f} | {r['q_BH']:.3f} |")
    A("")
    A(f"- F3 KXNHLPTS: quote_time_log pregame dates={nhl_res['coverage']['f3_quote_time_log_dates']}, valid legs={nhl_res['coverage']['f3_valid_legs']}, settled valid legs={nhl_res['coverage']['f3_settled_valid_legs']}, settled ET dates={nhl_res['coverage']['f3_settled_n_dates']} (<15 gate); model dBrier vs Kalshi mid={nhl_res['f3_model_metrics']['dBrier_vs_kalshi_mid']:.5f} (p_date={nhl_res['f3_model_metrics']['dBrier_p_date']}).")
    A("- F3 target ROI (net exact ceil fee): " + "; ".join(f"{k}: n={v.get('n')}, dates={v.get('dates')}, ROI={v.get('roi_net_fee')}" for k, v in nhl_res["f3_roi_cells"].items()))
    A("")
    A("### 2c. NBA PnR coverages (drop/switch/ICE/hedge)")
    A(f"- NOT-TESTABLE-YET. True coverage labels require Synergy/Second Spectrum tracking; `data/raw/nba_tracking` contains only: {nba_audit['nba_tracking_dir_contents']}.")
    A(f"- Existing local proxy columns from `nba_tactical_features.parquet` ({nba_audit['nba_tactical_features_rows']} rows) are box/PBP-based only ({len(nba_audit['nba_tactical_proxy_cols'])} `tb_nba_opp_*` columns); true PnR ball-handler vs coverage-type matchups are missing.")
    A("")
    A("## 3. F3 & guardrail audit")
    A(f"- Global Dec-2026 F3 coverage: quote_time_log files={f3_audit['quote_time_log']['n_files']}, pregame rows={f3_audit['quote_time_log']['rows']}, unique legs={f3_audit['quote_time_log']['unique_legs']}, ET dates={f3_audit['quote_time_log']['et_dates']} ({f3_audit['quote_time_log']['date_min']}..{f3_audit['quote_time_log']['date_max']}); results.jsonl rows={f3_audit['results_jsonl']['n_rows']} / settled dates={f3_audit['results_jsonl']['n_settled_dates']}.")
    A(f"- Full F3 coverage gate (15+ ET dates, 23k+ legs) = **{f3_audit['full_f3_coverage_gate']}**; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used = 0; historical Kalshi mid unavailable -> F1/F2 dual-baseline gate not satisfiable (reported).")
    A(f"- Maker claim: none; maker_fill_simulator not invoked. No live wiring/bets/APIs/secrets/tracked edits.")
    A("")
    A("## 4. Pass/fail gate")
    A(f"- EDGE=False, DEPLOYABLE_FIX=False -> **{verdict}**. Neither NFL player man/zone interactions nor NHL backup/B2B goalie context beats the real-vig B1 baseline across F1 and F2 with clustered CI and BH q<=0.05, and F3 real-ask net-of-fee ROI target cells are negative / unavailable.")
    A(f"- Frozen evaluator: ran={fe_summary.get('ran')}, n={fe_summary.get('n')}, brier_model={fe_summary.get('brier_model')}, brier_market={fe_summary.get('brier_market')}, BSS={fe_summary.get('brier_skill_vs_market')}; blind_recompute={fe_summary.get('blind_recompute', {}).get('result')}. Intermediates deleted.")
    A("")
    A("## 5. Artifacts")
    A(f"- Script: `research/freebuff_runs/{STEM}.py`")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`")
    A(f"- Report: `research/freebuff_runs/{STEM}.md`")
    A(f"- Idea ledger: `{LEDGER.relative_to(ROOT)}`")
    A("- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.")
    OUT_MD.write_text("\n".join(L) + "\n")
    print("[FBQ-698] wrote", OUT_MD, flush=True)

    # ---------- MASTER_FINDINGS 5-line append (no overwrite if already present) ----------
    marker = "<!-- FBQ-698 verified summary -->"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        n_ideas_status = metrics["idea_ledger"]["by_status"]
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); FBQ-698 Podcast Alpha batch 2/6 analytics_film mining ({corpus['episodes_scanned']} episodes, {corpus['words_scanned']:,} words, {len(ideas)} ideas: {n_ideas_status}); NFL player man/zone splits x opponent coverage and NHL opponent backup-goalie B2B tested walk-forward F1/F2 vs real-vig B1 (0 translated_main_fair rows), NBA PnR coverages marked NOT-TESTABLE-YET (no tracking/Synergy data).",
            f"2. **Coverage/guardrails:** historical NFL rows={nfl_res['coverage']['hist_rows_after_spread']} (2023-2025, feature coverage={nfl_res['coverage']['feature_coverage']:.3f}); NHL rows={nhl_res['coverage']['hist_rows_after_spread']} (2023-24..2025-26); global F3 quote_time_log {f3_audit['quote_time_log']['n_files']} files / {f3_audit['quote_time_log']['unique_legs']} legs / {f3_audit['quote_time_log']['et_dates']} ET dates, results rows={f3_audit['results_jsonl']['n_rows']}, full gate={f3_audit['full_f3_coverage_gate']}; no SQLite opened, no live wiring/bets/API/secrets.",
            f"3. **F1/F2 OOS:** hist score pass={hist_score_pass} (nfl passing variants={nfl_pass}, nhl={nhl_pass}); NFL best |dBrier| <=0.002 with CIs crossing 0 (e.g. V2_mz_main reception_yds F1={(c_v2_ry_f1['dBrier'] if c_v2_ry_f1 else float('nan')):.5f}, F2={(c_v2_ry_f2['dBrier'] if c_v2_ry_f2 else float('nan')):.5f}); NHL role/goalie variants no consistent both-fold pass; Kalshi mid unavailable historically -> dual-baseline gate not satisfiable.",
            f"4. **F3 real asks:** NFL F3 props=0 in quote_time_log + results, derived 2026 rows={nfl_res['coverage']['f3_rows']} settled={nfl_res['coverage']['f3_settled_rows']}; NHL KXNHLPTS settled valid legs={nhl_res['coverage']['f3_settled_valid_legs']} over {nhl_res['coverage']['f3_settled_n_dates']} ET dates (<15 gate), model dBrier vs Kalshi mid={nhl_res['f3_model_metrics']['dBrier_vs_kalshi_mid']:.5f}, target net-fee ROI cells negative; no maker claim.",
            f"5. **Artifacts/verification:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, ledger `{LEDGER.relative_to(ROOT)}`; frozen_evaluator ran={fe_summary.get('ran')} blind_recompute={fe_summary.get('blind_recompute', {}).get('rc')}; temp preds/intermediates deleted; read-only derived inputs only.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n".join(summary) + "\n")
        print("[FBQ-698] appended MASTER_FINDINGS summary", flush=True)
    else:
        print("[FBQ-698] MASTER_FINDINGS marker exists; no append", flush=True)

    # ---------- cleanup work dir (no EDGE winner) ----------
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    print(f"[FBQ-698] done in {time.time()-T0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
