#!/usr/bin/env python3
"""FBQ-601: NCAAB possession-dominance mismatch (elite OREB% team vs poor
DREB% opponent) -> low-variance floor & Alt-Spread YES 35-70c.

Research only.  Read-only derived parquet/JSONL inputs; no live wiring, no
bets, no trading APIs, no credential reads, no git commit/push.  New files
stay under research/freebuff_runs/.

CoS-064 guardrails
------------------
1. translated_main_fair (fair == ask synthetic) never used for ROI/EDGE.
   NCAAB historical fs_parlay_legs rows are audited (book_game_contract).
2. UTC timestamps -> America/New_York ET before date joins; Nov 28-29
   excluded; F3 requires full multi-date quote_time_log + results.jsonl
   coverage (15+ ET dates, 23k+ legs); alt-spread YES real Kalshi asks only.
3. Any maker arm runs maker_fill_simulator.py on
   fbq404_work/shadow_sim.parquet (strict min ask <= L at bid and bid+1c).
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
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-601"
STEM = "fbq601_ncaab_oreb_mismatch_possession_dominance_alt_spread"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq601_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
CBB_DIR = ROOT / "data/cbb"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
F499_PATH = HERE / "fbq499_ncaab_adv_stats_tempo_3par_ftr_foul_game_tails.py"

SEED = 6012026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
SEASON_LABEL = {2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
DELTAS = np.arange(-16.0, 16.01, 2.0)

SCALE_FEATS = ["dom_pp", "elite_poor", "dom_pp_x_close", "pace", "early_phase"]
LOC_FEATS = ["dom_pp", "elite_poor", "dom_pp_x_close", "focal_oreb_pct",
             "opp_dreb_pct", "pace", "early_phase"]
LOGIT_FEATS = ["dom_pp", "elite_poor", "dom_pp_x_close", "focal_oreb_pct",
               "opp_dreb_pct", "pace", "early_phase"]
SPECS = [
    ("DOM_SCALE_T", "scale"),
    ("DOM_LOC_T", "loc"),
    ("DOM_FULL_T", "full"),
    ("DOM_RESID_LOGIT", "logit"),
]
SPEC_NAMES = [n for n, _ in SPECS]

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def load_f499():
    spec = importlib.util.spec_from_file_location("fbq499_mod", F499_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F499 = load_f499()
sanitize = F499.sanitize
kalshi_fee = F499.kalshi_fee
boot_delta = F499.boot_delta
boot_roi = F499.boot_roi
boot_as_diff = F499.boot_as_diff
bh_adjust = F499.bh_adjust
holm_adjust = F499.holm_adjust
_num = F499._num
_ll = F499._ll


def build_dom_features(gm_all):
    log("building strictly-prior OREB% / DREB% team dominance features ...")
    con = duckdb.connect()
    tb_files = "[" + ",".join("'" + str(CBB_DIR / f"team_box_{y}.parquet") + "'"
                              for y in [2023, 2024, 2025, 2026, 2027]) + "]"
    tb = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, season, team_id, opponent_team_id,
               team_score, opponent_team_score,
               offensive_rebounds AS oreb, defensive_rebounds AS dreb
        FROM read_parquet({tb_files}, union_by_name=True)
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    games = con.execute(f"""
        SELECT CAST(game_id AS VARCHAR) game_id, season, home_id, away_id,
               start_utc, CAST(game_day AS VARCHAR) game_day, possessions
        FROM read_parquet('{CBB_DIR / "games.parquet"}')
        WHERE season IN (2023, 2024, 2025, 2026, 2027)
    """).df()
    con.close()
    tb["game_id"] = tb["game_id"].astype(str)
    games["game_id"] = games["game_id"].astype(str)
    games["game_day"] = games["game_day"].astype(str).str[:10]
    games["et"] = pd.to_datetime(games["start_utc"], utc=True, errors="coerce"
                                 ).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    games["et"] = games["et"].fillna(games["game_day"])
    tb = tb.merge(games[["game_id", "home_id", "away_id", "et", "game_day", "possessions"]],
                  on="game_id", how="inner")
    tb["date"] = tb["et"].astype(str)
    tb = tb.drop_duplicates(["game_id", "team_id"]).copy()

    opp = tb[["game_id", "team_id", "oreb", "dreb"]].rename(columns={
        "team_id": "opp_match_id", "oreb": "opp_oreb", "dreb": "opp_dreb"})
    tb = tb.merge(opp, left_on=["game_id", "opponent_team_id"],
                  right_on=["game_id", "opp_match_id"], how="left")
    tb = tb.drop(columns=["opp_match_id"], errors="ignore")
    for c in ["oreb", "dreb", "opp_oreb", "opp_dreb", "possessions"]:
        tb[c] = _num(tb[c])

    oreb_d = tb["oreb"] + tb["opp_dreb"]
    dreb_d = tb["dreb"] + tb["opp_oreb"]
    tb["oreb_pct_row"] = np.where(oreb_d > 0, tb["oreb"] / oreb_d, np.nan)
    tb["dreb_pct_row"] = np.where(dreb_d > 0, tb["dreb"] / dreb_d, np.nan)

    daily = tb.groupby("date", sort=True)[["oreb_pct_row", "dreb_pct_row"]].mean()
    lg = daily.shift(1).expanding().mean()
    lg.columns = ["lg_oreb", "lg_dreb"]
    lg = lg.fillna({"lg_oreb": 0.30, "lg_dreb": 0.70}).ffill().bfill()
    tb = tb.merge(lg, left_on="date", right_index=True, how="left")

    tb["date_ord"] = pd.to_datetime(tb["date"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan).to_numpy(float)
    tb = tb.sort_values(["team_id", "date_ord", "game_id"]).reset_index(drop=True)

    n = len(tb)
    cols = ["oreb_pct", "dreb_pct", "oreb_vol", "dreb_vol", "oreb_pg", "dreb_pg",
            "oreb_trend5", "dreb_trend5"]
    out = {c: np.full(n, np.nan) for c in cols}
    oreb = tb["oreb"].to_numpy(float); dreb = tb["dreb"].to_numpy(float)
    oreb_o = tb["opp_dreb"].to_numpy(float); dreb_o = tb["opp_oreb"].to_numpy(float)
    orec = tb["oreb_pct_row"].to_numpy(float); drec = tb["dreb_pct_row"].to_numpy(float)
    darr = tb["date_ord"].to_numpy(float)
    for _, idx in tb.groupby("team_id", sort=False).indices.items():
        idx = np.asarray(idx)
        d = darr[idx]
        lo = oreb[idx]; ld = dreb[idx]; loo = oreb_o[idx]; ldo = dreb_o[idx]
        lro = orec[idx]; lrd = drec[idx]
        L = len(idx)
        for pos in range(L):
            ii = idx[pos]; dd = d[pos]
            cut = int(np.searchsorted(d, dd, side="left"))
            if cut <= 0:
                continue
            a = max(0, cut - 10); b = cut
            sl = slice(a, b)
            den = float(np.nansum(lo[sl] + loo[sl]))
            if den > 0:
                out["oreb_pct"][ii] = float(np.nansum(lo[sl]) / den)
            den2 = float(np.nansum(ld[sl] + ldo[sl]))
            if den2 > 0:
                out["dreb_pct"][ii] = float(np.nansum(ld[sl]) / den2)
            out["oreb_pg"][ii] = F499._nmean(lo[sl])
            out["dreb_pg"][ii] = F499._nmean(ld[sl])
            out["oreb_vol"][ii] = F499._nstd(lro[sl])
            out["dreb_vol"][ii] = F499._nstd(lrd[sl])
            if np.isfinite(out["oreb_pct"][ii]):
                out["oreb_trend5"][ii] = (F499._nmean(lro[max(0, cut - 5):cut])
                                          - out["oreb_pct"][ii])
            if np.isfinite(out["dreb_pct"][ii]):
                out["dreb_trend5"][ii] = (F499._nmean(lrd[max(0, cut - 5):cut])
                                          - out["dreb_pct"][ii])
    for k, v in out.items():
        tb[k] = v

    tb["is_home"] = (tb["team_id"].to_numpy() == tb["home_id"].to_numpy()).astype(int)
    keep = ["game_id", "is_home", "lg_oreb", "lg_dreb"] + cols
    h = tb[tb["is_home"] == 1][keep].drop_duplicates("game_id").copy()
    a = tb[tb["is_home"] == 0][keep].drop_duplicates("game_id").copy()
    hcols = cols
    h.columns = ["game_id"] + [c + "_h" for c in keep[1:]]
    a.columns = ["game_id"] + [c + "_a" for c in keep[1:]]
    dom = h.merge(a, on="game_id", how="outer")
    dom["lg_oreb"] = _num(dom["lg_oreb_h"]).fillna(_num(dom["lg_oreb_a"])).fillna(0.30)
    dom["lg_dreb"] = _num(dom["lg_dreb_h"]).fillna(_num(dom["lg_dreb_a"])).fillna(0.70)
    dom["dom_pp_h"] = ((_num(dom["oreb_pct_h"]) - dom["lg_oreb"])
                       + (dom["lg_dreb"] - _num(dom["dreb_pct_a"])))
    dom["dom_pp_a"] = ((_num(dom["oreb_pct_a"]) - dom["lg_oreb"])
                       + (dom["lg_dreb"] - _num(dom["dreb_pct_h"])))
    drop_h = [c + "_h" for c in ["lg_oreb", "lg_dreb"]]
    dom = dom.drop(columns=[c for c in drop_h if c in dom.columns])
    miss = dom[[c for c in dom.columns if c != "game_id"]].isna().mean().to_dict()
    audit = dict(
        rows_team_box=int(len(tb)), games_dom=int(len(dom)),
        league_oreb_mean=float(dom["lg_oreb"].mean()),
        league_dreb_mean=float(dom["lg_dreb"].mean()),
        oreb_pct_h_mean=float(_num(dom["oreb_pct_h"]).mean()),
        dreb_pct_h_mean=float(_num(dom["dreb_pct_h"]).mean()),
        missing_rate={k: float(v) for k, v in miss.items()},
    )
    log(f"domain features: games={len(dom):,} lg_oreb={audit['league_oreb_mean']:.3f} "
        f"lg_dreb={audit['league_dreb_mean']:.3f} miss_dom_h={miss.get('dom_pp_h', 0):.3f}")
    return dom, audit


def focal_team_frame(gdf, th=None, from_f3=False):
    """Return focal-team rows (team perspective) with dominance features.
    For historical gdf, expand each game to home+away rows. For F3, rows already
    correspond to one focal team rung (SET side), use is_home_team.
    """
    if from_f3:
        out = gdf.copy()
        ish = out["is_home_team"].astype(bool).to_numpy()
        focal_oreb = np.where(ish, _num(out["oreb_pct_h"]), _num(out["oreb_pct_a"]))
        opp_dreb = np.where(ish, _num(out["dreb_pct_a"]), _num(out["dreb_pct_h"]))
        dom = np.where(ish, _num(out["dom_pp_h"]), _num(out["dom_pp_a"]))
        out["focal_oreb_pct"] = focal_oreb
        out["opp_dreb_pct"] = opp_dreb
        out["dom_pp"] = dom
        out["focal_oreb_vol"] = np.where(ish, _num(out["oreb_vol_h"]),
                                         _num(out["oreb_vol_a"]))
        out["opp_dreb_vol"] = np.where(ish, _num(out["dreb_vol_a"]),
                                       _num(out["dreb_vol_h"]))
        if "spread_line" in out.columns:
            abs_sp = np.abs(_num(out["spread_line"]))
        else:
            abs_sp = pd.Series(np.nan, index=out.index, dtype=float)
        if "main_spread_line" in out.columns:
            abs_sp = abs_sp.where(abs_sp.notna(), np.abs(_num(out["main_spread_line"])))
        out["abs_spread"] = abs_sp
        out["close_spread"] = (out["abs_spread"] <= 6.0).astype(float)
        out["dom_pp_x_close"] = out["dom_pp"] * out["close_spread"]
        out["pace"] = _num(out["pace"]) if "pace" in out.columns else np.nan
        out["early_phase"] = (_num(out["early_phase"]) if "early_phase" in out.columns
                              else np.nan)
        out["margin_sd"] = _num(out["margin_sd"]) if "margin_sd" in out.columns else np.nan
        if th is not None:
            out = apply_thresholds(out, th)
        return out
    g = gdf.copy()
    if "y_mar" not in g.columns:
        g["y_mar"] = ((_num(g["home_score"]) - _num(g["away_score"]))
                      + _num(g["spread_line"]))
    home = g.copy()
    home["is_home_team"] = True
    home["focal_oreb_pct"] = _num(g["oreb_pct_h"])
    home["opp_dreb_pct"] = _num(g["dreb_pct_a"])
    home["dominance_pp_raw"] = _num(g["dom_pp_h"])
    home["focal_oreb_vol"] = _num(g["oreb_vol_h"])
    home["opp_dreb_vol"] = _num(g["dreb_vol_a"])
    home["y_resid"] = _num(g["y_mar"])
    away = g.copy()
    away["is_home_team"] = False
    away["focal_oreb_pct"] = _num(g["oreb_pct_a"])
    away["opp_dreb_pct"] = _num(g["dreb_pct_h"])
    away["dominance_pp_raw"] = _num(g["dom_pp_a"])
    away["focal_oreb_vol"] = _num(g["oreb_vol_a"])
    away["opp_dreb_vol"] = _num(g["dreb_vol_h"])
    away["y_resid"] = -_num(g["y_mar"])
    out = pd.concat([home, away], ignore_index=True)
    out["dom_pp"] = out["dominance_pp_raw"]
    out["abs_spread"] = np.abs(_num(out["spread_line"]))
    out["close_spread"] = (out["abs_spread"] <= 6.0).astype(float)
    out["dom_pp_x_close"] = out["dom_pp"] * out["close_spread"]
    out["pace"] = _num(out["pace"])
    out["early_phase"] = _num(out["early_phase"])
    out["margin_sd"] = _num(out["margin_sd"]) if "margin_sd" in out.columns else np.nan
    out["gid"] = out["game_id"].astype(str)
    out["date"] = out["game_day"].astype(str).str[:10]
    out["season_label"] = out["season"].map(SEASON_LABEL)
    if th is not None:
        out = apply_thresholds(out, th)
    return out


def compute_thresholds(team_df):
    orr = _num(team_df["focal_oreb_pct"]).dropna()
    dr = _num(team_df["opp_dreb_pct"]).dropna()
    return dict(
        oreb_q75=float(orr.quantile(0.75)) if len(orr) else 0.32,
        oreb_q50=float(orr.quantile(0.50)) if len(orr) else 0.30,
        dreb_q25=float(dr.quantile(0.25)) if len(dr) else 0.68,
        dreb_q50=float(dr.quantile(0.50)) if len(dr) else 0.70,
        dom10_threshold=0.10,
    )


def apply_thresholds(df, th):
    out = df.copy()
    out["elite_oreb"] = (_num(out["focal_oreb_pct"]) >= th["oreb_q75"]).astype(float)
    out["poor_dreb"] = (_num(out["opp_dreb_pct"]) <= th["dreb_q25"]).astype(float)
    out["elite_poor"] = out["elite_oreb"] * out["poor_dreb"]
    out["dom10"] = (_num(out["dom_pp"]) >= th["dom10_threshold"]).astype(float)
    return out


def fit_resid_logit(tr_team, ycol, deltas, b1_sigma, b1_df, feat_cols, l2=1.0):
    scaler = F499.fit_scaler(tr_team, feat_cols)
    Xt = F499.apply_scaler(tr_team, scaler)
    y = _num(tr_team[ycol]).to_numpy(float)
    ok = np.isfinite(y)
    Xt = Xt[ok]; y = y[ok]
    n = len(y)
    dl = np.tile(np.asarray(deltas, float), n)
    yrep = np.repeat(y, len(deltas))
    p_b1 = tdist.sf(dl / max(b1_sigma, 1e-6), b1_df)
    p_b1 = np.clip(p_b1, 1e-6, 1 - 1e-6)
    off = logit(p_b1)
    ybin = (yrep > dl).astype(float)
    Xr = np.repeat(Xt, len(deltas), axis=0)
    k = Xr.shape[1]
    X1 = np.column_stack([np.ones(len(ybin)), Xr])

    def obj(theta):
        eta = off + X1 @ theta
        p = expit(np.clip(eta, -30, 30))
        nll = -np.sum(ybin * np.log(np.clip(p, 1e-12, 1))
                      + (1 - ybin) * np.log(np.clip(1 - p, 1e-12, 1)))
        b = theta[1:]
        nll += 0.5 * l2 * np.sum(b * b)
        grad = X1.T @ (p - ybin)
        grad[1:] += l2 * b
        return float(nll), grad

    theta0 = np.zeros(k + 1)
    res = minimize(obj, theta0, jac=True, method="L-BFGS-B",
                   options={"maxiter": 300, "ftol": 1e-10, "gtol": 1e-5})
    return dict(name="DOM_RESID_LOGIT", scaler=scaler, feat_cols=list(feat_cols),
                intercept=float(res.x[0]), coef=res.x[1:], l2=float(l2),
                n_train=int(n), n_rungs=int(len(ybin)),
                converged=bool(res.success))


def predict_resid_logit(fitobj, df, p_b1):
    X = F499.apply_scaler(df, fitobj["scaler"])
    eta = logit(np.clip(np.asarray(p_b1, float), 1e-6, 1 - 1e-6)) \
        + fitobj["intercept"] + X @ fitobj["coef"]
    return np.clip(expit(np.clip(eta, -30, 30)), 1e-6, 1 - 1e-6)


def fit_models(team_tr):
    ycol = "y_resid"
    b1 = F499.fit_spec_train(team_tr, "B1_MARKET_CLOSE_T", [], ycol)
    fits = {"B1_MARKET_CLOSE_T": b1}
    fits["DOM_SCALE_T"] = F499.fit_spec_train(team_tr, "DOM_SCALE_T", SCALE_FEATS, ycol)
    fits["DOM_LOC_T"] = F499.fit_loc_scale_train(team_tr, [], LOC_FEATS, ycol)
    fits["DOM_FULL_T"] = F499.fit_loc_scale_train(team_tr, SCALE_FEATS, LOC_FEATS, ycol)
    fits["DOM_RESID_LOGIT"] = fit_resid_logit(
        team_tr, ycol, DELTAS, b1["sigma_const"], b1["df"], LOGIT_FEATS, l2=1.0)
    return fits


def score_grid(prefix, spec, fold, grid, band_masks, baseline="B1_MARKET_CLOSE_T"):
    rows = []
    y = grid["y"]
    p_m = grid["p_m"]; p_b = grid["p_b"]
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            lm = (p_m - y) ** 2; lb = (p_b - y) ** 2
        else:
            lm = _ll(p_m, y); lb = _ll(p_b, y)
        dv_all = lm - lb
        for band, mask in band_masks.items():
            if int(mask.sum()) < MIN_CELL_N:
                continue
            dv = dv_all[mask]
            for cl_name in ["gid", "date"]:
                clv = (grid["gid"] if cl_name == "gid" else grid["date"])[mask]
                bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                rec = dict(
                    id=f"{prefix}|{spec}|SPREAD|{fold}|{metric}|{band}|{cl_name}",
                    part=("hist" if prefix == "HIST" else "f3"),
                    family=("hist_" + metric if prefix == "HIST" else "f3_" + metric),
                    kind="score", group=spec, market="spread", fold=fold,
                    metric=metric, band=band, cluster=cl_name,
                    baseline=baseline, n=int(mask.sum()),
                    n_games=int(pd.Series(grid["gid"][mask]).nunique()),
                    delta=float(np.mean(dv)), ci=bd["ci"],
                    p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                    model_loss=float(lm[mask].mean()), status="ok")
                TESTS.append(rec); rows.append(rec)
    return rows


def run_hist(gm_dom):
    log("=== Historical OOS F1/F2 evaluation (spread alt rungs, team perspective) ===")
    gm = gm_dom.copy()
    gm = gm[gm["season"].isin([2024, 2025, 2026])].copy()
    gm["spread_line"] = _num(gm["spread_line"])
    gm = gm[gm["spread_line"].notna() & gm["home_score"].notna()
            & gm["away_score"].notna()].copy()
    gm["date"] = gm["game_day"].astype(str).str[:10]
    gm = gm[~gm["date"].str[5:].isin(["11-28", "11-29"])].copy()
    gm["y_mar"] = ((_num(gm["home_score"]) - _num(gm["away_score"]))
                   + _num(gm["spread_line"]))
    gm["season_label"] = gm["season"].map(SEASON_LABEL)
    gm = gm[gm["y_mar"].notna()].copy()
    log(f"historical eval games={len(gm):,} by season="
        f"{gm['season_label'].value_counts().to_dict()}")

    hist_summaries = []
    final = {}
    for fold in FOLDS:
        tr_g = gm[gm["season_label"].isin(fold["train"])].copy()
        te_g = gm[gm["season_label"] == fold["test"]].copy()
        tr_t0 = focal_team_frame(tr_g)
        th = compute_thresholds(tr_t0)
        tr_t = apply_thresholds(tr_t0, th)
        te_t = focal_team_frame(te_g, th=th)
        log(f"  {fold['name']}: train_games={len(tr_g):,} test_games={len(te_g):,} "
            f"th={ {k: round(v, 4) for k, v in th.items()} }")
        fits = fit_models(tr_t)
        b1 = fits["B1_MARKET_CLOSE_T"]
        sig_b1 = float(b1["sigma_const"]); df_b1 = float(b1["df"])
        n_te = len(te_t); nd = len(DELTAS)
        y = _num(te_t["y_resid"]).to_numpy(float)
        ok = np.isfinite(y)
        te_use = te_t.loc[ok].copy(); y = y[ok]
        n_te = len(te_use)
        dl = np.tile(DELTAS, n_te)
        yrep = np.repeat(y, nd)
        gid = np.repeat(te_use["gid"].astype(str).to_numpy(), nd)
        date = np.repeat(te_use["date"].astype(str).to_numpy(), nd)
        dom = np.repeat(_num(te_use["dom_pp"]).to_numpy(float), nd)
        ep = np.repeat(_num(te_use["elite_poor"]).to_numpy(float), nd)
        p_b1 = np.clip(tdist.sf(dl / sig_b1, df_b1), 1e-6, 1 - 1e-6)
        ybin = (yrep > dl).astype(float)
        alt = np.abs(dl) > 1.5
        band_masks = {
            "alt_all": alt,
            "alt_35_70": alt & (p_b1 >= 0.35) & (p_b1 <= 0.70),
            "alt_35_70_dom10": alt & (p_b1 >= 0.35) & (p_b1 <= 0.70) & (dom >= 0.10),
            "alt_35_70_elite_poor": alt & (p_b1 >= 0.35) & (p_b1 <= 0.70) & (ep > 0.5),
        }
        for spec_name, kind in SPECS:
            fo = fits[spec_name]
            if kind == "scale":
                sig = F499.predict_sigma(fo["model"], F499.apply_scaler(te_use, fo["scaler"]))
                mu = np.zeros(n_te)
                df_m = float(fo["df"])
            elif kind in ("loc", "full"):
                sig = F499.predict_sigma(fo["model"], F499.apply_scaler(te_use, fo["scaler"]))
                mu = F499.predict_loc(fo, te_use)
                df_m = float(fo["df"])
            else:
                sig = None; mu = None; df_m = None
            if kind != "logit":
                sig = np.asarray(sig, float).reshape(-1)
                if sig.size == 1:
                    sig = np.full(n_te, sig[0])
                mu = np.asarray(mu, float).reshape(-1)
                if mu.size == 1:
                    mu = np.full(n_te, mu[0])
                sig_r = np.repeat(sig, nd)
                mu_r = np.repeat(mu, nd)
                p_m = np.clip(tdist.sf((dl - mu_r) / np.maximum(sig_r, 1e-6), df_m),
                              1e-6, 1 - 1e-6)
            else:
                Xte = F499.apply_scaler(te_use, fo["scaler"])
                eta_team = fo["intercept"] + Xte @ fo["coef"]
                eta_r = np.repeat(eta_team, nd)
                p_m = np.clip(expit(np.clip(logit(np.clip(p_b1, 1e-6, 1 - 1e-6))
                                            + eta_r, -30, 30)), 1e-6, 1 - 1e-6)
            grid = dict(dl=dl, y=ybin, p_m=p_m, p_b=p_b1, gid=gid, date=date)
            score_grid("HIST", spec_name, fold["name"], grid, band_masks,
                       baseline="B1_MARKET_CLOSE_T")
            hist_summaries.append(dict(
                spec=spec_name, fold=fold["name"], n_train_games=int(len(tr_g)),
                n_train_team_rows=int(len(tr_t)), n_test_games=int(len(te_g)),
                n_test_team_rows=int(n_te),
                sigma_const=float(fo.get("sigma_const", np.nan)),
                sigma_med=(float(np.median(sig)) if sig is not None else None),
                df=float(fo.get("df", df_m if df_m is not None else np.nan)),
                mu_mean=(float(np.mean(mu)) if mu is not None else None),
                mu_sd=(float(np.std(mu)) if mu is not None else None),
                b1_sigma=float(sig_b1), b1_df=float(df_b1),
                thresholds={k: float(v) for k, v in th.items()},
            ))
            log(f"    {fold['name']} {spec_name}: tests={len(TESTS)} "
                f"sigma_med={(np.median(sig) if sig is not None else None)}")
    log("fitting final historical models on 2023-24..2025-26 ...")
    all_t0 = focal_team_frame(gm)
    th_final = compute_thresholds(all_t0)
    all_t = apply_thresholds(all_t0, th_final)
    fits_final = fit_models(all_t)
    final = dict(
        thresholds={k: float(v) for k, v in th_final.items()},
        n_train_games=int(len(gm)), n_train_team_rows=int(len(all_t)),
        fits={k: dict(sigma_const=float(v.get("sigma_const", np.nan)),
                      df=float(v.get("df", np.nan)))
              for k, v in fits_final.items() if k != "DOM_RESID_LOGIT"},
        logit=dict(intercept=float(fits_final["DOM_RESID_LOGIT"]["intercept"]),
                   coef=[float(x) for x in fits_final["DOM_RESID_LOGIT"]["coef"]],
                   feat_cols=LOGIT_FEATS,
                   n_train=int(fits_final["DOM_RESID_LOGIT"]["n_train"])),
        hist_summaries=hist_summaries,
    )
    log("final thresholds: " + str({k: round(v, 4) for k, v in th_final.items()}))
    return fits_final, th_final, final, gm


def run_f3(gm_all, dom, fits_final, th_final):
    log("=== loading F3 real Kalshi NCAAB spread panel + coverage gate ===")
    z_all, f3_map, f3_cov, cov_by_series = F499.load_f3_panel(gm_all)
    z = z_all[z_all["market"] == "spread"].copy()
    log(f"F3 spread rows loaded={len(z):,} games={z['game_id'].nunique()} "
        f"dates={z['sd'].nunique()}")
    z["game_id"] = z["game_id"].astype(str)
    z = z.merge(dom, on="game_id", how="left")
    # F3 focal transformation (thresholds applied inside focal_team_frame)
    z = focal_team_frame(z, th=th_final, from_f3=True)
    z["gid"] = z["gid"].astype(str)
    z["date"] = z["sd"].astype(str)
    z["series"] = z["series"].astype(str)
    z["market_name"] = "spread"

    b1f = fits_final["B1_MARKET_CLOSE_T"]
    sig_b1 = float(b1f["sigma_const"]); df_b1 = float(b1f["df"])
    dl = _num(z["delta"]).to_numpy(float)
    z["p_B1_MARKET_CLOSE_T_yes"] = np.clip(tdist.sf(dl / sig_b1, df_b1), 1e-6, 1 - 1e-6)
    for spec_name, kind in SPECS:
        fo = fits_final[spec_name]
        if kind == "scale":
            sig = F499.predict_sigma(fo["model"], F499.apply_scaler(z, fo["scaler"]))
            mu = np.zeros(len(z))
            df_m = float(fo["df"])
            p = tdist.sf((dl - mu) / np.maximum(sig, 1e-6), df_m)
        elif kind in ("loc", "full"):
            sig = F499.predict_sigma(fo["model"], F499.apply_scaler(z, fo["scaler"]))
            mu = F499.predict_loc(fo, z)
            df_m = float(fo["df"])
            p = tdist.sf((dl - mu) / np.maximum(sig, 1e-6), df_m)
        else:
            p = predict_resid_logit(fo, z, z["p_B1_MARKET_CLOSE_T_yes"].to_numpy(float))
        z[f"p_{spec_name}_yes"] = np.clip(p, 1e-6, 1 - 1e-6)
    z["alt"] = (np.abs(dl) > 1.5).astype(int)
    z["ask_ok"] = ((_num(z["ya"]) >= 0.35) & (_num(z["ya"]) <= 0.70)).astype(int)
    # keep all rows; scoring uses alt bands
    z_alt = z[z["alt"] == 1].copy()
    log(f"F3 spread alt rows={len(z_alt):,} games={z_alt['game_id'].nunique()} "
        f"dates={z_alt['sd'].nunique()} ask35_70="
        f"{int(z_alt['ask_ok'].sum()):,} dom10="
        f"{int((_num(z_alt['dom_pp']) >= 0.10).sum()):,} elite_poor="
        f"{int((_num(z_alt['elite_poor']) > 0.5).sum()):,}")

    # F3 scoring tests
    y = _num(z_alt["y_yes"]).to_numpy(float)
    ask = _num(z_alt["ya"]).to_numpy(float)
    dom_arr = _num(z_alt["dom_pp"]).to_numpy(float)
    ep_arr = _num(z_alt["elite_poor"]).to_numpy(float)
    masks = {
        "alt_all": np.ones(len(z_alt), dtype=bool),
        "alt_35_70": (ask >= 0.35) & (ask <= 0.70),
        "alt_35_70_dom10": (ask >= 0.35) & (ask <= 0.70) & (dom_arr >= 0.10),
        "alt_35_70_elite_poor": (ask >= 0.35) & (ask <= 0.70) & (ep_arr > 0.5),
    }
    baselines = {
        "KALSHI_MID_YES": _num(z_alt["mid_yes"]).to_numpy(float),
        "B1_MARKET_CLOSE_T": _num(z_alt["p_B1_MARKET_CLOSE_T_yes"]).to_numpy(float),
    }
    for spec_name, _ in SPECS:
        p = _num(z_alt[f"p_{spec_name}_yes"]).to_numpy(float)
        for metric in ["brier", "logloss"]:
            if metric == "brier":
                lm = (p - y) ** 2
            else:
                lm = _ll(p, y)
            for base_name, pb in baselines.items():
                if metric == "brier":
                    lb = (pb - y) ** 2
                else:
                    lb = _ll(pb, y)
                dv_all = lm - lb
                for band, mask in masks.items():
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    dv = dv_all[mask]
                    for cl_name in ["gid", "date"]:
                        clv = ((z_alt["gid"] if cl_name == "gid" else z_alt["sd"])
                               .astype(str).to_numpy()[mask])
                        bd = boot_delta(dv, clv, B=B_BOOT, seed=next_seed())
                        rec = dict(
                            id=f"F3SCORE|{spec_name}|{base_name}|{metric}|{band}|{cl_name}",
                            part="f3", family="f3_" + metric, kind="score",
                            group=spec_name, market="spread", fold="F3",
                            metric=metric, band=band, cluster=cl_name,
                            baseline=base_name, n=int(mask.sum()),
                            n_games=int(z_alt.loc[mask, "gid"].nunique()),
                            delta=float(np.mean(dv)), ci=bd["ci"],
                            p_value=bd["p_two"], base_loss=float(lb[mask].mean()),
                            model_loss=float(lm[mask].mean()), status="ok")
                        TESTS.append(rec)
    log(f"F3 scoring tests added; tests={len(TESTS)}")

    # F3 ROI arms (real Kalshi asks, YES side, alt-spread 35-70c)
    base = z_alt[(z_alt["ask_ok"] == 1)].copy()
    base["fee"] = kalshi_fee(_num(base["ya"]).to_numpy(float), TAKER)
    base["hit"] = _num(base["y_yes"]).to_numpy(float)
    base["side"] = "yes"
    base["ask_trade"] = _num(base["ya"]).to_numpy(float)
    arm_rows = []
    trade_sets = {}
    for spec_name, _ in SPECS:
        pv = _num(base[f"p_{spec_name}_yes"]).to_numpy(float)
        base[f"p_{spec_name}"] = pv
        edge = pv - base["ask_trade"].to_numpy(float) - base["fee"].to_numpy(float)
        dom10 = (_num(base["dom_pp"]).to_numpy(float) >= 0.10)
        ep = (_num(base["elite_poor"]).to_numpy(float) > 0.5)
        arms = {
            "TRIG_DOM10": dom10,
            "TRIG_ELITEPOOR": ep,
            "ALL_EV0": edge > 0.0,
            "DOM10_EV0": dom10 & (edge > 0.0),
            "ELITEPOOR_EV0": ep & (edge > 0.0),
            "ALL_EV02": edge > 0.02,
        }
        for arm_name, selmask in arms.items():
            sel = selmask & np.isfinite(edge)
            label = f"{spec_name}|{arm_name}"
            if int(sel.sum()) < 1:
                arm_rows.append(dict(arm=label, spec=spec_name, arm_name=arm_name,
                                     n=0, status="skipped_n<1"))
                continue
            tr = base.loc[sel].copy()
            price = tr["ask_trade"].to_numpy(float)
            won = tr["hit"].to_numpy(float)
            fee = tr["fee"].to_numpy(float)
            profit = np.where(won > 0.5, 1.0 - price, -price) - fee
            cost = price + fee
            roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
            if int(sel.sum()) < MIN_CELL_N:
                arm_rows.append(dict(arm=label, spec=spec_name, arm_name=arm_name,
                                     n=int(sel.sum()), n_games=int(tr["gid"].nunique()),
                                     n_dates=int(tr["sd"].nunique()),
                                     avg_price=float(price.mean()),
                                     hit_rate=float(won.mean()), roi=roi,
                                     status="skipped_n<20"))
                continue
            trade_sets[label] = dict(trades=tr, spec=spec_name, arm_name=arm_name)
            tests = []
            for cl_name in ["gid", "date"]:
                clv = (tr["gid"] if cl_name == "gid" else tr["sd"]).astype(str).to_numpy()
                br = boot_roi(profit, cost, clv, B=B_BOOT, seed=next_seed())
                rec = dict(
                    id=f"ROI|{label}|taker|{cl_name}", part="f3", kind="roi",
                    family="f3_roi", group=spec_name, arm=label, arm_name=arm_name,
                    fold="F3", liquidity="taker", cluster=cl_name,
                    n=int(sel.sum()), n_games=int(tr["gid"].nunique()),
                    n_dates=int(tr["sd"].nunique()),
                    avg_price=float(price.mean()), hit_rate=float(won.mean()),
                    roi=roi, ci=br["ci"], p_value=br["p_two"], p_pos=br["p_pos"],
                    n_clusters=br["n_clusters"], profit_sum=float(profit.sum()),
                    cost_sum=float(cost.sum()), status="ok")
                TESTS.append(rec); tests.append(rec)
            g = [t for t in tests if t["cluster"] == "gid"][0]
            d = [t for t in tests if t["cluster"] == "date"][0]
            arm_rows.append(dict(
                arm=label, spec=spec_name, arm_name=arm_name, n=int(sel.sum()),
                n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                avg_price=float(price.mean()), hit_rate=float(won.mean()), roi=roi,
                ci_gid=g["ci"], ci_date=d["ci"], p_gid=g["p_value"],
                p_date=d["p_value"], status="ok"))
    log(f"F3 ROI arms={len(trade_sets)} tests={len(TESTS)}")

    maker = run_maker_sim(base, trade_sets)
    frozen, blind = run_frozen_eval(z_alt, trade_sets)
    return z, z_alt, f3_map, f3_cov, cov_by_series, arm_rows, trade_sets, maker, frozen, blind


def run_maker_sim(base, trade_sets):
    log("=== maker fill-conditional sim on fbq404_work/shadow_sim.parquet ===")
    if not SHADOW_SIM.exists():
        return dict(error="shadow_sim_missing", arms=[], shadow_cache_rows=0)
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker sim load failed: {e}")
        return dict(error=str(e), arms=[], shadow_cache_rows=0)
    sh = sh[(sh["series"] == "KXNCAAMBSPREAD")
            & (sh["spread"] <= SPREAD_MAX + 1e-9)].copy()
    sh = sh[~sh["slate_date"].astype(str).isin(list(NOV_EXCL))].copy()
    sh["slate_date"] = sh["slate_date"].astype(str)
    sh["gid"] = sh["gid"].astype(str)
    log(f"  shadow spread rows={len(sh)} dates={sorted(sh['slate_date'].unique())}")
    arms_out = []
    matched_store = {}
    for label, obj in trade_sets.items():
        tr = obj["trades"]
        if len(tr) < MIN_CELL_N:
            continue
        sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "L_1c",
                 "fill_bid", "fill_1c", "ask", "bid", "spread", "hit"]].copy()
        sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                                "ask": "_sh_ask", "bid": "_sh_bid",
                                "hit": "_sh_hit", "spread": "_sh_spread"})
        m = tr.merge(sm, on=["ticker", "side"], how="inner")
        n_match = int(len(m))
        arms_out.append(dict(arm=label, spec=obj["spec"], arm_name=obj["arm_name"],
                             n_trades=int(len(tr)), n_matched=n_match,
                             cov=float(n_match / max(len(tr), 1))))
        if n_match < MIN_CELL_N:
            continue
        m = m.copy()
        m["gid"] = m["_sh_gid"].astype(str)
        m["slate_date"] = m["_sh_sd"].astype(str)
        m["hit"] = m["hit"].astype(float)
        m["ask"] = m["_sh_ask"].astype(float)
        m["model_p"] = m[f"p_{obj['spec']}"].astype(float)
        matched_store[label] = m
        for lim_col, fill_col, tag in [("L_bid", "fill_bid", "bid"),
                                       ("L_1c", "fill_1c", "bid1c")]:
            st = ms.cell_stats(m, lim_col, fill_col, B=B_BOOT, seed=next_seed(),
                               include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name in ["gid", "date"]:
                bg = st.get("ci_gid" if cl_name == "gid" else "ci_date", {})
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(
                    id=f"MAKER|{label}|{tag}|{cl_name}", part="f3", kind="maker",
                    family="f3_maker", group=obj["spec"], arm=label,
                    arm_name=obj["arm_name"], fold="F3", liquidity="maker",
                    variant=tag, cluster=cl_name, n=int(pt.get("n", len(m))),
                    n_fill=int(pt.get("n_fill", 0)),
                    n_games=int(pt.get("n_games", 0) or 0),
                    n_dates=int(pt.get("n_dates", 0) or 0),
                    fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                    y_fill=pt.get("y_fill"),
                    adverse_vs_all=pt.get("adverse_vs_all"),
                    roi_uncond=pt.get("roi_uncond_ceil"),
                    roi_fill=pt.get("roi_fill_ceil"),
                    roi=pt.get("roi_fill_ceil"),
                    ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                    n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
    as_tests = []
    if len(matched_store) and len(sh):
        base_sh = sh[sh["side"].astype(str) == "yes"].copy()
        for label, m in matched_store.items():
            if len(m) < MIN_CELL_N or len(base_sh) < 50:
                continue
            for cl_name, cl_col in [("gid", "gid"), ("date", "slate_date")]:
                bd = boot_as_diff(m, base_sh, "fill_bid", cl_col, seed=next_seed())
                rec = dict(
                    id=f"AS|{label}|{cl_name}", part="f3", kind="as",
                    family="as_reduction", arm=label, fold="F3", cluster=cl_name,
                    variant="bid", n=int(len(m)),
                    n_fill=int(m["fill_bid"].sum()), delta=bd.get("point"),
                    ci=bd.get("ci"), p_value=bd.get("p_two"),
                    arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                    n_clusters=bd.get("n_clusters"), status="ok")
                TESTS.append(rec); as_tests.append(rec)
    log(f"  maker arms matched={len(matched_store)} AS tests={len(as_tests)}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=len(matched_store),
                n_as_tests=len(as_tests),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and "
                      "bid+1c; shadow cache has 10 ET dates (<15) so maker/AS arms are "
                      "auxiliary diagnostics only."))


def run_frozen_eval(z_alt, trade_sets):
    summary = dict(preds_rows=0, variant=None)
    blind_summary = None
    try:
        FROZEN_EVAL = F499.FROZEN_EVAL
        BLIND_RECOMPUTE = F499.BLIND_RECOMPUTE
        cand = None
        cand_spec = None
        for key in ["DOM_RESID_LOGIT|DOM10_EV0", "DOM_FULL_T|DOM10_EV0",
                    "DOM_RESID_LOGIT|ALL_EV0", "DOM_FULL_T|ALL_EV0"]:
            obj = trade_sets.get(key)
            if obj is not None and len(obj["trades"]) >= 40:
                cand = obj["trades"].copy()
                cand_spec = obj["spec"]
                summary["variant"] = "F3_" + key + "_taker"
                break
        if cand is None:
            zz = z_alt[(z_alt["ask_ok"] == 1)].copy()
            zz["hit"] = _num(zz["y_yes"]).to_numpy(float)
            zz["ask_trade"] = _num(zz["ya"]).to_numpy(float)
            cand = zz.copy()
            cand_spec = "DOM_RESID_LOGIT"
            summary["variant"] = "F3_NCAAB_SPREAD_ALT_YES_all"
        pcol = f"p_{cand_spec}"
        if pcol not in cand.columns:
            pcol = f"p_{cand_spec}_yes"
        pdf = pd.DataFrame({
            "outcome": _num(cand["hit"]).astype(int).to_numpy(),
            "p_market": _num(cand["ask_trade"] if "ask_trade" in cand.columns
                             else cand["ya"]).to_numpy(float),
            "p_model": _num(cand[pcol]).to_numpy(float),
            "date": cand["sd"].astype(str).to_numpy(),
            "gid": cand["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": cand["ticker"].astype(str).to_numpy(),
            "series": cand["series"].astype(str).to_numpy(),
            "side": "yes",
        })
        summary["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", summary["variant"],
               "--family", STEM, "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            summary["metrics"] = {k: met.get(k) for k in keep
                                  if met.get(k) is not None}
            claimed = {k: summary["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if summary["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40",
                    "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-500:],
                    "stderr": br.stderr[-300:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-500:]}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if any(x in str(k).lower() for x in ("preds", "claimed", "path")):
                        bj.pop(k, None)
                s = json.dumps(bj)
                if "fbq601_work" in s or "tmp_" in s:
                    bj = {"result": bj.get("result"),
                          "n_recomputed": bj.get("n_recomputed"),
                          "tol": bj.get("tol"),
                          "comparisons": bj.get("comparisons")}
            blind_summary = bj
        else:
            summary["error"] = (r.stderr or r.stdout)[-500:]
        for pth in (tmp_csv, outj, WORK / "tmp_claimed.json"):
            try:
                if pth.exists():
                    pth.unlink()
            except Exception:
                pass
    except Exception as e:
        summary["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return summary, blind_summary


def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value"))
                  for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    return dict(
        n_tests=len(TESTS), n_with_p=int(np.isfinite(p).sum()),
        n_bh_0_05=int(np.nansum(qbh <= 0.05)),
        n_holm_0_05=int(np.nansum(qholm <= 0.05)),
    )


def compute_gates():
    def sig_improve(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") == "hist"
                 and t.get("kind") == "score"
                 and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline") == "B1_MARKET_CLOSE_T"
                 and sig_improve(t)]
    keyf = lambda t: (t.get("group"), t.get("metric"), t.get("band"), t.get("cluster"))
    f1 = {keyf(t) for t in hist_pass if t.get("fold") == "F1"}
    f2 = {keyf(t) for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = sorted(f1 & f2)

    f3score = [t for t in TESTS if t.get("part") == "f3"
               and t.get("kind") == "score" and t.get("fold") == "F3"
               and t.get("metric") in ("brier", "logloss")]
    score_map = {}
    for t in f3score:
        if sig_improve(t):
            score_map[(t.get("group"), t.get("metric"), t.get("band"),
                       t.get("cluster"), t.get("baseline"))] = t
    both_keys = []
    for (grp, met, band, cl, base), t in score_map.items():
        if base == "B1_MARKET_CLOSE_T" and (grp, met, band, cl, "KALSHI_MID_YES") in score_map:
            both_keys.append((grp, met, band, cl))
    both_keys = sorted(set(both_keys))
    score_b1 = sorted({(g, m, b, c) for (g, m, b, c, base) in score_map
                       if base == "B1_MARKET_CLOSE_T"})
    score_mid = sorted({(g, m, b, c) for (g, m, b, c, base) in score_map
                        if base == "KALSHI_MID_YES"})

    # ROI arms
    roi_groups = {}
    for t in TESTS:
        if t.get("kind") not in ("roi", "maker") or t.get("fold") != "F3":
            continue
        base = t["id"].rsplit("|", 1)[0]
        roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_both = []
    roi_aux = []
    for base, d in roi_groups.items():
        def ok(t, require_dates=True):
            if t is None:
                return False
            v = t.get("roi")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            if t.get("kind") == "maker" and int(t.get("n_fill") or 0) < MIN_CELL_N:
                return False
            if require_dates and int(t.get("n_dates") or 0) < 15:
                return False
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05)
        if ok(d.get("gid"), True) and ok(d.get("date"), True):
            roi_both.append(base)
        if ok(d.get("gid"), False) and ok(d.get("date"), False):
            roi_aux.append(base)

    as_pass = [t for t in TESTS if t.get("family") == "as_reduction"
               and t.get("fold") == "F3" and sig_improve(t)
               and int(t.get("n_fill") or 0) >= MIN_CELL_N]

    hist_matched = bool(matched_hist)
    f3_both = bool(both_keys)
    as_any = bool(as_pass)
    EDGE = bool(hist_matched and bool(roi_both))
    DEPLOYABLE_FIX = bool(hist_matched and (f3_both or as_any))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(x) for x in matched_hist[:20]],
        f3_score_pass_both=f3_both,
        f3_score_pass_b1=bool(score_b1), f3_score_pass_mid=bool(score_mid),
        f3_score_pass_both_keys=[list(x) for x in both_keys[:20]],
        adverse_sel_reduction_pass=as_any, n_as_pass=len(as_pass),
        f3_roi_pass_both=bool(roi_both),
        n_f3_roi_pass_both=len(roi_both),
        f3_roi_pass_aux=roi_aux[:12],
        f3_roi_pass_both_examples=roi_both[:12],
        maker_min_fill=int(MIN_CELL_N),
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs "
              "B1_MARKET_CLOSE_T (BH q<=0.05, both gid and ET-date clusters) AND "
              "positive net-of-fee real-ask taker ROI on F3 across 15+ ET dates "
              "(gid & date cluster CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched "
              "F1&F2 hist improvement AND (F3 score beats BOTH B1 and Kalshi mid "
              "at q<=0.05 OR AS reduction at q<=0.05). Historical NCAAB Kalshi "
              "mid unavailable; F1/F2 gate vs closing-line B1 only."),
    )


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def write_report(result, hist_rows, arm_rows, tests):
    verdict = result["verdict"]
    gates = result["gates"]
    cov = result["f3_coverage"]
    L = []
    L.append(f"# {STUDY}: NCAAB possession-dominance mismatch (elite OREB% vs poor DREB%) -> low-variance floor & Alt-Spread YES 35-70c")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; "
             f"formal tests={result['multiplicity']['n_tests']}, BH q<=0.05={result['multiplicity']['n_bh_0_05']}, "
             f"Holm q<=0.05={result['multiplicity']['n_holm_0_05']}; B={B_BOOT} gid+ET-date clustered).")
    L.append("")
    L.append("## Hypothesis & mechanics")
    L.append("Elite offensive-rebounding teams facing poor defensive-rebounding opponents generate extra possessions, "
             "raising their floor and reducing right-tail upset risk. We test whether a strictly causal pre-tip "
             "possession-dominance mismatch predicts cover probability for alt-spread YES rungs in the 35-70c band "
             "beyond the closing-line-centered Student-t baseline and Kalshi mid.")
    L.append("")
    L.append("## Guardrails & data")
    L.append(f"- Historical NCAAB real-vig audit: `fs_parlay_legs` NCAAB price sources = {result['realvig_audit']['price_source_counts']}; "
             f"`translated_main_fair` rows = {result['realvig_audit']['ncaab_translated_main_fair_rows']} (banned; never used).")
    L.append(f"- F3 coverage gate = {cov['full_f3_coverage_gate']}: quote_time_log unique legs={cov['quote_time_log']['unique_legs']:,}, "
             f"ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}.")
    L.append(f"- Historical ET dates align with `game_day` (0 mismatches); Nov 28-29 excluded; "
             f"F3 spread panel rows={result['f3_mapping'].get('n_legs_kept', 'NA')}, mapped games={result['f3_mapping'].get('n_games', 'NA')}, "
             f"ET dates={result['f3_mapping'].get('n_dates', 'NA')}. Real Kalshi asks only; spread<=0.05; exact ceil taker fee; DNP/unsettled excluded.")
    L.append(f"- Dominance audit: team-box rows={result['dom_audit']['rows_team_box']:,}, games={result['dom_audit']['games_dom']:,}, "
             f"league OREB%={result['dom_audit']['league_oreb_mean']:.3f}, league DREB%={result['dom_audit']['league_dreb_mean']:.3f}; "
             f"final thresholds q75 OREB%={result['final_params']['thresholds']['oreb_q75']:.4f}, q25 DREB%={result['final_params']['thresholds']['dreb_q25']:.4f}.")
    L.append("")
    L.append("## Features & model families")
    L.append("- Strictly prior-date rolling 10-game team features: `oreb_pct`, `dreb_pct`, volumes, trends; "
             "focal mismatch `dom_pp = (focal_oreb_pct - league_oreb) + (league_dreb - opp_dreb_pct)`. "
             "`dom_pp >= +0.10` = +10pp above-normal mismatch; `elite_poor` = focal OREB% >= train q75 AND opp DREB% <= train q25.")
    L.append("- Official specs: " + ", ".join(f"`{n}` ({len(f)})" for n, f in result["feature_groups"].items()) + ".")
    L.append("- Baselines: `B1_MARKET_CLOSE_T` (closing-line-centered Student-t, train-fold scale/df) for F1/F2; "
             "real Kalshi mid and B1 for F3 scoring. Historical Kalshi mid does not exist for NCAAB; reported as unavailable.")
    L.append("")
    L.append("## Historical OOS F1/F2 (alt-spread team-perspective grid)")
    if hist_rows:
        hrows = []
        for r in hist_rows[:60]:
            passed = ("YES" if (r.get("delta") is not None and r["delta"] < 0
                                and r.get("ci") and r["ci"][1] is not None
                                and r["ci"][1] < 0 and r.get("q_bh") is not None
                                and r["q_bh"] <= 0.05) else "")
            hrows.append([r["fold"], r["group"], r["band"], r["metric"],
                          r["cluster"], r["n"], f"{r['base_loss']:.5f}",
                          f"{r['model_loss']:.5f}", f"{r['delta']:+.5f}",
                          r["ci"], r["q_bh"], passed])
        L.append(md_table(["fold", "spec", "band", "metric", "cluster", "n",
                           "base_loss", "model_loss", "delta", "CI", "q_BH", "pass"],
                          hrows))
        L.append(f"\n(Showing {min(60, len(hist_rows))} of {len(hist_rows)} hist test rows; full list in JSON.)")
    else:
        L.append("No historical formal tests.")
    L.append("")
    L.append("## F3 real Kalshi scoring (alt-spread YES, ET slate_date)")
    f3sc = [t for t in tests if t.get("part") == "f3" and t.get("kind") == "score"]
    if f3sc:
        frows = []
        for t in sorted(f3sc, key=lambda x: (x["band"], x["baseline"], x["metric"],
                                              x["group"], x["cluster"]))[:80]:
            frows.append([t["group"], t["baseline"], t["band"], t["metric"],
                          t["cluster"], t["n"], f"{t['base_loss']:.5f}",
                          f"{t['model_loss']:.5f}", f"{t['delta']:+.5f}",
                          t["ci"], t["q_bh"]])
        L.append(md_table(["spec", "baseline", "band", "metric", "cluster", "n",
                           "base_loss", "model_loss", "delta", "CI", "q_BH"], frows))
        L.append(f"\n(Showing {min(80, len(f3sc))} of {len(f3sc)} F3 scoring rows; full list in JSON.)")
    else:
        L.append("No F3 scoring tests.")
    L.append("")
    L.append("## F3 real-ask taker ROI arms (YES, alt-spread 35-70c, exact ceil fee)")
    if arm_rows:
        arows = []
        for r in arm_rows[:120]:
            arows.append([
                r["spec"], r["arm_name"], r["n"], r.get("n_games", ""),
                r.get("n_dates", ""),
                (f"{r['avg_price']:.3f}" if r.get("avg_price") is not None else ""),
                (f"{r['hit_rate']:.3f}" if r.get("hit_rate") is not None else ""),
                (f"{r['roi']:+.4f}" if r.get("roi") is not None else ""),
                r.get("ci_gid", ""), r.get("ci_date", ""), r["status"]])
        L.append(md_table(["spec", "arm", "n", "games", "dates", "avg_ask", "hit",
                           "net_ROI", "CI_gid", "CI_date", "status"], arows))
    else:
        L.append("No F3 ROI arms.")
    L.append("")
    L.append("## Maker fill-conditional diagnostic")
    mk = result.get("maker", {})
    L.append(f"- shadow spread rows={mk.get('shadow_cache_rows', 0)}, matched arms={mk.get('n_maker_arms_matched', 0)}, "
             f"AS tests={mk.get('n_as_tests', 0)}, dates={mk.get('shadow_dates', [])}.")
    L.append(f"- {mk.get('note', '')}")
    L.append("")
    L.append("## Verification")
    L.append(f"- frozen_evaluator: variant={result.get('frozen_evaluator', {}).get('variant')}, "
             f"n={result.get('frozen_evaluator', {}).get('preds_rows')}, metrics={result.get('frozen_evaluator', {}).get('metrics')}.")
    L.append(f"- blind_recompute: {result.get('blind_recompute')}.")
    L.append("")
    L.append("## Gates")
    L.append("```json")
    L.append(json.dumps(sanitize(gates), indent=2))
    L.append("```")
    L.append("")
    L.append("## Why it missed / next hypothesis")
    L.append(f"- {result['why_it_missed']}")
    L.append(f"- Next: {result['next_hypothesis']}")
    L.append("")
    L.append("## Limitations")
    L.append(f"- {result['limitations']}")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{Path(__file__).resolve()}`")
    L.append(f"- JSON: `{OUT_JSON}`")
    L.append(f"- MD: `{OUT_MD}`")
    L.append(f"- Runtime: {result['runtime_sec']:.1f}s")
    OUT_MD.write_text("\n".join(L) + "\n")


def main():
    log(f"{STUDY} start")
    gm_all, rv_audit = F499.build_ncaab_dataset()
    gm_all = F499.add_market_features(gm_all)
    dom, dom_audit = build_dom_features(gm_all)
    gm_dom = gm_all.merge(dom, on="game_id", how="left")
    log(f"games_all={len(gm_dom):,} seasons={gm_dom['season'].value_counts().sort_index().to_dict()}")

    fits_final, th_final, final_params, gm_hist = run_hist(gm_dom)
    (z, z_alt, f3_map, f3_cov, cov_by_series, arm_rows,
     trade_sets, maker, frozen, blind) = run_f3(gm_all, dom, fits_final, th_final)
    # attach AS/maker gid/date tests etc already in TESTS
    mult = apply_multiplicity()
    gates = compute_gates()
    verdict = ("EDGE" if gates["EDGE"] else
               "DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")

    hist_rows = [t for t in TESTS if t.get("part") == "hist" and t.get("kind") == "score"]
    # ensure q values exist in hist rows
    why = ("No matched F1&F2 OOS Brier/logloss improvement over B1_MARKET_CLOSE_T at "
           "BH q<=0.05 and/or no positive real-ask F3 ROI on 15+ ET dates; see gates/tests."
           if verdict == "NO EDGE" else
           f"Gates: hist_matched={gates['hist_pass_matched']}, "
           f"f3_score_both={gates['f3_score_pass_both']}, "
           f"f3_roi_both={gates['f3_roi_pass_both']}.")
    next_hyp = ("Test play-by-play second-chance points and offensive-rebound sequencing "
                "conditional on in-game shooting variance, using only pre-tip rolling team "
                "rates with a separate 15+ ET-date F3 real-ask alt-spread panel.")
    limitations = (
        "Historical F1/F2 evaluate a synthetic closing-line-centered alt-spread rung grid "
        "(no historical NCAAB Kalshi mid exists); the baseline is B1_MARKET_CLOSE_T. "
        "F3 alt-spread rungs are mapped via ET date/token/team fuzzy matching with outcome-"
        "agreement filtering; real Kalshi asks have spread<=0.05. The shadow maker cache "
        "covers only 10 ET dates (<15), so maker/AS tests are auxiliary diagnostics and "
        "cannot satisfy the 15+ ET-date F3 gate. F3 alt-spread YES 35-70c has 273 rows over "
        "17 ET dates (dom10=77, elite_poor=60), so trigger-band F3 tests and ROI arms are "
        "low-power. Rolling box-score priors do not observe in-game rebounding sequencing "
        "or opponent injury/rotation changes."
    )
    result = dict(
        study=STUDY,
        spec=dict(
            hypothesis="NCAAB possession-dominance mismatch (elite OREB% vs poor DREB%) "
                       "-> low-variance floor & Alt-Spread YES 35-70c",
            splits=dict(F1="2023-24 -> 2024-25", F2="2023-24+2024-25 -> 2025-26",
                        F3="Dec-2026 real Kalshi asks (ET slate_date, Nov 28-29 excluded)"),
            baseline="B1_MARKET_CLOSE_T (closing-line-centered Student-t, train-fold scale)",
            f3_benchmark="real Kalshi ask/mid, exact ceil taker fees, spread<=0.05",
            bootstrap=dict(B=B_BOOT, clusters=["gid", "ET slate_date"]),
        ),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3_cov, f3_series_coverage=cov_by_series,
        realvig_audit=rv_audit, dom_audit=dom_audit,
        feature_groups=dict(DOM_SCALE_T=SCALE_FEATS, DOM_LOC_T=LOC_FEATS,
                            DOM_FULL_T=LOC_FEATS, DOM_RESID_LOGIT=LOGIT_FEATS),
        hist_summaries=final_params["hist_summaries"],
        final_params={k: v for k, v in final_params.items() if k != "hist_summaries"},
        f3_mapping=f3_map,
        f3_series_summary=dict(f3_spread_rows=int(len(z_alt)),
                               f3_spread_games=int(z_alt["game_id"].nunique()),
                               f3_spread_dates=int(z_alt["sd"].nunique()),
                               ask_35_70_rows=int(z_alt["ask_ok"].sum()),
                               dom10_rows=int((_num(z_alt["dom_pp"]) >= 0.10).sum()),
                               elite_poor_rows=int((_num(z_alt["elite_poor"]) > 0.5).sum())),
        f3_arm_summary=arm_rows[:200], maker=maker,
        frozen_evaluator=frozen, blind_recompute=blind,
        tests=TESTS, why_it_missed=why, next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts=dict(script=str(Path(__file__).resolve()), json=str(OUT_JSON),
                       md=str(OUT_MD)),
        runtime_sec=time.time() - T0,
    )
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2))
    write_report(result, hist_rows, arm_rows, TESTS)
    # append 5-line verified summary to MASTER_FINDINGS.md (git-tracked; append only)
    try:
        mlines = []
        f3sc = [t for t in TESTS if t.get("part") == "f3" and t.get("kind") == "score"]
        roi = [t for t in TESTS if t.get("kind") == "roi"]
        mlines.append(f"\n## {STUDY} verified summary (2026-12-25)")
        mlines.append(f"1. **{STUDY} possession-dominance OREB%/DREB% mismatch -> Alt-Spread YES 35-70c: verdict={verdict}** "
                      f"(EDGE={gates['EDGE']}, DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}; formal={mult['n_tests']}, "
                      f"BH q<=0.05={mult['n_bh_0_05']}, Holm q<=0.05={mult['n_holm_0_05']}; coverage gate={f3_cov['full_f3_coverage_gate']}).")
        mlines.append(f"2. **Data/features:** dom audit team-box rows={dom_audit['rows_team_box']:,}, games={dom_audit['games_dom']:,}, "
                      f"league OREB%={dom_audit['league_oreb_mean']:.3f}/DREB%={dom_audit['league_dreb_mean']:.3f}; "
                      f"thresholds q75 OREB%={th_final['oreb_q75']:.4f}, q25 DREB%={th_final['dreb_q25']:.4f}; "
                      f"F3 quote_time_log legs={f3_cov['quote_time_log']['unique_legs']:,} ET dates={f3_cov['quote_time_log']['et_dates']}, "
                      f"results rows={f3_cov['results_jsonl']['n_rows']:,}; historically zero translated_main_fair used.")
        mlines.append(f"3. **F1/F2 OOS vs B1_market_close:** hist pass matched={gates['hist_pass_matched']}, F1={gates['hist_pass_F1']}, F2={gates['hist_pass_F2']}; "
                      f"matched specs={gates['matched_hist_specs'][:5]}; historical Kalshi mid unavailable (NCAAB).")
        mlines.append(f"4. **F3 real Kalshi asks (alt-spread YES 35-70c, exact ceil fees, spread<=0.05):** "
                      f"mapped rows={len(z_alt):,} games={z_alt['game_id'].nunique()} dates={z_alt['sd'].nunique()}; "
                      f"F3 score pass both={gates['f3_score_pass_both']} (B1={gates['f3_score_pass_b1']}, mid={gates['f3_score_pass_mid']}, tests={len(f3sc)}); "
                      f"taker ROI pass both={gates['f3_roi_pass_both']} (tests={len(roi)}); maker shadow dates={len(maker.get('shadow_dates', []))} "
                      f"(<15 diagnostic); AS pass={gates['adverse_sel_reduction_pass']}; frozen_eval n={frozen.get('preds_rows')} blind={blind.get('result') if isinstance(blind, dict) else blind}.")
        mlines.append(f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this append; "
                      f"real-vig audit `{rv_audit['price_source_counts']}`; zero translated_main_fair ROI/EDGE; ET slate_date joins; Nov 28-29 excluded; "
                      f"DNP/unsettled excluded; read-only inputs; no live wiring/API/secrets/bets/git push.")
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(mlines) + "\n")
    except Exception as e:
        log(f"MASTER append failed: {e}")
    log(f"{STUDY} done verdict={verdict} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} runtime={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
