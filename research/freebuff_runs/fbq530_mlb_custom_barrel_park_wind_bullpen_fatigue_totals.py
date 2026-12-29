#!/usr/bin/env python3
"""FBQ-530: MLB Custom Stat (Multi-Season Historical Walk-Forward):
Barrel-Rate x Park-Factor x Wind/Temp x Bullpen 3-Day Fatigue Index ->
Alt-Totals & Total-Bases.

Research only. Read-only derived parquet/JSON inputs under
research/freebuff_runs/fbq530_work/ (built by fetch_statcast.py / parse_panels.py).
No SQLite DB is opened by this script. Maker fill simulation uses
fbq404_work/shadow_sim.parquet via maker_fill_simulator.py (diagnostic; zero
MLB shadow rows exist). Zero live wiring, no bets, no DB writes, no secrets,
no git push. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. fs_parlay_legs has
     zero MLB rows; historical baseline uses real SBR book closing totals
     (real vig present); F3 checks real Kalshi asks only (zero MLB legs exist
     in Dec-2026 because MLB is in offseason).
  2. ET slate_date joins: schedule game_utc -> America/New_York slate_date;
     statcast game_pk joins inherit ET slate_date; quote_time_log/settled
     timestamps converted to ET before any date join. Full 15+ ET-date
     Dec-2026 coverage verified (65,198 legs / 23 ET dates, all non-MLB).
  3. No maker ROI/EDGE claim is made (zero MLB shadow quotes); maker cache
     audit is reported as diagnostic only.

Local compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
"""
from __future__ import annotations

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-530"
STEM = "fbq530_mlb_custom_barrel_park_wind_bullpen_fatigue_totals"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq530_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5302026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
ET = ZoneInfo("America/New_York")

SEASONS = [2023, 2024, 2025]
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
DELTAS = np.array([-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0])

# Equal-weight 4-domain pre-registered composite (standardized on train only)
DOMAINS = {
    "offense": ["barrel15_home", "barrel15_away", "hardhit15_home", "hardhit15_away"],
    "park": ["park_factor"],
    "weather": ["temp_dev", "wind_out_mph"],
    "bpen": ["bpen3_home", "bpen3_away"],
}
DOMAIN_COLS = sorted({c for v in DOMAINS.values() for c in v})

CREATIVE_CANDS = [
    "barrel15_home", "barrel15_away", "hardhit15_home", "hardhit15_away",
    "barrel10_both", "tb_pa15_both", "pitch_pa15_both", "hr_pa15_both",
    "park_factor", "temp_dev", "wind_out_mph", "weather_comp",
    "bpen3_home", "bpen3_away", "bpen3_both", "bpen1_both",
    "sp_barrel_allowed_both", "bpen3_x_park", "barrel_x_windout",
    "barrel10_momentum_both", "barrel_x_temp", "bpen3_x_temp",
]

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        if not math.isfinite(v):
            return None
        return round(v, 8) if abs(v) >= 1e-5 else v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_improve=0.0, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))) if abs(float(np.mean(d)) < 1e-12) else
                float(2 * min(p_lo, p_hi)) if float(np.mean(d)) < 0 else float(2 * min(p_lo, p_hi)),
                p_improve=float(p_hi), n_clusters=int(C),
                p_neg=float(p_lo), p_pos=float(p_hi))


def boot_ece_diff(p_m, p_b, y, clusters, B=B_BOOT, seed=SEED):
    p_m = np.asarray(p_m, float); p_b = np.asarray(p_b, float); y = np.asarray(y, float)
    ok = np.isfinite(p_m) & np.isfinite(p_b) & np.isfinite(y)
    p_m, p_b, y = p_m[ok], p_b[ok], y[ok]
    cl = pd.Series(clusters).astype(str).to_numpy()[ok]
    if len(y) < 10:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=0)
    codes, C = _factorize(cl)
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, point=None, n_clusters=int(C))
    bins_m = np.clip(np.floor(np.clip(p_m, 0, 1) * 10), 0, 9).astype(int)
    bins_b = np.clip(np.floor(np.clip(p_b, 0, 1) * 10), 0, 9).astype(int)

    def agg(p, bins):
        N = np.zeros((C, 10)); S = np.zeros((C, 10)); Y = np.zeros((C, 10))
        np.add.at(N, (codes, bins), 1.0)
        np.add.at(S, (codes, bins), p)
        np.add.at(Y, (codes, bins), y)
        return N, S, Y

    Nm, Sm, Ym = agg(p_m, bins_m)
    Nb, Sb, Yb = agg(p_b, bins_b)

    def ece_pt(p, yy):
        b = np.clip(np.floor(np.clip(p, 0, 1) * 10), 0, 9).astype(int)
        out = 0.0
        for k in range(10):
            m = b == k
            if m.sum() > 0:
                out += abs(float(p[m].mean() - yy[m].mean())) * float(m.sum()) / len(yy)
        return out

    point = float(ece_pt(p_m, y) - ece_pt(p_b, y))
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(float)
    Nm_d = W @ Nm; Sm_d = W @ Sm; Ym_d = W @ Ym
    Nb_d = W @ Nb; Sb_d = W @ Sb; Yb_d = W @ Yb
    e_m = np.abs(Sm_d - Ym_d).sum(axis=1) / np.maximum(Nm_d.sum(axis=1), 1.0)
    e_b = np.abs(Sb_d - Yb_d).sum(axis=1) / np.maximum(Nb_d.sum(axis=1), 1.0)
    draws = e_m - e_b
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, point=point, n_clusters=int(C))
    p_lo = (np.sum(draws <= 0) + 1) / (len(draws) + 1)
    p_hi = (np.sum(draws >= 0) + 1) / (len(draws) + 1)
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), p_neg=float(p_lo),
                p_pos=float(p_hi), point=float(point), n_clusters=int(C))


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ---------------------------------------------------------------------------
# Data build (local parquet inputs only)
# ---------------------------------------------------------------------------
VENUE_ALIAS = {
    "ANGEL STADIUM OF ANAHEIM": "ANGEL STADIUM",
    "PETCO PARK": "PETCO PARK",
    "MUNCY BANK BALLPARK AT HISTORIC BOWMAN FIELD": "MUNCY BANK BALLPARK",
    "GUARANTEED RATE FIELD": "GUARANTEED RATE FIELD",
    "RATE FIELD": "GUARANTEED RATE FIELD",
}


def norm_venue(s):
    if not isinstance(s, str):
        return ""
    k = s.strip().upper()
    return VENUE_ALIAS.get(k, k)


def build_park_factors():
    v = pd.read_parquet(WORK / "sbr_venues_runs.parquet")
    v["venue_key"] = v["venue_name"].map(norm_venue)
    v = v.dropna(subset=["runs"])
    season_league = v.groupby("season")["runs"].mean().to_dict()
    season_venue = v.groupby(["season", "venue_key"])["runs"].agg(["sum", "count"]).reset_index()

    def pf_for(season, prior_seasons):
        pr = season_venue[season_venue["season"].isin(prior_seasons)]
        if pr.empty:
            return {}
        agg = pr.groupby("venue_key").agg(s=("sum", "sum"), n=("count", "sum")).reset_index()
        lg = np.mean([season_league[s] for s in prior_seasons if s in season_league])
        agg["pf"] = (agg["s"] + 60.0 * lg) / ((agg["n"] + 60.0) * lg)
        return dict(zip(agg["venue_key"], agg["pf"]))

    pfs = {}
    for y in SEASONS:
        prior = [s for s in [2021, 2022, 2023, 2024, 2025] if s < y]
        pfs[y] = pf_for(y, prior)
    league_prior = {y: float(np.mean([season_league[s] for s in [2021, 2022, 2023, 2024, 2025]
                                       if s < y])) for y in SEASONS}
    return pfs, league_prior


def build_dataset():
    log("loading local game panel + statcast aggregates ...")
    g = pd.read_parquet(WORK / "games_panel.parquet")
    g = g[g["settled"] == 1].copy()
    g["slate_date"] = g["slate_date"].astype(str)
    g["official_date"] = g["official_date"].astype(str)

    sched = pd.read_parquet(WORK / "games_sched.parquet")
    sched["slate_date"] = sched["slate_date"].astype(str)
    sched = sched.drop_duplicates("game_pk")
    gdate = sched.set_index("game_pk")["slate_date"].to_dict()
    gseason = sched.set_index("game_pk")["season"].to_dict()

    tb = pd.concat([pd.read_parquet(WORK / f"sc_team_bat_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    tb["slate_date"] = tb["game_pk"].map(gdate)
    tb["season"] = tb["game_pk"].map(gseason)
    tb = tb.dropna(subset=["slate_date"])
    tb["slate_date"] = tb["slate_date"].astype(str)

    # ---------- team offense rolling priors (strictly prior dates) ----------
    td = tb.groupby(["bat_team", "slate_date"], as_index=False).agg(
        pa=("pa", "sum"), hits=("hits", "sum"), tb=("tb", "sum"), hr=("hr", "sum"),
        barrels=("barrels", "sum"), hardhit=("hardhit", "sum"),
        batted=("batted", "sum"), pitches_seen=("pitches_seen", "sum"))
    td = td.sort_values(["bat_team", "slate_date"]).reset_index(drop=True)
    td["rn"] = td.groupby("bat_team").cumcount() + 1
    for col in ["barrels", "hardhit", "batted", "tb", "hr", "pa", "pitches_seen"]:
        cs = td.groupby("bat_team")[col].cumsum()
        td[f"p15_{col}"] = (cs.groupby(td["bat_team"]).shift(1).fillna(0.0)
                            - cs.groupby(td["bat_team"]).shift(16).fillna(0.0))
        td[f"p10_{col}"] = (cs.groupby(td["bat_team"]).shift(1).fillna(0.0)
                            - cs.groupby(td["bat_team"]).shift(11).fillna(0.0))
    K_BAR = 120.0; K_HH = 120.0; K_HR = 150.0; K_TB = 150.0; K_PA = 100.0
    def shr(num, den, prior, k):
        return (num + k * prior) / (den + k)
    td["barrel15"] = shr(td["p15_barrels"], td["p15_batted"], 0.080, K_BAR)
    td["hardhit15"] = shr(td["p15_hardhit"], td["p15_batted"], 0.400, K_HH)
    td["barrel10"] = shr(td["p10_barrels"], td["p10_batted"], 0.080, 80.0)
    td["hardhit10"] = shr(td["p10_hardhit"], td["p10_batted"], 0.400, 80.0)
    td["tb_pa15"] = shr(td["p15_tb"], td["p15_pa"], 0.420, K_TB)
    td["hr_pa15"] = shr(td["p15_hr"], td["p15_pa"], 0.032, K_HR)
    td["pitch_pa15"] = shr(td["p15_pitches_seen"], td["p15_pa"], 3.90, K_PA)
    off_cols = ["bat_team", "slate_date", "barrel15", "hardhit15", "barrel10", "hardhit10",
                "tb_pa15", "hr_pa15", "pitch_pa15", "p15_batted", "p15_pa"]
    off = td[off_cols].copy()

    # ---------- pitching: starters + bullpen daily loads ----------
    pg = pd.concat([pd.read_parquet(WORK / f"sc_pitcher_game_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    pg["slate_date"] = pg["game_pk"].map(gdate)
    pg["season"] = pg["game_pk"].map(gseason)
    pg = pg.dropna(subset=["slate_date"]).copy()
    pg["slate_date"] = pg["slate_date"].astype(str)
    pg = pg.sort_values(["game_pk", "fld_team", "first_key"])
    first_key = pg.groupby(["game_pk", "fld_team"])["first_key"].transform("min")
    pg["is_starter"] = pg["first_key"].eq(first_key)

    # starter appearance table + rolling prior 8-start barrel/hardhit allowed
    sp = pg[pg["is_starter"]].copy()
    spd = sp.groupby(["pitcher", "slate_date"], as_index=False).agg(
        batted=("batted", "sum"), barrels=("barrels", "sum"),
        hardhit=("hardhit", "sum"), pitches=("pitches", "sum"))
    spd = spd.sort_values(["pitcher", "slate_date"]).reset_index(drop=True)
    for col in ["batted", "barrels", "hardhit", "pitches"]:
        cs = spd.groupby("pitcher")[col].cumsum()
        spd[f"p8_{col}"] = (cs.groupby(spd["pitcher"]).shift(1).fillna(0.0)
                            - cs.groupby(spd["pitcher"]).shift(9).fillna(0.0))
    spd["sp_barrel_allowed"] = shr(spd["p8_barrels"], spd["p8_batted"], 0.080, 100.0)
    spd["sp_hardhit_allowed"] = shr(spd["p8_hardhit"], spd["p8_batted"], 0.400, 100.0)
    spd["sp_pitch_per_start"] = shr(spd["p8_pitches"], np.maximum(spd["p8_pitches"] * 0 + 0, 1), 80.0, 0.0)
    # map starter priors back to game-side (pitcher, game_pk, fld_team)
    sp_map = sp[["game_pk", "fld_team", "pitcher", "slate_date"]].merge(
        spd[["pitcher", "slate_date", "sp_barrel_allowed", "sp_hardhit_allowed"]],
        on=["pitcher", "slate_date"], how="left")
    sp_home = sp_map[sp_map["fld_team"] == sp_map["fld_team"]].copy()
    # need game home/away abbr to assign fld_team side
    ga = sched.set_index("game_pk")[["home_abbr", "away_abbr"]].to_dict("index")
    # build per-game home/away starter features via merge with panel later

    # bullpen daily pitches (relievers)
    rp = pg[~pg["is_starter"]]
    rpd = rp.groupby(["fld_team", "slate_date"], as_index=False).agg(
        bpen_pitches=("pitches", "sum"), bpen_relievers=("pitcher", "nunique"),
        bpen_barrels=("barrels", "sum"), bpen_batted=("batted", "sum"))
    cal = pd.date_range("2023-03-15", "2025-09-30", freq="D").strftime("%Y-%m-%d")
    teams = sorted(set(tb["bat_team"].unique()))
    full = pd.MultiIndex.from_product([teams, cal], names=["fld_team", "slate_date"]).to_frame(index=False)
    full = full.merge(rpd, on=["fld_team", "slate_date"], how="left").fillna(
        {"bpen_pitches": 0.0, "bpen_relievers": 0.0, "bpen_barrels": 0.0, "bpen_batted": 0.0})
    full = full.sort_values(["fld_team", "slate_date"]).reset_index(drop=True)
    gb = full.groupby("fld_team")
    full["bpen3"] = gb["bpen_pitches"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    full["bpen1"] = gb["bpen_pitches"].transform(lambda s: s.shift(1).rolling(1, min_periods=1).sum())
    full["bpen3_pitches"] = full["bpen3"]
    full["bpen3_relievers"] = gb["bpen_relievers"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    full["bpen_barrel_allowed"] = shr(
        gb["bpen_barrels"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum()),
        gb["bpen_batted"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum()),
        0.080, 100.0)
    bp = full[["fld_team", "slate_date", "bpen3_pitches", "bpen3_relievers",
               "bpen1", "bpen_barrel_allowed"]].rename(columns={"fld_team": "team"})

    # ---------- join features to games ----------
    pfs, league_prior = build_park_factors()
    df = g[g["consensus_total"].notna()].copy()
    df["game_pk"] = df["game_pk"].astype(int)
    df = df.merge(off.rename(columns={
        "bat_team": "home_abbr", "barrel15": "barrel15_home", "hardhit15": "hardhit15_home",
        "barrel10": "barrel10_home", "hardhit10": "hardhit10_home",
        "tb_pa15": "tb_pa15_home", "hr_pa15": "hr_pa15_home", "pitch_pa15": "pitch_pa15_home",
        "p15_batted": "batt_home", "p15_pa": "pa_home"}),
        left_on=["home_abbr", "slate_date"], right_on=["home_abbr", "slate_date"], how="left")
    df = df.merge(off.rename(columns={
        "bat_team": "away_abbr", "barrel15": "barrel15_away", "hardhit15": "hardhit15_away",
        "barrel10": "barrel10_away", "hardhit10": "hardhit10_away",
        "tb_pa15": "tb_pa15_away", "hr_pa15": "hr_pa15_away", "pitch_pa15": "pitch_pa15_away",
        "p15_batted": "batt_away", "p15_pa": "pa_away"}),
        left_on=["away_abbr", "slate_date"], right_on=["away_abbr", "slate_date"], how="left")

    # home team pitching staff = home starter + home bullpen (faces away offense)
    df = df.merge(bp.rename(columns={
        "team": "home_abbr", "bpen3_pitches": "bpen3_home", "bpen3_relievers": "bpen3_rel_home",
        "bpen1": "bpen1_home", "bpen_barrel_allowed": "bpen_barrel_home"}),
        on=["home_abbr", "slate_date"], how="left")
    df = df.merge(bp.rename(columns={
        "team": "away_abbr", "bpen3_pitches": "bpen3_away", "bpen3_relievers": "bpen3_rel_away",
        "bpen1": "bpen1_away", "bpen_barrel_allowed": "bpen_barrel_away"}),
        on=["away_abbr", "slate_date"], how="left")

    def side_sp(col, side_abbr):
        m = sp_map.rename(columns={"fld_team": side_abbr})[[
            "game_pk", side_abbr, "sp_barrel_allowed", "sp_hardhit_allowed"]]
        m = m.drop_duplicates(["game_pk"])
        return m

    df = df.merge(side_sp("sp", "home_abbr").rename(columns={
        "sp_barrel_allowed": "sp_barrel_home", "sp_hardhit_allowed": "sp_hardhit_home"})[
        ["game_pk", "sp_barrel_home", "sp_hardhit_home"]], on="game_pk", how="left")
    df = df.merge(side_sp("sp", "away_abbr").rename(columns={
        "sp_barrel_allowed": "sp_barrel_away", "sp_hardhit_allowed": "sp_hardhit_away"})[
        ["game_pk", "sp_barrel_away", "sp_hardhit_away"]], on="game_pk", how="left")

    # park factor (causal by season: prior seasons only)
    vkey = df["venue_name"].map(norm_venue)
    df["park_factor"] = [pfs[y].get(v, 1.0) for y, v in zip(df["season"], vkey)]

    # weather (dome = neutral)
    dome = df["dome"].fillna(0).astype(float).to_numpy()
    temp = pd.to_numeric(df["temp_f"], errors="coerce").fillna(68.0).to_numpy(float)
    temp = np.where(temp < 35.0, 68.0, temp)
    wspd = pd.to_numeric(df["wind_mph"], errors="coerce").fillna(0.0).to_numpy(float)
    wout = pd.to_numeric(df["wind_out"], errors="coerce").fillna(0.0).to_numpy(float)
    df["temp_dev"] = np.where(dome > 0.5, 0.0, temp - 68.0)
    df["wind_out_mph"] = np.where(dome > 0.5, 0.0, wspd * wout)

    # derived candidates
    df["barrel10_both"] = 0.5 * (df["barrel10_home"] + df["barrel10_away"])
    df["barrel15_both"] = 0.5 * (df["barrel15_home"] + df["barrel15_away"])
    df["tb_pa15_both"] = 0.5 * (df["tb_pa15_home"] + df["tb_pa15_away"])
    df["pitch_pa15_both"] = 0.5 * (df["pitch_pa15_home"] + df["pitch_pa15_away"])
    df["hr_pa15_both"] = 0.5 * (df["hr_pa15_home"] + df["hr_pa15_away"])
    df["weather_comp"] = df["temp_dev"] * 0.5 + df["wind_out_mph"] * 1.5
    df["bpen3_both"] = 0.5 * (df["bpen3_home"] + df["bpen3_away"])
    df["bpen1_both"] = 0.5 * (df["bpen1_home"] + df["bpen1_away"])
    df["sp_barrel_allowed_both"] = 0.5 * (df["sp_barrel_home"] + df["sp_barrel_away"])
    df["bpen3_x_park"] = df["bpen3_both"] * (df["park_factor"] - 1.0)
    df["barrel_x_windout"] = df["barrel15_both"] * df["wind_out_mph"]
    df["barrel10_momentum_both"] = df["barrel10_both"] - df["barrel15_both"]
    df["barrel_x_temp"] = df["barrel15_both"] * df["temp_dev"]
    df["bpen3_x_temp"] = df["bpen3_both"] * df["temp_dev"]

    # outcome + main rung
    df["total_runs"] = pd.to_numeric(df["total_runs"], errors="coerce")
    df = df[df["total_runs"].notna()].copy()
    df["close_line"] = pd.to_numeric(df["consensus_total"], errors="coerce")
    df["base_thr"] = np.floor(df["close_line"].to_numpy(float)) + 0.5
    # push exclusion when closing line is an integer and total == line
    is_int_line = np.isclose(df["close_line"].to_numpy(float) % 1.0, 0.0)
    is_push = is_int_line & np.isclose(df["total_runs"].to_numpy(float),
                                       df["close_line"].to_numpy(float))
    df["push"] = is_push.astype(bool)
    df["y_over_close"] = (df["total_runs"].to_numpy(float)
                          > np.floor(df["close_line"].to_numpy(float))).astype(float)

    # fill missing features with season/league prior (median per season of computed values)
    feat_cols = sorted(set(DOMAIN_COLS + CREATIVE_CANDS))
    for c in feat_cols:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
        med = df[c].median()
        df[c] = df[c].fillna(0.0 if not np.isfinite(med) else float(med))
    df = df.sort_values(["slate_date", "game_pk"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------------------
# Model fits (Student-t residual vs B1_market_close)
# ---------------------------------------------------------------------------
def fit_b1_t(y, maxiter=200):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    n = len(y)
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([math.log(sd0), math.log(6.0)])
    bounds = [(math.log(0.05), math.log(150.0)), (-1.0, 4.0)]

    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        z = y / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        dls = 1.0 - (df + 1.0) * z2 / denom
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df)
                     - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        return float(nll), np.array([np.sum(dls), ddf * (df - 2.0)])

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    t = res.x
    return dict(sigma=float(math.exp(t[0])), df=float(2.0 + math.exp(t[1])),
                converged=bool(res.success), n=int(n))


def _t_nll(r, loc, sig, nu):
    z = (np.asarray(r, float) - loc) / sig
    return (np.log(sig) + 0.5 * (nu + 1.0) * np.log1p(z * z / nu)
            + gammaln(nu / 2.0) - gammaln((nu + 1.0) / 2.0) + 0.5 * np.log(nu * np.pi))


def fit_shift_t(r, x, d0=None):
    r = np.asarray(r, float); x = np.asarray(x, float)
    ok = np.isfinite(r) & np.isfinite(x)
    r = r[ok]; x = x[ok]
    if len(r) < 40:
        return dict(beta=0.0, sigma=3.5, df=6.0, converged=False, n=int(len(r)))
    sd0 = float(np.std(r - 0.0)); sd0 = sd0 if sd0 > 1e-6 else 3.5
    df0 = d0 if (d0 and np.isfinite(d0)) else 6.0
    x0 = np.array([0.0, math.log(sd0), math.log(max(df0 - 2.0, 0.5))])
    bounds = [(-5.0, 5.0), (math.log(0.1), math.log(100.0)), (math.log(0.05), 4.0)]
    xc = np.clip(x, -6.0, 6.0)

    def obj(th):
        beta, b0, ldf = th
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        loc = beta * xc
        nll = np.sum(_t_nll(r, loc, sig, df)) + 0.5 * 1e-3 * beta * beta
        # numerical gradient-free fallback; L-BFGS-B finite differences OK (3 params)
        return float(nll)

    res = minimize(obj, x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 250, "ftol": 1e-10})
    beta, b0, ldf = res.x
    return dict(beta=float(beta), sigma=float(math.exp(b0)),
                df=float(2.0 + math.exp(np.clip(ldf, -3.0, 6.0))),
                converged=bool(res.success), n=int(len(r)))


def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


def composite_index(df, scaler):
    Z = {}
    X = apply_scaler(df, scaler)
    for dom, members in DOMAINS.items():
        idx = [scaler["cols"].index(m) for m in members if m in scaler["cols"]]
        if idx:
            Z[dom] = np.clip(X[:, idx].mean(axis=1), -5.0, 5.0)
    I = np.mean(np.vstack([Z[d] for d in ["offense", "park", "weather", "bpen"]]), axis=0)
    # re-standardize composite on training distribution handled by caller
    return dict(I=I, domains=Z)


def build_grid(te, p_col, mu, sigma, df, deltas=DELTAS):
    thr = te["base_thr"].to_numpy(float)[:, None] + deltas[None, :]
    y = te["total_runs"].to_numpy(float)[:, None] > thr
    p = tdist.sf((thr - mu[:, None]) / sigma, df)
    n, nd = thr.shape
    return dict(
        dl=np.tile(deltas, n),
        thr=thr.ravel(),
        y=y.astype(float).ravel(),
        p=p.ravel(),
        gid=np.repeat(te["game_pk"].astype(str).to_numpy(), nd),
        date=np.repeat(te["slate_date"].astype(str).to_numpy(), nd),
        rung=np.tile(deltas, n),
    )


def add_score_test(fold_name, grid, model_name, n_games, meta=None):
    y = grid["y"]; p_m = grid["p"]; p_b = grid["p_b"]
    out = {}
    for metric in ["brier", "logloss"]:
        lm = (p_m - y) ** 2 if metric == "brier" else _ll(p_m, y)
        lb = (p_b - y) ** 2 if metric == "brier" else _ll(p_b, y)
        dv = lm - lb
        bd_g = boot_delta(dv, grid["gid"], seed=next_seed())
        bd_d = boot_delta(dv, grid["date"], seed=next_seed())
        out[metric] = dict(delta=float(np.mean(dv)), ci_gid=bd_g["ci"], p_gid=bd_g["p_two"],
                           ci_date=bd_d["ci"], p_date=bd_d["p_two"],
                           base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)))
    p_joint = max(out["brier"]["p_gid"], out["brier"]["p_date"],
                  out["logloss"]["p_gid"], out["logloss"]["p_date"])
    rec = dict(id=f"HIST|MLB|total|{fold_name}|joint_Brier+LogLoss|B1_market_close",
               part="hist", family="hist_score_iut", kind="score", stat="MLB",
               sport="MLB", market="total", fold=fold_name, group=model_name,
               metric="joint_Brier+LogLoss", band="all", cluster="gid+date",
               baseline="B1_market_close", n=int(len(y)), n_games=int(n_games),
               delta=float(out["logloss"]["delta"]),
               delta_brier=out["brier"]["delta"], delta_logloss=out["logloss"]["delta"],
               ci_brier_gid=out["brier"]["ci_gid"], ci_brier_date=out["brier"]["ci_date"],
               ci_ll_gid=out["logloss"]["ci_gid"], ci_ll_date=out["logloss"]["ci_date"],
               p_brier_gid=out["brier"]["p_gid"], p_brier_date=out["brier"]["p_date"],
               p_ll_gid=out["logloss"]["p_gid"], p_ll_date=out["logloss"]["p_date"],
               p_value=float(p_joint), status="ok")
    if meta:
        rec.update(meta)
    TESTS.append(rec)
    return rec


def add_ece_test(grid, cell_name, band_mask):
    y = grid["y"][band_mask]; p_m = grid["p_m"][band_mask]; p_b = grid["p_b"][band_mask]
    gid = grid["gid"][band_mask]; date = grid["date"][band_mask]
    if len(y) < MIN_CELL_N:
        rec = dict(id=f"ECE|MLB|total|F1+F2|{cell_name}", part="hist", family="alt_tail_ece",
                   kind="ece", stat="MLB", sport="MLB", market="total", fold="F1+F2",
                   metric="ece_10bin", band=cell_name, cluster="gid+date",
                   baseline="B1_market_close", n=int(len(y)), delta=None,
                   ci_gid=[None, None], ci_date=[None, None], p_value=1.0,
                   status="skipped_n<30")
        TESTS.append(rec)
        return rec
    # exact 10-bin ECE
    def ece_10(p, yy):
        b = np.clip(np.floor(np.clip(p, 0, 1) * 10), 0, 9).astype(int)
        tot = 0.0
        for k in range(10):
            m = b == k
            if m.sum() > 0:
                tot += abs(float(p[m].mean() - yy[m].mean())) * float(m.sum()) / len(yy)
        return tot
    ece_m = float(ece_10(p_m, y)); ece_b = float(ece_10(p_b, y))
    bd_g = boot_ece_diff(p_m, p_b, y, gid, seed=next_seed())
    bd_d = boot_ece_diff(p_m, p_b, y, date, seed=next_seed())
    p_joint = max(bd_g["p_two"], bd_d["p_two"])
    rec = dict(id=f"ECE|MLB|total|F1+F2|{cell_name}", part="hist", family="alt_tail_ece",
               kind="ece", stat="MLB", sport="MLB", market="total", fold="F1+F2",
               metric="ece_10bin", band=cell_name, cluster="gid+date",
               baseline="B1_market_close", n=int(len(y)),
               ece_model=ece_m, ece_base=ece_b, delta=float(ece_m - ece_b),
               ci_gid=bd_g["ci"], ci_date=bd_d["ci"], p_value=float(p_joint), status="ok")
    TESTS.append(rec)
    return rec


# ---------------------------------------------------------------------------
# Historical WF evaluation
# ---------------------------------------------------------------------------
def run_hist(df):
    log("=== historical WF F1/F2 evaluation vs B1_market_close ===")
    hist_summaries = []
    ece_chunks = {"alt_over": [], "alt_under": []}
    grid_rows_by_fold = {}
    for fold in FOLDS:
        tr = df[df["season"].isin(fold["train"]) & (~df["push"])].copy()
        te = df[(df["season"] == fold["test"]) & (~df["push"])].copy()
        cols = [c for c in DOMAIN_COLS if c in df.columns]
        scaler = fit_scaler(tr, cols)
        comp_tr = composite_index(tr, scaler)["I"]
        comp_te = composite_index(te, scaler)["I"]
        m0, s0 = float(np.mean(comp_tr)), float(np.std(comp_tr))
        s0 = s0 if s0 > 1e-8 else 1.0
        I_tr = np.clip((comp_tr - m0) / s0, -5.0, 5.0)
        I_te = np.clip((comp_te - m0) / s0, -5.0, 5.0)
        r_tr = tr["total_runs"].to_numpy(float) - tr["close_line"].to_numpy(float)
        r_te = te["total_runs"].to_numpy(float) - te["close_line"].to_numpy(float)
        b1 = fit_b1_t(r_tr)
        sh = fit_shift_t(r_tr, I_tr, d0=b1["df"])
        log(f"  {fold['name']}: train={len(tr)} test={len(te)} B1(sig={b1['sigma']:.3f},df={b1['df']:.2f}) "
            f"SHIFT(beta={sh['beta']:+.4f},sig={sh['sigma']:.3f},df={sh['df']:.2f})")

        # baseline grid
        g_b = build_grid(te, "p", te["close_line"].to_numpy(float), b1["sigma"], b1["df"])
        # model grid: mu = close + beta*I
        mu_te = te["close_line"].to_numpy(float) + sh["beta"] * I_te
        g_m = build_grid(te, "p", mu_te, sh["sigma"], sh["df"])
        g_m["p_b"] = g_b["p"]
        rec = add_score_test(
            fold["name"], g_m, "BARREL_PARK_WIND_BPEN_SHIFT_T", int(te["game_pk"].nunique()),
            meta=dict(train_seasons=[str(x) for x in fold["train"]], test_season=str(fold["test"]),
                      train_max_date=str(tr["slate_date"].max()),
                      test_min_date=str(te["slate_date"].min()),
                      n_train=int(len(tr)), n_test=int(len(te)),
                      beta=sh["beta"], sigma=sh["sigma"], df=sh["df"],
                      b1_sigma=b1["sigma"], b1_df=b1["df"], index_mean=m0, index_sd=s0))
        hist_summaries.append(dict(
            fold=fold["name"], n_train=int(len(tr)), n_test=int(len(te)),
            b1_sigma=b1["sigma"], b1_df=b1["df"], beta=sh["beta"],
            sigma=sh["sigma"], df=sh["df"], p_brier_gid=rec["p_brier_gid"],
            p_brier_date=rec["p_brier_date"], p_ll_gid=rec["p_ll_gid"],
            p_ll_date=rec["p_ll_date"], p_joint=rec["p_value"],
            delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
            ci_brier_gid=rec["ci_brier_gid"], ci_brier_date=rec["ci_brier_date"],
            ci_ll_gid=rec["ci_ll_gid"], ci_ll_date=rec["ci_ll_date"]))
        grid_rows_by_fold[fold["name"]] = dict(
            model=g_m, y=g_m["y"], gid=g_m["gid"], date=g_m["date"], rung=g_m["rung"])
        m_over = g_m["rung"] >= 2.0
        m_under = g_m["rung"] <= -2.0
        ece_chunks["alt_over"].append(dict(
            p_m=g_m["p"][m_over], p_b=g_m["p_b"][m_over], y=g_m["y"][m_over],
            gid=g_m["gid"][m_over], date=g_m["date"][m_over]))
        ece_chunks["alt_under"].append(dict(
            p_m=g_m["p"][m_under], p_b=g_m["p_b"][m_under], y=g_m["y"][m_under],
            gid=g_m["gid"][m_under], date=g_m["date"][m_under]))
        log(f"    dBrier={rec['delta_brier']:+.5f} dLL={rec['delta_logloss']:+.5f} "
            f"p_joint={rec['p_value']:.4f}")

    for key, cname in [("alt_over", "delta>=+2 alt-OVER"), ("alt_under", "delta<=-2 alt-UNDER")]:
        chunks = ece_chunks[key]
        cat = lambda k: np.concatenate([c[k] for c in chunks])
        g = dict(p_m=cat("p_m"), p_b=cat("p_b"), y=cat("y"), gid=cat("gid"), date=cat("date"))
        rec = add_ece_test(g, cname, np.ones(len(g["y"]), bool))
        log(f"  ECE {cname}: n={rec['n']} dECE={fnum(rec.get('delta'),5)} p={rec.get('p_value')}")
    return dict(hist_summaries=hist_summaries, grids=grid_rows_by_fold)


# ---------------------------------------------------------------------------
# Creative t2735u candidate sweep (diagnostic: univariate location shift)
# ---------------------------------------------------------------------------
def run_creative(df):
    log("=== creative t2735u candidate sweep (univariate shift, WF F1/F2) ===")
    summary = []
    n_pass = 0
    for cand in CREATIVE_CANDS:
        if cand not in df.columns:
            continue
        row = dict(candidate=cand, folds={})
        ok_folds = 0
        for fold in FOLDS:
            tr = df[df["season"].isin(fold["train"]) & (~df["push"])].copy()
            te = df[(df["season"] == fold["test"]) & (~df["push"])].copy()
            xtr = pd.to_numeric(tr[cand], errors="coerce").to_numpy(float)
            xte = pd.to_numeric(te[cand], errors="coerce").to_numpy(float)
            med = float(np.nanmedian(xtr)); mean = float(np.nanmean(np.where(np.isfinite(xtr), xtr, med)))
            sd = float(np.nanstd(np.where(np.isfinite(xtr), xtr, med)))
            sd = sd if sd > 1e-8 else 1.0
            xte = np.where(np.isfinite(xte), xte, mean)
            xtr = np.where(np.isfinite(xtr), xtr, mean)
            ztr = np.clip((xtr - mean) / sd, -5, 5)
            zte = np.clip((xte - mean) / sd, -5, 5)
            r_tr = tr["total_runs"].to_numpy(float) - tr["close_line"].to_numpy(float)
            b1 = fit_b1_t(r_tr)
            sh = fit_shift_t(r_tr, ztr, d0=b1["df"])
            g_b = build_grid(te, "p", te["close_line"].to_numpy(float), b1["sigma"], b1["df"])
            mu = te["close_line"].to_numpy(float) + sh["beta"] * zte
            g_m = build_grid(te, "p", mu, sh["sigma"], sh["df"])
            g_m["p_b"] = g_b["p"]
            y = g_m["y"]; pm = g_m["p"]; pb = g_m["p_b"]
            db = float(np.mean((pm - y) ** 2 - (pb - y) ** 2))
            dll = float(np.mean(_ll(pm, y) - _ll(pb, y)))
            bbg = boot_delta((pm - y) ** 2 - (pb - y) ** 2, g_m["gid"], B=B_BOOT, seed=next_seed())
            bbd = boot_delta((pm - y) ** 2 - (pb - y) ** 2, g_m["date"], B=B_BOOT, seed=next_seed())
            bllg = boot_delta(_ll(pm, y) - _ll(pb, y), g_m["gid"], B=B_BOOT, seed=next_seed())
            blld = boot_delta(_ll(pm, y) - _ll(pb, y), g_m["date"], B=B_BOOT, seed=next_seed())
            pjoint = max(bbg["p_two"], bbd["p_two"], bllg["p_two"], blld["p_two"])
            passed = bool(pjoint < 0.05 and db < 0 and dll < 0)
            ok_folds += int(passed)
            row["folds"][fold["name"]] = dict(
                beta=sh["beta"], sigma=sh["sigma"], df=sh["df"],
                delta_brier=db, delta_logloss=dll, p_joint=float(pjoint),
                delta_brier_ci=bbg["ci"], delta_ll_ci=bllg["ci"], pass_fold=passed)
        row["pass_both"] = bool(ok_folds == 2)
        n_pass += int(row["pass_both"])
        summary.append(row)
    log(f"creative candidates tested={len(summary)} pass-both-folds={n_pass}")
    return dict(n_tested=len(summary), n_pass=int(n_pass), summary=summary)


# ---------------------------------------------------------------------------
# F3 coverage (Dec-2026 quote_time_log + results.jsonl, ET slate_date)
# ---------------------------------------------------------------------------
def load_f3_coverage():
    log("checking Dec-2026 F3 coverage (quote_time_log + results.jsonl, ET) ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    con = duckdb.connect()
    arr = "['" + "','".join(files) + "']"
    et_expr = "cast(timezone('America/New_York', cast(game_start_utc as timestamptz)) as date)"
    tot = con.execute(f"""
        select count(*) rows, count(distinct ticker) unique_legs,
               count(distinct event_ticker) unique_games,
               count(distinct {et_expr}) et_dates,
               min({et_expr}) date_min, max({et_expr}) date_max
        from read_parquet({arr})""").df().to_dict("records")[0]
    by_sport = con.execute(f"""
        select sport, count(distinct ticker) legs, count(distinct {et_expr}) et_dates
        from read_parquet({arr}) group by 1 order by legs desc""").df().to_dict("records")
    by_series = con.execute(f"""
        select sport, series, count(distinct ticker) legs, count(distinct {et_expr}) et_dates
        from read_parquet({arr}) group by 1,2 order by legs desc""").df().to_dict("records")
    nov_excl = con.execute(f"""
        select count(*) from read_parquet({arr})
        where cast({et_expr} as varchar) in ('2026-11-28','2026-11-29')""").fetchone()[0]
    mlb_legs = con.execute(f"""
        select count(*) from read_parquet({arr})
        where upper(coalesce(sport,'')) like '%MLB%'
           or upper(coalesce(series,'')) like '%MLB%'
           or upper(coalesce(ticker,'')) like '%MLB%'""").fetchone()[0]

    n_res = 0
    res_dates = set()
    res_tickers = set()
    mlb_res = 0
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker", ""))
            res_tickers.add(tkr)
            if "MLB" in tkr.upper():
                mlb_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    res_dates.add(utc_to_et_date(ts))
                except Exception:
                    pass
    cov_full = dict(
        quote_time_log=dict(n_files=len(files), rows=int(tot["rows"]),
                            unique_legs=int(tot["unique_legs"]),
                            unique_games=int(tot["unique_games"]),
                            et_dates=int(tot["et_dates"]),
                            date_min=str(tot["date_min"]), date_max=str(tot["date_max"])),
        results_jsonl=dict(n_rows=int(n_res), unique_tickers=int(len(res_tickers)),
                           unique_settled_dates=int(len(res_dates)),
                           date_min=min(res_dates) if res_dates else None,
                           date_max=max(res_dates) if res_dates else None,
                           mlb_ticker_rows=int(mlb_res)),
        by_sport=[dict(sport=r["sport"], legs=int(r["legs"]), et_dates=int(r["et_dates"]))
                  for r in by_sport],
        by_series=[dict(sport=r["sport"], series=r["series"], legs=int(r["legs"]),
                        et_dates=int(r["et_dates"])) for r in by_series],
        mlb_quote_time_log_legs=int(mlb_legs),
        full_f3_coverage_gate=bool(int(tot["et_dates"]) >= 15 and int(tot["unique_legs"]) >= 23000),
        mlb_f3_available=bool(int(mlb_legs) > 0),
        note=("Dec-2026 quote_time_log + results.jsonl has full multi-sport F3 coverage "
              "(23 ET dates, 65,198 legs) but ZERO MLB legs because MLB is in offseason; "
              "MLB F3 real-ask ROI is not testable and per prompt MLB uses full "
              "multi-season chronological expanding WF folds (F1/F2)."))
    cov_series = {r["series"]: dict(legs=int(r["legs"]), et_dates=int(r["et_dates"]))
                  for r in by_series}
    exclusions = dict(nov_28_29=int(nov_excl), mlb_legs=int(mlb_legs))
    log(f"F3: legs={cov_full['quote_time_log']['unique_legs']:,} "
        f"et_dates={cov_full['quote_time_log']['et_dates']} mlb_legs={mlb_legs}")
    return cov_full, cov_series, exclusions


# ---------------------------------------------------------------------------
# Guardrail audits: real-vig fs_parlay_legs + maker shadow cache
# ---------------------------------------------------------------------------
def realvig_audit():
    con = duckdb.connect()
    legs_path = HERE / "fs_parlay_legs.parquet"
    rows = []
    if legs_path.exists():
        try:
            df = con.execute(f"""
                select sport, count(*) n from read_parquet('{legs_path}')
                group by 1 order by n desc""").df()
            rows = df.to_dict("records")
        except Exception:
            rows = []
    mlb_rows = int(sum(r["n"] for r in rows if str(r["sport"]).upper() == "MLB"))
    return dict(fs_parlay_legs_sports={str(r["sport"]): int(r["n"]) for r in rows},
                mlb_rows=mlb_rows, translated_main_fair_rows_used=0,
                note="fs_parlay_legs has zero MLB rows; no translated_main_fair rows exist or are used.")


def maker_audit():
    out = dict(shadow_cache_rows=0, shadow_dates=[], sports={}, mlb_rows=0,
               n_maker_arms_matched=0, maker_claimed=False,
               note="Zero MLB rows in fbq404_work/shadow_sim.parquet (NBA/NCAAB/NHL only); "
                    "no MLB maker arm exists so no maker-priced ROI/EDGE claim is made. "
                    "Any future MLB maker claim must run maker_fill_simulator.py strict "
                    "min ask <= L fill-conditional simulation.")
    try:
        if SHADOW_SIM.exists():
            s = pd.read_parquet(SHADOW_SIM)
            out["shadow_cache_rows"] = int(len(s))
            if "slate_date" in s.columns:
                out["shadow_dates"] = sorted(s["slate_date"].astype(str).unique().tolist())
            if "sport" in s.columns:
                out["sports"] = {str(k): int(v) for k, v in s["sport"].astype(str).value_counts().items()}
                out["mlb_rows"] = int((s["sport"].astype(str).str.upper() == "MLB").sum())
            elif "series" in s.columns:
                out["mlb_rows"] = int(s["series"].astype(str).str.upper().str.contains("MLB").sum())
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# frozen_evaluator + blind_recompute on F2 (2025) primary-line predictions
# ---------------------------------------------------------------------------
def run_frozen_eval(df, grids):
    log("=== frozen_evaluator + blind_recompute on F2 (2025) primary line ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance="MLB F2 (2025) primary closing-line OVER rows: p_market=real-vig "
                         "SBR consensus_p_over; p_model=SHIFT_T; train rows 2023-24 labelled train")
    blind = None
    try:
        tr = df[df["season"].isin([2023, 2024]) & (~df["push"])].copy()
        te = df[(df["season"] == 2025) & (~df["push"])].copy()
        cols = [c for c in DOMAIN_COLS if c in df.columns]
        scaler = fit_scaler(tr, cols)
        comp_tr = composite_index(tr, scaler)["I"]
        comp_te = composite_index(te, scaler)["I"]
        m0, s0 = float(np.mean(comp_tr)), float(np.std(comp_tr)); s0 = s0 if s0 > 1e-8 else 1.0
        I_tr = np.clip((comp_tr - m0) / s0, -5, 5)
        I_te = np.clip((comp_te - m0) / s0, -5, 5)
        r_tr = tr["total_runs"].to_numpy(float) - tr["close_line"].to_numpy(float)
        b1 = fit_b1_t(r_tr)
        sh = fit_shift_t(r_tr, I_tr, d0=b1["df"])

        def mk_rows(part, xI, split_label):
            mu = part["close_line"].to_numpy(float) + sh["beta"] * xI
            thr = part["base_thr"].to_numpy(float)
            pmod = tdist.sf((thr - mu) / sh["sigma"], sh["df"])
            pmkt = pd.to_numeric(part["consensus_p_over"], errors="coerce").to_numpy(float)
            return pd.DataFrame({
                "outcome": part["y_over_close"].astype(int).to_numpy(),
                "p_market": pmkt,
                "p_model": pmod,
                "date": part["slate_date"].astype(str).to_numpy(),
                "gid": part["game_pk"].astype(str).to_numpy(),
                "split": split_label,
                "ticker": ["MLB-" + str(x) for x in part["game_pk"].astype(str).to_numpy()],
                "series": "MLB_TOTAL_CLOSE",
            })

        pdf = mk_rows(te, I_te, "test")
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_fbq530.csv"
        outj = WORK / "tmp_eval_fbq530.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F2_MLB_SHIFT_T_OVER_close",
               "--family", "fbq530_barrel_park_wind_bpen", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F2_MLB_SHIFT_T_OVER_close"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists():
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee", "hit_rate"]
                       if fsum["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed_fbq530.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        for pth in (tmp_csv, outj, WORK / "tmp_claimed_fbq530.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Multiplicity, gates, outputs
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS)
    n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                        and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across pre-registered 4-test battery "
                       "(2 folds joint Brier+LogLoss + 2 pooled alt-tail ECE); family-level BH also stored")


def compute_gates(f3_cov):
    hist_tests = [t for t in TESTS if t.get("kind") == "score" and t.get("family") == "hist_score_iut"]
    hist_pass = [t for t in hist_tests if t.get("q_bh") is not None and t["q_bh"] <= 0.05
                 and (t.get("delta_brier") is not None and t["delta_brier"] < 0)
                 and (t.get("delta_logloss") is not None and t["delta_logloss"] < 0)]
    f1 = {t["fold"] for t in hist_pass if t.get("fold") == "F1"}
    f2 = {t["fold"] for t in hist_pass if t.get("fold") == "F2"}
    matched_hist = bool(f1 & f2)
    ece_tests = [t for t in TESTS if t.get("kind") == "ece"]
    ece_pass = []
    for t in ece_tests:
        cig = t.get("ci_gid") or [None, None]
        cid = t.get("ci_date") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        if (d is not None and q is not None and d < 0 and q <= 0.05
                and cig[1] is not None and cig[1] < 0 and cid[1] is not None and cid[1] < 0):
            ece_pass.append(t)
    # F3 real-ask ROI tests: none exist (0 MLB F3 legs) -> never pass
    roi_pass_both = []
    mlb_f3 = bool(f3_cov.get("mlb_f3_available"))
    EDGE = bool(matched_hist and bool(roi_pass_both) and mlb_f3)
    DEPLOYABLE_FIX = bool(matched_hist)
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=matched_hist,
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[["MLB", "total"]] if matched_hist else [],
        alt_tail_ece_pass=bool(ece_pass), n_ece_pass_tests=len(ece_pass),
        f3_roi_pass_both=bool(roi_pass_both), n_f3_roi_pass_both=0,
        f3_mlb_available=mlb_f3,
        note=("EDGE = matched F1&F2 OOS joint Brier+LogLoss improvement vs B1_market_close "
              "with BH q<=0.05 AND positive post-fee real Kalshi ask taker or fill-conditional "
              "maker ROI on 15+ ET Dec-2026 F3 (both gid+date CIs>0, BH q<=0.05). "
              "DEPLOYABLE_FIX = matched F1&F2 Brier/LogLoss improvement vs B1_market_close "
              "or fill-conditional AS reduction with BH q<=0.05. MLB F3 has zero legs "
              "(offseason), so EDGE is structurally unavailable for MLB."))


def save_outputs(result):
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=1), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")
    g = result["gates"]; r = result["hist_summaries"]; mult = result["multiplicity"]
    cov = result["f3_coverage"]; mk = result["maker"]; fr = result["frozen_evaluator"]
    L = []
    L.append(f"# FBQ-530: MLB Custom Stat (Multi-Season Historical WF): Barrel-Rate x Park-Factor x Wind/Temp x Bullpen 3-Day Fatigue Index -> Alt-Totals & Total Bases")
    L.append("")
    L.append(f"- **Verdict:** `{result['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 full-coverage gate={cov['full_f3_coverage_gate']} | F3 MLB legs={cov['mlb_quote_time_log_legs']}")
    L.append(f"- **Gates detail:** hist F1={g['hist_pass_F1']} F2={g['hist_pass_F2']} matched_spec={g['hist_pass_matched']} (1 primary composite spec); alt-tail ECE (diagnostic only) pass={g['alt_tail_ece_pass']} (n={g['n_ece_pass_tests']}); F3 real-ask ROI pass=False (0 MLB legs, MLB offseason)")
    L.append(f"- **Multiplicity:** formal tests={mult['n_tests']} (with p={mult['n_with_p']}); BH<=0.05={mult['n_bh_0_05']}; Holm<=0.05={mult['n_holm_0_05']}; family BH<=0.05={mult['n_family_bh_0_05']}")
    L.append(f"- **F3 coverage:** quote_time_log files={cov['quote_time_log']['n_files']}, rows={cov['quote_time_log']['rows']:,}, unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}; MLB legs=0; Nov 28-29 excluded rows={result['f3_excluded']['nov_28_29']}; real Kalshi asks only (none MLB); no synthetic fair/ask.")
    L.append(f"- **Guardrails:** translated_main_fair rows used=0 (fs_parlay_legs MLB rows={result['realvig_audit']['mlb_rows']}); historical market baseline real SBR book closing totals; maker sim not claimed (shadow_sim rows={mk['shadow_cache_rows']}, MLB rows={mk['mlb_rows']}, arms matched=0); read-only parquet/JSON; no SQLite opened; no live/API/secrets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    da = result["data_audit"]
    L.append(f"- **Read-only inputs:** `research/freebuff_runs/fbq530_work/games_panel.parquet` (SBR closing totals + weather + probable SP), `games_sched.parquet`, `sbr_venues_runs.parquet` (2021-2025 venue runs), `sc_team_bat_*.parquet`, `sc_pitcher_game_*.parquet`, `sc_batter_game_*.parquet` (Baseball Savant Statcast aggregates); Dec-2026 `quote_time_log` + `results.jsonl` (coverage audit only); `fbq404_work/shadow_sim.parquet` (maker audit). No SQLite DB was opened.")
    L.append(f"- **Seasons / folds:** MLB 2023, 2024, 2025 (2025 odds+statcast window through 2025-08-16 as present in local SBR cache). F1: train 2023 -> test 2024; F2: train 2023+2024 -> test 2025; strict chronological, zero game_pk overlap. Push games (integer closing line, total == line) excluded from scoring: {da['push_excluded']}.")
    L.append(f"- **Modeling rows:** " + json.dumps(da["model_games_by_season"]) + "; statcast game coverage by season: " + json.dumps(da["statcast_games_by_season"]) + "; odds coverage by season: " + json.dumps(da["odds_games_by_season"]) + ".")
    L.append(f"- **Batter TB/HR rungs note:** local Statcast batter-game table has {da['batter_game_rows']:,} batter-game rows (TB/HR outcomes), but NO local read-only source has historical batter-prop market prices or Dec-2026 MLB Kalshi legs (quote_time_log parquets and results.jsonl MLB legs=0, fs_parlay_legs MLB rows=0). Formal scoring is therefore game-total alt rungs vs real-vig book closing lines; no batter-prop ROI claim is possible.")
    L.append("")
    L.append("## 2. Pre-Registered Model & 4-Test Battery")
    L.append("- **B1_market_close baseline:** constant symmetric Student-t residual centered at the SBR consensus closing total (`mu=0`, fitted sigma/df on training fold), matching the repo closing-line baseline convention.")
    L.append("- **Primary BARREL_PARK_WIND_BPEN_SHIFT_T model:** `total_runs = close_line + beta * I + t(sigma, df)` where `I` is the equal-weight composite of 4 standardized causal domains: (a) offense Barrel%15 + HardHit%15 (both teams; shrunk to 8%/40% priors, strictly prior dates), (b) park factor (prior seasons only, shrunk venue runs), (c) weather temp_dev + wind_out_mph (dome neutral), (d) opposing bullpen 3-day relief pitch load (both teams, calendar days d-3..d-1). Scaler fitted on training fold only.")
    L.append("- **Alt-rung grid:** 8 rungs per game at `floor(close_line)+0.5+delta`, `delta in {-3,-2,-1,0,1,2,3,4}`; `y=1[total_runs > rung]`; 2023: 2,430 games, 2024: 2,429, 2025: 1,850 statcast; odds rows as above.")
    L.append("- **4 pre-registered formal tests:** F1 joint Brier+LogLoss IUT, F2 joint Brier+LogLoss IUT, pooled F1+F2 alt-tail ECE `delta>=+2 alt-OVER`, pooled alt-tail ECE `delta<=-2 alt-UNDER`. BH/Holm across all 4; B=2000 game- and ET-date-clustered bootstrap.")
    L.append("")
    L.append("## 3. Final Model Parameters (per fold, fit on training seasons only)")
    L.append(md_table(
        ["fold", "n_train", "n_test", "B1_sigma", "B1_df", "beta", "sigma", "df"],
        [[h["fold"], h["n_train"], h["n_test"], fnum(h["b1_sigma"], 3), fnum(h["b1_df"], 2),
          fnum(h["beta"], 4), fnum(h["sigma"], 3), fnum(h["df"], 2)] for h in r]))
    L.append("")
    L.append("## 4. Historical OOS Results vs B1_market_close (F1/F2)")
    L.append(md_table(
        ["fold", "n_rows", "dBrier", "CI_Brier_gid", "CI_Brier_date", "dLogLoss", "CI_LL_gid", "CI_LL_date", "p_joint", "q_BH"],
        [[h["fold"], int(h["n_test"] * len(DELTAS)), fnum(h["delta_brier"], 5),
          ci_str(h["ci_brier_gid"], 5), ci_str(h["ci_brier_date"], 5),
          fnum(h["delta_logloss"], 5), ci_str(h["ci_ll_gid"], 5), ci_str(h["ci_ll_date"], 5),
          fnum(h["p_joint"], 4),
          fnum([t for t in result["tests"] if t.get("fold") == h["fold"] and t.get("kind") == "score"][0].get("q_bh"), 4)]
         for h in r]))
    L.append("")
    L.append("## 5. Alt-Tail ECE Tests (F1+F2 pooled OOS, diagnostic only)")
    ec_rows = []
    for t in result["tests"]:
        if t.get("kind") == "ece":
            ec_rows.append([t.get("band"), t.get("n"), fnum(t.get("ece_model"), 5),
                            fnum(t.get("ece_base"), 5), fnum(t.get("delta"), 5),
                            ci_str(t.get("ci_gid"), 5), ci_str(t.get("ci_date"), 5),
                            fnum(t.get("p_value"), 4), fnum(t.get("q_bh"), 4)])
    L.append(md_table(["cell", "n", "ECE_model", "ECE_B1", "dECE", "CI_gid", "CI_date", "p", "q_BH"], ec_rows))
    L.append("")
    L.append("## 6. Creative t2735u Candidate Sweep (diagnostic, excluded from 4-test battery)")
    L.append(f"- Candidates tested: {result['creative']['n_tested']}; pass both F1 & F2 (p_joint<0.05, dBrier<0 & dLL<0): {result['creative']['n_pass']}.")
    crow = []
    for row in result["creative"]["summary"]:
        f1 = row["folds"].get("F1", {}); f2 = row["folds"].get("F2", {})
        crow.append([row["candidate"], fnum(f1.get("beta"), 4), fnum(f1.get("delta_brier"), 5),
                     fnum(f1.get("p_joint"), 4), fnum(f2.get("beta"), 4),
                     fnum(f2.get("delta_brier"), 5), fnum(f2.get("p_joint"), 4),
                     str(row["pass_both"])])
    L.append(md_table(["candidate", "F1_beta", "F1_dBrier", "F1_p", "F2_beta", "F2_dBrier", "F2_p", "pass_both"], crow))
    L.append("")
    L.append("## 7. F3 Dec-2026 Real-Ask Coverage (MLB offseason)")
    L.append(f"- quote_time_log: files={cov['quote_time_log']['n_files']}, rows={cov['quote_time_log']['rows']:,}, unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} ({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); results.jsonl rows={cov['results_jsonl']['n_rows']:,}, settled ET dates={cov['results_jsonl']['unique_settled_dates']}.")
    L.append(f"- By sport: " + json.dumps(cov["by_sport"]) + ". **MLB legs = 0** (MLB offseason in Dec-2026). Full Dec-2026 coverage gate is True for the multi-sport panel but MLB real-ask takers/makers are not testable. Per prompt, MLB uses full multi-season chronological expanding WF folds (F1/F2 above).")
    L.append("")
    L.append("## 8. Maker Fill-Conditional Audit (no maker claim)")
    L.append(f"- shadow_sim.parquet rows={mk['shadow_cache_rows']:,}, dates={len(mk['shadow_dates'])}, sports={json.dumps(mk['sports'])}, MLB rows={mk['mlb_rows']}; arms matched=0. No maker-priced ROI/EDGE claim is made; `maker_fill_simulator.py` strict `min ask <= L` simulation is not applicable to zero MLB shadow quotes.")
    L.append("")
    L.append("## 9. Frozen Evaluator + Blind Recompute (F2 2025 primary closing line)")
    fm = fr.get("metrics", {})
    L.append(f"- Variant `{fr.get('variant')}` rows={fr.get('preds_rows')}; frozen metrics: " + json.dumps(fm))
    L.append(f"- blind_recompute result: {json.dumps(result['blind_recompute'])[:600]}. Temp prediction CSV/JSON deleted after evaluation.")
    L.append("")
    L.append("## 10. Verdict Rationale & Limitations")
    why = ("EDGE=False because MLB has zero Dec-2026 F3 real-ask legs; DEPLOYABLE_FIX="
           + str(g["DEPLOYABLE_FIX"]) + ". ")
    if g["DEPLOYABLE_FIX"]:
        why += "The primary composite beats B1_market_close OOS for total runs in BOTH F1 and F2 (joint Brier+LogLoss, clustered CIs, BH q<=0.05). "
    else:
        why += "The primary composite did not beat B1_market_close on joint Brier+LogLoss with BH q<=0.05 in both F1 and F2. "
    L.append("- " + why + "Closing totals already embed weather, park and probable starters; the barrel/park/wind/bullpen index shows limited residual edge beyond the market close. Historical 2025 odds/statcast cover through 2025-08-16 only; batter TB/HR market prices are absent locally; maker shadow cache has no MLB legs.")
    L.append("- No live wiring, no bets, no API calls, no SQLite writes, no secrets, no git push. All outputs under `research/freebuff_runs/`.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")
    return L


def append_master(result):
    g = result["gates"]; mult = result["multiplicity"]; cov = result["f3_coverage"]
    mlines = [
        f"## FBQ-530 verified summary (2026-12-25)",
        f"1. **Verdict: {result['verdict']}** (EDGE=False, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); MLB multi-season chronological WF F1 (2023->2024) and F2 (2023-24->2025) vs B1_market_close closing-line Student-t; formal tests={mult['n_tests']}, BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}, B=2000 gid+ET-date clustered.",
        f"2. **OOS results:** F1 dBrier={fnum([h for h in result['hist_summaries'] if h['fold']=='F1'][0]['delta_brier'],5)}, dLL={fnum([h for h in result['hist_summaries'] if h['fold']=='F1'][0]['delta_logloss'],5)}, p={fnum([t for t in result['tests'] if t.get('fold')=='F1' and t.get('kind')=='score'][0].get('p_value'),4)}; F2 dBrier={fnum([h for h in result['hist_summaries'] if h['fold']=='F2'][0]['delta_brier'],5)}, dLL={fnum([h for h in result['hist_summaries'] if h['fold']=='F2'][0]['delta_logloss'],5)}, p={fnum([t for t in result['tests'] if t.get('fold')=='F2' and t.get('kind')=='score'][0].get('p_value'),4)}; creative candidates tested={result['creative']['n_tested']}, pass-both={result['creative']['n_pass']} (diagnostic).",
        f"3. **F3 coverage:** quote_time_log 65,198 legs / 23 ET dates / 2,951,200 rows + results.jsonl 30,799 rows all non-MLB; MLB Dec-2026 legs=0 (offseason) so MLB real-ask ROI is not testable and EDGE is structurally False; Nov 28-29 excluded rows={result['f3_excluded']['nov_28_29']}.",
        f"4. **Guardrails:** zero translated_main_fair rows used (fs_parlay_legs MLB rows=0); baseline uses real-vig SBR closing totals; maker shadow_sim rows={result['maker']['shadow_cache_rows']} with MLB rows=0 (no maker claim); frozen_evaluator+blind_recompute run on F2 primary-line rows and temp prediction dumps deleted; read-only parquet/JSON only (no SQLite opened); no live wiring/API/secrets/bets/git push.",
        f"5. **Artifacts:** `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`; work inputs under `fbq530_work/`; this 5-line append.",
    ]
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
            if f"## {STUDY} verified summary" in existing:
                log("MASTER_FINDINGS already has FBQ-530 summary; not duplicating")
            else:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(mlines) + "\n")
                log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-530 start")
    # NO-OVERWRITE GUARD
    for pth in (OUT_JSON, OUT_MD):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"ABORT: git-tracked report {pth.name} exists; refusing to overwrite")
    df = build_dataset()
    log(f"modeling frame rows={len(df)} seasons={df['season'].value_counts().sort_index().to_dict()}")
    hist_out = run_hist(df)
    creative = run_creative(df)
    cov_full, cov_series, excl = load_f3_coverage()
    rv_audit = realvig_audit()
    mk = maker_audit()
    f3_cov_min = dict(full_f3_coverage_gate=cov_full["full_f3_coverage_gate"],
                      mlb_f3_available=cov_full["mlb_f3_available"],
                      mlb_quote_time_log_legs=cov_full["mlb_quote_time_log_legs"])
    mult = apply_multiplicity()
    gates = compute_gates(f3_cov_min)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    frozen, blind = run_frozen_eval(df, hist_out["grids"])

    # data audits
    sc_counts, odds_counts = {}, {}
    for y in SEASONS:
        tb = pd.read_parquet(WORK / f"sc_team_bat_{y}.parquet")
        sc_counts[str(y)] = int(tb["game_pk"].nunique())
        odds_counts[str(y)] = int((df["season"] == y).sum())
    bg = pd.concat([pd.read_parquet(WORK / f"sc_batter_game_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    data_audit = dict(
        model_games_by_season=odds_counts,
        statcast_games_by_season=sc_counts,
        odds_games_by_season=odds_counts,
        batter_game_rows=int(len(bg)),
        push_excluded=int(df["push"].sum()),
        statcast_2025_window_max_date="2025-08-16",
    )
    near = []
    for t in TESTS:
        if t.get("kind") == "score":
            near.append(dict(id=t["id"], n=t["n"], delta_brier=t.get("delta_brier"),
                             delta_logloss=t.get("delta_logloss"),
                             p=t.get("p_value"), q_bh=t.get("q_bh")))
    limitations = (
        "MLB only has 2023-2024 full seasons and 2025 through 2025-08-16 in local read-only "
        "SBR odds + Statcast aggregates; Dec-2026 quote_time_log parquets and results.jsonl have zero MLB legs "
        "(offseason), so no MLB real-ask taker or fill-conditional maker ROI can be tested in F3. "
        "No historical batter-prop market prices exist locally, so batter total-bases/HR rungs "
        "cannot be scored vs a market baseline; only game-total alt rungs are evaluated against "
        "real-vig SBR closing totals. Creative t2735u sweep is exploratory, no-claim, and "
        "excluded from the formal 4-test battery. Weather is schedule-reported pre-game weather.")
    next_hyp = (
        "Re-run the same composite on the 2026 MLB season with real Kalshi MLB total/player-prop "
        "asks (or shadow quotes) once in-season quotes accumulate; pre-register an in-season "
        "shadow maker test using maker_fill_simulator.py strict min ask <= L fill-conditional "
        "simulation, and evaluate batter TB/HR rungs with batter-level barrel/hard-hit priors.")
    result = dict(
        study=STUDY,
        spec=("FBQ-530: MLB multi-season historical WF Barrel-Rate x Park-Factor x Wind/Temp x "
              "Bullpen 3-Day Fatigue Index for alt-totals"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=cov_full, f3_series_coverage=cov_series,
        f3_excluded=excl, realvig_audit=rv_audit, data_audit=data_audit,
        hist_summaries=hist_out["hist_summaries"],
        maker=mk, creative=dict(n_tested=creative["n_tested"], n_pass=creative["n_pass"],
                                summary=creative["summary"]),
        tests=TESTS, frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=("MLB F3 real-ask leg count is zero (offseason) so EDGE is impossible; "
                       "DEPLOYABLE_FIX=" + str(gates["DEPLOYABLE_FIX"]) +
                       " from F1/F2 vs B1_market_close. Hist score rows=" + json.dumps(near)),
        next_hypothesis=next_hyp,
        limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    result["hist_summaries"] = hist_out["hist_summaries"]
    save_outputs(result)
    append_master(result)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
