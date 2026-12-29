#!/usr/bin/env python3
"""FBQ-524: NBA Custom Stat: Physicality x Referee Whistle-Crew Foul-Draw Index
-> FTA-Driven PTS YES & Opposing Big Foul-Trouble REB YES.

Research only. Read-only derived parquets / JSON / CSV; odds_hist.db is opened
with URI 'file:...?mode=ro'. Maker fill simulation uses fbq404_work/shadow_sim.parquet
via maker_fill_simulator.py. Zero live wiring, no bets, no DB writes, no secrets,
no git push. All new files stay under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2
     market baseline uses odds_hist multi-book (>=2 books) devigged closing
     consensus (real vig). F3 uses real Kalshi bids/asks (spread <= 0.05,
     exact ceil taker fee, DNP excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; box UTC -> ET;
     full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage.
  3. ANY maker ROI/EDGE claim uses maker_fill_simulator.py on
     fbq404_work/shadow_sim.parquet with strict min ask <= L at bid and bid+1c.

Local compute: Python + NumPy + SciPy + DuckDB. Compact JSON/MD summary only.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, gammaln
from scipy.stats import nbinom, norm

T0 = time.time()
STUDY = "FBQ-524"
STEM = "fbq524_nba_custom_physicality_whistle_fta_pts_reb_index"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq524_work"
WORK.mkdir(parents=True, exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ODDS_HIST = ROOT / "data/odds_hist.db"
FS_BASE = HERE / "fs_nba_base.parquet"
FS_PARLAY = HERE / "fs_parlay_legs.parquet"
BOX_CACHE_491 = HERE / "fbq491_work/box_all.pkl"
REFS_CSV = ROOT / "research/matchup_features/from_officials_context/ref_history/nba_games_refs.csv"
OFF_INDEX_CSV = ROOT / "research/context/ref_history/nba_official_index.csv"
SUMMARY_DIR = ROOT / "data/raw/nba_v2/summary"
CONTEXT_DIR = ROOT / "research/context"
PBP_DIR = ROOT / "data/nba_factors/summary_slim"
PBP26 = ROOT / "research/ideas/data_dig/clean/nba_stats_pbp_2026-10-21_2026-11-30.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5242026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
CREW_K = 8.0
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb"}
STATS = ["pts", "reb"]
BANDS = [("band35_65", (0.35, 0.65)), ("band35_70", (0.35, 0.70))]

# Import reusable FBQ-491 helpers (definitions only; its main() is guarded).
sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

F.WORK = WORK
F.F3_CACHE = WORK / "f3_panel.pkl"
F.BOX_CACHE = WORK / "box_all.pkl"
F.SEED = SEED
F.B_BOOT = B_BOOT
F.MIN_CELL_N = MIN_CELL_N
F.PROP_SERIES = PROP_SERIES
F.SERIES_STAT = SERIES_STAT
F.SHADOW_SIM = SHADOW_SIM
F.MAKER_SIM = str(MAKER_SIM)
F.MASTER = MASTER
TESTS = []
F.TESTS = TESTS
_SEED_CTR = [0]

norm_name = F.norm_name
utc_to_et_date = F.utc_to_et_date
logit = F.logit
taker_fee = F.kalshi_fee
bh_adjust = F.bh_adjust
holm_adjust = F.holm_adjust
boot_roi = F.boot_roi
boot_delta = F.boot_delta
boot_as_diff = F.boot_as_diff


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def sanitize(o):
    return F.sanitize(o)


def fmt(x, nd=4):
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return "NA"


def fpct(x, nd=2):
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{100.0 * v:.{nd}f}%"
    except Exception:
        return "NA"


def loss_vals(p, y, metric):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def add_delta_test(part, family, kind, stat, fold, model, metric, band, baseline,
                   delta, clusters, extra=None):
    delta = np.asarray(delta, float)
    if len(delta) < MIN_CELL_N:
        return
    for cl_name, cl_vec in clusters:
        bd = boot_delta(delta, cl_vec, seed=next_seed())
        rec = dict(
            id=f"{part}|{stat}|{fold}|{model}|{metric}|{band}|{baseline}|{cl_name}",
            part=part, family=family, kind=kind, stat=stat, fold=fold, model=model,
            metric=metric, band=band, baseline=baseline, cluster=cl_name,
            n=int(len(delta)), delta=float(np.mean(delta)), ci=bd["ci"],
            p_value=bd["p_two"], p_improve=bd["p_improve"], n_clusters=bd["n_clusters"],
            status="ok")
        if extra:
            rec.update(extra)
        TESTS.append(rec)


# ---------------------------------------------------------------------------
# Referee crew whistle tendencies (strictly causal, shrunk toward league mean)
# ---------------------------------------------------------------------------
def _crew_explode(df):
    rows = []
    for r in df.itertuples(index=False):
        for o in str(r.officials or "").split("|"):
            o = norm_name(o)
            if o:
                rows.append((r.gid, o))
    return rows


def build_crew_features():
    log("building causal shrunk referee-crew whistle tendencies ...")
    r = pd.read_csv(REFS_CSV)
    r["gid"] = r["gid"].astype(str)
    r["date"] = pd.to_datetime(r["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    r = r[r["date"].notna() & r["officials"].notna()].copy()
    for c in ["whistle", "fta_rate", "pace48"]:
        r[c] = pd.to_numeric(r[c], errors="coerce")
    r = r.sort_values(["date", "gid"]).reset_index(drop=True)
    daily = r.groupby("date")[["whistle", "fta_rate", "pace48"]].mean().sort_index()
    base = daily.shift(1).expanding().mean()
    for c in ["whistle", "fta_rate", "pace48"]:
        r[f"base_{c}"] = r["date"].map(base[c])
        r[f"dev_{c}"] = r[c] - r[f"base_{c}"]
    # Strictly prior-date official state
    st = {}  # off -> [n, sw, sf, sp]
    crew_rows = []
    for d, g in r.groupby("date", sort=True):
        updates = []
        for row in g.itertuples(index=False):
            offs = [norm_name(x) for x in str(row.officials).split("|") if norm_name(x)]
            ws, fs, ps, ns = [], [], [], []
            for o in offs:
                v = st.get(o, [0.0, 0.0, 0.0, 0.0])
                n, sw, sf, sp = v
                ws.append(sw / (n + CREW_K))
                fs.append(sf / (n + CREW_K))
                ps.append(sp / (n + CREW_K))
                ns.append(n)
            crew_rows.append(dict(
                gid=row.gid, date_et=row.date,
                crew_whistle_shrunk=float(np.mean(ws)) if ws else 0.0,
                crew_fta_shrunk=float(np.mean(fs)) if fs else 0.0,
                crew_pace_shrunk=float(np.mean(ps)) if ps else 0.0,
                crew_n_prior=float(np.mean(ns)) if ns else 0.0,
                crew_n_off=len(offs)))
            if np.isfinite(row.dev_whistle):
                updates.append((offs, row.dev_whistle, row.dev_fta_rate, row.dev_pace48))
        for offs, dw, df_, dp in updates:
            for o in offs:
                v = st.get(o, [0.0, 0.0, 0.0, 0.0])
                v[0] += 1.0; v[1] += dw; v[2] += df_; v[3] += dp
                st[o] = v
    crew_hist = pd.DataFrame(crew_rows)
    crew_hist["gid"] = crew_hist["gid"].astype(str)
    final_off = {o: dict(
        n=v[0], whistle_shrunk=v[1] / (v[0] + CREW_K),
        fta_shrunk=v[2] / (v[0] + CREW_K), pace_shrunk=v[3] / (v[0] + CREW_K))
        for o, v in st.items()}
    log(f"crew history games={len(crew_hist):,} officials={len(final_off)} "
        f"mean_whistle_dev={crew_hist['crew_whistle_shrunk'].mean():.4f}")
    # F3 crew lookup (summary JSONs + context Dec 22/23), mapped to final index
    try:
        con = duckdb.connect()
        gids = set(con.execute(
            "SELECT DISTINCT game_id FROM read_parquet('" + str(QUOTE_LOG / '*.parquet') +
            "', union_by_name=True) WHERE sport='NBA' AND series IN ('KXNBAPTS','KXNBAREB')"
        ).fetchdf()["game_id"].astype(str))
        con.close()
    except Exception as e:
        log(f"F3 gid scan warning: {e}")
        gids = set()
    crew_f3_names = {}
    for f in glob.glob(str(SUMMARY_DIR / "*.json")):
        gid = Path(f).stem
        if gid not in gids:
            continue
        try:
            o = json.load(open(f, encoding="utf-8"))
            off = [x.get("fullName") or x.get("displayName")
                   for x in ((o.get("gameInfo") or {}).get("officials") or [])]
            off = [x for x in off if x]
            if off:
                crew_f3_names[gid] = off
        except Exception:
            continue
    for d in ["2026-12-22", "2026-12-23", "2026-12-24"]:
        pth = CONTEXT_DIR / f"{d}.json"
        if not pth.exists():
            continue
        try:
            o = json.load(open(pth, encoding="utf-8"))
            for k, v in (o.get("games") or {}).items():
                if not str(k).startswith("NBA:"):
                    continue
                eid = str(v.get("espn_event_id") or "")
                of = v.get("officials") or {}
                names = [of.get("crew_chief"), of.get("referee"), of.get("umpire")]
                names = [x for x in names if x]
                if eid in gids and names:
                    crew_f3_names[eid] = names
        except Exception:
            continue
    f3_rows = []
    for gid, names in crew_f3_names.items():
        vals = [final_off.get(norm_name(x), dict(n=0.0, whistle_shrunk=0.0, fta_shrunk=0.0,
                                                 pace_shrunk=0.0)) for x in names]
        f3_rows.append(dict(
            gid=str(gid),
            crew_whistle_shrunk=float(np.mean([v["whistle_shrunk"] for v in vals])),
            crew_fta_shrunk=float(np.mean([v["fta_shrunk"] for v in vals])),
            crew_pace_shrunk=float(np.mean([v["pace_shrunk"] for v in vals])),
            crew_n_prior=float(np.mean([v["n"] for v in vals])),
            crew_n_off=len(names)))
    crew_f3 = pd.DataFrame(f3_rows)
    if len(crew_f3):
        crew_f3["gid"] = crew_f3["gid"].astype(str)
    crew_all = pd.concat([crew_hist.drop(columns=["date_et"], errors="ignore"), crew_f3],
                         ignore_index=True).drop_duplicates("gid")
    audit = dict(
        refs_games=int(len(r)), officials=int(len(final_off)),
        f3_games_scanned=int(len(gids)), f3_games_with_crew=int(len(crew_f3)),
        f3_et_dates_with_crew=None,
        note=("per-official prior-date shrunk deviation in fouls/100poss (whistle), "
              "FTA/100poss and pace, shrink K=8; F3 uses history through 2026-10-20 "
              "strictly before Dec-2026; missing crew -> 0 (league mean)."))
    return dict(crew_all=crew_all, audit=audit, final_off=final_off)


# ---------------------------------------------------------------------------
# Physicality features from unified box logs (strictly prior games)
# ---------------------------------------------------------------------------
def _causal_z(f, cols):
    out = {}
    dates = f["date_et"].astype(str)
    for c in cols:
        if c not in f.columns:
            out[c] = np.zeros(len(f))
            continue
        s = pd.to_numeric(f[c], errors="coerce")
        dd = pd.DataFrame({"d": dates, c: s}).groupby("d")[c].agg(["mean", "std"]).sort_index()
        pm = dd["mean"].shift(1).expanding().mean()
        ps = dd["std"].shift(1).expanding().mean()
        m = dates.map(pm)
        sd = dates.map(ps).replace(0, np.nan)
        out[c] = ((s.to_numpy(float) - m.to_numpy(float)) /
                  sd.to_numpy(float)).astype(float)
        out[c] = np.where(np.isfinite(out[c]), out[c], 0.0)
    return out


def build_feats_524(box, fs_base, crew):
    log("building FBQ-524 causal feature frame (box physicality + crew whistle) ...")
    f = F.build_feature_frame(box, fs_base)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["date_et"] = f["date_et"].astype(str)
    b = box.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["min_c"] = b["min"].clip(lower=1.0)
    for c in ["fta", "fga", "ftm", "pf", "reb", "oreb", "dreb", "pts", "ast", "min", "tov"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    pl = b[b["played"] == 1].copy()
    # Team-game totals and defensive foul tendencies
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_fta=("fta", "sum"), t_fga=("fga", "sum"),
        t_ftm=("ftm", "sum"), t_pf=("pf", "sum"), t_oreb=("oreb", "sum"),
        t_tov=("tov", "sum"), t_min=("min", "sum"))
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["off_fta100"] = 100.0 * tg["t_fta"] / tg["t_poss"].clip(lower=1.0)
    tg["off_ftarate"] = tg["t_fta"] / tg["t_fga"].clip(lower=1.0)
    tg["pace48"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    opp_tg = tg[["gid", "team", "t_fta", "t_fga", "t_poss", "t_pf"]].rename(
        columns={"team": "opp", "t_fta": "o_fta", "t_fga": "o_fga",
                 "t_poss": "o_poss", "t_pf": "o_pf"})
    tg = tg.merge(opp_tg, on=["gid", "opp"], how="left")
    tg["def_pf100"] = 100.0 * tg["t_pf"] / tg["o_poss"].clip(lower=1.0)
    tg["def_fta100_allowed"] = 100.0 * tg["o_fta"] / tg["o_poss"].clip(lower=1.0)
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    g_t = tg.groupby("team", sort=False)
    roll_t = ["off_fta100", "off_ftarate", "def_pf100", "def_fta100_allowed", "pace48"]
    for c in roll_t:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
        tg[c + "_10"] = g_t[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    tm_cols = [c + "_10" for c in roll_t]
    tm_own = tg[["gid", "team"] + tm_cols].copy()
    tm_own = tm_own.rename(columns={c: "own_" + c.replace("_10", "") + "_10" for c in tm_cols})
    tm_own = tm_own.rename(columns={"own_off_fta100_10": "draw_fta100_10",
                                    "own_off_ftarate_10": "draw_ftarate_10",
                                    "own_def_pf100_10": "own_defpf100_10",
                                    "own_def_fta100_allowed_10": "own_allow_fta100_10",
                                    "own_pace48_10": "own_pace524_10"})
    tm_opp = tm_own.rename(columns={c: "opp_" + c.replace("own_", "")
                                    for c in tm_own.columns if c not in ("gid", "team")})
    tm_opp = tm_opp.rename(columns={"team": "opp"})
    f = f.merge(tm_own, on=["gid", "team"], how="left")
    f = f.merge(tm_opp, on=["gid", "opp"], how="left")
    # Player prior rolling physicality
    pl = pl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pl["fta36"] = 36.0 * pl["fta"] / pl["min_c"]
    pl["reb36"] = 36.0 * pl["reb"] / pl["min_c"]
    pl["pf36"] = 36.0 * pl["pf"] / pl["min_c"]
    pl["ftm36"] = 36.0 * pl["ftm"] / pl["min_c"]
    pl["fta_per_fga"] = np.where(pl["fga"] > 0, pl["fta"] / pl["fga"].clip(lower=1.0), np.nan)
    pl["ft_rate"] = pl["fta"] / (pl["fga"] + 0.44 * pl["fta"]).clip(lower=0.5)
    pl["ft_pts_share"] = pl["ftm"] / pl["pts"].clip(lower=1.0)
    pg = pl.groupby("pid", sort=False)
    pcols = ["reb", "fta36", "reb36", "pf", "pf36", "ftm36", "fta_per_fga", "ft_rate",
             "ft_pts_share"]
    for c in pcols:
        pl[c] = pd.to_numeric(pl[c], errors="coerce")
        for w in (5, 10, 20):
            pl[f"{c}_{w}"] = pg[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    pkeep = ["gid", "pid"] + [f"{c}_{w}" for c in pcols for w in (5, 10, 20)]
    pfeat = pl[pkeep].copy()
    f = f.merge(pfeat, on=["gid", "pid"], how="left")
    # Opponent / own starting-center prior foul tendency
    cand = pl[pl["posg"].astype(str).str.upper().str[:1] == "C"].sort_values(
        ["gid", "team", "starter", "min"], ascending=[True, True, False, False])
    if len(cand):
        c0 = cand.groupby(["gid", "team"], as_index=False).head(1)[["gid", "team", "pid"]]
        c0 = c0.merge(pfeat[["gid", "pid", "pf36_10", "pf_10", "pf36_5", "pf_5"]],
                      left_on=["gid", "pid"], right_on=["gid", "pid"], how="left")
        c0 = c0.rename(columns={"pf36_10": "c_pf36_10", "pf_10": "c_pf_10",
                                "pf36_5": "c_pf36_5", "pf_5": "c_pf_5"})
        c0 = c0[["gid", "team", "c_pf36_10", "c_pf_10", "c_pf36_5", "c_pf_5"]]
        own_c = c0.rename(columns={"c_pf36_10": "own_c_pf36_10", "c_pf_10": "own_c_pf_10",
                                   "c_pf36_5": "own_c_pf36_5", "c_pf_5": "own_c_pf_5"})
        opp_c = c0.rename(columns={"team": "opp", "c_pf36_10": "opp_c_pf36_10",
                                   "c_pf_10": "opp_c_pf_10", "c_pf36_5": "opp_c_pf36_5",
                                   "c_pf_5": "opp_c_pf_5"})
        f = f.merge(own_c, on=["gid", "team"], how="left")
        f = f.merge(opp_c, on=["gid", "opp"], how="left")
    else:
        for c in ["own_c_pf36_10", "own_c_pf_10", "own_c_pf36_5", "own_c_pf_5",
                  "opp_c_pf36_10", "opp_c_pf_10", "opp_c_pf36_5", "opp_c_pf_5"]:
            f[c] = np.nan
    # Crew merge on gid
    cr = crew["crew_all"].copy()
    cr["gid"] = cr["gid"].astype(str)
    f = f.merge(cr, on="gid", how="left")
    for c in ["crew_whistle_shrunk", "crew_fta_shrunk", "crew_pace_shrunk", "crew_n_prior"]:
        f[c] = pd.to_numeric(f.get(c), errors="coerce").fillna(0.0)
    f["crew_has"] = (f["crew_n_prior"] > 0).astype(float)
    # Causal composite index features
    z = _causal_z(f, ["fta36_10", "fta_per_fga_10", "draw_fta100_10", "opp_defpf100_10",
                      "crew_whistle_shrunk", "crew_fta_shrunk", "opp_c_pf36_10",
                      "own_c_pf36_10", "reb36_10"])
    f["z_fta36"] = z["fta36_10"]
    f["z_ftafga"] = z["fta_per_fga_10"]
    f["z_teamdraw"] = z["draw_fta100_10"]
    f["z_oppfoul"] = z["opp_defpf100_10"]
    f["z_crew"] = z["crew_whistle_shrunk"]
    f["z_crew_fta"] = z["crew_fta_shrunk"]
    f["z_oppcpf"] = z["opp_c_pf36_10"]
    f["z_owncpf"] = z["own_c_pf36_10"]
    f["z_reb36"] = z["reb36_10"]
    f["phys_idx"] = np.mean([f["z_fta36"], f["z_ftafga"], f["z_oppfoul"], f["z_crew"]], axis=0)
    f["phys_idx_nocrew"] = np.mean([f["z_fta36"], f["z_ftafga"], f["z_oppfoul"]], axis=0)
    f["slasher"] = ((f["fta_per_fga_10"] >= 0.25) & (f["fta36_10"] >= 4.0)).astype(float)
    f["high_fta"] = (f["fta36_10"] >= 5.0).astype(float)
    f["ft_dependent"] = pd.to_numeric(f.get("ft_pts_share_10"), errors="coerce").fillna(0.0)
    f["whistle_x_fta"] = f["crew_whistle_shrunk"] * f["z_fta36"]
    f["crew_x_teamdraw"] = f["crew_whistle_shrunk"] * f["z_teamdraw"]
    f["oppfoul_x_fta"] = f["z_oppfoul"] * f["z_ftafga"]
    f["crew_x_phys"] = f["crew_whistle_shrunk"] * f["phys_idx_nocrew"]
    f["phys_x_slasher"] = f["phys_idx"] * f["slasher"]
    is_big = pd.to_numeric(f.get("is_big"), errors="coerce").fillna(0.0)
    is_c = pd.to_numeric(f.get("is_c"), errors="coerce").fillna(0.0)
    f["opp_c_foul_x_crew"] = f["z_oppcpf"] * f["z_crew"]
    f["big_foultrouble_idx"] = is_big * f["z_oppcpf"]
    f["big_c_foul_idx"] = is_c * f["z_owncpf"]
    f["reb_phys_idx"] = is_big * f["z_reb36"] * (0.5 * f["z_oppcpf"] + 0.5 * f["z_crew"])
    f["reb_foultrouble_idx"] = is_big * (0.5 * f["z_oppcpf"] + 0.5 * f["z_crew"])
    f["crew_x_reb_big"] = is_big * f["z_crew"] * f["z_reb36"]
    f["big_crew_flag"] = is_big * (f["crew_whistle_shrunk"] >= 0.0).astype(float)
    f["slasher_crew"] = f["slasher"] * (f["crew_whistle_shrunk"] >= 0.0).astype(float)
    f["foultrouble_flag"] = ((pd.to_numeric(f.get("opp_c_pf36_10"), errors="coerce").fillna(0.0) >= 4.5)
                             & (f["crew_whistle_shrunk"] >= 0.0)).astype(float)
    f["c_foul_crew_spike"] = is_c * (
        (pd.to_numeric(f.get("own_c_pf36_10"), errors="coerce").fillna(0.0) >= 4.5)
        & (f["crew_whistle_shrunk"] >= 0.0)).astype(float)
    log(f"feature frame rows={len(f):,} cols={f.shape[1]} "
        f"seasons={f.groupby('season_label').size().to_dict()} "
        f"crew_cov={float((f['crew_has'] > 0).mean()):.3f}")
    return f


# ---------------------------------------------------------------------------
# PBP auxiliary foul/paint/free-throw creative variables (2025-26 + 2026-27)
# ---------------------------------------------------------------------------
TRI_MAP = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH",
           "WAS": "WSH", "CHO": "CHA", "PHO": "PHX"}


def _norm_team(s):
    s = str(s).strip().upper()
    return TRI_MAP.get(s, s)


def _pbp_team_rates(rows):
    d = pd.DataFrame(rows)
    if not len(d):
        return d
    for c in ["n_plays", "ft_events", "shots", "paint", "sf_commit", "pf_commit"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d["pbp_ft_per_shot"] = d["ft_events"] / d["shots"].clip(lower=1.0)
    d["pbp_paint_rate"] = d["paint"] / d["shots"].clip(lower=1.0)
    d["pbp_sf_commit_rate"] = d["sf_commit"] / d["n_plays"].clip(lower=1.0)
    d["pbp_pf_commit_rate"] = d["pf_commit"] / d["n_plays"].clip(lower=1.0)
    return d


def build_pbp_roll_524():
    log("parsing PBP summary_slim + 2026-27 PBP for foul/paint/free-throw rates ...")
    rows = []
    shot_keys = ("shot", "layup", "dunk", "hook", "floater", "tip", "heave")
    for f in glob.glob(str(PBP_DIR / "*.json")):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        gid = str(o.get("id"))
        comps = {str(c.get("id")): _norm_team(c.get("abbr"))
                 for c in (o.get("competitors") or [])}
        abbrs = [v for v in comps.values() if v]
        if len(set(abbrs)) < 2:
            continue
        agg = {ab: dict(gid=gid, date_et=date_et, team=ab, n_plays=0, ft_events=0,
                        shots=0, paint=0, sf_commit=0, pf_commit=0) for ab in abbrs}
        for p in (o.get("plays") or []):
            tm = comps.get(str(p.get("tm")))
            if tm not in agg:
                continue
            t = str(p.get("t") or "").lower()
            x = str(p.get("x") or "").lower()
            agg[tm]["n_plays"] += 1
            if "free throw" in t:
                agg[tm]["ft_events"] += 1
            if "shooting foul" in t:
                agg[tm]["sf_commit"] += 1
                agg[tm]["pf_commit"] += 1
            elif "foul" in t and "offensive" in t:
                agg[tm]["pf_commit"] += 1
            elif "foul" in t:
                agg[tm]["pf_commit"] += 1
            if any(k in t for k in shot_keys):
                agg[tm]["shots"] += 1
                m = re.search(r"(\d+)\s*(?:'|foot|feet|ft)", x)
                dist = int(m.group(1)) if m else (30 if ("three" in x or "3pt" in x) else 10)
                if (dist <= 4 or "layup" in t or "dunk" in t or "floater" in t or "tip" in t):
                    agg[tm]["paint"] += 1
        for ab in abbrs:
            rows.append(agg[ab])
    if PBP26.exists():
        try:
            p = pd.read_parquet(PBP26, columns=["nba_game_id", "game_date", "action_type",
                                                "sub_type", "description", "team_tricode"])
            p["date_et"] = p["game_date"].astype(str).str[:10]
            p["team"] = p["team_tricode"].map(lambda x: _norm_team(x) if pd.notna(x) else None)
            p = p[p["team"].notna()].copy()
            for gid, g in p.groupby("nba_game_id", sort=False):
                date_et = str(g["date_et"].iloc[0])
                teams = sorted(set(g["team"]))
                if len(teams) < 2:
                    continue
                agg = {ab: dict(gid=str(gid), date_et=date_et, team=ab, n_plays=0,
                                ft_events=0, shots=0, paint=0, sf_commit=0, pf_commit=0)
                       for ab in teams}
                for r in g.itertuples(index=False):
                    tm = r.team
                    if tm not in agg:
                        continue
                    at = str(r.action_type or "")
                    st = str(r.sub_type or "")
                    desc = str(r.description or "").lower()
                    agg[tm]["n_plays"] += 1
                    if at == "Free Throw":
                        agg[tm]["ft_events"] += 1
                    elif at == "Foul":
                        agg[tm]["pf_commit"] += 1
                        if "Shooting" in st:
                            agg[tm]["sf_commit"] += 1
                    elif at in ("Made Shot", "Missed Shot", "Heave") or "Shot" in at:
                        agg[tm]["shots"] += 1
                        if any(k in desc or k in st.lower() for k in
                               ("layup", "dunk", "floater", "tip")):
                            agg[tm]["paint"] += 1
                for ab in teams:
                    rows.append(agg[ab])
        except Exception as e:
            log(f"pbp26 parse warning: {e}")
    d = _pbp_team_rates(rows)
    if not len(d):
        return pd.DataFrame()
    d["date_dt"] = pd.to_datetime(d["date_et"], errors="coerce")
    d = d.drop_duplicates(["gid", "team"]).sort_values(["team", "date_et", "gid"])
    d["team"] = d["team"].map(_norm_team)
    g = d.groupby("team", sort=False)
    cols = ["pbp_ft_per_shot", "pbp_paint_rate", "pbp_sf_commit_rate", "pbp_pf_commit_rate"]
    for c in cols:
        d[f"{c}_10"] = g[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    keep = ["team", "date_dt"] + [f"{c}_10" for c in cols]
    out = d[keep].dropna(subset=["date_dt"]).sort_values("date_dt").reset_index(drop=True)
    log(f"PBP team games={len(d):,} teams={d['team'].nunique()} dates={d['date_et'].nunique()}")
    return out


def attach_pbp_524(f, pbp):
    f = f.copy()
    pcols = ["pbp_ft_per_shot_10", "pbp_paint_rate_10", "pbp_sf_commit_rate_10",
             "pbp_pf_commit_rate_10"]
    if pbp is None or not len(pbp):
        for c in pcols:
            f[c] = np.nan
        for c in pcols:
            f["opp_" + c] = np.nan
        return f
    left = f.copy()
    left["_dt"] = pd.to_datetime(left["date_et"].astype(str), errors="coerce")
    left["_row"] = np.arange(len(left))
    left["_team_n"] = left["team"].map(_norm_team)
    left["_opp_n"] = left["opp"].map(_norm_team)
    r = pbp.sort_values("date_dt")
    for key, suffix in [("_team_n", ""), ("_opp_n", "opp_")]:
        m = pd.merge_asof(left.sort_values("_dt"), r, left_on="_dt", right_on="date_dt",
                          left_by=key, right_by="team", direction="backward",
                          allow_exact_matches=False)
        m = m.sort_values("_row")
        for c in pcols:
            f[suffix + c] = m[c].to_numpy(float) if c in m.columns else np.nan
    return f


# ---------------------------------------------------------------------------
# Historical real-vig odds_hist consensus (>=2 books, closing) + audit
# ---------------------------------------------------------------------------
def am2imp(price):
    p = np.asarray(price, dtype=float)
    dec = np.where(p > 0, p / 100.0 + 1.0,
                   np.where(p < 0, 100.0 / np.where(p < 0, -p, np.nan) + 1.0, np.nan))
    return np.where(np.isfinite(dec) & (dec > 1.0), 1.0 / dec, np.nan)


def load_odds_consensus_524():
    log("loading read-only odds_hist.db NBA PTS/REB multi-book consensus (>=2 books) ...")
    s = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
    q = """
        SELECT market, player, line, over_price, under_price, book, commence_time, snapshot_ts
        FROM prop_lines
        WHERE sport='basketball_nba' AND market IN ('player_points','player_rebounds')
    """
    df = pd.read_sql_query(q, s)
    s.close()
    df["date_et"] = pd.to_datetime(df["commence_time"], utc=True, errors="coerce"
                                   ).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["snap_ts"] = pd.to_datetime(df["snapshot_ts"], utc=True, errors="coerce")
    df = df[df["date_et"].notna() & df["line"].notna()
            & df["over_price"].notna() & df["under_price"].notna()].copy()
    df["stat"] = df["market"].map({"player_points": "pts", "player_rebounds": "reb"})
    df["nk"] = df["player"].map(norm_name)
    io = am2imp(df["over_price"].to_numpy(float))
    iu = am2imp(df["under_price"].to_numpy(float))
    ok = np.isfinite(io) & np.isfinite(iu) & (io > 0.01) & (io < 0.99) & (iu > 0.01) & (iu < 0.99)
    df = df.loc[ok].copy()
    io = io[ok]; iu = iu[ok]
    df["fair_over"] = io / (io + iu)
    df["imp_over"] = io
    line2 = df["line"].to_numpy(float) * 2.0
    half_ok = (np.abs(line2 - np.round(line2)) < 1e-6) & ((np.round(line2).astype(int) % 2) == 1)
    df = df.loc[half_ok].copy()
    df["N"] = np.round(df["line"].to_numpy(float) + 0.5).astype(int)
    df = df.sort_values(["stat", "nk", "date_et", "line", "book", "snap_ts"])
    close_bl = df.groupby(["stat", "nk", "date_et", "line", "book"], as_index=False).tail(1)
    close = close_bl.groupby(["stat", "nk", "date_et", "line", "N"], as_index=False).agg(
        market_p_close=("fair_over", "mean"),
        imp_over_close=("imp_over", "mean"),
        n_books_close=("book", "nunique"))
    close = close[close["n_books_close"] >= 2].copy()
    log(f"odds_hist consensus rows={len(close):,} by_stat={close.groupby('stat').size().to_dict()}")
    audit = dict(
        source="data/odds_hist.db prop_lines (read-only URI ?mode=ro)",
        n_rows_raw=int(len(df)), n_books_distinct=int(df["book"].nunique()),
        consensus_rows=int(len(close)), n_books_min=2,
        frac_over_under_sum_gt_1=float((io + iu > 1.0).mean()) if len(io) else None,
        note=("per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged "
              "across >=2 books; zero translated_main_fair or synthetic fair==ok rows used."))
    return dict(close=close, audit=audit)


def audit_consensus_main():
    try:
        d = pd.read_parquet(FS_PARLAY, columns=["sport", "season", "market", "side",
                                                "price_source", "fair", "ask"])
        nba = d[d["sport"] == "NBA"]
        n = nba[nba["price_source"] == "consensus_main"]
        banned = nba[nba["price_source"] == "translated_main_fair"]
        ptsreb = n[n["market"].isin(["pts", "reb"]) & (n["side"].astype(str).str.upper() == "YES")]
        return dict(
            fs_parlay_nba_total=int(len(nba)),
            nba_translated_main_fair_banned_rows=int(len(banned)),
            nba_consensus_main_rows=int(len(n)),
            pts_reb_consensus_main_rows=int(len(ptsreb)),
            fair_eq_ask_rate_pts_reb=float((pd.to_numeric(ptsreb["fair"], errors="coerce")
                                           == pd.to_numeric(ptsreb["ask"], errors="coerce")).mean())
            if len(ptsreb) else None,
            note="translated_main_fair is banned and not used in any ROI/EDGE claim.")
    except Exception as e:
        return dict(error=str(e))


def load_fs_base_524():
    cols = ["gid", "pid", "date_et", "season", "stat", "player", "team", "opp", "line",
            "actual", "min", "n_prior", "mean_stat", "sd_stat", "min_mean", "rest_days",
            "b2b", "games_last7", "dvp_stat", "pace_game", "t_pace", "ot_pace",
            "t_net_rtg", "ot_net_rtg", "home", "prior_over_main"]
    fs = pd.read_parquet(FS_BASE, columns=cols)
    fs = fs[fs["stat"].isin(STATS) & fs["actual"].notna() & (fs["min"] >= 1)].copy()
    fs["gid"] = fs["gid"].astype(str)
    fs["pid"] = fs["pid"].astype(str)
    fs["season"] = fs["season"].astype(str)
    fs["date_et"] = fs["date_et"].astype(str)
    fs["nk"] = fs["player"].map(norm_name)
    fs["N"] = np.round(pd.to_numeric(fs["line"], errors="coerce").to_numpy(float) + 0.5)
    fs = fs[fs["N"].notna()].copy()
    fs["N"] = fs["N"].astype(int)
    log(f"fs_nba_base rows={len(fs):,} by_season_stat={fs.groupby(['season', 'stat']).size().to_dict()}")
    return fs


def build_hist_panel(fs, odds, feats):
    log("building historical PTS/REB panel (real-vig odds_hist consensus x fs_nba_base x causal feats) ...")
    close = odds["close"].copy()
    m = fs.merge(close, on=["stat", "nk", "date_et", "N"], how="inner", suffixes=("", "_odd"))
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g]) if c != "min"]
    allf = list(dict.fromkeys(allf + PBP_FEATS))
    keep = ["gid", "pid", "date_et", "season_label", "posg" if "posg" in feats.columns else "is_c"]
    keep += [c for c in allf if c in feats.columns]
    keep = list(dict.fromkeys(keep))
    ff = feats[keep].drop_duplicates(["gid", "pid"]).copy()
    m = m.drop(columns=[c for c in ["posg_pf"] if c in m.columns], errors="ignore")
    m = m.merge(ff, on=["gid", "pid"], how="left", suffixes=("", "_f"))
    m = m[~m["date_et"].str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    m["y_yes"] = (m["actual"].to_numpy(float) >= m["N"].to_numpy(int)).astype(float)
    m["market_logit"] = logit(m["market_p_close"])
    m = m[(m["market_p_close"] > 0.002) & (m["market_p_close"] < 0.998)
          & (m["N"] >= 1) & (m["N"] <= 70) & m["actual"].notna()].copy()
    m["season_label"] = m["season"].astype(str)
    for bn, (lo, hi) in BANDS:
        m[bn] = ((m["market_p_close"] >= lo - 1e-9) & (m["market_p_close"] <= hi + 1e-9)).astype(int)
    log(f"hist panel rows={len(m):,} by season/stat={m.groupby(['season_label', 'stat']).size().to_dict()} "
        f"band35_65={int(m['band35_65'].sum()):,} "
        f"feat_cov_fta36={float(m['fta36_10'].notna().mean() if 'fta36_10' in m.columns else 0):.3f} "
        f"crew_cov={float(m['crew_has'].mean() if 'crew_has' in m.columns else 0):.3f}")
    return m


# ---------------------------------------------------------------------------
# Feature groups and models
# ---------------------------------------------------------------------------
FEAT_SETS = {
    "hist": [
        "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "reb_5", "reb_10", "reb_20",
        "ast_5", "ast_10", "ast_20", "ast36_5", "ast36_10", "ast36_20", "pts36_5", "pts36_10",
        "pts36_20", "tpm_10", "tov_10", "stl_10", "fga_10", "fta_10", "usage_10",
        "ast_share_10", "pts_share_10", "min_share_10", "pts_sd10", "ast_sd10", "min_sd10",
        "n_prior_games", "rest_days", "b2b", "games_last7",
        "team_pace_10", "team_ast_per_fgm_10", "team_tpa_rate_10",
        "opp_pace_10", "opp_ast_per_fgm_10", "opp_tpa_rate_10",
        "opp_allow_fta_rate_10", "opp_def_pts_per100_10",
        "is_g", "is_f", "is_c", "is_big", "starter",
    ],
    "phys": [
        "fta36_5", "fta36_10", "fta36_20", "fta_per_fga_5", "fta_per_fga_10", "fta_per_fga_20",
        "ft_rate_5", "ft_rate_10", "ft_rate_20", "reb36_5", "reb36_10", "reb36_20",
        "pf36_5", "pf36_10", "pf36_20", "ftm36_10", "ft_pts_share_10",
        "draw_fta100_10", "draw_ftarate_10", "own_defpf100_10", "own_allow_fta100_10",
        "opp_defpf100_10", "opp_allow_fta100_10", "opp_draw_fta100_10", "opp_pace524_10",
        "opp_c_pf36_10", "opp_c_pf_10", "own_c_pf36_10", "own_c_pf_10",
        "phys_idx", "phys_idx_nocrew", "slasher", "high_fta", "ft_dependent",
        "oppfoul_x_fta", "phys_x_slasher", "big_foultrouble_idx", "big_c_foul_idx",
        "reb_phys_idx", "reb_foultrouble_idx", "foultrouble_flag",
    ],
    "whistle": [
        "crew_whistle_shrunk", "crew_fta_shrunk", "crew_pace_shrunk", "crew_has",
        "whistle_x_fta", "crew_x_teamdraw", "crew_x_phys", "opp_c_foul_x_crew",
        "crew_x_reb_big",
    ],
    "creative": [
        "big_crew_flag", "slasher_crew", "c_foul_crew_spike",
        "sr_big_pts", "sr_big_ast", "sr_big_pts_spike", "sr_big_ast_spike", "sec_ast_spike",
    ],
}
FEAT_GROUPS = {
    "hist": FEAT_SETS["hist"],
    "phys": FEAT_SETS["hist"] + FEAT_SETS["phys"],
    "whistle": FEAT_SETS["hist"] + FEAT_SETS["phys"] + FEAT_SETS["whistle"],
    "full": FEAT_SETS["hist"] + FEAT_SETS["phys"] + FEAT_SETS["whistle"] + FEAT_SETS["creative"],
}
ALL_GRPS = list(FEAT_GROUPS.keys())
PBP_FEATS = ["pbp_ft_per_shot_10", "pbp_paint_rate_10", "pbp_sf_commit_rate_10",
             "pbp_pf_commit_rate_10", "opp_pbp_ft_per_shot_10", "opp_pbp_paint_rate_10",
             "opp_pbp_sf_commit_rate_10", "opp_pbp_pf_commit_rate_10"]


def fit_scaler_524(df, feats):
    return F.fit_feature_scaler(df, feats)


def apply_scaler_524(df, feats, scaler):
    return F.apply_feature_scaler(df, feats, scaler)


def compute_mu_base_524(df, stat, league_mean, k=3.0):
    col_prior = "pts_10" if stat == "pts" else "reb_10"
    prior = pd.to_numeric(df[col_prior], errors="coerce").to_numpy(float) \
        if col_prior in df.columns else np.full(len(df), np.nan)
    n = pd.to_numeric(df["n_prior_games"], errors="coerce").fillna(0).to_numpy(float) \
        if "n_prior_games" in df.columns else np.zeros(len(df))
    n = np.clip(n, 0.0, 10.0)
    prior = np.where(np.isfinite(prior) & (prior > 0), prior, league_mean)
    mu = (n * prior + k * league_mean) / (n + k)
    return np.clip(mu, 0.05, 45.0)


def fit_all_models_524(train, stat):
    y = train["actual"].to_numpy(float)
    league_mean = float(np.nanmean(y))
    mu_base = compute_mu_base_524(train, stat, league_mean)
    out = dict(stat=stat, league_mean=league_mean, feats={}, nb2={}, resid={}, hgb={})
    ybin = (train["actual"].to_numpy(float) >= train["N"].to_numpy(int)).astype(float)
    mlog = np.asarray(logit(train["market_p_close"]), float)
    tr = train.copy()
    tr["_y"] = ybin
    for grp, feats in FEAT_GROUPS.items():
        feats_c = [c for c in dict.fromkeys(feats) if c != "min"]
        out["feats"][grp] = feats_c
        scaler = fit_scaler_524(train, feats_c)
        X = apply_scaler_524(train, feats_c, scaler)
        beta = F.fit_glm_mu(X, y, np.log(mu_base), l2=2.0)
        mu_glm = np.clip(np.exp(np.log(mu_base) + X @ beta), 0.02, 60.0)
        alpha = F.fit_nb2_alpha(y, mu_glm)
        out["nb2"][grp] = dict(scaler=scaler, beta=beta, alpha=alpha)
        th = F.fit_resid_logit(X, ybin, mlog, l2=5.0)
        out["resid"][grp] = dict(scaler=scaler, theta=th)
        out["hgb"][grp] = F.fit_hgb(tr, feats_c, mlog)
    return out


def predict_all_models_524(fit, df, stat, market_col="market_p_close"):
    mu_base = compute_mu_base_524(df, stat, fit["league_mean"])
    ybin = ((df["actual"].to_numpy(float) >= df["N"].to_numpy(int)).astype(float)
            if "actual" in df.columns else np.zeros(len(df)))
    mkt = pd.to_numeric(df[market_col], errors="coerce").to_numpy(float)
    mlog = np.asarray(logit(mkt), float)
    tmp = df.copy()
    tmp["_y"] = ybin
    out = {}
    for grp, feats in fit["feats"].items():
        nb = fit["nb2"][grp]
        X = apply_scaler_524(df, feats, nb["scaler"])
        mu = np.clip(np.exp(np.log(mu_base) + X @ nb["beta"]), 0.02, 60.0)
        out[f"p_NB2_{grp}"] = F.nb2_sf(df["N"].to_numpy(float), mu, nb["alpha"])
        rs = fit["resid"][grp]
        Xr = apply_scaler_524(df, feats, rs["scaler"])
        out[f"p_ResidLogit_{grp}"] = F.predict_resid_logit(Xr, mlog, rs["theta"])
        out[f"p_HGB_{grp}"] = F.predict_hgb(fit["hgb"][grp], tmp, feats, mlog)
    return out


def run_hist_eval(panel):
    log("=== historical OOS F1/F2 evaluation vs B1_market_close (real-vig consensus) ===")
    summaries = []
    model_names = [(f"{mn}_{grp}", f"p_{mn}_{grp}")
                   for mn in ["NB2", "ResidLogit", "HGB"] for grp in ALL_GRPS]
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        for fold in FOLDS:
            tr = sp[sp["season_label"].isin(fold["train"])].copy()
            te = sp[sp["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            overlap = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
            fit = fit_all_models_524(tr, stat)
            preds = predict_all_models_524(fit, te, stat, market_col="market_p_close")
            for k, v in preds.items():
                te[k] = v
            y = te["y_yes"].to_numpy(float)
            mkt = te["market_p_close"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            for label, pcol in model_names:
                p = te[pcol].to_numpy(float)
                for band, (lo, hi) in BANDS:
                    mask = (mkt >= lo - 1e-9) & (mkt <= hi + 1e-9)
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    cls = [("gid", gid[mask]), ("date", date[mask])]
                    for metric in ["brier", "logloss"]:
                        delta = (loss_vals(p[mask], y[mask], metric)
                                 - loss_vals(mkt[mask], y[mask], metric))
                        add_delta_test("hist", f"hist_{metric}", "score", stat, fold["name"],
                                       label, metric, band, "B1_market_close", delta, cls,
                                       extra=dict(n_dates=int(len(set(date[mask]))),
                                                  n_games=int(len(set(gid[mask])))))
            m35 = te["band35_65"].to_numpy(int) == 1
            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(tr)),
                        n_test=int(len(te)), n_gid_overlap=int(overlap),
                        n_band35_65=int(m35.sum()),
                        n_band35_70=int((te["band35_70"].to_numpy(int) == 1).sum()),
                        n_games_test=int(te["gid"].nunique()),
                        hit_rate_test=float(y.mean()), market_mean=float(mkt.mean()),
                        market_brier=float(np.mean((mkt - y) ** 2)),
                        market_logloss=float(np.mean(loss_vals(mkt, y, "logloss"))),
                        market_brier_band35_65=float(np.mean((mkt[m35] - y[m35]) ** 2)) if m35.sum() else None)
            for mn in ["NB2", "ResidLogit", "HGB"]:
                for grp in ALL_GRPS:
                    pc = f"p_{mn}_{grp}"
                    if pc in te.columns:
                        pm = te[pc].to_numpy(float)
                        summ[f"brier_{mn}_{grp}"] = float(np.mean((pm - y) ** 2))
                        summ[f"logloss_{mn}_{grp}"] = float(np.mean(loss_vals(pm, y, "logloss")))
                        summ[f"brier_{mn}_{grp}_band35_65"] = (
                            float(np.mean((pm[m35] - y[m35]) ** 2)) if m35.sum() else None)
            # B1_cont diagnostic (Gaussian from prior mean/sd), non-qualifying strawman
            sdcol = "pts_sd10" if stat == "pts" else "reb_sd10"
            if sdcol not in te.columns and stat == "reb":
                te["reb_sd10"] = pd.to_numeric(te.get("reb_10"), errors="coerce") * 0.45
                sdcol = "reb_sd10"
            if sdcol in te.columns:
                mu_b = compute_mu_base_524(te, stat, fit["league_mean"])
                sd_b = pd.to_numeric(te[sdcol], errors="coerce").fillna(
                    float(pd.to_numeric(tr[sdcol], errors="coerce").median()
                          if sdcol in tr.columns else 4.0)).to_numpy(float)
                sd_b = np.clip(sd_b, 0.8, 30.0)
                p_cont = 1.0 - norm.cdf(te["N"].to_numpy(float) - 0.5, loc=mu_b, scale=sd_b)
                summ["brier_B1_cont"] = float(np.mean((p_cont - y) ** 2))
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(tr):,} test={len(te):,} "
                f"band35_65={int(m35.sum()):,} gid_overlap={overlap} "
                f"mkt_brier={summ['market_brier']:.4f} "
                f"ResidFull={summ.get('brier_ResidLogit_full', float('nan')):.4f} "
                f"HGBFull={summ.get('brier_HGB_full', float('nan')):.4f}")
    return summaries


def run_pbp_aux(panel):
    log("=== PBP aux chronological split (2025-26 H1 -> H2) + t2735u creative ===")
    use_cols = [c for c in PBP_FEATS if c in panel.columns] + FEAT_SETS["hist"]
    use_cols = list(dict.fromkeys(use_cols))
    sums, final_pbp = [], {}
    for stat in STATS:
        sp = panel[(panel["stat"] == stat) & (panel["season_label"] == "2025-26")
                   & panel["pbp_ft_per_shot_10"].notna()].copy()
        if len(sp) < 400:
            continue
        dates = sorted(sp["date_et"].astype(str).unique())
        mid = dates[len(dates) // 2]
        tr = sp[sp["date_et"].astype(str) < mid].copy()
        te = sp[sp["date_et"].astype(str) >= mid].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        scaler = fit_scaler_524(tr, use_cols)
        Xtr = apply_scaler_524(tr, use_cols, scaler)
        ytr = tr["y_yes"].to_numpy(float)
        mtr = np.asarray(logit(tr["market_p_close"]), float)
        th = F.fit_resid_logit(Xtr, ytr, mtr, l2=5.0)
        Xte = apply_scaler_524(te, use_cols, scaler)
        mte = np.asarray(logit(te["market_p_close"]), float)
        p = F.predict_resid_logit(Xte, mte, th)
        y = te["y_yes"].to_numpy(float)
        mkt = te["market_p_close"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy(); date = te["date_et"].astype(str).to_numpy()
        for band, (lo, hi) in BANDS:
            mask = (mkt >= lo - 1e-9) & (mkt <= hi + 1e-9)
            if int(mask.sum()) < MIN_CELL_N:
                continue
            cls = [("gid", gid[mask]), ("date", date[mask])]
            for metric in ["brier", "logloss"]:
                delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mkt[mask], y[mask], metric)
                add_delta_test("hist", "pbp_aux_f3cre", "score", stat, "PBP25H2",
                               "PBP_ResidLogit", metric, band, "B1_market_close", delta, cls)
        sums.append(dict(stat=stat, split_date=mid, n_train=int(len(tr)), n_test=int(len(te)),
                         brier_market=float(np.mean((mkt - y) ** 2)),
                         brier_pbp=float(np.mean((p - y) ** 2))))
        scaler_f = fit_scaler_524(sp, use_cols)
        Xf = apply_scaler_524(sp, use_cols, scaler_f)
        th_f = F.fit_resid_logit(Xf, sp["y_yes"].to_numpy(float),
                                 np.asarray(logit(sp["market_p_close"]), float), l2=5.0)
        final_pbp[stat] = dict(feats=use_cols, scaler=scaler_f, theta=th_f)
        log(f"  PBP aux {stat}: train={len(tr)} test={len(te)} "
            f"brier mkt={sums[-1]['brier_market']:.4f} pbp={sums[-1]['brier_pbp']:.4f}")
    return sums, final_pbp


# ---------------------------------------------------------------------------
# F3 merge, scoring, taker arms
# ---------------------------------------------------------------------------
def build_f3_features_524(legs, feats, pbp):
    log("merging F3 legs with 2026-27 causal features (ET slate_date, gid + normalized name) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g]) if c != "min"]
    allf = list(dict.fromkeys(allf + PBP_FEATS))
    keep = ["gid", "nk", "pid", "date_et", "team", "opp", "posg", "dnp", "min", "played"] + \
           [c for c in allf if c in f26.columns]
    keep = list(dict.fromkeys(keep))
    f26 = f26[keep].copy()
    f26["gid"] = f26["gid"].astype(str)
    legs = legs.copy()
    legs["game_id"] = legs["game_id"].astype(str)
    m = legs.merge(f26, left_on=["game_id", "nk"], right_on=["gid", "nk"], how="left",
                   suffixes=("", "_box"))
    if "gid_box" in m.columns:
        m["box_gid"] = m["gid_box"]
        m = m.drop(columns=["gid_box"])
    else:
        m["box_gid"] = m["gid"]
    m["feat_match"] = np.where(m["pid"].notna(), "gid_name", "unmatched")
    um = m["pid"].isna()
    if um.any():
        f26b = f26.drop_duplicates(["nk", "team", "date_et"]).rename(columns={"team": "team_box"})
        fb = m.loc[um, ["nk", "team", "sd"]].merge(
            f26b, left_on=["nk", "team", "sd"], right_on=["nk", "team_box", "date_et"], how="left")
        cols_fb = [c for c in f26b.columns if c not in ("nk", "team_box", "date_et")]
        m_idx = m.index[um]
        for c in cols_fb:
            if c not in m.columns:
                m[c] = np.nan
            m.loc[m_idx, c] = fb[c].to_numpy()
        filled = m.loc[m_idx, "pid"].notna()
        m.loc[m_idx[filled.to_numpy()], "feat_match"] = "name_team_date"
    m["box_dnp"] = pd.to_numeric(m.get("dnp"), errors="coerce")
    m["box_min"] = pd.to_numeric(m.get("min"), errors="coerce")
    n_total = len(m)
    dnp_mask = (m["box_dnp"] == 1) | (m["box_min"] <= 0)
    unmatched = m["pid"].isna() | (m["feat_match"] == "prior_snapshot")
    m = m[~(dnp_mask | unmatched)].copy()
    m["n_excluded_dnp_unmatched"] = int(n_total - len(m))
    log(f"F3 legs total={n_total:,} kept_played={len(m):,} "
        f"excluded_dnp_unmatched={n_total - len(m):,} "
        f"by_series={m.groupby('series').size().to_dict()} "
        f"match={m['feat_match'].value_counts().to_dict()}")
    return m.reset_index(drop=True)


def build_f3_models(f3_legs, feats, final_fits, pbp_final):
    log("scoring F3 PTS/REB legs with F1+F2 final causal models ...")
    out = {}
    for stat in STATS:
        z = f3_legs[f3_legs["stat"] == stat].copy()
        if not len(z):
            out[stat] = z
            continue
        fit = final_fits.get(stat)
        if fit is None:
            out[stat] = z
            continue
        preds = predict_all_models_524(fit, z, stat, market_col="mid_yes")
        for k, v in preds.items():
            z[k] = v
        # PBP auxiliary model (trained on 2025-26 PBP rows) applied where PBP features exist
        pf = pbp_final.get(stat)
        if pf is not None and "pbp_ft_per_shot_10" in z.columns:
            ok = z["pbp_ft_per_shot_10"].notna()
            if int(ok.sum()) >= MIN_CELL_N:
                X = apply_scaler_524(z, pf["feats"], pf["scaler"])
                mlog = np.asarray(logit(pd.to_numeric(z["mid_yes"], errors="coerce")), float)
                p = F.predict_resid_logit(X, mlog, pf["theta"])
                z["p_PBP_ResidLogit"] = np.where(ok, p, np.nan)
        out[stat] = z
        log(f"  F3 scored {stat}: n={len(z):,} "
            f"brier_mid={float(np.mean((z['mid_yes'] - z['y_yes']) ** 2)):.4f} "
            f"ResidFull={float(np.mean((z['p_ResidLogit_full'] - z['y_yes']) ** 2)):.4f}")
    return out


def run_f3_scores(f3_all):
    log("=== F3 real-Kalshi score tests vs B1_market_real_mid (Brier/logloss) ===")
    summaries = []
    models = [(f"{mn}_{grp}", f"p_{mn}_{grp}")
              for mn in ["NB2", "ResidLogit", "HGB"] for grp in ALL_GRPS]
    models.append(("PBP_ResidLogit", "p_PBP_ResidLogit"))
    for stat in STATS:
        z = f3_all.get(stat)
        if z is None or not len(z):
            continue
        y = z["y_yes"].to_numpy(float)
        mid = pd.to_numeric(z["mid_yes"], errors="coerce").to_numpy(float)
        gid = z["gid"].astype(str).to_numpy()
        date = z["sd"].astype(str).to_numpy()
        ya = pd.to_numeric(z["ya"], errors="coerce").to_numpy(float)
        bands = {
            "all_f3": np.ones(len(z), dtype=bool),
            "band35_65": (ya >= 0.35 - 1e-9) & (ya <= 0.65 + 1e-9),
            "band35_70": (ya >= 0.35 - 1e-9) & (ya <= 0.70 + 1e-9),
        }
        for label, pcol in models:
            if pcol not in z.columns:
                continue
            p = pd.to_numeric(z[pcol], errors="coerce").to_numpy(float)
            ok = np.isfinite(p)
            for band, mask in bands.items():
                mk = mask & ok
                if int(mk.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mk]), ("date", date[mk])]
                for metric in ["brier", "logloss"]:
                    delta = loss_vals(p[mk], y[mk], metric) - loss_vals(mid[mk], y[mk], metric)
                    add_delta_test("F3", f"f3_{metric}", "score", stat, "F3", label, metric,
                                   band, "B1_market_real_mid", delta, cls,
                                   extra=dict(n_dates=int(len(set(date[mk]))),
                                              n_games=int(len(set(gid[mk])))))
        m35 = bands["band35_65"]
        summ = dict(stat=stat, n_legs=int(len(z)), n_games=int(z["gid"].nunique()),
                    n_dates=int(z["sd"].nunique()), n_band35_65=int(m35.sum()),
                    n_band35_70=int(bands["band35_70"].sum()),
                    hit_rate=float(y[m35].mean()) if m35.sum() else None,
                    mean_mid=float(mid[m35].mean()) if m35.sum() else None,
                    mean_ask_yes=float(ya[m35].mean()) if m35.sum() else None,
                    brier_mid_band35_65=float(np.mean((mid[m35] - y[m35]) ** 2)) if m35.sum() else None,
                    logloss_mid_band35_65=float(np.mean(loss_vals(mid[m35], y[m35], "logloss")))
                    if m35.sum() else None)
        for mn in ["NB2", "ResidLogit", "HGB"]:
            for grp in ALL_GRPS:
                pc = f"p_{mn}_{grp}"
                if pc in z.columns:
                    p = pd.to_numeric(z[pc], errors="coerce").to_numpy(float)
                    summ[f"brier_{mn}_{grp}_band35_65"] = (
                        float(np.mean((p[m35] - y[m35]) ** 2)) if m35.sum() else None)
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} "
            f"band35_65={int(m35.sum()):,} mid_brier={summ.get('brier_mid_band35_65')} "
            f"ResidFull={summ.get('brier_ResidLogit_full_band35_65')} "
            f"HGBFull={summ.get('brier_HGB_full_band35_65')}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya",
            "nb", "na", "result"]
    out = sub[[c for c in keep if c in sub.columns]].copy()
    out["side"] = "yes"
    out["price"] = np.asarray(price_arr, float)
    out["won"] = np.asarray(won_arr, bool)
    out["model_p"] = np.asarray(model_p_arr, float)
    out = out[(out["price"] > 0) & (out["price"] < 1) & out["price"].notna()].copy()
    return out.reset_index(drop=True)


def build_taker_arms(f3_all):
    log("=== building F3 real-ask YES taker arms (35-65/35-70c, exact ceil fee) ===")
    frames = [z for z in f3_all.values() if z is not None and len(z)]
    if not frames:
        return []
    all_legs = pd.concat(frames, ignore_index=True)
    for c in ["ya", "mid_yes", "yb", "nb", "na"]:
        if c in all_legs.columns:
            all_legs[c] = pd.to_numeric(all_legs[c], errors="coerce")
    all_legs["fee_yes"] = taker_fee(all_legs["ya"].to_numpy(float), TAKER)
    all_legs["band35_65"] = ((all_legs["ya"] >= 0.35 - 1e-9)
                             & (all_legs["ya"] <= 0.65 + 1e-9)).astype(int)
    all_legs["band35_70"] = ((all_legs["ya"] >= 0.35 - 1e-9)
                             & (all_legs["ya"] <= 0.70 + 1e-9)).astype(int)
    arms = []
    groups = [("ALL", all_legs)] + [(s, all_legs[all_legs["series"] == s].copy())
                                    for s in sorted(all_legs["series"].dropna().unique())]
    # pure YES band arms
    for gname, gdf in groups:
        if len(gdf) < MIN_CELL_N:
            continue
        for bname, lo, hi in [("35_65", 0.35, 0.65), ("35_70", 0.35, 0.70)]:
            mk = (gdf["ya"] >= lo - 1e-9) & (gdf["ya"] <= hi + 1e-9)
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = gdf.loc[mk].copy()
            tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                             (sub["result"] == "yes").to_numpy(bool),
                             pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
            arms.append(dict(label=f"pure_yes_{bname}_{gname}", trades=tr,
                             stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                             series=gname, model="pure", kind=f"pure_yes_{bname}"))
    # model-edge arms
    mod_specs = [("ResidLogit", "full"), ("HGB", "full"), ("NB2", "full"),
                 ("ResidLogit", "whistle"), ("HGB", "whistle"),
                 ("ResidLogit", "phys"), ("HGB", "phys")]
    for model, grp in mod_specs:
        pcol = f"p_{model}_{grp}"
        if pcol not in all_legs.columns:
            continue
        p_all = pd.to_numeric(all_legs[pcol], errors="coerce").to_numpy(float)
        ya_all = all_legs["ya"].to_numpy(float)
        fee_all = taker_fee(ya_all, TAKER)
        for thr in [0.02, 0.05]:
            for gname, gdf in groups:
                if len(gdf) < MIN_CELL_N:
                    continue
                idx = gdf.index.to_numpy()
                mask = ((gdf["band35_65"].to_numpy(int) == 1)
                        & np.isfinite(p_all[idx])
                        & (p_all[idx] - ya_all[idx] - fee_all[idx] > thr))
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                sub = gdf.loc[mask].copy()
                p = pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float)
                tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                                 (sub["result"] == "yes").to_numpy(bool), p)
                arms.append(dict(label=f"{model}_{grp}_edge{int(thr * 100)}_{gname}", trades=tr,
                                 stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                 series=gname, model=f"{model}_{grp}",
                                 kind=f"edge{int(thr * 100)}"))
    # creative physicality x whistle filter arms (full models + pure band filter)
    def _num(col, default=0.0):
        if col in all_legs.columns:
            return pd.to_numeric(all_legs[col], errors="coerce").fillna(default).to_numpy(float)
        return np.full(len(all_legs), default)
    is_big_v = _num("is_big")
    is_c_v = _num("is_c")
    slasher_v = _num("slasher")
    phys_v = _num("phys_idx")
    crew_v = _num("crew_whistle_shrunk")
    oppcpf_v = _num("opp_c_pf36_10")
    ft_v = _num("fta36_10")
    filters = {
        "filter_slasher": slasher_v > 0,
        "filter_highfta": ft_v >= 5.0,
        "filter_phys_idx": phys_v >= 0.5,
        "filter_crew_high": crew_v >= 0.25,
        "filter_big_foultrouble": (is_big_v > 0) & ((oppcpf_v >= 4.5) | (crew_v >= 0.25)),
        "filter_c_own_foul_crew": (is_c_v > 0) & (_num("own_c_pf36_10") >= 4.5) & (crew_v >= 0.0),
    }
    for fname, fmask in filters.items():
        for bname, lo, hi in [("35_65", 0.35, 0.65), ("35_70", 0.35, 0.70)]:
            band_mk = ((all_legs["ya"] >= lo - 1e-9) & (all_legs["ya"] <= hi + 1e-9)).to_numpy()
            mk = fmask & band_mk
            if int(mk.sum()) < MIN_CELL_N:
                continue
            sub = all_legs.loc[mk].copy()
            tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                             (sub["result"] == "yes").to_numpy(bool),
                             pd.to_numeric(sub["mid_yes"], errors="coerce").to_numpy(float))
            arms.append(dict(label=f"pure_yes_{bname}_{fname}_ALL", trades=tr,
                             stat="ALL", series="ALL", model="pure", kind=fname))
        pcol = "p_ResidLogit_full"
        if pcol in all_legs.columns:
            p_all = pd.to_numeric(all_legs[pcol], errors="coerce").to_numpy(float)
            ya_all = all_legs["ya"].to_numpy(float)
            fee_all = taker_fee(ya_all, TAKER)
            base = ((all_legs["band35_65"].to_numpy(int) == 1) & np.isfinite(p_all)
                    & (p_all - ya_all - fee_all > 0.02))
            mk = base & fmask
            if int(mk.sum()) >= MIN_CELL_N:
                sub = all_legs.loc[mk].copy()
                tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                                 (sub["result"] == "yes").to_numpy(bool), p_all[mk])
                arms.append(dict(label=f"ResidLogit_full_edge2_{fname}_ALL", trades=tr,
                                 stat="ALL", series="ALL", model="ResidLogit_full",
                                 kind=fname))
    log(f"  taker arms={len(arms)} total_trades={sum(len(a['trades']) for a in arms):,}")
    return arms


def add_taker_tests(tr, label, stat, series, family="f3_roi"):
    if tr is None or len(tr) < MIN_CELL_N:
        return []
    price = tr["price"].to_numpy(float)
    won = tr["won"].to_numpy(bool)
    fee = taker_fee(price, TAKER)
    profit = np.where(won, 1.0 - price, -price) - fee
    cost = price + fee
    out = []
    for cl_name, cl_col in [("gid", "gid"), ("date", "sd")]:
        br = boot_roi(profit, cost, tr[cl_col].astype(str).to_numpy(), seed=next_seed())
        rec = dict(id=f"ROI|{label}|{cl_name}", part="F3", kind="roi", family=family,
                   arm=label, stat=stat, series=series, fold="F3", liquidity="taker",
                   cluster=cl_name, side="yes", n=int(len(tr)),
                   n_games=int(tr["gid"].nunique()), n_dates=int(tr["sd"].nunique()),
                   avg_price=float(price.mean()), hit_rate=float(won.mean()),
                   roi=float(profit.sum() / cost.sum()), ci=br["ci"], p_value=br["p_two"],
                   p_pos=br["p_pos"], n_clusters=br["n_clusters"],
                   profit_sum=float(profit.sum()), cost_sum=float(cost.sum()), status="ok")
        TESTS.append(rec); out.append(rec)
    return out


# ---------------------------------------------------------------------------
# Maker fill-conditional simulation
# ---------------------------------------------------------------------------
def merge_maker_trades(trades, sh):
    if trades is None or len(trades) == 0 or sh is None or len(sh) == 0:
        return None
    tt = trades.copy()
    sm = sh[["ticker", "side", "gid", "slate_date", "L_bid", "fill_bid",
             "L_1c", "fill_1c", "ask", "hit"]].copy()
    sm = sm.rename(columns={"gid": "_sh_gid", "slate_date": "_sh_sd",
                            "ask": "_sh_ask", "hit": "_sh_hit"})
    m = tt.merge(sm, on=["ticker", "side"], how="inner", suffixes=("", "_t"))
    if not len(m):
        return None
    m["gid"] = m["_sh_gid"].astype(str)
    m["slate_date"] = m["_sh_sd"].astype(str)
    m["hit"] = pd.to_numeric(m["_sh_hit"], errors="coerce").fillna(0).astype(float)
    m["ask"] = pd.to_numeric(m["_sh_ask"], errors="coerce").astype(float)
    return m.reset_index(drop=True)


def run_maker_sim(arms):
    log("=== maker fill-conditional sim (maker_fill_simulator + shadow_sim.parquet) ===")
    if not SHADOW_SIM.exists():
        log("  shadow_sim.parquet missing; maker sim skipped")
        return dict(error="shadow_sim_missing", arms=[], n_as_tests=0, shadow_dates=[])
    try:
        spec = importlib.util.spec_from_file_location("maker_sim", MAKER_SIM)
        ms = importlib.util.module_from_spec(spec); spec.loader.exec_module(ms)
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
    except Exception as e:
        log(f"  maker simulator load failed: {e}")
        return dict(error=str(e), arms=[], n_as_tests=0, shadow_dates=[])
    base_pool = sh[sh["series"].isin(PROP_SERIES)
                   & (sh["ask"] >= 0.35 - 1e-9) & (sh["ask"] <= 0.90 + 1e-9)].copy()
    base_by = {"ALL": base_pool}
    for ser in PROP_SERIES:
        base_by[ser] = base_pool[base_pool["series"] == ser].copy()
    arms_out = []
    n_as = 0
    for arm in arms:
        label = arm["label"]
        tr = arm["trades"]
        m = merge_maker_trades(tr, sh)
        row = dict(label=label, model=arm["model"], kind=arm["kind"], series=arm["series"],
                   stat=arm.get("stat"), n_trades=int(len(tr)),
                   n_matched=int(len(m)) if m is not None else 0,
                   n_dates=int(m["slate_date"].nunique()) if m is not None and len(m) else 0,
                   n_games=int(m["gid"].nunique()) if m is not None and len(m) else 0)
        if m is None or len(m) < MIN_CELL_N:
            arms_out.append(row); continue
        for tag, (Lcol, Fcol) in [("bid", ("L_bid", "fill_bid")), ("bid1c", ("L_1c", "fill_1c"))]:
            st = ms.cell_stats(m, Lcol, Fcol, B=B_BOOT, seed=next_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]
            for cl_name, key in [("gid", "ci_gid"), ("date", "ci_date")]:
                bg = st.get(key, {}) or {}
                p_pos = bg.get("p_roi_fill_pos")
                p_two = float(min(1.0, 2.0 * p_pos)) if p_pos is not None else None
                rec = dict(id=f"MAKER|{label}|{tag}|{cl_name}", part="F3", kind="maker",
                           family="f3_maker", arm=label, model=arm["model"],
                           kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                           fold="F3", liquidity="maker", variant=tag, cluster=cl_name,
                           n=int(pt.get("n", len(m))), n_fill=int(pt.get("n_fill", 0)),
                           n_games=int(pt.get("n_games", 0) or 0),
                           n_dates=int(pt.get("n_dates", 0) or 0),
                           fill_rate=pt.get("fill_rate"), y_all=pt.get("y_all"),
                           y_fill=pt.get("y_fill"), adverse_vs_all=pt.get("adverse_vs_all"),
                           roi_uncond=pt.get("roi_uncond_ceil"), roi_fill=pt.get("roi_fill_ceil"),
                           ci=bg.get("roi_fill_ceil"), p_value=p_two, p_pos=p_pos,
                           n_clusters=bg.get("n_clusters"), status="ok")
                TESTS.append(rec)
            row[f"fill_{tag}"] = pt.get("n_fill")
            row[f"fill_rate_{tag}"] = pt.get("fill_rate")
            row[f"roi_fill_{tag}"] = pt.get("roi_fill_ceil")
            row[f"y_fill_{tag}"] = pt.get("y_fill")
            row[f"y_all_{tag}"] = pt.get("y_all")
            row[f"as_{tag}"] = pt.get("adverse_vs_all")
            base = base_by.get(arm["series"], base_by["ALL"])
            if base is not None and len(base) >= 50 and len(m) >= MIN_CELL_N:
                for cl_name, ccol in [("gid", "gid"), ("date", "slate_date")]:
                    bd = boot_as_diff(m, base, Fcol, ccol, seed=next_seed())
                    if bd.get("point") is None:
                        continue
                    rec = dict(id=f"AS|{label}|{tag}|{cl_name}", part="F3", kind="as",
                               family="as_reduction", arm=label, model=arm["model"],
                               kind_arm=arm["kind"], stat=arm.get("stat"), series=arm["series"],
                               fold="F3", cluster=cl_name, variant=tag, n=int(len(m)),
                               delta=bd.get("point"), ci=bd.get("ci"), p_value=bd.get("p_two"),
                               arm_as=bd.get("arm_as"), base_as=bd.get("base_as"),
                               n_clusters=bd.get("n_clusters"), status="ok")
                    TESTS.append(rec); n_as += 1
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched'] >= MIN_CELL_N)}/"
        f"{len(arms_out)} as_tests={n_as} shadow_dates={len(sh['slate_date'].astype(str).unique())}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "B=2000 gid/date bootstrap; maker fee 0.0175 ceil."))


# ---------------------------------------------------------------------------
# Multiplicity, gates, frozen evaluator, outputs
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value"))
                  for t in TESTS], float)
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
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} "
        f"BH<=0.05={int(np.nansum(qbh <= 0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm <= 0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS
                                         if t.get("q_bh_family") is not None
                                         and t["q_bh_family"] <= 0.05)),
                method="Benjamini-Hochberg + Holm across all formal tests; family-level BH stored")


def compute_gates(f3_cov, maker_info):
    def sig(t):
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh"); d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    hist_pass = [t for t in TESTS if t.get("part") in ("hist", "F3")
                 and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                 and t.get("metric") in ("brier", "logloss")
                 and t.get("baseline", "").startswith("B1") and sig(t)]
    key = lambda t: (t.get("stat"), t.get("model"), t.get("metric"), t.get("band"),
                     t.get("cluster"))
    f1 = {key(t): t for t in hist_pass if t.get("fold") == "F1"}
    f2 = {key(t): t for t in hist_pass if t.get("fold") == "F2"}
    matched_keys = sorted(set(f1) & set(f2))
    matched_market = [k for k in matched_keys if k[1].startswith(("NB2", "ResidLogit", "HGB"))]

    pbp_pass = [t for t in TESTS if t.get("family") == "pbp_aux_f3cre"
                and t.get("fold") == "PBP25H2" and sig(t)]
    pbp_examples = [list(key(t)) for t in pbp_pass[:20]]

    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items()
                    if sig(d.get("gid", {})) and sig(d.get("date", {}))]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []; roi_pass_gid_only = []; roi_pass_taker_15d = []
    for base, d in roi_groups.items():
        g = d.get("gid"); dt = d.get("date")

        def ok(t):
            if t is None:
                return False
            v = t.get("roi"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n") or 0) >= MIN_CELL_N)
        if ok(g) and ok(dt):
            roi_pass_both.append(base)
            if g.get("n_dates", 0) >= 15:
                roi_pass_taker_15d.append(base)
        if ok(g):
            roi_pass_gid_only.append(base)

    mk_groups = {}
    for t in TESTS:
        if t.get("kind") == "maker" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            mk_groups.setdefault(base, {})[t.get("cluster")] = t
    maker_pass_both = []
    for base, d in mk_groups.items():
        g = d.get("gid"); dt = d.get("date")

        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill"); ci = t.get("ci") or [None, None]; q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(g) and okm(dt):
            maker_pass_both.append(base)

    hist_matched = bool(matched_keys)
    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1), hist_pass_F2=bool(f2),
        hist_pass_matched=hist_matched,
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=len(hist_pass),
        matched_hist_specs=[list(k) for k in matched_keys[:60]],
        pbp_aux_pass=bool(pbp_pass), n_pbp_aux_pass_tests=len(pbp_pass),
        pbp_aux_examples=pbp_examples[:15],
        adverse_sel_reduction_pass=bool(as_pass_both), n_as_pass=len(as_pass_both),
        as_pass_examples=as_pass_both[:12],
        f3_roi_pass_both=bool(roi_pass_both),
        n_f3_roi_pass_both=len(roi_pass_both),
        n_f3_roi_pass_gid_only=len(roi_pass_gid_only),
        n_f3_roi_pass_taker_15d=len(roi_pass_taker_15d),
        f3_roi_pass_taker_15d=bool(roi_pass_taker_15d),
        roi_pass_examples=roi_pass_both[:12] + roi_pass_gid_only[:12],
        f3_roi_pass_maker=bool(maker_pass_both),
        n_f3_roi_pass_maker=len(maker_pass_both),
        maker_pass_examples=maker_pass_both[:12],
        shadow_n_dates=len(shadow_dates),
        maker_min_fill=20,
        f3_full_coverage_gate=f3_gate,
        note=("EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_market_close "
              "(clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker ROI on "
              "15+ ET-date Dec-2026 F3 or fill-conditional maker ROI with shadow cache >=15 "
              "ET dates (both gid and ET-date cluster CIs >0, BH q<=0.05; maker n_fill>=20). "
              "DEPLOYABLE_FIX = matched F1&F2 OOS improvement vs B1_market_close OR "
              "fill-conditional |Delta_AS| reduction (F3, both clusters, BH q<=0.05). "
              "Beating B1_cont alone never qualifies."))


def _scrub_tmp_paths(o):
    if isinstance(o, dict):
        out = {}
        for k, v in o.items():
            if k in ("preds_path", "preds", "claimed", "out_path", "out"):
                out[k] = "deleted_temp_file"
            else:
                out[k] = _scrub_tmp_paths(v)
        return out
    if isinstance(o, list):
        return [_scrub_tmp_paths(v) for v in o]
    if isinstance(o, str) and ("tmp_preds" in o or "tmp_claimed" in o or "tmp_eval" in o):
        return "deleted_temp_file"
    return o


def run_frozen_eval(f3_all):
    log("=== frozen_evaluator + blind_recompute on primary F3 OOS diagnostics ===")
    fsum = dict(preds_rows=0, variants={}, metadata={
        "train_seasons_F1": ["2023-24"], "test_seasons_F1": ["2024-25"],
        "train_seasons_F2": ["2023-24", "2024-25"], "test_seasons_F2": ["2025-26"],
        "f3": ("Dec-2026 real Kalshi NBA PTS/REB 35-70c YES asks; ET slate dates; "
               "Nov 28-29 excluded; DNP excluded"),
        "fee_type": "taker", "fee_series": "standard",
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-524 physicality x whistle model P(YES)"})
    variants = {}
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z):
            b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
            if len(b) >= 50 and "p_ResidLogit_full" in b.columns:
                variants[f"F3_{stat}_35_70_ResidLogit_full_YES"] = b
            if len(b) >= 50 and "p_HGB_full" in b.columns:
                variants[f"F3_{stat}_35_70_HGB_full_YES"] = b
    frames = []
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z) and "p_ResidLogit_full" in z.columns:
            frames.append(z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy())
    if frames:
        pcat = pd.concat(frames, ignore_index=True)
        if len(pcat) >= 50:
            variants["F3_PTSREB_35_70_ResidLogit_full_YES"] = pcat
    blind_summary = None
    for var, z in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pcol = "p_HGB_full" if "HGB" in var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": z["sd"].astype(str).to_numpy(),
                "outcome": z["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(z["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(z[pcol], errors="coerce").to_numpy(float),
                "gid": z["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            fsum["preds_rows"] += int(len(pdf))
            tag = re.sub(r"[^A-Za-z0-9_]", "_", var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            outj = WORK / f"tmp_eval_{tag}.json"
            pdf.to_csv(tmp_csv, index=False)
            cmd = ["python3", str(FROZEN), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", var,
                   "--family", "fbq524_nba_physicality_whistle_fta_pts_reb",
                   "--status", "discard", "--liquidity", "taker",
                   "--fee-series", "standard", "--no-log", "--out", str(outj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if outj.exists():
                try:
                    fsum["variants"][var] = _scrub_tmp_paths(json.load(open(outj)))
                except Exception:
                    fsum["variants"][var] = {"error": "json_read_failed"}
            else:
                fsum["variants"][var] = {"error": (r.stderr or r.stdout)[-600:]}
            try:
                outj.unlink(); tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None; best_n = -1
        for var, z in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z); best_var = var
        if best_var is not None and best_n >= 50:
            sub = variants[best_var].reset_index(drop=True)
            pcol = "p_HGB_full" if "HGB" in best_var else "p_ResidLogit_full"
            pdf = pd.DataFrame({
                "date": sub["sd"].astype(str).to_numpy(),
                "outcome": sub["y_yes"].to_numpy(float),
                "p_market": pd.to_numeric(sub["ya"], errors="coerce").to_numpy(float),
                "p_model": pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float),
                "gid": sub["gid"].astype(str).to_numpy(),
                "split": "f3", "fee_type": "taker", "fee_series": "standard"})
            tag = re.sub(r"[^A-Za-z0-9_]", "_", best_var)
            tmp_csv = WORK / f"tmp_preds_{tag}.csv"
            pdf.to_csv(tmp_csv, index=False)
            claimed = dict(
                n=int(len(pdf)),
                brier=float((pdf["p_model"] - pdf["outcome"]).pow(2).mean()),
                log_loss=float(-(pdf["outcome"] * np.log(np.clip(pdf["p_model"], 1e-6, 1 - 1e-6))
                                 + (1 - pdf["outcome"]) * np.log(np.clip(1 - pdf["p_model"], 1e-6, 1 - 1e-6))).mean()),
                roi_post_fee=None)
            fv = fsum["variants"].get(best_var, {})
            mm = fv.get("metrics", fv) if isinstance(fv, dict) else {}
            try:
                if mm.get("brier") is not None:
                    claimed["brier"] = float(mm["brier"])
                if mm.get("log_loss") is not None:
                    claimed["log_loss"] = float(mm["log_loss"])
                if mm.get("roi_post_fee") is not None:
                    claimed["roi_post_fee"] = float(mm["roi_post_fee"])
            except Exception:
                pass
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                blind_summary = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                    "code": br.returncode}
            except Exception:
                blind_summary = {"stdout": br.stdout[-1200:], "stderr": br.stderr[-600:],
                                 "code": br.returncode}
            for pth in (cpath, tmp_csv):
                try:
                    pth.unlink()
                except Exception:
                    pass
            blind_summary = _scrub_tmp_paths(blind_summary)
            blind_summary["variant"] = best_var
    except Exception as e:
        blind_summary = {"error": str(e)}
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------
def build_master_append(result):
    g = result["gates"]; m = result["multiplicity"]; cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-524 NBA Physicality x Ref-Whistle FTA Index (PTS/REB 35-65c YES): "
        f"verdict={result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
        f"F3 full coverage gate={g['f3_full_coverage_gate']}; tests={m['n_tests']}, "
        f"BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig odds_hist consensus >=2 books):** "
        f"matched pass={g['hist_pass_matched']} (F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}); "
        f"hist pass tests={g['n_hist_pass_tests']}; PBP aux chronological pass={g['pbp_aux_pass']} "
        f"({g['n_pbp_aux_pass_tests']} tests).",
        f"3. **F3 Dec-2026 real Kalshi asks (ET slate dates, spread<=0.05, exact ceil taker fee, "
        f"DNP out):** full coverage legs={cov['quote_time_log']['unique_legs']:,}, "
        f"ET dates={cov['quote_time_log']['et_dates']}; settled NBA PTS/REB legs="
        f"{roi['total_target_legs']:,}; taker arms={roi['n_taker_arms']}; ROI both-cluster "
        f"pass={g['f3_roi_pass_both']} (15d={g['n_f3_roi_pass_taker_15d']}, "
        f"gid-only={g['n_f3_roi_pass_gid_only']}); maker pass={g['f3_roi_pass_maker']} "
        f"({g['n_f3_roi_pass_maker']}).",
        f"4. **Maker/AS:** maker fill-conditional sim via maker_fill_simulator.py on "
        f"fbq404_work/shadow_sim.parquet (matched arms={roi['maker_matched_arms']}, "
        f"shadow dates={roi['shadow_n_dates']}); |Delta_AS| reduction pass="
        f"{g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).",
        f"5. **Artifacts/guardrails:** Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, "
        f"this append; zero translated_main_fair/synthetic rows; read-only odds_hist ?mode=ro; "
        f"ET slate_date joins; full 15+ date/23k+ leg F3; temp preds deleted; no live/API/"
        f"bets/git push. Next: {result['next_hypothesis'][:220]}",
    ]


def save_outputs(result):
    for pth in (OUT_JSON, OUT_MD):
        if pth.exists():
            r = subprocess.run(["git", "ls-files", "--error-unmatch", str(pth)],
                               cwd=str(ROOT), capture_output=True, text=True)
            if r.returncode == 0:
                raise RuntimeError(f"NO-OVERWRITE GUARD: {pth} is git-tracked; aborting")
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(sanitize(result), fh, indent=2, allow_nan=False)
    log(f"wrote {OUT_JSON.name}")
    r = result; g = r["gates"]; m = r["multiplicity"]; cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-524: NBA Physicality x Referee Whistle-Crew Foul-Draw Index "
             "— FTA-Driven PTS YES & Opposing Big Foul-Trouble REB YES")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | "
             f"DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} | F3 coverage gate={g['f3_full_coverage_gate']}")
    L.append(f"- **Gates detail:** hist matched={g['hist_pass_matched']} "
             f"(F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; market baseline specs="
             f"{len(g['matched_hist_specs'])}); PBP aux pass={g['pbp_aux_pass']} "
             f"({g['n_pbp_aux_pass_tests']}); F3 taker both-cluster pass={g['f3_roi_pass_both']} "
             f"(15d={g['n_f3_roi_pass_taker_15d']}, gid-only={g['n_f3_roi_pass_gid_only']}); "
             f"maker pass={g['f3_roi_pass_maker']} ({g['n_f3_roi_pass_maker']}); "
             f"|Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append(f"- **Multiplicity:** tests={m['n_tests']} (with p={m['n_with_p']}); "
             f"BH<=0.05={m['n_bh_0_05']}; Holm<=0.05={m['n_holm_0_05']}; "
             f"family-BH<=0.05={m['n_family_bh_0_05']}; B={r['B']} gid/ET-date clustered bootstrap.")
    L.append("")
    L.append("## 1. Coverage & Guardrails")
    q = cov.get("quote_time_log", {}); rr = cov.get("results_jsonl", {})
    L.append(f"- Full F3 coverage gate={cov.get('full_f3_coverage_gate')} | quote_time_log files="
             f"{q.get('n_files')}, rows={q.get('rows')}, unique legs={q.get('unique_legs')}, "
             f"ET dates={q.get('et_dates')} ({q.get('date_min')}..{q.get('date_max')}); "
             f"results.jsonl rows={rr.get('n_rows')}, settled dates={rr.get('unique_settled_dates')}.")
    L.append(f"- F3 series coverage: {json.dumps(sanitize(r.get('f3_series_coverage', {})))[:600]}")
    L.append(f"- Real-vig audit (odds_hist): {json.dumps(sanitize(r.get('realvig_audit', {})))[:500]}")
    L.append(f"- consensus_main audit: {json.dumps(sanitize(r.get('consensus_main_audit', {})))[:500]}")
    L.append(f"- Crew data audit: {json.dumps(sanitize(r.get('crew_audit', {})))[:500]}")
    L.append(f"- Historical panel: {json.dumps(sanitize(r.get('hist_panel_summaries', [])))[:600]}")
    L.append("")
    L.append("## 2. Hypothesis & Composite Feature Groups")
    L.append("- **Composite causal index:** player drive/paint-contact FTA rate (prior 5/10/20 FTA/36, "
             "FTA/FGA, FT rate, FT points share), opponent team foul-rate (prior-10 PF committed / FTA "
             "allowed per 100 poss), and shrunk referee-crew whistle tendency (per-official prior-date "
             "deviation in fouls/100 poss and FTA/100 poss, shrink K=8).")
    L.append("- **Creative t2735u additions:** slasher flag, whistle x FTA, crew x team draw, "
             "opponent-center prior PF x crew (foul-trouble), big rebounding x foul-trouble index, "
             "PBP foul/paint/free-throw rates (2025-26 + 2026-27 Oct-Nov).")
    L.append("- **Feature groups:** hist (baseline prior rolling) -> phys (+physicality/team/opponent) "
             "-> whistle (+crew tendencies) -> full (+creative interactions).")
    L.append("")
    L.append("## 3. Historical OOS F1/F2 vs B1_market_close")
    rows = []
    for s in r.get("hist_summaries", []):
        rows.append([s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_band35_65"],
                     fmt(s.get("market_brier")), fmt(s.get("brier_B1_cont")),
                     fmt(s.get("brier_ResidLogit_full")), fmt(s.get("brier_HGB_full")),
                     fmt(s.get("brier_ResidLogit_whistle")), fmt(s.get("brier_HGB_whistle"))])
    L.append(md_table(["stat", "fold", "n_train", "n_test", "n_35-65", "mkt_Brier",
                       "B1_cont", "ResidFull", "HGBFull", "ResidWhistle", "HGBWhistle"], rows))
    sig_hist = sorted([t for t in r["tests"] if t.get("part") == "hist"
                       and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                       and t.get("q_bh") is not None and t["q_bh"] <= 0.05],
                      key=lambda t: (t.get("delta") if t.get("delta") is not None else 9))[:12]
    if sig_hist:
        L.append("")
        L.append("BH-significant F1/F2 score cells (negative delta = better than B1_market_close):")
        L.append(md_table(["stat", "fold", "model", "metric", "band", "cluster", "n", "delta", "CI", "q_BH"],
                          [[t["stat"], t["fold"], t["model"], t["metric"], t["band"], t["cluster"],
                            t["n"], fmt(t["delta"], 5), f"[{fmt((t.get('ci') or [None, None])[0], 5)}, "
                            f"{fmt((t.get('ci') or [None, None])[1], 5)}]", fmt(t.get("q_bh"))]
                           for t in sig_hist]))
    else:
        L.append("- No F1/F2 score cell passed BH q<=0.05.")
    L.append("")
    L.append("## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)")
    if r.get("pbp_summaries"):
        L.append(md_table(["stat", "split_date", "n_train", "n_test", "brier_mkt", "brier_pbp"],
                          [[s["stat"], s["split_date"], s["n_train"], s["n_test"],
                            fmt(s.get("brier_market")), fmt(s.get("brier_pbp"))]
                           for s in r["pbp_summaries"]]))
    else:
        L.append("- Not estimable (insufficient PBP rows).")
    L.append("")
    L.append("## 5. F3 Dec-2026 Real Kalshi (PTS/REB 35-65c YES)")
    rows = []
    for s in r.get("f3_summaries", []):
        rows.append([s["stat"], s["n_legs"], s["n_dates"], s["n_band35_65"],
                     fmt(s.get("brier_mid_band35_65")), fmt(s.get("brier_ResidLogit_full_band35_65")),
                     fmt(s.get("brier_HGB_full_band35_65")),
                     fmt(s.get("brier_ResidLogit_whistle_band35_65")),
                     fmt(s.get("brier_HGB_whistle_band35_65"))])
    L.append(md_table(["stat", "legs", "dates", "n_35-65", "mid_Brier", "ResidFull", "HGBFull",
                       "ResidWhistle", "HGBWhistle"], rows))
    roi_arms = sorted([a for a in r["roi_summary"].get("arms", [])
                       if a.get("n", 0) >= MIN_CELL_N],
                      key=lambda a: -(a.get("roi_gid") if a.get("roi_gid") is not None else -9))[:20]
    if roi_arms:
        L.append("")
        L.append("Taker arms (top 20 by gid-clustered ROI; exact ceil fee):")
        L.append(md_table(["arm", "stat", "n", "dates", "avg_px", "hit", "ROI", "CI_gid", "CI_date", "q_BH"],
                          [[a["label"], a.get("stat"), a["n"], a.get("n_dates"), fmt(a.get("avg_price"), 3),
                            fmt(a.get("hit_rate"), 3), fpct(a.get("roi_gid"), 2),
                            f"[{fpct(a.get('ci_gid_lo'), 2)}, {fpct(a.get('ci_gid_hi'), 2)}]",
                            f"[{fpct(a.get('ci_date_lo'), 2)}, {fpct(a.get('ci_date_hi'), 2)}]",
                            fmt(a.get("q_bh"))] for a in roi_arms]))
    L.append("")
    L.append("## 6. Maker Fill-Conditional Simulation & Adverse Selection")
    mk = r.get("maker", {})
    L.append(f"- Shadow cache rows={mk.get('shadow_cache_rows')}; ET dates={mk.get('shadow_dates')} "
             f"(strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched).")
    mk_arms = sorted([a for a in mk.get("arms", []) if a.get("n_matched", 0) >= MIN_CELL_N],
                     key=lambda a: -(a.get("roi_fill_bid") if a.get("roi_fill_bid") is not None else -9))[:15]
    if mk_arms:
        L.append(md_table(["arm", "n_matched", "dates", "n_fill_bid", "fill_rate", "y_fill",
                           "AS_bid", "ROI_fill"],
                          [[a["label"], a["n_matched"], a["n_dates"], a.get("fill_bid"),
                            fmt(a.get("fill_rate_bid"), 3), fmt(a.get("y_fill_bid"), 3),
                            fmt(a.get("as_bid"), 4), fpct(a.get("roi_fill_bid"), 2)]
                           for a in mk_arms]))
    else:
        L.append("- No maker arm reached minimum matched rows.")
    L.append(f"- |Delta_AS| reduction pass={g['adverse_sel_reduction_pass']} (n={g['n_as_pass']}).")
    L.append("")
    L.append("## 7. Frozen Evaluator / Blind Recompute")
    L.append(f"- Primary F3 diagnostic variants: {list(r['frozen_evaluator'].get('variants', {}).keys())}")
    L.append(f"- Pred rows evaluated={r['frozen_evaluator'].get('preds_rows')}; "
             f"blind_recompute={json.dumps(sanitize(r['blind_recompute']))[:600]}")
    L.append("")
    L.append("## 8. Why It Missed / Next Hypothesis")
    L.append(f"- {r['why_it_missed']}")
    L.append(f"- Next: {r['next_hypothesis']}")
    L.append("")
    L.append("## 9. Limitations")
    for x in r["limitations"]:
        L.append(f"- {x}")
    L.append("")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    log(f"wrote {OUT_MD.name}")
    # MASTER_FINDINGS append (5-line block; replace prior FBQ-524 block if rerun)
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-524 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-524 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("starting FBQ-524 ...")
    crew = build_crew_features()
    f3 = F.load_f3_panel()
    odds = load_odds_consensus_524()
    fs = load_fs_base_524()
    if BOX_CACHE_491.exists():
        box = pd.read_pickle(BOX_CACHE_491)
        log(f"loaded shared unified box cache rows={len(box):,}")
    else:
        F.BOX_CACHE = WORK / "box_all.pkl"
        box = F.load_box_all()
    feats = build_feats_524(box, fs, crew)
    pbp_roll = build_pbp_roll_524()
    feats = attach_pbp_524(feats, pbp_roll)
    panel = build_hist_panel(fs, odds, feats)
    hist_sums = run_hist_eval(panel)
    pbp_sums, pbp_final = run_pbp_aux(panel)
    final_fits = {}
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        final_fits[stat] = fit_all_models_524(sp, stat)
        log(f"  final fit {stat}: n={len(sp):,} alpha_full={final_fits[stat]['nb2']['full']['alpha']:.4f}")
    f3_m = build_f3_features_524(f3["legs"], feats, pbp_roll)
    f3_all = build_f3_models(f3_m, feats, final_fits, pbp_final)
    f3_sums = run_f3_scores(f3_all)
    # taker arms + ROI tests
    arms = build_taker_arms(f3_all)
    roi_arms_out = []
    for arm in arms:
        res = add_taker_tests(arm["trades"], arm["label"], arm["stat"], arm["series"])
        row = dict(label=arm["label"], stat=arm["stat"], series=arm["series"],
                   model=arm["model"], kind=arm["kind"], n=int(len(arm["trades"])),
                   n_dates=int(arm["trades"]["sd"].nunique()) if len(arm["trades"]) else 0,
                   n_games=int(arm["trades"]["gid"].nunique()) if len(arm["trades"]) else 0)
        if res:
            g = [t for t in res if t["cluster"] == "gid"][0]
            dte = [t for t in res if t["cluster"] == "date"][0]
            row.update(avg_price=g.get("avg_price"), hit_rate=g.get("hit_rate"),
                       roi_gid=g.get("roi"), ci_gid_lo=(g.get("ci") or [None, None])[0],
                       ci_gid_hi=(g.get("ci") or [None, None])[1],
                       roi_date=dte.get("roi"),
                       ci_date_lo=(dte.get("ci") or [None, None])[0],
                       ci_date_hi=(dte.get("ci") or [None, None])[1],
                       q_bh=g.get("q_bh"), p_gid=g.get("p_value"))
        roi_arms_out.append(row)
    maker = run_maker_sim(arms)
    mult = apply_multiplicity()
    # fill q_bh into roi rows after multiplicity
    tests_by_arm = {}
    for t in TESTS:
        if t.get("kind") == "roi":
            tests_by_arm.setdefault((t["arm"], t["cluster"]), t)
    for row in roi_arms_out:
        t = tests_by_arm.get((row["label"], "gid"))
        if t is not None:
            row["q_bh"] = t.get("q_bh")
    gates = compute_gates(f3["cov_full"], maker)
    verdict = "EDGE" if gates["EDGE"] else ("DEPLOYABLE FIX" if gates["DEPLOYABLE_FIX"] else "NO EDGE")
    total_target_legs = int(sum(len(v) for v in f3_all.values() if v is not None))
    roi_summary = dict(
        total_target_legs=total_target_legs,
        n_taker_arms=int(len(arms)),
        n_roi_arms_tested=int(sum(1 for a in roi_arms_out if a.get("n", 0) >= MIN_CELL_N)),
        maker_matched_arms=int(maker.get("n_maker_arms_matched", 0)),
        shadow_n_dates=int(len(maker.get("shadow_dates", []))),
        arms=roi_arms_out)
    frozen, blind = run_frozen_eval(f3_all)
    # why / next / limitations
    if gates["EDGE"]:
        why = "EDGE gate passed."
    elif gates["DEPLOYABLE_FIX"]:
        why = ("Historical F1/F2 matched OOS improvement vs B1_market_close passed; "
               "F3 real-ask net-of-fee taker/maker ROI did not clear both-cluster BH q<=0.05 with 15+ dates.")
    else:
        why = ("No matched F1/F2 OOS Brier/logloss improvement vs B1_market_close (clustered CI, "
               "BH q<=0.05), no F3 real-ask taker ROI both-cluster pass, and no fill-conditional "
               "|Delta_AS| reduction pass.")
    next_h = ("Stress-test the physicality x whistle index on player-level PBP shooting-foul-drawn "
              "counts (2026-27 play-by-play after Nov 30) and add referee-crew-specific FTA-line "
              "interactions only with multi-season crew history; test opposing-center foul-trouble "
              "as a same-game substitution/minutes outcome rather than a pre-tip index.")
    limitations = [
        "Historical panel uses odds_hist multi-book (>=2 books) devigged closing consensus; "
        "translated_main_fair and synthetic fair==ask rows are banned and unused.",
        "Crew whistle tendency is estimated from prior games only with shrink K=8; F3 crew is "
        "available for 16 of 18 ET dates via ESPN summary/context files, missing crew set to 0 "
        "(league mean).",
        "F3 settled PTS/REB legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.",
        "Shadow maker cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker "
        "arms are diagnostic and cannot satisfy the 15+ date maker EDGE condition.",
        "PBP foul/paint/free-throw features cover 2025-26 and 2026-27 Oct-Nov only; F1/F2 main "
        "models use box-derived physicality + crew features available across seasons.",
        "Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity "
        "correction applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec=("FBQ-524 NBA custom stat: physicality x referee whistle-crew foul-draw index "
              "-> FTA-driven PTS YES and opposing big foul-trouble REB YES"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        realvig_audit=odds["audit"], consensus_main_audit=audit_consensus_main(),
        crew_audit=crew["audit"],
        hist_panel_summaries=[dict(rows=int(len(panel)), by_season_stat={
            str(k): int(v) for k, v in panel.groupby(["season_label", "stat"]).size().items()},
            band35_65=int(panel["band35_65"].sum()),
            crew_cov=float(panel["crew_has"].mean()) if "crew_has" in panel.columns else None,
            fta36_cov=float(panel["fta36_10"].notna().mean()) if "fta36_10" in panel.columns else None)],
        hist_summaries=hist_sums, pbp_summaries=pbp_sums, f3_summaries=f3_sums,
        t2735u_features=dict(feature_groups=FEAT_SETS, pbp_aux=PBP_FEATS),
        roi_summary=roi_summary, maker=maker, tests=TESTS,
        frozen_evaluator=frozen, blind_recompute=blind,
        why_it_missed=why, next_hypothesis=next_h, limitations=limitations,
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1))
    save_outputs(result)
    log(f"DONE verdict={verdict} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time() - T0:.1f}s")
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
            log("removed fbq524_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
