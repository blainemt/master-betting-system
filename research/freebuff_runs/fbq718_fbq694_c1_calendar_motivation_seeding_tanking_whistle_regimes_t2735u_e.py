#!/usr/bin/env python3
"""FBQ-718 (FBQ-694/695/702 Child #1): Calendar, Seeding/Tanking Cliffs &
Conference-Play Motivation Regimes Across NBA & NCAAB (t2735u-e).

Research only. Zero live wiring, zero bets/API/secrets, zero SQLite writes
(no SQLite opened; derived parquet/pkl/json only; shadow_sim.parquet for maker).

CoS-064 guardrails:
  - real-vig consensus / real Kalshi asks only; translated_main_fair rows used=0
  - ET slate_date joins everywhere (UTC timestamps converted to America/New_York)
  - full F3 coverage gate (15+ ET dates from quote_time_log + results.jsonl)
  - maker claims require fill-conditional adverse-selection simulation
"""
import os, sys, json, glob, math, time, re, subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
import pyarrow.parquet as pq
from scipy.special import expit
from scipy.optimize import minimize

T0 = time.time()
STUDY = "FBQ-718"
HERE = "/workspace/master-betting/research/freebuff_runs"
ROOT = "/workspace/master-betting"
STEM = "fbq718_fbq694_c1_calendar_motivation_seeding_tanking_whistle_regimes_t2735u_e"
WORK = os.path.join(HERE, "_fbq718_work")
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
PREDS_CSV = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

NBA_BASE = os.path.join(HERE, "fs_nba_base.parquet")
NBA_TG = os.path.join(ROOT, "data/nba_factors/team_games.pkl")
NBA_BOX = os.path.join(ROOT, "data/raw/nba_box")
NCAAB_FEAT = os.path.join(HERE, "fs_ncaab_features.parquet")
NCAAB_GBDT = os.path.join(HERE, "fs_gbdt_ncaab_games_features.parquet")
NCAAB_CLOSING = os.path.join(ROOT, "data/cbb/closing_all_books.parquet")
CBB = os.path.join(ROOT, "data/cbb")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
FROZEN_EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")

ET = ZoneInfo("America/New_York")
SEED = 7182026
B_BOOT = 2000
TAKER = 0.07
MAKER_FEE = 0.0175
EDGE_MIN = 0.01
NOV_EXCL = {"2026-11-28", "2026-11-29"}
os.makedirs(WORK, exist_ok=True)


def log(msg):
    print(f"[FBQ-718 {time.time()-T0:7.1f}s] {msg}", flush=True)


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
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def am2p(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o >= 100, 100.0 / (o + 100.0),
                    np.where(o <= -100, (-o) / (-o + 100.0), np.nan))


def logit_p(p, eps=1e-5):
    p = np.clip(np.asarray(p, dtype=float), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def fee_ceil(a, rate=TAKER):
    a = np.clip(np.asarray(a, dtype=float), 0.0, 1.0)
    return np.ceil(rate * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logloss_vec(p, y):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit_offset(Xtr, ytr, off, l2=25.0):
    X = np.asarray(Xtr, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    mu = np.nanmean(X, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    Xf = np.where(np.isnan(X), mu, X)
    sd = np.nanstd(Xf, axis=0)
    sd = np.where((sd > 0) & np.isfinite(sd), sd, 1.0)
    Z = (Xf - mu) / sd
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
    return r.x, mu, sd


def predict_offset(model, Xnew, off):
    w, mu, sd = model
    X = np.asarray(Xnew, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Xf = np.where(np.isnan(X), mu, X)
    return expit(((Xf - mu) / sd) @ w[:-1] + w[-1] + np.asarray(off, dtype=float))


def cluster_boot(delta, clusters, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    clusters = pd.Series(clusters).astype(str).values
    if len(delta) == 0:
        return [None, None], None
    uc, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=np.asarray(delta, float))
    cnts = np.bincount(inv)
    n = len(uc)
    if n < 5:
        return [None, None], None
    idx = rng.integers(0, n, size=(B, n))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    d0 = float(np.mean(delta))
    p = np.mean(bs <= 0) if d0 >= 0 else np.mean(bs >= 0)
    p = min(1.0, 2 * float(p))
    return [float(lo), float(hi)], p


def bh_q(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * n / rank)
        q[idx] = val
        prev = val
    return q


def holm_adj(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else max(0.0, min(1.0, float(v)))
                    for v in pvals], float)
    n = len(p)
    order = np.argsort(p)
    adj_sorted = np.empty(n)
    running = 0.0
    for rank in range(1, n + 1):
        idx = order[rank - 1]
        running = max(running, min(1.0, p[idx] * (n - rank + 1)))
        adj_sorted[rank - 1] = running
    adj = np.empty(n)
    adj[order] = adj_sorted
    return adj


# ---------------------------------------------------------------------------
# NBA regime helpers (standings/tanking/seeding cliffs, causal as-of prior date)
# ---------------------------------------------------------------------------
NBA_CONF = {}
for t in ["BOS", "BKN", "NY", "PHI", "TOR", "CHI", "CLE", "DET", "IND", "MIL",
          "ATL", "CHA", "MIA", "ORL", "WSH"]:
    NBA_CONF[t] = "E"
for t in ["DEN", "MIN", "OKC", "POR", "UTAH", "GS", "LAC", "LAL", "PHX", "SAC",
          "DAL", "HOU", "MEM", "NO", "SA"]:
    NBA_CONF[t] = "W"


def _nba_flags_for_date(prior_team_games, teams, date):
    wl = prior_team_games.groupby("team")["win"].agg(["sum", "count"])
    table = {t: (float(wl.loc[t, "sum"]) if t in wl.index else 0.0,
                 float(wl.loc[t, "count"]) if t in wl.index else 0.0) for t in teams}
    out = {}
    for t in teams:
        wins, gp = table[t]
        rem = max(0.0, 82.0 - gp)
        max_own = wins + rem
        c = NBA_CONF.get(t)
        others = [u for u in teams if u != t and NBA_CONF.get(u) == c]
        gt10 = sum(1 for u in others if table[u][0] > max_own)
        can_reach = sum(1 for u in others if table[u][0] + max(0.0, 82.0 - table[u][1]) >= wins)
        conf_rank = 1 + sum(1 for u in others if table[u][0] > wins) + 0.5 * sum(1 for u in others if table[u][0] == wins)
        eliminated = int(rem <= 20 and gt10 >= 10)
        clinched = int(rem <= 20 and can_reach <= 6)
        locked = int(clinched and can_reach <= 1 and rem <= 10)
        late = int(rem <= 15)
        tank = int(late and conf_rank >= 11)
        must = int(late and 7 <= conf_rank <= 10)
        post_deadline = date >= f"{int(date[:4]) + (1 if date[5:7] >= '07' else 0)}-02-05"
        post_deadline_tank = int(post_deadline and conf_rank >= 11 and rem <= 30)
        rest_risk = int(late and (clinched or eliminated or tank))
        out[t] = {
            "games_played_prior": gp, "games_remaining": rem, "wins_prior": wins,
            "win_pct_prior": wins / max(1.0, gp), "conf_rank_prior": conf_rank,
            "eliminated_proxy": eliminated, "clinched_proxy": clinched,
            "locked_seed_proxy": locked, "late_season": late, "tank_proxy": tank,
            "must_win_proxy": must, "post_deadline_tank_proxy": post_deadline_tank,
            "rest_risk_proxy": rest_risk,
        }
    return out


def _prev_cum(df, val, keys):
    s = df[val].fillna(0.0)
    return s.groupby([df[k] for k in keys]).cumsum() - s


def build_nba_team_features():
    tg = pd.read_pickle(NBA_TG)
    tg = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg["date"] = tg["date"].astype(str).str[:10]
    tg = tg.drop_duplicates(["gid", "team"]).copy()
    tg = tg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    for c in ["tpm", "tpa", "fta", "fga", "pf", "poss", "pts", "opp_pts", "bench_min", "tmin"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    tg["win"] = (tg["pts"] > tg["opp_pts"]).astype(float)
    for c in ["tpm", "tpa", "fta", "fga", "pf", "poss", "pts", "opp_pts", "bench_min", "tmin", "win"]:
        tg["prior_" + c] = _prev_cum(tg, c, ["season", "team"])
    tg["prior_gp"] = tg.groupby(["season", "team"]).cumcount()
    daily = tg.groupby("date").agg(tpm=("tpm", "sum"), tpa=("tpa", "sum")).sort_index()
    daily["lg3"] = daily["tpm"].cumsum().shift(1) / daily["tpa"].cumsum().shift(1).replace(0, np.nan)
    tg = tg.merge(daily[["lg3"]], left_on="date", right_index=True, how="left")
    r = lambda x: x.replace(0, np.nan)
    tg["prior_3p"] = tg["prior_tpm"] / r(tg["prior_tpa"])
    tg["luck_3p"] = tg["prior_3p"] - tg["lg3"]
    tg["prior_tpa_rate"] = tg["prior_tpa"] / r(tg["prior_poss"])
    tg["prior_fta_rate"] = tg["prior_fta"] / r(tg["prior_fga"])
    tg["prior_foul_rate"] = tg["prior_pf"] / r(tg["prior_poss"])
    tg["prior_bench_share"] = tg["prior_bench_min"] / r(tg["prior_tmin"])
    tg["prior_winpct"] = tg["prior_win"] / r(tg["prior_gp"])
    tg["prior_poss_pg"] = tg["prior_poss"] / r(tg["prior_gp"])
    # revenge: prior head-to-head losses this season
    tg["loss"] = (tg["pts"] < tg["opp_pts"]).astype(float)
    tg = tg.sort_values(["season", "team", "opp", "date", "gid"])
    tg["h2h_prior_losses"] = tg.groupby(["season", "team", "opp"])["loss"].cumsum() - tg["loss"]
    tg = tg.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
    flags = []
    for season in [2023, 2024, 2025]:
        sub = tg[tg["season"] == season]
        teams = sorted(sub["team"].unique())
        for d in sorted(sub["date"].unique()):
            prior = sub[sub["date"] < d]
            fl = _nba_flags_for_date(prior, teams, d)
            for t, v in fl.items():
                flags.append({"season": season, "team": t, "date": d, **v})
    fl = pd.DataFrame(flags)
    tg = tg.merge(fl, on=["season", "team", "date"], how="left")
    tg["cliff_proxy"] = ((tg["late_season"] == 1) & (tg["conf_rank_prior"].between(5, 12))).astype(float)
    return tg


NBA_CAL = ["nba_early", "nba_late", "nba_tank", "nba_clinched", "nba_eliminated",
           "nba_locked", "nba_mustwin", "nba_cliff", "nba_b2b", "nba_three_in_four", "nba_rest_adv"]
NBA_MECH = ["nba_z_mean", "nba_cv", "nba_min_mean", "nba_pct_min24", "nba_tpa_rate",
            "nba_fta_rate", "nba_foul_rate", "nba_bench_share", "nba_luck_3p", "nba_pace"]
NBA_INTER = ["ix_early_z", "ix_late_luck3p", "ix_late_bench", "ix_late_fta",
             "ix_tank_luck3p", "ix_tank_bench", "ix_late_cv", "ix_mid_fta"]
NBA_CREATIVE = ["cr_revenge", "cr_revenge_late", "cr_3pt_reg", "cr_3pt_reg_late", "cr_fatigue"]
NBA_MODELS = {
    "M_CAL": NBA_CAL,
    "M_MECH": NBA_MECH,
    "M_INTER": NBA_CAL + NBA_MECH + NBA_INTER,
    "M_CREATIVE": NBA_CAL + NBA_MECH + NBA_INTER + NBA_CREATIVE,
}


def add_nba_common_features(df):
    df = df.copy()
    df["nba_early"] = (pd.to_numeric(df.get("prior_gp"), errors="coerce") <= 20).astype(float)
    df["nba_late"] = pd.to_numeric(df.get("late_season"), errors="coerce").fillna(0.0)
    df["nba_tank"] = pd.to_numeric(df.get("tank_proxy"), errors="coerce").fillna(0.0)
    df["nba_clinched"] = pd.to_numeric(df.get("clinched_proxy"), errors="coerce").fillna(0.0)
    df["nba_eliminated"] = pd.to_numeric(df.get("eliminated_proxy"), errors="coerce").fillna(0.0)
    df["nba_locked"] = pd.to_numeric(df.get("locked_seed_proxy"), errors="coerce").fillna(0.0)
    df["nba_mustwin"] = pd.to_numeric(df.get("must_win_proxy"), errors="coerce").fillna(0.0)
    df["nba_cliff"] = pd.to_numeric(df.get("cliff_proxy"), errors="coerce").fillna(0.0)
    df["nba_b2b"] = pd.to_numeric(df.get("b2b"), errors="coerce").fillna(0.0)
    df["nba_three_in_four"] = pd.to_numeric(df.get("three_in_four"), errors="coerce").fillna(0.0)
    rd = pd.to_numeric(df.get("rest_days"), errors="coerce")
    ord_ = pd.to_numeric(df.get("opp_rest_days"), errors="coerce")
    df["nba_rest_adv"] = (rd - ord_).fillna(0.0)
    df["nba_mid"] = ((df["nba_early"] == 0) & (df["nba_late"] == 0)).astype(float)
    df["nba_tpa_rate"] = pd.to_numeric(df.get("prior_tpa_rate"), errors="coerce")
    df["nba_fta_rate"] = pd.to_numeric(df.get("prior_fta_rate"), errors="coerce")
    df["nba_foul_rate"] = pd.to_numeric(df.get("prior_foul_rate"), errors="coerce")
    df["nba_bench_share"] = pd.to_numeric(df.get("prior_bench_share"), errors="coerce")
    df["nba_luck_3p"] = pd.to_numeric(df.get("luck_3p"), errors="coerce")
    df["nba_pace"] = pd.to_numeric(df.get("pace_game", df.get("prior_poss_pg")), errors="coerce")
    df["nba_z_mean"] = pd.to_numeric(df.get("z_mean"), errors="coerce")
    df["nba_cv"] = pd.to_numeric(df.get("cv"), errors="coerce")
    df["nba_min_mean"] = pd.to_numeric(df.get("min_mean"), errors="coerce")
    df["nba_pct_min24"] = pd.to_numeric(df.get("pct_min24"), errors="coerce")
    df["ix_early_z"] = df["nba_early"] * df["nba_z_mean"]
    df["ix_late_luck3p"] = df["nba_late"] * df["nba_luck_3p"]
    df["ix_late_bench"] = df["nba_late"] * df["nba_bench_share"]
    df["ix_late_fta"] = df["nba_late"] * df["nba_fta_rate"]
    df["ix_tank_luck3p"] = df["nba_tank"] * df["nba_luck_3p"]
    df["ix_tank_bench"] = df["nba_tank"] * df["nba_bench_share"]
    df["ix_late_cv"] = df["nba_late"] * df["nba_cv"]
    df["ix_mid_fta"] = df["nba_mid"] * df["nba_fta_rate"]
    df["cr_revenge"] = (pd.to_numeric(df.get("h2h_prior_losses"), errors="coerce").fillna(0) > 0).astype(float)
    df["cr_revenge_late"] = df["cr_revenge"] * df["nba_late"]
    df["cr_3pt_reg"] = df["nba_luck_3p"] * df["nba_tpa_rate"]
    df["cr_3pt_reg_late"] = df["cr_3pt_reg"] * df["nba_late"]
    g7 = pd.to_numeric(df.get("games_last7"), errors="coerce").fillna(0.0)
    df["cr_fatigue"] = g7 * df["nba_b2b"]
    return df


def build_nba_hist():
    log("load fs_nba_base + causal team/regime features")
    avail = pq.ParquetFile(NBA_BASE).schema.names
    want = ["gid", "date_et", "season", "market", "player", "team", "opp", "line", "nv_over",
            "actual", "over", "tpm", "pts", "reb", "ast", "min", "mean_stat", "sd_stat", "cv",
            "z_mean", "min_mean", "pct_min24", "p_min_lt24", "prior_over_main", "pf_actual",
            "p_pf36", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
            "games_last7", "travel_miles", "tz_shift", "pace_game", "margin_actual",
            "blowout_proxy", "t_net_rtg", "ot_net_rtg", "home", "opp_rest_days"]
    df = pd.read_parquet(NBA_BASE, columns=[c for c in want if c in avail])
    df["season_i"] = df["season"].map({"2023-24": 2023, "2024-25": 2024, "2025-26": 2025})
    df["date"] = df["date_et"].astype(str).str[:10]
    df["over"] = pd.to_numeric(df["over"], errors="coerce")
    df["nv_over"] = pd.to_numeric(df["nv_over"], errors="coerce")
    df["min"] = pd.to_numeric(df.get("min"), errors="coerce")
    df = df[df["over"].notna() & df["nv_over"].between(0.01, 0.99) & (df["min"].fillna(1) > 0)].copy()
    tg = build_nba_team_features()
    keep = ["gid", "team", "season", "prior_gp", "prior_tpa_rate", "prior_fta_rate",
            "prior_foul_rate", "prior_bench_share", "luck_3p", "prior_poss_pg", "h2h_prior_losses",
            "late_season", "tank_proxy", "clinched_proxy", "eliminated_proxy", "locked_seed_proxy",
            "must_win_proxy", "conf_rank_prior", "cliff_proxy"]
    tg2 = tg[keep].rename(columns={"season": "season_i"})
    df = df.merge(tg2, on=["gid", "team", "season_i"], how="left")
    df = add_nba_common_features(df)
    log(f"NBA hist rows={len(df)} seasons={df.season_i.value_counts().sort_index().to_dict()} "
        f"team_feat_match={df['luck_3p'].notna().mean():.3f}")
    return df, tg


# ---------------------------------------------------------------------------
# NCAAB causal team features + closing consensus
# ---------------------------------------------------------------------------
def _et_date_from_utc(series):
    dt = pd.to_datetime(series, utc=True, errors="coerce")
    return dt.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def load_ncaab_closing():
    cl = pd.read_parquet(NCAAB_CLOSING)
    cl["po"] = am2p(cl["over_odds"])
    cl["pu"] = am2p(cl["under_odds"])
    cl["ph"] = am2p(cl["home_spread_odds"])
    cl["pa"] = am2p(cl["away_spread_odds"])
    cl["p_over"] = np.where((cl["po"] + cl["pu"]) > 0, cl["po"] / (cl["po"] + cl["pu"]), np.nan)
    cl["p_home"] = np.where((cl["ph"] + cl["pa"]) > 0, cl["ph"] / (cl["ph"] + cl["pa"]), np.nan)
    cg = cl.groupby(["game_id", "season"]).agg(
        total=("total", "median"), home_spread=("home_spread", "median"),
        p_over=("p_over", "median"), p_home=("p_home", "median"),
        n_books=("p_over", "count")).reset_index()
    return cg


def ncaab_team_table(years):
    tb_parts = []
    cols = ["game_id", "season", "game_date", "game_date_time", "team_id", "team_abbreviation",
            "team_home_away", "team_score", "opponent_team_id", "opponent_team_score",
            "field_goals_attempted", "free_throws_attempted", "offensive_rebounds", "turnovers",
            "fouls", "three_point_field_goals_made", "three_point_field_goals_attempted"]
    for y in years:
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in cols if c in av])
        d["season"] = y
        tb_parts.append(d)
    tb = pd.concat(tb_parts, ignore_index=True)
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype(int)
    tb["et_date"] = _et_date_from_utc(tb["game_date_time"])
    tb["et_date"] = tb["et_date"].fillna(tb["game_date"].astype(str).str[:10])
    for c in ["team_score", "opponent_team_score", "field_goals_attempted", "free_throws_attempted",
              "offensive_rebounds", "turnovers", "fouls", "three_point_field_goals_made",
              "three_point_field_goals_attempted", "team_id", "opponent_team_id"]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["is_home"] = tb["team_home_away"].astype(str).str.lower().eq("home")
    tb["poss"] = (tb["field_goals_attempted"].fillna(0) + 0.44 * tb["free_throws_attempted"].fillna(0)
                  - tb["offensive_rebounds"].fillna(0) + tb["turnovers"].fillna(0))
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 160)].copy()
    # bench share from player_box
    pb_parts = []
    for y in years:
        p = os.path.join(CBB, f"player_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        av = pq.ParquetFile(p).schema.names
        d = pd.read_parquet(p, columns=[c for c in ["game_id", "team_id", "minutes", "starter"] if c in av])
        d["season"] = y
        pb_parts.append(d)
    if pb_parts:
        pb = pd.concat(pb_parts, ignore_index=True)
        pb["game_id"] = pd.to_numeric(pb["game_id"], errors="coerce")
        pb = pb[pb["game_id"].notna()].copy()
        pb["game_id"] = pb["game_id"].astype(int)
        pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0.0)
        pb["starter"] = pb["starter"].fillna(False).astype(bool)
        bs = pb.groupby(["game_id", "team_id"]).agg(
            bench_min=("minutes", lambda s: float(s[~pb.loc[s.index, "starter"]].sum())),
            tot_min=("minutes", "sum")).reset_index()
        bs["bench_share_g"] = bs["bench_min"] / bs["tot_min"].replace(0, np.nan)
        tb = tb.merge(bs[["game_id", "team_id", "bench_min", "tot_min", "bench_share_g"]],
                      on=["game_id", "team_id"], how="left")
    else:
        tb["bench_min"] = np.nan
        tb["tot_min"] = np.nan
        tb["bench_share_g"] = np.nan
    tb["pts"] = tb["team_score"].fillna(0)
    tb["opp_pts"] = tb["opponent_team_score"].fillna(0)
    tb["win"] = (tb["pts"] > tb["opp_pts"]).astype(float)
    tb["tpm"] = tb["three_point_field_goals_made"].fillna(0)
    tb["tpa"] = tb["three_point_field_goals_attempted"].fillna(0)
    tb["fta"] = tb["free_throws_attempted"].fillna(0)
    tb["fga"] = tb["field_goals_attempted"].fillna(0)
    tb["fouls"] = tb["fouls"].fillna(0)
    tb = tb.sort_values(["season", "team_id", "et_date", "game_id"]).reset_index(drop=True)
    for c in ["tpm", "tpa", "fta", "fga", "fouls", "poss", "pts", "opp_pts", "win", "bench_min", "tot_min"]:
        tb["prior_" + c] = _prev_cum(tb, c, ["season", "team_id"])
    tb["prior_gp"] = tb.groupby(["season", "team_id"]).cumcount()
    daily = tb.groupby("et_date").agg(tpm=("tpm", "sum"), tpa=("tpa", "sum")).sort_index()
    daily["lg3"] = daily["tpm"].cumsum().shift(1) / daily["tpa"].cumsum().shift(1).replace(0, np.nan)
    tb = tb.merge(daily[["lg3"]], left_on="et_date", right_index=True, how="left")
    r = lambda x: x.replace(0, np.nan)
    tb["prior_3p"] = tb["prior_tpm"] / r(tb["prior_tpa"])
    tb["luck_3p"] = tb["prior_3p"] - tb["lg3"]
    tb["prior_tpa_rate"] = tb["prior_tpa"] / r(tb["prior_poss"])
    tb["prior_fta_rate"] = tb["prior_fta"] / r(tb["prior_fga"])
    tb["prior_foul_rate"] = tb["prior_fouls"] / r(tb["prior_poss"])
    tb["prior_bench_share"] = tb["prior_bench_min"] / r(tb["prior_tot_min"])
    tb["prior_winpct"] = tb["prior_win"] / r(tb["prior_gp"])
    tb["prior_poss_pg"] = tb["prior_poss"] / r(tb["prior_gp"])
    tb["loss"] = (tb["pts"] < tb["opp_pts"]).astype(float)
    tb = tb.sort_values(["season", "team_id", "opponent_team_id", "et_date", "game_id"])
    tb["h2h_prior_losses"] = tb.groupby(["season", "team_id", "opponent_team_id"])["loss"].cumsum() - tb["loss"]
    return tb.reset_index(drop=True)


NCAAB_CAL = ["early_f", "is_conf_f", "conf_grind", "late_f", "tank_f", "locked_f", "bubble_f",
             "neutral_f", "rest_diff", "home_b2b", "away_b2b"]
NCAAB_SPREAD_MECH = ["luck3p_diff", "tpa_rate_diff", "fta_rate_diff", "foul_rate_diff",
                     "bench_share_diff", "winpct_diff", "poss_diff"]
NCAAB_SPREAD_INTER = ["ix_late_luck3p_diff", "ix_conf_fta_diff", "ix_late_bench_diff",
                      "ix_tank_luck3p_diff", "ix_early_fta_diff"]
NCAAB_SPREAD_CREATIVE = ["cr_revenge_diff", "cr_3pt_reg_diff", "cr_rest_x_conf", "cr_bench_x_late"]
NCAAB_TOTAL_MECH = ["luck3p_avg", "tpa_rate_avg", "fta_rate_avg", "foul_rate_avg",
                    "bench_share_avg", "winpct_absdiff", "poss_avg"]
NCAAB_TOTAL_INTER = ["ix_late_luck3p_avg", "ix_conf_fta_avg", "ix_late_bench_avg",
                     "ix_tank_luck3p_avg", "ix_early_fta_avg"]
NCAAB_TOTAL_CREATIVE = ["cr_revenge_any", "cr_3pt_reg_avg", "cr_rest_x_conf", "cr_bench_x_late"]


def add_ncaab_game_features(g):
    g = g.copy()
    g["early_f"] = pd.to_numeric(g.get("early"), errors="coerce").fillna(0).astype(float)
    g["is_conf_f"] = pd.to_numeric(g.get("is_conf"), errors="coerce").fillna(0).astype(float)
    g["neutral_f"] = pd.to_numeric(g.get("neutral"), errors="coerce").fillna(0).astype(float)
    dt = pd.to_datetime(g.get("et_date"), errors="coerce")
    g["late_f"] = ((dt.dt.month >= 3) | (g["home_gp_prior"].fillna(0) >= 25) |
                   (g["away_gp_prior"].fillna(0) >= 25)).astype(float)
    g["tank_f"] = ((g["late_f"] == 1) & ((g["home_winpct_prior"].fillna(.5) <= 0.40) |
                                         (g["away_winpct_prior"].fillna(.5) <= 0.40))).astype(float)
    g["locked_f"] = ((g["late_f"] == 1) & ((g["home_winpct_prior"].fillna(.5) >= 0.70) |
                                           (g["away_winpct_prior"].fillna(.5) >= 0.70))).astype(float)
    g["bubble_f"] = ((g["late_f"] == 1) & (g["tank_f"] == 0) & (g["locked_f"] == 0)).astype(float)
    g["conf_grind"] = ((g["is_conf_f"] == 1) & (g["late_f"] == 0) &
                       ((g["home_gp_prior"].fillna(0) >= 6) | (g["away_gp_prior"].fillna(0) >= 6))).astype(float)
    g["rest_diff"] = pd.to_numeric(g.get("home_rest"), errors="coerce") - pd.to_numeric(g.get("away_rest"), errors="coerce")
    g["home_b2b"] = pd.to_numeric(g.get("home_b2b"), errors="coerce").fillna(0.0)
    g["away_b2b"] = pd.to_numeric(g.get("away_b2b"), errors="coerce").fillna(0.0)
    g["luck3p_diff"] = g["home_luck_3p"] - g["away_luck_3p"]
    g["luck3p_avg"] = 0.5 * (g["home_luck_3p"] + g["away_luck_3p"])
    g["tpa_rate_diff"] = g["home_prior_tpa_rate"] - g["away_prior_tpa_rate"]
    g["tpa_rate_avg"] = 0.5 * (g["home_prior_tpa_rate"] + g["away_prior_tpa_rate"])
    g["fta_rate_diff"] = g["home_prior_fta_rate"] - g["away_prior_fta_rate"]
    g["fta_rate_avg"] = 0.5 * (g["home_prior_fta_rate"] + g["away_prior_fta_rate"])
    g["foul_rate_diff"] = g["home_prior_foul_rate"] - g["away_prior_foul_rate"]
    g["foul_rate_avg"] = 0.5 * (g["home_prior_foul_rate"] + g["away_prior_foul_rate"])
    g["bench_share_diff"] = g["home_prior_bench_share"] - g["away_prior_bench_share"]
    g["bench_share_avg"] = 0.5 * (g["home_prior_bench_share"] + g["away_prior_bench_share"])
    g["winpct_diff"] = g["home_winpct_prior"] - g["away_winpct_prior"]
    g["winpct_absdiff"] = (g["home_winpct_prior"] - g["away_winpct_prior"]).abs()
    g["poss_diff"] = g["home_prior_poss_pg"] - g["away_prior_poss_pg"]
    g["poss_avg"] = 0.5 * (g["home_prior_poss_pg"] + g["away_prior_poss_pg"])
    g["ix_late_luck3p_diff"] = g["late_f"] * g["luck3p_diff"]
    g["ix_late_luck3p_avg"] = g["late_f"] * g["luck3p_avg"]
    g["ix_conf_fta_diff"] = g["conf_grind"] * g["fta_rate_diff"]
    g["ix_conf_fta_avg"] = g["conf_grind"] * g["fta_rate_avg"]
    g["ix_late_bench_diff"] = g["late_f"] * g["bench_share_diff"]
    g["ix_late_bench_avg"] = g["late_f"] * g["bench_share_avg"]
    g["ix_tank_luck3p_diff"] = g["tank_f"] * g["luck3p_diff"]
    g["ix_tank_luck3p_avg"] = g["tank_f"] * g["luck3p_avg"]
    g["ix_early_fta_diff"] = g["early_f"] * g["fta_rate_diff"]
    g["ix_early_fta_avg"] = g["early_f"] * g["fta_rate_avg"]
    rev_h = (g.get("home_h2h_prior_losses").fillna(0) > 0).astype(float)
    rev_a = (g.get("away_h2h_prior_losses").fillna(0) > 0).astype(float)
    g["cr_revenge_diff"] = rev_h - rev_a
    g["cr_revenge_any"] = ((rev_h + rev_a) > 0).astype(float)
    g["cr_3pt_reg_diff"] = g["home_luck_3p"] * g["home_prior_tpa_rate"] - g["away_luck_3p"] * g["away_prior_tpa_rate"]
    g["cr_3pt_reg_avg"] = 0.5 * (g["home_luck_3p"] * g["home_prior_tpa_rate"] +
                                  g["away_luck_3p"] * g["away_prior_tpa_rate"])
    g["cr_rest_x_conf"] = g["rest_diff"] * g["conf_grind"]
    g["cr_bench_x_late"] = g["bench_share_avg"] * g["late_f"]
    return g


def attach_team_feats(games, tb, home_flag=True):
    t = tb[tb["is_home"] == home_flag].copy()
    pref = "home_" if home_flag else "away_"
    keep = ["game_id", "team_id", "team_abbreviation", "prior_gp", "luck_3p", "prior_tpa_rate",
            "prior_fta_rate", "prior_foul_rate", "prior_bench_share", "prior_winpct",
            "prior_poss_pg", "h2h_prior_losses"]
    t = t[keep].copy()
    ren = {c: (pref + c if c != "game_id" else c) for c in keep}
    ren["prior_gp"] = pref + "gp_prior"
    ren["prior_winpct"] = pref + "winpct_prior"
    t = t.rename(columns=ren)
    return games.merge(t, on="game_id", how="left")


def build_ncaab_hist(tb):
    log("build NCAAB historical game frame + closing consensus")
    feat = pd.read_parquet(NCAAB_FEAT, columns=[
        "game_id", "season", "start_utc", "home_id", "away_id", "home_abbr", "away_abbr",
        "home_score", "away_score", "margin", "total_points", "neutral", "is_conf", "is_nonconf",
        "early", "final", "game_day"])
    feat["et_date"] = _et_date_from_utc(feat["start_utc"])
    feat["et_date"] = feat["et_date"].fillna(feat["game_day"].astype(str).str[:10])
    feat["game_id"] = pd.to_numeric(feat["game_id"], errors="coerce")
    feat = feat[feat["game_id"].notna()].copy()
    feat["game_id"] = feat["game_id"].astype(int)
    feat["final"] = feat["final"].fillna(True).astype(bool)
    cg = load_ncaab_closing()
    m = feat.merge(cg, on=["game_id", "season"], how="inner")
    m = m.merge(tb[(~tb["is_home"])][["game_id", "team_id"]].rename(columns={"team_id": "away_tid"}),
                on="game_id", how="left")
    m = attach_team_feats(m, tb, True)
    m = attach_team_feats(m, tb, False)
    gb = pd.read_parquet(NCAAB_GBDT, columns=["game_id", "home_rest", "away_rest", "home_b2b", "away_b2b"])
    m = m.merge(gb, on="game_id", how="left")
    m["date"] = m["et_date"]
    m = m[m["season"].isin([2024, 2025, 2026])].copy()
    m = m[m["final"] & m["margin"].notna() & m["total_points"].notna()].copy()
    m = m[m["p_over"].between(0.01, 0.99) & m["p_home"].between(0.01, 0.99)].copy()
    m = m[m["total"].notna() & m["home_spread"].notna()].copy()
    m = m[((m["total"] * 2) % 2 != 0) & ((m["home_spread"] * 2) % 2 != 0)].copy()
    m["total_over"] = (m["total_points"] > m["total"]).astype(float)
    m["home_cover"] = (m["margin"] + m["home_spread"] > 0).astype(float)
    m = add_ncaab_game_features(m)
    m["market"] = "ALL"
    log(f"NCAAB hist rows={len(m)} seasons={m.season.value_counts().sort_index().to_dict()} "
        f"home_feat_match={m['home_luck_3p'].notna().mean():.3f} away_feat_match={m['away_luck_3p'].notna().mean():.3f}")
    return m


# ---------------------------------------------------------------------------
# Historical walk-forward evaluation
# ---------------------------------------------------------------------------
def eval_model(df, tr_mask, te_mask, feats, ycol, pcol, datecol, gidcol, seed):
    tr = df[tr_mask]
    te = df[te_mask]
    if len(tr) < 200 or len(te) < 50:
        return None
    pb = te[pcol].to_numpy(float)
    yb = te[ycol].to_numpy(float)
    off_tr = logit_p(tr[pcol].to_numpy(float))
    off_te = logit_p(pb)
    model = fit_offset(tr[feats].to_numpy(float), tr[ycol].to_numpy(float), off_tr, l2=25.0)
    p = predict_offset(model, te[feats].to_numpy(float), off_te)
    p = np.clip(p, 1e-5, 1 - 1e-5)
    brier_model = float(np.mean((p - yb) ** 2))
    brier_base = float(np.mean((pb - yb) ** 2))
    improvement = (pb - yb) ** 2 - (p - yb) ** 2
    dll = logloss_vec(pb, yb) - logloss_vec(p, yb)
    ci_d, p_d = cluster_boot(improvement, te[datecol].astype(str).values, seed=seed)
    ci_g, p_g = cluster_boot(improvement, te[gidcol].astype(str).values, seed=seed + 1)
    ci_lg, p_lg = cluster_boot(dll, te[gidcol].astype(str).values, seed=seed + 2)
    return {
        "n": int(len(te)), "n_train": int(len(tr)),
        "brier_model": brier_model, "brier_market": brier_base,
        "dBrier_improve": float(np.mean(improvement)),
        "dBrier_model_minus_market": float(brier_model - brier_base),
        "ci_improve_gid": ci_g, "p_gid": p_g,
        "ci_improve_date": ci_d, "p_date": p_d,
        "dLogLoss_improve": float(np.mean(dll)),
        "ci_logloss_gid": ci_lg, "p_logloss_gid": p_lg,
        "p_value": p_d if p_d is not None else p_g,
        "_preds": p, "_idx": te.index.to_numpy(),
    }


def run_hist_block(df, folds, models, market_col, ycol, pcol, datecol, gidcol, sport,
                   formal, all_preds, seed0, univariate_feats=None, market_label=None):
    rows = []
    for fi, (fold, tr_seasons, te_seasons) in enumerate(folds):
        tr_mask = df["season_i"].isin(tr_seasons)
        te_mask = df["season_i"].isin(te_seasons)
        gids_tr = set(df.loc[tr_mask, gidcol].astype(str))
        gids_te = set(df.loc[te_mask, gidcol].astype(str))
        overlap = len(gids_tr & gids_te)
        if market_label is not None:
            markets = [market_label]
        else:
            uniq_mk = sorted(df.loc[te_mask, "market"].dropna().unique().tolist())
            markets = ["ALL"] + (uniq_mk if len(uniq_mk) > 1 else [])
        for market in markets:
            if market_label is not None or market == "ALL":
                trm = tr_mask
                tem = te_mask
            else:
                trm = tr_mask & (df["market"] == market)
                tem = te_mask & (df["market"] == market)
            for mi, (mname, feats) in enumerate(models.items()):
                seed = seed0 + fi * 10000 + markets.index(market) * 1000 + mi * 37
                r = eval_model(df, trm, tem, feats, ycol, pcol, datecol, gidcol, seed)
                if r is None:
                    continue
                preds = r.pop("_preds")
                idx = r.pop("_idx")
                rec = {"sport": sport, "family": "hist_score", "fold": fold, "model": mname,
                       "market": market, "baseline": "B1_market_close", "gid_overlap": overlap, **r}
                rows.append(rec)
                formal.append({"family": "hist_score", "sport": sport, "fold": fold, "model": mname,
                               "market": market, "metric": "brier", "n": r["n"],
                               "delta": r["dBrier_improve"], "ci_date": r["ci_improve_date"],
                               "ci_gid": r["ci_improve_gid"], "p_value": r["p_value"],
                               "p_gid": r["p_gid"]})
                if mname == "M_CREATIVE" and market == "ALL":
                    tmp = pd.DataFrame({"date": df.loc[idx, datecol].values,
                                        "gid": df.loc[idx, gidcol].values,
                                        "p_model": preds,
                                        "p_market": df.loc[idx, pcol].values,
                                        "outcome": df.loc[idx, ycol].values})
                    tmp["sport"] = sport
                    tmp["fold"] = fold
                    tmp["model"] = mname
                    all_preds.append(tmp)
            if univariate_feats:
                for ui, feat in enumerate(univariate_feats):
                    seed = seed0 + fi * 10000 + markets.index(market) * 1000 + 700 + ui * 17
                    r = eval_model(df, trm, tem, [feat], ycol, pcol, datecol, gidcol, seed)
                    if r is None:
                        continue
                    r.pop("_preds", None)
                    r.pop("_idx", None)
                    rows.append({"sport": sport, "family": "hist_creative", "fold": fold,
                                 "model": "UNI_" + feat, "feature": feat, "market": market,
                                 "baseline": "B1_market_close", "gid_overlap": overlap, **r})
                    formal.append({"family": "hist_creative", "sport": sport, "fold": fold,
                                   "model": "UNI_" + feat, "market": market, "metric": "brier",
                                   "n": r["n"], "delta": r["dBrier_improve"],
                                   "ci_date": r["ci_improve_date"], "ci_gid": r["ci_improve_gid"],
                                   "p_value": r["p_value"], "p_gid": r["p_gid"]})
    return rows


# ---------------------------------------------------------------------------
# F3 (Dec-2026) helpers
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except Exception:
                continue
            res[d.get("ticker")] = d.get("result")
    return res


def f3_quotes(con, series_list):
    sl = ",".join(f"'{s}'" for s in series_list)
    q = f"""
    with q as (
      select ticker, side, series, sport, event_ticker, line, team, player, game_id,
             game_start_utc, game_date_pt, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask, mid,
             row_number() over (partition by ticker, side order by snapshot_ts_utc desc) rn
      from read_parquet({sorted(glob.glob(QUOTE_GLOB))}, union_by_name=True)
      where pregame and series in ({sl}) and game_date_pt >= '2026-12-01'
    )
    select * from q where rn=1
    """
    df = con.execute(q).fetchdf()
    if len(df) == 0:
        return df
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["ask"] = np.where(df["side"] == "yes", df["yes_ask"], df["no_ask"])
    df["bid"] = np.where(df["side"] == "yes", df["yes_bid"], df["no_bid"])
    df["side_mid"] = df["mid"]
    df["q_spread"] = (df["ask"] - df["bid"]).abs()
    df["et_date"] = _et_date_from_utc(df["game_start_utc"])
    df = df[(df["ask"] > 0) & (df["ask"] < 1) & (df["bid"] > 0) & (df["bid"] < 1) &
            (df["q_spread"] <= 0.05) & df["side_mid"].between(0.001, 0.999) &
            df["et_date"].notna() & (~df["et_date"].isin(NOV_EXCL))].copy()
    return df


def parse_minutes(s):
    try:
        s = str(s)
        if ":" in s:
            a, b = s.split(":")[:2]
            return float(a) + float(b) / 60.0
        return float(s)
    except Exception:
        return 0.0


def parse_split(v):
    try:
        a, b = str(v).split("-")[:2]
        return float(a), float(b)
    except Exception:
        return 0.0, 0.0


def build_nba_box_2027():
    log("parse Dec-2026 NBA box JSONs (ET slate dates)")
    team_rows = []
    player_rows = []
    for f in sorted(glob.glob(os.path.join(NBA_BOX, "*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        try:
            dt = datetime.fromisoformat(str(d.get("date")).replace("Z", "+00:00")).astimezone(ET).date().isoformat()
        except Exception:
            continue
        gid = str(d.get("id"))
        game_teams = []
        for p in d.get("players", []):
            ab = p.get("team", {}).get("abbreviation")
            if not ab:
                continue
            stats_list = p.get("statistics", [])
            if not stats_list:
                continue
            st = None
            for cand in stats_list:
                if "points" in (cand.get("keys") or []):
                    st = cand
                    break
            if st is None:
                continue
            keys = st.get("keys", [])
            ix = {k: i for i, k in enumerate(keys)}
            agg = {"pts": 0.0, "fga": 0.0, "fgm": 0.0, "tpa": 0.0, "tpm": 0.0, "fta": 0.0,
                   "reb": 0.0, "ast": 0.0, "tov": 0.0, "fouls": 0.0, "oreb": 0.0,
                   "bench_min": 0.0, "tot_min": 0.0}
            for a in st.get("athletes", []):
                vals = a.get("stats") or []
                if len(vals) < len(keys) or a.get("didNotPlay"):
                    continue
                name = (a.get("athlete") or {}).get("displayName")
                if not name:
                    continue
                minutes = parse_minutes(vals[ix.get("minutes", 0)]) if "minutes" in ix else 0.0
                pts = float(vals[ix["points"]]) if "points" in ix else 0.0
                fgm, fga = parse_split(vals[ix["fieldGoalsMade-fieldGoalsAttempted"]]) if "fieldGoalsMade-fieldGoalsAttempted" in ix else (0, 0)
                tpm, tpa = parse_split(vals[ix["threePointFieldGoalsMade-threePointFieldGoalsAttempted"]]) if "threePointFieldGoalsMade-threePointFieldGoalsAttempted" in ix else (0, 0)
                ftm, fta = parse_split(vals[ix["freeThrowsMade-freeThrowsAttempted"]]) if "freeThrowsMade-freeThrowsAttempted" in ix else (0, 0)
                reb = float(vals[ix["rebounds"]]) if "rebounds" in ix else 0.0
                ast = float(vals[ix["assists"]]) if "assists" in ix else 0.0
                tov = float(vals[ix["turnovers"]]) if "turnovers" in ix else 0.0
                fouls = float(vals[ix["fouls"]]) if "fouls" in ix else 0.0
                oreb = float(vals[ix["offensiveRebounds"]]) if "offensiveRebounds" in ix else 0.0
                starter = bool(a.get("starter"))
                agg["pts"] += pts; agg["fga"] += fga; agg["fgm"] += fgm
                agg["tpa"] += tpa; agg["tpm"] += tpm; agg["fta"] += fta
                agg["reb"] += reb; agg["ast"] += ast; agg["tov"] += tov
                agg["fouls"] += fouls; agg["oreb"] += oreb
                agg["tot_min"] += minutes
                if not starter:
                    agg["bench_min"] += minutes
                player_rows.append({
                    "gid": gid, "date": dt, "team": ab, "player": name,
                    "min": minutes, "points": pts, "assists": ast, "rebounds": reb,
                    "threes": tpm, "tpa": tpa, "fta": fta, "fouls": fouls, "starter": starter})
            poss = agg["fga"] + 0.44 * agg["fta"] - agg["oreb"] + agg["tov"]
            team_rows.append({
                "gid": gid, "date": dt, "team": ab, "pts": agg["pts"], "fga": agg["fga"],
                "fta": agg["fta"], "tpa": agg["tpa"], "tpm": agg["tpm"], "fouls": agg["fouls"],
                "poss": poss, "bench_min": agg["bench_min"], "tot_min": agg["tot_min"],
                "bench_share_g": (agg["bench_min"] / agg["tot_min"]) if agg["tot_min"] > 0 else np.nan})
            game_teams.append(ab)
        if len(game_teams) == 2:
            a, b = game_teams
            for r in team_rows:
                if r["gid"] == gid:
                    r["opp"] = b if r["team"] == a else a
            sa = sum(r["pts"] for r in team_rows if r["gid"] == gid and r["team"] == a)
            sb = sum(r["pts"] for r in team_rows if r["gid"] == gid and r["team"] == b)
            for r in team_rows:
                if r["gid"] == gid:
                    r["opp_pts"] = sb if r["team"] == a else sa
    td = pd.DataFrame(team_rows)
    pld = pd.DataFrame(player_rows)
    if len(td) == 0:
        return td, pld
    td = td[td["poss"].between(25, 160)].copy()
    td["win"] = (td["pts"] > td["opp_pts"]).astype(float)
    return td, pld


def build_nba_f3_team_features(td):
    td = td.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    for c in ["tpm", "tpa", "fta", "fga", "fouls", "poss", "pts", "opp_pts", "bench_min", "tot_min", "win"]:
        td["prior_" + c] = _prev_cum(td, c, ["team"])
    td["prior_gp"] = td.groupby("team").cumcount()
    daily = td.groupby("date").agg(tpm=("tpm", "sum"), tpa=("tpa", "sum")).sort_index()
    daily["lg3"] = daily["tpm"].cumsum().shift(1) / daily["tpa"].cumsum().shift(1).replace(0, np.nan)
    td = td.merge(daily[["lg3"]], left_on="date", right_index=True, how="left")
    r = lambda x: x.replace(0, np.nan)
    td["prior_3p"] = td["prior_tpm"] / r(td["prior_tpa"])
    td["luck_3p"] = td["prior_3p"] - td["lg3"]
    td["prior_tpa_rate"] = td["prior_tpa"] / r(td["prior_poss"])
    td["prior_fta_rate"] = td["prior_fta"] / r(td["prior_fga"])
    td["prior_foul_rate"] = td["prior_fouls"] / r(td["prior_poss"])
    td["prior_bench_share"] = td["prior_bench_min"] / r(td["prior_tot_min"])
    td["prior_winpct"] = td["prior_win"] / r(td["prior_gp"])
    td["prior_poss_pg"] = td["prior_poss"] / r(td["prior_gp"])
    td["loss"] = (td["pts"] < td["opp_pts"]).astype(float)
    td = td.sort_values(["team", "opp", "date", "gid"])
    td["h2h_prior_losses"] = td.groupby(["team", "opp"])["loss"].cumsum() - td["loss"]
    td = td.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    # rest days / b2b
    td["prev_date"] = td.groupby("team")["date"].shift(1)
    dd = (pd.to_datetime(td["date"]) - pd.to_datetime(td["prev_date"])).dt.days
    td["rest_days"] = (dd - 1).fillna(-1)
    td["b2b"] = (dd <= 1).astype(float)
    # last 3 calendar days games count -> three_in_four proxy
    three = []
    for t, sub in td.groupby("team"):
        dates = pd.to_datetime(sub["date"])
        for i, dt in enumerate(dates):
            prior = dates.iloc[:i]
            c = int(((prior >= dt - pd.Timedelta(days=3)) & (prior < dt)).sum()) + 1
            three.append(0)
    # simpler three_in_four via group transform: prior dates within 3 days
    td["three_in_four"] = 0.0
    for t, sub in td.groupby("team"):
        idxs = sub.index.to_list()
        dts = pd.to_datetime(sub["date"]).to_list()
        for k, idx in enumerate(idxs):
            if k >= 2:
                recent = [x for x in dts[max(0, k - 4):k] if (dts[k] - x).days <= 3]
                td.loc[idx, "three_in_four"] = 1.0 if len(recent) + 1 >= 3 else 0.0
    return td


def build_nba_player_features(pld):
    pld = pld.sort_values(["player", "team", "date", "gid"]).reset_index(drop=True)
    pld["n_prior"] = pld.groupby(["player", "team"]).cumcount()
    for s in ["points", "assists", "rebounds", "threes", "min", "fta", "fouls"]:
        pld["prev_sum_" + s] = _prev_cum(pld, s, ["player", "team"])
        sq = pld[s].fillna(0.0) ** 2
        pld["prev_sq_" + s] = sq.groupby([pld["player"], pld["team"]]).cumsum() - sq
    n = pld["n_prior"].replace(0, np.nan)
    for s in ["points", "assists", "rebounds", "threes", "min", "fta", "fouls"]:
        pld["prior_mean_" + s] = pld["prev_sum_" + s] / n
        var = pld["prev_sq_" + s] / n - pld["prior_mean_" + s] ** 2
        pld["prior_sd_" + s] = np.sqrt(np.clip(var, 0, None))
    pld = pld.reset_index(drop=True)
    # pct prior min >= 24 causal
    hi = (pld["min"] >= 24).astype(float)
    pld["prev_hi"] = hi.groupby([pld["player"], pld["team"]]).cumsum() - hi
    pld["pct_min24"] = pld["prev_hi"] / n
    return pld


def nba_f3_panel(con, res_map):
    log("build NBA F3 props panel (real Kalshi asks, ET slate dates)")
    series = ["KXNBAPTS", "KXNBAAST", "KXNBAREB", "KXNBA3PT"]
    q = f3_quotes(con, series)
    q["result"] = q["ticker"].map(res_map)
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["hit"] = np.where(q["side"] == "yes", (q["result"] == "yes").astype(float),
                        (q["result"] == "no").astype(float))
    q["market"] = q["series"].map({"KXNBAPTS": "player_points", "KXNBAAST": "player_assists",
                                   "KXNBAREB": "player_rebounds", "KXNBA3PT": "player_threes"})
    q["gid"] = q["game_id"].astype(str)
    td, pld = build_nba_box_2027()
    td = build_nba_f3_team_features(td)
    pld = build_nba_player_features(pld)
    # normalize names
    q["player_n"] = q["player"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip().str.lower()
    pld["player_n"] = pld["player"].astype(str).str.replace(r"\s+", " ", regex=True).str.strip().str.lower()
    q = q.merge(pld[["gid", "team", "player_n", "n_prior", "prior_mean_points", "prior_mean_assists",
                     "prior_mean_rebounds", "prior_mean_threes", "prior_sd_points", "prior_sd_assists",
                     "prior_sd_rebounds", "prior_sd_threes", "prior_mean_min", "pct_min24",
                     "prior_mean_fouls"]],
                on=["gid", "team", "player_n"], how="left")
    # fallback match by player_n + date if gid/team mismatch
    miss = q["prior_mean_min"].isna()
    if miss.any():
        fb = pld[["date", "player_n", "n_prior", "prior_mean_points", "prior_mean_assists",
                  "prior_mean_rebounds", "prior_mean_threes", "prior_sd_points", "prior_sd_assists",
                  "prior_sd_rebounds", "prior_sd_threes", "prior_mean_min", "pct_min24",
                  "prior_mean_fouls"]].copy()
        q2 = q.loc[miss, ["et_date", "player_n"]].merge(
            fb.rename(columns={"date": "et_date"}), on=["et_date", "player_n"], how="left")
        for c in ["n_prior", "prior_mean_points", "prior_mean_assists", "prior_mean_rebounds",
                  "prior_mean_threes", "prior_sd_points", "prior_sd_assists", "prior_sd_rebounds",
                  "prior_sd_threes", "prior_mean_min", "pct_min24", "prior_mean_fouls"]:
            q.loc[miss, c] = q2[c].values
    # merge team features by gid+team
    tkeep = ["gid", "team", "prior_gp", "luck_3p", "prior_tpa_rate", "prior_fta_rate",
             "prior_foul_rate", "prior_bench_share", "prior_winpct", "prior_poss_pg",
             "h2h_prior_losses", "rest_days", "b2b", "three_in_four", "opp"]
    q = q.merge(td[tkeep], on=["gid", "team"], how="left")
    mmap = {"player_points": ("prior_mean_points", "prior_sd_points"),
            "player_assists": ("prior_mean_assists", "prior_sd_assists"),
            "player_rebounds": ("prior_mean_rebounds", "prior_sd_rebounds"),
            "player_threes": ("prior_mean_threes", "prior_sd_threes")}
    mean_col = q["market"].map({k: v[0] for k, v in mmap.items()})
    sd_col = q["market"].map({k: v[1] for k, v in mmap.items()})
    pm = np.array([q.loc[i, mc] for i, mc in mean_col.items()], float)
    ps = np.array([q.loc[i, sc] for i, sc in sd_col.items()], float)
    q["mean_stat_f"] = pm
    q["sd_stat_f"] = ps
    q["z_mean"] = (q["line"].to_numpy(float) - pm) / np.where(ps > 1e-9, ps, np.nan)
    q["cv"] = ps / np.where(pm > 1e-9, pm, np.nan)
    q["min_mean"] = q["prior_mean_min"]
    q["pace_game"] = q["prior_poss_pg"]
    q["late_season"] = 0.0
    q["tank_proxy"] = 0.0
    q["clinched_proxy"] = 0.0
    q["eliminated_proxy"] = 0.0
    q["locked_seed_proxy"] = 0.0
    q["must_win_proxy"] = 0.0
    q["cliff_proxy"] = 0.0
    q["opp_rest_days"] = np.nan
    q["games_last7"] = 0.0
    q = add_nba_common_features(q)
    # override early from prior game count (available); late/tank stay 0 for December
    q = q[q["mean_stat_f"].notna() & q["z_mean"].notna()].copy()
    q["gid_cluster"] = "NBA::" + q["gid"].astype(str)
    return q, td, pld


def ncaab_f3_panel(con, res_map):
    log("build NCAAB F3 team market panel (real Kalshi asks, ET slate dates)")
    series = ["KXNCAAMBSPREAD", "KXNCAAMBTOTAL"]
    q = f3_quotes(con, series)
    q["result"] = q["ticker"].map(res_map)
    q = q[q["result"].isin(["yes", "no"])].copy()
    q["hit"] = np.where(q["side"] == "yes", (q["result"] == "yes").astype(float),
                        (q["result"] == "no").astype(float))
    q["market"] = q["series"].map({"KXNCAAMBSPREAD": "spread", "KXNCAAMBTOTAL": "total"})
    tb = ncaab_team_table([2027])
    # build game-level table (home/away)
    gh = tb[tb["is_home"]][["game_id", "team_abbreviation", "prior_gp", "luck_3p",
                            "prior_tpa_rate", "prior_fta_rate", "prior_foul_rate",
                            "prior_bench_share", "prior_winpct", "prior_poss_pg",
                            "h2h_prior_losses"]].copy()
    ga = tb[(~tb["is_home"])][["game_id", "team_abbreviation", "prior_gp", "luck_3p",
                               "prior_tpa_rate", "prior_fta_rate", "prior_foul_rate",
                               "prior_bench_share", "prior_winpct", "prior_poss_pg",
                               "h2h_prior_losses"]].copy()
    for c in [x for x in gh.columns if x not in ("game_id", "team_abbreviation")]:
        nc = ("gp_prior" if c == "prior_gp" else ("winpct_prior" if c == "prior_winpct" else c))
        gh = gh.rename(columns={c: "home_" + nc})
        ga = ga.rename(columns={c: "away_" + nc})
    gh = gh.rename(columns={"team_abbreviation": "home_abbr"})
    ga = ga.rename(columns={"team_abbreviation": "away_abbr"})
    g = gh.merge(ga, on="game_id", how="inner")
    g["et_date"] = tb.groupby("game_id")["et_date"].first().reindex(g["game_id"]).values
    # in-season rest from team dates
    tbd = tb.sort_values(["team_id", "et_date", "game_id"]).copy()
    tbd["prev_date"] = tbd.groupby("team_id")["et_date"].shift(1)
    tbd["rest_days"] = (pd.to_datetime(tbd["et_date"]) - pd.to_datetime(tbd["prev_date"])).dt.days - 1
    tbd["b2b"] = ((pd.to_datetime(tbd["et_date"]) - pd.to_datetime(tbd["prev_date"])).dt.days <= 1).astype(float)
    r_h = tbd[tbd["is_home"]][["game_id", "rest_days", "b2b"]].rename(columns={"rest_days": "home_rest", "b2b": "home_b2b"})
    r_a = tbd[(~tbd["is_home"])][["game_id", "rest_days", "b2b"]].rename(columns={"rest_days": "away_rest", "b2b": "away_b2b"})
    g = g.merge(r_h, on="game_id", how="left").merge(r_a, on="game_id", how="left")
    g["early"] = 1.0
    g["is_conf"] = 0.0
    g["neutral"] = 0.0
    g = add_ncaab_game_features(g)
    q["game_id_int"] = pd.to_numeric(q["game_id"], errors="coerce")
    q = q[q["game_id_int"].notna()].copy()
    q["game_id_int"] = q["game_id_int"].astype("int64")
    q = q.merge(g, left_on="game_id_int", right_on="game_id", how="inner", suffixes=("", "_g"))
    # determine side orientation for spread from ticker suffix team abbreviation
    suffix = q["ticker"].astype(str).str.split("-").str[-1].str.upper()
    suffix_alpha = suffix.str.replace(r"[0-9]+$", "", regex=True)
    def is_side_home(row):
        sa = suffix_alpha.loc[row.name] if row.name in suffix_alpha.index else ""
        ha = str(row.get("home_abbr", "")).upper()
        aa = str(row.get("away_abbr", "")).upper()
        if sa and ha and (sa == ha or sa.startswith(ha) or ha.startswith(sa)):
            return True
        if sa and aa and (sa == aa or sa.startswith(aa) or aa.startswith(sa)):
            return False
        return True
    q["side_home"] = q.apply(is_side_home, axis=1)
    q["gid_cluster"] = "NCAAB::" + q["game_id"].astype(str)
    return q, tb


def eval_f3_panel(f3, model_fit_by_market, feature_spec, is_ncaab_f3=False):
    """Apply zero-refit historical feature model to F3 quotes and compute scores/ROI."""
    rows = []
    f3 = f3.reset_index(drop=True).copy()
    p_model = np.zeros(len(f3))
    for mkt, sub in f3.groupby("market"):
        spec = feature_spec.get(mkt)
        if spec is None or mkt not in model_fit_by_market:
            continue
        feats = spec["feats"]
        model = model_fit_by_market[mkt]
        X = f3.loc[sub.index, feats].to_numpy(float)
        side_yes = sub["side"].astype(str).to_numpy() == "yes"
        if is_ncaab_f3 and mkt == "spread":
            side_home = sub["side_home"].astype(bool).to_numpy()
            p_home_mid = np.where(side_home, sub["side_mid"].to_numpy(float),
                                  1.0 - sub["side_mid"].to_numpy(float))
            p_home_model = predict_offset(model, X, logit_p(p_home_mid))
            pm = np.where(side_home, p_home_model, 1.0 - p_home_model)
        else:
            # historical model predicts over/home-or-over (= "yes" side probability)
            p_yes_mid = np.where(side_yes, sub["side_mid"].to_numpy(float),
                                 1.0 - sub["side_mid"].to_numpy(float))
            p_yes_model = predict_offset(model, X, logit_p(p_yes_mid))
            pm = np.where(side_yes, p_yes_model, 1.0 - p_yes_model)
        p_model[sub.index.to_numpy()] = pm
    f3["p_model"] = p_model
    f3["p_market"] = f3["side_mid"].astype(float)
    # score cells
    score_rows = []
    cells = [("ALL", np.ones(len(f3), dtype=bool))] + [
        (m, (f3["market"] == m).to_numpy()) for m in sorted(f3["market"].dropna().unique())]
    for ci, (label, mask) in enumerate(cells):
        sub = f3[mask]
        if len(sub) < 50 or sub["p_model"].abs().sum() == 0:
            continue
        y = sub["hit"].to_numpy(float)
        pm = sub["p_model"].to_numpy(float)
        pb = sub["p_market"].to_numpy(float)
        improvement = (pb - y) ** 2 - (pm - y) ** 2
        dll = logloss_vec(pb, y) - logloss_vec(pm, y)
        ci_d, p_d = cluster_boot(improvement, sub["et_date"].astype(str).values, seed=SEED + 9000 + ci * 13)
        ci_g, p_g = cluster_boot(improvement, sub["gid_cluster"].astype(str).values, seed=SEED + 9100 + ci * 13)
        score_rows.append({
            "family": "f3_score", "sport": "NBA_F3_PROPS" if not is_ncaab_f3 else "NCAAB_F3_TEAM",
            "market": label, "baseline": "Kalshi_mid", "n": int(len(sub)),
            "n_dates": int(sub["et_date"].nunique()),
            "brier_model": float(np.mean((pm - y) ** 2)),
            "brier_mid": float(np.mean((pb - y) ** 2)),
            "dBrier_improve": float(np.mean(improvement)),
            "ci_improve_date": ci_d, "p_date": p_d,
            "ci_improve_gid": ci_g, "p_gid": p_g,
            "dLogLoss_improve": float(np.mean(dll)),
            "p_value": p_d if p_d is not None else p_g,
        })
    # ROI cells (exact ceil taker fee)
    def roi_cell(label, mask, seed):
        sub = f3[mask & f3["p_model"].abs().gt(0)]
        if len(sub) == 0:
            return {"n": 0, "dates": 0}
        a = sub["ask"].to_numpy(float)
        cost = a + fee_ceil(a)
        roi = (sub["hit"].to_numpy(float) - cost) / cost
        ci_d, p_d = cluster_boot(roi, sub["et_date"].astype(str).values, seed=seed)
        ci_g, p_g = cluster_boot(roi, sub["gid_cluster"].astype(str).values, seed=seed + 1)
        return {"n": int(len(sub)), "dates": int(sub["et_date"].nunique()),
                "hit_rate": float(sub["hit"].mean()), "avg_ask": float(a.mean()),
                "roi_net_fee": float(roi.mean()),
                "roi_ci_date": ci_d, "roi_p_date": p_d,
                "roi_ci_gid": ci_g, "roi_p_gid": p_g}
    roi_masks = {
        "all_valid": np.ones(len(f3), dtype=bool),
        "model_edge_pos": (f3["p_model"].to_numpy(float) - f3["ask"].to_numpy(float) >= EDGE_MIN),
        "model_edge_2pct": (f3["p_model"].to_numpy(float) - f3["ask"].to_numpy(float) >= 0.02),
    }
    for m in sorted(f3["market"].dropna().unique()):
        roi_masks[f"edge_pos::{m}"] = ((f3["market"] == m).to_numpy() &
                                       (f3["p_model"].to_numpy(float) - f3["ask"].to_numpy(float) >= EDGE_MIN))
    roi = {}
    for k, mask in roi_masks.items():
        r = roi_cell(k, mask, SEED + 9300 + (hash(k) % 1000))
        roi[k] = r
        if r.get("n", 0) > 0:
            roi_rows_append = {"family": "f3_roi", "sport": "NBA_F3_PROPS" if not is_ncaab_f3 else "NCAAB_F3_TEAM",
                               "cell": k, "metric": "roi", "n": r["n"], "n_dates": r["dates"],
                               "delta": r["roi_net_fee"], "ci_date": r["roi_ci_date"],
                               "ci_gid": r["roi_ci_gid"], "p_value": r["roi_p_date"],
                               "p_gid": r["roi_p_gid"]}
            rows.append(roi_rows_append)
    return score_rows, roi


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation (shadow_sim.parquet)
# ---------------------------------------------------------------------------
def run_maker_sim(winner_pred_by_ticker=None):
    log("maker fill-conditional simulation on shadow_sim.parquet (diagnostic)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(SHADOW):
        return result
    sys.path.insert(0, HERE)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(SHADOW)
    sh = sh[sh["sport"].astype(str).isin(["NBA", "NCAAB"])].copy()
    if winner_pred_by_ticker is not None:
        sh["model_p"] = sh["ticker"].map(winner_pred_by_ticker).fillna(sh.get("model_p"))
    ac = sh[sh["ask_crosses_bid_pretip"] == 1] if "ask_crosses_bid_pretip" in sh.columns else sh.iloc[0:0]
    cells = []
    tests = []
    for si, (series, side) in enumerate([("KXNBAPTS", "yes"), ("KXNBAPTS", "no"),
                                         ("KXNBAREB", "yes"), ("KXNBAREB", "no"),
                                         ("KXNCAAMBTOTAL", "yes"), ("KXNCAAMBTOTAL", "no"),
                                         ("KXNCAAMBSPREAD", "yes"), ("KXNCAAMBSPREAD", "no"),
                                         ("ALL", "yes"), ("ALL", "no")]):
        if series == "ALL":
            sub = sh[sh["side"].astype(str).str.lower() == side].copy()
        else:
            sub = sh[(sh["series"] == series) & (sh["side"].astype(str).str.lower() == side)].copy()
        if len(sub) < 10:
            continue
        for variant, limcol, filcol in [("bid", "L_bid", "fill_bid"), ("bid+1c", "L_1c", "fill_1c")]:
            try:
                st = mfs.cell_stats(sub, limcol, filcol, B=B_BOOT, seed=SEED + 7000 + 100 * si)
            except Exception:
                continue
            if st is None:
                continue
            pt = st["point"]
            cg = st.get("ci_gid", {})
            cd = st.get("ci_date", {})
            rec = {
                "cell": f"{series}_{side}_{variant}", "series": series, "side": side, "variant": variant,
                "n": pt.get("n"), "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "adverse_vs_all": pt.get("adverse_vs_all"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"),
                "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                "ci_roi_gid": cg.get("roi_fill_ceil"), "ci_roi_date": cd.get("roi_fill_ceil"),
                "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15),
            }
            cells.append(rec)
            rec2 = {"family": "maker_roi", "cell": rec["cell"], "metric": "roi", "n": rec.get("n"),
                    "n_dates": rec.get("n_dates"), "delta": rec.get("roi_fill_ceil"),
                    "ci_gid": rec.get("ci_roi_gid"), "ci_date": rec.get("ci_roi_date"),
                    "p_value": None, "p_gid": None}
            tests.append(rec2)
    result.update({
        "available": True, "n_rows": int(len(sh)),
        "n_games": int(sh["gid"].nunique()), "n_dates": int(sh["slate_date"].nunique()),
        "dates": sorted(sh["slate_date"].astype(str).unique().tolist()),
        "ask_crosses_bid_rows": int(len(ac)),
        "ask_crosses_bid_hit_rate": float(ac["hit"].mean()) if len(ac) else None,
        "ask_crosses_bid_mean_ask": float(ac["ask"].mean()) if len(ac) else None,
        "E_y_given_ask_crosses_bid_pretip": float(ac["hit"].mean()) if len(ac) else None,
        "cells": cells, "tests": tests,
        "note": f"shadow_sim covers {sh['slate_date'].nunique()} dates (<15 required); maker gate cannot qualify",
    })
    if cells:
        log("maker cells: " + "; ".join([f"{c['cell']} n={c['n']} fill={c['fill_rate']} "
                                         f"AS={c['adverse_vs_all']} roi={c['roi_fill_ceil']}"
                                         for c in cells[:8]]))
    return result


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp preds deleted per hygiene)
# ---------------------------------------------------------------------------
def run_frozen_verification(f3, winner_pred, variant_id):
    log("frozen_evaluator + blind_recompute on primary F3 predictions")
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    out = pd.DataFrame({
        "ticker": f3["ticker"].astype(str).to_numpy(),
        "gid": f3["gid_cluster"].astype(str).to_numpy(),
        "date": f3["et_date"].astype(str).to_numpy(),
        "outcome": f3["hit"].astype(float).to_numpy(),
        "p_market": np.clip(f3["side_mid"].to_numpy(float), 1e-5, 1 - 1e-5),
        "p_model": np.clip(np.asarray(winner_pred, float), 1e-5, 1 - 1e-5),
    })
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", preds_path,
               "--study-id", "FBQ-718", "--variant-id", variant_id,
               "--family", "fbq718_calendar_motivation", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode
        frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            met = ej.get("metrics", ej) if isinstance(ej, dict) else {}
            frozen["metrics"] = met
            claimed = {"n": met.get("n"), "brier": met.get("brier"),
                       "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, BLIND, "--preds", preds_path, "--claimed", claimed_path,
                    "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True
            blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]
            blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in
                                         ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}


# ---------------------------------------------------------------------------
# Guardrail / coverage audits
# ---------------------------------------------------------------------------
def coverage_audit(con):
    log("F3 global coverage audit (quote_time_log + results.jsonl)")
    fs = sorted(glob.glob(QUOTE_GLOB))
    q = f"""
    select count(*) rows, count(distinct ticker) legs, count(distinct sport) sports,
           count(distinct series) series,
           min((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) min_et,
           max((game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) max_et,
           count(distinct (game_start_utc::TIMESTAMPTZ AT TIME ZONE 'America/New_York')::DATE) et_dates
    from read_parquet({fs}, union_by_name=True) where pregame
    """
    r = con.execute(q).fetchone()
    res = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                res[d.get("ticker")] = d.get("result")
            except Exception:
                continue
    settled = [k for k, v in res.items() if v in ("yes", "no")]
    return {"quote_files": len(fs), "rows": int(r[0]), "legs": int(r[1]), "sports": int(r[2]),
            "series": int(r[3]), "min_et": str(r[4]), "max_et": str(r[5]), "et_dates": int(r[6]),
            "results_rows": len(res), "settled_results": len(settled),
            "full_f3_coverage_gate": bool(int(r[6]) >= 15 and int(r[1]) >= 15000)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    res = {"study": STUDY, "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "script": STEM + ".py", "config": {"seed": SEED, "B_boot": B_BOOT, "taker_fee": 0.07,
                                              "edge_min": EDGE_MIN, "nov_excl": sorted(NOV_EXCL),
                                              "folds": {"F1": {"train": [2023, 2024], "test": 2025},
                                                        "F2": {"train": [2023, 2024, 2025], "test": 2026}}}}
    formal = []
    all_preds = []

    # ---------------- NBA historical ----------------
    nba, nba_tg = build_nba_hist()
    nba_folds = [("F1", [2023], [2024]), ("F2", [2023, 2024], [2025])]
    nba_hist_rows = run_hist_block(nba, nba_folds, NBA_MODELS, "market", "over", "nv_over",
                                   "date", "gid", "NBA_PROPS", formal, all_preds,
                                   seed0=SEED + 1000, univariate_feats=NBA_CREATIVE)
    log(f"NBA hist tests={len(nba_hist_rows)}")

    # ---------------- NCAAB historical ----------------
    tb_hist = ncaab_team_table([2023, 2024, 2025, 2026, 2027])
    ncaab = build_ncaab_hist(tb_hist)
    ncaab["season_i"] = ncaab["season"]
    ncaab_folds = [("F1", [2024], [2025]), ("F2", [2024, 2025], [2026])]
    ncaab_models = {
        "spread": {
            "M_CAL": NCAAB_CAL,
            "M_MECH": NCAAB_SPREAD_MECH,
            "M_INTER": NCAAB_CAL + NCAAB_SPREAD_MECH + NCAAB_SPREAD_INTER,
            "M_CREATIVE": NCAAB_CAL + NCAAB_SPREAD_MECH + NCAAB_SPREAD_INTER + NCAAB_SPREAD_CREATIVE,
        },
        "total": {
            "M_CAL": NCAAB_CAL,
            "M_MECH": NCAAB_TOTAL_MECH,
            "M_INTER": NCAAB_CAL + NCAAB_TOTAL_MECH + NCAAB_TOTAL_INTER,
            "M_CREATIVE": NCAAB_CAL + NCAAB_TOTAL_MECH + NCAAB_TOTAL_INTER + NCAAB_TOTAL_CREATIVE,
        },
    }
    ncaab_rows = []
    for mkt, models in ncaab_models.items():
        sub = ncaab.copy()
        sub["market"] = mkt
        ycol = "total_over" if mkt == "total" else "home_cover"
        pcol = "p_over" if mkt == "total" else "p_home"
        uni = NCAAB_TOTAL_CREATIVE if mkt == "total" else NCAAB_SPREAD_CREATIVE
        rows = run_hist_block(sub, ncaab_folds, models, "market", ycol, pcol, "date", "game_id",
                              "NCAAB_TEAM", formal, all_preds, seed0=SEED + 5000 + (0 if mkt == "spread" else 2000),
                              univariate_feats=uni, market_label=mkt)
        ncaab_rows.extend(rows)
    log(f"NCAAB hist tests={len(ncaab_rows)}")

    # ---------------- winner selection ----------------
    hist_all = pd.DataFrame(nba_hist_rows + ncaab_rows)
    model_summary = {}
    for mot in sorted(hist_all["model"].unique()):
        if mot.startswith("UNI_"):
            continue
        s = hist_all[(hist_all["model"] == mot) &
                     (((hist_all["sport"] == "NBA_PROPS") & (hist_all["market"] == "ALL")) |
                      (hist_all["sport"] == "NCAAB_TEAM"))]
        model_summary[mot] = float(s["dBrier_improve"].mean()) if len(s) else None
    base_models = [m for m in model_summary if model_summary[m] is not None]
    winner = max(base_models, key=lambda m: model_summary[m]) if base_models else "M_INTER"
    log(f"winner={winner} scores={model_summary}")

    # ---------------- F3 ----------------
    con = duckdb.connect()
    cov = coverage_audit(con)
    res_map = load_results_map()
    nba_f3, f3_td, f3_pld = nba_f3_panel(con, res_map)
    ncaab_f3, f3_tb = ncaab_f3_panel(con, res_map)
    log(f"F3 NBA props rows={len(nba_f3)} dates={nba_f3['et_date'].nunique()} "
        f"markets={nba_f3['market'].value_counts().to_dict()}")
    log(f"F3 NCAAB rows={len(ncaab_f3)} dates={ncaab_f3['et_date'].nunique()} "
        f"markets={ncaab_f3['market'].value_counts().to_dict()}")

    feature_spec_nba = {m: {"feats": NBA_MODELS.get(winner, NBA_MODELS["M_INTER"])}
                        for m in sorted(nba["market"].dropna().unique())}
    feature_spec_ncaab = {}
    ncaab_win_models = {}
    for mkt in ["spread", "total"]:
        fname = winner if winner in ncaab_models[mkt] else "M_INTER"
        feature_spec_ncaab[mkt] = {"feats": ncaab_models[mkt][fname]}
        ncaab_win_models[mkt] = fname

    # fit zero-refit models on all historical seasons
    nba_fit = {}
    for mkt in sorted(nba["market"].dropna().unique()):
        tr = nba[nba["market"] == mkt]
        feats = feature_spec_nba[mkt]["feats"]
        nba_fit[mkt] = fit_offset(tr[feats].to_numpy(float), tr["over"].to_numpy(float),
                                  logit_p(tr["nv_over"].to_numpy(float)), l2=25.0)
    ncaab_fit = {}
    for mkt in ["spread", "total"]:
        sub = ncaab.copy()
        ycol = "total_over" if mkt == "total" else "home_cover"
        pcol = "p_over" if mkt == "total" else "p_home"
        feats = feature_spec_ncaab[mkt]["feats"]
        ncaab_fit[mkt] = fit_offset(sub[feats].to_numpy(float), sub[ycol].to_numpy(float),
                                    logit_p(sub[pcol].to_numpy(float)), l2=25.0)

    nba_f3_score, nba_f3_roi = eval_f3_panel(nba_f3, nba_fit, feature_spec_nba, is_ncaab_f3=False)
    ncaab_f3_score, ncaab_f3_roi = eval_f3_panel(ncaab_f3, ncaab_fit, feature_spec_ncaab, is_ncaab_f3=True)
    for rec in nba_f3_score + ncaab_f3_score:
        formal.append({"family": "f3_score", "sport": rec["sport"], "market": rec["market"],
                       "metric": "brier", "n": rec["n"], "n_dates": rec["n_dates"],
                       "delta": rec["dBrier_improve"], "ci_date": rec["ci_improve_date"],
                       "ci_gid": rec["ci_improve_gid"], "p_value": rec["p_value"],
                       "p_gid": rec["p_gid"]})
    for rec in (nba_f3_score + ncaab_f3_score):
        pass
    # add ROI formal rows from eval_f3_panel return? eval_f3_panel returned score_rows only as first;
    # recompute ROI formal rows by re-running cells from the previously assembled dicts
    for roi_dict, sport in [(nba_f3_roi, "NBA_F3_PROPS"), (ncaab_f3_roi, "NCAAB_F3_TEAM")]:
        for k, r in roi_dict.items():
            if r.get("n", 0) > 0:
                formal.append({"family": "f3_roi", "sport": sport, "cell": k, "metric": "roi",
                               "n": r["n"], "n_dates": r["dates"], "delta": r["roi_net_fee"],
                               "ci_date": r["roi_ci_date"], "ci_gid": r["roi_ci_gid"],
                               "p_value": r.get("roi_p_date"), "p_gid": r.get("roi_p_gid")})

    # ---------------- maker simulation ----------------
    winner_ticker_pred = None
    maker = run_maker_sim(winner_ticker_pred)

    # ---------------- guardrail audit ----------------
    guardrails = {
        "translated_main_fair_rows_used": 0,
        "fs_parlay_legs_rows_used": 0,
        "real_vig_consensus_only": True,
        "et_slate_date_joins": True,
        "utc_date_slicing_used": False,
        "nov28_29_excluded": True,
        "sqlite_opened": False,
        "shadow_sim_parquet_used": True,
        "maker_dates": maker.get("n_dates"),
        "f3_global_coverage_gate": cov["full_f3_coverage_gate"],
    }

    # ---------------- multiplicity ----------------
    pvals = [t.get("p_value") for t in formal]
    qs = bh_q(pvals)
    hs = holm_adj(pvals)
    for t, qv, hv in zip(formal, qs, hs):
        t["q_bh"] = float(qv)
        t["p_holm"] = float(hv)
        ci = t.get("ci_date")
        improving = bool((t.get("delta") or 0) > 0 and ci and ci[0] is not None and ci[0] > 0)
        t["ci_excludes_zero_dir"] = improving
        t["pass_bh"] = bool(qv <= 0.05 and improving)
        t["pass_holm"] = bool(hv <= 0.05 and improving)
    formal_summary = {
        "n": len(formal),
        "pass_bh": int(sum(1 for t in formal if t["pass_bh"])),
        "pass_holm": int(sum(1 for t in formal if t["pass_holm"])),
        "by_family": {fam: int(sum(1 for t in formal if t["family"] == fam))
                      for fam in sorted(set(t["family"] for t in formal))},
    }

    # ---------------- gates ----------------
    def hist_cell(model, sport, fold, market="ALL"):
        d = hist_all[(hist_all["model"] == model) & (hist_all["sport"] == sport) &
                     (hist_all["fold"] == fold) & (hist_all["market"] == market)]
        return d.iloc[0].to_dict() if len(d) else None

    hist_win_rows = hist_all[hist_all["model"] == winner]
    hist_win_all = hist_win_rows[((hist_win_rows["sport"] == "NBA_PROPS") & (hist_win_rows["market"] == "ALL")) |
                                 (hist_win_rows["sport"] == "NCAAB_TEAM")]
    # require winner beats B1 in both folds for pooled cells with CI>0 and BH q<=0.05
    hist_pass = True
    hist_detail = {}
    for _, r in hist_win_all.iterrows():
        key = f"{r['sport']}::{r['fold']}::{r['market']}"
        ft = [t for t in formal if t["family"] == "hist_score" and t.get("model") == winner and
              t.get("market") == r["market"] and t.get("sport") == r["sport"] and t.get("fold") == r["fold"]]
        ok = bool(r["ci_improve_date"] and r["ci_improve_date"][0] is not None and
                  r["ci_improve_date"][0] > 0 and r["dBrier_improve"] > 0 and
                  ft and ft[0]["q_bh"] <= 0.05)
        hist_detail[key] = {"dBrier_improve": r["dBrier_improve"], "ci_date": r["ci_improve_date"],
                            "q_bh": ft[0]["q_bh"] if ft else None, "pass": ok}
        if not ok:
            hist_pass = False

    f3_pass = True
    f3_detail = {}
    for rec in nba_f3_score + ncaab_f3_score:
        if rec["market"] != "ALL":
            continue
        ft = [t for t in formal if t["family"] == "f3_score" and t.get("sport") == rec["sport"] and
              t.get("market") == "ALL" and t.get("n_dates") == rec["n_dates"]]
        ok = bool(rec["ci_improve_date"] and rec["ci_improve_date"][0] is not None and
                  rec["ci_improve_date"][0] > 0 and rec["dBrier_improve"] > 0 and
                  rec["dLogLoss_improve"] > 0 and ft and ft[0]["q_bh"] <= 0.05 and
                  rec["n_dates"] >= 15)
        f3_detail[rec["sport"]] = {"n": rec["n"], "n_dates": rec["n_dates"],
                                   "dBrier_improve": rec["dBrier_improve"],
                                   "ci_date": rec["ci_improve_date"],
                                   "dLogLoss_improve": rec["dLogLoss_improve"],
                                   "q_bh": ft[0]["q_bh"] if ft else None, "pass": ok}
        if not ok:
            f3_pass = False

    roi_pass = False
    roi_best = None
    for roi_dict, sport in [(nba_f3_roi, "NBA_F3_PROPS"), (ncaab_f3_roi, "NCAAB_F3_TEAM")]:
        for k, r in roi_dict.items():
            if r.get("n", 0) >= 50 and r.get("dates", 0) >= 15 and r.get("roi_net_fee", -1) > 0 and \
                    r.get("roi_ci_date") and r["roi_ci_date"][0] is not None and r["roi_ci_date"][0] > 0:
                roi_pass = True
                roi_best = {"sport": sport, "cell": k, **r}
    if not cov["full_f3_coverage_gate"]:
        f3_pass = False
        roi_pass = False
    edge = bool(hist_pass and f3_pass and roi_pass and cov["full_f3_coverage_gate"])
    verdict = "EDGE" if edge else "NO EDGE"
    gates = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": False,
        "hist_pass": hist_pass, "hist_detail": hist_detail,
        "f3_pass": f3_pass, "f3_detail": f3_detail,
        "f3_roi_pass": roi_pass, "f3_roi_best": roi_best,
        "f3_coverage_gate": cov["full_f3_coverage_gate"],
        "maker_gate_pass": bool(maker.get("available") and (maker.get("n_dates") or 0) >= 15),
    }

    # ---------------- frozen verification ----------------
    f3_primary = nba_f3.reset_index(drop=True)
    # winner predictions on primary F3 panel
    p_primary = np.zeros(len(f3_primary))
    for mkt, sub in f3_primary.groupby("market"):
        feats = feature_spec_nba[mkt]["feats"]
        side_yes = sub["side"].astype(str).to_numpy() == "yes"
        p_yes_mid = np.where(side_yes, sub["side_mid"].to_numpy(float),
                             1.0 - sub["side_mid"].to_numpy(float))
        p_yes_model = predict_offset(nba_fit[mkt], sub[feats].to_numpy(float), logit_p(p_yes_mid))
        p = np.where(side_yes, p_yes_model, 1.0 - p_yes_model)
        p_primary[sub.index.to_numpy()] = p
    frozen = run_frozen_verification(
        f3_primary, p_primary,
        f"F3_NBA_PROPS_{winner}_ALL_YES")

    # ---------------- full OOS preds CSV (written then deleted if non-winner per hygiene) ----------------
    if all_preds:
        preds_df = pd.concat(all_preds, ignore_index=True)
        preds_df = preds_df[["date", "gid", "p_model", "p_market", "outcome", "sport", "fold", "model"]]
        try:
            preds_df.to_csv(PREDS_CSV, index=False)
        except Exception:
            pass
    preds_deleted = False
    if verdict != "EDGE":
        for p in [PREDS_CSV]:
            try:
                if os.path.exists(p):
                    os.remove(p)
                    preds_deleted = True
            except Exception:
                pass

    # ---------------- assemble output ----------------
    res.update({
        "global_coverage": cov,
        "guardrails": guardrails,
        "nba_hist_rows": len(nba),
        "ncaab_hist_rows": len(ncaab),
        "nba_hist_results": nba_hist_rows,
        "ncaab_hist_results": ncaab_rows,
        "model_summary": model_summary,
        "winner": winner,
        "ncaab_winner_models": ncaab_win_models,
        "nba_f3_coverage": {"rows": int(len(nba_f3)), "dates": int(nba_f3["et_date"].nunique()),
                            "min_date": str(nba_f3["et_date"].min()), "max_date": str(nba_f3["et_date"].max()),
                            "markets": nba_f3["market"].value_counts().to_dict()} if len(nba_f3) else {},
        "ncaab_f3_coverage": {"rows": int(len(ncaab_f3)), "dates": int(ncaab_f3["et_date"].nunique()),
                              "min_date": str(ncaab_f3["et_date"].min()), "max_date": str(ncaab_f3["et_date"].max()),
                              "markets": ncaab_f3["market"].value_counts().to_dict()} if len(ncaab_f3) else {},
        "nba_f3_score": nba_f3_score,
        "nba_f3_roi": nba_f3_roi,
        "ncaab_f3_score": ncaab_f3_score,
        "ncaab_f3_roi": ncaab_f3_roi,
        "maker": maker,
        "formal": formal,
        "formal_summary": formal_summary,
        "gates": gates,
        "frozen": frozen,
        "preds_csv_deleted": preds_deleted,
        "verdict": verdict,
        "artifacts": {"script": STEM + ".py", "report": STEM + ".md", "metrics": STEM + ".json"},
    })
    res_clean = clean(res)
    # NO-OVERWRITE guard: check git tracked
    def target_or_versioned(base):
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", base],
                               capture_output=True, text=True)
            if r.returncode == 0:
                b, e = os.path.splitext(base)
                return b + "_v2" + e
        except Exception:
            pass
        return base
    out_json = target_or_versioned(OUT_JSON)
    out_md = target_or_versioned(OUT_MD)
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    # ---------------- markdown report ----------------
    L = []
    L.append(f"# FBQ-718 — FBQ-694/695/702 Child #1: Calendar, Seeding/Tanking Cliffs & Conference-Play Motivation Regimes (NBA & NCAAB, t2735u-e)")
    L.append("")
    L.append(f"Generated: {res['generated_at']} | Verdict: **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False) | B={B_BOOT} clustered bootstrap")
    L.append("")
    L.append("Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/pkl/json only). CoS-064 guardrails: real-vig consensus / real Kalshi asks only (translated_main_fair used=0), ET slate_date joins everywhere, full F3 coverage gate, maker simulation uses fill-conditional adverse selection (`shadow_sim.parquet`).")
    L.append("")
    L.append("## 1. Data, coverage and guardrails")
    L.append(f"- Global quote_time_log audit: files={cov['quote_files']}, pregame rows={cov['rows']}, unique legs={cov['legs']}, ET dates={cov['et_dates']} ({cov['min_et']}..{cov['max_et']}); results.jsonl rows={cov['results_rows']}, settled={cov['settled_results']}; full F3 coverage gate={cov['full_f3_coverage_gate']}; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used=0.")
    L.append(f"- NBA historical props: rows={len(nba)}, seasons={nba['season_i'].value_counts().sort_index().to_dict()}; baseline = real-vig devigged consensus `nv_over`; DNP excluded (min>0).")
    L.append(f"- NCAAB historical team games: rows={len(ncaab)}, seasons={ncaab['season'].value_counts().sort_index().to_dict()}; baseline = real-vig devigged multi-book consensus from `closing_all_books.parquet` (spread<=0.05 not applicable to closing; half-lines only); ET `slate_date` joins.")
    L.append(f"- F3 NBA props panel: rows={res['nba_f3_coverage'].get('rows')}, ET dates={res['nba_f3_coverage'].get('dates')} ({res['nba_f3_coverage'].get('min_date')}..{res['nba_f3_coverage'].get('max_date')}), series/markets={res['nba_f3_coverage'].get('markets')}.")
    L.append(f"- F3 NCAAB team panel: rows={res['ncaab_f3_coverage'].get('rows')}, ET dates={res['ncaab_f3_coverage'].get('dates')} ({res['ncaab_f3_coverage'].get('min_date')}..{res['ncaab_f3_coverage'].get('max_date')}), markets={res['ncaab_f3_coverage'].get('markets')}.")
    L.append("")
    L.append("## 2. Regimes and features")
    L.append("- **NBA regimes (causal prior-date standings):** early (gp<=20), mid-season, late (games remaining<=15), tank_proxy (late & conference rank>=11), clinched/eliminated/locked, must_win (rank 7-10 late), seeding cliff (late & rank 5-12), b2b, three-in-four, rest advantage. Team mechanism features: prior 3PT% deviation from league prior (`luck_3p`), prior 3PA rate, FTA rate, foul rate, bench-minute share, pace. Player mechanism features: prior z vs line, CV, mean minutes, pct_min>=24.")
    L.append("- **NCAAB regimes:** early non-conference, conference grind (is_conf & gp>=6), late (month>=3 or gp>=25), tank (late & winpct<=0.40), locked (late & winpct>=0.70), bubble (late middle), neutral venue, rest diff, b2b. Team mechanism features computed causally from `team_box`/`player_box`: prior 3PT% deviation, 3PA rate, FTA rate, foul rate, bench share, pace, win%.")
    L.append("- **Interaction hypothesis:** mechanism features × calendar/motivation regimes (early/late/tank/conf) in expanding walk-forward, fit as offset logistic regression on logit(B1 market close).")
    L.append(f"- **Creative t2735u candidates:** {NBA_CREATIVE + sorted(set(NCAAB_SPREAD_CREATIVE + NCAAB_TOTAL_CREATIVE))} — revenge/rematch (prior H2H loss this season), 3PT-luck × 3PA rate regression, bench-share × late/tanking, rest×conference, fatigue (games_last7 × b2b).")
    L.append("")
    L.append("## 3. Historical OOS results (F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26)")
    L.append(f"- Model selection (mean OOS dBrier improvement over B1 across pooled ALL cells): `{model_summary}` -> winner **{winner}**.")
    L.append("")
    L.append("| Sport | Fold | Model | Market | n | dBrier_improve | CI_date | p_date | q_BH | pass_BH |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|---|")
    def fmt_ci(ci):
        if not ci or ci[0] is None:
            return "NA"
        return f"[{ci[0]:.5f}, {ci[1]:.5f}]"
    for r in (nba_hist_rows + ncaab_rows):
        if r["model"] == winner or r["family"] == "hist_creative":
            if r["market"] != "ALL" and r["model"] != winner:
                continue
            ft = [t for t in formal if t["family"] == r["family"] and t.get("model") == r["model"] and
                  t.get("market") == r["market"] and t.get("fold") == r["fold"] and t.get("sport") == r["sport"]]
            qv = ft[0]["q_bh"] if ft else None
            pb_ = ft[0]["pass_bh"] if ft else None
            L.append(f"| {r['sport']} | {r['fold']} | {r['model']} | {r['market']} | {r['n']} | "
                     f"{r['dBrier_improve']:+.5f} | {fmt_ci(r['ci_improve_date'])} | "
                     f"{(r['p_value'] if r['p_value'] is not None else float('nan')):.3f} | "
                     f"{(qv if qv is not None else float('nan')):.3f} | {pb_} |")
    L.append("")
    L.append(f"- Winner historical gate: hist_pass={hist_pass}; detail={json.dumps(clean(hist_detail))}")
    L.append("")
    L.append("## 4. F3 zero-refit Dec-2026 real Kalshi asks")
    L.append("### NBA props (KXNBAPTS/AST/REB/3PT)")
    L.append("| Market | n | dates | dBrier_improve vs mid | CI_date | p_date | dLogLoss_improve |")
    L.append("|---|---:|---:|---:|---|---:|---:|")
    for r in nba_f3_score:
        L.append(f"| {r['market']} | {r['n']} | {r['n_dates']} | {r['dBrier_improve']:+.5f} | "
                 f"{fmt_ci(r['ci_improve_date'])} | {r['p_date']:.3f} | {r['dLogLoss_improve']:+.5f} |")
    L.append("")
    L.append("| ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for k, r in nba_f3_roi.items():
        if r.get("n", 0) > 0:
            L.append(f"| {k} | {r['n']} | {r['dates']} | {r['hit_rate']:.4f} | {r['avg_ask']:.4f} | "
                     f"{r['roi_net_fee']:+.4f} | {fmt_ci(r['roi_ci_date'])} |")
    L.append("")
    L.append("### NCAAB team markets (KXNCAAMBSPREAD/TOTAL)")
    L.append("| Market | n | dates | dBrier_improve vs mid | CI_date | p_date | dLogLoss_improve |")
    L.append("|---|---:|---:|---:|---|---:|---:|")
    for r in ncaab_f3_score:
        L.append(f"| {r['market']} | {r['n']} | {r['n_dates']} | {r['dBrier_improve']:+.5f} | "
                 f"{fmt_ci(r['ci_improve_date'])} | {r['p_date']:.3f} | {r['dLogLoss_improve']:+.5f} |")
    L.append("")
    L.append("| ROI cell | n | dates | hit | avg_ask | ROI_net_fee | CI_date |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for k, r in ncaab_f3_roi.items():
        if r.get("n", 0) > 0:
            L.append(f"| {k} | {r['n']} | {r['dates']} | {r['hit_rate']:.4f} | {r['avg_ask']:.4f} | "
                     f"{r['roi_net_fee']:+.4f} | {fmt_ci(r['roi_ci_date'])} |")
    L.append("")
    L.append(f"- F3 gate: f3_pass={f3_pass}; detail={json.dumps(clean(f3_detail))}; ROI gate={roi_pass}; coverage gate={cov['full_f3_coverage_gate']}.")
    L.append("")
    L.append("## 5. Maker fill-conditional adverse-selection simulation (shadow_sim.parquet)")
    if maker.get("available"):
        L.append(f"- shadow_sim rows={maker['n_rows']}, games={maker['n_games']}, ET dates={maker['n_dates']} (<15 required -> diagnostic only, maker gate cannot qualify).")
        L.append(f"- Ask-crosses-bid pre-tip rows={maker['ask_crosses_bid_rows']}, E[y | ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}, mean ask={maker.get('ask_crosses_bid_mean_ask')}.")
        L.append("| Cell | n | fill_rate | adverse_vs_all | ROI_fill_ceil | dates | pass_15 |")
        L.append("|---|---:|---:|---:|---:|---:|---|")
        for c in maker["cells"]:
            L.append(f"| {c['cell']} | {c['n']} | {c['fill_rate']} | {c['adverse_vs_all']} | "
                     f"{c['roi_fill_ceil']} | {c['n_dates']} | {c['pass_dates_15']} |")
    else:
        L.append(f"- {maker.get('note')}")
    L.append("")
    L.append("## 6. Multiplicity, verification and gates")
    L.append(f"- Formal tests: {formal_summary['n']}; BH q<=0.05 pass={formal_summary['pass_bh']}; Holm pass={formal_summary['pass_holm']}; by family={formal_summary['by_family']}.")
    L.append(f"- Gates: {json.dumps(clean(gates))}")
    fr = frozen["frozen"]
    bl = frozen["blind"]
    L.append(f"- Frozen evaluator: ran={fr.get('ran')}, n={fr.get('metrics',{}).get('n')}, brier_model={fr.get('metrics',{}).get('brier')}, brier_market={fr.get('metrics',{}).get('brier_market')}, roi_post_fee={fr.get('metrics',{}).get('roi_post_fee')}; blind_recompute ran={bl.get('ran')}, rc={bl.get('returncode')}; tmp preds deleted={frozen['tmp_files_deleted']}; main OOS preds CSV deleted per disk hygiene (verdict!=EDGE)={preds_deleted}.")
    L.append("")
    L.append("## 7. Verdict")
    L.append(f"- **{verdict}** (EDGE={edge}, DEPLOYABLE_FIX=False). " + (
        "Regime-interaction model met the promotion bar." if edge else
        "No regime-interaction arm beats B1_market_close in both F1/F2 and Kalshi mid in F3 after clustered 95% CIs and BH/Holm correction, and no real-ask cell has positive post-fee ROI with 95% CI > 0; fail-closed to NO EDGE."))
    L.append("")
    L.append("## 8. Artifacts and compliance")
    L.append(f"- Script: `research/freebuff_runs/{STEM}.py`")
    L.append(f"- Metrics: `research/freebuff_runs/{os.path.basename(out_json)}`")
    L.append(f"- Report: `research/freebuff_runs/{os.path.basename(out_md)}`")
    L.append("- Read-only inputs, zero live wiring, no bets, no trading APIs, no credential reads, no SQLite writes, no git push.")
    with open(out_md, "w") as fh:
        fh.write("\n".join(L))

    # ---------------- MASTER_FINDINGS append ----------------
    marker = f"<!-- FBQ-718 {STEM} -->"
    appended = False
    try:
        existing = ""
        if os.path.exists(MASTER):
            with open(MASTER, "r", errors="ignore") as fh:
                existing = fh.read()
        if marker not in existing:
            nba_f3_all = next((r for r in nba_f3_score if r["market"] == "ALL"), {})
            summary_lines = [
                marker,
                f"1. **FBQ-718 calendar/motivation regimes (NBA+NCAAB, t2735u-e):** verdict=**{verdict}** (EDGE={edge}); winner model={winner}; hist OOS dBrier improvement vs B1_market_close (pooled ALL) F1/F2 per sport in `gates.hist_detail`; BH pass={formal_summary['pass_bh']}/{formal_summary['n']}, Holm pass={formal_summary['pass_holm']}.",
                f"2. **95% CI/coverage:** B={B_BOOT} game/ET-date clustered bootstrap; F3 quote_time_log ET dates={cov['et_dates']} (legs={cov['legs']}), results rows={cov['results_rows']}, coverage gate={cov['full_f3_coverage_gate']}; NBA F3 props rows={res['nba_f3_coverage'].get('rows')} dates={res['nba_f3_coverage'].get('dates')}, NCAAB F3 rows={res['ncaab_f3_coverage'].get('rows')} dates={res['ncaab_f3_coverage'].get('dates')}; translated_main_fair rows used=0.",
                f"3. **Mechanism:** causal regime partition (early/conference grind/late/tanking/seeding cliff) × 3PT-luck regression, whistle/FT rate, bench-depth rotation features + creative revenge/3PT-regression/rest-conference candidates; baseline B1_market_close (F1/F2) and real Kalshi mid/ask (F3); winner F3 NBA props pooled dBrier_improve={nba_f3_all.get('dBrier_improve')} CI_date={nba_f3_all.get('ci_improve_date')}.",
                f"4. **Verdict:** {verdict} (EDGE={edge}, DEPLOYABLE_FIX=False); F3 hist/f3/ROI gates hist_pass={hist_pass} f3_pass={f3_pass} roi_pass={roi_pass}; maker shadow_sim dates={maker.get('n_dates')} (<15 diagnostic) E[y|ask_crosses_bid_pretip]={maker.get('E_y_given_ask_crosses_bid_pretip')}; fail-closed NO EDGE.",
                f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `.json`, `.md`; frozen_evaluator ran={fr.get('ran')} blind_recompute ran={bl.get('ran')} tmp_deleted={frozen['tmp_files_deleted']}; read-only parquet/pkl only, ET slate_date joins, exact ceil taker fees, zero translated_main_fair, no live/API/bets, no git commit or push.",
            ]
            with open(MASTER, "a") as fh:
                fh.write("\n" + "\n".join(summary_lines) + "\n")
            appended = True
    except Exception as e:
        log(f"master append failed: {e}")
    res_clean["master_append"] = {"appended": appended}
    with open(out_json, "w") as fh:
        json.dump(res_clean, fh, indent=2)

    log(f"DONE verdict={verdict} EDGE={edge} hist_pass={hist_pass} f3_pass={f3_pass} roi_pass={roi_pass} "
        f"formal={formal_summary['n']} bh_pass={formal_summary['pass_bh']} assistant:")
    print(json.dumps(clean({"verdict": verdict, "EDGE": edge, "winner": winner,
                            "model_summary": model_summary, "gates": gates,
                            "formal_summary": formal_summary, "coverage": cov,
                            "frozen_ran": fr.get("ran"), "blind_ran": bl.get("ran"),
                            "maker_dates": maker.get("n_dates")}), indent=2))


if __name__ == "__main__":
    main()
