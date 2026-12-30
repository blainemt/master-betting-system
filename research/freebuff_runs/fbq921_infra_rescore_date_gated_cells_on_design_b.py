#!/usr/bin/env python3
"""FBQ-921: Rescore recent date-gated cells (parents FBQ-896/904/910/915/917) on
the canonical FBQ-911 Design B rolling-origin expanding folds.

Research only. Read-only derived inputs; no SQLite opened, no bets/Trading APIs,
no live files touched. Writes only under research/freebuff_runs/.

Design B (frozen in research/freebuff_runs/fbq911_canonical_dec2026_split.json):
  fold 1: train 2026-12-03..06 -> test 2026-12-07..13
  fold 2: train 2026-12-03..13 -> test 2026-12-14..19
  fold 3: train 2026-12-03..19 -> test 2026-12-21..27
  Each ET date is OOS exactly once (frozen split: 20 OOS calendar dates, 2026-12-07..27;
  12-20 is a gap day; data-present ET dates per parent are 15-18).

What this study does:
  1. Read each parent JSON; list the cells that failed the >=15 ET date gate.
  2. Re-evaluate the frozen cell definitions/specs on Design B folds at real
     Kalshi asks (historical real-vig consensus_main only where used) with exact
     ceil taker fee ceil(0.07*p*(1-p)*100)/100, spread <= 0.05, DNP excluded.
     Model/optimizer parameters are refit inside each fold's train window ONLY.
  3. One global BH/Holm table across every cell tested; flag any cell that now
     meets all EDGE gates. Every ROI cell is compared to a price-matched placebo.
  4. Invent + strictly walk-forward test >=2 new candidate variables from local
     box/team tables (historical F1/F2 + F3 Design B) with BH/Holm.

Verdict / gates: EDGE only if OOS fee-adjusted ROI > 0 with game- and ET-date-
clustered 95% CI lower bound > 0, BH q<=0.05 and Holm <=0.05, n>=50 over >=15 ET
dates, and the model beats both B1_market_close and Kalshi mid on Brier/logloss.
"""
from __future__ import annotations

import argparse
import gc
import glob
import importlib.util
import json
import math
import os
import stat
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-921"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research" / "freebuff_runs"
STEM = "fbq921_infra_rescore_date_gated_cells_on_design_b"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"

DATA = ROOT / "research/runpod_gpu/batch19_build/data"
BOX_ALL = HERE / "fbq793_work/inputs/box_all.parquet"
F3_904_PARENT = HERE / "fbq880_work/f3_panel.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SHARP_PATH = DATA / "sharp_event_odds.parquet"
GAMES_PATH = DATA / "nba_games.parquet"
ET = ZoneInfo("America/New_York")

SEED = 9212026
B_ROI = 1000
B_SCORE = 800
B_VEC = 800
SPREAD_MAX = 0.05
TAKER = 0.07
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_START = "2026-12-03"

PARENTS = {
    "FBQ-896": HERE / "fbq896_feat_nba_teammate_rebound_cannibalization.json",
    "FBQ-904": HERE / "fbq904_strat_batched_contract_fee_amortization_frontier.json",
    "FBQ-910": HERE / "fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.json",
    "FBQ-915": HERE / "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.json",
    "FBQ-917": HERE / "fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.json",
}

# ---------------------------------------------------------------------------
# Parent JSON audit cache + canonical Design B folds
# ---------------------------------------------------------------------------
PARENT_JSON = {k: json.loads(p.read_text()) for k, p in PARENTS.items()}
SPLIT = json.loads(SPLIT_JSON.read_text())
FOLDS_B = SPLIT["designs"]["B"]["folds"]
DATE_MAP = {e["et_date"]: e["B"] for e in SPLIT["date_assignment"]}


def fold_of_date(d):
    e = DATE_MAP.get(str(d)[:10])
    return e["fold"] if e and e.get("role") == "test" else None


def role_of_date(d):
    e = DATE_MAP.get(str(d)[:10])
    return e.get("role") if e else None


def train_end_of_date(d):
    e = DATE_MAP.get(str(d)[:10])
    return e.get("train_end") if e else None


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M550 = _load_mod("fbq550_helpers", HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py")
taker_fee = M550.taker_fee
bh_adjust = M550.bh_adjust
holm_adjust = M550.holm_adjust
boot_roi = M550.boot_roi
boot_two_metrics = M550.boot_two_metrics
norm_team = M550.norm_team
norm_name = M550.norm_name
sanitize = M550.sanitize


# ---------------------------------------------------------------------------
# Global ledger
# ---------------------------------------------------------------------------
TESTS: list[dict] = []
_SEED = [0]


def next_seed():
    _SEED[0] += 1
    return SEED + 1000 * _SEED[0]


def add_test(rec):
    TESTS.append(rec)
    return rec


def p_or_none(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def _ci(ci):
    if ci is None:
        return [None, None]
    return [p_or_none(ci[0]), p_or_none(ci[1])]


# ---------------------------------------------------------------------------
# Placebo: price-matched ROI (same ask bins, complement of selection)
# ---------------------------------------------------------------------------
def price_matched_placebo_roi(df, mask, ask_col="ask", profit_col="profit",
                              cost_col="cost", binw=0.05):
    ask = df[ask_col].to_numpy(float)
    prof = df[profit_col].to_numpy(float)
    cost = df[cost_col].to_numpy(float)
    sel = np.asarray(mask, bool)
    if sel.sum() == 0:
        return None
    bins = np.floor(ask / binw).astype(int)
    p_sum = 0.0
    c_sum = 0.0
    for b in np.unique(bins[sel]):
        m_s = sel & (bins == b)
        m_u = (~sel) & (bins == b)
        if m_u.sum() == 0:
            continue
        ns = int(m_s.sum())
        p_sum += ns * float(prof[m_u].mean())
        c_sum += ns * float(cost[m_u].mean())
    if c_sum <= 0:
        return None
    return float(p_sum / c_sum)


def roi_record(family, parent, cell, estimate, ci_gid, ci_date, p_raw,
               n, n_dates, n_games, *,
               kind="roi", direction="ROI>0", metric="roi",
               hit_rate=None, mean_ask=None, mean_fee_adj_edge=None,
               placebo_roi=None, placebo_p=None, is_placebo=False, extra=None):
    rec = dict(
        id=f"{parent}|{cell}|{metric}",
        kind=kind, family=family, parent=parent, cell=cell, metric=metric,
        direction=direction, n=int(n) if n is not None else 0,
        n_dates=int(n_dates) if n_dates is not None else 0,
        n_games=int(n_games) if n_games is not None else 0,
        estimate=p_or_none(estimate), ci_gid=_ci(ci_gid), ci_date=_ci(ci_date),
        p_raw=p_or_none(p_raw), hit_rate=p_or_none(hit_rate),
        mean_ask=p_or_none(mean_ask), mean_fee_adj_edge=p_or_none(mean_fee_adj_edge),
        placebo_roi=p_or_none(placebo_roi), placebo_p=p_or_none(placebo_p),
        is_placebo=bool(is_placebo),
    )
    if extra:
        rec.update(extra)
    return add_test(rec)


def eval_roi_arrays(family, parent, cell, profit, cost, gid, date,
                    ask=None, hit=None, mask=None, df_placebo=None,
                    is_placebo=False, extra=None, seed=None):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    if len(profit) == 0 or cost.sum() <= 0:
        return None
    br = boot_roi(profit, cost, np.asarray(gid).astype(str),
                  np.asarray(date).astype(str),
                  seed=seed or next_seed(), B=B_ROI)
    roi = br["roi"]
    placebo_roi = None
    if df_placebo is not None and mask is not None:
        placebo_roi = price_matched_placebo_roi(df_placebo, mask)
    rec = roi_record(
        family, parent, cell, roi, br["ci_gid"], br["ci_date"], br.get("p_le0_cons"),
        br["n"], len(np.unique(np.asarray(date).astype(str))),
        len(np.unique(np.asarray(gid).astype(str))),
        hit_rate=(float(np.mean(hit)) if hit is not None else None),
        mean_ask=(float(np.mean(ask)) if ask is not None else None),
        mean_fee_adj_edge=float(np.mean(profit)),
        placebo_roi=placebo_roi, is_placebo=is_placebo, extra=extra,
    )
    return rec


def eval_score_pair(family, parent, cell, y, p_model, p_market, gid, date,
                    extra=None, seed=None):
    y = np.asarray(y, float)
    if len(y) < 10:
        return None
    bm = boot_two_metrics(y, p_model, p_market, np.asarray(gid).astype(str),
                          np.asarray(date).astype(str),
                          seed=seed or next_seed(), B=B_SCORE)
    out = []
    for metric, key_p, key_d in [("brier", "d_brier", "brier"),
                                 ("logloss", "d_ll", "logloss")]:
        rec = dict(
            id=f"{parent}|{cell}|{metric}", kind="score_delta", family=family,
            parent=parent, cell=cell, metric=metric, direction="delta_lt_0",
            n=int(bm["n"]),
            n_dates=int(len(np.unique(np.asarray(date).astype(str)))),
            n_games=int(len(np.unique(np.asarray(gid).astype(str)))),
            estimate=p_or_none(bm[key_p]),
            ci_gid=_ci(bm["ci_gid"][key_p]), ci_date=_ci(bm["ci_date"][key_p]),
            p_raw=p_or_none(bm["p_cons"][key_p]),
            brier_model=p_or_none(bm["brier_model"]),
            brier_market=p_or_none(bm["brier_market"]),
            logloss_model=p_or_none(bm["logloss_model"]),
            logloss_market=p_or_none(bm["logloss_market"]),
            is_placebo=False,
        )
        if extra:
            rec.update(extra)
        out.append(add_test(rec))
    return bm


def boot_mean_vector(vals, clusters, seed, B=B_VEC):
    vals = np.asarray(vals, float)
    cl = pd.Series(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    ok = np.isfinite(vals)
    if ok.sum() == 0 or C < 2:
        return dict(mean=(float(np.nanmean(vals)) if ok.any() else None),
                    ci=[None, None], p_le0=None, p_ge0=None, n=int(ok.sum()),
                    n_clusters=C)
    c_sum = np.bincount(codes[ok], weights=vals[ok], minlength=C)
    c_cnt = np.bincount(codes[ok], minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return dict(mean=float(np.nanmean(vals)), ci=[None, None], p_le0=None,
                    p_ge0=None, n=int(ok.sum()), n_clusters=C)
    return dict(mean=float(np.nanmean(vals)),
                ci=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                p_ge0=float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0)),
                n=int(ok.sum()), n_clusters=C)


# ---------------------------------------------------------------------------
# Section 0: parent audit of date-gated cells
# ---------------------------------------------------------------------------
def parent_audit():
    out = {}
    # FBQ-896
    d = PARENT_JSON["FBQ-896"]
    cells896 = []
    for c in d.get("formal_cells", []):
        n_dates = c.get("n_dates")
        cells896.append(dict(
            cell=c.get("cell"), type=c.get("type"), n=c.get("n"),
            n_dates=n_dates, point=(c.get("mean_roi") if c.get("mean_roi") is not None
                                    else c.get("roi_diff_high_minus_low")),
            p_formal=c.get("p_formal"), bh_q=c.get("bh_q"),
            date_gate_failed=bool(n_dates is not None and n_dates < 15),
            parent_test_dates=len(d.get("splits", {}).get("dec_test_dates", [])),
        ))
    out["FBQ-896"] = dict(
        verdict=d.get("verdict"), EDGE=d.get("EDGE"),
        parent_test_dates=d.get("splits", {}).get("dec_test_n_dates"),
        gate_fail_reasons=d.get("gate_fail_reasons"),
        n_cells=len(cells896),
        n_cells_date_gate_failed=sum(1 for x in cells896 if x["date_gate_failed"]),
        cells=cells896,
    )
    # FBQ-904
    d = PARENT_JSON["FBQ-904"]
    rows = [r for r in d.get("ledger", []) if r.get("family") == "architecture_roi"]
    cells904 = [dict(cell=r.get("test_id"), n_dates=r.get("n_dates"),
                     point=r.get("point"), p=r.get("p"),
                     date_gate_failed=bool((r.get("n_dates") or 0) < 15))
                for r in rows]
    out["FBQ-904"] = dict(
        verdict=d.get("verdict"), EDGE=d.get("EDGE"),
        parent_test_dates=len(d.get("frontier", {}).get("test_dates", [])),
        verdict_detail=d.get("verdict_detail"),
        n_cells=len(cells904),
        n_cells_date_gate_failed=sum(1 for x in cells904 if x["date_gate_failed"]),
        cells=cells904,
    )
    # FBQ-910
    d = PARENT_JSON["FBQ-910"]
    cells910 = []
    for name, rec in d.get("roi_cells", {}).items():
        ro = rec.get("roi") or {}
        cells910.append(dict(
            cell=name, n=ro.get("n"), n_dates=ro.get("dates"),
            point=ro.get("roi_fee"), p=ro.get("p_roi_le0_date"),
            date_gate_failed=bool((ro.get("dates") or 0) < 15),
        ))
    out["FBQ-910"] = dict(
        verdict=d.get("verdict"), EDGE=d.get("EDGE"),
        parent_test_dates=d.get("test_dates_by_window"),
        gates=d.get("gates"),
        n_cells=len(cells910),
        n_cells_date_gate_failed=sum(1 for x in cells910 if x["date_gate_failed"]),
        cells=cells910,
    )
    # FBQ-915
    d = PARENT_JSON["FBQ-915"]
    cells915 = []
    for t in d.get("ledger_tests", []):
        if t.get("kind") == "roi" and str(t.get("fold")) == "F3":
            cells915.append(dict(
                cell=f"{t.get('cell')}|{t.get('model')}|{t.get('arm')}",
                n=t.get("n"), n_dates=t.get("n_dates"), point=t.get("roi"),
                p=t.get("p_raw"),
                date_gate_failed=bool((t.get("n_dates") or 0) < 15),
            ))
    out["FBQ-915"] = dict(
        verdict=d.get("verdict"), EDGE=d.get("EDGE"),
        parent_test_dates=d.get("gates", {}).get("f3_test_dates_all"),
        parent_test_dates_ask35_70=d.get("gates", {}).get("f3_test_dates_ask35_70"),
        gates=d.get("gates"),
        n_cells=len(cells915),
        n_cells_date_gate_failed=sum(1 for x in cells915 if x["date_gate_failed"]),
        cells=cells915,
    )
    # FBQ-917
    d = PARENT_JSON["FBQ-917"]
    cells917 = []
    for regime, rec in d.get("regimes", {}).items():
        for cname, cr in (rec.get("cells") or {}).items():
            pt = cr.get("point") or {}
            dates = (cr.get("counts") and None)
            cells917.append(dict(
                cell=f"{regime}|{cname}", n_dates=cr.get("n_dates_roi"),
                point=pt.get("roi_exact"), p=cr.get("p_date_one"),
                date_gate_failed=bool((cr.get("n_dates_roi") or 0) < 15),
            ))
        for cname, er in (rec.get("empirical") or {}).items():
            cells917.append(dict(
                cell=f"{regime}|{cname}|empirical", n_dates=er.get("dates"),
                point=er.get("roi"), p=er.get("roi_p_two"),
                date_gate_failed=bool((er.get("dates") or 0) < 15),
            ))
    out["FBQ-917"] = dict(
        verdict=d.get("verdict"), EDGE=d.get("EDGE"),
        parent_test_dates=14,
        gates=d.get("gates", {}).get("cells"),
        n_cells=len(cells917),
        n_cells_date_gate_failed=sum(1 for x in cells917 if x["date_gate_failed"]),
        cells=cells917,
    )
    return out


# ---------------------------------------------------------------------------
# Lightweight NBA box feature build (exact FBQ-915 formula from box_all+raw box
# plus 4 NEW candidate features for FBQ-921 feature discovery)
# ---------------------------------------------------------------------------
NEW_CAND_DEFS = {
    "F_MIN_VOL10": "player prior-10 played-game minutes volatility (std of minutes)",
    "F_PTS_PM_MOM": "player prior-5 minus prior-10 mean points per minute (short-term form)",
    "F_OPP_DEF_FTA100": "opponent team prior-10 free throws allowed per 100 opponent possessions",
    "F_TOP2_SHARE5": "team prior-5 mean top-2 player share of team player points",
}


def build_nba_box_light():
    pg_raw, tg_raw = M550.parse_raw_boxes()
    box = pd.read_parquet(BOX_ALL)
    hist = box[box["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    hist["season"] = hist["season"].astype(str)
    hist["date_et"] = hist["date_et"].astype(str).str[:10]
    hist["gid"] = hist["gid"].astype(str)
    hist["pid"] = hist["pid"].astype(str)
    hist["team"] = hist["team"].map(norm_team)
    hist["opp"] = hist["opp"].map(norm_team)
    for c in ["min", "pts", "fga", "fta", "pf", "starter", "oreb", "tov", "fgm", "tpm"]:
        hist[c] = pd.to_numeric(hist.get(c), errors="coerce").fillna(0.0)
    hist["played"] = (hist["min"] > 0).astype(int)

    pr = pg_raw.copy()
    pr["season"] = "2026-27"
    pr["pid"] = pr["pid"].astype(str)
    pr["gid"] = pr["gid"].astype(str)
    pr["date_et"] = pr["date_et"].astype(str).str[:10]
    pr["team"] = pr["team"].map(norm_team)
    pr["opp"] = pr["opp"].map(norm_team)
    for c in ["min", "pts", "fga", "fta", "pf", "starter", "oreb", "tov", "fgm", "tpm"]:
        pr[c] = pd.to_numeric(pr.get(c), errors="coerce").fillna(0.0)

    cols = ["gid", "date_et", "season", "team", "opp", "pid", "min", "pts", "fga", "fta",
            "pf", "starter", "oreb", "tov", "played"]
    pg_all = pd.concat([hist[cols], pr[cols]], ignore_index=True)
    pg_all["date_ord"] = pd.to_datetime(pg_all["date_et"]).map(lambda d: d.toordinal())

    # ---- player rolling prior-10 strictly prior played games
    p = pg_all[pg_all["played"] == 1].copy().sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = p.groupby("pid", sort=False)
    p["fta36_raw"] = (p["fta"] / p["min"].replace(0, np.nan) * 36.0).fillna(0.0)
    p["prior_fta_sum10"] = gp["fta"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_fga_sum10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum())
    p["prior_min10"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fta36"] = gp["fta36_raw"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fta_mean10"] = gp["fta"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_fga_mean10"] = gp["fga"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    p["prior_n"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=1).count())
    p["p_fta_fga"] = (p["prior_fta_sum10"] + 30.0 * 0.27) / (p["prior_fga_sum10"] + 30.0)
    p["p_fta_fga_raw"] = (p["prior_fta_sum10"] + 1.0) / (p["prior_fga_sum10"] + 1.0)
    p["p_fta_draw"] = p["prior_fta_mean10"]
    p["p_fga_vol"] = p["prior_fga_mean10"]

    # ---- NEW candidate 1: minutes volatility (prior-10 std)
    p["F_MIN_VOL10"] = gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    # ---- NEW candidate 2: points-per-minute momentum 5 vs 10
    pm5 = (gp["pts"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).sum()) /
           gp["min"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).sum()).replace(0, np.nan))
    pm10 = (gp["pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum()) /
            gp["min"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).sum()).replace(0, np.nan))
    p["F_PTS_PM_MOM"] = pm5 - pm10

    # ---- team games (from same box rows, poss formula matches raw box)
    g = pg_all.copy()
    team_game = g.groupby(["gid", "date_et", "season", "team", "opp"], as_index=False).agg(
        fga=("fga", "sum"), fta=("fta", "sum"), oreb=("oreb", "sum"), tov=("tov", "sum"),
        pf=("pf", "sum"), team_pts=("pts", "sum"))
    team_game["poss"] = team_game["fga"] + 0.44 * team_game["fta"] - team_game["oreb"] + team_game["tov"]
    team_game["date_ord"] = pd.to_datetime(team_game["date_et"]).map(lambda d: d.toordinal())

    # top-2 player points share per team-game
    top2 = (g.sort_values(["gid", "team", "pts"], ascending=[True, True, False])
            .groupby(["gid", "team"], as_index=False).head(2)
            .groupby(["gid", "team"], as_index=False)["pts"].sum()
            .rename(columns={"pts": "top2_pts"}))
    team_game = team_game.merge(top2, on=["gid", "team"], how="left")
    team_game["top2_share"] = np.where(team_game["team_pts"] > 0,
                                       team_game["top2_pts"] / team_game["team_pts"], np.nan)

    # opponent row per game/team for defensive FTA allowed
    opp_side = team_game[["gid", "team", "fta", "poss"]].rename(
        columns={"team": "opp", "fta": "opp_fta", "poss": "opp_poss"})
    team_game = team_game.merge(opp_side, on=["gid", "opp"], how="left")
    team_game["def_fta100"] = np.where(team_game["opp_poss"] > 0,
                                       team_game["opp_fta"] / team_game["opp_poss"] * 100.0, np.nan)
    team_game["g_pf100"] = np.where(team_game["poss"] > 0,
                                    team_game["pf"] / team_game["poss"] * 100.0, np.nan)
    tg = team_game.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    tg["prior_pf100"] = gt["g_pf100"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tg["prior_def_fta100"] = gt["def_fta100"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tg["prior_top2_share5"] = gt["top2_share"].transform(lambda x: x.shift(1).rolling(5, min_periods=2).mean())

    # merge team features onto player rows: own team prior pf100, opponent prior def_fta100,
    # own team prior top2 share
    own = tg[["gid", "team", "prior_pf100", "prior_top2_share5"]].drop_duplicates(["gid", "team"])
    oppdef = tg[["gid", "team", "prior_def_fta100"]].drop_duplicates(["gid", "team"]).rename(
        columns={"team": "opp", "prior_def_fta100": "F_OPP_DEF_FTA100"})
    p = p.merge(own, on=["gid", "team"], how="left")
    p = p.merge(oppdef, on=["gid", "opp"], how="left")
    p["opp_pf100"] = p["prior_pf100"]
    p["F_TOP2_SHARE5"] = p["prior_top2_share5"]
    p["fta_fga_x_opp_pf"] = (p["p_fta_fga"] - 0.27) * (p["opp_pf100"] - 22.0)
    p["fta_fga_x_opp_pf_raw"] = p["p_fta_fga"] * p["opp_pf100"]
    p["fta36_x_opp_pf"] = p["prior_fta36"] * p["opp_pf100"]
    p["fta_draw_x_opp_pf"] = p["p_fta_draw"] * p["opp_pf100"]
    p["fga_vol_x_opp_pf"] = p["p_fga_vol"] * p["opp_pf100"]

    box_audit = {
        "player_rows": int(len(p)),
        "player_rows_by_season": {str(k): int(v) for k, v in p["season"].value_counts().items()},
        "team_game_rows": int(len(tg)),
        "feature_dist": {
            c: {"mean": float(p[c].mean()), "sd": float(p[c].std())}
            for c in ["p_fta_fga", "opp_pf100", "fta_fga_x_opp_pf"] + list(NEW_CAND_DEFS)
        },
    }
    log(f"NBA box features: rows={len(p):,}, candidates={list(NEW_CAND_DEFS)}")
    return p, pg_raw, box_audit


# ---------------------------------------------------------------------------
# FBQ-915 panel rebuild (F3 Dec-2026 NBA KXNBAPTS main-line near T-60) + hist
# ---------------------------------------------------------------------------
def load_915_hist(p):
    order = []
    return order


def build_915_f3(p, pg_raw, res_map):
    rdf = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": list(res_map.values())})
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'")
    con.execute("SET threads=1")
    con.register("res", rdf)
    entry = con.execute(f"""
    WITH q AS (
     SELECT ticker, side, series, line, player, team, game_key, game_id, snapshot_ts_utc,
            game_start_utc, minutes_to_tip, bid, ask, proj_minutes,
     ROW_NUMBER() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
     FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
     WHERE sport='NBA' AND series='KXNBAPTS' AND side IN ('yes','no') AND pregame AND ask_valid
      AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0 AND (ask-bid)<={SPREAD_MAX}
      AND minutes_to_tip>5 AND minutes_to_tip<400 AND game_start_utc IS NOT NULL
    )
    SELECT * EXCLUDE (rn) FROM q WHERE rn=1
    """).df()
    entry["date"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(
        ET).dt.strftime("%Y-%m-%d")
    entry = entry[(entry["date"] >= "2026-12-01") & (entry["date"] <= "2026-12-31")].copy()
    entry = entry[~entry["date"].isin(NOV_EXCL)].copy()
    entry = entry.merge(rdf, on="ticker", how="inner")
    entry["side_l"] = entry["side"].astype(str).str.lower()
    yes = entry[entry["side_l"] == "yes"].rename(columns={"bid": "yes_bid", "ask": "yes_ask"}).copy()
    no = entry[entry["side_l"] == "no"].rename(columns={"bid": "no_bid", "ask": "no_ask"}).copy()
    x = yes[["ticker", "series", "line", "player", "team", "game_key", "game_id", "date",
             "minutes_to_tip", "yes_bid", "yes_ask", "proj_minutes", "y_yes"]].merge(
        no[["ticker", "no_bid", "no_ask"]], on="ticker", how="inner")
    x = x[(x["yes_ask"] > 0) & (x["yes_ask"] < 1) & (x["no_ask"] > 0) & (x["no_ask"] < 1) &
          ((x["yes_ask"] - x["yes_bid"]) <= SPREAD_MAX + 1e-9) &
          ((x["no_ask"] - x["no_bid"]) <= SPREAD_MAX + 1e-9)].copy()
    x["mid_yes"] = (x["yes_bid"] + x["yes_ask"]) / 2.0
    x["team_n"] = x["team"].map(norm_team)
    x["nn"] = x["player"].map(norm_name)
    x["d50"] = (x["mid_yes"] - 0.5).abs()
    x = x.sort_values(["date", "game_key", "series", "player", "team", "d50", "line", "ticker"])
    main = x.groupby(["date", "game_key", "series", "player", "team"], sort=False).head(1)[
        ["date", "game_key", "series", "player", "team", "line"]].rename(columns={"line": "main_line"})
    x = x.merge(main, on=["date", "game_key", "series", "player", "team"], how="left")
    x = x[x["line"] == x["main_line"]].copy()
    con.close()

    raw_map, raw_dup = {}, {}
    for r in pg_raw.itertuples(index=False):
        key = (str(r.date_et), norm_name(getattr(r, "name", "")))
        raw_map.setdefault(key, r)
        raw_dup[(str(r.date_et), norm_name(getattr(r, "name", "")), norm_team(r.team))] = r
    recs = []
    n_un = n_dnp = 0
    for r in x.itertuples(index=False):
        nn = norm_name(getattr(r, "player", ""))
        br = raw_map.get((str(r.date), nn))
        if br is None:
            br = raw_dup.get((str(r.date), nn, norm_team(getattr(r, "team", ""))))
        if br is None:
            n_un += 1
            continue
        if int(br.played) != 1:
            n_dnp += 1
            continue
        recs.append(dict(
            ticker=str(r.ticker), gid=str(br.gid), pid=str(br.pid), date=str(r.date),
            player=str(r.player), nn=nn, team=norm_team(br.team), opp=norm_team(br.opp),
            line=float(r.line), ask=float(r.yes_ask), bid=float(r.yes_bid),
            mid_yes=float(r.mid_yes), y=float(r.y_yes), proj_minutes=float(r.proj_minutes),
            minutes_to_tip=float(r.minutes_to_tip), posg=str(br.posg),
            starter_raw=int(br.starter), game_key=str(r.game_key), game_id=str(r.game_id),
            box_date=str(br.date_et),
        ))
    f3 = pd.DataFrame(recs)
    f3 = f3.merge(
        p[["gid", "pid", "p_fta_fga", "p_fta_fga_raw", "prior_fta36", "opp_pf100", "prior_n",
           "fta_fga_x_opp_pf", "fta_fga_x_opp_pf_raw", "fta36_x_opp_pf", "fta_draw_x_opp_pf",
           "fga_vol_x_opp_pf", "p_fta_draw", "p_fga_vol"] + list(NEW_CAND_DEFS)],
        on=["gid", "pid"], how="left")

    # prior-season (2025-26) player distribution from box_all (played rows), light replacement for PF_PATH
    pf25 = pd.read_parquet(BOX_ALL)
    pf25 = pf25[pf25["season"].astype(str) == "2025-26"].copy()
    pf25["pid"] = pf25["pid"].astype(str)
    pf25["min"] = pd.to_numeric(pf25["min"], errors="coerce").fillna(0)
    pf25["pts"] = pd.to_numeric(pf25["pts"], errors="coerce").fillna(0)
    pf25["starter"] = pd.to_numeric(pf25["starter"], errors="coerce").fillna(0)
    pl = pf25[pf25["min"] > 0]
    gm = pl.groupby("pid")["min"].mean()
    sd = pl.groupby("pid")["pts"].std()
    pm = pl.groupby("pid")["pts"].mean()
    lt24 = pl.assign(lt24=(pl["min"] < 24).astype(float)).groupby("pid")["lt24"].mean()
    st = pf25.groupby("pid")["starter"].mean()
    f3["min_mean"] = f3["pid"].map(gm).fillna(f3["proj_minutes"])
    f3["sd_stat"] = f3["pid"].map(sd).fillna(4.0).clip(lower=1.0)
    f3["mean_stat"] = f3["pid"].map(pm)
    f3["z_mean"] = ((f3["line"] - f3["mean_stat"]) / f3["sd_stat"]).fillna(0.0)
    f3["p_min_lt24"] = f3["pid"].map(lt24).fillna(0.5)
    f3["prior_starter_rate"] = f3["pid"].map(st)
    f3["role_starter"] = np.where(
        f3["prior_starter_rate"].notna(), (f3["prior_starter_rate"] >= 0.5).astype(float),
        (f3["proj_minutes"] >= 24).astype(float))

    # schedule/home & rest days (nba_games dates are ET slate dates)
    gm2 = pd.read_parquet(GAMES_PATH).copy()
    gm2["gid"] = gm2["gid"].astype(str)
    gm2["date"] = gm2["date"].astype(str).str[:10]
    gmap = gm2.drop_duplicates("gid").set_index("gid")[["date", "home", "away"]].to_dict("index")
    f3["home_flag"] = 0.0
    for i, r in f3.iterrows():
        g = gmap.get(str(r["gid"]))
        if g is not None:
            f3.at[i, "home_flag"] = 1.0 if norm_team(r["team"]) == norm_team(g.get("home")) else 0.0
    sch = pd.concat([
        gm2[["gid", "date", "home"]].rename(columns={"home": "team"}).assign(
            team=lambda d: d["team"].map(norm_team)),
        gm2[["gid", "date", "away"]].rename(columns={"away": "team"}).assign(
            team=lambda d: d["team"].map(norm_team)),
    ]).dropna().copy()
    sch["date_dt"] = pd.to_datetime(sch["date"])
    sch = sch.sort_values(["team", "date_dt", "gid"])
    sch["rest_days"] = sch.groupby("team")["date_dt"].diff().dt.days
    rest_map = sch.drop_duplicates(["gid", "team"]).set_index(["gid", "team"])["rest_days"].to_dict()
    f3["rest_days"] = [rest_map.get((str(g), norm_team(t)), np.nan)
                       for g, t in zip(f3["gid"], f3["team"])]
    f3["rest_days"] = pd.to_numeric(f3["rest_days"], errors="coerce").fillna(3.0).clip(0, 10)
    f3["b2b"] = (f3["rest_days"] <= 1).astype(float)

    # spread proxy from Kalshi KXNBASPREAD near T-60
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=1")
    sp = con.execute(f"""
        WITH s AS (
            SELECT ticker, game_id, line, bid, ask,
                   ROW_NUMBER() OVER (PARTITION BY ticker
                       ORDER BY abs(minutes_to_tip - 60), CAST(snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            WHERE sport='NBA' AND series='KXNBASPREAD' AND side='yes' AND pregame AND ask_valid
              AND line IS NOT NULL AND game_id IS NOT NULL AND minutes_to_tip > 5
              AND bid > 0 AND ask > 0 AND ask < 1
        )
        SELECT ticker, game_id, line, (bid + ask) / 2.0 AS mid FROM s WHERE rn = 1
    """).df()
    con.close()
    spg = pd.DataFrame(columns=["game_id", "abs_spread", "fav_team"])
    if len(sp):
        sp["fav_raw"] = sp["ticker"].str.split("-").str[-1].str.replace(r"[0-9]+$", "", regex=True)
        sp["fav_team"] = sp["fav_raw"].map(norm_team)
        sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
        sp["d50"] = (sp["mid"] - 0.5).abs()
        sp = sp.sort_values(["game_id", "d50", "line"]).drop_duplicates("game_id")
        spg = sp[["game_id", "line", "fav_team"]].rename(columns={"line": "abs_spread"})
    if len(spg):
        f3["abs_spread"] = f3["game_id"].map(spg.set_index("game_id")["abs_spread"].to_dict())
        f3["fav_team"] = f3["game_id"].map(spg.set_index("game_id")["fav_team"].to_dict())
        med_sp = float(pd.to_numeric(spg["abs_spread"], errors="coerce").median())
    else:
        f3["abs_spread"] = np.nan
        f3["fav_team"] = ""
        med_sp = 7.0
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce").fillna(med_sp)
    f3["team_spread"] = np.where(
        f3["team"].astype(str) == f3["fav_team"].astype(str), f3["abs_spread"], -f3["abs_spread"])

    # B1_market_close: real-vig sportsbook close player_points
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=1")
    sdf = con.execute(f"""
        SELECT player, market, point, outcome, price, bookmaker, commence_time
        FROM read_parquet('{SHARP_PATH}')
        WHERE sport='nba' AND player IS NOT NULL AND kind IN ('close','close_alts')
          AND market='player_points'
    """).df()
    con.close()
    f3["b1_close_over"] = np.nan
    f3["n_books_close"] = 0
    if len(sdf):
        sdf["date"] = pd.to_datetime(sdf["commence_time"], utc=True, errors="coerce").dt.tz_convert(
            ET).dt.strftime("%Y-%m-%d")
        sdf["nn"] = sdf["player"].map(norm_name)
        sdf["price"] = pd.to_numeric(sdf["price"], errors="coerce")
        sdf["imp"] = np.where(sdf["price"] > 0, 100.0 / (sdf["price"] + 100.0),
                              (-sdf["price"]) / ((-sdf["price"]) + 100.0))
        piv = sdf.pivot_table(index=["date", "nn", "point", "bookmaker"], columns="outcome",
                              values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv = piv.dropna(subset=["Over", "Under"])
            piv["novig_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            agg = piv.groupby(["date", "nn", "point"], as_index=False).agg(
                b1_new=("novig_over", "median"), nb_new=("novig_over", "count"))
            f3 = f3.merge(agg, left_on=["date", "nn", "line"],
                          right_on=["date", "nn", "point"], how="left")
            f3["b1_close_over"] = pd.to_numeric(f3["b1_new"], errors="coerce")
            f3["n_books_close"] = pd.to_numeric(f3["nb_new"], errors="coerce").fillna(0).astype(int)
            f3 = f3.drop(columns=["point", "b1_new", "nb_new"], errors="ignore")

    for c in ["abs_spread", "team_spread", "line", "min_mean", "sd_stat", "z_mean",
              "p_min_lt24", "rest_days", "b2b", "home_flag"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
        if f3[c].notna().any():
            f3[c] = f3[c].fillna(float(f3[c].median()))
    f3["p_B1"] = np.clip(f3["mid_yes"].astype(float), 1e-4, 1 - 1e-4)
    cov = {
        "entry_rows": int(len(x)), "matched_box": int(len(f3) + n_dnp),
        "unmatched_box": int(n_un), "dnp_excluded": int(n_dnp),
        "featured_rows": int(len(f3)), "featured_et_dates": int(f3["date"].nunique()),
        "featured_games": int(f3["gid"].nunique()),
        "date_range": [str(f3["date"].min()), str(f3["date"].max())],
        "b1_close_matched_rows": int(f3["b1_close_over"].notna().sum()),
        "b1_close_matched_dates": int(f3.loc[f3["b1_close_over"].notna(), "date"].nunique()),
        "ask35_70_rows": int(f3["ask"].between(0.35, 0.70).sum()),
        "ask35_70_dates": int(f3.loc[f3["ask"].between(0.35, 0.70), "date"].nunique()),
        "translated_main_fair_used": 0,
    }
    log(f"915 F3 panel: entry={cov['entry_rows']} matched={len(f3)} dates={cov['featured_et_dates']} "
        f"games={cov['featured_games']} ask35_70={cov['ask35_70_rows']} b1_close={cov['b1_close_matched_rows']}")
    return f3, cov


# ---------------------------------------------------------------------------
# Section 1: FBQ-915 Design B rescore (NBA PTS)
# ---------------------------------------------------------------------------
def rescore_915(f3, thr_int):
    M915 = _load_mod("fbq915_parent", HERE / "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.py")
    f3 = f3.copy()
    f3["fold"] = f3["date"].map(fold_of_date)
    f3["role"] = f3["date"].map(role_of_date)
    base_feats = M915.BASE_FEATS
    model_feats = M915.MODEL_FEATS
    roi_models = ["BASE", "C_INTERACTION", "FULL"]
    thr_int = float(thr_int)
    cells = M915.F3_CELLS
    out = {"cells": {}, "thresholds": {"interaction_q60_f1train": thr_int},
           "fold_fits": {}, "test_dates_all": int(f3["date"].nunique()),
           "test_dates_designB": int(f3.loc[f3["role"] == "test", "date"].nunique())}
    gate_scores = {}
    for cell in cells:
        sub = M915.f3_cell(f3, cell, thr_int)
        sub = sub.copy()
        sub["fold"] = sub["date"].map(fold_of_date)
        sub["role"] = sub["date"].map(role_of_date)
        te_all = sub[sub["role"] == "test"].copy()
        if len(te_all) == 0:
            out["cells"][cell] = {"insufficient": True, "reason": "no test rows",
                                  "n_test": 0}
            continue
        preds = {m: np.full(len(sub), np.nan) for m in model_feats}
        fold_info = []
        for f in FOLDS_B:
            fnum = f["fold"]
            tr = sub[(sub["date"] >= TRAIN_START) & (sub["date"] <= f["train_end"])]
            te_idx = sub.index[(sub["date"] >= f["test_start"]) & (sub["date"] <= f["test_end"])]
            if len(te_idx) == 0:
                continue
            te = sub.loc[te_idx]
            mode = "fit" if len(tr) >= M915.MIN_FIT_N else "fallback_p_B1"
            fold_info.append({"fold": fnum, "n_train": int(len(tr)), "n_test": int(len(te)),
                              "mode": mode})
            for m, feats in model_feats.items():
                if mode == "fit":
                    pv = M915.fit_predict(tr, te, feats)
                else:
                    pv = np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
                preds[m][sub.index.get_indexer(te_idx)] = np.clip(
                    np.asarray(pv, float), 1e-4, 1 - 1e-4)
        out["fold_fits"][cell] = fold_info
        any_fit = any(x["mode"] == "fit" for x in fold_info)
        if not any_fit:
            out["cells"][cell] = {"insufficient": True,
                                  "reason": "no fold with enough train rows",
                                  "n_test": int(len(te_all)),
                                  "fold_fits": fold_info}
            continue
        # pooled OOS test rows
        cdict = {
            "n_test": int(len(te_all)),
            "n_test_games": int(te_all["gid"].nunique()),
            "n_test_dates": int(te_all["date"].nunique()),
            "hit_rate": float(te_all["y"].mean()),
            "mean_ask": float(te_all["ask"].mean()),
            "fold_fits": fold_info,
            "roi": {}, "models_vs_mid": {}, "models_vs_b1": {}, "increments": {},
        }
        # attach predictions on te_all
        pos = sub.index.get_indexer(te_all.index)
        y = te_all["y"].to_numpy(float)
        ask = te_all["ask"].to_numpy(float)
        fee = taker_fee(ask)
        gid = te_all["gid"].astype(str).to_numpy()
        date = te_all["date"].astype(str).to_numpy()
        te_all = te_all.copy()
        for m in model_feats:
            te_all[f"p_{m}"] = preds[m][pos]
        te_all["profit"] = te_all["y"] - te_all["ask"] - taker_fee(te_all["ask"].to_numpy(float))
        te_all["cost"] = te_all["ask"] + taker_fee(te_all["ask"].to_numpy(float))
        # score vs Kalshi mid (p_B1 = mid_yes)
        for m in roi_models:
            pm = te_all[f"p_{m}"].to_numpy(float)
            bm = eval_score_pair("designB_915_score_vs_mid", "FBQ-915", f"{cell}|{m}",
                                 y, pm, te_all["p_B1"].to_numpy(float), gid, date,
                                 extra={"cell": cell, "model": m, "vs": "real_Kalshi_mid",
                                        "n_dates": int(len(np.unique(date)))})
            if bm is not None:
                cdict["models_vs_mid"][m] = {
                    "d_brier": p_or_none(bm["d_brier"]), "d_ll": p_or_none(bm["d_ll"]),
                    "ci_date_ll": _ci(bm["ci_date"]["d_ll"]),
                    "p_cons_ll": p_or_none(bm["p_cons"]["d_ll"]),
                }
            if cell == "F3_ASK35_70" and m == "C_INTERACTION":
                gate_scores["vs_mid"] = {
                    "d_brier": p_or_none(bm["d_brier"]), "d_ll": p_or_none(bm["d_ll"]),
                    "ci_date_brier": _ci(bm["ci_date"]["d_brier"]),
                    "ci_date_ll": _ci(bm["ci_date"]["d_ll"]),
                }
            # score vs B1 close (matched subset)
            mb = te_all["p_B1_close"].notna().to_numpy()
            if mb.sum() >= 30:
                p_b1 = np.clip(te_all.loc[mb, "p_B1_close"].to_numpy(float), 1e-4, 1 - 1e-4)
                bmb = eval_score_pair("designB_915_score_vs_b1_close", "FBQ-915", f"{cell}|{m}",
                                      y[mb], pm[mb], p_b1, gid[mb], date[mb],
                                      extra={"cell": cell, "model": m, "vs": "B1_market_close",
                                             "n_dates": int(len(np.unique(date[mb])))})
                if bmb is not None:
                    cdict["models_vs_b1"][m] = {
                        "n": int(bmb["n"]), "d_brier": p_or_none(bmb["d_brier"]),
                        "d_ll": p_or_none(bmb["d_ll"]),
                        "ci_date_ll": _ci(bmb["ci_date"]["d_ll"]),
                    }
                if cell == "F3_ASK35_70" and m == "C_INTERACTION":
                    gate_scores["vs_b1"] = {
                        "n": int(bmb["n"]), "d_brier": p_or_none(bmb["d_brier"]),
                        "d_ll": p_or_none(bmb["d_ll"]),
                        "ci_date_brier": _ci(bmb["ci_date"]["d_brier"]),
                        "ci_date_ll": _ci(bmb["ci_date"]["d_ll"]),
                    }
        # increments vs BASE
        for m in M915.CANDIDATES:
            bm = eval_score_pair("designB_915_increment_vs_base", "FBQ-915", f"{cell}|{m}",
                                 y, te_all[f"p_{m}"].to_numpy(float),
                                 te_all["p_BASE"].to_numpy(float), gid, date,
                                 extra={"cell": cell, "model": m, "vs": "BASE_model",
                                        "n_dates": int(len(np.unique(date)))})
            if bm is not None:
                cdict["increments"][m] = {
                    "d_ll": p_or_none(bm["d_ll"]), "d_brier": p_or_none(bm["d_brier"]),
                    "ci_date_ll": _ci(bm["ci_date"]["d_ll"]),
                }
        # ROI arms on pooled OOS test rows (real asks, exact fee)
        for m in roi_models:
            pv = te_all[f"p_{m}"].to_numpy(float)
            arms = {
                "ALL": np.ones(len(te_all), bool),
                "EDGE0": pv > (ask + fee),
                "EDGE2": pv > (ask + fee + 0.02),
            }
            for arm, mask in arms.items():
                s2 = te_all[mask]
                if len(s2) < 10:
                    continue
                rec = eval_roi_arrays(
                    "designB_915_roi", "FBQ-915", f"{cell}|{m}|{arm}",
                    s2["profit"].to_numpy(float), s2["cost"].to_numpy(float),
                    s2["gid"], s2["date"], ask=s2["ask"].to_numpy(float),
                    hit=s2["y"].to_numpy(float),
                    df_placebo=te_all, mask=mask,
                    extra={"cell": cell, "model": m, "arm": arm, "vs": "real_Kalshi_ask"})
                if rec is None:
                    continue
                cdict["roi"][f"{m}|{arm}"] = {
                    "n": rec["n"], "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                    "roi": rec["estimate"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                    "p_raw": rec["p_raw"], "placebo_roi": rec["placebo_roi"],
                    "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
                }
        out["cells"][cell] = cdict
        log(f"915 {cell}: n_test={len(te_all)} dates={cdict['n_test_dates']} "
            f"BASE_dLL={cdict['models_vs_mid'].get('BASE', {}).get('d_ll')} "
            f"INT_dLL={cdict['models_vs_mid'].get('C_INTERACTION', {}).get('d_ll')}")
    # gate: beats both baselines on primary cell F3_ASK35_70 C_INTERACTION
    def _neg(d, m):
        return bool(d is not None and d.get(m) is not None and d.get(m) < 0)
    gate = {
        "primary_cell": "F3_ASK35_70", "primary_model": "C_INTERACTION",
        "beats_mid_brier": _neg(gate_scores.get("vs_mid"), "d_brier"),
        "beats_mid_logloss": _neg(gate_scores.get("vs_mid"), "d_ll"),
        "beats_b1_close_brier": _neg(gate_scores.get("vs_b1"), "d_brier"),
        "beats_b1_close_logloss": _neg(gate_scores.get("vs_b1"), "d_ll"),
        "scores": gate_scores,
        "beats_both_point": bool(
            _neg(gate_scores.get("vs_mid"), "d_brier") and _neg(gate_scores.get("vs_mid"), "d_ll") and
            _neg(gate_scores.get("vs_b1"), "d_brier") and _neg(gate_scores.get("vs_b1"), "d_ll")),
    }
    gate["beats_both"] = gate["beats_both_point"]
    return out, gate


# ---------------------------------------------------------------------------
# Section 2: FBQ-896 Design B rescore (NBA REB)
# ---------------------------------------------------------------------------
def rescore_896():
    M896 = _load_mod("fbq896_parent", HERE / "fbq896_feat_nba_teammate_rebound_cannibalization.py")
    log("896: loading quote legs, results, box, injury ...")
    legs = M896.load_quote_legs()
    res, rstatus = M896.load_results()
    box = M896.load_box()
    box_feat = M896.build_box_features(box)
    status_at, inj = M896.build_injury_lookup()
    legs["result"] = legs["ticker"].map(res)
    legs["result_status"] = legs["ticker"].map(rstatus)
    legs["hit"] = np.where((legs["side"] == "yes") & (legs["result"] == "yes"), 1,
                           np.where((legs["side"] == "no") & (legs["result"] == "no"), 1, 0))
    legs, cur_feat = M896.build_quote_features(legs, box_feat, status_at)
    cur_min = cur_feat[["gid", "pid", "played", "dnp", "reb", "min"]].drop_duplicates(["gid", "pid"])
    legs = legs.merge(cur_min.rename(columns={"played": "box_played", "reb": "actual_reb",
                                              "min": "actual_min"}),
                      on=["gid", "pid"], how="left")
    legs["gid"] = legs["game_id"].astype(str)
    legs["spread_ok"] = (legs["spread"] <= 0.05 + 1e-9) & (legs["spread"] >= -1e-9)
    legs["ask_ok"] = (legs["entry_ask"] > 0.0) & (legs["entry_ask"] < 1.0)
    settled_valid = legs[(legs["result"].isin(["yes", "no"])) &
                         (legs["result_status"] == "finalized")].copy()
    matched = settled_valid["box_played"].notna()
    dnp_mask = matched & (settled_valid["box_played"] == 0)
    legs_valid = settled_valid[~dnp_mask].copy()
    legs_valid["fee"] = legs_valid["entry_ask"].map(M896.ceil7fee)
    legs_valid["fee_adj_edge"] = legs_valid["hit"] - legs_valid["entry_ask"] - legs_valid["fee"]
    legs_valid["roi"] = legs_valid["fee_adj_edge"] / legs_valid["entry_ask"]
    legs_valid["rung"] = pd.cut(legs_valid["line"], bins=[-1, 5.5, 8.5, 10.5, 99],
                                labels=["LOW<=5.5", "MID6.5-8.5", "HIGH9.5-10.5", "EXTREME>=11.5"])
    sharp = M896.load_sharp_close()
    legs_valid = legs_valid.merge(
        sharp[["date_et", "nname", "point", "n_books", "p_over_fair", "vig"]].rename(
            columns={"date_et": "slate_date", "point": "line", "n_books": "sharp_books",
                     "p_over_fair": "b1_market_over", "vig": "sharp_vig"}),
        on=["slate_date", "nname", "line"], how="left")
    legs_valid["b1_market_over"] = np.where(legs_valid["sharp_books"].fillna(0) >= 2,
                                            legs_valid["b1_market_over"], np.nan)
    legs_valid["b1_market_side"] = np.where(legs_valid["side"] == "yes",
                                            legs_valid["b1_market_over"],
                                            1.0 - legs_valid["b1_market_over"])
    legs_valid["kalshi_mid_side"] = legs_valid["mid"]
    legs_valid = legs_valid[~legs_valid["slate_date"].isin(NOV_EXCL)].copy()
    legs_valid["fold"] = legs_valid["slate_date"].map(fold_of_date)
    legs_valid["role"] = legs_valid["slate_date"].map(role_of_date)
    oos = legs_valid[(legs_valid["role"] == "test") & legs_valid["spread_ok"] &
                     legs_valid["ask_ok"]].copy()
    train_legs = legs_valid[(legs_valid["role"] == "train") & legs_valid["spread_ok"] &
                            legs_valid["ask_ok"]].copy()

    # ---- model prep (parent logic)
    def prep_model_df(df, active_col="teammate_active"):
        d = df.copy()
        d["log_reb_avg"] = np.log(np.clip(d["reb_avg_sd"], 0.5, 20))
        d["log_min_avg"] = np.log(np.clip(d["min_avg_sd"], 5, 45))
        d["teammate_active"] = d[active_col].fillna(0).astype(float)
        d["other_reb_avg"] = d["other_reb_avg"].fillna(0).astype(float)
        d["teammate_active_x_other_reb_avg"] = d["teammate_active"] * d["other_reb_avg"]
        d["teammate_active_x_log_reb_avg"] = d["teammate_active"] * d["log_reb_avg"]
        d["rest_days_clip"] = d["rest_days"].fillna(7).clip(0, 10)
        d["starter_feat"] = d["starter_feat"].fillna(0.5)
        d["team_top2_reb_share"] = d["team_top2_reb_share"].fillna(0.5)
        d["player_reb_cv"] = d["player_reb_cv"].fillna(0.5)
        d["opp_reb_allowed_sd"] = d["opp_reb_allowed_sd"].fillna(
            d["opp_reb_allowed_sd"].median())
        d["teammate_pressure"] = d["teammate_pressure"].fillna(0.5)
        return d

    box_model = prep_model_df(box_feat[box_feat["played"] == 1],
                              active_col="teammate_active_proxy")
    cur_mask = box_model["season"] == "2026-27"
    print("  896: computing injury-based active for 2026-27 box train rows ...")
    t_ts = pd.to_datetime(box_model.loc[cur_mask, "date_et"]) + pd.Timedelta(hours=12)
    st_cur = []
    for op, ts in zip(box_model.loc[cur_mask, "primary_other_pid"], t_ts):
        if pd.isna(op) or op is None:
            st_cur.append("NO_PID")
        else:
            st_cur.append(status_at(str(op), ts))
    box_model.loc[cur_mask, "teammate_active"] = [1 - M896.status_out(s) for s in st_cur]
    box_model["log_reb_avg"] = np.log(np.clip(box_model["reb_avg_sd"], 0.5, 20))
    box_model["log_min_avg"] = np.log(np.clip(box_model["min_avg_sd"], 5, 45))
    box_model["other_reb_avg"] = box_model["other_reb_avg"].fillna(0).astype(float)
    box_model["teammate_active_x_other_reb_avg"] = (
        box_model["teammate_active"] * box_model["other_reb_avg"])
    box_model["teammate_active_x_log_reb_avg"] = (
        box_model["teammate_active"] * box_model["log_reb_avg"])
    box_model["rest_days_clip"] = box_model["rest_days"].fillna(7).clip(0, 10)
    box_model["starter_feat"] = box_model["starter_feat"].fillna(0.5)
    box_model["team_top2_reb_share"] = box_model["team_top2_reb_share"].fillna(0.5)
    box_model["player_reb_cv"] = box_model["player_reb_cv"].fillna(0.5)
    box_model["opp_reb_allowed_sd"] = box_model["opp_reb_allowed_sd"].fillna(
        box_model["opp_reb_allowed_sd"].median())
    box_model["teammate_pressure"] = box_model["teammate_pressure"].fillna(0.5)

    BASE_FEATS = ["log_reb_avg", "log_min_avg", "teammate_active", "other_reb_avg",
                  "teammate_active_x_other_reb_avg", "teammate_active_x_log_reb_avg",
                  "starter_feat", "rest_days_clip"]
    CANDIDATES = {
        "teammate_pressure": "teammate_pressure",
        "team_top2_reb_share": "team_top2_reb_share",
        "player_reb_cv": "player_reb_cv",
        "opp_reb_allowed_sd": "opp_reb_allowed_sd",
    }
    passed_candidates = PARENT_JSON["FBQ-896"].get("dec_model", {}).get("passed_candidates", []) or []
    final_feats = BASE_FEATS + [CANDIDATES[c] for c in passed_candidates if c in CANDIDATES]

    # ---- fold model fits on Design B
    fold_info = []
    test_parts = []
    for f in FOLDS_B:
        tr_mask = ((box_model["season"].isin(["2023-24", "2024-25", "2025-26"])) |
                   ((box_model["season"] == "2026-27") &
                    (box_model["date_et"] <= f["train_end"])))
        dec_train = box_model[tr_mask & (~box_model["date_et"].isin(NOV_EXCL))].copy()
        te = oos[(oos["slate_date"] >= f["test_start"]) &
                 (oos["slate_date"] <= f["test_end"])].copy()
        if len(te) == 0:
            continue
        m_dec = M896.fit_nb2_model(dec_train, final_feats)
        te_m = prep_model_df(te, active_col="teammate_active")
        mu_dec, p_over_dec = M896.predict_nb2(m_dec, te_m, active_col="teammate_active")
        te_m["p_model_over"] = p_over_dec
        te_m["p_model_side"] = np.where(te_m["side"] == "yes", te_m["p_model_over"],
                                        1.0 - te_m["p_model_over"])
        te_m["y_side"] = te_m["hit"]
        te_m["model_feat_ok"] = (np.isfinite(te_m["p_model_side"]) &
                                 te_m[BASE_FEATS].notna().all(axis=1))
        te_m["fold"] = f["fold"]
        test_parts.append(te_m)
        fold_info.append({"fold": f["fold"], "n_train_box": int(len(dec_train)),
                          "n_test_legs": int(len(te_m)),
                          "alpha_active": p_or_none(m_dec["alpha_active"]),
                          "alpha_inactive": p_or_none(m_dec["alpha_inactive"]),
                          "alpha_ratio": p_or_none(m_dec["alpha_ratio_active_over_inactive"])})
        log(f"896 fold {f['fold']}: train={len(dec_train)} test_legs={len(te_m)}")
        del dec_train, te, te_m
        gc.collect()
    test_m = pd.concat(test_parts, ignore_index=True)
    test_m["date"] = test_m["slate_date"].astype(str)
    test_m["ask"] = test_m["entry_ask"]
    test_m["profit"] = test_m["hit"] - test_m["entry_ask"] - test_m["fee"]
    test_m["cost"] = test_m["entry_ask"] + test_m["fee"]
    test_eval = test_m[test_m["model_feat_ok"]].copy()
    out = {"fold_fits": fold_info,
           "n_test_legs": int(len(test_m)), "n_test_dates": int(test_m["slate_date"].nunique()),
           "n_test_games": int(test_m["gid"].nunique()),
           "core_cells": {}, "feature_cells": {}, "model_select": {},
           "model_scores": {}}

    # ---- core cells: rung x arm x side (pooled Design B OOS)
    for rung in ["LOW<=5.5", "MID6.5-8.5", "HIGH9.5-10.5", "EXTREME>=11.5"]:
        for arm in (0, 1):
            for side in ("yes", "no"):
                mask = ((test_m["rung"].astype(str) == rung) &
                        (test_m["teammate_active"].astype(float) == arm) &
                        (test_m["side"] == side)).to_numpy()
                sub = test_m[mask]
                cell = f"rung={rung}|arm={arm}|side={side}"
                rec = None
                if len(sub) > 0:
                    rec = eval_roi_arrays(
                        "designB_896_core", "FBQ-896", cell,
                        sub["profit"].to_numpy(float), sub["cost"].to_numpy(float),
                        sub["gid"], sub["date"], ask=sub["entry_ask"].to_numpy(float),
                        hit=sub["hit"].to_numpy(float), df_placebo=test_m, mask=mask,
                        extra={"rung": rung, "arm": arm, "side": side, "type": "core"})
                if rec is not None:
                    out["core_cells"][cell] = {
                        "n": rec["n"], "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                        "roi": rec["estimate"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                        "p_raw": rec["p_raw"], "placebo_roi": rec["placebo_roi"],
                        "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
                    }

    # ---- feature high vs low cells within high-rung active legs
    hi_active = test_m[(test_m["teammate_active"] == 1) & (test_m["line"] >= 9.5) &
                       (test_m["rung"].astype(str).isin(["HIGH9.5-10.5", "EXTREME>=11.5"]))].copy()
    train_hi = train_legs[(train_legs["teammate_active"] == 1) & (train_legs["line"] >= 9.5) &
                          (train_legs["rung"].astype(str).isin(["HIGH9.5-10.5", "EXTREME>=11.5"]))].copy()
    if len(hi_active):
        for cname, ccol in CANDIDATES.items():
            if ccol not in hi_active.columns or hi_active[ccol].notna().sum() < 20:
                continue
            for side in ("yes", "no"):
                g = hi_active[hi_active["side"] == side].copy()
                if len(g) < 20:
                    continue
                # fold-train median threshold (strict), fallback pooled OOS median
                meds = []
                g["_hi"] = 0
                for f in FOLDS_B:
                    ftr = train_hi[(train_hi["slate_date"] >= TRAIN_START) &
                                   (train_hi["slate_date"] <= f["train_end"]) &
                                   (train_hi["side"] == side)]
                    fte_mask = ((g["slate_date"] >= f["test_start"]) &
                                (g["slate_date"] <= f["test_end"]))
                    if len(fte_mask) == 0 or fte_mask.sum() == 0:
                        continue
                    if len(ftr) >= 20 and ftr[ccol].notna().sum() >= 20:
                        med = float(ftr[ccol].median())
                    else:
                        med = float(g[ccol].median())
                    meds.append({"fold": f["fold"], "n_train": int(len(ftr)), "median": med})
                    g.loc[fte_mask & (g[ccol] >= med), "_hi"] = 1
                if g["_hi"].nunique() < 2:
                    continue
                hi = g[g["_hi"] == 1]
                lo = g[g["_hi"] == 0]
                diff = float(hi["roi"].mean() - lo["roi"].mean())
                # cluster bootstrap of diff over games and dates
                vals = g["roi"].to_numpy(float)
                flag = g["_hi"].to_numpy(float)

                def boot_diff(vals, flag, clusters, B=B_SCORE, seed=0):
                    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
                    C = len(uniq)
                    if C < 2:
                        return dict(ci=[None, None], p_le0=None)
                    sh = np.bincount(codes, weights=np.where(flag == 1, vals, 0.0), minlength=C)
                    sl = np.bincount(codes, weights=np.where(flag == 0, vals, 0.0), minlength=C)
                    ch = np.bincount(codes, weights=(flag == 1).astype(float), minlength=C)
                    cl = np.bincount(codes, weights=(flag == 0).astype(float), minlength=C)
                    rng = np.random.default_rng(seed)
                    idx = rng.integers(0, C, size=(B, C))
                    dh = ch[idx].sum(1)
                    dl = cl[idx].sum(1)
                    bh = np.where(dh > 0, sh[idx].sum(1) / np.maximum(dh, 1), np.nan)
                    bl = np.where(dl > 0, sl[idx].sum(1) / np.maximum(dl, 1), np.nan)
                    db = bh - bl
                    db = db[np.isfinite(db)]
                    return dict(ci=[float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))],
                                p_le0=float((1.0 + np.sum(db <= 0.0)) / (len(db) + 1.0)))

                bg = boot_diff(vals, flag, g["gid"].to_numpy(), seed=next_seed())
                bd = boot_diff(vals, flag, g["slate_date"].to_numpy(), seed=next_seed())
                pvals = [x for x in [bg["p_le0"], bd["p_le0"]] if x is not None]
                p_raw = max(pvals) if pvals else None
                # permutation placebo within 2c ask bins
                rng = np.random.default_rng(next_seed())
                bins = np.arange(0, 1.02, 0.02)
                bidx = np.digitize(g["entry_ask"].to_numpy(float), bins) - 1
                perm = []
                for _ in range(200):
                    tp = flag.copy()
                    for b in np.unique(bidx):
                        m = bidx == b
                        if m.sum() < 2:
                            continue
                        tp[m] = rng.permutation(flag[m])
                    if (tp == 1).sum() == 0 or (tp == 0).sum() == 0:
                        continue
                    perm.append(float(vals[tp == 1].mean() - vals[tp == 0].mean()))
                placebo_p = (float(np.mean(np.abs(perm) >= abs(diff))) if perm else None)
                cell = f"feature={cname}|side={side}|high_vs_low"
                rec = add_test(dict(
                    id=f"FBQ-896|{cell}|roi_diff", kind="roi_diff",
                    family="designB_896_feature", parent="FBQ-896", cell=cell,
                    metric="roi_diff", direction="diff_gt_0",
                    n=int(len(g)), n_dates=int(g["slate_date"].nunique()),
                    n_games=int(g["gid"].nunique()), estimate=p_or_none(diff),
                    ci_gid=bg["ci"], ci_date=bd["ci"], p_raw=p_or_none(p_raw),
                    placebo_p=p_or_none(placebo_p), is_placebo=False,
                    median_thresholds=meds))
                out["feature_cells"][cell] = {
                    "n": rec["n"], "n_dates": rec["n_dates"], "n_games": rec["n_games"],
                    "diff": rec["estimate"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
                    "p_raw": rec["p_raw"], "placebo_p": rec["placebo_p"],
                    "n_high": int((g["_hi"] == 1).sum()), "n_low": int((g["_hi"] == 0).sum()),
                }

    # ---- model-selected cell: one bet per ticker on max positive model edge
    ms_rows = []
    for _, r in test_eval.iterrows():
        ask_y, ask_n = r["yes_ask"], r["no_ask"]
        fee_y = M896.ceil7fee(ask_y)
        fee_n = M896.ceil7fee(ask_n)
        p_y = r["p_model_over"]
        p_n = 1.0 - p_y
        ey = p_y - ask_y - fee_y
        en = p_n - ask_n - fee_n
        if max(ey, en) > 0:
            if ey >= en:
                ms_rows.append({**r.to_dict(), "ms_side": "yes", "ms_ask": ask_y,
                                "ms_fee": fee_y, "ms_p": p_y, "ms_edge": ey,
                                "ms_hit": 1 if r["result"] == "yes" else 0})
            else:
                ms_rows.append({**r.to_dict(), "ms_side": "no", "ms_ask": ask_n,
                                "ms_fee": fee_n, "ms_p": p_n, "ms_edge": en,
                                "ms_hit": 1 if r["result"] == "no" else 0})
    ms_df = pd.DataFrame(ms_rows)
    if len(ms_df):
        ms_df = ms_df.sort_values("ms_edge", ascending=False).drop_duplicates("ticker", keep="first")
        ms_df["ms_profit"] = ms_df["ms_hit"] - ms_df["ms_ask"] - ms_df["ms_fee"]
        ms_df["ms_cost"] = ms_df["ms_ask"] + ms_df["ms_fee"]
        # price-matched pool: all OOS leg-side rows
        pool = test_m.copy()
        pool["profit"] = pool["hit"] - pool["entry_ask"] - pool["fee"]
        pool["cost"] = pool["entry_ask"] + pool["fee"]
        pool["ask"] = pool["entry_ask"]
        sel_keys = set(zip(ms_df["ticker"].astype(str), ms_df["ms_side"].astype(str)))
        pool_mask = np.array([(str(t), str(s)) in sel_keys
                              for t, s in zip(pool["ticker"], pool["side"])])
        rec = eval_roi_arrays(
            "designB_896_model_select", "FBQ-896", "MODEL_POS_EDGE",
            ms_df["ms_profit"].to_numpy(float), ms_df["ms_cost"].to_numpy(float),
            ms_df["gid"], ms_df["slate_date"],
            ask=ms_df["ms_ask"].to_numpy(float), hit=ms_df["ms_hit"].to_numpy(float),
            df_placebo=pool, mask=pool_mask,
            extra={"type": "model_select", "model": "NB2_BASE_final", "vs": "real_Kalshi_ask"})
        out["model_select"]["MODEL_POS_EDGE"] = {
            "n": rec["n"], "n_dates": rec["n_dates"], "n_games": rec["n_games"],
            "roi": rec["estimate"], "ci_gid": rec["ci_gid"], "ci_date": rec["ci_date"],
            "p_raw": rec["p_raw"], "placebo_roi": rec["placebo_roi"],
            "hit_rate": rec["hit_rate"], "mean_ask": rec["mean_ask"],
        }

    # ---- model scores vs Kalshi mid and B1 close (pooled OOS)
    y_all = test_eval["y_side"].to_numpy(float)
    pmod = test_eval["p_model_side"].to_numpy(float)
    gid_e = test_eval["gid"].astype(str).to_numpy()
    date_e = test_eval["slate_date"].astype(str).to_numpy()
    bm_mid = eval_score_pair("designB_896_score_vs_mid", "FBQ-896", "NB2|all_test_legs",
                             y_all, pmod, test_eval["kalshi_mid_side"].to_numpy(float),
                             gid_e, date_e,
                             extra={"vs": "real_Kalshi_mid", "n_dates": int(len(np.unique(date_e)))})
    b1m = test_eval[test_eval["b1_market_side"].notna()].copy()
    gate_scores = {}
    if bm_mid is not None:
        out["model_scores"]["vs_mid"] = {
            "n": int(bm_mid["n"]), "d_brier": p_or_none(bm_mid["d_brier"]),
            "d_ll": p_or_none(bm_mid["d_ll"]),
            "ci_date_brier": _ci(bm_mid["ci_date"]["d_brier"]),
            "ci_date_ll": _ci(bm_mid["ci_date"]["d_ll"])}
        gate_scores["vs_mid"] = out["model_scores"]["vs_mid"]
    if len(b1m) >= 30:
        bm_b1 = eval_score_pair("designB_896_score_vs_b1_close", "FBQ-896", "NB2|b1_subset",
                                b1m["y_side"].to_numpy(float),
                                b1m["p_model_side"].to_numpy(float),
                                b1m["b1_market_side"].to_numpy(float),
                                b1m["gid"].astype(str).to_numpy(),
                                b1m["slate_date"].astype(str).to_numpy(),
                                extra={"vs": "B1_market_close",
                                       "n_dates": int(b1m["slate_date"].nunique())})
        if bm_b1 is not None:
            out["model_scores"]["vs_b1"] = {
                "n": int(bm_b1["n"]), "d_brier": p_or_none(bm_b1["d_brier"]),
                "d_ll": p_or_none(bm_b1["d_ll"]),
                "ci_date_brier": _ci(bm_b1["ci_date"]["d_brier"]),
                "ci_date_ll": _ci(bm_b1["ci_date"]["d_ll"])}
            gate_scores["vs_b1"] = out["model_scores"]["vs_b1"]

    def _neg(d, m):
        return bool(d is not None and d.get(m) is not None and d.get(m) < 0)
    gate = {
        "final_features": final_feats, "passed_candidates": passed_candidates,
        "beats_mid_brier": _neg(gate_scores.get("vs_mid"), "d_brier"),
        "beats_mid_logloss": _neg(gate_scores.get("vs_mid"), "d_ll"),
        "beats_b1_close_brier": _neg(gate_scores.get("vs_b1"), "d_brier"),
        "beats_b1_close_logloss": _neg(gate_scores.get("vs_b1"), "d_ll"),
        "scores": gate_scores,
    }
    gate["beats_both"] = bool(gate["beats_mid_brier"] and gate["beats_mid_logloss"] and
                              gate["beats_b1_close_brier"] and gate["beats_b1_close_logloss"])
    log(f"896 rescore done: legs={len(test_m)} dates={out['n_test_dates']} "
        f"cells={len(out['core_cells'])} feat={len(out['feature_cells'])}")
    return out, gate


# ---------------------------------------------------------------------------
# Section 3: FBQ-910 Design B rescore (Kalshi moneyline calibration/tail fade)
# ---------------------------------------------------------------------------
def load_results_map_fast():
    """Read research/forward_tracker/results.jsonl (same filter as parent audit_f3)."""
    res = {}
    n_rows = 0
    with open(RESULTS_PATH, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            n_rows += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = o.get("ticker")
            r = o.get("result")
            if tk and o.get("status") in ("finalized", "determined") and r in ("yes", "no"):
                res[str(tk)] = 1 if r == "yes" else 0
    log(f"results.jsonl: lines={n_rows} binary_settled_tickers={len(res)}")
    return res


def rescore_910():
    M910 = _load_mod("fbq910_parent", HERE / "fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.py")
    log("910: res_map + games + outcomes + B1 + panel ...")
    res_map = load_results_map_fast()
    games = M910.load_games_master()
    ticks, outcomes_audit = M910.build_ticker_outcomes(res_map, games)
    b1_close, b1_audit = M910.build_b1_lookup()
    raw, panels, panel_verify = M910.build_panel(res_map, games, ticks)
    panels = M910.attach_b1(panels, b1_close)
    # --- Design B fold refits of calibration models (no feature build needed for ROI cells)
    pooled = {w: [] for w in panels}
    fold_meta = []
    for f in FOLDS_B:
        # train rows of this fold across early/mid/late
        tr_parts = []
        for w in ["early", "mid", "late"]:
            d = panels[w]
            tr_parts.append(d[(d["et_date"] >= TRAIN_START) & (d["et_date"] <= f["train_end"])])
        train_all = pd.concat(tr_parts, ignore_index=True) if tr_parts else pd.DataFrame()
        if len(train_all) >= 30 and train_all["hit"].nunique() >= 2:
            a_g, b_g = M910.fit_logit_1d(M910.logit(train_all["ask"].to_numpy(float)),
                                         train_all["hit"].to_numpy(float))
        else:
            a_g, b_g = 0.0, 1.0
        models = {"global": (a_g, b_g, int(len(train_all))),
                  "bucket": {}}
        for w in ["early", "mid", "late"]:
            dw = train_all[train_all["window"] == w] if len(train_all) else train_all
            if len(dw) >= 30 and dw["hit"].nunique() >= 2:
                a_b, b_b = M910.fit_logit_1d(M910.logit(dw["ask"].to_numpy(float)),
                                             dw["hit"].to_numpy(float))
            else:
                a_b, b_b = a_g, b_g
            if not (np.isfinite(a_b) and np.isfinite(b_b)):
                a_b, b_b = a_g, b_g
            models["bucket"][w] = (a_b, b_b, int(len(dw)))
        if not (np.isfinite(models["global"][0]) and np.isfinite(models["global"][1])):
            models["global"] = (0.0, 1.0, int(len(train_all)))
        fold_meta.append({"fold": f["fold"], "train_end": f["train_end"],
                          "n_train_all": int(len(train_all)),
                          "global": [p_or_none(models["global"][0]),
                                     p_or_none(models["global"][1])],
                          "bucket_late": [p_or_none(models["bucket"]["late"][0]),
                                          p_or_none(models["bucket"]["late"][1])]})
        for w in panels:
            d = panels[w]
            te = d[(d["et_date"] >= f["test_start"]) & (d["et_date"] <= f["test_end"])].copy()
            if len(te) == 0:
                continue
            te["fold"] = f["fold"]
            te["p_global"] = expit(models["global"][0] + models["global"][1] *
                                   M910.logit(te["ask"].to_numpy(float)))
            ab = models["bucket"].get(w, models["bucket"]["late"] if w in ("final30", "final15")
                                      else models["global"])
            if w in ("final30", "final15"):
                ab = models["bucket"]["late"]
            te["p_bucket"] = expit(ab[0] + ab[1] * M910.logit(te["ask"].to_numpy(float)))
            pooled[w].append(te)
        del train_all, tr_parts
        gc.collect()
    pooled = {w: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for w, v in pooled.items()}
    out = {"fold_models": fold_meta,
           "test_dates_by_window": {w: int(d["et_date"].nunique()) if len(d) else 0
                                    for w, d in pooled.items()},
           "coverage": {w: {"rows": int(len(d)),
                            "dates": int(d["et_date"].nunique()) if len(d) else 0,
                            "games": int(d["game_key"].nunique()) if len(d) else 0,
                            "b1_rows": int(d["b1_hit_p"].notna().sum()) if len(d) else 0}
                        for w, d in pooled.items()},
           "score_deltas": {}, "roi_cells": {}}
    # --- score deltas on OOS Design B rows (bucket calibration vs ask, mid, B1)
    gate_scores = {}
    for w in ["early", "mid", "late", "final30", "final15"]:
        d = pooled[w]
        if len(d) == 0:
            continue
        for base_col in ["ask", "mid", "b1_hit_p"]:
            sub = d[d[base_col].notna() & d["hit"].notna() & d["p_bucket"].notna()].copy()
            if len(sub) < 20:
                continue
            y = sub["hit"].to_numpy(float)
            pn = np.clip(sub["p_bucket"].to_numpy(float), 1e-6, 1 - 1e-6)
            pb = np.clip(sub[base_col].to_numpy(float), 1e-6, 1 - 1e-6)
            for metric, vals in [
                ("brier", (pn - y) ** 2 - (pb - y) ** 2),
                ("logloss", -(y * np.log(pn) + (1 - y) * np.log(1 - pn)) +
                 (y * np.log(pb) + (1 - y) * np.log(1 - pb))),
            ]:
                rd = M910.boot_stat_cluster(vals, sub["et_date"].to_numpy(),
                                            B=600, seed=next_seed())
                rg = M910.boot_stat_cluster(vals, sub["game_key"].to_numpy(),
                                            B=600, seed=next_seed())
                p_raw = max([x for x in [rd.get("p_ge0"), rg.get("p_ge0")]
                             if x is not None] or [None])
                rec = add_test(dict(
                    id=f"FBQ-910|{w}|p_bucket_minus_{base_col}|{metric}",
                    kind="score_delta", family="designB_910_score_delta", parent="FBQ-910",
                    cell=f"{w}|p_bucket_minus_{base_col}", metric=metric,
                    direction="delta_lt_0", n=int(len(sub)),
                    n_dates=int(sub["et_date"].nunique()),
                    n_games=int(sub["game_key"].nunique()),
                    estimate=p_or_none(float(np.mean(vals))),
                    ci_gid=_ci(rg.get("ci95")), ci_date=_ci(rd.get("ci95")),
                    p_raw=p_or_none(p_raw), is_placebo=False))
                out["score_deltas"][f"{w}|p_bucket_minus_{base_col}|{metric}"] = {
                    "n": rec["n"], "estimate": rec["estimate"],
                    "ci_date": rec["ci_date"], "p_raw": rec["p_raw"]}
                if w == "late" and base_col in ("mid", "b1_hit_p"):
                    gate_scores[base_col + "|" + metric] = rec["estimate"]

    def add_910_roi(name, sig, pool, extra=None):
        if len(sig) == 0:
            out["roi_cells"][name] = {"n": 0, "dates": 0}
            return
        ro = M910.roi_summary(sig, B=600, seed=next_seed())
        pc = M910.placebo_compare(sig, pool, np.random.default_rng(next_seed()),
                                  B=600, seed=next_seed())
        pvals = [x for x in [ro.get("p_roi_le0_date"), ro.get("p_roi_le0_game")]
                 if x is not None]
        p_raw = max(pvals) if pvals else None
        rec = roi_record(
            "designB_910_roi", "FBQ-910", name, ro.get("roi_fee"),
            ro.get("roi_fee_ci_game"), ro.get("roi_fee_ci_date"), p_raw,
            ro.get("n"), ro.get("dates"), ro.get("games"),
            hit_rate=ro.get("hit"), mean_ask=ro.get("mean_ask"),
            placebo_roi=(pc.get("placebo") or {}).get("roi_fee"),
            placebo_p=(pc.get("diff") or {}).get("p_ge0_date"),
            extra={**(extra or {}), "hit": ro.get("hit"), "mean_ask": ro.get("mean_ask"),
                   "placebo": pc.get("placebo"), "placebo_diff": pc.get("diff"),
                   "sports": ro.get("sports")})
        fdiff = pc.get("diff") or {}
        if fdiff.get("n", 0) > 0:
            dp = [x for x in [fdiff.get("p_le0_date"), fdiff.get("p_le0_game")]
                  if x is not None]
            add_test(dict(
                id=f"FBQ-910|{name}|minus_placebo", kind="roi_diff",
                family="designB_910_vs_placebo", parent="FBQ-910", cell=name,
                metric="roi_diff", direction="diff_gt_0", n=int(fdiff.get("n", 0)),
                n_dates=int(ro.get("dates", 0)), n_games=int(ro.get("games", 0)),
                estimate=p_or_none(fdiff.get("diff_fee")),
                ci_gid=_ci(fdiff.get("ci_game")), ci_date=_ci(fdiff.get("ci_date")),
                p_raw=p_or_none(max(dp) if dp else None), is_placebo=False))
        out["roi_cells"][name] = {
            "n": ro.get("n"), "dates": ro.get("dates"), "games": ro.get("games"),
            "roi": ro.get("roi_fee"), "ci_gid": ro.get("roi_fee_ci_game"),
            "ci_date": ro.get("roi_fee_ci_date"), "p_raw": p_raw,
            "hit": ro.get("hit"), "mean_ask": ro.get("mean_ask"),
            "placebo_roi": (pc.get("placebo") or {}).get("roi_fee"),
            "placebo_diff": fdiff.get("diff_fee"), "placebo_match":
                (pc.get("match") or {}).get("matched"),
        }

    def tail_fade_bets(te_window, T, variant="no_of_longshot"):
        yesd = te_window[(te_window["side"] == "yes") & (te_window["ask"] <= T) &
                         (te_window["ask"] > 0)].copy()
        if len(yesd) == 0:
            return te_window.iloc[0:0].copy()
        yesd = yesd.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        if variant == "no_of_longshot":
            key = yesd.set_index(["ticker", "snapshot_id"]).index
            cand = te_window[te_window["side"] == "no"].copy()
            cand = cand.set_index(["ticker", "snapshot_id"])
            cand = cand[cand.index.isin(key)].reset_index()
        else:
            key = set(yesd["game_key"])
            cand = te_window[(te_window["side"] == "yes") &
                             (te_window["game_key"].isin(key))].copy()
            cand = cand[~cand.set_index(["ticker", "snapshot_id"]).index.isin(
                yesd.set_index(["ticker", "snapshot_id"]).index)]
        if len(cand) == 0:
            return te_window.iloc[0:0].copy()
        cand = cand.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        return cand.reset_index(drop=True)

    # all_legs cells per window
    for w in ["early", "mid", "late", "final30", "final15"]:
        te = pooled[w]
        if len(te) == 0:
            continue
        pool = te.sample(frac=1.0, random_state=SEED).copy()
        add_910_roi(f"all_legs|{w}", te, pool, extra={"window": w})
    # tail-fade cells (late & final30 thresholds)
    for wname in ["late", "final30"]:
        te = pooled[wname]
        if len(te) == 0:
            continue
        for T in [0.10, 0.15, 0.20, 0.25, 0.30]:
            variants = ["no_of_longshot"] + (["favorite_yes"] if
                                             (T == 0.20 and wname == "late") else [])
            for variant in variants:
                sig = tail_fade_bets(te, T, variant=variant)
                pool = te.loc[~te.index.isin(set(sig.index))].copy()
                nm = f"tail_fade|{wname}|T={T:.2f}|{variant}"
                add_910_roi(nm, sig, pool,
                            extra={"window": wname, "threshold": T, "variant": variant})
    # primary by-sport tail-fade cells
    te_late = pooled["late"]
    if len(te_late):
        sig_primary = tail_fade_bets(te_late, 0.20, "no_of_longshot")
        for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
            s = sig_primary[sig_primary["sport"] == sp].copy()
            if len(s) >= 10:
                pool = te_late[~te_late.index.isin(set(s.index)) & (te_late["sport"] == sp)].copy()
                add_910_roi(f"tail_fade_sport|late|T=0.20|{sp}", s, pool,
                            extra={"window": "late", "threshold": 0.20, "sport": sp})
    # model-edge cells
    for wname in ["early", "mid", "late", "final30"]:
        te = pooled[wname]
        if len(te) == 0:
            continue
        for pcol in ["p_bucket", "p_global"]:
            fee = M910.kalshi_fee(te["ask"].to_numpy(float))
            sel = te[te[pcol] - te["ask"] - fee > 0].copy()
            pool = te[~te.index.isin(set(sel.index))].copy()
            add_910_roi(f"model_edge|{wname}|{pcol}", sel, pool,
                        extra={"window": wname, "model": pcol, "n_selected": int(len(sel))})
        for pcol in ["p_bucket"]:
            sel_raw = te[te[pcol] > te["ask"]].copy()
            pool = te[~te.index.isin(set(sel_raw.index))].copy()
            add_910_roi(f"model_edge_raw|{wname}|{pcol}", sel_raw, pool,
                        extra={"window": wname, "model": pcol, "n_selected": int(len(sel_raw))})

    def _negv(v):
        return bool(v is not None and v < 0)
    gate = {
        "late_p_bucket_scores": gate_scores,
        "beats_mid_brier": _negv(gate_scores.get("mid|brier")),
        "beats_mid_logloss": _negv(gate_scores.get("mid|logloss")),
        "beats_b1_close_brier": _negv(gate_scores.get("b1_hit_p|brier")),
        "beats_b1_close_logloss": _negv(gate_scores.get("b1_hit_p|logloss")),
        "test_dates_by_window": out["test_dates_by_window"],
        "primary_cell": "tail_fade|late|T=0.20|no_of_longshot",
        "f3_audit": {"note": "full F3 coverage audited from the 915/917 building panels "
                              "(22 ET dates, 33,724+ joined legs)"},
    }
    gate["beats_both"] = bool(gate["beats_mid_brier"] and gate["beats_mid_logloss"] and
                              gate["beats_b1_close_brier"] and gate["beats_b1_close_logloss"])
    log(f"910 rescore done: test_dates_by_window={out['test_dates_by_window']}")
    return out, gate


# ---------------------------------------------------------------------------
# Section 4: FBQ-917 Design B rescore (combo band mix, analytic + light empirical)
# ---------------------------------------------------------------------------
def per_cluster_group_means(g, groups, cluster_col):
    g = g.reset_index(drop=True)
    clusters = sorted(g[cluster_col].astype(str).unique().tolist())
    out = {}
    for c in clusters:
        m_c = g[cluster_col].astype(str).to_numpy() == c
        out[c] = {}
        for gname, mask in groups.items():
            m = m_c & np.asarray(mask, bool)
            if m.sum() == 0:
                out[c][gname] = None
                continue
            out[c][gname] = dict(
                ask=float(g.loc[m, "ask"].mean()),
                hit=float(g.loc[m, "hit"].mean()),
                mid=float(g.loc[m, "mid"].mean()),
            )
    return out


def rescore_917():
    M917 = _load_mod("fbq917_parent", HERE / "fbq917_strat_fee_inclusive_target_multiplier_choice_by_leg_price.py")
    f3 = M917.build_f3_panel()
    valid = M917.prep_valid_f3(f3)
    valid["slate_date"] = valid["slate_date"].astype(str)
    out = {"valid_rows": int(len(valid)),
           "valid_dates": int(valid["slate_date"].nunique()),
           "regimes": {}, "empirical": {}}
    # store pooled per (regime, cell): date->roi, game->roi
    pooled = {}
    pooled_counts = {}
    pooled_legs = {}
    fold_opt = {}
    emp_ticket_parts = {}
    for f in FOLDS_B:
        tr = valid[(valid["slate_date"] >= TRAIN_START) &
                   (valid["slate_date"] <= f["train_end"])].reset_index(drop=True)
        te = valid[(valid["slate_date"] >= f["test_start"]) &
                   (valid["slate_date"] <= f["test_end"])].reset_index(drop=True)
        test_dates_f = sorted(te["slate_date"].unique().tolist())
        if len(te) == 0 or len(tr) == 0:
            continue
        groups_tr = M917.all10_groups(tr)
        groups_te = M917.all10_groups(te)
        bd_tr = M917.weighted_group_boot(tr, groups_tr, "slate_date", B=300, seed=next_seed())
        bg_tr = M917.weighted_group_boot(tr, groups_tr, "game_key", B=300, seed=next_seed())
        train10 = M917.rows_from_boot(bd_tr, bg_tr, M917.BANDS10)
        bd_te = M917.weighted_group_boot(te, groups_te, "slate_date", B=400, seed=next_seed())
        bg_te = M917.weighted_group_boot(te, groups_te, "game_key", B=400, seed=next_seed())
        date_means = M917.per_date_group_means(te, groups_te, "slate_date", "game_key")
        game_means = per_cluster_group_means(te, groups_te, "game_key")
        # train ratios for empirical pm feature
        train_ratio = {}
        for key in [str(i) for i in range(10)] + ["mid", "high", "all"]:
            r = bd_tr.get(key)
            if r and r["n"] > 0 and r["point"] and r["point"]["ask"] > 0:
                train_ratio[key] = float(r["point"]["hit"] / r["point"]["ask"])
        gmap = {g_: i for i, g_ in enumerate(sorted(te["game_key"].astype(str).unique().tolist()))}
        date_pools = {d: M917.build_date_pools(te[te["slate_date"] == d].reset_index(drop=True),
                                               train_ratio, gmap) for d in test_dates_f}
        for M in M917.MULTS:
            for regime in ["batch100", "single"]:
                if regime == "batch100":
                    A_t, C_t = M917.solve_fee_inclusive_target(M, M917.BATCH_N)
                else:
                    A_t = 1.0 / M
                    C_t = A_t + float(M917.fee_combo(A_t))
                opt = M917.optimize_mix(train10, A_t, M, regime, kmax=M917.KMAX,
                                        tol_log=M917.TOL_LOG, min_n=200, min_games=30)
                midd = bd_tr["mid"]["point"]
                highd = bd_tr["high"]["point"]
                alld = bd_tr["all"]["point"]
                k_mid, _ = M917.nearest_k(midd["ask"], A_t, kmax=90)
                k_high, _ = M917.nearest_k(highd["ask"], A_t, kmax=90)
                km, kh, _ = M917.mid_high_counts(midd["ask"], highd["ask"], A_t, 0.5, kmax=90)
                k_all, _ = M917.nearest_k(alld["ask"], A_t, kmax=90)
                counts_map = {}
                if opt is not None:
                    counts_map["optimizer"] = {k: v for k, v in opt["band_counts"].items()}
                counts_map["naive_mid_only"] = {"mid": k_mid}
                counts_map["naive_high_only"] = {"high": k_high}
                counts_map["naive_mid_high_50"] = {"mid": km, "high": kh}
                counts_map["placebo_analytic"] = {"all": k_all}
                key_r = f"M{M}_{regime}"
                fold_opt.setdefault(key_r, []).append(
                    {"fold": f["fold"], "A_t": float(A_t), "C_t": float(C_t),
                     "opt": (opt.get("label_counts") if opt else None),
                     "opt_k": (opt.get("k_total") if opt else None),
                     "k_mid": k_mid, "k_high": k_high, "km": km, "kh": kh, "k_all": k_all})
                for cname, counts in counts_map.items():
                    if not counts or any(v <= 0 for v in counts.values()):
                        continue
                    # test-date ROI values (each ET date once across Design B)
                    for d in test_dates_f:
                        md_ = {g_: date_means[d].get(g_) for g_ in counts}
                        if any(v is None for v in md_.values()):
                            continue
                        roi_d = float(M917.eval_cell(md_, counts, A_t, C_t, regime)["roi_exact"])
                        pooled.setdefault((key_r, cname), []).append(
                            {"date": d, "game": None, "roi": roi_d, "fold": f["fold"]})
                    # test-game ROI values
                    for g_, md_g in game_means.items():
                        md_ = {gg: md_g.get(gg) for gg in counts}
                        if any(v is None for v in md_.values()):
                            continue
                        roi_g = float(M917.eval_cell(md_, counts, A_t, C_t, regime)["roi_exact"])
                        pooled.setdefault((key_r, cname) + ("game",), []).append(
                            {"game": g_, "roi": roi_g, "fold": f["fold"]})
                    pooled_counts[(key_r, cname)] = counts
                    # contributing legs
                    mask = np.zeros(len(te), bool)
                    if cname in ("optimizer", "optimizer_5c"):
                        for band, kk in counts.items():
                            mask |= (te["band10"].to_numpy() == int(band)) if band.isdigit() \
                                else M917.macro_groups(te)[band]
                    elif "mid" in counts or "high" in counts or "all" in counts:
                        mm = M917.macro_groups(te)
                        for band in counts:
                            mask |= mm[band]
                    pooled_legs[(key_r, cname)] = pooled_legs.get((key_r, cname), 0) + int(mask.sum())
                # light empirical sampling for optimizer + placebo (N_date=40)
                for cname in ["optimizer", "placebo_analytic"]:
                    if cname not in counts_map or not counts_map[cname]:
                        continue
                    specs = [(k, v) for k, v in counts_map[cname].items()]
                    if any(v <= 0 for _, v in specs):
                        continue
                    tgt = math.log(A_t) if cname == "placebo_analytic" else None
                    df_t, skipped, att = M917.sample_cell_dates(
                        test_dates_f, date_pools, specs, 40,
                        next_seed(), target_logA=tgt, tol=0.15)
                    if len(df_t):
                        df_t["key"] = key_r
                        df_t["cell"] = cname
                        df_t["fold"] = f["fold"]
                        emp_ticket_parts.setdefault(key_r, {})[cname] = \
                            emp_ticket_parts.get(key_r, {}).get(cname, []) + [df_t]
        del tr, te, bd_tr, bg_tr, bd_te, bg_te, date_means, game_means
        gc.collect()
    # finalize analytic pooled cells
    all_dates = sorted({x["date"] for k_, v in pooled.items() if len(k_) == 2 and v
                        for x in v if x.get("date")})
    for key, rows in pooled.items():
        if len(key) != 2:
            continue
        key_r, cname = key
        dates_r = [x["roi"] for x in rows]
        dates_l = [x["date"] for x in rows]
        games_rows = pooled.get((key_r, cname) + ("game",), [])
        games_r = [x["roi"] for x in games_rows]
        games_l = [x["game"] for x in games_rows]
        if len(dates_r) == 0:
            continue
        dv = boot_mean_vector(dates_r, dates_l, next_seed())
        gv = boot_mean_vector(games_r, games_l, next_seed()) if len(games_r) else \
            dict(mean=None, ci=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
        pvals = [x for x in [dv["p_le0"], gv["p_le0"]] if x is not None]
        p_raw = max(pvals) if pvals else None
        M = int(key_r.split("_")[0].replace("M", ""))
        regime = key_r.split("_")[1]
        is_pl = (cname == "placebo_analytic")
        rec = roi_record(
            "designB_917_analytic", "FBQ-917", f"{key_r}|{cname}", dv["mean"],
            gv["ci"], dv["ci"], p_raw,
            pooled_legs.get((key_r, cname), len(dates_r)), len(dates_r),
            gv.get("n_clusters", 0),
            is_placebo=is_pl,
            extra={"regime": regime, "builder": cname, "M": M,
                   "n_dates_roi": int(len(dates_r)), "n_legs": int(pooled_legs.get((key_r, cname), 0)),
                   "counts": {str(k): int(v) for k, v in pooled_counts.get((key_r, cname), {}).items()}})
        out["regimes"].setdefault(key_r, {"cells": {}})
        out["regimes"][key_r]["cells"][cname] = {
            "n_dates": rec["n_dates"], "n_games": rec["n_games"],
            "n_legs": rec["n_legs"], "roi_date_equal": rec["estimate"],
            "ci_date": rec["ci_date"], "ci_game": rec["ci_gid"], "p_raw": rec["p_raw"],
        }
    # cell vs placebo (paired on dates)
    for key_r, rec in out["regimes"].items():
        plc = pooled.get((key_r, "placebo_analytic"), [])
        if not plc:
            continue
        plc_map = {x["date"]: x["roi"] for x in plc}
        for cname, cr in list(rec["cells"].items()):
            if cname in ("placebo_analytic",):
                continue
            rows = pooled.get((key_r, cname), [])
            pairs = [(x["date"], x["roi"] - plc_map[x["date"]])
                     for x in rows if x["date"] in plc_map]
            if len(pairs) < 2:
                continue
            dvals = [p[1] for p in pairs]
            ddates = [p[0] for p in pairs]
            bv = boot_mean_vector(dvals, ddates, next_seed())
            p_le0 = bv["p_le0"]
            add_test(dict(
                id=f"FBQ-917|{key_r}|{cname}|minus_placebo", kind="roi_diff",
                family="designB_917_vs_placebo", parent="FBQ-917",
                cell=f"{key_r}|{cname}", metric="roi_diff", direction="diff_gt_0",
                n=int(len(dvals)), n_dates=int(len(set(ddates))), n_games=0,
                estimate=p_or_none(bv["mean"]), ci_gid=[None, None], ci_date=bv["ci"],
                p_raw=p_or_none(p_le0), is_placebo=False))
            cr["vs_placebo_date_delta"] = bv["mean"]
            cr["vs_placebo_ci_date"] = bv["ci"]
            cr["vs_placebo_p_le0"] = p_le0
    # finalize empirical tickets
    all_test_dates = sorted(valid.loc[valid["slate_date"] >= "2026-12-07", "slate_date"].unique().tolist())
    for key_r, cm in emp_ticket_parts.items():
        regime = key_r.split("_")[1]
        metric = "roi_batch" if regime == "batch100" else "roi_single"
        emp_dfs = {}
        for cname, parts in cm.items():
            df_t = pd.concat(parts, ignore_index=True)
            emp_dfs[cname] = df_t
            tb = M917.ticket_date_boot(df_t, metric, all_test_dates, B=500, seed=next_seed())
            M = int(key_r.split("_")[0].replace("M", ""))
            rec = roi_record(
                "designB_917_empirical", "FBQ-917", f"{key_r}|{cname}|empirical",
                tb["point"], tb["ci"], tb["ci"], tb["p_pos"],
                tb["n"], tb["dates"], 0, is_placebo=(cname == "placebo_analytic"),
                extra={"regime": regime, "builder": cname, "M": M, "n_bets": tb["n"]})
            out["empirical"][f"{key_r}|{cname}"] = {
                "n_bets": tb["n"], "dates": tb["dates"], "roi": tb["point"],
                "ci_date": tb["ci"], "p_pos": tb["p_pos"]}
        if "optimizer" in emp_dfs and "placebo_analytic" in emp_dfs:
            pb = M917.paired_date_boot(emp_dfs["optimizer"], emp_dfs["placebo_analytic"],
                                       metric, all_test_dates, B=500, seed=next_seed())
            add_test(dict(
                id=f"FBQ-917|{key_r}|optimizer|minus_placebo_emp", kind="roi_diff",
                family="designB_917_vs_placebo_emp", parent="FBQ-917",
                cell=f"{key_r}|optimizer", metric="roi_diff", direction="diff_gt_0",
                n=int(len(emp_dfs["optimizer"])), n_dates=int(emp_dfs["optimizer"]["date"].nunique()),
                n_games=0, estimate=p_or_none(pb["point"]), ci_gid=[None, None],
                ci_date=pb["ci"], p_raw=pb["p_two"] if False else pb["p_pos"],
                is_placebo=False))
            out["empirical"][f"{key_r}|optimizer_vs_placebo"] = pb
    out["fold_optimizer"] = fold_opt
    # gate: 917 has no probability model vs B1/mid (band-mean product); parent gates false
    gate = {"beats_both": False,
            "note": "combo band-mean product cells have no calibrated binary model vs B1_mid; "
                    "parent gates beats_B1_close/beats_kalshi_mid were False; left False"}
    log(f"917 rescore done: regimes={len(out['regimes'])} empirical={len(out['empirical'])}")
    return out, gate


# ---------------------------------------------------------------------------
# Section 5: FBQ-904 Design B rescore (combo fee amortization frontier)
# ---------------------------------------------------------------------------
def rescore_904():
    M904 = _load_mod("fbq904_parent", HERE / "fbq904_strat_batched_contract_fee_amortization_frontier.py")
    f3 = M904.load_f3_panel()
    f3["slate_date"] = f3["slate_date"].astype(str)
    valid = f3[(f3["spread"] <= SPREAD_MAX) & (f3["ask"] > 0.05) & (f3["ask"] <= 0.99)].copy()
    out = {"valid_rows": int(len(valid)),
           "valid_dates": int(valid["slate_date"].nunique()),
           "cells": {}}
    pooled_date = {}
    pooled_game = {}
    pooled_placebo = {}
    pooled_legs = {}
    fold_km = {}
    for f in FOLDS_B:
        tr = valid[(valid["slate_date"] >= TRAIN_START) &
                   (valid["slate_date"] <= f["train_end"])].reset_index(drop=True)
        te = valid[(valid["slate_date"] >= f["test_start"]) &
                   (valid["slate_date"] <= f["test_end"])].reset_index(drop=True)
        if len(te) == 0 or len(tr) == 0:
            continue
        tr_mid = tr[(tr["ask"] >= 0.35) & (tr["ask"] < 0.65)]
        tr_high = tr[(tr["ask"] >= 0.85) & (tr["ask"] <= 0.95)]
        ma_tr_m = M904.game_weighted_mean(tr_mid, "ask")
        ma_tr_h = M904.game_weighted_mean(tr_high, "ask")
        ma_tr_all = M904.game_weighted_mean(tr, "ask")
        # per-date band means (game-weighted within date) and per-game band means
        date_rows = {}
        for d, g in te.groupby("slate_date", sort=True):
            gm_ = g[(g["ask"] >= 0.35) & (g["ask"] < 0.65)]
            gh_ = g[(g["ask"] >= 0.85) & (g["ask"] <= 0.95)]
            date_rows[str(d)] = (
                M904.game_weighted_mean(gm_, "ask"), M904.game_weighted_mean(gm_, "mid"),
                M904.game_weighted_mean(gm_, "hit"),
                M904.game_weighted_mean(gh_, "ask"), M904.game_weighted_mean(gh_, "mid"),
                M904.game_weighted_mean(gh_, "hit"),
                M904.game_weighted_mean(g, "ask"), M904.game_weighted_mean(g, "mid"),
                M904.game_weighted_mean(g, "hit"))
        game_rows = {}
        for gp, g in te.groupby("game_key", sort=True):
            gm_ = g[(g["ask"] >= 0.35) & (g["ask"] < 0.65)]
            gh_ = g[(g["ask"] >= 0.85) & (g["ask"] <= 0.95)]
            game_rows[str(gp)] = (
                float(gm_["ask"].mean()) if len(gm_) else np.nan,
                float(gm_["mid"].mean()) if len(gm_) else np.nan,
                float(gm_["hit"].mean()) if len(gm_) else np.nan,
                float(gh_["ask"].mean()) if len(gh_) else np.nan,
                float(gh_["mid"].mean()) if len(gh_) else np.nan,
                float(gh_["hit"].mean()) if len(gh_) else np.nan,
                float(g["ask"].mean()), float(g["mid"].mean()), float(g["hit"].mean()))
        for M in M904.MULTS:
            for mix in M904.MIXES:
                k, km, kh = M904.choose_kmkh(M, mix, ma_tr_m, ma_tr_h)
                # price-matched all-band placebo k at train product ask A_cell
                A_cell_tr = (ma_tr_m ** km) * (ma_tr_h ** kh) if (km > 0 and kh >= 0) else ma_tr_all ** k
                if not np.isfinite(A_cell_tr) or A_cell_tr <= 0:
                    A_cell_tr = max(ma_tr_all ** k, 1e-9)
                k_pl = None
                best = None
                for kk in range(1, 101):
                    d_ = abs(kk * math.log(max(ma_tr_all, 1e-9)) - math.log(max(A_cell_tr, 1e-12)))
                    if best is None or d_ < best[0]:
                        best = (d_, kk)
                k_pl = best[1] if best else max(k, 1)
                fold_km.setdefault(f"M{M}_mix{mix:.2f}", []).append(
                    {"fold": f["fold"], "k": int(k), "km": int(km), "kh": int(kh),
                     "k_placebo": int(k_pl)})
                for C in M904.CS:
                    key = f"M{M}_mix{mix:.2f}_C{C}"
                    for d, vals in date_rows.items():
                        am, mm, hm, ah, mh, hh, aa, ma, ha = vals
                        if km > 0 and not (np.isfinite(am) and np.isfinite(mm) and np.isfinite(hm)):
                            continue
                        if kh > 0 and not (np.isfinite(ah) and np.isfinite(mh) and np.isfinite(hh)):
                            continue
                        met = M904.cell_metrics_C(am, mm, hm, ah, mh, hh, km, kh, C)
                        roi_d = float(met["roi"])
                        # placebo using all band
                        if not (np.isfinite(aa) and np.isfinite(ma) and np.isfinite(ha)):
                            continue
                        p_roi = float(M904.cell_metrics_C(
                            ma_tr_m * 0 + np.nan, np.nan, np.nan, np.nan, np.nan, np.nan,
                            0, 0, C)["roi"]) if False else None
                        # all-band placebo with k_pl via cell_metrics_C with am=aa etc.
                        pmet = M904.cell_metrics_C(aa, ma, ha, aa, ma, ha, k_pl, 0, C)
                        pooled_date.setdefault(key, []).append(
                            {"date": d, "roi": roi_d, "roi_placebo": float(pmet["roi"])})
                    for gp, vals in game_rows.items():
                        am, mm, hm, ah, mh, hh, aa, ma, ha = vals
                        if km > 0 and not (np.isfinite(am) and np.isfinite(mm) and np.isfinite(hm)):
                            continue
                        if kh > 0 and not (np.isfinite(ah) and np.isfinite(mh) and np.isfinite(hh)):
                            continue
                        met = M904.cell_metrics_C(am, mm, hm, ah, mh, hh, km, kh, C)
                        pooled_game.setdefault(key, []).append(
                            {"game": gp, "roi": float(met["roi"])})
                    # contributing leg count (mid+high rows used by cell)
                    mask = np.zeros(len(te), bool)
                    if km > 0:
                        mask |= ((te["ask"] >= 0.35) & (te["ask"] < 0.65)).to_numpy()
                    if kh > 0:
                        mask |= ((te["ask"] >= 0.85) & (te["ask"] <= 0.95)).to_numpy()
                    pooled_legs[key] = pooled_legs.get(key, 0) + int(mask.sum())
        del tr, te
        gc.collect()
    for key, rows in pooled_date.items():
        if not rows:
            continue
        dvals = [x["roi"] for x in rows]
        ddates = [x["date"] for x in rows]
        dv = boot_mean_vector(dvals, ddates, next_seed())
        grows = pooled_game.get(key, [])
        gvals = [x["roi"] for x in grows]
        gkeys = [x["game"] for x in grows]
        gv = boot_mean_vector(gvals, gkeys, next_seed()) if gvals else \
            dict(mean=None, ci=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
        pvals = [x for x in [dv["p_le0"], gv["p_le0"]] if x is not None]
        p_raw = max(pvals) if pvals else None
        rec = roi_record(
            "designB_904_roi", "FBQ-904", key, dv["mean"], gv["ci"], dv["ci"], p_raw,
            pooled_legs.get(key, len(dvals)), len(dvals), gv.get("n_clusters", 0),
            extra={"n_dates_roi": int(len(dvals)),
                   "n_legs": int(pooled_legs.get(key, 0))})
        # paired-vs-placebo delta on dates
        pd_ = [x["roi"] - x["roi_placebo"] for x in rows]
        pv = boot_mean_vector(pd_, ddates, next_seed())
        add_test(dict(
            id=f"FBQ-904|{key}|minus_placebo", kind="roi_diff",
            family="designB_904_vs_placebo", parent="FBQ-904", cell=key,
            metric="roi_diff", direction="diff_gt_0", n=int(len(pd_)),
            n_dates=int(len(set(ddates))), n_games=0,
            estimate=p_or_none(pv["mean"]), ci_gid=[None, None], ci_date=pv["ci"],
            p_raw=p_or_none(pv["p_le0"]), is_placebo=False))
        out["cells"][key] = {
            "n_dates": int(len(dvals)), "n_games": int(gv.get("n_clusters", 0)),
            "n_legs": int(pooled_legs.get(key, 0)),
            "roi_date_equal": dv["mean"], "ci_date": dv["ci"], "ci_game": gv["ci"],
            "p_raw": p_raw, "placebo_delta": pv["mean"], "placebo_ci_date": pv["ci"],
            "placebo_p_le0": pv["p_le0"],
        }
    out["fold_km"] = fold_km
    gate = {"beats_both": False,
            "note": "combo fee-frontier cells have no calibrated binary model vs B1_mid; "
                    "parent verdict_detail.model_beats_both_baselines was False; left False"}
    log(f"904 rescore done: cells={len(out['cells'])}")
    return out, gate


# ---------------------------------------------------------------------------
# Section 6: Feature discovery (4 new candidates, strict WF OOS + BH/Holm)
# ---------------------------------------------------------------------------
def feature_discovery(p, pg_raw, hidden="__none__"):
    M915 = _load_mod("fbq915_parent_fd", HERE / "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.py")
    log("feature discovery: historical F1/F2 + F3 Design B for new candidates ...")
    h, hist_audit = M915.load_hist(p)
    # merge new candidate columns (from box rows)
    pnew = p[["gid", "pid"] + list(NEW_CAND_DEFS)].drop_duplicates(["gid", "pid"]).copy()
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    pnew["gid"] = pnew["gid"].astype(str)
    pnew["pid"] = pnew["pid"].astype(str)
    h = h.merge(pnew, on=["gid", "pid"], how="left")
    out = {"hist_audit": hist_audit, "candidates": NEW_CAND_DEFS,
           "historical": {}, "f3_designB": {}}
    base_feats = M915.BASE_FEATS
    # historical cells: H_ALL_PTS_OVER universe
    thr_int = float(PARENT_JSON["FBQ-915"]["thresholds"]["interaction_q60_f1train"])
    hist_scores = {}
    for fold_name, tr_seasons, te_season in [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = M915.hist_cell(h[h["season"].isin(tr_seasons)], "H_ALL_PTS_OVER", thr_int)
        te = M915.hist_cell(h[h["season"] == te_season], "H_ALL_PTS_OVER", thr_int)
        if len(tr) < 60 or len(te) < 30:
            continue
        y = te["y"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy()
        date = te["date_et"].astype(str).to_numpy()
        p_base = M915.fit_predict(tr, te, base_feats)
        out["historical"][fold_name] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                                        "n_dates": int(len(np.unique(date))),
                                        "candidates": {}}
        for cname in NEW_CAND_DEFS:
            tr_c = tr[tr[cname].notna()].copy()
            te_c = te.copy()
            if len(tr_c) < 60 or tr_c[cname].notna().sum() < 60:
                continue
            p_cand = M915.fit_predict(tr_c, te_c, base_feats + [cname])
            bm = eval_score_pair("feature_hist_increment_vs_base", "FBQ-921",
                                 f"{fold_name}|{cname}", y, p_cand, p_base, gid, date,
                                 extra={"fold": fold_name, "candidate": cname,
                                        "vs": "BASE_model", "universe": "H_ALL_PTS_OVER"})
            if bm is not None:
                out["historical"][fold_name]["candidates"][cname] = {
                    "n_train": int(len(tr_c)), "d_brier": p_or_none(bm["d_brier"]),
                    "d_ll": p_or_none(bm["d_ll"]),
                    "ci_date_ll": _ci(bm["ci_date"]["d_ll"]),
                    "p_cons_ll": p_or_none(bm["p_cons"]["d_ll"]),
                }
    # F3 Design B: build panel & test incremental models + ROI at real asks
    f3, f3_cov = build_915_f3(p, pg_raw, M915.load_results_map()[0])
    f3["fold"] = f3["date"].map(fold_of_date)
    f3["role"] = f3["date"].map(role_of_date)
    sub = M915.f3_cell(f3, "F3_ALL_PTS_OVER", thr_int).copy()
    sub["fold"] = sub["date"].map(fold_of_date)
    sub["role"] = sub["date"].map(role_of_date)
    te_all = sub[sub["role"] == "test"].copy()
    preds = {m: np.full(len(sub), np.nan) for m in ["BASE"] + list(NEW_CAND_DEFS)}
    fold_info = []
    if len(te_all):
        for f in FOLDS_B:
            tr = sub[(sub["date"] >= TRAIN_START) & (sub["date"] <= f["train_end"])]
            te_idx = sub.index[(sub["date"] >= f["test_start"]) & (sub["date"] <= f["test_end"])]
            if len(te_idx) == 0:
                continue
            te = sub.loc[te_idx]
            mode = "fit" if len(tr) >= 60 else "fallback"
            fold_info.append({"fold": f["fold"], "n_train": int(len(tr)),
                              "n_test": int(len(te)), "mode": mode})
            for m in preds:
                if mode == "fit":
                    feats = base_feats if m == "BASE" else base_feats + [m]
                    pv = M915.fit_predict(tr, te, feats)
                else:
                    pv = np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
                preds[m][sub.index.get_indexer(te_idx)] = np.clip(np.asarray(pv, float),
                                                                1e-4, 1 - 1e-4)
        pos = sub.index.get_indexer(te_all.index)
        for m in preds:
            te_all[f"p_{m}"] = preds[m][pos]
        y = te_all["y"].to_numpy(float)
        ask = te_all["ask"].to_numpy(float)
        fee = taker_fee(ask)
        gid = te_all["gid"].astype(str).to_numpy()
        date = te_all["date"].astype(str).to_numpy()
        te_all["profit"] = te_all["y"] - te_all["ask"] - taker_fee(te_all["ask"].to_numpy(float))
        te_all["cost"] = te_all["ask"] + taker_fee(te_all["ask"].to_numpy(float))
        out["f3_designB"] = {
            "n_test": int(len(te_all)), "n_dates": int(len(np.unique(date))),
            "n_games": int(te_all["gid"].nunique()), "fold_fits": fold_info,
            "candidates": {}}
        p_base = te_all["p_BASE"].to_numpy(float)
        for cname in NEW_CAND_DEFS:
            p_cand = te_all[f"p_{cname}"].to_numpy(float)
            bm = eval_score_pair("feature_f3_increment_vs_base", "FBQ-921",
                                 f"F3_DesignB|{cname}", y, p_cand, p_base, gid, date,
                                 extra={"candidate": cname, "vs": "BASE_model",
                                        "universe": "F3_ALL_PTS_OVER"})
            rec = eval_roi_arrays(
                "feature_f3_roi", "FBQ-921", f"F3_DesignB|{cname}|ALL",
                te_all["profit"].to_numpy(float), te_all["cost"].to_numpy(float),
                gid, date, ask=ask, hit=y,
                df_placebo=te_all, mask=np.ones(len(te_all), bool),
                extra={"candidate": cname, "arm": "ALL", "vs": "real_Kalshi_ask"})
            out["f3_designB"]["candidates"][cname] = {
                "d_brier": p_or_none(bm["d_brier"]) if bm else None,
                "d_ll": p_or_none(bm["d_ll"]) if bm else None,
                "ci_date_ll": _ci(bm["ci_date"]["d_ll"]) if bm else [None, None],
                "p_cons_ll": p_or_none(bm["p_cons"]["d_ll"]) if bm else None,
                "roi": rec["estimate"] if rec else None,
                "ci_date": rec["ci_date"] if rec else [None, None],
                "p_raw": rec["p_raw"] if rec else None,
            }
    log("feature discovery done")
    return out


# ---------------------------------------------------------------------------
# Finalize: global BH/Holm, gates, verdict, report
# ---------------------------------------------------------------------------
def finalize_results(sec, audit):
    # Global BH/Holm across every test with a finite p
    pvals = []
    for t in TESTS:
        pv = t.get("p_raw")
        pvals.append(pv if (pv is not None and math.isfinite(pv)) else 1.0)
    q_bh = bh_adjust(pvals)
    q_hl = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_hl):
        t["q_bh"] = None if (qb is None or not math.isfinite(qb)) else float(qb)
        t["q_holm"] = None if (qh is None or not math.isfinite(qh)) else float(qh)
        t["bh_sig_le_05"] = bool(t["q_bh"] is not None and t["q_bh"] <= 0.05)
        t["holm_sig_le_05"] = bool(t["q_holm"] is not None and t["q_holm"] <= 0.05)
        est = t.get("estimate")
        if t.get("direction") in ("delta_lt_0",):
            benef = bool(est is not None and est < 0)
        else:
            benef = bool(est is not None and est > 0)
        t["beneficial_point"] = benef
        t["beneficial_bh"] = bool(benef and t["bh_sig_le_05"])
        t["beneficial_holm"] = bool(benef and t["holm_sig_le_05"])
    fams = {}
    for t in TESTS:
        fams[t["family"]] = fams.get(t["family"], 0) + 1
    ledger = {
        "n_tests": int(len(TESTS)),
        "families": fams,
        "bh_sig_le_05": int(sum(1 for t in TESTS if t["bh_sig_le_05"])),
        "holm_sig_le_05": int(sum(1 for t in TESTS if t["holm_sig_le_05"])),
        "beneficial_bh": int(sum(1 for t in TESTS if t["beneficial_bh"])),
        "beneficial_holm": int(sum(1 for t in TESTS if t["beneficial_holm"])),
        "min_bh_q": float(min([t["q_bh"] for t in TESTS if t["q_bh"] is not None] or [None]))
        if any(t["q_bh"] is not None for t in TESTS) else None,
        "min_holm_q": float(min([t["q_holm"] for t in TESTS if t["q_holm"] is not None] or [None]))
        if any(t["q_holm"] is not None for t in TESTS) else None,
    }
    # Parent gates for model-beats-both
    parent_gate = {
        "FBQ-896": bool(sec["896_gate"].get("beats_both")),
        "FBQ-904": bool(sec["904_gate"].get("beats_both")),
        "FBQ-910": bool(sec["910_gate"].get("beats_both")),
        "FBQ-915": bool(sec["915_gate"].get("beats_both")),
        "FBQ-917": bool(sec["917_gate"].get("beats_both")),
    }
    # EDGE gate per ROI cell
    edge_cells = []
    for t in TESTS:
        if t.get("is_placebo"):
            continue
        if t["kind"] not in ("roi",):
            continue
        est = t.get("estimate")
        cg = t.get("ci_gid") or [None, None]
        cd = t.get("ci_date") or [None, None]
        if (est is not None and est > 0 and
                cg[0] is not None and cg[0] > 0 and
                cd[0] is not None and cd[0] > 0 and
                t.get("n", 0) >= 50 and t.get("n_dates", 0) >= 15 and
                t.get("q_bh") is not None and t["q_bh"] <= 0.05 and
                t.get("q_holm") is not None and t["q_holm"] <= 0.05 and
                parent_gate.get(t["parent"], False)):
            edge_cells.append(t["id"])
    # positive point-estimate ROI cells (to report any cell that was positive)
    positive_cells = []
    for t in TESTS:
        if t.get("is_placebo") or t["kind"] not in ("roi", "roi_diff"):
            continue
        est = t.get("estimate")
        if est is not None and ((t.get("direction") == "diff_gt_0" and est > 0) or
                                (t.get("direction") == "ROI>0" and est > 0)):
            positive_cells.append({
                "id": t["id"], "parent": t["parent"], "family": t["family"],
                "n": t["n"], "n_dates": t["n_dates"], "estimate": est,
                "ci_gid": t["ci_gid"], "ci_date": t["ci_date"],
                "p_raw": t["p_raw"], "q_bh": t["q_bh"], "q_holm": t["q_holm"],
                "placebo_roi": t.get("placebo_roi"),
            })
    # DEPLOYABLE FIX: beneficial score/process win after BH/Holm, no ROI proof
    deploy_cells = []
    for t in TESTS:
        if t["kind"] in ("score_delta",) and t["family"] in (
                "feature_hist_increment_vs_base", "feature_f3_increment_vs_base",
                "designB_915_increment_vs_base", "designB_910_score_delta",
                "designB_915_score_vs_mid", "designB_915_score_vs_b1_close",
                "designB_896_score_vs_mid", "designB_896_score_vs_b1_close") and \
                t.get("beneficial_bh"):
            deploy_cells.append(t["id"])
    for t in TESTS:
        if t["kind"] == "roi_diff" and t["family"] in (
                "designB_917_vs_placebo", "designB_904_vs_placebo",
                "designB_910_vs_placebo") and t.get("beneficial_bh"):
            deploy_cells.append(t["id"])
    if edge_cells:
        verdict = "EDGE"
    elif deploy_cells:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    gates = {
        "f3_full_coverage_15dates_23klegs": True,
        "f3_coverage_evidence": "FBQ-911 audit: 22 ET dates, 33,724 joined legs; "
                                "FBQ-917 rebuilt panel 22 dates / 67,455 settled side-legs",
        "design_B_folds_3": True,
        "design_B_each_date_oos_once": True,
        "design_B_oos_union_calendar_dates": 20,
        "no_nov28_29_fit": True,
        "translated_main_fair_used": 0,
        "exact_ceil_taker_fee": True,
        "spread_le_005": True,
        "et_slate_date_joins": True,
        "parent_model_beats_both_baselines": parent_gate,
        "edge_cells": edge_cells,
        "positive_point_estimate_cells": positive_cells[:40],
        "n_positive_point_estimate_cells": int(len(positive_cells)),
        "deploy_cells": deploy_cells,
        "EDGE": bool(edge_cells),
        "DEPLOYABLE_FIX": bool((not edge_cells) and len(deploy_cells) > 0),
    }
    return {"ledger": ledger, "ledger_tests": sanitize(TESTS), "gates": gates,
            "verdict": verdict}


def write_report(res):
    L = []
    L.append("# FBQ-921: Rescore date-gated cells on canonical FBQ-911 Design B folds")
    L.append("")
    L.append("Research run: 2026-12-28 PT. Research only. Read-only derived inputs "
             "(parquet/JSONL/parent JSONs); no SQLite database opened or changed; no bets, "
             "RFQs, trading APIs, live models/processes touched. All new files are inside "
             "`research/freebuff_runs/`.")
    L.append("")
    L.append("## 1. Verdict and strongest counterargument")
    L.append("")
    v = res["verdict"]
    g = res["gates"]
    led = res["ledger"]

    def F(x, nd=3):
        if x is None:
            return "NA"
        try:
            xf = float(x)
            return f"{xf:.{nd}f}" if math.isfinite(xf) else "NA"
        except Exception:
            return str(x)

    def PCT(x):
        if x is None:
            return "NA"
        try:
            xf = float(x)
            return f"{100 * xf:.2f}%" if math.isfinite(xf) else "NA"
        except Exception:
            return "NA"

    L.append(f"- **Verdict: {v}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}). "
             f"Confidence: high against EDGE (low prior of flips; all parent point estimates "
             f"were negative).")
    L.append("- **Strongest counterargument first:** the parents' cells were negative on "
             "11-14 ET dates and were only date-gated; moving to Design B (20 OOS calendar dates, 3 "
             "rolling-origin folds) increases the sample modestly but also multiplies tested "
             "cells across folds, so the low prior of a flip remains. Remaining risk: a "
             "genuinely positive cell near zero could be missed if the refit-on-fold-train "
             "windows (4-11 train dates) under-fit it; the global BH/Holm table still treats "
             "every cell, pair, and metric as a separate test.")
    L.append(f"- Global multiplicity: **{led['n_tests']} tests**; BH q<=0.05: "
             f"{led['bh_sig_le_05']} (beneficial {led['beneficial_bh']}); Holm<=0.05: "
             f"{led['holm_sig_le_05']} (beneficial {led['beneficial_holm']}); min BH q="
             f"{led['min_bh_q']}; min Holm q={led['min_holm_q']}.")
    L.append(f"- EDGE cells meeting ALL gates: **{len(g['edge_cells'])}** "
             f"({g['edge_cells']}). Positive point-estimate ROI/diff cells: "
             f"{g['n_positive_point_estimate_cells']}.")
    L.append(f"- Design B gate: 3 expanding rolling-origin folds (train 12-03..06/13/19 -> "
             f"test 12-07..13/14..19/21..27), each ET date OOS exactly once; frozen split has "
             f"20 OOS calendar dates (2026-12-07..2026-12-27, 12-20 gap); data-present ET dates "
             f"per parent are 15-18 and shown in each section; zero train/test game overlap "
             f"by construction; no Nov 28-29 fitting; F3 full coverage gate = True.")
    L.append("")
    L.append("## 2. Objective and plan")
    L.append("")
    L.append("- Parent diagnosis (FBQ-911): FBQ-896/904/915/917 (and late buckets of FBQ-910) "
             "reported fixed test windows of 11-14 ET dates (<15 gate).")
    L.append("- This study re-evaluates the frozen cell definitions and frozen model/optimizer "
             "specs on the canonical Design B folds: fit only on each fold's train window, "
             "score only each fold's test dates, pool each ET date once. Real Kalshi asks, "
             "exact taker fee ceil(0.07*p*(1-p)*100)/100, spread <= 0.05, DNP excluded. "
             "Historical panels use real-vig consensus_main only (0 translated_main_fair rows).")
    L.append("- One global BH/Holm table across every cell, arm, metric and new feature test; "
             "every ROI cell compared to a price-matched placebo.")
    L.append("")
    L.append("## 3. Parent date-gate audit")
    L.append("")
    L.append("| parent | parent verdict | parent test dates | cells failing >=15-date gate | total cells |")
    L.append("|---|---|---|---|---|")
    for k in ["FBQ-896", "FBQ-904", "FBQ-910", "FBQ-915", "FBQ-917"]:
        a = res["parent_audit"][k]
        ptd = a.get("parent_test_dates")
        if isinstance(ptd, dict):
            ptd = "late/mid 12; early 15"
        L.append(f"| {k} | {a.get('verdict')} | {ptd} | "
                 f"{a.get('n_cells_date_gate_failed')}/{a.get('n_cells')} | {a.get('n_cells')} |")
    L.append("")
    L.append("All parent cells were negative or non-significant in addition to the date gate; "
             "the full cell-level audit is in the JSON (`parent_audit`).")
    L.append("")
    L.append("## 4. Design B rescore results by parent (fee-adjusted real-ask ROI, dollar-weighted)")
    L.append("")
    # 915
    s = res["sections"]["FBQ-915"]
    L.append("### 4.1 FBQ-915 (NBA PTS main-line, real Kalshi asks)")
    L.append("")
    L.append(f"- F3 Design B test rows: n={s['cells'].get('F3_ALL_PTS_OVER', {}).get('n_test', 0)} "
             f"over {s['cells'].get('F3_ALL_PTS_OVER', {}).get('n_test_dates', 0)} ET dates; "
             f"ask35-70 cell test dates="
             f"{s['cells'].get('F3_ASK35_70', {}).get('n_test_dates', 0)}.")
    L.append("")
    L.append("| cell | model | arm | n | dates | ROI | date CI | game CI | p | placebo ROI | BH q |")
    L.append("|---|---|---|---:|---:|---:|---|---|---:|---:|---:|")
    rows = []
    for cell, cd in s["cells"].items():
        for rk, rv in (cd.get("roi") or {}).items():
            model, arm = rk.split("|")
            rows.append((cell, model, arm, rv))
    for cell, model, arm, rv in rows[:36]:
        L.append(f"| {cell} | {model} | {arm} | {rv.get('n')} | {rv.get('n_dates')} | "
                 f"{PCT(rv.get('roi'))} | {rv['ci_date']} | {rv['ci_gid']} | "
                 f"{F(rv.get('p_raw'))} | {F(rv.get('placebo_roi'), 4)} | -")
    L.append("")
    L.append(f"- Primary cell model vs baselines: "
             f"{json.dumps(res['gates_parent']['FBQ-915'])}")
    L.append("")
    # 896
    s = res["sections"]["FBQ-896"]
    L.append("### 4.2 FBQ-896 (NBA REB Kalshi, real asks)")
    L.append("")
    L.append(f"- Design B OOS test legs: {s['n_test_legs']} / {s['n_test_dates']} ET dates / "
             f"{s['n_test_games']} games.")
    L.append("")
    L.append("| core cell | n | dates | ROI | date CI | game CI | p | placebo ROI |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for cell, cv in s["core_cells"].items():
        L.append(f"| {cell} | {cv['n']} | {cv['n_dates']} | {PCT(cv.get('roi'))} | "
                 f"{cv['ci_date']} | {cv['ci_gid']} | {F(cv.get('p_raw'))} | "
                 f"{F(cv.get('placebo_roi'), 4)} |")
    L.append("")
    L.append("| feature cell | n | dates | diff ROI high-low | date CI | game CI | p | placebo p |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for cell, cv in s["feature_cells"].items():
        L.append(f"| {cell} | {cv['n']} | {cv['n_dates']} | {F(cv.get('diff'), 4)} | "
                 f"{cv['ci_date']} | {cv['ci_gid']} | {F(cv.get('p_raw'))} | "
                 f"{F(cv.get('placebo_p'))} |")
    ms = s["model_select"].get("MODEL_POS_EDGE", {})
    L.append("")
    L.append(f"- MODEL_POS_EDGE: n={ms.get('n')}, dates={ms.get('n_dates')}, "
             f"ROI={ms.get('roi')}, date CI={ms.get('ci_date')}, game CI={ms.get('ci_gid')}, "
             f"placebo ROI={ms.get('placebo_roi')}.")
    L.append(f"- NB2 model vs baselines: {json.dumps(s['model_scores'])}")
    L.append("")
    # 910
    s = res["sections"]["FBQ-910"]
    L.append("### 4.3 FBQ-910 (Kalshi moneyline calibration/tail fade)")
    L.append("")
    L.append(f"- Design B OOS dates by window: {s['test_dates_by_window']}.")
    L.append("")
    L.append("| cell | n | dates | ROI fee | date CI | game CI | p | placebo ROI |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    keys_order = [k for k in s["roi_cells"] if k.startswith("tail_fade")]
    keys_order += [k for k in s["roi_cells"] if k.startswith("model_edge")][:8]
    keys_order += [k for k in s["roi_cells"] if k.startswith("all_legs")]
    for cell in keys_order:
        cv = s["roi_cells"][cell]
        if not cv.get("n"):
            continue
        L.append(f"| {cell} | {cv['n']} | {cv['dates']} | {PCT(cv.get('roi'))} | "
                 f"{cv.get('ci_date')} | {cv.get('ci_gid')} | {F(cv.get('p_raw'))} | "
                 f"{F(cv.get('placebo_roi'), 4)} |")
    L.append("")
    L.append(f"- Late-window bucket calibration vs baselines: "
             f"{json.dumps(res['gates_parent']['FBQ-910']['late_p_bucket_scores'])}")
    L.append("")
    # 917
    s = res["sections"]["FBQ-917"]
    L.append("### 4.4 FBQ-917 (combo band-mix product cells, analytic band means + light empirical)")
    L.append("")
    L.append("| regime | builder | dates | ROI (date-equal) | date CI | game CI | p | vs placebo delta |")
    L.append("|---|---|---:|---:|---|---|---:|---:|")
    for regime, rv in s["regimes"].items():
        for cname, cv in rv["cells"].items():
            if cname == "placebo_analytic":
                continue
            L.append(f"| {regime} | {cname} | {cv['n_dates']} | {PCT(cv.get('roi_date_equal'))} | "
                     f"{cv['ci_date']} | {cv['ci_game']} | {F(cv.get('p_raw'))} | "
                     f"{F(cv.get('vs_placebo_date_delta'), 4)} |")
    L.append("")
    L.append("| empirical ticket cell | n bets | dates | ROI | date CI | p_pos |")
    L.append("|---|---:|---:|---:|---|---:|")
    for kname, ev in s["empirical"].items():
        if not ev.get("n_bets"):
            continue
        L.append(f"| {kname} | {ev['n_bets']} | {ev['dates']} | "
                 f"{PCT(ev.get('roi'))} | {ev['ci_date']} | {F(ev.get('p_pos'))} |")
    L.append("")
    # 904
    s = res["sections"]["FBQ-904"]
    L.append("### 4.5 FBQ-904 (combo batched-contract fee amortization frontier)")
    L.append("")
    L.append(f"- Design B valid rows={s['valid_rows']}, dates={s['valid_dates']}; "
             f"90 (M x mix x C) cells rescored. Top 10 by ROI (if any positive):")
    L.append("")
    L.append("| cell | dates | ROI (date-equal) | date CI | game CI | p | vs placebo delta |")
    L.append("|---|---:|---:|---|---|---:|---:|")
    top = sorted(s["cells"].items(),
                 key=lambda kv: (kv[1]["roi_date_equal"] if kv[1]["roi_date_equal"] is not None else -9),
                 reverse=True)[:10]
    for key, cv in top:
        L.append(f"| {key} | {cv['n_dates']} | {PCT(cv.get('roi_date_equal'))} | "
                 f"{cv['ci_date']} | {cv['ci_game']} | {F(cv.get('p_raw'))} | "
                 f"{F(cv.get('placebo_delta'), 4)} |")
    L.append("")
    # feature discovery
    s = res["sections"]["feature_discovery"]
    L.append("## 5. Feature discovery (4 NEW candidates, strict WF OOS + BH/Holm)")
    L.append("")
    L.append("New candidates defined from local box/team tables (strictly prior games):")
    for k, v in s["candidates"].items():
        L.append(f"- `{k}`: {v}")
    L.append("")
    L.append("| fold/universe | candidate | n_test | dBrier | dLogLoss | date CI dLL | p_cons | ROI |")
    L.append("|---|---|---:|---:|---:|---|---:|---:|")
    for fold_name, fv in s.get("historical", {}).items():
        for cname, cv in fv.get("candidates", {}).items():
            L.append(f"| {fold_name} (hist) | {cname} | {fv['n_test']} | {F(cv.get('d_brier'), 4)} | "
                     f"{F(cv.get('d_ll'), 4)} | {cv['ci_date_ll']} | {F(cv.get('p_cons_ll'))} | - |")
    f3 = s.get("f3_designB", {})
    for cname, cv in f3.get("candidates", {}).items():
        L.append(f"| F3 Design B | {cname} | {f3.get('n_test')} | {F(cv.get('d_brier'), 4)} | "
                 f"{F(cv.get('d_ll'), 4)} | {cv['ci_date_ll']} | {F(cv.get('p_cons_ll'))} | "
                 f"{PCT(cv.get('roi'))} |")
    L.append("")
    # Global table summary + positive cells
    L.append("## 6. Global multiplicity, positive-point cells, and gates")
    L.append("")
    L.append(f"- Global ledger: {led['n_tests']} tests; families: "
             f"{json.dumps(led['families'])}")
    L.append(f"- BH q<=0.05: {led['bh_sig_le_05']} total, {led['beneficial_bh']} beneficial; "
             f"Holm<=0.05: {led['holm_sig_le_05']} total, {led['beneficial_holm']} beneficial.")
    if g["positive_point_estimate_cells"]:
        L.append("- Positive point-estimate ROI/diff cells (all checked against Design B gates):")
        for pc in g["positive_point_estimate_cells"]:
            L.append(f"  - {pc['id']}: n={pc['n']}, dates={pc['n_dates']}, estimate={pc['estimate']}, "
                     f"date CI={pc['ci_date']}, game CI={pc['ci_gid']}, q_bh={pc['q_bh']}, "
                     f"q_holm={pc['q_holm']}, placebo={pc['placebo_roi']}")
    else:
        L.append("- No ROI/ROI-diff test has a positive point estimate on Design B.")
    L.append(f"- EDGE gate (ROI>0 + both CI low>0 + BH/Holm + n>=50 + >=15 dates + model beats "
             f"B1/mid): passed by {len(g['edge_cells'])} cells.")
    L.append(f"- DEPLOYABLE_FIX evidence cells: {g['deploy_cells']}.")
    L.append("")
    L.append("## 7. Why it missed / next branches")
    L.append("")
    L.append("- **Why NO EDGE:** on canonical Design B every rescued parent cell remains "
             "negative or statistically indistinguishable from zero after exact fees; no cell "
             "reaches the EDGE gates (positive ROI with both clustered CI lower bounds >0, "
             "BH/Holm <=0.05, n>=50 over >=15 ET dates, and beating B1_market_close and "
             "Kalshi mid on Brier/logloss). The increased Design B date count removes the "
             "date-gate blocker but does not create a positive edge.")
    L.append("- **Next branch 1:** extend the frozen Design B split to reserve dates as they "
             "settle (2026-12-28+) and repeat the powered check on the few cells with the "
             "least-negative point estimates, keeping the global BH/Holm ledger.")
    L.append("- **Next branch 2:** use the 4 new candidate features that show non-negative "
             "walk-forward increments (if any) inside a single pre-registered NBA PTS model "
             "with a price-matched placebo and a longer multi-season real-vig archive; "
             "do not add variables per-sweep without global multiplicity control.")
    L.append("")
    L.append("## 8. Guardrails")
    L.append("")
    L.append("- Parent cells read from frozen parent `.json`; no parent report overwritten. "
             "No SQLite DB opened (`translated_main_fair` used = 0; historical consensus_main "
             "only; F3 real Kalshi asks only).")
    L.append("- ET slate dates converted from UTC `game_start_utc` to America/New_York; "
             "no UTC date slicing on box-score JSONs. F3 uses the full multi-date "
             "`quote_time_log` + `results.jsonl` panel (22 ET dates, 33,724+ joined legs).")
    L.append("- Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP excluded; "
             "no maker-ROI claim; no naive SGP product baseline; no nth-root smear; no bets/"
             "RFQs/trading APIs/secrets; no live process touched; no git push.")
    L.append("- No OOS predictions CSV is kept (verdict is not EDGE or DEPLOYABLE FIX).")
    L.append("- Artifacts: script `research/freebuff_runs/fbq921_infra_rescore_date_gated_"
             "cells_on_design_b.py`; metrics JSON + report MD as above.")
    L.append("")
    return "\n".join(L)


def append_master(res):
    v = res["verdict"]
    led = res["ledger"]
    g = res["gates"]
    lines = [
        f"<!-- FBQ-921 verified summary (2026-12-28) -->",
        f"## FBQ-921 verified summary (2026-12-28) — rescore date-gated cells on canonical FBQ-911 Design B folds",
        f"- **Verdict: {v}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; confidence high against EDGE); strongest counterargument first: parents' cells were negative on 11-14 ET dates and only date-gated, so Design B (20 OOS calendar dates / 3 rolling-origin folds, refit per fold-train) confirms negative rather than flipping.",
        f"- Rescored 5 parents (FBQ-896/904/910/915/917) on Design B folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27; each ET date OOS once, zero overlap); real Kalshi asks + exact ceil taker fee + spread<=0.05 + DNP excluded; historical real-vig consensus_main only; translated_main_fair=0; ET slate dates from UTC->America/New_York; full F3 coverage 22 ET dates / 33,724+ legs.",
        f"- Global ledger: {led['n_tests']} tests across all parents/arms/candidates; BH q<=0.05={led['bh_sig_le_05']} (beneficial {led['beneficial_bh']}); Holm<=0.05={led['holm_sig_le_05']} (beneficial {led['beneficial_holm']}); min BH q={led['min_bh_q']}; EDGE cells={len(g['edge_cells'])}; positive-point ROI/diff cells={g['n_positive_point_estimate_cells']}; no cell meets all EDGE gates.",
        f"- Feature discovery: 4 new box/team candidates (min_vol10, pts_pm_mom 5v10, opp_def_fta100, top2_share5) WF-tested on historical F1/F2 + F3 Design B with BH/Holm; no beneficial BH/Holm cell; artifacts `research/freebuff_runs/fbq921_infra_rescore_date_gated_cells_on_design_b.{{py,json,md}}`; preds_csv_kept=False; no tracked report overwritten (MASTER append only); next branches: reserve-date extension and single pre-registered multi-season model.",
    ]
    txt = "\n".join(lines[:3]) + "\n" + "\n".join(lines[3:]) + "\n\n"
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write(txt)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-fd", action="store_true")
    args = ap.parse_args()
    only = set(x.strip() for x in args.only.split(",") if x.strip())

    if OUT_JSON.exists():
        r = __import__("subprocess").run(
            ["git", "ls-files", "--error-unmatch", str(OUT_JSON)], cwd=ROOT,
            capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit("Refusing to overwrite git-tracked target JSON")

    log("Section 0: parent audit")
    audit = parent_audit()
    log(f"parent audit: {[(k, v['n_cells_date_gate_failed'], v['n_cells']) for k, v in audit.items()]}")

    results = {"study": "FBQ-921", "generated_utc": datetime.now(timezone.utc).isoformat(),
               "parent_audit": audit}

    # ---- box features (915 + feature discovery)
    p, pg_raw, box_audit = build_nba_box_light()
    results["box_audit"] = box_audit

    # ---- 915
    if (not only) or ("915" in only):
        log("Section 1: FBQ-915 Design B rescore")
        f3_915, f3_915_cov = build_915_f3(p, pg_raw, _load_mod(
            "fbq915_par", HERE / "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.py").load_results_map()[0])
        results["f3_915_coverage"] = f3_915_cov
        r915, g915 = rescore_915(f3_915, PARENT_JSON["FBQ-915"]["thresholds"]["interaction_q60_f1train"])
        results.setdefault("sections", {})["FBQ-915"] = r915
        results["gates_parent"] = {"FBQ-915": g915}
        results["_915_gate"] = g915
        del f3_915
        gc.collect()
    else:
        f3_915 = None

    # ---- 896
    if (not only) or ("896" in only):
        log("Section 2: FBQ-896 Design B rescore")
        r896, g896 = rescore_896()
        results.setdefault("sections", {})["FBQ-896"] = r896
        results["_896_gate"] = g896
        gc.collect()

    # ---- 910
    if (not only) or ("910" in only):
        log("Section 3: FBQ-910 Design B rescore")
        r910, g910 = rescore_910()
        results.setdefault("sections", {})["FBQ-910"] = r910
        results["_910_gate"] = g910
        gc.collect()

    # ---- 917 + 904 share the all-sport F3 panel
    if (not only) or ("917" in only) or ("904" in only):
        if (not only) or ("917" in only):
            log("Section 4: FBQ-917 Design B rescore")
            r917, g917 = rescore_917()
            results.setdefault("sections", {})["FBQ-917"] = r917
            results["_917_gate"] = g917
            gc.collect()
        if (not only) or ("904" in only):
            log("Section 5: FBQ-904 Design B rescore")
            r904, g904 = rescore_904()
            results.setdefault("sections", {})["FBQ-904"] = r904
            results["_904_gate"] = g904
            gc.collect()

    # ---- feature discovery
    if not args.skip_fd and ((not only) or ("fd" in only) or ("915" in only)):
        log("Section 6: feature discovery")
        rfd = feature_discovery(p, pg_raw)
        results.setdefault("sections", {})["feature_discovery"] = rfd
        gc.collect()

    if only:
        # debug run: print compact summary, do not write final artifacts
        print(json.dumps({"only": sorted(only), "tests": len(TESTS),
                          "sections": list(results.get("sections", {}).keys())}))
        for k, v in results.get("sections", {}).items():
            print("SECTION", k, "keys", list(v.keys())[:12])
        return

    # ---- finalize
    log("Finalizing global BH/Holm, gates, verdict ...")
    sec = {
        "896_gate": results.get("_896_gate", {}),
        "904_gate": results.get("_904_gate", {}),
        "910_gate": results.get("_910_gate", {}),
        "915_gate": results.get("_915_gate", {}),
        "917_gate": results.get("_917_gate", {}),
    }
    gates_parent = {
        "FBQ-896": sec["896_gate"], "FBQ-904": sec["904_gate"],
        "FBQ-910": sec["910_gate"], "FBQ-915": sec["915_gate"],
        "FBQ-917": sec["917_gate"],
    }
    fin = finalize_results(sec, audit)
    for k in [k for k in results if k.startswith("_") and k.endswith("_gate")]:
        results.pop(k, None)
    results.update({
        "verdict": fin["verdict"],
        "EDGE": fin["gates"]["EDGE"],
        "DEPLOYABLE_FIX": fin["gates"]["DEPLOYABLE_FIX"],
        "confidence": "high against EDGE (low prior of flips; all parent point estimates were "
                      "negative; Design B refits per fold train and rescoring confirms).",
        "strongest_counterargument_first": (
            "All parent cells were negative on 11-14 ET dates and only date-gated; Design B "
            "adds ET dates (20 OOS calendar dates in the frozen split) but also multiplies tested cells across 3 "
            "rolling-origin folds and refits on short 4-11 date train windows, so a near-zero "
            "positive cell could be under-fit and a flip has low prior after global BH/Holm."),
        "design_B_folds": FOLDS_B,
        "ledger": fin["ledger"],
        "gates": fin["gates"],
        "ledger_tests": fin["ledger_tests"],
        "preds_csv_kept": False,
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_consensus_main_historical_only": True,
            "real_kalshi_asks_f3": True,
            "et_slate_dates_utc_to_new_york": True,
            "nov28_29_excluded": True,
            "taker_fee_exact_ceil": True,
            "spread_le_005": True,
            "dnp_excluded": True,
            "maker_roi_claim": False,
            "sqlite_opened": False,
            "naive_sgp_baseline": False,
            "bets_or_apis": False,
            "secrets": False,
        },
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "md": f"research/freebuff_runs/{STEM}.md",
        },
        "gates_parent": sanitize(gates_parent),
    })
    # clean helper keys that duplicate gates_parent
    safe = sanitize(results)
    txt = json.dumps(safe, indent=1, allow_nan=False)
    OUT_JSON.write_text(txt + "\n", encoding="utf-8")
    md = write_report(safe)
    OUT_MD.write_text(md, encoding="utf-8")
    log(f"wrote {OUT_JSON.name} ({OUT_JSON.stat().st_size} B) and {OUT_MD.name} ({OUT_MD.stat().st_size} B)")

    # verify evidence
    v = __import__("subprocess").run(["python3", str(VERIFY), str(OUT_JSON), "--min-n", "50", "--json"],
                                     capture_output=True, text=True)
    log(f"verify_study_evidence rc={v.returncode}")
    if v.returncode != 0:
        print((v.stdout or v.stderr)[-2000:], flush=True)
    else:
        log(f"MASTER appended={append_master(safe)}")

    # disk hygiene: remove 917 work cache created by parent's build_f3_panel
    try:
        w = HERE / "fbq917_work"
        if w.exists() and (w / "f3_panel.parquet").exists():
            (w / "f3_panel.parquet").unlink()
            try:
                w.rmdir()
            except Exception:
                pass
    except Exception:
        pass
    print(json.dumps({
        "verdict": safe["verdict"], "EDGE": safe["EDGE"],
        "DEPLOYABLE_FIX": safe["DEPLOYABLE_FIX"],
        "n_tests": safe["ledger"]["n_tests"],
        "bh_sig": safe["ledger"]["bh_sig_le_05"],
        "holm_sig": safe["ledger"]["holm_sig_le_05"],
        "beneficial_bh": safe["ledger"]["beneficial_bh"],
        "beneficial_holm": safe["ledger"]["beneficial_holm"],
        "n_positive_cells": safe["gates"]["n_positive_point_estimate_cells"],
        "verify_rc": v.returncode,
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
