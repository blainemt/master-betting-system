#!/usr/bin/env python3
"""FBQ-769: Skellam margin models across key numbers and game scripts.

Research only. No live trading/wiring, no bets/APIs, no secrets, no git commit/push.
All new files stay under research/freebuff_runs/. Read-only DBs only via mode=ro.

Hypotheses:
  NBA H1: condition shared scoring intensity on prior pace + expected endgame
          fouling (plus local PBP/market feature-discovery candidates) in a
          market-anchored compound-Poisson / Skellam margin model; test
          key-number tilts at close margins.
  NBA H2: bivariate Skellam / half-split model for favorite slow starts
          (1H margin conditional on full-game anchor), evaluated on F3 1H
          Kalshi spread quotes. F1/F2 1H outcomes absent locally -> INCONCLUSIVE.
  NFL/CFB H1: key-number margin effects at 3,7,10,14 (multi-season NFL; CFB 2026
          labeled extension).
  NFL/CFB H2: late-season eliminated-team wider margin dispersion.

CoS-064 guardrails:
  G1 no synthetic zero-vig translated main fair rows in ROI/EDGE; real Kalshi
     asks for F3 ROI, exact ceil fee, spread<=0.05; historical real-vig
     consensus game lines absent (odds_hist.db only player props), so historical
     B1 uses single-book DraftKings closing spreads as a labeled proxy.
  G2 ET slate dates via America/New_York, full Dec-2026 quote_time_log
     coverage, Nov 28-29 excluded from all folds.
  G3 no maker claim (shadow_sim dates<15); maker audit referenced.
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys
import time
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

warnings.filterwarnings("ignore", category=RuntimeWarning)

HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq769_prob_skellam_key_number_margin_regimes"
OUT_MD = HERE / f"{STEM}.md"
OUT_JSON = HERE / f"{STEM}.json"
OUT_CSV = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"

sys.path.insert(0, str(HERE))
import fbq726_fbq677_c1_market_anchored_compound_poisson_skellam_latent_tier_margins as m726  # noqa: E402
import fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines as m494  # noqa: E402

SEED = 7692026
B_BOOT = 2000
TAKER = 0.07
EDGE_MIN = 0.01
SPREAD_MAX = 0.05
NOV_EXCL = {"2026-11-28", "2026-11-29"}
T0 = time.time()


def log(msg):
    print(f"[FBQ-769 {time.time()-T0:6.1f}s] {msg}", flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return o


def fee_ceil(p):
    return m726.fee_ceil(p)


def et_from_utc(s):
    return pd.to_datetime(s, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")


def season_fold_hist(df, train_seasons, test_season):
    tr = df[df["season_label"].isin(train_seasons) & ~df["date_et"].isin(NOV_EXCL)].copy()
    te = df[df["season_label"].isin([test_season]) & ~df["date_et"].isin(NOV_EXCL)].copy()
    return tr, te


def add_test(TESTS, family, label, fold, model, base, ev, n_extra=None, notes=""):
    if ev is None or not ev.get("n", 0):
        return
    rec = dict(
        family=family, label=label, fold=fold, model=model, base=base,
        n=ev["n"], n_gid=ev.get("n_gid"), n_dates=ev.get("n_dates"),
        brier_model=ev.get("brier_model"), brier_base=ev.get("brier_base"),
        logloss_model=ev.get("logloss_model"), logloss_base=ev.get("logloss_base"),
        d_brier=ev.get("d_brier"), d_ll=ev.get("d_ll"),
        ci_brier_gid=ev.get("ci_brier_gid"), ci_brier_date=ev.get("ci_brier_date"),
        ci_ll_gid=ev.get("ci_ll_gid"), ci_ll_date=ev.get("ci_ll_date"),
        p_brier_gid=ev.get("p_brier_gid"), p_brier_date=ev.get("p_brier_date"),
        p_ll_gid=ev.get("p_ll_gid"), p_ll_date=ev.get("p_ll_date"),
        p_brier=ev.get("p_brier"), p_ll=ev.get("p_ll"),
        p_value=max(ev.get("p_brier", 1.0), ev.get("p_ll", 1.0)),
        notes=notes,
    )
    if n_extra:
        rec.update(n_extra)
    TESTS.append(rec)


def add_roi_test(TESTS, family, label, fold, model, base, tr, notes=""):
    if tr is None or not tr.get("n_trades"):
        return
    rec = dict(
        family=family, label=label, fold=fold, model=model, base=base,
        n=tr.get("n_trades"), n_gid=tr.get("n_gid"), n_dates=tr.get("n_dates"),
        roi=tr.get("roi"), yes_share=tr.get("yes_share"),
        avg_edge=tr.get("avg_edge"), avg_price=tr.get("avg_price"),
        win_rate=tr.get("win_rate"), mean_profit=tr.get("mean_profit"),
        mean_cost=tr.get("mean_cost"),
        ci_roi_gid=tr.get("ci_roi_gid"), ci_roi_date=tr.get("ci_roi_date"),
        p_roi_gid=tr.get("p_roi_gid"), p_roi_date=tr.get("p_roi_date"),
        p_value=tr.get("p_value"),
        total_stake_usd=float(100.0 * tr.get("n_trades", 0)),
        total_profit_usd=(float(np.sum(100.0 * tr["profit_vec"] / np.maximum(tr["cost_vec"], 1e-9)))
                          if "profit_vec" in tr else None),
        notes=notes,
    )
    TESTS.append(rec)


def score_eval(y, p_model, p_base, gid, date, seed=SEED):
    return m726.evaluate_score(y, p_model, p_base, gid, date, seed=seed)


def roi_eval(y, p, ya, na, gid, date, edge_min=EDGE_MIN, seed=SEED):
    tr = m726.trade_sim(y, p, ya, na, gid, date, edge_min=edge_min, seed=seed)
    # recompute vectors for dollar P&L audit
    y = np.asarray(y, float); p = np.asarray(p, float)
    ya = np.asarray(ya, float); na = np.asarray(na, float)
    fy = fee_ceil(ya); fn = fee_ceil(na)
    ey = p - ya - fy; en = (1.0 - p) - na - fn
    choose_yes = ey >= en
    edge = np.where(choose_yes, ey, en)
    mask = np.isfinite(edge) & (edge > edge_min) & np.isfinite(y) & np.isfinite(ya) & np.isfinite(na)
    if mask.any():
        price = np.where(choose_yes, ya, na)[mask]
        fee = np.where(choose_yes, fy, fn)[mask]
        won = np.where(choose_yes, y, 1.0 - y)[mask]
        tr["profit_vec"] = won - price - fee
        tr["cost_vec"] = price + fee
    return tr


# ---------------------------------------------------------------------------
# NBA unified team log + features (box_all + PBP/team_games + 2026-27 linescores)
# ---------------------------------------------------------------------------
TEAM_STD = set(m494.TEAM_STD)
NBA_TG = ROOT / "data/nba_factors/team_games.pkl"
BOX_ALL = HERE / "fbq491_work/box_all.pkl"
NBA_CSV = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"


def build_nba_team_log(games_2026):
    log("building unified NBA team log from box_all (2023-24..2026-27) ...")
    b = pd.read_pickle(BOX_ALL)
    b = b[b["team"].isin(TEAM_STD)].copy()
    for c in ["pts", "fga", "fgm", "tpa", "tpm", "fta", "ftm", "oreb", "dreb", "pf", "tov", "min"]:
        b[c] = pd.to_numeric(b.get(c, np.nan), errors="coerce")
    b["starter"] = pd.to_numeric(b.get("starter", 0), errors="coerce").fillna(0)
    b["date_et"] = b["date_et"].astype(str).str[:10]
    b["gid"] = b["gid"].astype(str)
    b["team"] = b["team"].astype(str)
    b["opp"] = b["opp"].astype(str)
    agg = b.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        pts_box=("pts", "sum"), fga=("fga", "sum"), fgm=("fgm", "sum"),
        tpa=("tpa", "sum"), tpm=("tpm", "sum"), fta=("fta", "sum"), ftm=("ftm", "sum"),
        oreb=("oreb", "sum"), dreb=("dreb", "sum"), pf=("pf", "sum"), tov=("tov", "sum"),
        min_total=("min", "sum"),
        starter_min=("min", lambda s: float(np.nansum(s.to_numpy() * b.loc[s.index, "starter"].to_numpy()))),
        bench_min=("min", lambda s: float(np.nansum(s.to_numpy() * (1.0 - b.loc[s.index, "starter"].to_numpy())))),
    )
    # opponent box points
    lookup = agg.set_index(["gid", "team"])["pts_box"].to_dict()
    agg["opp_pts_box"] = [lookup.get((g, o), np.nan) for g, o in zip(agg["gid"], agg["opp"])]
    agg["bench_share"] = np.where((agg["starter_min"] + agg["bench_min"]) > 0,
                                  agg["bench_min"] / (agg["starter_min"] + agg["bench_min"]), np.nan)

    # official scores and home/away for historical seasons
    h = pd.read_csv(NBA_CSV)
    h["gid"] = h["event_id"].astype(str)
    h["date_et"] = h["game_date"].astype(str).str[:10]
    for c in ["home_score", "away_score", "home_spread", "total"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["season_label"] = h["season"].astype(str)
    h = h[h["season_label"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    h["home_team"] = h["home_team"].astype(str)
    h["away_team"] = h["away_team"].astype(str)
    hm = h[["gid", "home_team", "away_team", "home_score", "away_score"]].drop_duplicates("gid")
    # join home flag/scores: create game-team table
    gt_h = pd.concat([
        hm.assign(team=hm["home_team"], opp=hm["away_team"], home=1, pts=hm["home_score"], opp_pts=hm["away_score"]),
        hm.assign(team=hm["away_team"], opp=hm["home_team"], home=0, pts=hm["away_score"], opp_pts=hm["home_score"]),
    ], ignore_index=True)[["gid", "team", "home", "pts", "opp_pts"]]
    agg = agg.merge(gt_h, on=["gid", "team"], how="left")

    # 2026-27 official scores + linescores from parse_2026_27_games
    g26 = games_2026.copy()
    g26["gid"] = g26["gid"].astype(str)
    # parse_2026_27_games output columns: gid,date,date_utc,home,away,home_score,away_score,home_ls,away_ls
    l26_rows = []
    for r in g26.itertuples(index=False):
        hls = list(r.home_ls); als = list(r.away_ls)
        hq4 = hls[3] if len(hls) >= 4 else np.nan
        aq4 = als[3] if len(als) >= 4 else np.nan
        hh1 = hls[0] + hls[1] if len(hls) >= 2 else np.nan
        ah1 = als[0] + als[1] if len(als) >= 2 else np.nan
        l26_rows.append(dict(gid=r.gid, team=str(r.home), opp=str(r.away), home=1,
                             pts=float(r.home_score), opp_pts=float(r.away_score),
                             q4_for=hq4, q4_opp=aq4, h1_for=hh1, h1_opp=ah1, date_et=str(r.date)))
        l26_rows.append(dict(gid=r.gid, team=str(r.away), opp=str(r.home), home=0,
                             pts=float(r.away_score), opp_pts=float(r.home_score),
                             q4_for=aq4, q4_opp=hq4, h1_for=ah1, h1_opp=hh1, date_et=str(r.date)))
    l26 = pd.DataFrame(l26_rows)
    # join official on 2026-27; fall back to box points for box-only games
    agg = agg.merge(l26[["gid", "team", "home", "pts", "opp_pts", "q4_for", "q4_opp", "h1_for", "h1_opp"]],
                    on=["gid", "team"], how="left", suffixes=("", "_26"))
    for c in ["home", "pts", "opp_pts", "q4_for", "q4_opp", "h1_for", "h1_opp"]:
        c26 = c + "_26"
        if c26 in agg.columns:
            agg[c] = np.where(agg["season_label"] == "2026-27", agg[c26].combine_first(agg[c]), agg[c])
            agg = agg.drop(columns=[c26])
    # fallback official pts from box sum where missing
    miss = agg["pts"].isna()
    agg.loc[miss, "pts"] = agg.loc[miss, "pts_box"]
    agg.loc[miss, "opp_pts"] = agg.loc[miss, "opp_pts_box"]
    agg["home"] = pd.to_numeric(agg["home"], errors="coerce")
    agg["date_et"] = agg["date_et"].astype(str).str[:10]

    # PBP team_games for 2023-26: garbage_secs, q4_close_starter_min, margin_q3
    tg = pd.read_pickle(NBA_TG)
    tg["gid"] = tg["gid"].astype(str); tg["team"] = tg["team"].astype(str)
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    tg["season_label"] = tg["season"].map(smap)
    tg = tg[tg["season_label"].notna()][["gid", "team", "season_label", "margin_q3", "margin", "garbage_secs",
                                          "close_game", "q4_close_starter_min", "q4_trail_starter_min",
                                          "q4_lead_starter_min", "max_deficit", "secs_trail10"]].drop_duplicates(["gid", "team"])
    agg = agg.merge(tg, on=["gid", "team", "season_label"], how="left")
    agg["pts"] = pd.to_numeric(agg["pts"], errors="coerce")
    agg["opp_pts"] = pd.to_numeric(agg["opp_pts"], errors="coerce")
    agg["margin"] = agg["pts"] - agg["opp_pts"]
    agg["abs_margin"] = agg["margin"].abs()
    agg["close_flag"] = (agg["abs_margin"] <= 5).astype(float)
    # q4 margin: 2023-26 from margin - margin_q3; 2026-27 from q4 period linescores
    agg["q4_margin"] = agg["margin"] - pd.to_numeric(agg["margin_q3"], errors="coerce")
    q4_ls = pd.to_numeric(agg["q4_for"], errors="coerce") - pd.to_numeric(agg["q4_opp"], errors="coerce")
    agg["q4_margin"] = q4_ls.combine_first(agg["q4_margin"])
    agg["q4_abs_margin"] = agg["q4_margin"].abs()
    # close-game starter-min proxy available all seasons from box
    agg["close_starter_min"] = agg["starter_min"] * agg["close_flag"]
    agg["close_pf"] = agg["pf"] * agg["close_flag"]
    agg["close_fta"] = agg["fta"] * agg["close_flag"]

    # per-team ratios
    with np.errstate(divide="ignore", invalid="ignore"):
        agg["total_pts"] = agg["pts"] + agg["opp_pts"]
        agg["pace_proxy"] = agg["fga"] + 0.44 * agg["fta"] - agg["oreb"] + agg["tov"]
        agg["tp_rate"] = agg["tpm"] / agg["tpa"]
        agg["three_pa_rate"] = agg["tpa"] / agg["fga"]
        agg["ft_rate"] = agg["fta"] / agg["fga"]
        agg["tov_rate"] = agg["tov"] / (agg["fga"] + 0.44 * agg["fta"] + agg["tov"])
        agg["oreb_rate"] = agg["oreb"] / np.maximum(agg["fga"] + 0.44 * agg["fta"] + agg["tov"] - agg["fgm"] + agg["oreb"], 1.0)
    agg = agg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)

    # strictly causal prior rolling (shift 1, window 10, min_periods 2) across team history
    grp = agg.groupby("team", sort=False)
    def rmean(col, win=10, minp=2):
        return grp[col].transform(lambda x: x.shift(1).rolling(win, min_periods=minp).mean())
    def rstd(col, win=10, minp=2):
        return grp[col].transform(lambda x: x.shift(1).rolling(win, min_periods=minp).std())
    def rcv(col, win=10, minp=2):
        m = rmean(col, win, minp)
        m2 = grp[col].transform(lambda x: (x * x).shift(1).rolling(win, min_periods=minp).mean())
        return np.sqrt(np.maximum(0.0, m2 - m * m)) / np.maximum(m.abs(), 1.0)

    agg["pri_total"] = rmean("total_pts")
    agg["pri_total_sd"] = rstd("total_pts")
    agg["pri_total_cv"] = rcv("total_pts")
    agg["pri_pace"] = rmean("pace_proxy")
    agg["pri_pace_sd"] = rstd("pace_proxy")
    agg["pri_pace_cv"] = rcv("pace_proxy")
    agg["pri_margin_mean"] = rmean("margin")
    agg["pri_margin_sd"] = rstd("margin")
    agg["pri_close_rate"] = rmean("close_flag")
    agg["pri_close_pf"] = rmean("close_pf")
    agg["pri_close_fta"] = rmean("close_fta")
    agg["pri_close_startmin"] = rmean("close_starter_min")
    agg["pri_q4_close_startmin"] = rmean("q4_close_starter_min", minp=1)
    agg["pri_q4_trail_startmin"] = rmean("q4_trail_starter_min", minp=1)
    agg["pri_q4_abs_margin"] = rmean("q4_abs_margin")
    agg["pri_pf"] = rmean("pf")
    agg["pri_pf_cv"] = rcv("pf")
    agg["pri_fta"] = rmean("fta")
    agg["pri_three_pa_rate"] = rmean("three_pa_rate")
    agg["pri_tp_rate"] = rmean("tp_rate")
    agg["pri_ft_rate"] = rmean("ft_rate")
    agg["pri_tov_rate"] = rmean("tov_rate")
    agg["pri_oreb_rate"] = rmean("oreb_rate")
    agg["pri_starter_min"] = rmean("starter_min")
    agg["pri_bench_share"] = rmean("bench_share")
    agg["pri_rest_days"] = rmean("rest_days_tmp") if "rest_days_tmp" in agg.columns else np.nan
    # rest days computed directly from previous game date
    agg["date_dt"] = pd.to_datetime(agg["date_et"], errors="coerce")
    grp = agg.groupby("team", sort=False)
    prev_dt = grp["date_dt"].shift(1)
    rest = (agg["date_dt"] - prev_dt).dt.days.astype(float).clip(0, 30)
    # first career game within dataset -> 7; also real long gaps handled by clip
    rest = rest.fillna(7.0)
    agg["rest_days"] = rest
    agg["b2b"] = (rest <= 1.0).astype(float)
    agg["team_tier_score"] = (agg["pri_total_cv"].fillna(0.0) + agg["pri_pace_cv"].fillna(0.0)
                              + 0.5 * agg["pri_pf_cv"].fillna(0.0))
    log(f"NBA team log rows={len(agg)} seasons={agg.groupby('season_label')['gid'].nunique().to_dict()}")
    return agg


def load_nba_hist_games():
    h = pd.read_csv(NBA_CSV)
    h["gid"] = h["event_id"].astype(str)
    for c in ["home_score", "away_score", "home_spread", "total"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["season_label"] = h.get("season_label", h.get("season", "")).astype(str)
    h["date_et"] = pd.to_datetime(h.get("start_utc", h["game_date"]), utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    h["home_team"] = h["home_team"].astype(str)
    h["away_team"] = h["away_team"].astype(str)
    x = h[h["season_label"].isin(["2023-24", "2024-25", "2025-26"])
          & h["home_score"].notna() & h["away_score"].notna()
          & h["home_spread"].notna() & h["total"].notna()].copy()
    x = x[~x["date_et"].isin(NOV_EXCL)].copy()
    x["home_margin"] = x["home_score"] - x["away_score"]
    x["total_points"] = x["home_score"] + x["away_score"]
    x["home_margin_anchor"] = -x["home_spread"]
    x["total_anchor"] = x["total"]
    x["abs_spread"] = x["home_spread"].abs()
    log(f"NBA hist games rows={len(x)} by season={x.groupby('season_label').size().to_dict()}")
    return x


def merge_nba_game_features(games, team_log):
    g = games.copy()
    g["gid"] = g["gid"].astype(str)
    tcols = [
        "gid", "team", "pri_total", "pri_total_sd", "pri_total_cv", "pri_pace", "pri_pace_sd", "pri_pace_cv",
        "pri_margin_mean", "pri_margin_sd", "pri_close_rate", "pri_close_pf", "pri_close_fta",
        "pri_close_startmin", "pri_q4_close_startmin", "pri_q4_trail_startmin", "pri_q4_abs_margin",
        "pri_pf", "pri_pf_cv", "pri_fta", "pri_three_pa_rate", "pri_tp_rate", "pri_ft_rate",
        "pri_tov_rate", "pri_oreb_rate", "pri_starter_min", "pri_bench_share", "rest_days", "b2b",
        "team_tier_score",
    ]
    tf = team_log[tcols].drop_duplicates(["gid", "team"]).copy()
    h = tf.rename(columns={c: c + "_h" for c in tcols if c not in ("gid", "team")})
    h["home_team"] = h["team"]
    a = tf.rename(columns={c: c + "_a" for c in tcols if c not in ("gid", "team")})
    a["away_team"] = a["team"]
    g = g.merge(h.drop(columns=["team"]), on=["gid", "home_team"], how="left")
    g = g.merge(a.drop(columns=["team"]), on=["gid", "away_team"], how="left")
    def avg(col):
        return 0.5 * (pd.to_numeric(g.get(col + "_h"), errors="coerce").to_numpy(float)
                      + pd.to_numeric(g.get(col + "_a"), errors="coerce").to_numpy(float))
    g["pri_pace"] = avg("pri_pace")
    g["pri_total"] = avg("pri_total")
    g["pri_total_sd"] = avg("pri_total_sd")
    g["pri_total_cv"] = avg("pri_total_cv")
    g["pri_pace_cv"] = avg("pri_pace_cv")
    g["pri_margin_mean"] = avg("pri_margin_mean")
    g["pri_margin_sd"] = avg("pri_margin_sd")
    g["pri_close_rate"] = avg("pri_close_rate")
    g["pri_close_pf"] = avg("pri_close_pf")
    g["pri_close_fta"] = avg("pri_close_fta")
    g["pri_close_startmin"] = avg("pri_close_startmin")
    g["pri_q4_close_startmin"] = avg("pri_q4_close_startmin")
    g["pri_q4_trail_startmin"] = avg("pri_q4_trail_startmin")
    g["pri_q4_abs_margin"] = avg("pri_q4_abs_margin")
    g["pri_pf"] = avg("pri_pf")
    g["pri_pf_cv"] = avg("pri_pf_cv")
    g["pri_fta"] = avg("pri_fta")
    g["pri_three_pa_rate"] = avg("pri_three_pa_rate")
    g["pri_tp_rate"] = avg("pri_tp_rate")
    g["pri_ft_rate"] = avg("pri_ft_rate")
    g["pri_tov_rate"] = avg("pri_tov_rate")
    g["pri_oreb_rate"] = avg("pri_oreb_rate")
    g["pri_starter_min"] = avg("pri_starter_min")
    g["pri_bench_share"] = avg("pri_bench_share")
    g["pri_rest_diff"] = (pd.to_numeric(g.get("rest_days_h"), errors="coerce")
                          - pd.to_numeric(g.get("rest_days_a"), errors="coerce"))
    g["pri_b2b_any"] = (pd.to_numeric(g.get("b2b_h"), errors="coerce").fillna(0)
                        + pd.to_numeric(g.get("b2b_a"), errors="coerce").fillna(0))
    g["pri_rest_mean"] = 0.5 * (pd.to_numeric(g.get("rest_days_h"), errors="coerce")
                                + pd.to_numeric(g.get("rest_days_a"), errors="coerce"))
    g["pri_team_tier"] = avg("team_tier_score")
    # candidate composites
    g["c_pbp_q4_margin_vol"] = g["pri_q4_abs_margin"]
    g["c_pbp_close_foul"] = (g["pri_close_startmin"] / 240.0 + g["pri_close_pf"] / np.maximum(g["pri_pf"], 1.0)
                             + g["pri_close_fta"] / np.maximum(g["pri_fta"], 1.0))
    g["c_pbp_endgame_trail"] = g["pri_q4_trail_startmin"]
    g["c_shot_geometry"] = g["pri_three_pa_rate"]
    g["c_opportunity_luck"] = g["pri_tp_rate"] - g["pri_ft_rate"] * 0.0  # cleaned later vs train mean
    g["c_fatigue_rest"] = g["pri_rest_mean"] - 2.0 * g["pri_b2b_any"]
    return g


# feature sets
PACE_FEATS = ["pri_pace", "pri_total_sd", "pri_pace_cv"]
FOUL_FEATS = ["pri_close_rate", "pri_close_pf", "pri_close_fta", "pri_close_startmin",
              "pri_q4_close_startmin", "pri_q4_abs_margin", "pri_close_rate"]
FOUL_FEATS = list(dict.fromkeys(FOUL_FEATS))
CORE_COND_FEATS = list(dict.fromkeys(PACE_FEATS + FOUL_FEATS + [
    "pri_margin_sd", "pri_pf", "pri_fta", "pri_rest_diff", "pri_b2b_any", "pri_bench_share",
    "pri_q4_trail_startmin",
]))
CANDIDATES = {
    "c_pbp_q4_margin_vol": "prior 10-game mean |Q4 margin| (PBP/linescore game-script volatility)",
    "c_pbp_close_foul": "prior 10-game close-game starter minutes + PF/FT close-game intensity (endgame fouling proxy)",
    "c_pbp_endgame_trail": "prior 10-game Q4 starter minutes while trailing (PBP endgame rotation)",
    "c_shot_geometry": "prior 10-game 3PA/FGA (shot geometry)",
    "c_opportunity_luck": "prior 10-game 3P% centered on train mean (opportunity/luck proxy)",
    "c_fatigue_rest": "prior rest-days minus 2*b2b (fatigue)",
}


# ---------------------------------------------------------------------------
# NBA model helpers
# ---------------------------------------------------------------------------
def fit_scaler(train, cols):
    X = train[cols].apply(pd.to_numeric, errors="coerce")
    med = X.median().fillna(0.0)
    Xf = X.fillna(med)
    mu = Xf.mean()
    sd = Xf.std().replace(0, 1.0).fillna(1.0)
    return {"cols": cols, "med": med.to_dict(), "mu": mu.to_dict(), "sd": sd.to_dict()}


def apply_scaler(df, sc):
    cols = sc["cols"]
    X = df.reindex(columns=cols).apply(pd.to_numeric, errors="coerce")
    for c in cols:
        X[c] = X[c].fillna(sc["med"][c])
        X[c] = (X[c] - sc["mu"][c]) / sc["sd"][c]
    return X.to_numpy(float)


def fit_gauss(train, anchor_col="home_margin_anchor", actual_col="home_margin"):
    a = pd.to_numeric(train[anchor_col], errors="coerce").to_numpy(float)
    y = pd.to_numeric(train[actual_col], errors="coerce").to_numpy(float)
    r = y - a
    ok = np.isfinite(r) & np.isfinite(a)
    bias = float(np.mean(r[ok])) if ok.any() else 0.0
    sigma = float(np.std(r[ok], ddof=0)) if ok.any() else 12.0
    return {"bias": bias, "sigma": max(sigma, 0.5), "n": int(ok.sum())}


def fit_cps_scale(train, anchor_col="home_margin_anchor", actual_col="home_margin"):
    a = pd.to_numeric(train[anchor_col], errors="coerce").to_numpy(float)
    y = pd.to_numeric(train[actual_col], errors="coerce").to_numpy(float)
    r = y - a
    ok = np.isfinite(r) & np.isfinite(a)
    bias = float(np.mean(r[ok])) if ok.any() else 0.0
    var = float(np.mean((r[ok] - bias) ** 2)) if ok.any() else 100.0
    mu = a[ok] + bias
    _, j2, rr = m726.shape_moments("mid")
    mean_abs_mu = float(np.mean(np.abs(mu))) if len(mu) else 0.0
    act = (var - mean_abs_mu * rr) / (2.0 * j2)
    act = float(np.clip(act, 0.05, 500.0))
    return {"bias": bias, "a": act, "target_var": var, "mean_abs_mu": mean_abs_mu, "n": int(ok.sum())}


def fit_cond_cps(train, feat_cols, lam_mean=2.0, lam_disp=10.0):
    sc = fit_scaler(train, feat_cols)
    X = apply_scaler(train, sc)
    anc = pd.to_numeric(train["home_margin_anchor"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(train["home_margin"], errors="coerce").to_numpy(float)
    ok = np.isfinite(anc) & np.isfinite(y)
    X, anc, y = X[ok], anc[ok], y[ok]
    p = X.shape[1]
    r = y - anc

    def nll(theta):
        b0 = theta[0]; beta = theta[1:1 + p]
        g0 = theta[1 + p]; gamma = theta[2 + p:]
        lin = b0 + X @ beta
        logv = np.clip(g0 + X @ gamma, -6.0, 12.0)
        v = np.exp(logv)
        res = r - lin
        val = 0.5 * np.sum(res * res / v + logv)
        val += 0.5 * lam_mean * np.sum(beta ** 2) + 0.5 * lam_disp * np.sum(gamma ** 2)
        # weak priors on intercepts
        val += 0.5 * 0.01 * b0 * b0 + 0.5 * 0.01 * (g0 - math.log(100.0)) ** 2
        return val

    th0 = np.zeros(2 + 2 * p)
    th0[0] = float(np.mean(r))
    th0[1 + p] = math.log(max(float(np.var(r)), 25.0))
    res = minimize(nll, th0, method="L-BFGS-B", options={"maxiter": 500})
    th = res.x
    return {"scaler": sc, "b0": float(th[0]), "beta": th[1:1 + p].copy(),
            "g0": float(th[1 + p]), "gamma": th[2 + p:].copy(),
            "n": int(len(y)), "success": bool(res.success), "nll": float(res.fun)}


def predict_cond_params(model, df, anchor_col="home_margin_anchor"):
    sc = model["scaler"]
    X = apply_scaler(df, sc)
    anc = pd.to_numeric(df[anchor_col], errors="coerce").to_numpy(float)
    mu = anc + model["b0"] + X @ model["beta"]
    logv = np.clip(model["g0"] + X @ model["gamma"], -6.0, 12.0)
    var = np.exp(logv)
    _, j2, rr = m726.shape_moments("mid")
    a = np.maximum((var - np.abs(mu) * rr) / (2.0 * j2), 0.05)
    return mu, a, var


def fit_key_theta(train, mu, a, keys=(1, 2, 3, 4, 5), shape="mid", alpha=5.0):
    cache = {}
    ym = np.rint(pd.to_numeric(train["home_margin"], errors="coerce").to_numpy(float))
    theta = {}
    obs = {}
    exp = {}
    for k in keys:
        o = float(np.sum(np.abs(ym) == k))
        e = 0.0
        for i in range(len(train)):
            e += m726.prob_margin_at(cache, mu[i], a[i], shape, int(k)) + m726.prob_margin_at(cache, mu[i], a[i], shape, -int(k))
        obs[k] = o; exp[k] = float(e)
        theta[k] = float(np.clip(math.log((o + alpha) / (e + alpha)), -0.5, 0.5))
    return theta, obs, exp


def margin_prob_key(cache, mu, a, shape, line, direction, theta):
    d = m726.margin_cache_get(cache, mu, a, shape)
    xs = d["xs"]; ps = d["ps"].copy()
    w = np.ones_like(ps)
    for k, th in theta.items():
        if abs(th) > 1e-12:
            w[np.abs(xs) == int(k)] = math.exp(th)
    pa = ps * w
    pa = pa / max(pa.sum(), 1e-12)
    cdf = np.cumsum(pa)
    def tail_ge(thr):
        idx = int(np.searchsorted(xs, int(thr), side="left"))
        if idx <= 0:
            return 1.0
        if idx >= len(xs):
            return 0.0
        return float(max(0.0, min(1.0, 1.0 - cdf[idx - 1])))
    if int(direction) >= 0:
        return tail_ge(int(math.floor(float(line))) + 1)
    thr = int(math.ceil(-float(line)))
    return float(max(0.0, min(1.0, 1.0 - tail_ge(thr))))


def fit_empirical(train):
    a = pd.to_numeric(train["home_margin_anchor"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(train["home_margin"], errors="coerce").to_numpy(float)
    r = y - a
    r = r[np.isfinite(r)]
    if len(r) == 0:
        r = np.array([0.0])
    h = 0.75
    lo = float(np.min(r) - 5.0); hi = float(np.max(r) + 5.0)
    grid = np.arange(lo, hi + 0.1, 0.1)
    cdf = np.array([float(np.mean(norm.cdf((x - r) / h))) for x in grid])
    return {"grid": grid, "cdf": cdf, "bw": h, "n": int(len(r))}


def pred_emp(emp, anchor, line, direction):
    x = np.where(np.asarray(direction) >= 0,
                 np.asarray(line) - np.asarray(anchor),
                 -np.asarray(line) - np.asarray(anchor))
    c = np.interp(x, emp["grid"], emp["cdf"], left=0.0, right=1.0)
    return np.clip(np.where(np.asarray(direction) >= 0, 1.0 - c, c), 1e-6, 1.0 - 1e-6)


def tier_thresholds(train):
    s = pd.to_numeric(train["pri_team_tier"], errors="coerce")
    med = float(s.median()) if s.notna().any() else 0.0
    s = s.fillna(med)
    q1, q2 = np.quantile(s, [1 / 3, 2 / 3]) if len(s) else (0.0, 0.0)
    return {"median": med, "q1": float(q1), "q2": float(q2)}


def apply_tier(df, thr):
    s = pd.to_numeric(df["pri_team_tier"], errors="coerce")
    med = thr["median"]
    s = s.fillna(med)
    return np.where(s <= thr["q1"], 0, np.where(s <= thr["q2"], 1, 2)).astype(int)


def fit_cps_mix(train, gauss, cps, thr):
    g = train.copy()
    g["tier"] = apply_tier(g, thr)
    g["home_margin_anchor"] = pd.to_numeric(g["home_margin_anchor"], errors="coerce")
    g["home_margin"] = pd.to_numeric(g["home_margin"], errors="coerce")
    try:
        pi, info = m726.fit_mixture_pi(g, "spread", cps, max_iter=30)
    except Exception as e:
        log(f"mixture EM fallback: {e}")
        pi = np.ones((3, 3)) / 3.0
        info = {"nll": np.nan, "iter_conv": False}
    return {"pi": pi, "em": info}


def predict_alt_models(df_rows, models, cache_map):
    """Return dict model_name -> p array for rows with line/direction/gid/feature cols."""
    n = len(df_rows)
    out = {}
    line = df_rows["line"].to_numpy(float)
    direction = df_rows["direction"].to_numpy(int)
    anchor = df_rows["home_margin_anchor"].to_numpy(float)
    gid = df_rows["gid"].astype(str).to_numpy()
    # map gid to game-row index (features repeated)
    game_cols = ["gid", "home_margin_anchor", "pri_team_tier", "pri_pace", "pri_total_sd", "pri_pace_cv",
                 "pri_close_rate", "pri_close_pf", "pri_close_fta", "pri_close_startmin",
                 "pri_q4_close_startmin", "pri_q4_abs_margin", "pri_margin_sd", "pri_pf", "pri_fta",
                 "pri_rest_diff", "pri_b2b_any", "pri_bench_share", "pri_q4_trail_startmin",
                 "pri_three_pa_rate", "pri_tp_rate", "pri_ft_rate", "pri_rest_mean",
                 "c_pbp_q4_margin_vol", "c_pbp_close_foul", "c_pbp_endgame_trail",
                 "c_shot_geometry", "c_opportunity_luck", "c_fatigue_rest", "total_anchor"]
    gcols = [c for c in game_cols if c in df_rows.columns]
    games = df_rows.drop_duplicates("gid")[gcols].copy()
    # ensure row-level anchor is used (games table may have anchor; override)
    games["home_margin_anchor"] = games["gid"].map(dict(zip(df_rows["gid"].astype(str), anchor)))
    games["gid"] = games["gid"].astype(str)
    gidx = pd.Series(np.arange(len(games)), index=games["gid"].to_numpy())
    ridx = gidx.reindex(gid).to_numpy().astype(int)
    line = line; direction = direction; anchor = anchor

    # Gaussian B1
    gm = models["gauss"]
    mu_team = direction * (anchor + gm["bias"])
    out["B1_MARKET_GAUSS"] = np.clip(norm.sf((line - mu_team) / gm["sigma"]), 1e-6, 1 - 1e-6)
    # Empirical B1
    out["B1_EMPIRICAL"] = pred_emp(models["emp"], anchor, line, direction)

    # Parent CPS
    cps = models["cps"]
    key = "parent_cps"
    cache = cache_map.setdefault(key, {})
    # cache by gid for game-level mu/a
    mu_game = (pd.to_numeric(games["home_margin_anchor"], errors="coerce").to_numpy(float) + cps["bias"])
    a_game = np.full(len(games), cps["a"])
    out["PARENT_CPS"] = _pred_pmf_rows(cache, mu_game[ridx], a_game[ridx], line, direction, "mid")

    # Tier mixture
    thr = models["thr"]
    tiers_game = apply_tier(games, thr)
    pi = models["pi"]
    cache3 = cache_map.setdefault("parent_mix", {})
    comps = np.zeros((n, 3))
    for kk, sh in enumerate(m726.SHAPE_ORDER):
        comps[:, kk] = _pred_pmf_rows(cache3, mu_game[ridx], a_game[ridx], line, direction, sh)
    out["PARENT_CPS_MIX"] = np.clip(np.sum(pi[tiers_game[ridx]] * comps, axis=1), 1e-6, 1 - 1e-6)

    # Key CPS (theta estimated relative to parent fit)
    cache_key = cache_map.setdefault("key_cps", {})
    th = models["key_theta"]
    p_key = np.empty(n)
    for i in range(n):
        p_key[i] = margin_prob_key(cache_key, mu_game[ridx[i]], a_game[ridx[i]], "mid",
                                   line[i], direction[i], th)
    out["KEY_CPS"] = np.clip(p_key, 1e-6, 1 - 1e-6)
    out["M_KEY_CPS"] = out["KEY_CPS"]

    # Conditional arms
    for arm in models["cond_arms"]:
        m = arm["model"]
        mu, a, var = predict_cond_params(m, games, anchor_col="home_margin_anchor")
        cache_arm = cache_map.setdefault(arm["name"], {})
        out[arm["name"]] = np.clip(_pred_pmf_rows(cache_arm, mu[ridx], a[ridx], line, direction, "mid"), 1e-6, 1 - 1e-6)
        if arm["name"] in ("M_COND_FULL", "M_KEY_COND"):
            theta_c = arm.get("key_theta")
            if theta_c is not None:
                cache_kc = cache_map.setdefault(arm["name"] + "_key", {})
                pk = np.empty(n)
                for i in range(n):
                    pk[i] = margin_prob_key(cache_kc, mu[ridx[i]], a[ridx[i]], "mid",
                                            line[i], direction[i], theta_c)
                out[arm["name"].replace("M_COND_FULL", "M_KEY_COND") if arm["name"] == "M_COND_FULL" else arm["name"] + "_KEY"] = np.clip(pk, 1e-6, 1 - 1e-6)
                if arm["name"] == "M_COND_FULL":
                    out["M_KEY_COND"] = np.clip(pk, 1e-6, 1 - 1e-6)
        # candidate incremental arm predictions are named CAND_<feat>_FULL
    # emit alias names cleanly
    return out


def _pred_pmf_rows(cache, mu_arr, a_arr, line, direction, shape):
    n = len(line)
    p = np.empty(n)
    for i in range(n):
        p[i] = m726.margin_prob_team_gt(cache, float(mu_arr[i]), float(a_arr[i]), shape,
                                        float(line[i]), int(direction[i]))
    return p


def fit_nba_models(train):
    """Fit all NBA H1 fold models on train games (with features)."""
    models = {}
    models["gauss"] = fit_gauss(train)
    models["cps"] = fit_cps_scale(train)
    models["emp"] = fit_empirical(train)
    models["thr"] = tier_thresholds(train)
    models["mix"] = fit_cps_mix(train, models["gauss"], models["cps"], models["thr"])
    models["pi"] = models["mix"]["pi"]
    # key theta relative to parent CPS
    mu_parent, a_parent, _ = predict_parent_params(train, models)
    models["key_theta"], models["key_obs"], models["key_exp"] = fit_key_theta(train, mu_parent, a_parent)
    # conditional arms
    arms = []
    specs = [
        ("M_PACE", PACE_FEATS),
        ("M_FOUL", FOUL_FEATS),
        ("M_COND_FULL", CORE_COND_FEATS),
    ]
    # feature discovery candidate arms: core + candidate; plus simple PBP-only arms maybe
    for cname in CANDIDATES:
        specs.append((f"CAND_{cname}", CORE_COND_FEATS + [cname]))
    # clean duplicate cols in features
    for name, feats in specs:
        feats = list(dict.fromkeys(feats))
        m = fit_cond_cps(train, feats)
        arm = {"name": name, "feats": feats, "model": m}
        if name == "M_COND_FULL":
            mu, a, _ = predict_cond_params(m, train)
            thc, obs, exp = fit_key_theta(train, mu, a)
            arm["key_theta"] = thc; arm["key_obs"] = obs; arm["key_exp"] = exp
            models["cond_key_theta"] = thc
        arms.append(arm)
    models["cond_arms"] = arms
    return models


def predict_parent_params(df, models):
    cps = models["cps"]
    anc = pd.to_numeric(df["home_margin_anchor"], errors="coerce").to_numpy(float)
    mu = anc + cps["bias"]
    a = np.full(len(df), cps["a"])
    return mu, a, None


# ---------------------------------------------------------------------------
# NBA H1 folds
# ---------------------------------------------------------------------------
def build_alt_rows(games, lines=np.arange(0.5, 20.6, 1.0)):
    rows = []
    for r in games.itertuples(index=False):
        anchor = float(getattr(r, "home_margin_anchor"))
        date = str(getattr(r, "date_et"))
        gid = str(getattr(r, "gid"))
        hm = float(getattr(r, "home_margin"))
        for ln in lines:
            for d in (1, -1):
                y = 1.0 if d * hm > ln else 0.0
                rows.append((gid, date, float(ln), int(d), y))
    d = pd.DataFrame(rows, columns=["gid", "date_et", "line", "direction", "y"])
    # attach features by merge with games (drop row-level outcome/line cols)
    feat_cols = [c for c in games.columns if c not in ("gid", "line", "direction", "y",
                                                       "home_spread", "total", "home_margin", "total_points",
                                                       "home_score", "away_score", "date_et", "season_label")]
    g = games[["gid"] + feat_cols].drop_duplicates("gid").copy()
    g["gid"] = g["gid"].astype(str)
    d = d.merge(g, on="gid", how="left")
    return d


def run_nba_fold(hist_games, team_log, train_seasons, test_season, fold_label, TESTS, fold_audit, CSV_ROWS):
    log(f"NBA H1 fold {fold_label}: train={train_seasons} test={test_season}")
    tr, te = season_fold_hist(hist_games, train_seasons, test_season)
    if len(tr) == 0 or len(te) == 0:
        return None
    models = fit_nba_models(tr)
    alts = build_alt_rows(te)
    caches = {}
    preds = predict_alt_models(alts, models, caches)
    # map model -> base comparisons
    bases = ["B1_MARKET_GAUSS", "B1_EMPIRICAL", "PARENT_CPS", "PARENT_CPS_MIX"]
    masks = {
        "all": np.ones(len(alts), bool),
        "close": alts["line"].to_numpy(float) <= 5.5,
        "key": np.isin(alts["line"].to_numpy(float), [1.5, 2.5, 3.5, 4.5]),
    }
    y = alts["y"].to_numpy(float)
    gid = alts["gid"].astype(str).to_numpy()
    date = alts["date_et"].astype(str).to_numpy()
    fold_res = {"fold": fold_label, "train_seasons": train_seasons, "test_season": test_season,
                "n_train_games": int(len(tr)), "n_test_games": int(len(te)), "n_alt_rows": int(len(alts)),
                "n_alt_gid": int(alts["gid"].nunique()), "n_dates": int(alts["date_et"].nunique()),
                "models": {}, "key_intensity": {}}
    # key-number empirical intensity vs parent CPS on test
    for k in range(1, 11):
        emp = float((np.abs(te["home_margin"].to_numpy(int)) == k).mean())
        mu_parent, a_parent, _ = predict_parent_params(te, models)
        cache = {}
        exp = float(np.mean([m726.prob_margin_at(cache, mu_parent[i], a_parent[i], "mid", k)
                             + m726.prob_margin_at(cache, mu_parent[i], a_parent[i], "mid", -k)
                             for i in range(len(te))]))
        fold_res["key_intensity"][str(k)] = {"emp": emp, "cps_exp": exp, "ratio": emp / max(exp, 1e-9)}
    # evaluate each model
    for mname, p in preds.items():
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        # baseline overall metrics
        metrics = {}
        for mk, mask in masks.items():
            if mask.sum() == 0:
                continue
            metrics[mk] = {
                "n": int(mask.sum()),
                "brier": float(np.mean((p[mask] - y[mask]) ** 2)),
                "logloss": float(np.mean(-(y[mask] * np.log(p[mask]) + (1 - y[mask]) * np.log(1 - p[mask])))),
            }
        fold_res["models"][mname] = metrics
        # vs baselines: all mask and close/key
        for base in bases:
            if base == mname:
                continue
            pb = np.clip(np.asarray(preds[base], float), 1e-6, 1 - 1e-6)
            for mk in ("all", "close"):
                mask = masks[mk]
                if mask.sum() < 20:
                    continue
                ev = score_eval(y[mask], p[mask], pb[mask], gid[mask], date[mask])
                add_test(TESTS, f"NBA_H1_{fold_label}", f"{mname} vs {base} [{mk}]", fold_label,
                         mname, base, ev, n_extra={"scope": mk})
    # save compact preds for CSV
    keep_models = ["B1_MARKET_GAUSS", "B1_EMPIRICAL", "PARENT_CPS", "PARENT_CPS_MIX", "M_PACE", "M_FOUL",
                   "M_COND_FULL", "M_KEY_COND", "KEY_CPS"] + [f"CAND_{c}" for c in CANDIDATES]
    keep_mask = (alts["line"].to_numpy(float) <= 7.5)
    for mname in keep_models:
        if mname not in preds:
            continue
        pp = np.clip(preds[mname], 1e-6, 1 - 1e-6)
        for i in np.where(keep_mask)[0]:
            CSV_ROWS.append({"scope": f"NBA_H1_{fold_label}", "fold": fold_label, "model": mname,
                             "gid": gid[i], "date_et": date[i], "line": float(alts["line"].iloc[i]),
                             "direction": int(alts["direction"].iloc[i]), "y": float(y[i]),
                             "p": float(pp[i])})
    fold_res["models_summary"] = {m: vals.get("all", {}) for m, vals in fold_res["models"].items()}
    fold_audit.append({k: v for k, v in fold_res.items() if k not in ("models", "key_intensity")})
    fold_audit[-1]["models_summary"] = fold_res["models_summary"]
    fold_audit[-1]["key_intensity"] = fold_res["key_intensity"]
    log(f"fold {fold_label} done; models={len(preds)} alt_rows={len(alts)}")
    return fold_res


def fit_nba_final_and_f3(hist_games, team_log, f3_quotes, f3_games, TESTS, f3_audit, CSV_ROWS):
    log("fitting frozen NBA H1 final models through 2025-26 for F3 ...")
    train = hist_games[hist_games["season_label"].isin(["2023-24", "2024-25", "2025-26"])
                       & ~hist_games["date_et"].isin(NOV_EXCL)].copy()
    models = fit_nba_models(train)
    # F3 rows: passed already prepared with gid, line, direction, y, anchors, quotes features
    q = f3_quotes.copy()
    q["gid"] = q["gid"].astype(str)
    # merge game features from team log for F3 games (2026-27)
    inv_features = merge_nba_game_features(f3_games[["gid", "home_team", "away_team", "date_et"]].drop_duplicates("gid"), team_log)
    q = q.drop(columns=[c for c in inv_features.columns if c not in ("gid",) and c in q.columns], errors="ignore")
    q = q.merge(inv_features.drop(columns=["date_et"], errors="ignore"), on="gid", how="left")
    q["home_margin_anchor"] = pd.to_numeric(q["anchor_home_margin"], errors="coerce")
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["direction"] = pd.to_numeric(q["direction"], errors="coerce").fillna(0).astype(int)
    q = q[q["home_margin_anchor"].notna() & q["line"].notna() & q["y"].notna() & (q["direction"] != 0)].copy()
    q = q[~q["ds"].astype(str).isin(NOV_EXCL)].copy()
    q["total_anchor"] = q.get("anchor_total", np.nan)
    q["home_spread"] = -q["home_margin_anchor"]
    q["total"] = q["total_anchor"]
    q["abs_spread"] = q["home_margin_anchor"].abs()
    # f3 quote dispersion candidate from quote panel per game (DuckDB-derived panel)
    # (added by caller as c_mkt_quote_disp if present)
    caches = {}
    preds = predict_alt_models(q, models, caches)
    y = q["y"].to_numpy(float)
    gid = q["gid"].astype(str).to_numpy()
    date = q["ds"].astype(str).to_numpy()
    masks = {
        "all": np.ones(len(q), bool),
        "main": q["is_main"].astype(bool).to_numpy() if "is_main" in q.columns else np.ones(len(q), bool),
        "close": (q["line"].to_numpy(float) <= 5.5),
        "key": np.isin(q["line"].to_numpy(float), [1.5, 2.5, 3.5, 4.5]),
    }
    f3_res = {"n_rows": int(len(q)), "n_gid": int(q["gid"].nunique()), "n_dates": int(q["ds"].nunique()),
              "date_min": str(q["ds"].min()), "date_max": str(q["ds"].max()),
              "models": {}, "roi": {}}
    # scores vs Kalshi mid and vs baseline/parent
    p_mid = q["mid_yes"].to_numpy(float)
    for mname, p in preds.items():
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        mets = {}
        for mk, mask in masks.items():
            if mask.sum() == 0:
                continue
            mets[mk] = {"n": int(mask.sum()),
                        "brier": float(np.mean((p[mask] - y[mask]) ** 2)),
                        "logloss": float(np.mean(-(y[mask] * np.log(p[mask]) + (1 - y[mask]) * np.log(1 - p[mask]))))}
        f3_res["models"][mname] = mets
        for base_name, pb in [("KALSHI_MID", p_mid), ("B1_MARKET_GAUSS", preds.get("B1_MARKET_GAUSS")),
                              ("PARENT_CPS_MIX", preds.get("PARENT_CPS_MIX"))]:
            if pb is None:
                continue
            pb = np.clip(np.asarray(pb, float), 1e-6, 1 - 1e-6)
            if base_name == mname:
                continue
            for mk in ("all", "main", "close"):
                mask = masks[mk]
                if mask.sum() < 20:
                    continue
                ev = score_eval(y[mask], p[mask], pb[mask], gid[mask], date[mask])
                add_test(TESTS, "NBA_H1_F3", f"{mname} vs {base_name} [{mk}]", "F3",
                         mname, base_name, ev, n_extra={"scope": mk})
    # ROI vs real Kalshi asks for main model arms (real ask only)
    ya = pd.to_numeric(q["yes_ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(q["no_ask"], errors="coerce").to_numpy(float)
    for mname in ["B1_MARKET_GAUSS", "PARENT_CPS", "PARENT_CPS_MIX", "M_PACE", "M_FOUL", "M_COND_FULL",
                  "M_KEY_CPS", "M_KEY_COND", "KEY_CPS"] + [f"CAND_{c}" for c in CANDIDATES]:
        if mname not in preds:
            continue
        p = np.clip(np.asarray(preds[mname], float), 1e-6, 1 - 1e-6)
        for mk in ("all", "main"):
            mask = masks[mk] & np.isfinite(ya) & np.isfinite(na)
            if mask.sum() < 20:
                continue
            tr = roi_eval(y[mask], p[mask], ya[mask], na[mask], gid[mask], date[mask])
            tr_s = {k: v for k, v in tr.items() if k not in ("profit_vec", "cost_vec")}
            f3_res["roi"][f"{mname}|{mk}"] = tr_s
            add_roi_test(TESTS, "NBA_H1_F3_ROI", f"{mname} ROI [{mk}]", "F3", mname, "KALSHI_ASK",
                         tr, notes="real Kalshi yes/no asks, exact ceil fee, spread<=0.05, edge>0.01")
    # save CSV preds for F3
    keep_models = ["B1_MARKET_GAUSS", "B1_EMPIRICAL", "PARENT_CPS", "PARENT_CPS_MIX", "M_PACE", "M_FOUL",
                   "M_COND_FULL", "M_KEY_CPS", "M_KEY_COND", "KEY_CPS"] + [f"CAND_{c}" for c in CANDIDATES]
    for mname in keep_models:
        if mname not in preds:
            continue
        pp = np.clip(preds[mname], 1e-6, 1 - 1e-6)
        for i in range(len(q)):
            CSV_ROWS.append({"scope": "NBA_H1_F3", "fold": "F3", "model": mname,
                             "gid": gid[i], "date_et": date[i], "line": float(q["line"].iloc[i]),
                             "direction": int(q["direction"].iloc[i]), "y": float(y[i]),
                             "p": float(pp[i])})
    # model fit audit
    f3_res["fit"] = {
        "n_train_games": int(len(train)),
        "gauss": models["gauss"], "cps": models["cps"], "tier_thresholds": models["thr"],
        "key_theta": {str(k): v for k, v in models["key_theta"].items()},
        "key_obs": {str(k): v for k, v in models["key_obs"].items()},
        "key_exp": {str(k): v for k, v in models["key_exp"].items()},
        "cond_arms": [{"name": a["name"], "n_feats": len(a["feats"]), "b0": a["model"]["b0"],
                       "g0": a["model"]["g0"], "success": a["model"]["success"]} for a in models["cond_arms"]],
    }
    # candidate definitions/test counts
    f3_res["models_summary"] = {m: vals for m, vals in f3_res["models"].items()}
    f3_audit.update({k: v for k, v in f3_res.items() if k not in ("models", "roi", "fit", "models_summary")})
    f3_audit["models_summary"] = f3_res["models_summary"]
    f3_audit["roi_summary"] = f3_res["roi"]
    f3_audit["fit"] = f3_res["fit"]
    return f3_res


# ---------------------------------------------------------------------------
# DuckDB quote_time_log microstructure candidate (walk-forward F3 OOS)
# ---------------------------------------------------------------------------
def _sigmoid(z):
    z = np.clip(z, -35, 35)
    return 1.0 / (1.0 + np.exp(-z))


def _fit_logit(X, y, lam=1.0):
    def obj(b):
        z = X @ b
        nll = np.sum(np.logaddexp(0.0, z) - y * z)
        reg = 0.5 * lam * np.sum(b[1:] ** 2)
        return float(nll + reg)
    b0 = np.zeros(X.shape[1])
    res = minimize(obj, b0, method="L-BFGS-B")
    return res.x


def load_duck_micro_features():
    con = duckdb.connect()
    q = """
    WITH snap AS (
      SELECT ticker, (yes_bid + yes_ask) / 2.0 AS mid,
             yes_ask - yes_bid AS qsp, minutes_to_tip
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
      WHERE series = 'KXNBASPREAD' AND pregame = true AND ask_valid = true
        AND minutes_to_tip BETWEEN 5 AND 240
        AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
        AND yes_bid > 0 AND yes_ask < 1 AND yes_ask > yes_bid
    )
    SELECT ticker,
           stddev_samp(mid) AS qvol,
           max(mid) - min(mid) AS qrange,
           avg(qsp) AS qspread,
           count(*) AS n_snap,
           arg_max(mid, minutes_to_tip) - arg_min(mid, minutes_to_tip) AS qdrift
    FROM snap GROUP BY ticker
    """
    df = con.execute(q).df(); con.close()
    return df


def eval_duckdb_micro_candidate(q, TESTS, AUDIT):
    micro = load_duck_micro_features()
    log(f"DuckDB quote microstructure: tickers={len(micro)} rows={len(micro)}")
    j = q.copy()
    j["ticker"] = j["ticker"].astype(str)
    j = j.merge(micro, on="ticker", how="left")
    for c in ["qvol", "qrange", "qspread", "n_snap", "qdrift"]:
        j[c] = pd.to_numeric(j[c], errors="coerce")
    n_matched = int(j["qvol"].notna().sum())
    j["qvol"] = j["qvol"].fillna(0.0)
    j["qspread"] = j["qspread"].fillna(j["qspread"].median() if j["qspread"].notna().any() else 0.0)
    y = pd.to_numeric(j["y"], errors="coerce").to_numpy(float)
    mid = np.clip(pd.to_numeric(j["mid_yes"], errors="coerce").to_numpy(float), 0.01, 0.99)
    date = j["ds"].astype(str).to_numpy()
    gid = j["gid"].astype(str).to_numpy()
    ok = np.isfinite(y) & np.isfinite(mid) & (np.abs(np.log(mid / (1 - mid))) < 12)
    dates = sorted(pd.unique(date[ok]))
    base = np.full(len(j), np.nan)
    cand = {c: np.full(len(j), np.nan) for c in ["qvol", "qspread"]}
    logit_mid = np.log(mid / (1 - mid))
    for di in range(4, len(dates)):
        train_dates = dates[:di]
        test_date = dates[di]
        trm = ok & np.isin(date, train_dates)
        tem = ok & (date == test_date)
        if trm.sum() < 100 or tem.sum() == 0 or len(np.unique(y[trm])) < 2:
            continue
        Xb_tr = np.column_stack([np.ones(trm.sum()), logit_mid[trm]])
        b_base = _fit_logit(Xb_tr, y[trm], lam=1.0)
        base[tem] = _sigmoid(np.column_stack([np.ones(tem.sum()), logit_mid[tem]]) @ b_base)
        for cname in ["qvol", "qspread"]:
            v = j[cname].to_numpy(float)
            mu = np.nanmean(v[trm]); sd = np.nanstd(v[trm])
            if not np.isfinite(sd) or sd < 1e-12:
                continue
            ztr = np.clip((v[trm] - mu) / sd, -5, 5)
            zte = np.clip((v[tem] - mu) / sd, -5, 5)
            X_tr = np.column_stack([np.ones(trm.sum()), logit_mid[trm], ztr])
            X_te = np.column_stack([np.ones(tem.sum()), logit_mid[tem], zte])
            b = _fit_logit(X_tr, y[trm], lam=1.0)
            cand[cname][tem] = _sigmoid(X_te @ b)
    out = {"n_rows": int(len(j)), "n_matched_ticker": int(n_matched),
           "n_dates": int(len(dates)), "n_oos_dates": int(max(len(dates) - 4, 0)),
           "candidates": {}, "definitions": {
               "duck_mkt_qvol": "pregame KXNBASPREAD yes mid quote volatility (std across 5-240 min snapshots) in quote_time_log (DuckDB)",
               "duck_mkt_qspread": "pregame KXNBASPREAD mean quoted yes spread (5-240 min snapshots) in quote_time_log (DuckDB)"}}
    for cname, key in [("duck_mkt_qvol", "qvol"), ("duck_mkt_qspread", "qspread")]:
        p = cand[key]
        out["candidates"][cname] = {}
        # walk-forward logistic recalibration baseline + candidate
        mask = np.isfinite(p) & np.isfinite(base) & ok
        if mask.sum() < 50:
            out["candidates"][cname] = {"n": int(mask.sum()), "error": "insufficient OOS rows"}
            continue
        pb = np.clip(base[mask], 1e-6, 1 - 1e-6)
        pc = np.clip(p[mask], 1e-6, 1 - 1e-6)
        mets = {"n": int(mask.sum()), "n_dates": int(pd.Series(date[mask]).nunique()),
                "n_gid": int(pd.Series(gid[mask]).nunique()),
                "brier": float(np.mean((pc - y[mask]) ** 2)),
                "logloss": float(np.mean(-(y[mask] * np.log(pc) + (1 - y[mask]) * np.log(1 - pc)))),
                "recal_brier": float(np.mean((pb - y[mask]) ** 2)),
                "recal_logloss": float(np.mean(-(y[mask] * np.log(pb) + (1 - y[mask]) * np.log(1 - pb))))}
        out["candidates"][cname].update(mets)
        for base_name, pbase in [("KALSHI_MID", np.clip(mid[mask], 1e-6, 1 - 1e-6)), ("DUCK_MKT_RECAL", pb)]:
            ev = score_eval(y[mask], pc, pbase, gid[mask], date[mask])
            add_test(TESTS, "NBA_H1_F3_DUCKDB", f"{cname} vs {base_name}", "F3_WF", cname, base_name, ev,
                     n_extra={"scope": "all"})
            out["candidates"][cname][f"d_brier_vs_{base_name}"] = float(ev["d_brier"])
            out["candidates"][cname][f"p_vs_{base_name}"] = float(ev["p_value"])
    AUDIT.update(out)
    return out


# ---------------------------------------------------------------------------
# NBA H2: 1H bivariate/Skellam half-split model
# ---------------------------------------------------------------------------
def load_nba_h2_fit_data(hist_games):
    log("loading 2025-26 1H outcomes from summary_slim ...")
    ss = m494.parse_summary_slim()
    ss["gid"] = ss["gid"].astype(str)
    h = hist_games[hist_games["season_label"] == "2025-26"].copy()
    h["gid"] = h["gid"].astype(str)
    m = h.merge(ss[["gid", "home_h1", "away_h1", "home_q1", "away_q1"]], on="gid", how="left")
    m = m[m["home_h1"].notna() & m["away_h1"].notna()].copy()
    m["h1_home"] = pd.to_numeric(m["home_h1"], errors="coerce")
    m["h1_away"] = pd.to_numeric(m["away_h1"], errors="coerce")
    m["h1_total"] = m["h1_home"] + m["h1_away"]
    m["h1_margin"] = m["h1_home"] - m["h1_away"]
    m["h1_margin_anchor"] = 0.5 * pd.to_numeric(m["home_margin_anchor"], errors="coerce")
    m["h1_total_anchor"] = 0.5 * pd.to_numeric(m["total_anchor"], errors="coerce")
    log(f"NBA H2 fit rows={len(m)} (2025-26 only; 2023-24/24-25 1H absent)")
    return m


def fit_h2_models(h2_train):
    y = h2_train["h1_margin"].to_numpy(float)
    anc = h2_train["h1_margin_anchor"].to_numpy(float)
    tot_anc = h2_train["h1_total_anchor"].to_numpy(float)
    abs_anc = np.abs(anc)
    fav_sign = np.sign(anc)
    res = y - anc
    # naive Gaussian
    bias_naive = float(np.mean(res)); sigma_naive = float(np.std(res, ddof=0))
    # total fraction
    phi_t = float(np.nanmean(h2_train["h1_total"].to_numpy(float) / np.maximum(2.0 * tot_anc, 1e-9)))
    # regression residual on |anchor| and favorite sign
    X = np.column_stack([np.ones(len(h2_train)), abs_anc, fav_sign])
    ok = np.isfinite(res) & np.isfinite(X).all(axis=1)
    coef, *_ = np.linalg.lstsq(X[ok], res[ok], rcond=None)
    pred_res = X @ coef
    resid = res - pred_res
    # heteroscedastic Gaussian sigma: log sigma = g0 + g1*log(total_half / mean)
    ltot = np.log(np.maximum(tot_anc, 20.0) / np.nanmean(tot_anc))
    def nll_sig(th):
        ls = th[0] + th[1] * ltot[ok]
        v = np.exp(2 * np.clip(ls, -3, 2))
        return 0.5 * np.sum(resid[ok] ** 2 / v + 2 * np.clip(ls, -3, 2))
    sres = minimize(nll_sig, np.array([math.log(max(np.std(resid[ok]), 0.5)), 0.0]), method="L-BFGS-B")
    g0 = float(sres.x[0]); g1 = float(sres.x[1])
    sigma_i_fit = np.exp(np.clip(g0 + g1 * ltot, -3, 2))
    mean_abs_mu = float(np.mean(np.abs(anc + pred_res)))
    _, j2, rr = m726.shape_moments("mid")
    var_fit = float(np.mean(sigma_i_fit ** 2))
    a_fit = max(0.05, (var_fit - mean_abs_mu * rr) / (2 * j2))
    return {
        "bias_naive": bias_naive, "sigma_naive": max(sigma_naive, 0.5),
        "phi_t": phi_t,
        "coef": coef.tolist(),  # [b0, b_abs_anchor, b_fav_sign]
        "g0": g0, "g1": g1,
        "sigma_mean": float(np.mean(sigma_i_fit)),
        "a_fit": float(a_fit),
        "target_var_fit": var_fit,
        "mean_abs_mu": mean_abs_mu,
        "n": int(ok.sum()),
        "fav_slow_bias": float(coef[2]),
        "total_frac": phi_t,
    }


def predict_h2_half(df, h2m, anchor_col="home_margin_anchor"):
    """Predict 1H home-margin models for F3 rows whose anchor is full-game anchor."""
    full_anc = pd.to_numeric(df[anchor_col], errors="coerce").to_numpy(float)
    anc = 0.5 * full_anc
    line = df["line"].to_numpy(float)
    direction = df["direction"].to_numpy(int)
    out = {}
    # naive Gaussian (0.5 anchor)
    mu0 = anc + h2m["bias_naive"]
    out["H2_NAIVE_GAUSS"] = np.clip(norm.sf((line - direction * mu0) / h2m["sigma_naive"]), 1e-6, 1 - 1e-6)
    # naive CPS with same variance
    _, a0 = _sigma_to_a(np.full(len(df), h2m["sigma_naive"] ** 2), mu0)
    cache = {}
    out["H2_NAIVE_CPS"] = np.clip(_pred_pmf_rows(cache, mu0, a0, line, direction, "mid"), 1e-6, 1 - 1e-6)
    # fitted mean/CPS
    coef = h2m["coef"]
    abs_anc = np.abs(anc); fav_sign = np.sign(anc)
    mu_fit = anc + coef[0] + coef[1] * abs_anc + coef[2] * fav_sign
    tot_anc = 0.5 * pd.to_numeric(df.get("total_anchor", np.nan), errors="coerce").to_numpy(float)
    mean_tot = np.nanmean(tot_anc[np.isfinite(tot_anc)]) if np.isfinite(tot_anc).any() else 112.0
    ltot = np.log(np.maximum(tot_anc, 20.0) / max(mean_tot, 1.0))
    sig_i = np.exp(np.clip(h2m["g0"] + h2m["g1"] * ltot, -3, 2))
    # if total_anchor missing, use mean sigma
    sig_i = np.where(np.isfinite(sig_i), sig_i, h2m["sigma_mean"])
    out["H2_FIT_GAUSS"] = np.clip(norm.sf((line - direction * mu_fit) / sig_i), 1e-6, 1 - 1e-6)
    mu_fit_cps, a_fit_i = _sigma_to_a(sig_i ** 2, mu_fit)
    cache2 = {}
    out["H2_FIT_CPS"] = np.clip(_pred_pmf_rows(cache2, mu_fit_cps, a_fit_i, line, direction, "mid"), 1e-6, 1 - 1e-6)
    return out, mu_fit, sig_i


def _sigma_to_a(var, mu):
    _, j2, rr = m726.shape_moments("mid")
    a = np.maximum((np.asarray(var, float) - np.abs(np.asarray(mu, float)) * rr) / (2.0 * j2), 0.05)
    return mu, a


def eval_nba_h2(hist_games, TESTS, h2_audit, CSV_ROWS):
    log("NBA H2: fitting 1H half-split model on 2025-26 and evaluating F3 1H period spread quotes ...")
    h2_train = load_nba_h2_fit_data(hist_games)
    h2m = fit_h2_models(h2_train)
    games_2026 = m494.parse_2026_27_games()
    main_lines = m494.load_quote_main_lines()
    panel, pmeta = m494.load_f3_panel(games_2026, main_lines)
    panel["et_date"] = panel["et_date"].astype(str)
    panel = panel[~panel["et_date"].isin(NOV_EXCL)].copy()
    # actual 1H home margin from games_2026
    gmap = {}
    for r in games_2026.itertuples(index=False):
        hls = list(r.home_ls); als = list(r.away_ls)
        if len(hls) >= 2 and len(als) >= 2:
            gmap[str(r.gid)] = (hls[0] + hls[1]) - (als[0] + als[1])
    p1 = panel[(panel["period"] == "1H") & (panel["market"] == "spread")].copy()
    p1["gid"] = p1["gid"].astype(str)
    p1["direction"] = np.where(p1["away_side"].astype(bool), -1, 1)
    p1["y"] = p1["y_yes"].astype(float)
    p1["anchor_home_margin"] = -pd.to_numeric(p1["spread_line"], errors="coerce")
    p1["total_anchor"] = pd.to_numeric(p1["total_line"], errors="coerce")
    p1["home_margin_anchor"] = p1["anchor_home_margin"]
    p1["line"] = pd.to_numeric(p1["line"], errors="coerce")
    p1 = p1[p1["line"].notna() & p1["anchor_home_margin"].notna() & p1["y"].notna()].copy()
    p1["actual_h1_home_margin"] = p1["gid"].map(gmap)
    # verify outcomes against linescore
    vmask = p1["actual_h1_home_margin"].notna()
    p1["h1_y_check"] = ((p1["direction"] * p1["actual_h1_home_margin"]) > p1["line"]).astype(float)
    mismatch = int((vmask & (p1["h1_y_check"] != p1["y"])).sum())
    p1 = p1[vmask].copy()
    # restrict to Dec 2026 settled dates (panel already Dec)
    p1 = p1[p1["et_date"].astype(str).str.startswith("2026-12")].copy()
    preds, mu_fit, sig_i = predict_h2_half(p1, h2m)
    y = p1["y"].to_numpy(float); gid = p1["gid"].astype(str).to_numpy(); date = p1["et_date"].astype(str).to_numpy()
    p_mid = p1["mid_yes"].to_numpy(float)
    ya = pd.to_numeric(p1["ask"], errors="coerce").to_numpy(float)
    na = pd.to_numeric(p1["no_ask"], errors="coerce").to_numpy(float)
    h2res = {
        "fit": h2m,
        "fit_data": {"n": int(len(h2_train)), "seasons": ["2025-26"], "h1_hist_2023_24_2024_25_covered": False},
        "f3": {"n_legs": int(len(p1)), "n_games": int(p1["gid"].nunique()), "n_dates": int(p1["et_date"].nunique()),
               "date_min": str(p1["et_date"].min()), "date_max": str(p1["et_date"].max()),
               "linescore_mismatch": mismatch, "panel_meta": {k: v for k, v in pmeta.items() if k != "drop"},
               "models": {}, "roi": {}},
    }
    for mname, p in preds.items():
        p = np.clip(p, 1e-6, 1 - 1e-6)
        h2res["f3"]["models"][mname] = {
            "brier": float(np.mean((p - y) ** 2)),
            "logloss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p)))),
        }
        for base_name, pb in [("KALSHI_MID", p_mid), ("H2_NAIVE_GAUSS", preds["H2_NAIVE_GAUSS"])]:
            if base_name == mname:
                continue
            pb2 = np.clip(pb, 1e-6, 1 - 1e-6)
            ev = score_eval(y, p, pb2, gid, date)
            add_test(TESTS, "NBA_H2_F3", f"{mname} vs {base_name}", "F3_H2", mname, base_name, ev)
        tr = roi_eval(y, p, ya, na, gid, date)
        tr_s = {k: v for k, v in tr.items() if k not in ("profit_vec", "cost_vec")}
        h2res["f3"]["roi"][mname] = tr_s
        add_roi_test(TESTS, "NBA_H2_F3_ROI", f"{mname} ROI", "F3_H2", mname, "KALSHI_ASK", tr)
        for i in range(len(p1)):
            CSV_ROWS.append({"scope": "NBA_H2_F3", "fold": "F3_H2", "model": mname,
                             "gid": gid[i], "date_et": date[i], "line": float(p1["line"].iloc[i]),
                             "direction": int(p1["direction"].iloc[i]), "y": float(y[i]), "p": float(p[i])})
    h2_audit.update(h2res)
    return h2res


# ---------------------------------------------------------------------------
# NFL / CFB key numbers + eliminated-team H2
# ---------------------------------------------------------------------------
NFL_CSV = ROOT / "data/raw/nfl_games.csv"
CFB_JSONL = ROOT / "data/raw/cfb/games.jsonl"
NFL_KEYS = (2, 3, 4, 6, 7, 8, 10, 11, 13, 14, 17)
CFB_KEYS = NFL_KEYS


def load_nfl_games():
    g = pd.read_csv(NFL_CSV)
    for c in ["home_score", "away_score", "spread_line", "total_line", "week"]:
        g[c] = pd.to_numeric(g.get(c), errors="coerce")
    g["season"] = pd.to_numeric(g["season"], errors="coerce")
    g["date_et"] = g["gameday"].astype(str).str[:10]
    g["home_team"] = g["home_team"].astype(str)
    g["away_team"] = g["away_team"].astype(str)
    g["espn"] = g.get("espn", "").astype(str)
    x = g[(g["season"].between(2020, 2026)) & (g["game_type"] == "REG")
          & g["home_score"].notna() & g["away_score"].notna()
          & g["spread_line"].notna() & g["total_line"].notna()].copy()
    x = x[~x["date_et"].isin(NOV_EXCL)].copy()
    x["home_margin"] = x["home_score"] - x["away_score"]
    x["total_points"] = x["home_score"] + x["away_score"]
    x["home_margin_anchor"] = -x["spread_line"]
    x["total_anchor"] = x["total_line"]
    x["abs_spread"] = x["home_spread_abs"] = x["spread_line"].abs()
    # causal prior wins/losses per team within season
    x = x.sort_values(["season", "week", "gameday", "game_id"]).reset_index(drop=True)
    w = {}; l = {}; gp = {}
    prior_w_h = []; prior_l_h = []; prior_g_h = []
    prior_w_a = []; prior_l_a = []; prior_g_a = []
    for r in x.itertuples(index=False):
        key_h = (int(r.season), r.home_team); key_a = (int(r.season), r.away_team)
        wh, lh, gh = w.get(key_h, 0), l.get(key_h, 0), gp.get(key_h, 0)
        wa, la, ga = w.get(key_a, 0), l.get(key_a, 0), gp.get(key_a, 0)
        prior_w_h.append(wh); prior_l_h.append(lh); prior_g_h.append(gh)
        prior_w_a.append(wa); prior_l_a.append(la); prior_g_a.append(ga)
        if r.home_score > r.away_score:
            w[key_h] = wh + 1; l[key_h] = lh; w[key_a] = wa; l[key_a] = la + 1
        elif r.home_score < r.away_score:
            w[key_h] = wh; l[key_h] = lh + 1; w[key_a] = wa + 1; l[key_a] = la
        else:
            w[key_h] = wh; l[key_h] = lh; w[key_a] = wa; l[key_a] = la
        gp[key_h] = gh + 1; gp[key_a] = ga + 1
    x["prior_w_h"] = prior_w_h; x["prior_l_h"] = prior_l_h; x["prior_g_h"] = prior_g_h
    x["prior_w_a"] = prior_w_a; x["prior_l_a"] = prior_l_a; x["prior_g_a"] = prior_g_a
    # eliminated from 9+ wins: max possible wins < 9 => prior_losses >= 9 (17-game season)
    x["home_elim"] = (x["prior_l_h"] >= 9).astype(float)
    x["away_elim"] = (x["prior_l_a"] >= 9).astype(float)
    x["elim_any"] = ((x["home_elim"] > 0) | (x["away_elim"] > 0)).astype(float)
    x["elim_both"] = ((x["home_elim"] > 0) & (x["away_elim"] > 0)).astype(float)
    log(f"NFL games rows={len(x)} seasons={x.groupby('season').size().to_dict()} elim_any={int(x['elim_any'].sum())}")
    return x


def load_cfb_games():
    rows = []
    for line in open(CFB_JSONL):
        r = json.loads(line)
        if not r.get("completed"):
            continue
        teams = {t.get("home"): t for t in r.get("teams", [])}
        if len(teams) != 2:
            continue
        h = teams.get(True); a = teams.get(False)
        if h is None or a is None:
            continue
        hs = h.get("score"); as_ = a.get("score")
        if hs is None or as_ is None:
            continue
        odds = r.get("odds") or []
        sp = np.nan
        tot = np.nan
        if odds:
            o = odds[0]
            sp = o.get("spread", np.nan)
            tot = o.get("overUnder", np.nan)
            try:
                if not np.isfinite(sp):
                    sp = float(o.get("details", "").split()[-1])
            except Exception:
                sp = np.nan
        rows.append({
            "gid": str(r.get("event") or r.get("id")), "season_label": "2026", "date_et": str(r.get("date"))[:10],
            "home_team": str(h.get("abbr") or h.get("shortDisplayName") or h.get("name")),
            "away_team": str(a.get("abbr") or a.get("shortDisplayName") or a.get("name")),
            "home_score": float(hs), "away_score": float(as_),
            "spread_line": float(sp) if sp is not None and np.isfinite(sp) else np.nan,
            "total_line": float(tot) if tot is not None and np.isfinite(tot) else np.nan,
        })
    x = pd.DataFrame(rows)
    x = x[x["spread_line"].notna() & x["total_line"].notna() & x["home_score"].notna() & x["away_score"].notna()].copy()
    x = x[~x["date_et"].isin(NOV_EXCL)].copy()
    # exclude today's possibly in-progress games
    x = x[x["date_et"] < "2026-12-26"].copy()
    x["home_margin"] = x["home_score"] - x["away_score"]
    x["total_points"] = x["home_score"] + x["away_score"]
    x["home_margin_anchor"] = -x["spread_line"]
    x["total_anchor"] = x["total_line"]
    x["abs_spread"] = x["spread_line"].abs()
    log(f"CFB games rows={len(x)} dates {x['date_et'].min()}..{x['date_et'].max()}")
    return x


def fit_key_nfl(train, keys=NFL_KEYS, alpha=10.0):
    g = fit_gauss(train)
    anc = train["home_margin_anchor"].to_numpy(float)
    y = train["home_margin"].to_numpy(float)
    # discrete Gaussian PMF on integer margins for key theta estimation
    kset = list(keys)
    obs = {}; exp = {}
    for k in kset:
        obs[k] = float(np.sum(np.abs(np.rint(y)) == k))
        e = 0.0
        for i in range(len(train)):
            for m in (k, -k):
                p = norm.cdf((m + 0.5 - anc[i] - g["bias"]) / g["sigma"]) - norm.cdf((m - 0.5 - anc[i] - g["bias"]) / g["sigma"])
                e += max(p, 0.0)
        exp[k] = float(e)
    theta = {k: float(np.clip(math.log((obs[k] + alpha) / (exp[k] + alpha)), -0.6, 0.6)) for k in kset}
    return {"gauss": g, "theta": theta, "obs": obs, "exp": exp, "keys": kset}


def nfl_pred_models(df, models):
    n = len(df)
    line = df["line"].to_numpy(float); direction = df["direction"].to_numpy(int)
    anchor = df["home_margin_anchor"].to_numpy(float)
    out = {}
    g = models["gauss"]
    mu = direction * (anchor + g["bias"])
    out["B1_MARKET_GAUSS"] = np.clip(norm.sf((line - mu) / g["sigma"]), 1e-6, 1 - 1e-6)
    # empirical residual KDE
    emp = models["emp"]
    out["B1_EMPIRICAL"] = pred_emp(emp, anchor, line, direction)
    # key tilted discrete Gaussian PMF
    theta = models["key"]["theta"]; keys = models["key"]["keys"]
    grid = np.arange(-80, 81)
    p_key = np.empty(n)
    for i in range(n):
        a = anchor[i] + g["bias"]; s = g["sigma"]
        pmf = norm.cdf((grid + 0.5 - a) / s) - norm.cdf((grid - 0.5 - a) / s)
        w = np.ones_like(pmf)
        for k in keys:
            if abs(theta.get(k, 0)) > 1e-12:
                w[np.abs(grid) == k] = math.exp(theta[k])
        pmf = np.clip(pmf * w, 0, None)
        pmf = pmf / max(pmf.sum(), 1e-12)
        if direction[i] >= 0:
            p_key[i] = pmf[grid > line[i] + 1e-9].sum()
        else:
            p_key[i] = pmf[(-grid) > line[i] + 1e-9].sum()
    out["KEY_GAUSS"] = np.clip(p_key, 1e-6, 1 - 1e-6)
    # eliminated-team dispersion model
    em = models["elim"]
    if em is not None and "elim_any" in df.columns:
        elim = df["elim_any"].fillna(0).to_numpy(float)
        sig_i = g["sigma"] * np.exp(em["delta"] * elim)
        mu_e = direction * (anchor + g["bias"] + em.get("bias_elim", 0.0) * elim)
        out["ELIM_DISP_GAUSS"] = np.clip(norm.sf((line - mu_e) / sig_i), 1e-6, 1 - 1e-6)
    return out


def fit_elim_model(train):
    anc = train["home_margin_anchor"].to_numpy(float)
    y = train["home_margin"].to_numpy(float)
    elim = train["elim_any"].fillna(0).to_numpy(float)
    r = y - anc
    if elim.sum() < 10 or (1 - elim).sum() < 10:
        return None
    # MLE Gaussian with bias, sigma0, delta (sigma_elim=sigma0*exp(delta)), bias_elim
    def nll(th):
        b0, ls0, delta, b_elim = th
        sig = np.exp(np.clip(ls0 + delta * elim, -3, 4))
        mu = anc + b0 + b_elim * elim
        return 0.5 * np.sum((y - mu) ** 2 / sig ** 2 + 2 * np.log(sig))
    res = minimize(nll, np.array([0.0, math.log(max(np.std(r), 1.0)), 0.0, 0.0]), method="L-BFGS-B")
    b0, ls0, delta, b_elim = res.x
    # variance ratio raw
    vr = float(np.var(r[elim > 0], ddof=1) / max(np.var(r[elim == 0], ddof=1), 1e-9))
    return {"bias": float(b0), "sigma0": float(np.exp(ls0)), "delta": float(delta),
            "bias_elim": float(b_elim), "var_ratio": vr, "n_elim": int(elim.sum()),
            "n_non": int((1 - elim).sum()), "success": bool(res.success)}


def fit_emp_nfl(train):
    return fit_empirical(train)


def build_nfl_alt(games, lines=np.arange(0.5, 17.6, 1.0)):
    rows = []
    for r in games.itertuples(index=False):
        anc = float(r.home_margin_anchor); hm = float(r.home_margin); gid = str(getattr(r, "game_id", getattr(r, "gid", "")))
        date = str(r.date_et)
        elim = float(getattr(r, "elim_any", 0.0)) if hasattr(r, "elim_any") else 0.0
        for ln in lines:
            for d in (1, -1):
                rows.append((gid, date, float(ln), int(d), 1.0 if d * hm > ln else 0.0, anc, elim))
    d = pd.DataFrame(rows, columns=["gid", "date_et", "line", "direction", "y", "home_margin_anchor", "elim_any"])
    return d


def fit_nfl_models(train):
    g = fit_gauss(train)
    emp = fit_emp_nfl(train)
    key = fit_key_nfl(train)
    elim = fit_elim_model(train)
    return {"gauss": g, "emp": emp, "key": key, "elim": elim}


def run_football_folds(games, sport, TESTS, AUDIT, CSV_ROWS, keys):
    folds = [("F1", ["2023"], "2024"), ("F2", ["2023", "2024"], "2025")]
    if sport == "CFB":
        folds = []
    res = []
    for fold, trs, tes in folds:
        tr = games[games["season"].astype(str).isin(trs) & ~games["date_et"].isin(NOV_EXCL)].copy()
        te = games[games["season"].astype(str).isin([tes]) & ~games["date_et"].isin(NOV_EXCL)].copy()
        if len(tr) < 30 or len(te) < 30:
            log(f"{sport} {fold} insufficient rows tr={len(tr)} te={len(te)}")
            continue
        models = fit_nfl_models(tr)
        alts = build_nfl_alt(te)
        preds = nfl_pred_models(alts, models)
        y = alts["y"].to_numpy(float)
        gid = alts["gid"].astype(str).to_numpy(); date = alts["date_et"].astype(str).to_numpy()
        masks = {"all": np.ones(len(alts), bool),
                 "key": np.isin(alts["line"].to_numpy(float), [2.5, 3.5, 6.5, 7.5, 10.5, 13.5]),
                 "close": alts["line"].to_numpy(float) <= 7.5}
        out = {"fold": fold, "train_seasons": trs, "test_season": tes, "n_train_games": int(len(tr)),
               "n_test_games": int(len(te)), "n_alt_rows": int(len(alts)),
               "key_intensity": {}, "models": {}, "gauss": models["gauss"], "elim_fit": models["elim"]}
        for k in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 17]:
            emp = float((np.abs(te["home_margin"].to_numpy(int)) == k).mean())
            # expected under gauss
            anc = te["home_margin_anchor"].to_numpy(float)
            e = np.mean([norm.cdf((m + 0.5 - a - models["gauss"]["bias"]) / models["gauss"]["sigma"])
                         - norm.cdf((m - 0.5 - a - models["gauss"]["bias"]) / models["gauss"]["sigma"])
                         for a in anc for m in (k, -k)])
            out["key_intensity"][str(k)] = {"emp": emp, "gauss_exp": float(e), "ratio": emp / max(e, 1e-9)}
        for mname, p in preds.items():
            p = np.clip(p, 1e-6, 1 - 1e-6)
            out["models"][mname] = {mk: {"n": int(mask.sum()),
                                         "brier": float(np.mean((p[mask] - y[mask]) ** 2)),
                                         "logloss": float(np.mean(-(y[mask] * np.log(p[mask]) + (1 - y[mask]) * np.log(1 - p[mask]))))}
                                    for mk, mask in masks.items() if mask.sum()}
            for base in ["B1_MARKET_GAUSS", "B1_EMPIRICAL", "KEY_GAUSS", "ELIM_DISP_GAUSS"]:
                if base == mname or base not in preds:
                    continue
                pb = np.clip(preds[base], 1e-6, 1 - 1e-6)
                for mk in ("all", "key", "close"):
                    mask = masks[mk]
                    if mask.sum() < 30:
                        continue
                    ev = score_eval(y[mask], p[mask], pb[mask], gid[mask], date[mask])
                    add_test(TESTS, f"{sport}_H1_{fold}" if base in ("B1_MARKET_GAUSS", "B1_EMPIRICAL", "KEY_GAUSS") else f"{sport}_H2_{fold}",
                             f"{mname} vs {base} [{mk}]", fold, mname, base, ev, n_extra={"scope": mk})
        for mname in ["B1_MARKET_GAUSS", "KEY_GAUSS", "ELIM_DISP_GAUSS"]:
            if mname not in preds:
                continue
            pp = np.clip(preds[mname], 1e-6, 1 - 1e-6)
            for i in range(len(alts)):
                if alts["line"].iloc[i] <= 10.5:
                    CSV_ROWS.append({"scope": f"{sport}_{fold}", "fold": fold, "model": mname,
                                     "gid": gid[i], "date_et": date[i], "line": float(alts["line"].iloc[i]),
                                     "direction": int(alts["direction"].iloc[i]), "y": float(y[i]), "p": float(pp[i])})
        out["models_summary"] = {m: vals.get("all", {}) for m, vals in out["models"].items()}
        # strip big per-mask dict? keep
        res.append(out)
        AUDIT.append({k: v for k, v in out.items() if k != "models"} | {"models_summary": out["models_summary"]})
        log(f"{sport} fold {fold} done tr={len(tr)} te={len(te)}")
    return res


# --- CFB 2026 exploratory split + F3 NFL quotes ---
def run_cfb_exploratory(games, TESTS, AUDIT, CSV_ROWS):
    log("CFB 2026 exploratory key-number / bowl-eliminated extension ...")
    g = games.copy()
    # bowl eligibility elimination: prior losses >= 7 (cannot reach 6 wins in 12 games)
    g = g.sort_values(["date_et", "gid"]).reset_index(drop=True)
    w = {}; l = {}; gp = {}
    pwh = []; plh = []; pwa = []; pla = []
    for r in g.itertuples(index=False):
        kh = r.home_team; ka = r.away_team
        pwh.append(w.get(kh, 0)); plh.append(l.get(kh, 0)); pwa.append(w.get(ka, 0)); pla.append(l.get(ka, 0))
        if r.home_score > r.away_score:
            w[kh] = w.get(kh, 0) + 1; l[kh] = l.get(kh, 0)
            w[ka] = w.get(ka, 0); l[ka] = l.get(ka, 0) + 1
        elif r.home_score < r.away_score:
            w[kh] = w.get(kh, 0); l[kh] = l.get(kh, 0) + 1
            w[ka] = w.get(ka, 0) + 1; l[ka] = l.get(ka, 0)
        else:
            w[kh] = w.get(kh, 0); l[kh] = l.get(kh, 0)
            w[ka] = w.get(ka, 0); l[ka] = l.get(ka, 0)
        gp[kh] = gp.get(kh, 0) + 1; gp[ka] = gp.get(ka, 0) + 1
    g["prior_l_h"] = plh; g["prior_l_a"] = pla
    g["elim_any"] = ((g["prior_l_h"] >= 7) | (g["prior_l_a"] >= 7)).astype(float)
    g["season"] = 2026
    # split early vs late (late includes bowls) for exploratory OOS
    tr = g[g["date_et"] < "2026-11-15"].copy()
    te = g[g["date_et"] >= "2026-11-15"].copy()
    if len(tr) < 30 or len(te) < 30:
        both_models = fit_nfl_models(g)
        alts = build_nfl_alt(g)
        preds = nfl_pred_models(alts, both_models)
        y = alts["y"].to_numpy(float)
        row = {"n_games": int(len(g)), "n_train": int(len(tr)), "n_test": int(len(te)),
               "key_intensity": {}, "models": {}, "note": "insufficient split; full-sample descriptive"}
        for k in [3, 7, 10, 14]:
            row["key_intensity"][str(k)] = {"emp": float((np.abs(g["home_margin"].to_numpy(int)) == k).mean())}
        for mname, p in preds.items():
            p = np.clip(p, 1e-6, 1 - 1e-6)
            row["models"][mname] = {"n": int(len(y)), "brier": float(np.mean((p - y) ** 2)),
                                    "logloss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))}
        AUDIT["CFB_2026"] = row
        return row
    models = fit_nfl_models(tr)
    alts = build_nfl_alt(te)
    preds = nfl_pred_models(alts, models)
    y = alts["y"].to_numpy(float)
    gid = alts["gid"].astype(str).to_numpy(); date = alts["date_et"].astype(str).to_numpy()
    row = {"n_games": int(len(g)), "n_train": int(len(tr)), "n_test": int(len(te)),
           "n_elim_test_games": int(te["elim_any"].sum()),
           "key_intensity": {}, "models": {}, "gauss": models["gauss"], "elim_fit": models["elim"]}
    for k in [1, 2, 3, 4, 5, 6, 7, 10, 14]:
        row["key_intensity"][str(k)] = {"emp": float((np.abs(te["home_margin"].to_numpy(int)) == k).mean()),
                                        "train_emp": float((np.abs(tr["home_margin"].to_numpy(int)) == k).mean())}
    for mname, p in preds.items():
        p = np.clip(p, 1e-6, 1 - 1e-6)
        row["models"][mname] = {"n": int(len(y)), "brier": float(np.mean((p - y) ** 2)),
                                "logloss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))}
        for base in ["B1_MARKET_GAUSS", "B1_EMPIRICAL", "KEY_GAUSS", "ELIM_DISP_GAUSS"]:
            if base == mname or base not in preds:
                continue
            pb = np.clip(preds[base], 1e-6, 1 - 1e-6)
            ev = score_eval(y, p, pb, gid, date)
            add_test(TESTS, "CFB_H1" if base in ("B1_MARKET_GAUSS", "B1_EMPIRICAL", "KEY_GAUSS") else "CFB_H2",
                     f"{mname} vs {base}", "CFB_OOS", mname, base, ev)
    AUDIT["CFB_2026"] = row
    return row


def load_nfl_f3_quotes(nfl_games):
    log("loading KXNFLSPREAD F3 quotes via DuckDB (limited coverage) ...")
    con = duckdb.connect()
    q = """
    WITH base AS (
      SELECT *,
        CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
        ROW_NUMBER() OVER (PARTITION BY ticker, side
          ORDER BY ABS(minutes_to_tip - 30), minutes_to_tip DESC, snapshot_ts_utc) AS rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet')
      WHERE series='KXNFLSPREAD' AND pregame=true AND ask_valid=true
        AND minutes_to_tip BETWEEN 5 AND 240
    ), q AS (
      SELECT ticker, MAX(event_ticker) event_ticker, MAX(kalshi_title) kalshi_title,
             MAX(line) line, MAX(sd) sd, MAX(game_id) game_id, MAX(game_start_utc) game_start_utc,
             MAX(CASE WHEN side='yes' THEN yes_bid END) yes_bid,
             MAX(CASE WHEN side='yes' THEN yes_ask END) yes_ask,
             MAX(CASE WHEN side='yes' THEN no_bid END) no_bid,
             MAX(CASE WHEN side='yes' THEN no_ask END) no_ask
      FROM base WHERE rn=1 GROUP BY ticker
    ) SELECT * FROM q
    """
    df = con.execute(q).df(); con.close()
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["spread_yes"] = df["yes_ask"] - df["yes_bid"]
    df["spread_no"] = df["no_ask"] - df["no_bid"]
    raw = len(df)
    df = df[(df["spread_yes"] <= SPREAD_MAX + 1e-9) & (df["spread_no"] <= SPREAD_MAX + 1e-9)].copy()
    for c in ["yes_bid", "yes_ask", "no_bid", "no_ask"]:
        df = df[df[c].notna() & (df[c] > 0) & (df[c] < 1)]
    df["mid_yes"] = (df["yes_bid"] + df["yes_ask"]) / 2.0
    df["ds"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df["game_id"] = df["game_id"].astype(str)
    # map to nfl_games by espn id
    ng = nfl_games.copy()
    ng["espn"] = ng["espn"].astype(str)
    cols = ["espn", "home_team", "away_team", "home_score", "away_score", "home_margin", "spread_line", "total_line", "gameday"]
    df = df.merge(ng[cols].drop_duplicates("espn"), left_on="game_id", right_on="espn", how="left")
    # derive team side from ticker suffix and title
    nfl_alias = {"LA": ["LAR", "LA"], "WSH": ["WAS", "WSH"], "JAX": ["JAC", "JAX"]}
    def side_from_row(r):
        tk = str(r.ticker)
        suf = tk.split("-")[-1]
        code = "".join(ch for ch in suf if ch.isalpha())
        ht, at = str(r.home_team), str(r.away_team)
        for ht_c, at_c in [(ht, at)]:
            h_aliases = nfl_alias.get(ht_c, [ht_c]); a_aliases = nfl_alias.get(at_c, [at_c])
            if code in h_aliases:
                return 1
            if code in a_aliases:
                return -1
        # title fallback: match known nickname/word from kalshi title using city/team tokens
        title = str(r.kalshi_title)
        # use team code contained in event suffix: try longest team code match
        almost = tk.split("-")[0] + "-" + tk.split("-")[1] if "-" in tk else tk
        return 0
    df["direction"] = df.apply(side_from_row, axis=1)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["y"] = np.where(df["direction"].to_numpy() * df["home_margin"].to_numpy(float) > df["line"].to_numpy(),
                       pd.to_numeric(df["yes_ask"], errors="coerce") * 0 + 1.0,
                       pd.to_numeric(df["yes_ask"], errors="coerce") * 0 + 0.0)
    df.loc[~np.isfinite(pd.to_numeric(df["home_margin"], errors="coerce")), "y"] = np.nan
    df = df[df["direction"] != 0].copy()
    df["home_margin_anchor"] = -pd.to_numeric(df["spread_line"], errors="coerce")
    df["total_anchor"] = pd.to_numeric(df["total_line"], errors="coerce")
    df = df[df["home_margin_anchor"].notna() & df["y"].notna() & ~df["ds"].isin(NOV_EXCL)].copy()
    df = df[df["ds"] < "2026-12-26"].copy()  # settled completed through Dec 25
    log(f"KXNFLSPREAD raw={raw} filtered/mapped={len(df)} dates={df['ds'].nunique() if len(df) else 0} games={df['game_id'].nunique() if len(df) else 0}")
    return df, {"raw_rows": int(raw), "settled_rows": int(len(df)),
                "n_dates": int(df["ds"].nunique()) if len(df) else 0,
                "n_games": int(df["game_id"].nunique()) if len(df) else 0,
                "date_min": str(df["ds"].min()) if len(df) else None,
                "date_max": str(df["ds"].max()) if len(df) else None,
                "direction_unmapped": int((df["direction"] == 0).sum()) if len(df) else 0}


def eval_nfl_f3(games, TESTS, audit, CSV_ROWS):
    f3, meta = load_nfl_f3_quotes(games)
    if len(f3) < 20:
        audit.update(meta); audit["note"] = "insufficient settled F3 NFL spread quotes"
        return
    train = games[games["season"].between(2023, 2025) & ~games["date_et"].isin(NOV_EXCL)].copy()
    models = fit_nfl_models(train)
    f3["home_margin_anchor"] = f3["home_margin_anchor"].astype(float)
    preds = nfl_pred_models(f3, models)
    y = f3["y"].to_numpy(float); gid = f3["game_id"].astype(str).to_numpy(); date = f3["ds"].astype(str).to_numpy()
    p_mid = f3["mid_yes"].to_numpy(float)
    ya = f3["yes_ask"].to_numpy(float); na = f3["no_ask"].to_numpy(float)
    meta["models"] = {}; meta["roi"] = {}
    for mname, p in preds.items():
        p = np.clip(p, 1e-6, 1 - 1e-6)
        meta["models"][mname] = {"n": int(len(y)), "brier": float(np.mean((p - y) ** 2)),
                                 "logloss": float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))}
        for base_name, pb in [("KALSHI_MID", p_mid), ("B1_MARKET_GAUSS", preds["B1_MARKET_GAUSS"])]:
            if base_name == mname:
                continue
            pb = np.clip(pb, 1e-6, 1 - 1e-6)
            ev = score_eval(y, p, pb, gid, date)
            add_test(TESTS, "NFL_H1_F3", f"{mname} vs {base_name}", "F3_NFL", mname, base_name, ev)
        tr = roi_eval(y, p, ya, na, gid, date)
        tr_s = {k: v for k, v in tr.items() if k not in ("profit_vec", "cost_vec")}
        meta["roi"][mname] = tr_s
        add_roi_test(TESTS, "NFL_H1_F3_ROI", f"{mname} ROI", "F3_NFL", mname, "KALSHI_ASK", tr)
        for i in range(len(f3)):
            CSV_ROWS.append({"scope": "NFL_F3", "fold": "F3_NFL", "model": mname,
                             "gid": gid[i], "date_et": date[i], "line": float(f3["line"].iloc[i]),
                             "direction": int(f3["direction"].iloc[i]), "y": float(y[i]), "p": float(p[i])})
    audit.update(meta)


# ---------------------------------------------------------------------------
# Run + output
# ---------------------------------------------------------------------------
def apply_multiplicity(TESTS):
    if not TESTS:
        return
    pv = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], float)
    ok = np.isfinite(pv)
    qb = np.full(len(TESTS), np.nan); qh = np.full(len(TESTS), np.nan)
    if ok.any():
        qb[ok] = m726.bh_adjust(pv[ok]); qh[ok] = m726.holm_adjust(pv[ok])
    for i, t in enumerate(TESTS):
        t["q_bh"] = float(qb[i]) if np.isfinite(qb[i]) else None
        t["q_holm"] = float(qh[i]) if np.isfinite(qh[i]) else None
        t["sig_bh"] = bool(np.isfinite(qb[i]) and qb[i] <= 0.05)
        t["sig_holm"] = bool(np.isfinite(qh[i]) and qh[i] <= 0.05)


def compute_gates(TESTS, NBA_FOLDS, NBA_F3, NBA_H2, NFL_RES, CFB_RES, coverage, duck_micro=None):
    gates = {}
    # NBA H1 predictive consistency: model beats B1 and PARENT_CPS_MIX in both F1 and F2 (d<0, CI upper<0)
    def find_test(family, label_sub, model, base, scope="all"):
        for t in TESTS:
            if (t.get("family") == family and t.get("model") == model and t.get("base") == base
                    and t.get("scope") == scope and label_sub in str(t.get("label", ""))):
                return t
        return None
    def beats(t, metric="brier"):
        if t is None:
            return False
        ci = t.get(f"ci_{metric}_gid")
        if ci is None:
            return False
        d = t.get(f"d_{metric}")
        qbh = t.get("q_bh"); qh = t.get("q_holm")
        sig = (qbh is not None and qbh <= 0.05) and (qh is not None and qh <= 0.05)
        return d is not None and d < 0 and ci[1] < 0 and sig

    def better(t):
        return beats(t, "brier") or beats(t, "ll")

    def get_t(fam, model, base, scope="all"):
        for t in TESTS:
            if t.get("family") == fam and t.get("model") == model and t.get("base") == base and t.get("scope") == scope:
                return t
        return None

    def get_roi(fam, model, scope="all"):
        for t in TESTS:
            if t.get("family") == fam and t.get("model") == model and t.get("scope", "all") == scope and "roi" in t:
                return t
        return None

    def pass_pred(model, bases=("B1_MARKET_GAUSS", "PARENT_CPS_MIX")):
        ok = True
        detail = {}
        for fam in ("NBA_H1_F1", "NBA_H1_F2"):
            for base in bases:
                t = get_t(fam, model, base, "all")
                ok = ok and better(t)
                detail[f"{fam}|{base}"] = bool(better(t))
        return ok, detail

    def pass_f3_roi(model):
        for scope in ("all", "main"):
            t = get_roi("NBA_H1_F3_ROI", model, scope)
            if t is None:
                continue
            ci = t.get("ci_roi_gid")
            if (t.get("roi") is not None and t["roi"] > 0 and ci is not None and ci[0] > 0
                    and t.get("p_value") is not None and t["p_value"] < 0.05
                    and t.get("n", 0) >= 50 and (t.get("sig_bh") or t.get("sig_holm"))):
                return True, t
        return False, None

    nba_models = ["M_COND_FULL", "M_KEY_COND", "KEY_CPS", "M_KEY_CPS", "M_PACE", "M_FOUL"]
    nba_edge_models = []
    nba_depfix_models = []
    nba_detail = {}
    for model in nba_models:
        ok_pred, detail = pass_pred(model)
        ok_roi, rt = pass_f3_roi(model)
        nba_detail[model] = {"pred_both_folds": bool(ok_pred), "detail": detail, "f3_roi_pass": bool(ok_roi)}
        if ok_pred:
            nba_depfix_models.append(model)
        if ok_pred and ok_roi:
            nba_edge_models.append(model)
    # F3 score vs market for extra gate evidence
    for model in nba_models:
        t = get_t("NBA_H1_F3", model, "KALSHI_MID", "all")
        nba_detail[model]["f3_score_vs_mid_sig"] = bool(better(t))

    # feature-discovery candidates
    cand_summary = {}
    for cname in CANDIDATES:
        model = f"CAND_{cname}"
        ok_full = True; ok_b1 = True; detail = {}
        for fam in ("NBA_H1_F1", "NBA_H1_F2"):
            t_full = get_t(fam, model, "M_COND_FULL", "all")
            t_b1 = get_t(fam, model, "B1_MARKET_GAUSS", "all")
            ok_full = ok_full and better(t_full)
            ok_b1 = ok_b1 and better(t_b1)
            detail[fam] = {"vs_full_better": bool(better(t_full)), "vs_b1_better": bool(better(t_b1))}
        cand_summary[cname] = {"incremental_vs_full_both_folds": bool(ok_full),
                               "vs_b1_both_folds": bool(ok_b1), "detail": detail,
                               "definition": CANDIDATES[cname]}
    validated_cands = [c for c, v in cand_summary.items() if v["incremental_vs_full_both_folds"]]
    duck_detail = {}
    if duck_micro and "candidates" in duck_micro:
        for cname, v in duck_micro["candidates"].items():
            t_mid = get_t("NBA_H1_F3_DUCKDB", cname, "KALSHI_MID", "all")
            t_recal = get_t("NBA_H1_F3_DUCKDB", cname, "DUCK_MKT_RECAL", "all")
            ok = better(t_mid) and better(t_recal)
            duck_detail[cname] = {"n": v.get("n"), "n_dates": v.get("n_dates"), "n_gid": v.get("n_gid"),
                                  "brier": v.get("brier"), "logloss": v.get("logloss"),
                                  "recal_brier": v.get("recal_brier"),
                                  "vs_mid_better_sig": bool(better(t_mid)),
                                  "vs_recal_better_sig": bool(better(t_recal)),
                                  "definition": (duck_micro.get("definitions", {}) or {}).get(cname, "")}
            if ok:
                validated_cands.append(cname)

    # NFL H1 key-number gate
    nfl_detail = {}
    nfl_depfix = []
    for model in ("KEY_GAUSS",):
        ok = True; detail = {}
        for fam in ("NFL_H1_F1", "NFL_H1_F2"):
            t = get_t(fam, model, "B1_MARKET_GAUSS", "all")
            ok = ok and better(t); detail[fam] = bool(better(t))
        rt = get_roi("NFL_H1_F3_ROI", model, "all")
        roi_ok = bool(rt and rt.get("roi") is not None and rt["roi"] > 0 and rt.get("ci_roi_gid") and rt["ci_roi_gid"][0] > 0
                      and rt.get("p_value") is not None and rt["p_value"] < 0.05 and rt.get("n", 0) >= 50
                      and (rt.get("sig_bh") or rt.get("sig_holm")))
        nfl_detail[model] = {"pred_both_folds_vs_b1": bool(ok), "detail": detail, "f3_roi_pass": roi_ok}
        if ok:
            nfl_depfix.append(model)
        if ok and roi_ok:
            nfl_edge_models_append = model
    # NFL H1 edge requires ROI pass too
    nfl_edge = [m for m, v in nfl_detail.items() if v["pred_both_folds_vs_b1"] and v["f3_roi_pass"]]

    # NFL eliminated-team H2 details
    nfl_elim_detail = {}
    for fam in ("NFL_H1_F1", "NFL_H1_F2"):
        t = get_t(fam, "ELIM_DISP_GAUSS", "B1_MARKET_GAUSS", "all")
        nfl_elim_detail[fam] = bool(better(t))
    nfl_elim_ok = all(nfl_elim_detail.values())
    # CFB extension details
    cfb_n = int(CFB_RES.get("n_games", 0)) if isinstance(CFB_RES, dict) else 0
    cfb_elim = int(CFB_RES.get("n_elim_test_games", 0)) if isinstance(CFB_RES, dict) else 0
    cfb_partial = cfb_elim == 0 and (CFB_RES.get("elim_fit") is None if isinstance(CFB_RES, dict) else True)

    gates = {
        "NBA_H1": {
            "EDGE": bool(nba_edge_models), "DEPLOYABLE_FIX": bool(nba_depfix_models),
            "edge_models": nba_edge_models, "depfix_models": nba_depfix_models,
            "detail": nba_detail,
            "verdict": "EDGE" if nba_edge_models else ("DEPLOYABLE FIX" if nba_depfix_models else "NO EDGE"),
        },
        "NBA_H2": {
            "EDGE": False, "DEPLOYABLE_FIX": False,
            "verdict": "INCONCLUSIVE (F1/F2 1H outcomes absent; F3 descriptive only)",
        },
        "NFL_CFB_KEY": {
            "EDGE": bool(nfl_edge), "DEPLOYABLE_FIX": bool(nfl_depfix),
            "edge_models": nfl_edge, "depfix_models": nfl_depfix, "detail": nfl_detail,
            "elim_detail": nfl_elim_detail,
            "elim_verdict": "NO EDGE" if not nfl_elim_ok else "PASS",
            "cfb_extension_note": "CFB 2026 single-season exploratory OOS; no CFB F3 quotes",
            "verdict": "EDGE" if nfl_edge else ("DEPLOYABLE FIX" if nfl_depfix else "NO EDGE"),
        },
        "FEATURE_DISCOVERY": {
            "validated_candidates": validated_cands,
            "any_validated": bool(validated_cands),
            "detail": cand_summary,
            "duckdb_detail": duck_detail,
            "verdict": "CANDIDATE(S) VALIDATED" if validated_cands else "NO CANDIDATE VALIDATED",
        },
    }
    gates["any_edge"] = bool(gates["NBA_H1"]["EDGE"] or gates["NFL_CFB_KEY"]["EDGE"])
    gates["any_depfix"] = bool(gates["NBA_H1"]["DEPLOYABLE_FIX"] or gates["NFL_CFB_KEY"]["DEPLOYABLE_FIX"])
    if gates["any_edge"]:
        gates["overall_verdict"] = "EDGE"
    elif gates["any_depfix"]:
        gates["overall_verdict"] = "DEPLOYABLE FIX"
    else:
        gates["overall_verdict"] = "NO EDGE"
    gates["nba_h2_verdict"] = gates["NBA_H2"]["verdict"]
    gates["cfb_extension_verdict"] = (
        "INCONCLUSIVE (2026 local feed starts Oct27; 0 eliminated test games; no CFB quotes)"
        if cfb_partial else ("NO EDGE" if not nfl_edge else "see NFL"))
    gates["cfb_n"] = cfb_n
    return gates


def build_f3_games_nba():
    nba_box = m726.parse_nba_box()
    nba_grade = m726.parse_nba_grading()
    box_g = set(nba_box["gid"].astype(str))
    nba_f3 = pd.concat([nba_box, nba_grade[~nba_grade["gid"].astype(str).isin(box_g)]], ignore_index=True)
    r = nba_f3.copy()
    r["gid"] = r["gid"].astype(str)
    h = r[r["home"] == True].drop_duplicates("gid").rename(columns={
        "team": "home_team", "pts_for": "home_score", "team_display": "home_display",
        "team_location": "home_location", "team_name": "home_name", "team_short": "home_short"})
    a = r[r["home"] == False].drop_duplicates("gid").rename(columns={
        "team": "away_team", "pts_for": "away_score", "team_display": "away_display",
        "team_location": "away_location", "team_name": "away_name", "team_short": "away_short"})
    m = h[["gid", "date_et", "home_team", "home_score", "home_display", "home_location", "home_name", "home_short"]].merge(
        a[["gid", "away_team", "away_score", "away_display", "away_location", "away_name", "away_short"]], on="gid")
    m["sport"] = "NBA"
    m["season_label"] = "2026-27"
    m["home_score"] = pd.to_numeric(m["home_score"], errors="coerce")
    m["away_score"] = pd.to_numeric(m["away_score"], errors="coerce")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    m["total_points"] = m["home_score"] + m["away_score"]
    m["home_margin"] = m["home_score"] - m["away_score"]
    for c in ["home_display", "away_display", "home_location", "away_location", "home_name", "away_name", "home_short", "away_short"]:
        m[c] = m[c].fillna("").astype(str)
    m["date_et"] = m["date_et"].astype(str)
    return m, nba_box, nba_grade


def audit_guardrails(quotes, qaudit, q_nba_f3, f3_games_nba, nfl_f3_meta, nba_h2):
    # results.jsonl family counts
    res_counts = {}
    try:
        for line in open(m726.RESULTS_JSONL):
            r = json.loads(line)
            fam = str(r.get("ticker", "")).split("-")[0]
            res_counts[fam] = res_counts.get(fam, 0) + 1
    except Exception as e:
        res_counts = {"error": str(e)}
    # odds_hist audit via read-only URI
    db_audit = {}
    try:
        con = duckdb.connect()
        # DuckDB sqlite extension may not exist; use sqlite3 read-only URI if available
        import sqlite3
        uri = f"file:{ROOT / 'data/odds_hist.db'}?mode=ro"
        sc = sqlite3.connect(uri, uri=True)
        tables = [r[0] for r in sc.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        counts = {}
        for tbl in tables:
            try:
                counts[tbl] = int(sc.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            except Exception:
                pass
        db_audit = {"tables": tables, "counts": counts,
                    "note": "odds_hist.db has player prop lines/events only (no NFL/NBA game spread/total); read-only URI mode=ro"}
        sc.close()
    except Exception as e:
        db_audit = {"error": str(e)}
    # real-vig audit
    realvig = {
        "historical_realvig_available": False,
        "historical_source": "ESPN CSV single-book DraftKings closing home_spread/total (labeled proxy, NOT real-vig consensus)",
        "odds_hist_db": db_audit,
        "f3_source": "Kalshi quote_time_log real asks/mids; settlement from box/grading scores (NBA), period snapshots (H2), nfl_games scores (NFL)",
        "results_jsonl_families": res_counts,
        "results_has_KXNBASPREAD": bool(res_counts.get("KXNBASPREAD", 0)),
        "results_has_KXNFLSPREAD": bool(res_counts.get("KXNFLSPREAD", 0)),
    }
    # maker audit
    maker = {"maker_claim": False, "reason": "shadow_sim dates <15 for maker fill verification; no maker ROI claim made"}
    try:
        sh = pd.read_parquet(HERE / "fbq404_work/shadow_sim.parquet")
        maker["shadow_sim_rows"] = int(len(sh))
        if "date" in sh.columns:
            maker["shadow_sim_dates"] = int(sh["date"].astype(str).str[:10].nunique())
        elif "ds" in sh.columns:
            maker["shadow_sim_dates"] = int(sh["ds"].astype(str).str[:10].nunique())
        elif "created_at" in sh.columns:
            maker["shadow_sim_dates"] = int(pd.to_datetime(sh["created_at"], errors="coerce").dt.date.nunique())
    except Exception as e:
        maker["shadow_sim_error"] = str(e)
    cov = {
        "quote_panel": qaudit,
        "quote_dates_all": int(quotes["ds"].nunique()) if len(quotes) else 0,
        "quote_date_min": str(quotes["ds"].min()) if len(quotes) else None,
        "quote_date_max": str(quotes["ds"].max()) if len(quotes) else None,
        "nba_f3_quote_rows": int(len(q_nba_f3)),
        "nba_f3_gids": int(q_nba_f3["gid"].nunique()) if len(q_nba_f3) else 0,
        "nba_f3_dates": int(q_nba_f3["ds"].nunique()) if len(q_nba_f3) else 0,
        "nba_f3_date_min": str(q_nba_f3["ds"].min()) if len(q_nba_f3) else None,
        "nba_f3_date_max": str(q_nba_f3["ds"].max()) if len(q_nba_f3) else None,
        "nba_f3_games_parsed": int(len(f3_games_nba)),
        "nba_h2_1h_f3_legs": int(nba_h2.get("f3", {}).get("n_legs", 0)) if isinstance(nba_h2, dict) else 0,
        "nba_h2_1h_f3_dates": int(nba_h2.get("f3", {}).get("n_dates", 0)) if isinstance(nba_h2, dict) else 0,
        "nfl_f3": nfl_f3_meta,
        "nov_28_29_excluded": sorted(NOV_EXCL),
        "results_jsonl_family_counts": res_counts,
    }
    return {"coverage": cov, "realvig_audit": realvig, "maker_audit": maker}


def fmt(x, d=4):
    if x is None:
        return "NA"
    if isinstance(x, (np.floating, float)):
        return f"{float(x):.{d}f}"
    return str(x)


def write_report(result, TESTS, OUT_MD):
    g = result["gates"]
    lines = []
    lines.append("# FBQ-769: Skellam margin models across key numbers and game scripts\n")
    lines.append("**Research only. No live wiring, no bets/APIs, no secrets, no git commit/push.**\n")
    lines.append(f"**Final verdict: {g['overall_verdict']}** | NBA H1: {g['NBA_H1']['verdict']} | "
                 f"NBA H2: {g['NBA_H2']['verdict']} | NFL key-number H1: {g['NFL_CFB_KEY']['verdict']} | "
                 f"NFL eliminated-team H2: {g['NFL_CFB_KEY'].get('elim_verdict')} | "
                 f"CFB extension: {g['cfb_extension_verdict']} | Feature discovery: {g['FEATURE_DISCOVERY']['verdict']}\n")
    lines.append("## 1. Hypotheses and study design\n")
    lines.append("- **NBA H1**: condition shared scoring intensity on prior pace + expected endgame fouling in a market-anchored compound-Poisson/Skellam margin model; test key-number tilts at close margins (1-3) and feature-discovery candidates from local PBP/box data.\n")
    lines.append("- **NBA H2**: bivariate/Skellam half-split model tests favorite slow starts in 1H; fitted on 2025-26 1H team scores and evaluated OOS on Dec-2026 Kalshi 1H spread quotes. 2023-24/2024-25 1H scores are absent locally -> F1/F2 INCONCLUSIVE.\n")
    lines.append("- **NFL/CFB H1**: key-number excess mass at 3,7,10,14 (and secondaries) with OOS folds F1 2023->2024, F2 2023+24->2025, F3 fit through 2025 -> 2026; CFB only 2026 local and no quote panel -> labeled exploratory extension.\n")
    lines.append("- **NFL/CFB H2**: late-season eliminated-team games have wider margin dispersion; causal pregame elimination flags; multi-season NFL, CFB 2026 exploratory.\n")
    lines.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen prior fit -> Dec-2026 Kalshi real quotes. Nov 28-29 excluded everywhere.\n")
    lines.append("- Gate: EDGE needs OOS Brier or log-loss improvement over parent and market baselines in BOTH F1 and F2, plus fee-adjusted F3 ROI>0 with gid/date-clustered 95% CIs>0, BH/Holm q<=0.05, >=50 bets. DEPLOYABLE FIX = significant predictive/risk improvement without profitable ROI claim.\n")
    lines.append("\n## 2. Data, coverage, and CoS-064 audits\n")
    cov = result.get("coverage", {})
    da = result.get("data_audit", {})
    lines.append(f"- NBA historical games: {da.get('nba_hist_games')} scored games by season {da.get('nba_hist_seasons')} (one 2024-25 game lacks closing spread/total and is dropped); 2026-27 team log built from box_all (453 games Oct20-Dec23) + PBP/team_games + linescores; total team-log rows={da.get('team_log_rows', 'NA')}.\n")
    lines.append(f"- F3 quote_time_log: 535 files, raw=29100, filtered=27639; NBA spread settled rows={cov.get('nba_f3_quote_rows')} across {cov.get('nba_f3_dates')} ET dates ({cov.get('nba_f3_date_min')}..{cov.get('nba_f3_date_max')}), {cov.get('nba_f3_gids')} games.\n")
    lines.append(f"- F3 1H period panel: {cov.get('nba_h2_1h_f3_legs')} 1H spread legs / {cov.get('nba_h2_1h_f3_dates')} ET dates / {result.get('nba_h2', {}).get('f3', {}).get('n_games')} games (linescore mismatch={result.get('nba_h2', {}).get('f3', {}).get('linescore_mismatch')}).\n")
    lines.append(f"- NFL F3: raw={cov.get('nfl_f3', {}).get('raw_rows')} settled/mapped={cov.get('nfl_f3', {}).get('settled_rows')} dates={cov.get('nfl_f3', {}).get('n_dates')} games={cov.get('nfl_f3', {}).get('n_games')} (limited coverage; secondary). CFB local feed covers only Oct27-Dec24 2026 ({result.get('cfb', {}).get('n_games')} games; no CFB quotes; 0 eliminated test games).\n")
    lines.append(f"- Guardrail 1 (real-vig/synthetic): {result['realvig_audit']['historical_realvig_available']=}; historical B1 uses single-book DraftKings closing spread as labeled proxy; odds_hist.db tables={result['realvig_audit']['odds_hist_db'].get('counts')}; no synthetic translated zero-vig rows used. F3 ROI uses real Kalshi asks, exact ceil fee, spread<=0.05.\n")
    lines.append(f"- Guardrail 2 (ET dates/full F3 coverage): all slate dates derived via America/New_York; Nov 28-29 excluded; quote panel covers 18+ ET dates and results.jsonl families={list(result['realvig_audit']['results_jsonl_families'].keys())[:8]}.\n")
    lines.append(f"- Guardrail 3 (maker): maker_claim={result['maker_audit'].get('maker_claim')}; {result['maker_audit'].get('reason')}; shadow_sim rows={result['maker_audit'].get('shadow_sim_rows')}.\n")

    lines.append("\n## 3. NBA H1: conditional Skellam, key numbers, and feature sweep\n")
    for fr in result.get("nba_folds", []):
        lines.append(f"### {fr['fold']} ({fr['train_seasons']} -> {fr['test_season']}) — train={fr['n_train_games']}, test={fr['n_test_games']}, alt rows={fr['n_alt_rows']}\n")
        lines.append("| model | all Brier | all LogLoss |\n|---|---:|---:|\n")
        for m, vals in fr.get("models_summary", {}).items():
            lines.append(f"| {m} | {fmt(vals.get('brier'))} | {fmt(vals.get('logloss'))} |\n")
        ki = fr.get("key_intensity", {})
        lines.append("\nKey-number intensity P(|margin|=k) test-season empirical vs parent CPS expected:\n\n")
        lines.append("| k | empirical | CPS expected | ratio |\n|---:|---:|---:|---:|\n")
        for k, v in ki.items():
            lines.append(f"| {k} | {fmt(v.get('emp'))} | {fmt(v.get('cps_exp'))} | {fmt(v.get('ratio'))} |\n")
    lines.append("\n### NBA H1 fold OOS score tests (all scope; negative d = model better)\n")
    lines.append("| family | model | baseline | d_Brier | CI_gid | d_LL | CI_gid(LL) | p | q_BH | q_Holm |\n|---|---|---|---:|---|---:|---|---:|---:|---:|\n")
    for t in TESTS:
        if t.get("family") in ("NBA_H1_F1", "NBA_H1_F2") and t.get("scope", "all") == "all":
            lines.append(f"| {t['family']} | {t['model']} | {t['base']} | {fmt(t.get('d_brier'),5)} | {t.get('ci_brier_gid')} | {fmt(t.get('d_ll'),5)} | {t.get('ci_ll_gid')} | {fmt(t.get('p_value'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} |\n")
    lines.append("\n### NBA F3 full-game spread scores vs Kalshi mid/parent (settled quotes)\n")
    f3 = result.get("nba_f3", {})
    lines.append(f"F3 rows={f3.get('n_rows')} games={f3.get('n_gid')} dates={f3.get('n_dates')} ({f3.get('date_min')}..{f3.get('date_max')}).\n\n")
    lines.append("| model | all Brier | all LL | main Brier | close Brier |\n|---|---:|---:|---:|---:|\n")
    for m, vals in f3.get("models_summary", {}).items():
        lines.append(f"| {m} | {fmt(vals.get('all', {}).get('brier'))} | {fmt(vals.get('all', {}).get('logloss'))} | {fmt(vals.get('main', {}).get('brier'))} | {fmt(vals.get('close', {}).get('brier'))} |\n")
    lines.append("\nF3 score tests vs Kalshi mid/parent (all/main/close):\n\n")
    lines.append("| model | baseline | scope | n | d_Brier | CI_gid | d_LL | p | q_BH | q_Holm |\n|---|---|---|---:|---:|---|---:|---:|---:|---:|\n")
    for t in TESTS:
        if t.get("family") == "NBA_H1_F3" and t.get("scope") in ("all", "main", "close"):
            lines.append(f"| {t['model']} | {t['base']} | {t['scope']} | {t['n']} | {fmt(t.get('d_brier'),5)} | {t.get('ci_brier_gid')} | {fmt(t.get('d_ll'),5)} | {fmt(t.get('p_value'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} |\n")
    lines.append("\nF3 real-ask ROI (edge>0.01, exact ceil fee, spread<=0.05):\n\n")
    lines.append("| model | scope | n | ROI | CI_gid | p | $100-per-trade profit |\n|---|---|---:|---:|---|---:|---:|\n")
    for t in TESTS:
        if t.get("family") == "NBA_H1_F3_ROI":
            lines.append(f"| {t['model']} | {t.get('scope','all')} | {t['n']} | {fmt(t.get('roi'))} | {t.get('ci_roi_gid')} | {fmt(t.get('p_value'))} | {fmt(t.get('total_profit_usd'),2)} |\n")
    lines.append("\nKey-number tilt thetas fitted on full train (2023-24..2025-26):\n\n")
    fit = f3.get("fit", {})
    lines.append(f"{fit.get('key_theta')}\n")

    lines.append("\n## 4. NBA H2: 1H half-split / bivariate Skellam\n")
    h2 = result.get("nba_h2", {})
    hfit = h2.get("fit", {})
    lines.append(f"Fit data: {h2.get('fit_data', {})}.\n\n")
    lines.append(f"Fitted coefficients: bias_naive={fmt(hfit.get('bias_naive'))} (mean H1 margin residual vs 0.5*full anchor), sigma_naive={fmt(hfit.get('sigma_naive'))}, "
                 f"phi_total_half={fmt(hfit.get('phi_t'))}, coef(intercept,|half_anchor|,fav_sign)={hfit.get('coef')}, "
                 f"sigma_het g0={fmt(hfit.get('g0'))}, g1={fmt(hfit.get('g1'))}, a_fit={fmt(hfit.get('a_fit'))}. "
                 f"The fitted H2 models are worse than Kalshi mid in F3 Brier (see table/tests); F1/F2 1H outcomes absent.\n\n")
    lines.append(f"F3 1H spread quotes: n={h2.get('f3', {}).get('n_legs')} games={h2.get('f3', {}).get('n_games')} dates={h2.get('f3', {}).get('n_dates')} mismatch={h2.get('f3', {}).get('linescore_mismatch')}.\n\n")
    lines.append("| model | Brier | LogLoss | n trades | ROI(all) | ROI CI_gid | ROI p | $100-stake total profit |\n|---|---:|---:|---:|---:|---|---:|---:|\n")
    h2roi = h2.get("f3", {}).get("roi", {})
    for m, vals in h2.get("f3", {}).get("models", {}).items():
        r = h2roi.get(f"{m}|all", h2roi.get(m, {}))
        ntr = r.get("n_trades") or 0
        tot = (100.0 * ntr * r.get("roi")) if (ntr and r.get("roi") is not None) else None
        lines.append(f"| {m} | {fmt(vals.get('brier'))} | {fmt(vals.get('logloss'))} | {ntr} | {fmt(r.get('roi'))} | {r.get('ci_roi_gid')} | {fmt(r.get('p_value'))} | {fmt(tot,2)} |\n")
    lines.append("\nH2 score tests:\n\n| model | baseline | n | d_Brier | CI_gid | p | q_BH | q_Holm |\n|---|---|---:|---:|---|---:|---:|---:|\n")
    for t in TESTS:
        if t.get("family") == "NBA_H2_F3" and t.get("model") != t.get("base"):
            lines.append(f"| {t['model']} | {t['base']} | {t['n']} | {fmt(t.get('d_brier'),5)} | {t.get('ci_brier_gid')} | {fmt(t.get('p_value'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} |\n")

    lines.append("\n## 5. NFL/CFB key numbers and eliminated-team H2\n")
    for fr in result.get("nfl_folds", []):
        lines.append(f"### NFL {fr['fold']} (train {fr['train_seasons']} -> test {fr['test_season']}) train={fr['n_train_games']} test={fr['n_test_games']}\n")
        lines.append("| model | all Brier | all LL | key Brier |\n|---|---:|---:|---:|\n")
        for m, vals in fr.get("models", {}).items():
            lines.append(f"| {m} | {fmt(vals.get('all', {}).get('brier'))} | {fmt(vals.get('all', {}).get('logloss'))} | {fmt(vals.get('key', {}).get('brier'))} |\n")
        lines.append(f"\nElim fit: {fr.get('elim_fit')}\n")
        lines.append("\nKey-intensity (empirical vs Gaussian expected): ")
        lines.append(", ".join([f"k={k}:r={fmt(v.get('ratio'),3)}" for k, v in fr.get("key_intensity", {}).items()]) + "\n")
        lines.append("\nNFL fold tests (all scope):\n\n| family | model | baseline | d_Brier | CI_gid | p | q_BH | q_Holm |\n|---|---|---|---:|---|---:|---:|---:|\n")
        for t in TESTS:
            if t.get("family", "").startswith("NFL_") and t.get("fold") == fr["fold"] and t.get("scope", "all") == "all":
                lines.append(f"| {t['family']} | {t['model']} | {t['base']} | {fmt(t.get('d_brier'),5)} | {t.get('ci_brier_gid')} | {fmt(t.get('p_value'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} |\n")
    cfb = result.get("cfb", {})
    lines.append(f"\n### CFB 2026 extension (n={cfb.get('n_games')}, train={cfb.get('n_train')}, test={cfb.get('n_test')}, elim test games={cfb.get('n_elim_test_games')})\n")
    lines.append("- Local CFB feed starts 2026-10-27, so prior-season win/loss counts are incomplete; no team reaches the bowl-elimination threshold in the local subset (0 eliminated test games) and no CFB quote panel exists. CFB H2 is INCONCLUSIVE; key-number results are descriptive exploratory only.\n")
    lines.append(f"- Key intensity: {cfb.get('key_intensity')}\n")
    lines.append(f"- Models: { {k: {kk: fmt(vv) for kk, vv in v.items()} for k, v in cfb.get('models', {}).items()} }\n")
    lines.append(f"- Elim fit: {cfb.get('elim_fit')}\n")
    lines.append("\nCFB 2026 exploratory tests:\n\n| family | model | baseline | d_Brier | CI_gid | p | q_BH | q_Holm |\n|---|---|---|---:|---|---:|---:|---:|\n")
    for t in TESTS:
        if t.get("family", "").startswith("CFB_"):
            lines.append(f"| {t['family']} | {t['model']} | {t['base']} | {fmt(t.get('d_brier'),5)} | {t.get('ci_brier_gid')} | {fmt(t.get('p_value'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} |\n")
    nflf3 = result.get("nfl_f3", {})
    lines.append(f"\n### NFL F3 real quotes (limited): raw={nflf3.get('raw_rows')} settled={nflf3.get('settled_rows')} dates={nflf3.get('n_dates')} games={nflf3.get('n_games')}\n")
    lines.append("| model | Brier | LL | n trades | ROI | $100-stake total profit | ROI CI_gid | p |\n|---|---:|---:|---:|---:|---:|---|---:|\n")
    for m, vals in nflf3.get("models", {}).items():
        r = nflf3.get("roi", {}).get(m, {})
        ntr = r.get("n_trades") or 0
        tot = (100.0 * ntr * r.get("roi")) if (ntr and r.get("roi") is not None) else None
        lines.append(f"| {m} | {fmt(vals.get('brier'))} | {fmt(vals.get('logloss'))} | {ntr} | {fmt(r.get('roi'))} | {fmt(tot,2)} | {r.get('ci_roi_gid')} | {fmt(r.get('p_value'))} |\n")

    lines.append("\n## 6. Feature-discovery sweep (local PBP/box + DuckDB quote-panel audit)\n")
    lines.append("Candidate definitions and WF OOS incremental tests vs M_COND_FULL / B1_MARKET_GAUSS:\n\n")
    lines.append("| candidate | definition | incremental both folds vs FULL | vs B1 both folds | F1 detail | F2 detail |\n|---|---|---|---|---|---|\n")
    for c, v in g["FEATURE_DISCOVERY"]["detail"].items():
        lines.append(f"| {c} | {v['definition']} | {v['incremental_vs_full_both_folds']} | {v['vs_b1_both_folds']} | {v['detail'].get('NBA_H1_F1')} | {v['detail'].get('NBA_H1_F2')} |\n")
    lines.append("\nDuckDB quote_time_log microstructure candidates (walk-forward F3 OOS; expanding prior dates; logistic recalibration baseline):\n\n")
    lines.append("| candidate | definition | n rows | dates | Brier | recal Brier | vs MID better/sig | vs RECAL better/sig |\n|---|---|---:|---:|---:|---:|---|---|\n")
    for c, v in g["FEATURE_DISCOVERY"].get("duckdb_detail", {}).items():
        lines.append(f"| {c} | {v.get('definition')} | {v.get('n')} | {v.get('n_dates')} | {fmt(v.get('brier'))} | {fmt(v.get('recal_brier'))} | {v.get('vs_mid_better_sig')} | {v.get('vs_recal_better_sig')} |\n")
    lines.append(f"\nValidated candidates: {g['FEATURE_DISCOVERY']['validated_candidates']}. DuckDB quote_time_log was used for F3 real quote coverage, microstructure candidates, and 1H period panel loading.\n")

    lines.append("\n## 7. Gate decision and verdict\n")
    lines.append(f"- NBA H1: **{g['NBA_H1']['verdict']}** (edge_models={g['NBA_H1']['edge_models']}, depfix_models={g['NBA_H1']['depfix_models']}).\n")
    lines.append(f"- NBA H2: **{g['NBA_H2']['verdict']}**.\n")
    lines.append(f"- NFL key-number H1: **{g['NFL_CFB_KEY']['verdict']}** (depfix_models={g['NFL_CFB_KEY']['depfix_models']}); NFL eliminated-team H2: **{g['NFL_CFB_KEY'].get('elim_verdict')}**; CFB extension: **{g['cfb_extension_verdict']}**.\n")
    lines.append(f"- Feature discovery: **{g['FEATURE_DISCOVERY']['verdict']}**.\n")
    lines.append(f"- **OVERALL: {g['overall_verdict']}**.\n")
    lines.append("\n## 8. Limitations and next steps\n")
    lines.append("- Historical real-vig consensus closing game spreads/totals are absent locally (odds_hist.db only player props); historical B1 is a single-book DraftKings closing-line proxy and cannot support real-vig ROI claims.\n")
    lines.append("- 1H team scores exist only for 2025-26 (summary_slim) and 2026-27 (v2 summary/updates); F1/F2 H2 is INCONCLUSIVE. 2026-27 box_all has 60 games Nov18-25 absent from v2 summary/updates (official scores/linescores missing; box sums used for rolling history only).\n")
    lines.append("- CFB local feed covers only 2026-10-27..2026-12-24 (256 scored games after filters), so win/loss counts are partial and 0 test games meet the bowl-elimination threshold; CFB H2 is INCONCLUSIVE and CFB key-number results are descriptive. NFL F3 quotes cover only 9 settled dates/34 games; secondary evidence.\n")
    lines.append("- No maker ROI claim: shadow_sim dates<15; maker_execution simulation would be required before any maker claim.\n")
    lines.append("- Next: acquire multi-season historical 1H/period outcomes and historical real-vig game lines to test H2 in F1/F2 and verify any NBA/NFL key-number edge against consensus real-vig prices.\n")
    OUT_MD.write_text("".join(lines), encoding="utf-8")


def append_master(result):
    g = result["gates"]
    lines = []
    lines.append(f"- FBQ-769 Skellam key-number/game-script study: overall {g['overall_verdict']} "
                 f"(NBA H1 {g['NBA_H1']['verdict']}; NBA H2 {g['NBA_H2']['verdict']}; "
                 f"NFL key H1 {g['NFL_CFB_KEY']['verdict']}; NFL elim H2 {g['NFL_CFB_KEY'].get('elim_verdict')}; "
                 f"CFB extension {g['cfb_extension_verdict']}; feature sweep {g['FEATURE_DISCOVERY']['verdict']}).\n")
    lines.append(f"- NBA F3 full-game spread: {result.get('nba_f3', {}).get('n_rows')} settled quotes / "
                 f"{result.get('nba_f3', {}).get('n_dates')} ET dates; N real-ask ROI tests="
                 f"{sum(1 for t in result.get('tests', []) if t.get('family') == 'NBA_H1_F3_ROI')}; "
                 f"best validated candidate(s)={g['FEATURE_DISCOVERY']['validated_candidates']}.\n")
    lines.append(f"- NBA H2 F3 1H spread: n={result.get('nba_h2', {}).get('f3', {}).get('n_legs')} legs / "
                 f"{result.get('nba_h2', {}).get('f3', {}).get('n_dates')} dates; naive H1 residual mean="
                 f"{fmt(result.get('nba_h2', {}).get('fit', {}).get('bias_naive'))}; fitted H1 models worse than mid; F1/F2 1H outcomes absent -> INCONCLUSIVE.\n")
    lines.append(f"- NFL F3 limited ({result.get('nfl_f3', {}).get('settled_rows')} rows/{result.get('nfl_f3', {}).get('n_dates')} dates); "
                 f"CFB 2026 partial feed n={result.get('cfb', {}).get('n_games')}; no maker claim (shadow_sim<15 dates).\n")
    lines.append(f"- Artifacts: research/freebuff_runs/{STEM}.py/.json/.md/_preds.csv; no git commit/push; read-only DBs; Nov28-29 excluded; ET dates.\n")
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write("".join(lines))


def main():
    TESTS = []
    CSV_ROWS = []
    log("starting FBQ-769")
    # NBA data
    hist_games = load_nba_hist_games()
    games_2026 = m494.parse_2026_27_games()
    team_log = build_nba_team_log(games_2026)
    hist_games = merge_nba_game_features(hist_games, team_log)
    nba_folds = []
    nba_fold_audit = []
    for fold, trs, tes in [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        res = run_nba_fold(hist_games, team_log, trs, tes, fold, TESTS, nba_fold_audit, CSV_ROWS)
        if res is not None:
            nba_folds.append(res)
    # NBA F3 full-game spread
    log("loading NBA F3 quotes + box/grading games ...")
    quotes, qaudit = m726.load_quotes()
    f3_games_nba, nba_box, nba_grade = build_f3_games_nba()
    q_nba_all = quotes[quotes["sport"] == "NBA"].copy()
    try:
        q_nba, emap = m726.prepare_f3_quotes(q_nba_all, f3_games_nba)
    except Exception as e:
        log(f"prepare_f3_quotes NBA failed: {e}")
        q_nba, emap = None, None
    if q_nba is None or len(q_nba) == 0:
        q_nba_f3 = pd.DataFrame()
        nba_f3_res = {"n_rows": 0, "n_gid": 0, "n_dates": 0, "models": {}, "roi": {}}
        f3_audit = {"error": "NBA F3 quote mapping empty"}
    else:
        q_nba = q_nba[q_nba["market"] == "spread"].copy()
        q_nba["gid"] = q_nba["gid"].astype(str)
        q_nba["ds"] = q_nba["ds"].astype(str)
        q_nba = q_nba[q_nba["gid"].notna() & q_nba["y"].notna() & ~q_nba["push"].fillna(False)].copy()
        q_nba = q_nba[q_nba["ds"].astype(str).str.startswith("2026-12") & ~q_nba["ds"].isin(NOV_EXCL)].copy()
        q_nba = q_nba[q_nba["ds"] < "2026-12-26"].copy()
        q_nba_f3 = q_nba
        f3_audit = {}
        nba_f3_res = fit_nba_final_and_f3(hist_games, team_log, q_nba, f3_games_nba, TESTS, f3_audit, CSV_ROWS)
    # NBA H2
    h2_audit = {}
    nba_h2_res = eval_nba_h2(hist_games, TESTS, h2_audit, CSV_ROWS) if len(hist_games) else {"f3": {}}
    # DuckDB quote_time_log microstructure candidate (F3 walk-forward)
    duck_audit = {}
    try:
        if len(q_nba_f3):
            eval_duckdb_micro_candidate(q_nba_f3, TESTS, duck_audit)
    except Exception as e:
        log(f"DuckDB microstructure candidate failed: {e}")
        duck_audit = {"error": str(e)}
    # NFL
    nfl_games = load_nfl_games()
    nfl_folds = run_football_folds(nfl_games, "NFL", TESTS, [], CSV_ROWS, NFL_KEYS)
    nfl_f3_meta = {}
    eval_nfl_f3(nfl_games, TESTS, nfl_f3_meta, CSV_ROWS)
    # CFB
    cfb_games = load_cfb_games()
    cfb_audit = {}
    cfb_res = run_cfb_exploratory(cfb_games, TESTS, cfb_audit, CSV_ROWS)
    # multiplicity + audits + gates
    apply_multiplicity(TESTS)
    audits = audit_guardrails(quotes, qaudit, q_nba_f3 if len(q_nba_f3) else pd.DataFrame(columns=["gid", "ds"]),
                              f3_games_nba, nfl_f3_meta, nba_h2_res)
    gates = compute_gates(TESTS, nba_folds, nba_f3_res, nba_h2_res, nfl_folds, cfb_res, audits["coverage"], duck_micro=duck_audit)
    result = {
        "study": "FBQ-769",
        "title": "Skellam margin models across key numbers and game scripts",
        "runtime_sec": round(time.time() - T0, 1),
        "data_audit": {"team_log_rows": int(len(team_log)),
                       "nba_hist_seasons": {str(k): int(v) for k, v in hist_games.groupby("season_label").size().items()},
                       "nba_hist_games": int(len(hist_games)),
                       "nfl_games": int(len(nfl_games)),
                       "cfb_games": int(len(cfb_games)),
                       "h2_1h_2025_26_games": int(nba_h2_res.get("fit_data", {}).get("n", 0)) if isinstance(nba_h2_res, dict) else 0},
        "coverage": audits["coverage"],
        "realvig_audit": audits["realvig_audit"],
        "maker_audit": audits["maker_audit"],
        "nba_folds": nba_folds,
        "nba_fold_audit": nba_fold_audit,
        "nba_f3": nba_f3_res,
        "nba_h2": nba_h2_res,
        "nfl_folds": nfl_folds,
        "nfl_f3": nfl_f3_meta,
        "cfb": cfb_res,
        "duckdb_micro": duck_audit,
        "feature_discovery": gates["FEATURE_DISCOVERY"],
        "tests": TESTS,
        "gates": gates,
        "verdict": gates["overall_verdict"],
        "limitations": [
            "Historical real-vig game spread consensus absent locally; single-book DraftKings closing spread used as labeled proxy.",
            "Hist 1H outcomes absent 2023-24/2024-25; NBA H2 F1/F2 INCONCLUSIVE.",
            "CFB only 2026 local and no CFB quotes; exploratory extension only.",
            "NFL F3 quote panel limited dates/games; secondary only.",
            "No maker claim (shadow_sim dates<15).",
        ],
        "artifacts": {"script": Path(__file__).name, "json": OUT_JSON.name, "md": OUT_MD.name,
                      "preds_csv": OUT_CSV.name},
    }
    # write outputs (new files only in research/freebuff_runs)
    OUT_JSON.write_text(json.dumps(clean(result), indent=2, allow_nan=False), encoding="utf-8")
    pd.DataFrame(CSV_ROWS).to_csv(OUT_CSV, index=False)
    write_report(result, TESTS, OUT_MD)
    append_master(result)
    log(f"DONE verdict={gates['overall_verdict']} NBA_H1={gates['NBA_H1']['verdict']} "
        f"NBA_H2={gates['NBA_H2']['verdict']} NFL={gates['NFL_CFB_KEY']['verdict']} "
        f"feat={gates['FEATURE_DISCOVERY']['verdict']} elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
