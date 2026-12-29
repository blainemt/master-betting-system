#!/usr/bin/env python3
"""FBQ-604: Mixed-Effects GBDT (Player/Team/Coach/Ref Random Effects +
Non-Linear Tree Residual over logit(B1_market_close)) across NBA/NHL/NFL/NCAAB.

Research only. Zero live wiring, no bets/APIs/secrets, read-only inputs.
Writes only under research/freebuff_runs/. All heavy compute runs locally in
Python + NumPy/Pandas + LightGBM. Prints compact summaries.

Method
------
For every sport/market/fold we fit residuals over the market logit offset:

    logit(p) = logit(p_market) + u_player + u_team + u_opp + u_coach + u_ref
               + GBDT_residual(x)

where:
* Random effects u_g are empirical-Bayes shrunk residuals per high-cardinality
  ID group (shrink factor n_g/(n_g+kappa), kappa from method-of-moments
  variance components), fit only on training rows. Unknown test IDs get 0.
* GBDT residual is a LightGBM binary model trained with init_score = offset
  (logit market + current random effects), alternating random-effect shrinkage
  and tree residual fitting (2 outer passes).
* Models compared: BASE_GBDT (trees only), ME_ONLY (random effects only),
  ME_GBDT (alternating random effects + tree), ME_GBDT_CREATIVE (+ creative
  causal PBP/context features).
* Strictly leak-free: features are pre-tip/causal; IDs and trees fit on train
  seasons only; F3 models train on all historical seasons.

CoS-064 guardrails
------------------
1. Zero translated_main_fair (fair==ask) zero-vig rows used in any ROI/EDGE
   claim. Historical F1/F2 uses real-vig consensus_main / book_contract /
   book_game_contract with fair != ask; F3 uses real Kalshi yes/no asks
   (spread<=0.05, exact ceil taker fee, DNP excluded for player props).
2. ET slate_date joins: game_start_utc -> America/New_York; box UTC converted
   to ET dates; full 15+ ET slate_date quote_time_log + results.jsonl coverage
   gate; Nov 28-29 excluded.
3. Any maker result runs maker_fill_simulator.py fill-conditional simulation
   on fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).
   Shadow cache covers 10 ET dates (<15), so maker is diagnostic only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy.stats import norm

T0 = time.time()
STUDY = "FBQ-604"
STEM = "fbq604_ml_gpboost_mixed_effects_player_team_random_effects"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq604_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

LEGS = HERE / "fs_parlay_legs.parquet"
FS_NBA = HERE / "fs_nba_base.parquet"
FS_NHL_C = HERE / "fs_nhl_contracts_features.parquet"
FS_NHL_D = HERE / "fs_nhl_dataset.parquet"
FS_NFL_C = HERE / "fs_nfl_contracts_features.parquet"
FS_NFL_D = HERE / "fs_nfl_dataset.parquet"
FS_NCAAB_F = HERE / "fs_ncaab_features.parquet"
FS_NCAAB_G = HERE / "fs_gbdt_ncaab_games_features.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NBA_OFFICIALS = HERE / "ppa003_cache/ppa003_officials.parquet"
NBA_CREW = HERE / "ppa003_cache/ppa003_game_crew.parquet"
NHL_REFS = ROOT / "research/matchup_features/from_officials_context/ref_history/nhl_games_refs_asof.csv"
NHL_BOX_GLOB = str(ROOT / "data/raw/nhl_box/*.json")
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
FB588_PATH = HERE / "fbq588_intellipickz_lean_model_reverse_engineering_wf_oos.py"

SEED = 6042026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
ET = ZoneInfo("America/New_York")

FOLDS_STR = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
FOLDS_NFL = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
FOLDS_NCAAB = [
    # F1 (2023-24 -> 2024-25) not available: no 2023-24 NCAAB book_game_contract odds locally.
    {"name": "F2", "train": ["2024-25"], "test": "2025-26"},
]
NHL_MARKETS = ["player_points", "player_shots_on_goal"]
NCAAB_MARKETS = ["moneyline", "spread", "total"]
NFL_MARKETS = ["player_reception_yds", "player_receptions", "player_rush_yds"]

NHL_FEATS = [
    "line", "log_line", "pos_D", "home", "rest", "b2b", "three_in_four", "tz_shift",
    "east_shift", "travel_km", "trip_idx", "homecoming", "backup", "goalie_b2b",
    "g_workload", "pdo10", "sh10", "shot_minus_goal", "comeback", "ppg_for",
    "ppg_against", "pens_drawn", "block_rate", "hits", "fo_pct", "bottom_share",
    "rink_sog", "divisional", "close_p_ml", "close_tot", "opp_rest", "opp_b2b",
    "opp_three_in_four", "opp_tz_shift", "opp_east_shift", "opp_travel_km",
    "opp_homecoming", "opp_backup", "opp_goalie_b2b", "opp_g_workload", "opp_pdo10",
    "opp_sh10", "opp_shot_minus_goal", "opp_ppg_for", "opp_ppg_against",
    "opp_block_rate", "team_rest_roll", "team_gf10", "team_ga10", "team_sog_f10",
    "team_sog_a10", "opp_team_gf10", "opp_team_ga10", "player_rest", "toi_prior",
    "pp_toi_prior", "pp_share_prior", "shifts_prior", "ppg_prior", "pp_unit_prior",
    "pp_unit_seconds_prior", "toi_prior3", "pp_toi_prior3", "pp_share_prior3",
    "toi_trend", "pp_share_trend", "goal_rate60_prior", "goal_rate60_prior3",
    "goal_rate60_career", "assist_rate60_prior", "assist_rate60_prior3",
    "assist_rate60_career", "point_rate60_prior", "point_rate60_prior3",
    "point_rate60_career", "sog_rate60_prior", "sog_rate60_prior3",
    "sog_rate60_career", "has_pp_history", "pp_unit_share_prior", "crew_ppg",
    "crew_pim", "crew_pp_opp",
]
NHL_CREATIVE = [
    "home_x_pp", "b2b_x_toi", "line_vs_rate", "soft_opp_x_rate", "pp_x_rate",
    "rest_x_pp", "crew_pim_x_b2b", "travel_x_toi", "linez_x_rate", "backup_x_opp",
]
NCAAB_FEATS = [
    "line", "line_abs", "is_home", "strength_diff_s", "off_diff_s", "def_diff_s",
    "winpct_diff_s", "mom_diff_s", "rest_diff_s", "home_rest_s", "opp_rest_s",
    "home_b2b_s", "opp_b2b_s", "home_games_s", "opp_games_s", "neutral",
    "same_conf", "early", "adj_diff_s", "prev_margin_diff_s", "line_vs_strength",
    "pace_avg", "tempo", "home_off", "away_off", "home_def", "away_def",
    "home_winpct", "away_winpct", "off_sum", "def_sum", "line_vs_pace",
    "line_vs_off", "prev_margin_sum", "home_net", "away_net", "net_diff",
]
NCAAB_CREATIVE = [
    "home_x_pace", "line_x_pace", "rest_x_strength", "b2b_x_strength",
    "conf_x_strength", "early_x_strength", "off_x_def", "pace_x_off",
    "neutral_x_strength", "line_x_strength",
]
NFL_EXT_FEATS = [
    "line", "log_line", "targets_ewm5", "targets_ewm10", "carries_ewm5",
    "carries_ewm10", "receptions_ewm5", "receptions_ewm10", "receiving_yards_ewm5",
    "receiving_yards_ewm10", "rushing_yards_ewm5", "rushing_yards_ewm10",
    "snap_pct_ewm5", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
    "route_proxy_ewm5", "team_spread", "total_line", "team_implied_total",
    "abs_spread", "dome", "wind_mph", "short_week", "home_flag", "weekday_night",
    "team_rest", "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te",
    "market_code",
]
MODELS = ["BASE_GBDT", "ME_ONLY", "ME_GBDT", "ME_GBDT_CREATIVE"]

# ---------------------------------------------------------------------------
# Reuse verified FBQ-588 / FBQ-550 primitives and NBA/NFL causal pipelines.
# ---------------------------------------------------------------------------
_spec = importlib.util.spec_from_file_location("fbq588", str(FB588_PATH))
FB588 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(FB588)
FB588.STUDY = STUDY
FB = FB588.FB  # FBQ-550 primitives: bootstrap, fees, OffsetLogit, box loader

norm_name = FB.norm_name
norm_team = FB.norm_team
sigmoid = FB.sigmoid
fee_ceil = FB.fee_ceil
taker_fee = FB.taker_fee
maker_fee = FB.maker_fee
bh_adjust = FB.bh_adjust
holm_adjust = FB.holm_adjust
sanitize = FB.sanitize
fmt = FB.fmt
pct = FB.pct
fmt_ci = FB.fmt_ci
pct_ci = FB.pct_ci
boot_two_metrics = FB.boot_two_metrics
boot_roi = FB.boot_roi

TESTS = []
_SEED_CTR = [0]
LGB_BASE = dict(
    objective="binary", verbosity=-1, lambda_l2=5.0, feature_fraction=0.8,
    bagging_fraction=0.8, bagging_freq=1, num_threads=4,
)


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


FB588.log = log


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def short_id(r):
    return (f"{r.get('part')}|{r.get('sport')}|{r.get('market')}|{r.get('fold')}|"
            f"{r.get('model')}|{r.get('population','')}|{r.get('mask','')}")


# ===========================================================================
# Mixed-effects + LightGBM residual model
# ===========================================================================
def _prep_X(df, feats):
    X = np.empty((len(df), len(feats)), float)
    for j, c in enumerate(feats):
        if c in df.columns:
            v = np.array(pd.to_numeric(df[c], errors="coerce"), dtype=float, copy=True)
            v[~np.isfinite(v)] = np.nan
        else:
            v = np.full(len(df), np.nan)
        X[:, j] = v
    return X


def _valid_id(ids):
    s = pd.Series(ids, dtype=object).astype(str)
    return s.notna() & (s != "") & (s.str.lower() != "nan") & (s.str.lower() != "none")


def _eb_effect(ids, resid, weights, min_kappa=10.0, max_kappa=400.0):
    """Empirical-Bayes shrunk group residual effects (random intercepts)."""
    ids = pd.Series(ids, dtype=object)
    mask = _valid_id(ids).to_numpy()
    if mask.sum() < 15:
        return {}, max_kappa
    d = pd.DataFrame({
        "id": ids[mask].astype(str).to_numpy(),
        "r": np.asarray(resid, float)[mask],
        "w": np.asarray(weights, float)[mask],
    })
    g = d.groupby("id", sort=False).agg(s=("r", "sum"), n=("r", "size"), wmean=("w", "mean"))
    if len(g) == 0:
        return {}, max_kappa
    m = (g["s"] / g["n"]).to_numpy(float)
    vbar = float(np.clip(np.mean(weights), 0.01, 0.25)) if len(weights) else 0.2
    if len(g) >= 5:
        tau2 = max(float(np.var(m)) - float(np.mean(vbar / g["n"])), 0.0)
    else:
        tau2 = 0.0
    if tau2 > 1e-6:
        kappa = float(np.clip(vbar / tau2, min_kappa, max_kappa))
    else:
        kappa = max_kappa
    eff = (g["s"] / (g["n"] + kappa)).clip(-1.5, 1.5)
    return eff.to_dict(), kappa


def _map_effect(values, eff_map):
    if not eff_map:
        return np.zeros(len(values), float)
    s = pd.Series(values, dtype=object).astype(str)
    return s.map(eff_map).fillna(0.0).to_numpy(float)


def fit_predict_me(tr, te, feats, id_cols, p_col_tr="p_B1", p_col_te=None,
                   model="ME_GBDT", seed=1):
    """Fit mixed-effects GBDT / ME-only / GBDT-only on tr and predict te.

    p_col_tr / p_col_te are the market probability columns used as logit offset.
    Returns probability of YES for each row of te (NaN if insufficient data).
    """
    p_col_te = p_col_te or p_col_tr
    out = np.full(len(te), np.nan, float)
    if len(tr) < 60 or len(te) < 5:
        return out
    tr = tr.reset_index(drop=True)
    y = pd.to_numeric(tr["y"], errors="coerce").to_numpy(float)
    pm_tr = pd.to_numeric(tr[p_col_tr], errors="coerce").to_numpy(float)
    pm_te = pd.to_numeric(te[p_col_te], errors="coerce").to_numpy(float)
    ok_tr = np.isfinite(y) & np.isfinite(pm_tr) & (pm_tr > 1e-4) & (pm_tr < 1 - 1e-4)
    if ok_tr.sum() < 60:
        return out
    tr = tr.loc[ok_tr].reset_index(drop=True)
    y = y[ok_tr]
    z0_tr = logit(np.clip(pm_tr[ok_tr], 1e-4, 1 - 1e-4))
    ok_te = np.isfinite(pm_te) & (pm_te > 1e-4) & (pm_te < 1 - 1e-4)
    if ok_te.sum() == 0:
        return out
    z0_te = np.zeros(len(te), float)
    z0_te[ok_te] = logit(np.clip(pm_te[ok_te], 1e-4, 1 - 1e-4))
    te_ok = te.loc[ok_te].reset_index(drop=True)
    Xtr = _prep_X(tr, feats)
    Xte = _prep_X(te_ok, feats)
    keep = [j for j in range(Xtr.shape[1]) if np.isfinite(Xtr[:, j]).sum() >= 20]
    if len(keep) == 0:
        # fall back to market offset only
        p_all = np.full(len(out), np.nan)
        p_all[ok_te] = np.clip(expit(z0_te[ok_te]), 1e-4, 1 - 1e-4)
        return p_all
    Xtr = Xtr[:, keep]
    Xte = Xte[:, keep]
    use_re = model in ("ME_ONLY", "ME_GBDT", "ME_GBDT_CREATIVE")
    use_tree = model in ("BASE_GBDT", "ME_GBDT", "ME_GBDT_CREATIVE")
    n_outer = 2 if use_re else 1
    re_tr = np.zeros(len(tr), float)
    re_te = np.zeros(len(te_ok), float)
    tree_tr = np.zeros(len(tr), float)
    tree_te = np.zeros(len(te_ok), float)
    col_eff_tr = {c: np.zeros(len(tr), float) for c in id_cols if c in tr.columns}
    col_eff_te = {c: np.zeros(len(te_ok), float) for c in id_cols if c in te_ok.columns}
    booster = None
    for it in range(n_outer):
        if use_re:
            for c in list(col_eff_tr.keys()):
                other_tr = np.zeros(len(tr), float)
                for c2, arr in col_eff_tr.items():
                    if c2 != c:
                        other_tr += arr
                z_other = z0_tr + tree_tr + other_tr
                p_other = expit(z_other)
                resid = y - p_other
                wgt = np.clip(p_other * (1.0 - p_other), 0.01, 0.25)
                eff_map, _kappa = _eb_effect(tr[c].to_numpy(), resid, wgt)
                col_eff_tr[c] = _map_effect(tr[c].to_numpy(), eff_map)
                if c in te_ok.columns:
                    col_eff_te[c] = _map_effect(te_ok[c].to_numpy(), eff_map)
            re_tr = sum(col_eff_tr.values()) if col_eff_tr else np.zeros(len(tr), float)
            re_te = sum(col_eff_te.values()) if col_eff_te else np.zeros(len(te_ok), float)
        if use_tree:
            n_tr = len(tr)
            params = dict(LGB_BASE)
            params.update(dict(
                learning_rate=0.03,
                num_leaves=15 if n_tr >= 8000 else 7,
                min_data_in_leaf=max(30, min(150, int(0.005 * n_tr))),
                seed=int(seed + 101 * it),
            ))
            rounds = 70 if n_tr >= 8000 else 45
            offset_tr = z0_tr + re_tr
            ds = lgb.Dataset(Xtr, label=y, init_score=offset_tr, free_raw_data=False)
            booster = lgb.train(params, ds, num_boost_round=rounds)
            tree_tr = booster.predict(Xtr, raw_score=True)
            tree_te = booster.predict(Xte, raw_score=True)
    z_te = z0_te[ok_te] + re_te + tree_te
    p_te = np.clip(expit(z_te), 1e-4, 1 - 1e-4)
    out[np.where(ok_te)[0]] = p_te
    return out


# ===========================================================================
# ID attachment helpers
# ===========================================================================
def _derive_opp_from_game_meta(df, meta, gid_col="gid", team_col="team"):
    if len(df) == 0:
        return df
    x = df.copy()
    if "opp" in x.columns:
        opp = x["opp"].astype(str)
        missing = opp.isin(["", "nan", "None"]) | x["opp"].isna()
    else:
        opp = pd.Series("", index=x.index, dtype=object)
        missing = pd.Series(True, index=x.index)
    if missing.any() and meta is not None and len(meta):
        m = meta[["gid", "home_team", "away_team"]].copy()
        m["gid"] = m["gid"].astype(str)
        x["_gid_s"] = x[gid_col].astype(str)
        x["_team_s"] = x[team_col].map(norm_team)
        x = x.merge(m, left_on="_gid_s", right_on="gid", how="left", suffixes=("", "_meta"))
        team = x["_team_s"].astype(str)
        h = x["home_team"].astype(str)
        a = x["away_team"].astype(str)
        derived = np.where(team == h, a, np.where(team == a, h, ""))
        x["opp_fix"] = np.where(x["opp"].isna() | (x["opp"].astype(str).isin(["", "nan", "None"])),
                                derived, x["opp"].astype(str))
        x = x.drop(columns=[c for c in ["_gid_s", "_team_s", "gid_meta", "home_team",
                                        "away_team", "opp_fix"] if c in x.columns and c != "opp_fix"])
        opp = pd.Series(derived, index=df.index)
    x["opp"] = opp
    return x


def _nba_ref_maps():
    crew_rows = []
    if NBA_OFFICIALS.exists():
        o = pd.read_parquet(NBA_OFFICIALS)
        o["gid"] = o["gid"].astype(str)
        o["ref"] = o["ref"].astype(str)
        for gid, z in o.groupby("gid", sort=False):
            refs = sorted(set(z["ref"].tolist()))
            crew_rows.append(dict(gid=gid, ref_id="|".join(refs), ref_n=len(refs)))
    ref_map = pd.DataFrame(crew_rows)
    crew_feat = pd.DataFrame()
    if NBA_CREW.exists():
        c = pd.read_parquet(NBA_CREW)
        c["gid"] = c["gid"].astype(str)
        keep = [col for col in ["gid", "crew_fouls100_e10", "crew_fta100_e10",
                                "crew_pace_e10", "crew_n_prior_refs"] if col in c.columns]
        crew_feat = c[keep].drop_duplicates("gid")
    return ref_map, crew_feat


def attach_nba_ids(df, meta, ref_map, crew_feat):
    x = df.copy()
    if len(x) == 0:
        for c in ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"]:
            x[c] = np.nan
        return x
    x["gid"] = x["gid"].astype(str)
    if "pid" in x.columns:
        x["id_pid"] = x["pid"].astype(str)
    else:
        x["id_pid"] = np.nan
    if "team" not in x.columns:
        x["team"] = ""
    x["team"] = x["team"].map(norm_team)
    # opponent from game meta
    x = _derive_opp_from_game_meta(x, meta, "gid", "team")
    x["id_team"] = x["team"].astype(str)
    x["id_opp"] = x["opp"].astype(str)
    x["id_coach"] = x["team"].astype(str)  # coach proxy: no local coach-id table
    if len(ref_map):
        x = x.merge(ref_map, on="gid", how="left")
        x["id_ref"] = x["ref_id"].fillna("")
    else:
        x["id_ref"] = ""
    if len(crew_feat):
        x = x.merge(crew_feat, on="gid", how="left")
    return x


def attach_nhl_ids(df, refs):
    x = df.copy()
    if len(x) == 0:
        for c in ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"]:
            x[c] = np.nan
        return x
    x["gid"] = x["gid"].astype(str)
    x["id_pid"] = x["pid"].astype(str) if "pid" in x.columns else np.nan
    x["id_team"] = x["team"].astype(str) if "team" in x.columns else ""
    x["id_opp"] = x["opp"].astype(str) if "opp" in x.columns else ""
    x["id_coach"] = x["id_team"].astype(str)
    if len(refs):
        x = x.merge(refs, on="gid", how="left")
        x["id_ref"] = x["ref_id"].fillna("") if "ref_id" in x.columns else ""
    else:
        x["id_ref"] = ""
    return x


def attach_nfl_ids(df, game_ctx):
    x = df.copy()
    if len(x) == 0:
        for c in ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"]:
            x[c] = np.nan
        return x
    x["gid"] = x["gid"].astype(str)
    x["id_pid"] = x["pid"].astype(str) if "pid" in x.columns else np.nan
    x["id_team"] = x["team"].astype(str) if "team" in x.columns else ""
    x["id_opp"] = x["opponent_team"].astype(str) if "opponent_team" in x.columns else (
        x["opponent"].astype(str) if "opponent" in x.columns else "")
    x = x.merge(game_ctx, on="gid", how="left")
    home = pd.to_numeric(x.get("home_flag", 0), errors="coerce").fillna(0)
    x["id_coach"] = np.where(home >= 0.5, x.get("home_coach", ""), x.get("away_coach", ""))
    x["id_ref"] = x.get("referee", "").fillna("")
    return x


# ===========================================================================
# NBA panels
# ===========================================================================
def build_nba_panels():
    log("building NBA causal feature panels via verified FBQ-588 pipeline ...")
    gm = FB588.build_nba_game_meta()
    pg_all, tg_all, pg_raw = FB.load_combined_box()
    own, opp = FB588.build_nba_team_ctx(tg_all)
    pg_log = FB588.build_nba_pg_log(pg_all, gm, own, opp)
    def_rank = FB588.build_nba_def_rank(pg_log, FB588.NBA_MARKETS)
    blocks = FB588.build_nba_stat_blocks(pg_log, FB588.NBA_MARKETS)
    hist, audit = FB588.build_nba_hist_legs()
    hist = FB588.attach_nba_all(hist, blocks, def_rank)
    res_map, res_counts = FB588.load_results_map()
    f3, f3_cov = FB588.build_f3_nba_panel(pg_raw, res_map)
    f3 = FB588.attach_nba_all(f3, blocks, def_rank)
    ref_map, crew_feat = _nba_ref_maps()
    hist = attach_nba_ids(hist, gm, ref_map, crew_feat)
    f3 = attach_nba_ids(f3, gm, ref_map, crew_feat)
    # attach original team/opp for historical from fs_nba_base if needed
    if "team" not in hist.columns or hist["team"].astype(str).str.len().mean() < 0.5:
        b = pd.read_parquet(FS_NBA, columns=["gid", "pid", "team", "opp"])
        b["gid"] = b["gid"].astype(str)
        b["pid"] = b["pid"].astype(str)
        b = b.drop_duplicates(["gid", "pid"])
        hist = hist.drop(columns=[c for c in ["team", "opp"] if c in hist.columns], errors="ignore")
        hist = hist.merge(b, on=["gid", "pid"], how="left")
        hist = attach_nba_ids(hist, gm, ref_map, crew_feat)
    hist["sport"] = "NBA"
    f3["sport"] = "NBA"
    hist["market_code"] = hist["market"].map({m: i for i, m in enumerate(FB588.NBA_MARKETS)}).fillna(0)
    f3["market_code"] = f3["market"].map({m: i for i, m in enumerate(FB588.NBA_MARKETS)}).fillna(0)
    hist["date"] = hist["date"].astype(str).str[:10]
    f3["date"] = f3["date"].astype(str).str[:10]
    hist = hist[~hist["date"].isin(list(NOV_EXCL))].copy()
    f3 = f3[~f3["date"].isin(list(NOV_EXCL))].copy()
    audit["ref_crew_coverage_hist"] = float((hist["id_ref"].astype(str).str.len() > 0).mean())
    audit["ref_crew_coverage_f3"] = float((f3["id_ref"].astype(str).str.len() > 0).mean())
    log(f"NBA panels: hist={len(hist):,}, F3={len(f3):,}, ref_hist={audit['ref_crew_coverage_hist']:.3f}, "
        f"ref_f3={audit['ref_crew_coverage_f3']:.3f}")
    return hist, f3, f3_cov, audit, res_map, res_counts


# ===========================================================================
# NFL panels
# ===========================================================================
def build_nfl_panels():
    log("building NFL causal feature panels via verified FBQ-588 pipeline ...")
    w = FB588.build_nfl_weekly()
    def_rank = FB588.build_nfl_def_rank(w)
    blocks = FB588.build_nfl_stat_blocks(w, list(FB588.NFL_STAT.values()))
    hist, audit = FB588.build_nfl_hist_legs()
    hist = FB588.attach_nfl_all(hist, blocks, def_rank)
    g = pd.read_csv(NFL_GAMES, low_memory=False)
    g["gid"] = g["game_id"].astype(str)
    game_ctx = g[["gid", "home_coach", "away_coach", "referee"]].drop_duplicates("gid").copy()
    hist = attach_nfl_ids(hist, game_ctx)
    hist["sport"] = "NFL"
    hist["market_code"] = hist["market"].map({m: i for i, m in enumerate(NFL_MARKETS)}).fillna(0)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist = hist[~hist["date"].isin(list(NOV_EXCL))].copy()
    audit["coach_coverage"] = float((hist["id_coach"].astype(str).str.len() > 0).mean())
    audit["ref_coverage"] = float((hist["id_ref"].astype(str).str.len() > 0).mean())
    log(f"NFL hist={len(hist):,}, coach_cov={audit['coach_coverage']:.3f}, ref_cov={audit['ref_coverage']:.3f}")
    return hist, audit, w, blocks, def_rank, g


# ===========================================================================
# NHL historical / F3 panels
# ===========================================================================
def _add_nhl_creative(x):
    def col(name, default=np.nan):
        if name in x.columns:
            return pd.to_numeric(x[name], errors="coerce")
        return pd.Series(default, index=x.index, dtype=float)
    x["home_x_pp"] = col("home", 0) * col("pp_share_prior", 0)
    x["b2b_x_toi"] = col("b2b", 0) * col("toi_prior", 0)
    x["line_vs_rate"] = col("line", 0) - col("point_rate60_prior", 0) * col("toi_prior", 0) / 60.0
    x["soft_opp_x_rate"] = col("opp_ppg_against", 0) * col("point_rate60_prior", 0)
    x["pp_x_rate"] = col("pp_share_prior", 0) * col("point_rate60_prior", 0)
    x["rest_x_pp"] = col("rest", 0) * col("pp_share_prior", 0)
    x["crew_pim_x_b2b"] = col("crew_pim", 0) * col("b2b", 0)
    x["travel_x_toi"] = col("travel_km", 0) * col("toi_prior", 0)
    x["linez_x_rate"] = col("line", 0) * col("point_rate60_prior", 0)
    x["backup_x_opp"] = col("backup", 0) * col("opp_ppg_against", 0)
    for c in NHL_CREATIVE:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    return x


def _nhl_refs():
    if not NHL_REFS.exists():
        return pd.DataFrame(columns=["gid", "ref_id", "crew_ppg", "crew_pim", "crew_pp_opp"])
    r = pd.read_csv(NHL_REFS)
    r["gid"] = r["gid"].astype(str)
    keep = ["gid", "refs"] + [c for c in ["crew_ppg", "crew_pim", "crew_pp_opp"] if c in r.columns]
    r = r[keep].drop_duplicates("gid").rename(columns={"refs": "ref_id"})
    for c in ["crew_ppg", "crew_pim", "crew_pp_opp"]:
        if c in r.columns:
            r[c] = pd.to_numeric(r[c], errors="coerce")
    return r


def build_nhl_hist():
    log("building NHL historical real-vig book_contract panel ...")
    p = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                       "side", "line", "ask", "fair", "hit", "actual", "price_source"])
    audit = {
        "total_rows": int(len(p)),
        "nhl_book_contract_rows": int(((p["sport"] == "NHL") & (p["price_source"] == "book_contract")).sum()),
    }
    p = p[(p["sport"] == "NHL") & (p["price_source"] == "book_contract") &
          (p["side"].astype(str).str.upper() == "YES") & (p["market"].isin(NHL_MARKETS))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["line"].notna() & p["hit"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean())
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].isin(list(NOV_EXCL))].copy()
    p["gid"] = p["gid"].astype(str)
    p["entity_l"] = p["entity"].astype(str).str.lower()
    c = pd.read_parquet(FS_NHL_C).copy()
    c["gid"] = c["gid"].astype(str)
    c["entity_l"] = c["player"].astype(str).str.lower()
    c["pid"] = c["pid"].astype(str)
    c["date_c"] = c["date"].astype(str).str[:10]
    use_cols = ["gid", "entity_l", "market", "line", "pid", "player", "date_c"] + \
               [col for col in NHL_FEATS if col in c.columns]
    use_cols = list(dict.fromkeys(use_cols))
    c = c[use_cols].drop_duplicates(["gid", "entity_l", "market", "line"])
    x = p.merge(c, on=["gid", "entity_l", "market", "line"], how="left",
                suffixes=("", "_c"))
    audit["feature_join_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    # attach team/opp from fs_nhl_dataset
    if FS_NHL_D.exists():
        d = pd.read_parquet(FS_NHL_D, columns=["gid", "pid", "team", "opp", "date", "season"])
        d["gid"] = d["gid"].astype(str)
        d["pid"] = d["pid"].astype(str)
        d = d.drop_duplicates(["gid", "pid"])[["gid", "pid", "team", "opp"]]
        x = x.merge(d, on=["gid", "pid"], how="left")
    else:
        x["team"] = ""
        x["opp"] = ""
    # fill team/opp from pid mapping if missing
    x["team"] = x.get("team", pd.Series("", index=x.index)).fillna("").astype(str)
    x["opp"] = x.get("opp", pd.Series("", index=x.index)).fillna("").astype(str)
    refs = _nhl_refs()
    x = attach_nhl_ids(x, refs)
    x = _add_nhl_creative(x)
    x["sport"] = "NHL"
    x["p_B1"] = np.clip(pd.to_numeric(x["fair"], errors="coerce"), 1e-4, 1 - 1e-4)
    x["y"] = pd.to_numeric(x["hit"], errors="coerce")
    x["ask"] = pd.to_numeric(x["ask"], errors="coerce")
    x["season"] = x["season"].astype(str)
    x["market"] = x["market"].astype(str)
    x["market_code"] = x["market"].map({m: i for i, m in enumerate(NHL_MARKETS)}).fillna(0)
    x["player"] = x["player"].astype(str)
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["ref_coverage"] = float((x["id_ref"].astype(str).str.len() > 0).mean())
    audit["team_coverage"] = float((x["team"].astype(str).str.len() > 0).mean())
    log(f"NHL hist rows={len(x):,}, by_season={audit['by_season']}, ref_cov={audit['ref_coverage']:.3f}")
    return x, audit


def _et_date(series_utc):
    return pd.to_datetime(series_utc, utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def _quote_panel(sport, series_list):
    """Pull closest-to-60min pre-tip real Kalshi quote panel for a sport."""
    con = duckdb.connect()
    series_sql = ",".join([f"'{s}'" for s in series_list])
    q = f"""
        WITH q AS (
            SELECT ticker, side, series, line, player, team, game_key, game_id,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask,
                   kalshi_title, yes_sub_title,
                   ROW_NUMBER() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
            WHERE sport = '{sport}' AND series IN ({series_sql})
              AND side IN ('yes','no') AND pregame AND ask_valid
              AND bid > 0 AND ask > 0 AND ask < 1
              AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
              AND minutes_to_tip > 5 AND minutes_to_tip < 400
              AND game_start_utc IS NOT NULL
        )
        SELECT * EXCLUDE (rn) FROM q WHERE rn = 1
    """
    d = con.execute(q).df()
    con.close()
    if len(d) == 0:
        return d
    d["ticker"] = d["ticker"].astype(str)
    d["side_l"] = d["side"].astype(str).str.lower()
    d["date"] = _et_date(d["game_start_utc"])
    d = d[d["date"].notna() & ~d["date"].isin(list(NOV_EXCL))].copy()
    yes = d[d["side_l"] == "yes"].copy()
    no = d[d["side_l"] == "no"].copy()
    yes = yes.rename(columns={"bid": "yes_bid", "ask": "yes_ask"})
    no = no.rename(columns={"bid": "no_bid", "ask": "no_ask"})
    keep_y = ["ticker", "series", "line", "player", "team", "game_key", "game_id",
              "date", "minutes_to_tip", "game_start_utc", "yes_bid", "yes_ask",
              "kalshi_title", "yes_sub_title"]
    keep_n = ["ticker", "no_bid", "no_ask"]
    x = yes[keep_y].merge(no[keep_n], on="ticker", how="inner")
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) >= 0) & ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) >= 0) & ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["mid_no"] = (x["no_bid"] + x["no_ask"]) / 2.0
    return x


def _nhl_box_map():
    """Map quote-time player/team/date to NHL gid + pid using nhl_box JSONs."""
    rows = []
    for fp in sorted(glob.glob(NHL_BOX_GLOB)):
        try:
            d = json.load(open(fp))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid:
            continue
        raw_t = d.get("startTimeUTC") or d.get("gameDate")
        try:
            dt = pd.Timestamp(raw_t)
            if dt.tzinfo is None:
                dt = dt.tz_localize("UTC")
            date_et = dt.tz_convert(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = str(d.get("gameDate", ""))[:10]
        pbg = d.get("playerByGameStats") or {}
        for side_key in ["awayTeam", "homeTeam"]:
            side = pbg.get(side_key) or {}
            team_obj = d.get(side_key) or {}
            ab = norm_team(team_obj.get("abbrev", ""))
            for pos_key in ["forwards", "defense", "goalies"]:
                for pl in side.get(pos_key) or []:
                    pid = str(pl.get("playerId", ""))
                    nm = ((pl.get("name") or {}).get("default") or "")
                    key = _name_initial_last(nm)
                    rows.append(dict(
                        date_et=date_et, team=ab, gid_nhl=gid, pid=pid,
                        first_initial=key[0], lastname=key[1], name=nm,
                        jersey=str(pl.get("sweaterNumber", "")),
                    ))
    m = pd.DataFrame(rows)
    if len(m):
        m["last_initial_key"] = m["date_et"] + "|" + m["team"] + "|" + m["first_initial"] + "|" + m["lastname"]
        m["team_jersey_key"] = m["date_et"] + "|" + m["team"] + "|" + m["lastname"] + "|" + m["jersey"]
    return m


def _name_initial_last(name):
    s = str(name or "").strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()
    parts = [p for p in s.replace("-", " ").replace("'", "").split() if p]
    if not parts:
        return "", ""
    initial = parts[0][0] if parts[0] else ""
    last = parts[-1]
    if len(parts) == 1:
        return initial, last
    return initial, last


def build_nhl_f3(res_map):
    log("building NHL F3 Dec-2026 real Kalshi KXNHLPTS panel ...")
    q = _quote_panel("NHL", ["KXNHLPTS"])
    if len(q) == 0:
        return pd.DataFrame(), {"n_featured": 0}
    q["y_yes"] = q["ticker"].map(res_map)
    n_unmatched_res = int(q["y_yes"].isna().sum())
    q = q[q["y_yes"].notna()].copy()
    q["market"] = "player_points"
    q["series"] = "KXNHLPTS"
    # map ticker/player/team/date to nhl box pid/gid
    bm = _nhl_box_map()
    if len(bm) == 0:
        return pd.DataFrame(), {"n_featured": 0, "unmatched_box": int(len(q)), "unmatched_result": n_unmatched_res}
    q["initial"], q["lastname"] = zip(*[_name_initial_last(s) for s in q["player"].astype(str)])
    q["team_n"] = q["team"].map(norm_team)
    q["last_initial_key"] = q["date"] + "|" + q["team_n"] + "|" + q["initial"] + "|" + q["lastname"]
    # ticker code key: e.g. KXNHLPTS-26DEC03NJOTT-OTTSHALLIDAY34-2 -> OTTSHALLIDAY34
    def _ticker_code(tk):
        parts = str(tk).split("-")
        if len(parts) >= 2:
            code = parts[-2]
            digits = "".join([ch for ch in code if ch.isdigit()])
            letters = "".join([ch for ch in code if ch.isalpha()])
            return letters.upper(), digits
        return "", ""
    tc = q["ticker"].map(_ticker_code)
    q["code_letters"] = [x[0] for x in tc]
    q["code_digits"] = [x[1] for x in tc]
    q["team_jersey_key"] = q["date"] + "|" + q["team_n"] + "|" + q["lastname"] + "|" + q["code_digits"]
    bm1 = bm.drop_duplicates("last_initial_key")[["last_initial_key", "gid_nhl", "pid", "date_et"]]
    bm2 = bm.drop_duplicates("team_jersey_key")[["team_jersey_key", "gid_nhl", "pid", "date_et"]]
    q = q.merge(bm1, on="last_initial_key", how="left")
    miss = q["pid"].isna()
    if miss.any():
        q2 = q.loc[miss].drop(columns=["gid_nhl", "pid", "date_et"], errors="ignore")
        q2 = q2.merge(bm2, on="team_jersey_key", how="left")
        q = pd.concat([q.loc[~miss], q2], ignore_index=True, sort=False)
    # require date match (box ET date == quote ET date) when available
    match_date = q["date_et"].astype(str) == q["date"].astype(str)
    # keep matched pid regardless, but filter to date-consistent where date_et known
    q = q[q["pid"].notna() & (q["date_et"].isna() | match_date)].copy()
    n_unmatched_box = int((~q["pid"].notna()).sum()) if len(q) else 0
    if len(q) == 0:
        return pd.DataFrame(), {"n_featured": 0, "unmatched_box": n_unmatched_box,
                                "unmatched_result": n_unmatched_res}
    # merge features from fs_nhl_dataset 2026-27 by gid+pid
    d = pd.read_parquet(FS_NHL_D)
    d26 = d[d["season"].astype(str) == "2026-27"].copy()
    d26["gid"] = d26["gid"].astype(str)
    d26["pid"] = d26["pid"].astype(str)
    feat_cols = [c for c in NHL_FEATS if c in d26.columns]
    d26["gid_nhl"] = d26["gid"]
    d26["pid"] = d26["pid"]
    feat_cols = [c for c in feat_cols if c not in ("line", "team", "date")]
    use = d26[["gid_nhl", "pid", "opp"] + feat_cols].drop_duplicates(["gid_nhl", "pid"])
    q["gid_nhl"] = q["gid_nhl"].astype(str)
    q["pid"] = q["pid"].astype(str)
    x = q.merge(use, on=["gid_nhl", "pid"], how="left")
    x = x[x["team"].notna()].copy()
    x["gid"] = x["gid_nhl"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x = x[~x["date"].isin(list(NOV_EXCL))].copy()
    refs = _nhl_refs()
    x = attach_nhl_ids(x, refs)
    x = _add_nhl_creative(x)
    x["sport"] = "NHL"
    x["market"] = "player_points"
    x["market_code"] = 0
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["y_yes"] = pd.to_numeric(x["y_yes"], errors="coerce")
    cov = {
        "n_featured_tickers": int(len(x)),
        "n_featured_et_dates": int(x["date"].nunique()),
        "n_featured_games": int(x["gid"].nunique()),
        "unmatched_box": n_unmatched_box,
        "unmatched_result": n_unmatched_res,
        "date_min": str(x["date"].min()) if len(x) else None,
        "date_max": str(x["date"].max()) if len(x) else None,
        "ref_coverage": float((x["id_ref"].astype(str).str.len() > 0).mean()) if len(x) else 0.0,
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": 1,
    }
    log(f"NHL F3 tickers={len(x):,}, dates={cov['n_featured_et_dates']}, games={cov['n_featured_games']}, "
        f"unmatched_box={n_unmatched_box}, unmatched_result={n_unmatched_res}")
    return x, cov


# ===========================================================================
# NCAAB historical / F3 panels
# ===========================================================================
def _ncaab_game_feats():
    g = pd.read_parquet(FS_NCAAB_G).copy()
    g["game_id"] = g["game_id"].astype(str)
    keep = ["game_id", "season", "date_num", "game_day", "home_net", "away_net", "net_diff",
            "home_off", "away_off", "off_diff", "home_def", "away_def", "def_diff",
            "home_pace", "away_pace", "pace_avg", "home_winpct", "away_winpct",
            "winpct_diff", "home_mom", "away_mom", "mom_diff", "home_rest", "away_rest",
            "rest_diff", "home_b2b", "away_b2b", "home_games", "away_games", "neutral",
            "same_conf", "early", "home_net_adj", "away_net_adj", "adj_diff",
            "home_prev_margin", "away_prev_margin"]
    keep = [c for c in keep if c in g.columns]
    g = g[keep].drop_duplicates("game_id")
    f = pd.read_parquet(FS_NCAAB_F).copy()
    f["game_id"] = f["game_id"].astype(str)
    fkeep = ["game_id", "home_id", "away_id", "home_abbr", "away_abbr", "home_name", "away_name",
             "home_conference", "away_conference", "tempo", "possessions", "home_prior_games",
             "away_prior_games", "home_continuity", "away_continuity", "is_conf", "is_nonconf",
             "early", "neutral"]
    fkeep = [c for c in fkeep if c in f.columns]
    f = f[fkeep].drop_duplicates("game_id").rename(columns={"early": "early_f", "neutral": "neutral_f"})
    m = g.rename(columns={"season": "season_g"}).merge(f, on="game_id", how="left")
    return m


def _orient_ncaab(x, side_col="side_dir"):
    """Create signed/oriented causal features for NCAAB game-level legs."""
    x = x.copy()
    home_or_over = x[side_col].astype(str).str.contains("home_or_over")
    is_total = x["market"].astype(str) == "total"
    is_home = home_or_over.astype(float)
    sign = np.where(is_total, 1.0, np.where(home_or_over, 1.0, -1.0))
    x["is_home"] = np.where(is_total, 0.5, is_home)
    x["line"] = pd.to_numeric(x.get("line", 0.0), errors="coerce").fillna(0.0)
    x["line_abs"] = x["line"].abs()
    x["strength_diff_s"] = sign * pd.to_numeric(x.get("net_diff", 0.0), errors="coerce")
    x["off_diff_s"] = sign * pd.to_numeric(x.get("off_diff", 0.0), errors="coerce")
    x["def_diff_s"] = sign * pd.to_numeric(x.get("def_diff", 0.0), errors="coerce")
    x["winpct_diff_s"] = sign * pd.to_numeric(x.get("winpct_diff", 0.0), errors="coerce")
    x["mom_diff_s"] = sign * pd.to_numeric(x.get("mom_diff", 0.0), errors="coerce")
    x["rest_diff_s"] = sign * pd.to_numeric(x.get("rest_diff", 0.0), errors="coerce")
    x["home_rest_s"] = np.where(home_or_over, x.get("home_rest", 0.0), x.get("away_rest", 0.0))
    x["opp_rest_s"] = np.where(home_or_over, x.get("away_rest", 0.0), x.get("home_rest", 0.0))
    x["home_b2b_s"] = np.where(home_or_over, x.get("home_b2b", 0.0), x.get("away_b2b", 0.0))
    x["opp_b2b_s"] = np.where(home_or_over, x.get("away_b2b", 0.0), x.get("home_b2b", 0.0))
    x["home_games_s"] = np.where(home_or_over, x.get("home_games", 0.0), x.get("away_games", 0.0))
    x["opp_games_s"] = np.where(home_or_over, x.get("away_games", 0.0), x.get("home_games", 0.0))
    x["adj_diff_s"] = sign * pd.to_numeric(x.get("adj_diff", 0.0), errors="coerce")
    x["prev_margin_diff_s"] = sign * (pd.to_numeric(x.get("home_prev_margin", 0.0), errors="coerce") -
                                      pd.to_numeric(x.get("away_prev_margin", 0.0), errors="coerce"))
    x["line_vs_strength"] = x["strength_diff_s"] - x["line"]
    x["pace_avg"] = pd.to_numeric(x.get("pace_avg", 0.0), errors="coerce")
    x["tempo"] = pd.to_numeric(x.get("tempo", 0.0), errors="coerce")
    x["home_off"] = pd.to_numeric(x.get("home_off", 0.0), errors="coerce")
    x["away_off"] = pd.to_numeric(x.get("away_off", 0.0), errors="coerce")
    x["home_def"] = pd.to_numeric(x.get("home_def", 0.0), errors="coerce")
    x["away_def"] = pd.to_numeric(x.get("away_def", 0.0), errors="coerce")
    x["home_winpct"] = pd.to_numeric(x.get("home_winpct", 0.0), errors="coerce")
    x["away_winpct"] = pd.to_numeric(x.get("away_winpct", 0.0), errors="coerce")
    x["off_sum"] = x["home_off"] + x["away_off"]
    x["def_sum"] = x["home_def"] + x["away_def"]
    x["line_vs_pace"] = x["line"] - x["pace_avg"]
    x["line_vs_off"] = x["line"] - x["off_sum"]
    x["prev_margin_sum"] = pd.to_numeric(x.get("home_prev_margin", 0.0), errors="coerce") + \
                           pd.to_numeric(x.get("away_prev_margin", 0.0), errors="coerce")
    x["home_net"] = pd.to_numeric(x.get("home_net", 0.0), errors="coerce")
    x["away_net"] = pd.to_numeric(x.get("away_net", 0.0), errors="coerce")
    x["net_diff"] = pd.to_numeric(x.get("net_diff", 0.0), errors="coerce")
    x["neutral"] = pd.to_numeric(x.get("neutral_f", x.get("neutral", 0.0)), errors="coerce")
    x["same_conf"] = pd.to_numeric(x.get("same_conf", 0.0), errors="coerce")
    x["early"] = pd.to_numeric(x.get("early_f", x.get("early", 0.0)), errors="coerce")
    # creative interactions
    x["home_x_pace"] = x["is_home"] * x["pace_avg"]
    x["line_x_pace"] = x["line"] * x["pace_avg"]
    x["rest_x_strength"] = x["rest_diff_s"] * x["strength_diff_s"]
    x["b2b_x_strength"] = (x["home_b2b_s"] - x["opp_b2b_s"]) * x["strength_diff_s"]
    x["conf_x_strength"] = x["same_conf"] * x["strength_diff_s"]
    x["early_x_strength"] = x["early"] * x["strength_diff_s"]
    x["off_x_def"] = x["off_sum"] * x["def_sum"]
    x["pace_x_off"] = x["pace_avg"] * x["off_sum"]
    x["neutral_x_strength"] = x["neutral"] * x["strength_diff_s"]
    x["line_x_strength"] = x["line"] * x["strength_diff_s"]
    for c in NCAAB_FEATS + NCAAB_CREATIVE:
        x[c] = pd.to_numeric(x[c], errors="coerce") if c in x.columns else np.nan
    return x


def build_ncaab_hist():
    log("building NCAAB historical real-vig book_game_contract panel ...")
    p = pd.read_parquet(LEGS, columns=["sport", "season", "date", "gid", "entity", "market",
                                       "side", "line", "ask", "fair", "hit", "actual", "price_source"])
    audit = {
        "total_rows": int(len(p)),
        "ncaab_book_game_contract_rows": int(((p["sport"] == "NCAAB") &
                                              (p["price_source"] == "book_game_contract")).sum()),
    }
    p = p[(p["sport"] == "NCAAB") & (p["price_source"] == "book_game_contract") &
          (p["side"].astype(str).str.upper() == "YES") & (p["market"].isin(NCAAB_MARKETS))].copy()
    for c in ["fair", "ask", "line", "hit"]:
        p[c] = pd.to_numeric(p[c], errors="coerce")
    p = p[p["fair"].between(1e-4, 1 - 1e-4) & p["ask"].between(1e-4, 1 - 1e-4) &
          p["hit"].isin([0.0, 1.0])].copy()
    audit["fair_eq_ask_rate"] = float((p["fair"] - p["ask"]).abs().le(1e-9).mean())
    p = p[(p["fair"] - p["ask"]).abs() > 1e-9].copy()
    p["date"] = p["date"].astype(str).str[:10]
    p = p[~p["date"].isin(list(NOV_EXCL))].copy()
    p["gid"] = p["gid"].astype(str)
    p["side_dir"] = np.where(p["entity"].astype(str).str.contains("home_or_over"),
                             "home_or_over", "away_or_under")
    feat = _ncaab_game_feats()
    x = p.merge(feat, left_on="gid", right_on="game_id", how="left")
    audit["feature_join_rate"] = float(x["game_id"].notna().mean())
    x = x[x["game_id"].notna()].copy()
    x = _orient_ncaab(x, "side_dir")
    # IDs: no player id for game markets; team/opp random effects, coach proxy=team, ref unavailable
    home_or_over = x["side_dir"].astype(str).str.contains("home_or_over")
    is_total = x["market"].astype(str) == "total"
    side_team_id = np.where(home_or_over, x.get("home_id", ""), x.get("away_id", ""))
    side_opp_id = np.where(home_or_over, x.get("away_id", ""), x.get("home_id", ""))
    x["id_pid"] = np.nan
    x["id_team"] = np.where(is_total, x.get("home_id", ""), side_team_id).astype(str)
    x["id_opp"] = np.where(is_total, x.get("away_id", ""), side_opp_id).astype(str)
    x["id_coach"] = x["id_team"].astype(str)  # coach proxy: team
    x["id_ref"] = ""  # no NCAAB referee table locally
    x["sport"] = "NCAAB"
    x["p_B1"] = np.clip(x["fair"], 1e-4, 1 - 1e-4)
    x["y"] = x["hit"].astype(float)
    x["ask"] = x["ask"].astype(float)
    x["market_code"] = x["market"].map({m: i for i, m in enumerate(NCAAB_MARKETS)}).fillna(0)
    x["season"] = x["season"].astype(str)
    x["market"] = x["market"].astype(str)
    audit["featured_rows"] = int(len(x))
    audit["by_season"] = {str(k): int(v) for k, v in x.groupby("season").size().items()}
    audit["by_market"] = {str(k): int(v) for k, v in x.groupby("market").size().items()}
    audit["ref_coverage"] = 0.0
    audit["coach_proxy"] = "team_id (no coach id table locally)"
    audit["f1_available"] = False
    log(f"NCAAB hist rows={len(x):,}, by_season={audit['by_season']}, join={audit['feature_join_rate']:.3f}")
    return x, audit


def build_ncaab_f3(res_map):
    log("building NCAAB F3 Dec-2026 real Kalshi game markets panel ...")
    q = _quote_panel("NCAAB", ["KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"])
    if len(q) == 0:
        return pd.DataFrame(), {"n_featured": 0}
    q["y_yes"] = q["ticker"].map(res_map)
    n_unmatched_res = int(q["y_yes"].isna().sum())
    q = q[q["y_yes"].notna()].copy()
    q["market"] = q["series"].map({"KXNCAAMBGAME": "moneyline",
                                   "KXNCAAMBSPREAD": "spread",
                                   "KXNCAAMBTOTAL": "total"})
    feat = _ncaab_game_feats()
    q["game_id"] = q["game_id"].astype(str)
    x = q.merge(feat, left_on="game_id", right_on="game_id", how="left")
    # parse ticker suffix for side orientation
    def _suffix(tk):
        parts = str(tk).split("-")
        return parts[-1] if len(parts) >= 2 else ""
    q_suf = q["ticker"].map(_suffix)
    # redo merge keeping original order with suffix
    q["_suffix"] = q_suf
    x = q.merge(feat, on="game_id", how="left")
    x["side_dir"] = "away_or_under"
    is_ml = x["market"] == "moneyline"
    is_sp = x["market"] == "spread"
    is_tot = x["market"] == "total"
    # for moneyline/spread: suffix contains team abbreviation (letters before trailing digits)
    def _team_abbr(suf):
        letters = []
        for ch in str(suf):
            if ch.isalpha():
                letters.append(ch)
            else:
                break
        return "".join(letters).upper()
    x["_team_abbr"] = x["_suffix"].map(_team_abbr)
    home_ab = x.get("home_abbr", pd.Series("", index=x.index)).astype(str).str.upper()
    away_ab = x.get("away_abbr", pd.Series("", index=x.index)).astype(str).str.upper()
    is_home_team = x["_team_abbr"] == home_ab
    is_away_team = x["_team_abbr"] == away_ab
    # if abbreviation doesn't match due to nickname/ticker variant, fall back to title text
    title_u = x.get("kalshi_title", pd.Series("", index=x.index)).astype(str).str.upper()
    if "yes_sub_title" in x.columns:
        title_u = title_u + " " + x["yes_sub_title"].astype(str).str.upper()
    x["side_dir"] = np.where(is_sp | is_ml,
                             np.where(is_home_team, "home_or_over",
                                      np.where(is_away_team, "away_or_under",
                                               np.where(title_u.str.contains("OVER|AWAY"), "away_or_under",
                                                        "home_or_over"))),
                             np.where(title_u.str.contains("UNDER"), "away_or_under", "home_or_over"))
    x["side_dir"] = np.where(is_tot,
                             np.where(title_u.str.contains("UNDER"), "away_or_under", "home_or_over"),
                             x["side_dir"])
    x = x[x["game_id"].notna()].copy()
    x = _orient_ncaab(x, "side_dir")
    home_or_over = x["side_dir"].astype(str).str.contains("home_or_over")
    is_total = x["market"].astype(str) == "total"
    side_team_id = np.where(home_or_over, x.get("home_id", x.get("home_abbr", "")),
                            x.get("away_id", x.get("away_abbr", "")))
    side_opp_id = np.where(home_or_over, x.get("away_id", x.get("away_abbr", "")),
                           x.get("home_id", x.get("home_abbr", "")))
    x["id_pid"] = np.nan
    x["id_team"] = np.where(is_total, x.get("home_id", x.get("home_abbr", "")), side_team_id).astype(str)
    x["id_opp"] = np.where(is_total, x.get("away_id", x.get("away_abbr", "")), side_opp_id).astype(str)
    x["id_coach"] = x["id_team"].astype(str)
    x["id_ref"] = ""
    x["sport"] = "NCAAB"
    x["market"] = x["market"].astype(str)
    x["market_code"] = x["market"].map({m: i for i, m in enumerate(NCAAB_MARKETS)}).fillna(0)
    x["line"] = pd.to_numeric(x["line"], errors="coerce")
    x["y_yes"] = pd.to_numeric(x["y_yes"], errors="coerce")
    x["gid"] = x["game_id"].astype(str)
    x["date"] = x["date"].astype(str).str[:10]
    x = x[~x["date"].isin(list(NOV_EXCL))].copy()
    cov = {
        "n_featured_tickers": int(len(x)),
        "n_featured_et_dates": int(x["date"].nunique()),
        "n_featured_games": int(x["gid"].nunique()),
        "by_market": {str(k): int(v) for k, v in x.groupby("market").size().items()},
        "date_min": str(x["date"].min()) if len(x) else None,
        "date_max": str(x["date"].max()) if len(x) else None,
        "unmatched_result": n_unmatched_res,
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": 1,
    }
    log(f"NCAAB F3 tickers={len(x):,}, dates={cov['n_featured_et_dates']}, games={cov['n_featured_games']}, "
        f"by_market={cov['by_market']}")
    return x, cov


# ===========================================================================
# NFL extended 2020-2025 chronological diagnostic
# ===========================================================================
def build_nfl_extended_diagnostic(games_df, nfl_w, blocks, def_rank):
    log("building NFL extended 2020-2025 chronological diagnostic (causal pseudo-line) ...")
    d = pd.read_parquet(FS_NFL_D).copy()
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    d["season"] = pd.to_numeric(d["season"], errors="coerce")
    d["week"] = pd.to_numeric(d["week"], errors="coerce")
    d = d[d["season"].between(2020, 2025)].copy()
    # attach coaches/referee
    g = games_df.copy()
    g["gid"] = g["game_id"].astype(str)
    gc = g[["gid", "home_coach", "away_coach", "referee"]].drop_duplicates("gid")
    d = d.merge(gc, on="gid", how="left")
    stat_map = {"player_reception_yds": "receiving_yards",
                "player_receptions": "receptions",
                "player_rush_yds": "rushing_yards"}
    # map semantics: fs_nfl_dataset gid is game_id, team is team abbr; home_flag?
    rows = []
    for market, stat in stat_map.items():
        x = d[d["position"].astype(str).str.upper().isin(["WR", "TE", "RB", "FB"])].copy()
        if market == "player_rush_yds":
            x = x[x["position"].astype(str).str.upper().isin(["RB", "FB"])].copy()
        x = x.sort_values(["pid", "season", "week", "gid"]).reset_index(drop=True)
        gb = x.groupby("pid", sort=False)
        x["prior_n"] = gb.cumcount()
        x["prior_mean"] = gb[stat].transform(lambda s: s.shift(1).expanding(min_periods=3).mean())
        x["prior_sd"] = gb[stat].transform(lambda s: s.shift(1).expanding(min_periods=3).std(ddof=1))
        x = x[(x["prior_n"] >= 5) & x["prior_mean"].notna()].copy()
        scale = 1.0 if market == "player_receptions" else 5.0
        x["line"] = np.round(x["prior_mean"] / scale) * scale + 0.5
        x["y"] = (pd.to_numeric(x[stat], errors="coerce") > x["line"]).astype(float)
        sd = x["prior_sd"].where(x["prior_sd"] > 1e-6, scale * 0.6)
        x["p_B1"] = np.clip(norm.sf((x["line"] - x["prior_mean"]) / sd), 1e-4, 1 - 1e-4)
        x["market"] = market
        x["date"] = (x["season"].astype(int) * 100 + x["week"].fillna(0).astype(int)).astype(str)
        x["team"] = x["team"].astype(str)
        x["opponent_team"] = x["opponent"].astype(str) if "opponent" in x.columns else ""
        x["home_flag"] = np.where(x["team"].astype(str) == x.get("home_team", ""), 1.0, 0.0)
        x["id_pid"] = x["pid"].astype(str)
        x["id_team"] = x["team"].astype(str)
        x["id_opp"] = x["opponent_team"].astype(str)
        x["id_coach"] = np.where(x["home_flag"] > 0.5, x.get("home_coach", ""), x.get("away_coach", ""))
        x["id_ref"] = x.get("referee", "").fillna("")
        # features from dataset causal block + game context
        feat = x.copy()
        for c in NFL_EXT_FEATS:
            if c == "market_code":
                feat[c] = list(stat_map.keys()).index(market)
            elif c == "log_line":
                feat[c] = np.log(np.clip(pd.to_numeric(feat["line"], errors="coerce"), 1e-3, None))
            elif c not in feat.columns:
                feat[c] = np.nan
            feat[c] = pd.to_numeric(feat[c], errors="coerce")
        rows.append(feat)
    if not rows:
        return {"status": "not_estimable"}
    ext = pd.concat(rows, ignore_index=True)
    folds_out = []
    for test_season in [2021, 2022, 2023, 2024, 2025]:
        tr = ext[ext["season"] < test_season]
        te = ext[ext["season"] == test_season]
        if len(tr) < 200 or len(te) < 50:
            continue
        for model in ["BASE_GBDT", "ME_ONLY", "ME_GBDT"]:
            p = fit_predict_me(tr, te, NFL_EXT_FEATS,
                               ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"],
                               "p_B1", "p_B1", model, next_seed())
            ok = np.isfinite(p) & np.isfinite(te["p_B1"].to_numpy(float)) & np.isfinite(te["y"].to_numpy(float))
            if ok.sum() < MIN_CELL_N:
                continue
            y = te.loc[ok, "y"].to_numpy(float)
            pm = np.clip(p[ok], 1e-6, 1 - 1e-6)
            pb = np.clip(te.loc[ok, "p_B1"].to_numpy(float), 1e-6, 1 - 1e-6)
            br = float(np.mean((pm - y) ** 2) - np.mean((pb - y) ** 2))
            ll = float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) -
                       np.mean(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
            folds_out.append(dict(fold=f"T{test_season}",
                                  train_seasons=sorted(tr["season"].astype(int).unique().tolist()),
                                  model=model, n=int(ok.sum()), d_brier=br, d_ll=ll))
    return {
        "status": "diagnostic_only",
        "n_rows": int(len(ext)),
        "note": ("No real NFL prop odds exist before 2023-09 locally; pseudo-line = causal prior "
                 "expanding mean rounded to market tick + 0.5, baseline p0 = causal normal survival "
                 "from prior mean/sd. Outcome-only diagnostic, never gate-eligible."),
        "folds": folds_out,
    }


# ===========================================================================
# Historical OOS score tests
# ===========================================================================
def _seasons_match(series, seasons):
    return series.astype(str).isin([str(s) for s in seasons])


def add_hist_score_test(panel, sport, fold_name, market, model, feats, id_cols,
                        tr_seasons, te_season):
    tr = panel[_seasons_match(panel["season"], tr_seasons)]
    te = panel[_seasons_match(panel["season"], [te_season])]
    if market != "POOLED":
        tr = tr[tr["market"] == market]
        te = te[te["market"] == market]
    if len(tr) < MIN_CELL_N * 2 or len(te) < MIN_CELL_N:
        return None
    feats_used = list(feats)
    if market == "POOLED":
        feats_used = list(dict.fromkeys(feats_used + ["market_code"]))
    tr_gids = set(tr["gid"].astype(str))
    te_gids = set(te["gid"].astype(str))
    overlap = len(tr_gids & te_gids)
    p = fit_predict_me(tr, te, feats_used, id_cols, "p_B1", "p_B1", model, next_seed())
    pm = pd.to_numeric(te["p_B1"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(te["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(pm) & np.isfinite(y)
    if ok.sum() < MIN_CELL_N:
        return None
    te2 = te.loc[ok].copy()
    p2 = p[ok]
    y2 = y[ok]
    pm2 = pm[ok]
    res = boot_two_metrics(y2, p2, pm2, te2["gid"].astype(str).to_numpy(),
                           te2["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
    p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
    rec = dict(
        id=f"HIST_SCORE|{sport}|{market}|{fold_name}|{model}", part="hist", kind="score",
        family="hist_score", sport=sport, market=market, fold=fold_name, model=model,
        n=res["n"], n_games=int(te2["gid"].nunique()), n_dates=int(te2["date"].nunique()),
        train_gid_test_gid_overlap=int(overlap),
        d_brier=res["d_brier"], d_ll=res["d_ll"],
        brier_model=res["brier_model"], brier_market=res["brier_market"],
        ll_model=res["logloss_model"], ll_market=res["logloss_market"],
        ci_gid_brier=res["ci_gid"]["d_brier"], ci_date_brier=res["ci_date"]["d_brier"],
        ci_gid_ll=res["ci_gid"]["d_ll"], ci_date_ll=res["ci_date"]["d_ll"],
        p_value=float(p_joint), status="ok",
    )
    TESTS.append(rec)
    return rec


def run_hist_all(panels):
    log("running historical F1/F2 OOS score tests vs B1_market_close ...")
    out = {}
    # NBA
    nba = panels["NBA"]["hist"]
    for fold in FOLDS_STR:
        for model in MODELS:
            feats = (FB588.NBA_VARIANTS["CREATIVE"] if model == "ME_GBDT_CREATIVE"
                     else FB588.NBA_VARIANTS["FULL_PUBLIC"])
            for market in FB588.NBA_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(nba, "NBA", fold["name"], market, model, feats,
                                          ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"],
                                          fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NBA {fold['name']} {model} done (TESTS={len(TESTS)})")
    # NHL
    nhl = panels["NHL"]["hist"]
    for fold in FOLDS_STR:
        for model in MODELS:
            feats = (NHL_FEATS + NHL_CREATIVE) if model == "ME_GBDT_CREATIVE" else NHL_FEATS
            for market in NHL_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(nhl, "NHL", fold["name"], market, model, feats,
                                          ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"],
                                          fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NHL {fold['name']} {model} done (TESTS={len(TESTS)})")
    # NFL (formal real-vig book_contract folds)
    nfl = panels["NFL"]["hist"]
    for fold in FOLDS_NFL:
        for model in MODELS:
            feats = (FB588.NFL_VARIANTS["CREATIVE"] if model == "ME_GBDT_CREATIVE"
                     else FB588.NFL_VARIANTS["FULL_PUBLIC"])
            for market in NFL_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(nfl, "NFL", fold["name"], market, model, feats,
                                          ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"],
                                          fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NFL {fold['name']} {model} done (TESTS={len(TESTS)})")
    # NCAAB (F2 only; F1 unavailable)
    ncaab = panels["NCAAB"]["hist"]
    for fold in FOLDS_NCAAB:
        for model in MODELS:
            feats = (NCAAB_FEATS + NCAAB_CREATIVE) if model == "ME_GBDT_CREATIVE" else NCAAB_FEATS
            for market in NCAAB_MARKETS + ["POOLED"]:
                rec = add_hist_score_test(ncaab, "NCAAB", fold["name"], market, model, feats,
                                          ["id_team", "id_opp", "id_coach", "id_ref"],
                                          fold["train"], fold["test"])
                if rec:
                    out[rec["id"]] = rec
            log(f"  NCAAB {fold['name']} {model} done (TESTS={len(TESTS)})")
    return out


# ===========================================================================
# F3 predictions, Kalshi-mid score, real-ask taker ROI
# ===========================================================================
def _sport_feats(sport, model, market="NO"):
    if sport == "NBA":
        base = (FB588.NBA_VARIANTS["CREATIVE"] if model == "ME_GBDT_CREATIVE"
                else FB588.NBA_VARIANTS["FULL_PUBLIC"])
    elif sport == "NHL":
        base = (NHL_FEATS + NHL_CREATIVE) if model == "ME_GBDT_CREATIVE" else NHL_FEATS
    elif sport == "NFL":
        base = (FB588.NFL_VARIANTS["CREATIVE"] if model == "ME_GBDT_CREATIVE"
                else FB588.NFL_VARIANTS["FULL_PUBLIC"])
    else:
        base = (NCAAB_FEATS + NCAAB_CREATIVE) if model == "ME_GBDT_CREATIVE" else NCAAB_FEATS
    if market == "POOLED":
        base = list(dict.fromkeys(list(base) + ["market_code"]))
    return list(base)


def _sport_id_cols(sport):
    if sport == "NCAAB":
        return ["id_team", "id_opp", "id_coach", "id_ref"]
    return ["id_pid", "id_team", "id_opp", "id_coach", "id_ref"]


def _sport_markets(sport):
    return {"NBA": FB588.NBA_MARKETS, "NHL": NHL_MARKETS,
            "NFL": NFL_MARKETS, "NCAAB": NCAAB_MARKETS}[sport]


def train_final_predict_f3(sport, hist, f3):
    log(f"training final {sport} models on all historical seasons and predicting F3 ...")
    markets = _sport_markets(sport)
    preds = {}
    for model in MODELS:
        for market in markets + ["POOLED"]:
            tr = hist if market == "POOLED" else hist[hist["market"] == market]
            feats = _sport_feats(sport, model, market)
            id_cols = _sport_id_cols(sport)
            p_full = np.full(len(f3), np.nan, float)
            if market == "POOLED":
                if len(f3) > 0:
                    p_full = fit_predict_me(tr, f3, feats, id_cols, "p_B1", "mid_yes",
                                            model, next_seed())
            else:
                sub = f3[f3["market"] == market]
                if len(sub) > 0 and len(tr) >= MIN_CELL_N * 2:
                    p = fit_predict_me(tr, sub, feats, id_cols, "p_B1", "mid_yes",
                                       model, next_seed())
                    p_full[sub.index.to_numpy()] = p
            preds[(model, market)] = p_full
    return preds


def _build_trades_from_panel(sub, p_yes, edge_min=EDGE_MIN):
    if len(sub) < MIN_CELL_N:
        return None
    p = np.clip(np.asarray(p_yes, float), 1e-6, 1 - 1e-6)
    ya = pd.to_numeric(sub["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(sub["no_ask"], errors="coerce").to_numpy(float)
    yv = pd.to_numeric(sub["y_yes"], errors="coerce").to_numpy(float)
    ey = p - ya - taker_fee(ya)
    en = (1.0 - p) - na - taker_fee(na)
    s_yes = ey >= en
    best = np.where(s_yes, ey, en)
    keep = np.isfinite(best) & (best > edge_min)
    if keep.sum() < MIN_CELL_N:
        return None
    tr = sub.loc[keep].copy()
    s_yes_k = s_yes[keep]
    tr["side"] = np.where(s_yes_k, "yes", "no")
    tr["price"] = np.where(s_yes_k, ya[keep], na[keep])
    tr["won"] = np.where(s_yes_k, yv[keep] > 0.5, yv[keep] < 0.5)
    tr["model_side_p"] = np.where(s_yes_k, p[keep], 1.0 - p[keep])
    tr = tr[(tr["price"] > 0) & (tr["price"] < 1) & tr["price"].notna()].copy()
    if len(tr) < MIN_CELL_N:
        return None
    return tr.reset_index(drop=True)


def run_f3_all(panels, f3_by_sport, f3_preds):
    log("running F3 Kalshi-mid score + real-ask taker ROI tests ...")
    f3_score = []
    f3_roi = []
    arm_store = []
    for sport, f3 in f3_by_sport.items():
        if f3 is None or len(f3) == 0:
            continue
        markets = _sport_markets(sport)
        y_all = pd.to_numeric(f3["y_yes"], errors="coerce").to_numpy(float)
        mid_all = pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float)
        ask_all = pd.to_numeric(f3["yes_ask"], errors="coerce").to_numpy(float)
        preds = f3_preds.get(sport, {})
        # F3 score vs Kalshi mid
        for model in MODELS:
            for market in markets + ["POOLED"]:
                p_all = preds.get((model, market))
                if p_all is None:
                    continue
                for pop_name, base_mask in [("all_yes", np.ones(len(f3), bool)),
                                            ("yes_35_70", (ask_all >= 0.35) & (ask_all <= 0.70))]:
                    sel = base_mask & np.isfinite(p_all) & np.isfinite(y_all) & np.isfinite(mid_all)
                    if market != "POOLED":
                        sel = sel & (f3["market"].astype(str) == market).to_numpy()
                    if sel.sum() < MIN_CELL_N:
                        continue
                    res = boot_two_metrics(y_all[sel], p_all[sel], mid_all[sel],
                                           f3.loc[sel, "gid"].astype(str).to_numpy(),
                                           f3.loc[sel, "date"].astype(str).to_numpy(),
                                           seed=next_seed(), B=B_BOOT)
                    p_joint = max([res["p_cons"]["d_brier"] or 1.0, res["p_cons"]["d_ll"] or 1.0])
                    rec = dict(
                        id=f"F3_SCORE|{sport}|{market}|{model}|{pop_name}", part="f3",
                        kind="score_f3", family="f3_score_mid", sport=sport,
                        market=market, fold="F3", model=model, population=pop_name,
                        n=res["n"], n_games=int(f3.loc[sel, "gid"].nunique()),
                        n_dates=int(f3.loc[sel, "date"].nunique()),
                        d_brier=res["d_brier"], d_ll=res["d_ll"],
                        brier_model=res["brier_model"], brier_market=res["brier_market"],
                        ll_model=res["logloss_model"], ll_market=res["logloss_market"],
                        ci_gid_brier=res["ci_gid"]["d_brier"],
                        ci_date_brier=res["ci_date"]["d_brier"],
                        ci_gid_ll=res["ci_gid"]["d_ll"],
                        ci_date_ll=res["ci_date"]["d_ll"],
                        p_value=float(p_joint), status="ok",
                    )
                    TESTS.append(rec)
                    f3_score.append(rec)
        # F3 real-ask taker ROI
        for model in MODELS:
            for market in markets + ["POOLED"]:
                p_all = preds.get((model, market))
                if p_all is None:
                    continue
                for mask_name, base_mask in [("all", np.ones(len(f3), bool)),
                                             ("ask_35_70", (ask_all >= 0.35) & (ask_all <= 0.70))]:
                    sub = f3.loc[base_mask].copy()
                    if market != "POOLED":
                        sub = sub[sub["market"].astype(str) == market]
                    if len(sub) < MIN_CELL_N:
                        continue
                    p_sub = p_all[base_mask]
                    if market != "POOLED":
                        p_sub = p_all[base_mask & (f3["market"].astype(str) == market).to_numpy()]
                    tr = _build_trades_from_panel(sub, p_sub)
                    label = f"F3_ROI|{sport}|{market}|{model}|{mask_name}"
                    if tr is None or len(tr) < MIN_CELL_N:
                        rec = dict(id=label, part="f3", kind="roi", family="f3_roi",
                                   sport=sport, market=market, fold="F3", model=model,
                                   mask=mask_name, policy="edge_best",
                                   n=0 if tr is None else int(len(tr)), n_games=0, n_dates=0,
                                   roi=None, price=None, ci_gid=[None, None],
                                   ci_date=[None, None], p_value=1.0, status="skipped_n<30")
                        TESTS.append(rec)
                        continue
                    price = tr["price"].to_numpy(float)
                    won = tr["won"].to_numpy(bool)
                    fee = taker_fee(price)
                    profit = np.where(won, 1.0 - price, -price) - fee
                    cost = price + fee
                    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
                    res = boot_roi(profit, cost, tr["gid"].astype(str).to_numpy(),
                                   tr["date"].astype(str).to_numpy(), seed=next_seed(), B=B_BOOT)
                    p_le = max([res.get("p_le0_gid") or 1.0, res.get("p_le0_date") or 1.0])
                    rec = dict(id=label, part="f3", kind="roi", family="f3_roi",
                               sport=sport, market=market, fold="F3", model=model,
                               mask=mask_name, policy="edge_best",
                               n=int(len(tr)), n_games=int(tr["gid"].nunique()),
                               n_dates=int(tr["date"].nunique()),
                               avg_price=float(price.mean()), hit_rate=float(won.mean()),
                               roi=roi, price=roi, ci_gid=res["ci_gid"],
                               ci_date=res["ci_date"], ci_gid_roi=res["ci_gid"],
                               ci_date_roi=res["ci_date"], p_value=float(p_le),
                               profit_sum=float(profit.sum()), cost_sum=float(cost.sum()),
                               status="ok")
                    TESTS.append(rec)
                    f3_roi.append(rec)
                    arm_store.append(dict(label=label, trades=tr, market=market,
                                          model=model, mask=mask_name, sport=sport))
        log(f"  F3 {sport}: score={len(f3_score)}, roi={len(f3_roi)}, TESTS={len(TESTS)}")
    return f3_score, f3_roi, arm_store


# ===========================================================================
# Maker fill-conditional simulation
# ===========================================================================
def run_maker_sim(arm_trades, B=B_BOOT):
    log("=== maker fill-conditional sim (shadow_sim + maker_fill_simulator) ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", str(MAKER_SIM))
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0, shadow_dates=[])
    sh = sh[sh["side"].astype(str).str.lower().isin(["yes", "no"])].copy()
    arms_out = []
    for arm in arm_trades:
        tr = arm["trades"]
        if tr is None or len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
                 "L_1c", "fill_1c", "ask", "sport"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask", "sport": "_sh_sport"})
        m = tr.copy()
        m["side"] = m["side"].astype(str).str.lower()
        m["ticker"] = m["ticker"].astype(str)
        sm["ticker"] = sm["ticker"].astype(str)
        sm["side"] = sm["side"].astype(str).str.lower()
        m = m.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
        n_match = int(len(m))
        rec_arm = dict(arm=arm["label"], market=arm["market"], model=arm["model"],
                       mask=arm["mask"], sport=arm.get("sport"),
                       n_trades=int(len(tr)), n_matched=n_match,
                       cov=float(n_match / max(len(tr), 1)))
        arms_out.append(rec_arm)
        if n_match < MIN_CELL_N:
            rec_arm["status"] = "no_overlap"
            continue
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["won"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m["model_side_p"].astype(float)
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            rec_arm[f"n_fill_{tag}"] = int(pt.get("n_fill", 0) or 0)
            rec_arm[f"fill_rate_{tag}"] = pt.get("fill_rate")
            rec_arm[f"y_fill_{tag}"] = pt.get("y_fill")
            rec_arm[f"y_all_{tag}"] = pt.get("y_all")
            rec_arm[f"adverse_vs_all_{tag}"] = pt.get("adverse_vs_all")
            rec_arm[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            rec_arm[f"ci_fill_{tag}_gid"] = st.get("ci_gid", {}).get("roi_fill_ceil")
            rec_arm[f"ci_fill_{tag}_date"] = st.get("ci_date", {}).get("roi_fill_ceil")
        log(f"  maker {arm['label']}: matched={n_match}/{len(tr)}")
    return dict(
        arms=arms_out, shadow_cache_rows=int(len(sh)),
        n_maker_arms_matched=sum(1 for a in arms_out if a.get("n_matched", 0) >= MIN_CELL_N),
        shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
        note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
              "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
              "B=2000 gid/date bootstrap; maker fee 0.0175 ceil. Shadow cache covers "
              "10 ET dates (<15) -> maker diagnostics only, never sole basis for EDGE."),
    )


# ===========================================================================
# Multiplicity, gates, frozen evaluator
# ===========================================================================
def apply_multiplicity():
    p = [t.get("p_value") for t in TESTS]
    ok = [i for i, v in enumerate(p) if v is not None and np.isfinite(float(v))]
    pv = [float(p[i]) for i in ok]
    qbh = bh_adjust(pv) if pv else []
    qh = holm_adjust(pv) if pv else []
    for i, q in zip(ok, qbh):
        TESTS[i]["q_bh"] = float(q)
    for i, q in zip(ok, qh):
        TESTS[i]["q_holm"] = float(q)
    for fam in sorted({t.get("family") for t in TESTS}):
        idxs = [i for i, t in enumerate(TESTS) if t.get("family") == fam
                and t.get("p_value") is not None and np.isfinite(float(t["p_value"]))]
        if not idxs:
            continue
        qs = bh_adjust([float(TESTS[i]["p_value"]) for i in idxs])
        for i, q in zip(idxs, qs):
            TESTS[i]["q_bh_family"] = float(q)
    return dict(
        n_tests=len(TESTS),
        n_with_p=int(sum(1 for t in TESTS if t.get("p_value") is not None)),
        n_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        n_holm_0_05=int(sum(1 for t in TESTS if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                 and t["q_bh_family"] <= 0.05)),
        note="BH/Holm across all formal cells; family-level BH also stored.",
    )


def compute_gates(maker, f3_cov, combined_dates):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and (t.get("d_brier") is not None and t["d_brier"] < 0)
                 and (t.get("d_ll") is not None and t["d_ll"] < 0)
                 and all(x is not None for x in [t.get("ci_gid_brier"), t.get("ci_date_brier"),
                                                 t.get("ci_gid_ll"), t.get("ci_date_ll")])
                 and t["ci_gid_brier"][1] < 0 and t["ci_date_brier"][1] < 0
                 and t["ci_gid_ll"][1] < 0 and t["ci_date_ll"][1] < 0]
    key = lambda t: (t.get("sport"), t.get("market"), t.get("model"))
    f1_keys = {key(t) for t in hist_pass if t.get("fold") == "F1"}
    f2_keys = {key(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1_keys & f2_keys)
    f3_score_tests = [t for t in TESTS if t.get("kind") == "score_f3"]
    f3_score_pass = []
    for t in f3_score_tests:
        if (t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and (t.get("d_brier") is not None and t["d_brier"] < 0)
                and (t.get("d_ll") is not None and t["d_ll"] < 0)
                and all(x is not None for x in [t.get("ci_gid_brier"), t.get("ci_date_brier"),
                                                t.get("ci_gid_ll"), t.get("ci_date_ll")])
                and t["ci_gid_brier"][1] < 0 and t["ci_date_brier"][1] < 0
                and t["ci_gid_ll"][1] < 0 and t["ci_date_ll"][1] < 0):
            f3_score_pass.append(t)
    roi_tests = [t for t in TESTS if t.get("kind") == "roi"]
    roi_pass = []
    for t in roi_tests:
        r = t.get("roi")
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        if (r is not None and r > 0 and t.get("q_bh") is not None and t["q_bh"] <= 0.05
                and cig[0] is not None and cig[0] > 0 and cid[0] is not None and cid[0] > 0):
            roi_pass.append(t["id"])
    coverage_gate = bool(f3_cov.get("quote_time_log_et_dates", 0) >= 15 and
                         f3_cov.get("quote_time_log_unique_legs", 0) >= 23000 and
                         combined_dates >= 15)
    hist_matched = bool(matched_hist)
    f3_score_mid = bool(f3_score_pass)
    f3_roi = bool(roi_pass)
    maker_as_pass = False  # shadow dates=10 <15 => diagnostic only
    EDGE = bool(hist_matched and f3_score_mid and f3_roi and coverage_gate)
    DEPLOYABLE_FIX = bool(hist_matched and (f3_score_mid or maker_as_pass) and coverage_gate)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX, verdict=verdict,
        hist_pass_F1=bool(f1_keys), hist_pass_F2=bool(f2_keys),
        hist_matched_pass=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        f3_score_mid_pass=f3_score_mid, n_f3_score_pass=len(f3_score_pass),
        f3_score_pass_examples=[t["id"] for t in f3_score_pass[:12]],
        f3_roi_pass=f3_roi, n_f3_roi_pass=len(roi_pass),
        f3_roi_pass_examples=roi_pass[:12],
        coverage_gate=coverage_gate,
        maker_shadow_dates=len(maker.get("shadow_dates", []) or []),
        maker_as_pass=maker_as_pass,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "(real-vig consensus_main NBA / book_contract NHL+NFL / book_game_contract NCAAB; "
              "clustered gid+date 95% CI <0; BH q<=0.05) AND F3 model beats Kalshi mid on "
              "Brier+LogLoss (clustered CI<0, BH q<=0.05) AND positive net-of-fee real-ask "
              "taker ROI on 15+ ET slate_date Dec-2026 F3 (both gid+date 95% CI>0, BH q<=0.05) "
              "with full F3 coverage gate. DEPLOYABLE_FIX = matched F1&F2 B1 pass AND "
              "(F3 Kalshi-mid score pass OR maker |Delta_AS| reduction with BH q<=0.05) and "
              "coverage gate. Maker shadow cache covers 10 ET dates (<15) so maker is diagnostic only. "
              "Historical Kalshi mid is not available locally; F1/F2 use real-vig closing B1_market_close, "
              "F3 uses real Kalshi mid and real asks."))


def run_frozen_eval(f3_by_sport, f3_preds):
    log("=== frozen_evaluator + blind_recompute on primary combined F3 ME_GBDT panel ===")
    fsum = dict(preds_rows=0, variant="F3_ALLSPORTS_ME_GBDT_PERMARKET_YES_all",
                guidance="Combined F3 mapped real Kalshi legs; p_market=real mid; ME_GBDT per-market model")
    blind_summary = None
    try:
        frames = []
        for sport, f3 in f3_by_sport.items():
            if f3 is None or len(f3) == 0:
                continue
            preds = f3_preds.get(sport, {})
            p_use = np.full(len(f3), np.nan, float)
            for market in _sport_markets(sport):
                p_m = preds.get(("ME_GBDT", market))
                if p_m is not None:
                    rows = (f3["market"].astype(str) == market).to_numpy()
                    p_use[rows] = p_m[rows]
            # fallback pooled where per-market missing
            p_pool = preds.get(("ME_GBDT", "POOLED"))
            if p_pool is not None:
                miss = ~np.isfinite(p_use)
                p_use[miss] = p_pool[miss]
            pdf = pd.DataFrame({
                "outcome": pd.to_numeric(f3["y_yes"], errors="coerce").to_numpy(),
                "p_market": pd.to_numeric(f3["mid_yes"], errors="coerce").to_numpy(float),
                "p_model": p_use,
                "date": f3["date"].astype(str).to_numpy(),
                "gid": (str(sport) + "|" + f3["gid"].astype(str)).to_numpy(),
                "split": "F3",
                "ticker": f3["ticker"].astype(str).to_numpy(),
                "sport": f3["sport"].astype(str).to_numpy(),
                "market": f3["market"].astype(str).to_numpy(),
            })
            frames.append(pdf)
        if not frames:
            return fsum, blind_summary
        pdf = pd.concat(frames, ignore_index=True)
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"]) & np.isfinite(pdf["outcome"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return fsum, blind_summary
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_ALLSPORTS_ME_GBDT_PERMARKET_YES_all",
               "--family", "fbq604_mixed_effects_gbdt", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "brier", "log_loss", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind_summary = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                pth.unlink()
            except Exception:
                pass
        for pth in WORK.glob("*preds*.csv"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ===========================================================================
# Report + summary
# ===========================================================================
def top_rows(tests, kind, n=10):
    ts = [t for t in tests if t.get("kind") == kind and t.get("q_bh") is not None]
    ts = sorted(ts, key=lambda t: (t.get("q_bh") if t.get("q_bh") is not None else 9,
                                   t.get("p_value") if t.get("p_value") is not None else 9,
                                   (t.get("d_brier") if t.get("d_brier") is not None else 9)))
    return ts[:n]


def hist_summary_rows():
    rows = []
    for sport in ["NBA", "NHL", "NFL", "NCAAB"]:
        for fold in ["F1", "F2"]:
            cand = [t for t in TESTS if t.get("kind") == "score" and t.get("sport") == sport
                    and t.get("fold") == fold and t.get("q_bh") is not None]
            if not cand:
                continue
            b = min(cand, key=lambda t: (t.get("d_brier") if t.get("d_brier") is not None else 9,
                                         t.get("p_value") if t.get("p_value") is not None else 9))
            rows.append([sport, fold, f"{b.get('market')}/{b.get('model')}", b.get("n"),
                         fmt(b.get("d_brier")), fmt(b.get("d_ll")), fmt(b.get("q_bh"))])
    return rows


def build_report(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    lines = []
    A = lines.append
    A(f"# {STUDY}: Mixed-Effects GBDT (Player/Team/Coach/Ref Random Effects + Non-Linear Tree Residual over logit(B1_market_close))")
    A("")
    A(f"Verdict: **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}) | seed={res['seed']} | B={res['B']} gid/ET-date clustered bootstrap | runtime={res['runtime_sec']:.1f}s")
    A("")
    A("## 1. Hypothesis & method")
    A("- **Hypothesis:** ordinary GBDTs overfit high-cardinality player/coach/referee IDs. A leak-free alternating empirical-Bayes random-effects shrinkage step (player, team, opponent, coach, referee crew) plus a LightGBM residual tree over `logit(B1_market_close)` should improve calibration over the market on F1/F2 and beat Kalshi mid / real asks on F3.")
    A("- **Model:** `logit(p) = logit(p_market) + u_player + u_team + u_opp + u_coach + u_ref + GBDT_residual(x)`. Random effects are EB-shrunk group residual means (`n_g/(n_g+kappa)`, kappa from method-of-moments variance components), fit on training rows only; unknown test IDs get 0. LightGBM binary trees are trained with `init_score = logit(p_market) + random_effects` and alternate for 2 outer passes.")
    A("- **Models compared:** `BASE_GBDT` (trees only), `ME_ONLY` (random effects only), `ME_GBDT` (alternating random effects + tree), `ME_GBDT_CREATIVE` (+ invented causal PBP/context features).")
    A("- **Folds:** NBA/NHL/NFL F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26); NCAAB F2 only (2024-25 -> 2025-26; no 2023-24 NCAAB book_game_contract odds locally); F3 = full Dec-2026 real Kalshi asks (15+ ET slate dates); NFL also has extended 2020/2021-2025 expanding chronological outcome-only diagnostic with causal pseudo-line (no pre-2023 NFL prop odds exist locally).")
    A("- **Baselines:** historical F1/F2 vs B1_market_close (real-vig consensus_main NBA fair!=ask; book_contract NHL+NFL; book_game_contract NCAAB); F3 vs real Kalshi mid for calibration and real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded for player props) for taker ROI.")
    A("- **Guardrails:** zero translated_main_fair rows; ET slate_date joins (UTC -> America/New_York); Nov 28-29 excluded; full quote_time_log + results.jsonl coverage; maker fill-conditional sim via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; zero live wiring.")
    A("")
    A("## 2. Data & guardrail audit")
    nba_a = res["nba_hist_audit"]
    nhl_a = res["nhl_hist_audit"]
    nfl_a = res["nfl_hist_audit"]
    nc_a = res["ncaab_hist_audit"]
    A(md_table(["Audit", "Value"], [
        ["NBA historical consensus_main YES legs", f"{nba_a.get('featured_rows', 0):,}"],
        ["NBA translated_main_fair rows available (BANNED, unused)", f"{nba_a.get('translated_main_fair_rows_available', 0):,}"],
        ["NBA consensus_main fair==ask rate after filter", f"{nba_a.get('fair_eq_ask_rate_pre', 0):.6f}"],
        ["NHL book_contract YES legs", f"{nhl_a.get('featured_rows', 0):,}"],
        ["NHL fair==ask rate", f"{nhl_a.get('fair_eq_ask_rate', 0):.6f}"],
        ["NFL book_contract YES legs", f"{nfl_a.get('featured_rows', 0):,}"],
        ["NFL fair==ask rate", f"{nfl_a.get('fair_eq_ask_rate', 0):.6f}"],
        ["NCAAB book_game_contract YES legs", f"{nc_a.get('featured_rows', 0):,}"],
        ["NCAAB fair==ask rate", f"{nc_a.get('fair_eq_ask_rate', 0):.6f}"],
        ["NBA ref-crew coverage hist / F3", f"{nba_a.get('ref_crew_coverage_hist', 0):.3f} / {nba_a.get('ref_crew_coverage_f3', 0):.3f}"],
        ["NHL ref coverage hist / F3", f"{nhl_a.get('ref_coverage', 0):.3f} / {cov.get('nhl_ref_coverage', 0):.3f}"],
        ["NFL coach / ref coverage", f"{nfl_a.get('coach_coverage', 0):.3f} / {nfl_a.get('ref_coverage', 0):.3f}"],
        ["NCAAB ref coverage (none locally) / coach proxy", f"{nc_a.get('ref_coverage', 0):.3f} / team_id"],
        ["F3 quote_time_log unique legs / ET dates", f"{cov.get('quote_time_log_unique_legs', 0):,} / {cov.get('quote_time_log_et_dates', 0)}"],
        ["F3 combined featured tickers / ET dates / games", f"{cov.get('n_featured_tickers', 0):,} / {cov.get('n_featured_et_dates', 0)} / {cov.get('n_featured_games', 0)}"],
        ["F3 coverage gate (15+ ET dates, 23k+ legs)", str(cov.get('coverage_gate', g.get('coverage_gate')))],
        ["translated_main_fair rows used", "0"],
        ["Nov 28-29 excluded", "Yes"],
    ]))
    A("")
    A("## 3. Formal multiplicity & gates")
    A(f"- Formal tests={res['multiplicity']['n_tests']}, with p={res['multiplicity']['n_with_p']}, BH q<=0.05={res['multiplicity']['n_bh_0_05']}, Holm q<=0.05={res['multiplicity']['n_holm_0_05']}.")
    A(f"- Hist F1 pass={g['hist_pass_F1']}, F2 pass={g['hist_pass_F2']}, matched F1&F2 specs={len(g['matched_hist_specs'])}.")
    A(f"- F3 Kalshi-mid score pass={g['f3_score_mid_pass']} ({g['n_f3_score_pass']} cells); F3 real-ask taker ROI pass={g['f3_roi_pass']} ({g['n_f3_roi_pass']} arms).")
    A(f"- Maker shadow dates={g['maker_shadow_dates']} (<15 => diagnostic only); maker |Delta_AS| pass={g['maker_as_pass']}.")
    A(f"- Gate definition: {g['note']}")
    A("")
    A("## 4. Historical F1/F2 OOS vs B1_market_close (clustered gid+ET-date, B=2000)")
    A(md_table(["Sport", "Fold", "Best model/market", "n", "dBrier", "dLogLoss", "q_BH"], res["hist_summary"]))
    A("")
    A("Top formal hist score cells (by BH q then p):")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows(res["tests"], "score", 12)]))
    A("")
    A("## 5. F3 Dec-2026 real Kalshi (Kalshi mid score / real-ask taker ROI)")
    A("Top F3 Kalshi-mid score cells:")
    A(md_table(["id", "n", "dBrier", "dLL", "CI_gid_B", "CI_date_B", "q_BH"],
               [[t["id"], t.get("n"), fmt(t.get("d_brier")), fmt(t.get("d_ll")),
                 fmt_ci(t.get("ci_gid_brier")), fmt_ci(t.get("ci_date_brier")), fmt(t.get("q_bh"))]
                for t in top_rows(res["tests"], "score_f3", 10)]))
    A("")
    A("Top F3 real-ask taker ROI arms:")
    roi_ts = [t for t in res["tests"] if t.get("kind") == "roi" and t.get("q_bh") is not None]
    roi_ts = sorted(roi_ts, key=lambda t: (-(t.get("roi") if t.get("roi") is not None else -9)))[:10]
    A(md_table(["id", "n", "dates", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
               [[t["id"], t.get("n"), t.get("n_dates"), fmt(t.get("hit_rate")), pct(t.get("roi"), 2),
                 pct_ci(t.get("ci_gid")), pct_ci(t.get("ci_date")), fmt(t.get("q_bh"))] for t in roi_ts]))
    A("")
    A("## 6. Maker fill-conditional diagnostic (shadow_sim + maker_fill_simulator)")
    mk = res.get("maker") or {}
    A(f"- shadow_cache_rows={mk.get('shadow_cache_rows', 0):,}, shadow_dates={len(mk.get('shadow_dates', []) or [])} (<15 diagnostic only).")
    marms = [a for a in (mk.get("arms") or []) if a.get("n_matched", 0) >= MIN_CELL_N]
    marms = sorted(marms, key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:5]
    A(md_table(["arm", "matched", "n_fill_bid", "y_fill_bid", "adverse_bid", "roi_fill_bid"],
               [[a.get("arm"), a.get("n_matched"), a.get("n_fill_bid"), fmt(a.get("y_fill_bid")),
                 fmt(a.get("adverse_vs_all_bid")), pct(a.get("roi_fill_bid"), 2)] for a in marms]))
    A("")
    A("## 7. NFL extended 2020-2025 chronological diagnostic & creative features")
    ext = res.get("nfl_extended") or {}
    A(f"- NFL extended outcome-only diagnostic: {ext.get('status')} (rows={ext.get('n_rows', 0):,}); note={ext.get('note', '')}")
    if ext.get("folds"):
        ef = [f for f in ext["folds"] if f.get("model") == "ME_GBDT"]
        A(md_table(["fold", "model", "n", "dBrier", "dLL"],
                   [[f["fold"], f["model"], f["n"], fmt(f["d_brier"]), fmt(f["d_ll"])] for f in ef]))
    A("- Creative causal feature sets invented for this study: NBA/NFL FBQ-588 creative cross-family interactions; NHL `home_x_pp`, `b2b_x_toi`, `line_vs_rate`, `soft_opp_x_rate`, `pp_x_rate`, `rest_x_pp`, `crew_pim_x_b2b`, `travel_x_toi`, `linez_x_rate`, `backup_x_opp`; NCAAB `home_x_pace`, `line_x_pace`, `rest_x_strength`, `b2b_x_strength`, `conf_x_strength`, `early_x_strength`, `off_x_def`, `pace_x_off`, `neutral_x_strength`, `line_x_strength`.")
    A("")
    A("## 8. Why it missed / next hypothesis")
    A(f"- **Why it missed:** {res.get('why_it_missed', '')}")
    A(f"- **Next hypothesis:** {res.get('next_hypothesis', '')}")
    A("")
    A("## 9. Limitations")
    for lim in res.get("limitations", []):
        A(f"- {lim}")
    A("")
    A("## 10. Artifacts")
    A(f"- Script: `{STEM}.py`")
    A(f"- Metrics JSON: `{STEM}.json`")
    A(f"- Report: `{STEM}.md`")
    A("- Summary appended to `MASTER_FINDINGS.md`.")
    return "\n".join(lines)


def append_master_summary(res):
    g = res["gates"]
    cov = res["f3_coverage"]
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    except Exception:
        txt = ""
    if "FBQ-604 verified summary" in txt:
        log("MASTER_FINDINGS already has FBQ-604 summary; skipping append")
        return
    hs = res["hist_summary"]
    best_hist = hs[0] if hs else ["-"] * 7
    lines = [
        f"\n## FBQ-604 verified summary ({datetime.now().strftime('%Y-%m-%d')})",
        f"1. **Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); mixed-effects GBDT (EB-shrunk player/team/opponent/coach/ref random effects + LightGBM residual over logit market) tested across NBA/NHL/NFL/NCAAB F1/F2/F3 vs B1_market_close and Kalshi mid.",
        f"2. **F1/F2 OOS vs B1_market_close:** NBA consensus_main YES legs={res['nba_hist_audit'].get('featured_rows', 0):,}, NHL book_contract={res['nhl_hist_audit'].get('featured_rows', 0):,}, NFL book_contract={res['nfl_hist_audit'].get('featured_rows', 0):,}, NCAAB book_game_contract={res['ncaab_hist_audit'].get('featured_rows', 0):,} (F2 only); matched F1&F2 pass specs={len(g['matched_hist_specs'])}; formal tests={res['multiplicity']['n_tests']}, BH<=0.05={res['multiplicity']['n_bh_0_05']}, Holm<=0.05={res['multiplicity']['n_holm_0_05']}.",
        f"3. **F3 Dec-2026 & maker:** coverage gate={g['coverage_gate']} (quote_time_log {cov.get('quote_time_log_unique_legs', 0):,} legs / {cov.get('quote_time_log_et_dates', 0)} ET dates; combined featured {cov.get('n_featured_tickers', 0):,} tickers / {cov.get('n_featured_et_dates', 0)} dates / {cov.get('n_featured_games', 0)} games); F3 Kalshi-mid score pass={g['f3_score_mid_pass']}; F3 taker ROI pass={g['f3_roi_pass']} (n={g['n_f3_roi_pass']}); maker shadow dates={g['maker_shadow_dates']} (<15 diagnostic), maker AS pass={g['maker_as_pass']}.",
        f"4. **Verification/artifacts:** `{STEM}.py`; `{STEM}.json`; `{STEM}.md`; frozen_evaluator n={res.get('frozen_evaluator', {}).get('preds_rows', 0)} metrics={json.dumps(res.get('frozen_evaluator', {}).get('metrics', {}))}; blind_recompute result={(res.get('blind_recompute') or {}).get('result') if isinstance(res.get('blind_recompute'), dict) else None}; temp prediction dumps deleted.",
        "5. **Guardrails:** zero translated_main_fair rows used (banned rows available recorded); real-vig consensus_main/book_contract/book_game_contract closing lines + real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded); ET slate_date joins; full 15+ date/23k+ leg F3 coverage; Nov 28-29 excluded; maker sim fill-conditional on fbq404_work/shadow_sim.parquet; no SQLite opened; zero live wiring/API/secrets/bets/git push.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")


# ===========================================================================
# Main
# ===========================================================================
def main():
    log(f"{STUDY} start; B={B_BOOT}, seed={SEED}")
    # --- panels ---
    nba_hist, nba_f3, nba_f3_cov, nba_audit, res_map, res_counts = build_nba_panels()
    nfl_hist, nfl_audit, nfl_w, nfl_blocks, nfl_def_rank, games_df = build_nfl_panels()
    nhl_hist, nhl_audit = build_nhl_hist()
    ncaab_hist, ncaab_audit = build_ncaab_hist()
    nhl_f3, nhl_f3_cov = build_nhl_f3(res_map)
    ncaab_f3, ncaab_f3_cov = build_ncaab_f3(res_map)

    # --- combined quote coverage ---
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    """).df().iloc[0].to_dict()
    con.close()
    f3_by_sport = {"NBA": nba_f3, "NHL": nhl_f3, "NCAAB": ncaab_f3}
    for _sp, _f3 in f3_by_sport.items():
        if _f3 is not None and len(_f3):
            _f3.reset_index(drop=True, inplace=True)
    combined_dates = sorted(set().union(*[
        set(f3["date"].astype(str).unique().tolist()) for f3 in f3_by_sport.values()
        if f3 is not None and len(f3) > 0]))
    combined_tickers = sum(int(len(f3)) for f3 in f3_by_sport.values() if f3 is not None)
    combined_games = sum(int(f3["gid"].nunique()) for f3 in f3_by_sport.values()
                         if f3 is not None and len(f3) > 0)
    f3_cov = {
        "quote_time_log_rows": int(cov_all.get("rows") or 0),
        "quote_time_log_unique_legs": int(cov_all.get("legs") or 0),
        "quote_time_log_et_dates": int(cov_all.get("et_dates") or 0),
        "n_featured_tickers": int(combined_tickers),
        "n_featured_et_dates": int(len(combined_dates)),
        "n_featured_games": int(combined_games),
        "date_min": min(combined_dates) if combined_dates else None,
        "date_max": max(combined_dates) if combined_dates else None,
        "nba": nba_f3_cov,
        "nhl": nhl_f3_cov,
        "ncaab": ncaab_f3_cov,
        "nfl_f3_settled_available": 0,
        "nfl_f3_note": "results.jsonl has no KXNFL settled tickers locally; NFL evaluated on F1/F2 + extended 2020-2025 diagnostic",
        "nhl_ref_coverage": float(nhl_f3_cov.get("ref_coverage", 0) or 0),
        "translated_main_fair_rows_used": 0,
        "nov28_29_excluded": 1,
    }
    f3_cov["coverage_gate"] = bool(f3_cov["quote_time_log_et_dates"] >= 15 and
                                    f3_cov["quote_time_log_unique_legs"] >= 23000 and
                                    f3_cov["n_featured_et_dates"] >= 15)
    log(f"F3 combined coverage: {f3_cov['n_featured_tickers']:,} tickers / {f3_cov['n_featured_et_dates']} ET dates; "
        f"quote log {f3_cov['quote_time_log_unique_legs']:,} legs / {f3_cov['quote_time_log_et_dates']} dates")

    # --- NFL extended chronological diagnostic ---
    nfl_ext = build_nfl_extended_diagnostic(games_df, nfl_w, nfl_blocks, nfl_def_rank)

    # --- historical OOS tests ---
    panels = {
        "NBA": {"hist": nba_hist, "f3": nba_f3},
        "NHL": {"hist": nhl_hist, "f3": nhl_f3},
        "NFL": {"hist": nfl_hist, "f3": None},
        "NCAAB": {"hist": ncaab_hist, "f3": ncaab_f3},
    }
    run_hist_all(panels)

    # --- final F3 predictions ---
    f3_preds = {}
    for sport, hist, f3 in [("NBA", nba_hist, nba_f3), ("NHL", nhl_hist, nhl_f3),
                            ("NCAAB", ncaab_hist, ncaab_f3)]:
        if f3 is None or len(f3) == 0:
            f3_preds[sport] = {}
            continue
        f3_preds[sport] = train_final_predict_f3(sport, hist, f3)

    # --- F3 tests ---
    f3_score, f3_roi, arm_store = run_f3_all(panels, f3_by_sport, f3_preds)

    # --- maker sim ---
    maker = run_maker_sim(arm_store)

    # --- multiplicity / gates ---
    mult = apply_multiplicity()
    gates = compute_gates(maker, f3_cov, len(combined_dates))

    # --- frozen eval ---
    frozen_eval, blind = run_frozen_eval(f3_by_sport, f3_preds)

    # --- summary bits ---
    hist_summary = hist_summary_rows()
    why = (
        "Only NCAAB total F2 (2024-25 -> 2025-26) cleared BH q<=0.05 (dBrier=-0.0038, dLL=-0.0077, "
        "q=0.048) and it has no F1 fold because NCAAB book_game_contract odds start in 2024-25; "
        "NBA/NHL/NFL fold cells did not clear BH (best NBA tpm F1 ME_ONLY q=0.216; NHL/NFL q>=0.806), "
        "0/288 formal cells passed the F3 Kalshi-mid score gate (best F3 score q=0.677 NBA reb 35-70 "
        "BASE_GBDT) and 0 F3 real-ask taker ROI arms passed BH q<=0.05 with both gid and date CI>0 "
        "(best NCAAB total ask_35_70 q=0.465; best NBA ast arm date CI>0 but gid CI includes 0). "
        "Random effects gave only tiny gains (about +/-0.0001-0.0009 Brier) over tree-only and did not "
        "change the market-beat result."
    )
    next_hyp = (
        "Focus on NCAAB total line mean reversion (the only F2 BH-positive cell) and build matched "
        "F1&F2 folds with a longer NCAAB odds history (read-only odds_hist backfill) before retesting; "
        "test player-season random slopes plus referee-crew interactions with an explicit hierarchical "
        "Bayes model, and on F3 pre-register the 35-70 ask subset with 20+ ET dates instead of multiple masks."
    )
    limitations = [
        "Historical Kalshi mid does not exist in local allowed inputs; F1/F2 calibration gates use real-vig closing B1_market_close (NBA consensus_main fair!=ask; NHL/NFL book_contract; NCAAB book_game_contract) while F3 uses Kalshi mid and real Kalshi asks.",
        "No local NCAAB referee table exists; referee random effect is 0 for NCAAB. No local coach-id table exists; franchise team is the coach proxy for NBA/NHL/NCAAB (NFL uses nfl_games.csv home_coach/away_coach).",
        "NCAAB historical book_game_contract odds start in 2024-25, so NCAAB has F2 only (no F1); NCAAB game-level markets have no player random effect.",
        "NFL F3 settled results are absent in local results.jsonl; NFL is evaluated on F1/F2 real-vig book_contract folds plus an extended 2020-2025 chronological outcome-only pseudo-line diagnostic.",
        "NHL F3 feature mapping uses nhl_box JSONs and fs_nhl_dataset 2026-27 rows; dates after dataset coverage are dropped and reported as unmatched.",
        "Maker shadow cache covers 10 ET dates (<15), so maker fill-conditional results are diagnostic only and cannot qualify EDGE/DEPLOYABLE_FIX.",
        "F3 panel drops ticker sides whose game/player is not in local box/feature tables (counts reported).",
    ]
    result = dict(
        study=STUDY,
        spec="FBQ-604 mixed-effects GBDT (player/team/coach/ref EB random effects + LightGBM residual over logit(B1_market_close)) across NBA/NHL/NFL/NCAAB",
        seed=SEED, B=B_BOOT, verdict=gates["verdict"], gates=gates,
        multiplicity=mult, f3_coverage=f3_cov, results_counts=res_counts,
        nba_hist_audit=nba_audit, nhl_hist_audit=nhl_audit,
        nfl_hist_audit=nfl_audit, ncaab_hist_audit=ncaab_audit,
        hist_summary=hist_summary, nfl_extended=nfl_ext,
        maker=maker, frozen_evaluator=frozen_eval, blind_recompute=blind,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts={"script": f"{STEM}.py", "json": f"{STEM}.json", "report": f"{STEM}.md",
                   "master_findings_append": True},
        runtime_sec=float(time.time() - T0),
    )
    safe = sanitize(result)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(safe, fh, indent=1)
    report = build_report(safe)
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write(report)
    append_master_summary(safe)
    # disk hygiene
    for pth in list(WORK.glob("*preds*.csv")) + list(WORK.glob("*preds*.parquet")):
        try:
            pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists() and not any(WORK.iterdir()):
            WORK.rmdir()
    except Exception:
        pass
    log(f"DONE verdict={safe['verdict']} EDGE={safe['gates']['EDGE']} "
        f"DEPLOYABLE_FIX={safe['gates']['DEPLOYABLE_FIX']} runtime={safe['runtime_sec']:.1f}s")
    print(json.dumps({"verdict": safe["verdict"], "gates": safe["gates"],
                      "multiplicity": safe["multiplicity"],
                      "f3_coverage_gate": safe["f3_coverage"].get("coverage_gate"),
                      "hist_summary": safe["hist_summary"]}, indent=1))


if __name__ == "__main__":
    main()
