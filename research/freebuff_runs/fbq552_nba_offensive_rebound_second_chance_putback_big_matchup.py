#!/usr/bin/env python3
"""FBQ-552: NBA Offensive-Rebound Putback & Box-Out Vulnerability Index
(Team DREB% Weakness x Opponent OREB Big) -> REB & PTS YES (35-70c).

Research only. Read-only derived parquet/JSON/pkl inputs; odds_hist.db is
opened only with URI 'file:...?mode=ro' when needed. Maker fill simulation
uses fbq404_work/shadow_sim.parquet via maker_fill_simulator.py. No DB
writes, no live wiring, no bets/APIs/secrets, no git commit/push. All new
files stay under research/freebuff_runs/.

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. Historical F1/F2
     market baseline uses fs_parlay_legs.parquet real-vig consensus_main
     (devigged consensus, fair != ask). F3 uses real Kalshi bids/asks
     (spread <= 0.05, exact ceil taker fee, DNP excluded).
  2. ET slate_date joins: game_start_utc -> America/New_York; box UTC ->
     ET; full 15+ ET-date Dec-2026 quote_time_log + results.jsonl coverage.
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
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-552"
STEM = "fbq552_nba_offensive_rebound_second_chance_putback_big_matchup"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
WORK = HERE / "fbq552_work"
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
BOX_CACHE = HERE / "fbq491_work/box_all.pkl"
PF_PKL = ROOT / "data/nba_factors/player_features.pkl"
PBP_DIR = ROOT / "data/nba_factors/summary_slim"
PBP_V2_DIR = ROOT / "data/raw/nba_v2/summary"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"

SEED = 5522026
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
PROP_SERIES = ["KXNBAPTS", "KXNBAREB"]
SERIES_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb"}
STATS = ["pts", "reb"]
BANDS = [("band35_65", (0.35, 0.65)), ("band35_70", (0.35, 0.70))]

sys.path.insert(0, str(HERE))
import fbq491_nba_hidden_lock_blitz_trap_short_roll_assists as F  # noqa: E402

F.WORK = WORK
F.F3_CACHE = WORK / "f3_panel.pkl"
F.BOX_CACHE = BOX_CACHE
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
PBP_AUDIT = {}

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
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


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
        z = ((s.to_numpy(float) - m.to_numpy(float)) / sd.to_numpy(float)).astype(float)
        out[c] = np.where(np.isfinite(z), z, 0.0)
    return out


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
# PBP putback / offensive-rebound extraction (2025-26 + 2026-27 Oct-Dec)
# ---------------------------------------------------------------------------
PB_COLS = ["pbp_oreb", "pbp_pb_att", "pbp_pb_made", "pbp_pb_pts"]
PB_TEAM_COLS = ["t_pb_att", "t_pb_made", "t_pb_pts", "t_pbp_oreb"]
PB_TYPES = ("putback", "tip shot", "tip dunk")


def _is_pb(tt):
    tt = (tt or "").lower()
    return any(x in tt for x in PB_TYPES)


def _parse_pbp_raw():
    cache = WORK / "pbp_reb_raw.pkl"
    if cache.exists():
        try:
            with open(cache, "rb") as fh:
                return pd.read_pickle(fh)
        except Exception:
            pass
    log("parsing PBP putback/OREB events (summary_slim 2025-26 + nba_v2 2026-27) ...")
    prow = []
    trow = []
    gids = set()
    for f in sorted(glob.glob(str(PBP_DIR / "*.json"))):
        stem = Path(f).stem
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        date_et = utc_to_et_date(o.get("date"))
        if not date_et:
            continue
        gid = str(o.get("id") or stem)
        gids.add(gid)
        comps = {str(c.get("id")): str(c.get("abbr")) for c in (o.get("competitors") or [])}
        abbrs = [v for v in comps.values() if v]
        if len(abbrs) < 2:
            continue
        pagg = {}
        tagg = {ab: dict(gid=gid, date_et=date_et, team=ab,
                         opp=[x for x in abbrs if x != ab][0],
                         t_pb_att=0, t_pb_made=0, t_pb_pts=0, t_pbp_oreb=0) for ab in abbrs}
        for p in (o.get("plays") or []):
            tm = comps.get(str(p.get("tm")))
            if tm not in tagg:
                continue
            t = (p.get("t") or "").lower()
            x = (p.get("x") or "").lower()
            ath = p.get("ath") or []
            pid = str(ath[0]) if ath else None
            if "offensive rebound" in t:
                tagg[tm]["t_pbp_oreb"] += 1
                if pid:
                    rec = pagg.setdefault((gid, pid), dict(gid=gid, date_et=date_et, team=tm,
                                                           pid=pid, pbp_oreb=0, pbp_pb_att=0,
                                                           pbp_pb_made=0, pbp_pb_pts=0))
                    rec["pbp_oreb"] += 1
            if _is_pb(t):
                made = 1 if "makes" in x else 0
                pts = (3 if ("three" in x and made) else 2) if made else 0
                tagg[tm]["t_pb_att"] += 1
                tagg[tm]["t_pb_made"] += made
                tagg[tm]["t_pb_pts"] += pts
                if pid:
                    rec = pagg.setdefault((gid, pid), dict(gid=gid, date_et=date_et, team=tm,
                                                           pid=pid, pbp_oreb=0, pbp_pb_att=0,
                                                           pbp_pb_made=0, pbp_pb_pts=0))
                    rec["pbp_pb_att"] += 1
                    rec["pbp_pb_made"] += made
                    rec["pbp_pb_pts"] += pts
        prow.extend(pagg.values())
        trow.extend(tagg.values())
    for f in sorted(glob.glob(str(PBP_V2_DIR / "*.json"))):
        stem = Path(f).stem
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        gid = str(o.get("id") or stem)
        comps_raw = ((o.get("header") or {}).get("competitions") or [{}])[0].get("competitors") or []
        comps = {}
        abbrs = []
        for c in comps_raw:
            t = c.get("team") or {}
            tid = str(t.get("id") or c.get("id") or "")
            ab = t.get("abbreviation")
            if tid and ab:
                comps[tid] = ab
                abbrs.append(ab)
        if len(abbrs) < 2:
            continue
        date_et = utc_to_et_date((((o.get("header") or {}).get("competitions") or [{}])[0]).get("date"))
        if not date_et:
            continue
        gids.add(gid)
        pagg = {}
        tagg = {ab: dict(gid=gid, date_et=date_et, team=ab,
                         opp=[x for x in abbrs if x != ab][0],
                         t_pb_att=0, t_pb_made=0, t_pb_pts=0, t_pbp_oreb=0) for ab in set(abbrs)}
        for p in (o.get("plays") or []):
            tm = comps.get(str((p.get("team") or {}).get("id")))
            if tm not in tagg:
                continue
            tt = ((p.get("type") or {}).get("text") or "")
            parts = p.get("participants") or []
            pid = None
            if parts:
                pid = str((parts[0].get("athlete") or {}).get("id") or "") or None
            ttl = tt.lower()
            if "offensive rebound" in ttl:
                tagg[tm]["t_pbp_oreb"] += 1
                if pid:
                    rec = pagg.setdefault((gid, pid), dict(gid=gid, date_et=date_et, team=tm,
                                                           pid=pid, pbp_oreb=0, pbp_pb_att=0,
                                                           pbp_pb_made=0, pbp_pb_pts=0))
                    rec["pbp_oreb"] += 1
            if _is_pb(ttl):
                made = 1 if p.get("scoringPlay") else 0
                pts = float(p.get("scoreValue") or 0.0) if made else 0.0
                tagg[tm]["t_pb_att"] += 1
                tagg[tm]["t_pb_made"] += made
                tagg[tm]["t_pb_pts"] += pts
                if pid:
                    rec = pagg.setdefault((gid, pid), dict(gid=gid, date_et=date_et, team=tm,
                                                           pid=pid, pbp_oreb=0, pbp_pb_att=0,
                                                           pbp_pb_made=0, pbp_pb_pts=0))
                    rec["pbp_pb_att"] += 1
                    rec["pbp_pb_made"] += made
                    rec["pbp_pb_pts"] += pts
        prow.extend(pagg.values())
        trow.extend(tagg.values())
    pdf = pd.DataFrame(prow)
    tdf = pd.DataFrame(trow)
    if len(pdf):
        pdf = pdf.groupby(["gid", "date_et", "team", "pid"], as_index=False)[PB_COLS].sum()
    if len(tdf):
        tdf = tdf.groupby(["gid", "date_et", "team", "opp"], as_index=False)[PB_TEAM_COLS].sum()
    out = dict(player=pdf, team=tdf, gids=gids)
    with open(cache, "wb") as fh:
        pd.to_pickle(out, fh)
    log(f"PBP parsed gids={len(gids):,} player_games={len(pdf):,} team_games={len(tdf):,} "
        f"putback_pts={float(tdf['t_pb_pts'].sum()) if len(tdf) else 0:.0f} "
        f"pbp_oreb={float(tdf['t_pbp_oreb'].sum()) if len(tdf) else 0:.0f}")
    return out


def _asof_attach(df, state, left_by, right_by, cols, prefix):
    d = df[["_rid", "date_key", left_by]].copy()
    s = state[["date_key", right_by] + list(cols)].rename(
        columns={right_by: left_by, **{c: prefix + c for c in cols}})
    d = d.sort_values("date_key", kind="mergesort")
    s = s.sort_values("date_key", kind="mergesort")
    m = pd.merge_asof(d, s, on="date_key", left_by=left_by, right_by=left_by,
                      direction="backward", allow_exact_matches=False)
    return m[["_rid"] + [prefix + c for c in cols]]


def build_pbp_states_and_attach(f, box):
    """Build strictly-prior PBP putback/OREB rolling states and attach to feature frame."""
    raw = _parse_pbp_raw()
    player = raw["player"].copy()
    team = raw["team"].copy()
    gids = set(str(g) for g in raw["gids"])
    PBP_AUDIT.clear()
    PBP_AUDIT.update(dict(
        gids=int(len(gids)), player_games=int(len(player)), team_games=int(len(team)),
        putback_pts=float(pd.to_numeric(team.get("t_pb_pts"), errors="coerce").sum()) if len(team) else 0.0,
        putback_att=float(pd.to_numeric(team.get("t_pb_att"), errors="coerce").sum()) if len(team) else 0.0,
        pbp_oreb=float(pd.to_numeric(team.get("t_pbp_oreb"), errors="coerce").sum()) if len(team) else 0.0))
    b = box.copy()
    for c in ["min", "pts", "fga", "fta", "oreb", "tov"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b25 = b[b["season_label"].isin(["2025-26", "2026-27"]) & (b["played"] == 1) & b["gid"].isin(gids)].copy()
    # --- Player state ---
    if len(player):
        player["gid"] = player["gid"].astype(str)
        player["pid"] = player["pid"].astype(str)
    pbase = b25[["gid", "date_et", "pid", "team", "min"]].copy()
    p = pbase.merge(player[["gid", "pid"] + PB_COLS] if len(player) else
                    pd.DataFrame(columns=["gid", "pid"] + PB_COLS),
                    on=["gid", "pid"], how="left")
    for c in PB_COLS:
        p[c] = pd.to_numeric(p.get(c), errors="coerce").fillna(0.0)
    p["min_c"] = p["min"].clip(lower=1.0)
    p["pbp_pb_pts36"] = 36.0 * p["pbp_pb_pts"] / p["min_c"]
    p["pbp_pb_att36"] = 36.0 * p["pbp_pb_att"] / p["min_c"]
    p["pbp_oreb36"] = 36.0 * p["pbp_oreb"] / p["min_c"]
    p = p.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    gp = p.groupby("pid", sort=False)
    pstate_cols = []
    stat_map = [("pbp_pb_pts36", "pbp_pb_pts36_10"), ("pbp_pb_att36", "pbp_pb_att36_10"),
                ("pbp_pb_made", "pbp_pb_made_10"), ("pbp_pb_pts", "pbp_pb_pts_10"),
                ("pbp_oreb36", "pbp_oreb36_10"), ("pbp_oreb", "pbp_oreb_10")]
    for c, nm in stat_map:
        p[nm] = gp[c].transform(lambda x: x.rolling(10, min_periods=2).mean())
        pstate_cols.append(nm)
    p["date_key"] = pd.to_datetime(p["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    pstate = p[["pid", "date_key"] + pstate_cols].dropna(subset=["date_key"]).copy()
    pstate["date_key"] = pstate["date_key"].astype(int)
    # --- Team state ---
    if len(team):
        team["gid"] = team["gid"].astype(str)
    tbase = b25.groupby(["gid", "date_et", "team", "opp"], as_index=False).agg(
        t_pts=("pts", "sum"), t_fga=("fga", "sum"), t_fta=("fta", "sum"),
        t_oreb=("oreb", "sum"), t_tov=("tov", "sum"))
    tbase["t_poss"] = (tbase["t_fga"] + 0.44 * tbase["t_fta"] - tbase["t_oreb"] + tbase["t_tov"]).clip(lower=1.0)
    t = tbase.merge(team[["gid", "team"] + PB_TEAM_COLS] if len(team) else
                    pd.DataFrame(columns=["gid", "team"] + PB_TEAM_COLS),
                    on=["gid", "team"], how="left")
    for c in PB_TEAM_COLS:
        t[c] = pd.to_numeric(t.get(c), errors="coerce").fillna(0.0)
    opp_side = t[["gid", "team", "t_pb_pts", "t_pb_att", "t_pbp_oreb", "t_pts", "t_poss"]].rename(
        columns={"team": "opp", "t_pb_pts": "opp_pb_pts_allowed", "t_pb_att": "opp_pb_att_allowed",
                 "t_pbp_oreb": "opp_pbp_oreb_allowed", "t_pts": "opp_pts", "t_poss": "opp_poss"})
    t = t.merge(opp_side, on=["gid", "opp"], how="left")
    t["pb_share"] = t["t_pb_pts"] / t["t_pts"].clip(lower=1.0)
    t["opp_pb_share_allowed"] = t["opp_pb_pts_allowed"] / t["opp_pts"].clip(lower=1.0)
    t = t.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gt = t.groupby("team", sort=False)
    t_cols_raw = ["t_pb_pts", "t_pb_att", "t_pbp_oreb", "opp_pb_pts_allowed",
                  "opp_pbp_oreb_allowed", "pb_share", "opp_pb_share_allowed"]
    tstate_cols = []
    for c in t_cols_raw:
        t[f"{c}_10"] = gt[c].transform(lambda x: x.rolling(10, min_periods=2).mean())
        tstate_cols.append(f"{c}_10")
    t["date_key"] = pd.to_datetime(t["date_et"], errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    tstate = t[["team", "date_key"] + tstate_cols].dropna(subset=["date_key"]).copy()
    tstate["date_key"] = tstate["date_key"].astype(int)
    # --- Attach as-of strictly prior dates to f (all seasons) ---
    f = f.copy()
    f["_rid"] = np.arange(len(f))
    f["pid"] = f["pid"].astype(str)
    f["date_key"] = pd.to_datetime(f["date_et"].astype(str), errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else np.nan)
    ok = f["date_key"].notna()
    f["date_key"] = f["date_key"].fillna(-1).astype(int)
    parts = []
    m1 = _asof_attach(f[ok], pstate, "pid", "pid", pstate_cols, "")
    parts.append(m1)
    m2 = _asof_attach(f[ok], tstate, "team", "team", tstate_cols, "pbp_own_")
    parts.append(m2)
    tstate_opp = tstate.rename(columns={"team": "opp"})
    m3 = _asof_attach(f[ok], tstate_opp, "opp", "opp", tstate_cols, "pbp_opp_")
    parts.append(m3)
    allp = pd.concat(parts, ignore_index=True).groupby("_rid", as_index=False).first()
    f = f.merge(allp, on="_rid", how="left")
    # readable names: own team putback/OREB; opponent putback/OREB allowed
    f = f.rename(columns={
        "pbp_own_t_pb_pts_10": "pbp_t_pb_pts_10",
        "pbp_own_t_pb_att_10": "pbp_t_pb_att_10",
        "pbp_own_t_pbp_oreb_10": "pbp_t_pbp_oreb_10",
        "pbp_own_pb_share_10": "pbp_pb_share_10",
        "pbp_opp_opp_pb_pts_allowed_10": "pbp_opp_pb_pts_allowed_10",
        "pbp_opp_opp_pbp_oreb_allowed_10": "pbp_opp_pbp_oreb_allowed_10",
        "pbp_opp_opp_pb_share_allowed_10": "pbp_opp_pb_share_allowed_10",
    })
    for c in pstate_cols + ["pbp_opp_pb_pts_allowed_10", "pbp_opp_pbp_oreb_allowed_10",
                            "pbp_opp_pb_share_allowed_10", "pbp_t_pb_pts_10",
                            "pbp_t_pb_att_10", "pbp_t_pbp_oreb_10", "pbp_pb_share_10"]:
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f.drop(columns=["_rid", "date_key"], errors="ignore")
    log(f"PBP states attached: player_cov_2526={float(f.loc[f['season_label'].isin(['2025-26','2026-27']), 'pbp_pb_pts36_10'].notna().mean()):.3f} "
        f"team_cov_2526={float(f.loc[f['season_label'].isin(['2025-26','2026-27']), 'pbp_t_pb_pts_10'].notna().mean()):.3f}")
    return f, raw


PBP_FEATS = [
    "pbp_pb_pts36_10", "pbp_pb_att36_10", "pbp_pb_made_10", "pbp_pb_pts_10",
    "pbp_oreb36_10", "pbp_oreb_10", "pbp_t_pb_pts_10", "pbp_t_pb_att_10",
    "pbp_t_pbp_oreb_10", "pbp_pb_share_10", "pbp_opp_pb_pts_allowed_10",
    "pbp_opp_pbp_oreb_allowed_10", "pbp_opp_pb_share_allowed_10",
    "pbp_pb36_x_oppweak", "pbp_oreb_x_oppweak", "big_pbp_pb_x_oppweak",
    "pbp_putback_index",
]


# ---------------------------------------------------------------------------
# Causal rebounding / box-out vulnerability feature frame
# ---------------------------------------------------------------------------
FEAT_SETS = {
    "hist": [
        "min_5", "min_10", "min_20", "pts_5", "pts_10", "pts_20", "reb_5", "reb_10", "reb_20",
        "ast_5", "ast_10", "ast_20", "reb36_5", "reb36_10", "reb36_20", "pts36_5", "pts36_10",
        "pts36_20", "tpm_10", "tov_10", "stl_10", "fga_10", "fta_10", "usage_10",
        "reb_share_10", "pts_share_10", "min_share_10", "pts_sd10", "reb_sd10", "min_sd10",
        "n_prior_games", "rest_days", "b2b", "games_last7",
        "team_pace_10", "team_tpa_rate_10", "opp_pace_10", "opp_tpa_rate_10",
        "opp_allow_fta_rate_10", "opp_def_pts_per100_10",
        "is_g", "is_f", "is_c", "is_big", "starter",
    ],
    "reb": [
        "oreb36_5", "oreb36_10", "oreb36_20", "dreb36_10", "oreb_share_5", "oreb_share_10",
        "oreb_share_20", "own_oreb_pct_10", "own_oreb100_10", "own_dreb_weak_10",
        "own_c_oreb_allowed_10", "own_c_min_share_10", "own_big_min_share_10",
        "own_team_height_10", "opp_dreb_weak_10", "opp_dreb_pct_10", "opp_oreb_allowed100_10",
        "opp_c_oreb_allowed_10", "opp_big_oreb_allowed_10", "opp_starter_oreb_allowed_10",
        "opp_c_min_share_10", "opp_team_height_10", "opp_oreb_pct_10", "player_height",
    ],
    "matchup": [
        "z_oreb36", "z_opp_weak", "z_opp_cweak", "z_opp_small", "z_height", "z_own_oreb",
        "reb_vuln_idx", "reb_c_vuln_idx", "reb_matchup_composite", "smallball_vuln_idx",
        "oreb_x_oppweak", "oreb_x_oppcweak", "big_oreb_x_oppweak", "c_oreb_x_oppcweak",
        "big_oreb_x_oppcweak", "height_x_oppweak", "big_x_oppweak", "ownoreb_x_oppweak",
        "lowcmin_x_oppweak",
    ],
    "creative": [
        "reb_putback_index", "oreb_rate_high", "opp_dreb_weak_flag", "big_oppweak_flag",
        "c_oppcweak_flag", "big_oppweak_oreb_flag",
    ],
}
FEAT_GROUPS = {
    "hist": FEAT_SETS["hist"],
    "reb": FEAT_SETS["hist"] + FEAT_SETS["reb"],
    "matchup": FEAT_SETS["hist"] + FEAT_SETS["reb"] + FEAT_SETS["matchup"],
    "creative": FEAT_SETS["hist"] + FEAT_SETS["reb"] + FEAT_SETS["matchup"] + FEAT_SETS["creative"],
}
ALL_GRPS = list(FEAT_GROUPS.keys())


def build_features_552(box, fs_base):
    cache = WORK / "feats_552_v2.pkl"
    if cache.exists() and os.environ.get("FBQ552_NO_CACHE") != "1":
        try:
            with open(cache, "rb") as fh:
                f = pd.read_pickle(fh)
            log(f"loaded cached FBQ-552 feature frame rows={len(f):,}")
            return f
        except Exception:
            pass
    log("building FBQ-552 causal rebounding feature frame ...")
    f = F.build_feature_frame(box, fs_base)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["date_et"] = f["date_et"].astype(str)
    b = box.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    for c in ["min", "pts", "reb", "oreb", "dreb", "fga", "tpa", "fta", "tov", "ast", "pf"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b["played"] = ((b["dnp"] == 0) & (b["min"] > 0)).astype(int)
    b["min_c"] = b["min"].clip(lower=1.0)
    pl = b[b["played"] == 1].copy()
    # Player bio height map (latest per pid), strictly static pre-tip attribute
    pf = pd.read_pickle(PF_PKL)
    pf["pid"] = pf["pid"].astype(str)
    bio = pf.drop_duplicates("pid", keep="last").set_index("pid")
    hmap = pd.to_numeric(bio["height"], errors="coerce")
    h_med = float(hmap.median()) if np.isfinite(hmap).any() else 78.0
    pl["height"] = pl["pid"].map(hmap).fillna(h_med)
    pl["h_min"] = pl["height"] * pl["min"]
    # Team-game totals
    tg = pl.groupby(["season_label", "gid", "date_et", "team", "opp"], as_index=False).agg(
        t_oreb=("oreb", "sum"), t_dreb=("dreb", "sum"), t_reb=("reb", "sum"),
        t_fga=("fga", "sum"), t_fg3a=("tpa", "sum"), t_fta=("fta", "sum"),
        t_tov=("tov", "sum"), t_min=("min", "sum"), t_pts=("pts", "sum"),
        t_pf=("pf", "sum"), t_hmin=("h_min", "sum"))
    tg["t_poss"] = tg["t_fga"] + 0.44 * tg["t_fta"] - tg["t_oreb"] + tg["t_tov"]
    tg["t_pace"] = 48.0 * tg["t_poss"] / (tg["t_min"] / 5.0).clip(lower=1.0)
    tg["t_tpa_rate"] = tg["t_fg3a"] / tg["t_fga"].clip(lower=1.0)
    tg["team_height_game"] = tg["t_hmin"] / tg["t_min"].clip(lower=1.0)
    # Opponent totals
    opp_tg = tg[["gid", "team", "t_oreb", "t_dreb", "t_poss", "t_pace", "t_tpa_rate"]].rename(
        columns={"team": "opp", "t_oreb": "o_oreb", "t_dreb": "o_dreb", "t_poss": "o_poss",
                 "t_pace": "o_pace", "t_tpa_rate": "o_tpa_rate"})
    tg = tg.merge(opp_tg, on=["gid", "opp"], how="left")
    tg["own_oreb_pct"] = tg["t_oreb"] / (tg["t_oreb"] + tg["o_dreb"]).clip(lower=1.0)
    tg["own_dreb_pct"] = tg["t_dreb"] / (tg["t_dreb"] + tg["o_oreb"]).clip(lower=1.0)
    tg["dreb_weak"] = 1.0 - tg["own_dreb_pct"]
    tg["oreb_allowed100"] = 100.0 * tg["o_oreb"] / tg["o_poss"].clip(lower=1.0)
    tg["own_oreb100"] = 100.0 * tg["t_oreb"] / tg["t_poss"].clip(lower=1.0)
    # Player-level shares & opponent-positional OREB allowed
    tg_tot = tg[["gid", "team", "t_oreb", "t_reb"]]
    pl = pl.merge(tg_tot, on=["gid", "team"], how="left")
    pl["pos1"] = pl["posg"].astype(str).str.upper().str[:1]
    pl["oreb36"] = 36.0 * pl["oreb"] / pl["min_c"]
    pl["dreb36"] = 36.0 * pl["dreb"] / pl["min_c"]
    pl["reb36"] = 36.0 * pl["reb"] / pl["min_c"]
    pl["oreb_share"] = pl["oreb"] / pl["t_oreb"].clip(lower=1.0)
    pl["reb_share"] = pl["reb"] / pl["t_reb"].clip(lower=1.0)
    for tag, mask in [("c", pl["pos1"] == "C"), ("big", pl["pos1"].isin(["C", "F"])),
                      ("starter", pl["starter"] == 1)]:
        grp = pl[mask].groupby(["gid", "team"], as_index=False).agg(
            **{f"own_{tag}_oreb": ("oreb", "sum"), f"own_{tag}_min": ("min", "sum")})
        grp = grp.rename(columns={"team": "opp"})
        tg = tg.merge(grp, on=["gid", "opp"], how="left")
        for c in [f"own_{tag}_oreb", f"own_{tag}_min"]:
            tg[c] = pd.to_numeric(tg.get(c), errors="coerce").fillna(0.0)
        tg[f"opp_{tag}_oreb"] = tg[f"own_{tag}_oreb"]
        tg[f"opp_{tag}_min"] = tg[f"own_{tag}_min"]
    denom = (tg["t_dreb"] + tg["o_oreb"]).clip(lower=1.0)
    tg["c_oreb_allowed_rate"] = tg["opp_c_oreb"] / denom
    tg["big_oreb_allowed_rate"] = tg["opp_big_oreb"] / denom
    tg["starter_oreb_allowed_rate"] = tg["opp_starter_oreb"] / denom
    tg["own_c_min_share"] = tg["opp_c_min"].clip(lower=0.0) / tg["t_min"].clip(lower=1.0)
    tg["own_big_min_share"] = tg["opp_big_min"].clip(lower=0.0) / tg["t_min"].clip(lower=1.0)
    # Rolling prior-10 team profile (strict shift(1))
    tg = tg.sort_values(["team", "date_et", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    roll_t = ["own_oreb_pct", "own_dreb_pct", "dreb_weak", "oreb_allowed100", "own_oreb100",
              "c_oreb_allowed_rate", "big_oreb_allowed_rate", "starter_oreb_allowed_rate",
              "own_c_min_share", "own_big_min_share", "team_height_game", "t_pace", "t_tpa_rate"]
    for c in roll_t:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
        tg[c + "_10"] = gt[c].transform(lambda x: x.shift(1).rolling(10, min_periods=2).mean())
    own_keep = tg[["gid", "team", "own_oreb_pct_10", "own_oreb100_10", "dreb_weak_10",
                   "oreb_allowed100_10", "c_oreb_allowed_rate_10", "big_oreb_allowed_rate_10",
                   "starter_oreb_allowed_rate_10", "own_c_min_share_10",
                   "own_big_min_share_10", "team_height_game_10", "t_pace_10", "t_tpa_rate_10"]].copy()
    own_keep = own_keep.rename(columns={
        "dreb_weak_10": "own_dreb_weak_10", "oreb_allowed100_10": "own_oreb_allowed100_10",
        "c_oreb_allowed_rate_10": "own_c_oreb_allowed_10",
        "big_oreb_allowed_rate_10": "own_big_oreb_allowed_10",
        "starter_oreb_allowed_rate_10": "own_starter_oreb_allowed_10",
        "own_c_min_share_10": "own_c_min_share_10",
        "own_big_min_share_10": "own_big_min_share_10",
        "team_height_game_10": "own_team_height_10",
        "t_pace_10": "own_pace_10", "t_tpa_rate_10": "own_tpa_rate_10"})
    own_keep["own_dreb_pct_10"] = 1.0 - own_keep["own_dreb_weak_10"]
    opp_keep = own_keep.copy().rename(columns={
        c: "opp_" + c.replace("own_", "") for c in own_keep.columns if c not in ("gid", "team")})
    opp_keep = opp_keep.rename(columns={"team": "opp"})
    # F feature frame already supplies opp_pace_10 / opp_tpa_rate_10; avoid merge collision
    drop_cols = [c for c in opp_keep.columns if c in f.columns and c not in ("gid", "opp")]
    if drop_cols:
        opp_keep = opp_keep.drop(columns=drop_cols)
    f = f.merge(own_keep, on=["gid", "team"], how="left")
    f = f.merge(opp_keep, on=["gid", "opp"], how="left")
    if "opp_dreb_pct_10" not in f.columns:
        f["opp_dreb_pct_10"] = 1.0 - pd.to_numeric(f.get("opp_dreb_weak_10"), errors="coerce")
    # Player prior rolling features (strict shift(1))
    pl = pl.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)
    pg = pl.groupby("pid", sort=False)
    pcols = ["reb", "oreb", "dreb", "oreb36", "dreb36", "reb36", "oreb_share", "reb_share"]
    for c in pcols:
        pl[c] = pd.to_numeric(pl[c], errors="coerce")
        for w in (5, 10, 20):
            pl[f"{c}_{w}"] = pg[c].transform(
                lambda x, w=w: x.shift(1).rolling(w, min_periods=2).mean())
    pl["reb_sd10"] = pg["reb"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    pkeep_cols = [f"{c}_{w}" for c in pcols for w in (5, 10, 20)] + ["reb_sd10"]
    pkeep = pl[["gid", "pid"] + pkeep_cols].drop_duplicates(["gid", "pid"]).copy()
    f = f.merge(pkeep, on=["gid", "pid"], how="left")
    f["player_height"] = f["pid"].map(hmap).fillna(h_med)
    # Causal cross-sectional z-scores (strictly prior dates)
    zcols = ["oreb36_10", "oreb_share_10", "dreb36_10", "reb36_10", "opp_dreb_weak_10",
             "opp_c_oreb_allowed_10", "opp_big_oreb_allowed_10", "own_oreb_pct_10",
             "opp_c_min_share_10", "opp_team_height_10", "player_height"]
    z = _causal_z(f, zcols)
    f["z_oreb36"] = z["oreb36_10"]
    f["z_oreb_share"] = z["oreb_share_10"]
    f["z_opp_weak"] = z["opp_dreb_weak_10"]
    f["z_opp_cweak"] = z["opp_c_oreb_allowed_10"]
    f["z_opp_small"] = -z["opp_c_min_share_10"]
    f["z_height"] = z["player_height"]
    f["z_own_oreb"] = z["own_oreb_pct_10"]
    is_big = pd.to_numeric(f.get("is_big"), errors="coerce").fillna(0.0).to_numpy(float)
    is_c = pd.to_numeric(f.get("is_c"), errors="coerce").fillna(0.0).to_numpy(float)
    z_oreb = f["z_oreb36"].to_numpy(float)
    z_ow = f["z_opp_weak"].to_numpy(float)
    z_oc = f["z_opp_cweak"].to_numpy(float)
    z_os = f["z_opp_small"].to_numpy(float)
    z_h = f["z_height"].to_numpy(float)
    z_own = f["z_own_oreb"].to_numpy(float)
    f["reb_vuln_idx"] = 0.5 * z_oreb + 0.5 * z_ow
    f["reb_c_vuln_idx"] = 0.5 * z_oreb + 0.5 * z_oc
    f["reb_matchup_composite"] = (z_oreb + z_ow + z_oc) / 3.0
    f["smallball_vuln_idx"] = 0.5 * z_os + 0.5 * z_ow
    f["oreb_x_oppweak"] = z_oreb * z_ow
    f["oreb_x_oppcweak"] = z_oreb * z_oc
    f["big_oreb_x_oppweak"] = is_big * z_oreb * z_ow
    f["c_oreb_x_oppcweak"] = is_c * z_oreb * z_oc
    f["big_oreb_x_oppcweak"] = is_big * z_oreb * z_oc
    f["height_x_oppweak"] = z_h * z_ow
    f["big_x_oppweak"] = is_big * z_ow
    f["ownoreb_x_oppweak"] = z_own * z_ow
    f["lowcmin_x_oppweak"] = z_os * z_ow
    f["reb_putback_index"] = 0.4 * z_oreb + 0.35 * z_ow + 0.25 * z_oc
    f["oreb_rate_high"] = (pd.to_numeric(f.get("oreb36_10"), errors="coerce").fillna(0.0) >= 3.0).astype(float)
    f["opp_dreb_weak_flag"] = (z_ow >= 0.5).astype(float)
    f["big_oppweak_flag"] = is_big * f["opp_dreb_weak_flag"].to_numpy(float)
    f["c_oppcweak_flag"] = is_c * (z_oc >= 0.5).astype(float)
    f["big_oppweak_oreb_flag"] = is_big * (z_oreb >= 0.5).astype(float) * (z_ow >= 0.5).astype(float)
    # Attach strictly-prior PBP putback/OREB states (2025-26 + 2026-27)
    f, _ = build_pbp_states_and_attach(f, box)
    # PBP causal z and creative interactions
    zp = _causal_z(f, ["pbp_pb_pts36_10", "pbp_oreb36_10", "pbp_opp_pb_pts_allowed_10"])
    f["z_pbp_pb36"] = zp["pbp_pb_pts36_10"]
    f["z_pbp_oreb36"] = zp["pbp_oreb36_10"]
    f["z_pbp_opp_allow"] = zp["pbp_opp_pb_pts_allowed_10"]
    z_opp_w = f["z_opp_weak"].to_numpy(float)
    f["pbp_pb36_x_oppweak"] = f["z_pbp_pb36"].to_numpy(float) * z_opp_w
    f["pbp_oreb_x_oppweak"] = f["z_pbp_oreb36"].to_numpy(float) * z_opp_w
    f["big_pbp_pb_x_oppweak"] = is_big * f["z_pbp_pb36"].to_numpy(float) * z_opp_w
    f["pbp_putback_index"] = 0.5 * f["z_pbp_pb36"].to_numpy(float) + 0.5 * z_opp_w
    # Fill non-finite z/composite with 0 where feature group expects them
    for c in (FEAT_SETS["matchup"] + FEAT_SETS["creative"] + PBP_FEATS):
        if c in f.columns:
            f[c] = pd.to_numeric(f[c], errors="coerce")
    log(f"feature frame rows={len(f):,} cols={f.shape[1]} "
        f"seasons={f.groupby('season_label').size().to_dict()} "
        f"opp_cweak_cov={float(f['opp_c_oreb_allowed_10'].notna().mean()):.3f}")
    with open(cache, "wb") as fh:
        pd.to_pickle(f, fh)
    return f


# ---------------------------------------------------------------------------
# Historical real-vig consensus_main panel (YES, PTS/REB)
# ---------------------------------------------------------------------------
def load_hist_panel(fs_base, feats):
    log("building historical panel (fs_parlay consensus_main real-vig x features) ...")
    l = pd.read_parquet(FS_PARLAY)
    audit = dict(
        total_rows=int(len(l)),
        nba_rows=int((l["sport"] == "NBA").sum()),
        nba_translated_main_fair_banned=int(((l["sport"] == "NBA") &
                                              (l["price_source"] == "translated_main_fair")).sum()),
        nba_consensus_main_rows=int(((l["sport"] == "NBA") &
                                      (l["price_source"] == "consensus_main")).sum()),
    )
    l = l[(l["sport"] == "NBA") & (l["price_source"] == "consensus_main") &
          (l["market"].isin(STATS)) &
          (l["side"].astype(str).str.upper() == "YES")].copy()
    l["fair"] = pd.to_numeric(l["fair"], errors="coerce")
    l["ask"] = pd.to_numeric(l["ask"], errors="coerce")
    l["line"] = pd.to_numeric(l["line"], errors="coerce")
    l["y"] = pd.to_numeric(l["hit"], errors="coerce")
    l = l[l["fair"].notna() & l["ask"].notna() & l["line"].notna() & l["y"].notna()]
    l = l[l["fair"].between(1e-4, 1 - 1e-4) & l["ask"].between(1e-4, 1 - 1e-4)]
    audit["fair_eq_ask_rate"] = float((l["fair"] - l["ask"]).abs().le(1e-9).mean())
    l = l[(l["fair"] - l["ask"]).abs() > 1e-9].copy()
    l["gid"] = l["gid"].astype(str)
    l["nn"] = l["entity"].map(norm_name)
    l["date"] = l["date"].astype(str).str[:10]
    l = l[~l["date"].str.slice(5, 10).isin(list(NOV_EXCL))].copy()
    b = fs_base.copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["nn"] = b["player"].map(norm_name)
    bb = b.drop_duplicates(["gid", "nn", "stat"])[
        ["gid", "nn", "stat", "pid", "team", "opp", "line", "posg_pf", "actual"]].copy()
    x = l.merge(bb, left_on=["gid", "nn", "market"], right_on=["gid", "nn", "stat"], how="left",
                suffixes=("", "_base"))
    audit["base_join_match_rate"] = float(x["pid"].notna().mean())
    x = x[x["pid"].notna()].copy()
    audit["line_match_rate"] = float((pd.to_numeric(x["line"], errors="coerce") ==
                                      pd.to_numeric(x["line_base"], errors="coerce")).mean())
    x["y_base"] = (pd.to_numeric(x["actual"], errors="coerce") >=
                   pd.to_numeric(x["line"], errors="coerce")).astype(float)
    audit["hit_agree_rate"] = float((x["y"] == x["y_base"]).mean())
    x["N"] = np.round(pd.to_numeric(x["line"], errors="coerce").to_numpy(float) + 0.5).astype(int)
    x["season_label"] = x["season"].astype(str)
    x["market_p_close"] = x["fair"].astype(float)
    x["y_yes"] = x["y"].astype(float)
    x["date_et"] = x["date"].astype(str)
    allf = [c for c in dict.fromkeys([v for g in FEAT_GROUPS.values() for v in g] + PBP_FEATS)]
    fk = ["gid", "pid"] + [c for c in allf if c in feats.columns]
    ff = feats[list(dict.fromkeys(fk))].drop_duplicates(["gid", "pid"]).copy()
    x = x.drop(columns=[c for c in ["posg_pf"] if c in x.columns], errors="ignore")
    x = x.merge(ff, on=["gid", "pid"], how="left")
    x = x[(x["market_p_close"] > 0.002) & (x["market_p_close"] < 0.998) & (x["N"] >= 1)].copy()
    x["band35_65"] = ((x["market_p_close"] >= 0.35 - 1e-9) &
                      (x["market_p_close"] <= 0.65 + 1e-9)).astype(int)
    x["band35_70"] = ((x["market_p_close"] >= 0.35 - 1e-9) &
                      (x["market_p_close"] <= 0.70 + 1e-9)).astype(int)
    audit["featured_rows"] = int(len(x))
    audit["featured_by_season"] = {str(k): int(v) for k, v in x.groupby("season_label").size().items()}
    audit["featured_by_season_stat"] = {f"{k[0]}|{k[1]}": int(v) for k, v in
                                        x.groupby(["season_label", "market"]).size().items()}
    audit["band35_70"] = int(x["band35_70"].sum())
    log(f"hist panel rows={len(x):,} by_season_stat={audit['featured_by_season_stat']} "
        f"band35_70={audit['band35_70']:,} hit_agree={audit['hit_agree_rate']:.4f}")
    return x, audit


# ---------------------------------------------------------------------------
# Models (reuse FBQ-491 fit/predict helpers)
# ---------------------------------------------------------------------------
def fit_scaler(df, feats):
    return F.fit_feature_scaler(df, feats)


def apply_scaler(df, feats, scaler):
    return F.apply_feature_scaler(df, feats, scaler)


def compute_mu_base(df, stat, league_mean, k=3.0):
    col_prior = "pts_10" if stat == "pts" else "reb_10"
    prior = pd.to_numeric(df[col_prior], errors="coerce").to_numpy(float) \
        if col_prior in df.columns else np.full(len(df), np.nan)
    n = pd.to_numeric(df["n_prior_games"], errors="coerce").fillna(0).to_numpy(float) \
        if "n_prior_games" in df.columns else np.zeros(len(df))
    n = np.clip(n, 0.0, 10.0)
    prior = np.where(np.isfinite(prior) & (prior > 0), prior, league_mean)
    mu = (n * prior + k * league_mean) / (n + k)
    return np.clip(mu, 0.05, 45.0)


def fit_all_models(train, stat):
    y = train["actual"].to_numpy(float)
    league_mean = float(np.nanmean(y))
    mu_base = compute_mu_base(train, stat, league_mean)
    out = dict(stat=stat, league_mean=league_mean, feats={}, nb2={}, resid={}, hgb={})
    ybin = (train["actual"].to_numpy(float) >= train["N"].to_numpy(int)).astype(float)
    mlog = np.asarray(logit(train["market_p_close"]), float)
    tr = train.copy()
    tr["_y"] = ybin
    for grp, feats in FEAT_GROUPS.items():
        feats_c = [c for c in dict.fromkeys(feats) if c in train.columns]
        out["feats"][grp] = feats_c
        scaler = fit_scaler(train, feats_c)
        X = apply_scaler(train, feats_c, scaler)
        beta = F.fit_glm_mu(X, y, np.log(mu_base), l2=2.0)
        mu_glm = np.clip(np.exp(np.log(mu_base) + X @ beta), 0.02, 60.0)
        alpha = F.fit_nb2_alpha(y, mu_glm)
        out["nb2"][grp] = dict(scaler=scaler, beta=beta, alpha=alpha)
        th = F.fit_resid_logit(X, ybin, mlog, l2=5.0)
        out["resid"][grp] = dict(scaler=scaler, theta=th)
        out["hgb"][grp] = F.fit_hgb(tr, feats_c, mlog)
    return out


def predict_all_models(fit, df, stat, market_col="market_p_close"):
    mu_base = compute_mu_base(df, stat, fit["league_mean"])
    ybin = ((df["actual"].to_numpy(float) >= df["N"].to_numpy(int)).astype(float)
            if "actual" in df.columns else np.zeros(len(df)))
    mkt = pd.to_numeric(df[market_col], errors="coerce").to_numpy(float)
    mlog = np.asarray(logit(mkt), float)
    tmp = df.copy()
    tmp["_y"] = ybin
    out = {}
    for grp, feats in fit["feats"].items():
        nb = fit["nb2"][grp]
        X = apply_scaler(df, feats, nb["scaler"])
        mu = np.clip(np.exp(np.log(mu_base) + X @ nb["beta"]), 0.02, 60.0)
        out[f"p_NB2_{grp}"] = F.nb2_sf(df["N"].to_numpy(float), mu, nb["alpha"])
        rs = fit["resid"][grp]
        Xr = apply_scaler(df, feats, rs["scaler"])
        out[f"p_ResidLogit_{grp}"] = F.predict_resid_logit(Xr, mlog, rs["theta"])
        out[f"p_HGB_{grp}"] = F.predict_hgb(fit["hgb"][grp], tmp, feats, mlog)
    return out


def run_hist_eval(panel):
    log("=== historical OOS F1/F2 evaluation vs B1_market_close (real-vig consensus_main) ===")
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
            fit = fit_all_models(tr, stat)
            preds = predict_all_models(fit, te, stat, market_col="market_p_close")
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
                                       label, metric, band, "B1_market_close_consensus_main",
                                       delta, cls,
                                       extra=dict(n_dates=int(len(set(date[mask]))),
                                                  n_games=int(len(set(gid[mask])))))
            m35 = (mkt >= 0.35 - 1e-9) & (mkt <= 0.65 + 1e-9)
            summ = dict(stat=stat, fold=fold["name"], n_train=int(len(tr)),
                        n_test=int(len(te)), n_gid_overlap=int(overlap),
                        n_band35_65=int(m35.sum()),
                        n_band35_70=int(((mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)).sum()),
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
            # B1_cont Gaussian strawman (diagnostic only)
            sdcol = "pts_sd10" if stat == "pts" else "reb_sd10"
            if sdcol in te.columns:
                mu_b = compute_mu_base(te, stat, fit["league_mean"])
                sd_b = pd.to_numeric(te[sdcol], errors="coerce").fillna(
                    float(pd.to_numeric(tr[sdcol], errors="coerce").median()
                          if sdcol in tr.columns else 4.0)).to_numpy(float)
                sd_b = np.clip(sd_b, 0.8, 30.0)
                p_cont = 1.0 - F.norm.cdf(te["N"].to_numpy(float) - 0.5, loc=mu_b, scale=sd_b) \
                    if hasattr(F, "norm") else None
                if p_cont is None:
                    from scipy.stats import norm
                    p_cont = 1.0 - norm.cdf(te["N"].to_numpy(float) - 0.5, loc=mu_b, scale=sd_b)
                summ["brier_B1_cont"] = float(np.mean((p_cont - y) ** 2))
            summaries.append(summ)
            log(f"  {stat} {fold['name']}: train={len(tr):,} test={len(te):,} "
                f"band35_65={int(m35.sum()):,} gid_overlap={overlap} "
                f"mkt_brier={summ['market_brier']:.4f} "
                f"ResidCreative={summ.get('brier_ResidLogit_creative', float('nan')):.4f} "
                f"HGBCreative={summ.get('brier_HGB_creative', float('nan')):.4f}")
    return summaries


# ---------------------------------------------------------------------------
# t2735u creative candidate univariate walk-forward tests
# ---------------------------------------------------------------------------
CREATIVE_CAND = [
    "reb_vuln_idx", "reb_c_vuln_idx", "reb_matchup_composite", "smallball_vuln_idx",
    "oreb_x_oppweak", "oreb_x_oppcweak", "big_oreb_x_oppweak", "c_oreb_x_oppcweak",
    "big_oreb_x_oppcweak", "height_x_oppweak", "big_x_oppweak", "ownoreb_x_oppweak",
    "lowcmin_x_oppweak", "reb_putback_index", "oreb_rate_high", "big_oppweak_flag",
    "c_oppcweak_flag", "big_oppweak_oreb_flag",
]


def run_t2735u_creative(panel):
    log("=== t2735u creative candidate univariate WF tests (F1/F2) ===")
    out = []
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        for fold in FOLDS:
            tr = sp[sp["season_label"].isin(fold["train"])].copy()
            te = sp[sp["season_label"] == fold["test"]].copy()
            if len(tr) < 100 or len(te) < 50:
                continue
            ytr = tr["y_yes"].to_numpy(float)
            yte = te["y_yes"].to_numpy(float)
            mtr = np.asarray(logit(tr["market_p_close"]), float)
            mte = np.asarray(logit(te["market_p_close"]), float)
            mkt = te["market_p_close"].to_numpy(float)
            gid = te["gid"].astype(str).to_numpy()
            date = te["date_et"].astype(str).to_numpy()
            for feat in CREATIVE_CAND:
                if feat not in tr.columns or feat not in te.columns:
                    continue
                a = pd.to_numeric(tr[feat], errors="coerce").to_numpy(float)
                b = pd.to_numeric(te[feat], errors="coerce").to_numpy(float)
                if not np.isfinite(a).any() or not np.isfinite(b).any():
                    continue
                med = float(np.nanmedian(a)) if np.isfinite(a).any() else 0.0
                a = np.where(np.isfinite(a), a, med)
                b = np.where(np.isfinite(b), b, med)
                mu, sd = float(a.mean()), float(a.std())
                sd = sd if sd > 1e-8 else 1.0
                Xtr = ((a - mu) / sd).reshape(-1, 1)
                Xte = ((b - mu) / sd).reshape(-1, 1)
                th = F.fit_resid_logit(Xtr, ytr, mtr, l2=5.0)
                p = F.predict_resid_logit(Xte, mte, th)
                mask = (mkt >= 0.35 - 1e-9) & (mkt <= 0.70 + 1e-9)
                if int(mask.sum()) < MIN_CELL_N:
                    continue
                cls = [("gid", gid[mask]), ("date", date[mask])]
                for metric in ["brier", "logloss"]:
                    delta = (loss_vals(p[mask], yte[mask], metric)
                             - loss_vals(mkt[mask], yte[mask], metric))
                    add_delta_test("hist", "t2735u_creative", "score", stat, fold["name"],
                                   f"t2735u_{feat}", metric, "band35_70",
                                   "B1_market_close_consensus_main", delta, cls,
                                   extra=dict(feature=feat, coef=float(th[1])))
                    out.append(dict(stat=stat, fold=fold["name"], feature=feat, metric=metric,
                                    delta=float(np.mean(delta)), coef=float(th[1])))
    log(f"  t2735u creative tests added={len(out)}")
    return out


# ---------------------------------------------------------------------------
# PBP auxiliary chronological split (2025-26 H1 -> H2) + F3 PBP model
# ---------------------------------------------------------------------------
def run_pbp_aux(panel):
    log("=== PBP aux chronological split (2025-26 H1 -> H2) + t2735u PBP creative ===")
    use_cols = [c for c in dict.fromkeys(FEAT_SETS["hist"] + FEAT_SETS["reb"] + PBP_FEATS)
                if c in panel.columns]
    sums, final_pbp = [], {}
    for stat in STATS:
        sp = panel[(panel["stat"] == stat) & (panel["season_label"] == "2025-26")
                   & panel["pbp_pb_pts36_10"].notna()].copy()
        if len(sp) < 400:
            continue
        dates = sorted(sp["date_et"].astype(str).unique())
        mid = dates[len(dates) // 2]
        tr = sp[sp["date_et"].astype(str) < mid].copy()
        te = sp[sp["date_et"].astype(str) >= mid].copy()
        if len(tr) < 100 or len(te) < 100:
            continue
        fs_c = [c for c in use_cols if c in tr.columns]
        scaler = fit_scaler(tr, fs_c)
        Xtr = apply_scaler(tr, fs_c, scaler)
        ytr = tr["y_yes"].to_numpy(float)
        mtr = np.asarray(logit(tr["market_p_close"]), float)
        th = F.fit_resid_logit(Xtr, ytr, mtr, l2=5.0)
        Xte = apply_scaler(te, fs_c, scaler)
        mte = np.asarray(logit(te["market_p_close"]), float)
        p = F.predict_resid_logit(Xte, mte, th)
        y = te["y_yes"].to_numpy(float)
        mkt = te["market_p_close"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy()
        date = te["date_et"].astype(str).to_numpy()
        for band, (lo, hi) in BANDS:
            mask = (mkt >= lo - 1e-9) & (mkt <= hi + 1e-9)
            if int(mask.sum()) < MIN_CELL_N:
                continue
            cls = [("gid", gid[mask]), ("date", date[mask])]
            for metric in ["brier", "logloss"]:
                delta = loss_vals(p[mask], y[mask], metric) - loss_vals(mkt[mask], y[mask], metric)
                add_delta_test("hist", "pbp_aux_f3cre", "score", stat, "PBP25H2",
                               "PBP_ResidLogit", metric, band, "B1_market_close_consensus_main", delta, cls)
        sums.append(dict(stat=stat, split_date=mid, n_train=int(len(tr)), n_test=int(len(te)),
                         brier_market=float(np.mean((mkt - y) ** 2)),
                         brier_pbp=float(np.mean((p - y) ** 2))))
        scaler_f = fit_scaler(sp, fs_c)
        Xf = apply_scaler(sp, fs_c, scaler_f)
        th_f = F.fit_resid_logit(Xf, sp["y_yes"].to_numpy(float),
                                 np.asarray(logit(sp["market_p_close"]), float), l2=5.0)
        final_pbp[stat] = dict(feats=fs_c, scaler=scaler_f, theta=th_f)
        log(f"  PBP aux {stat}: train={len(tr)} test={len(te)} "
            f"brier mkt={sums[-1]['brier_market']:.4f} pbp={sums[-1]['brier_pbp']:.4f}")
    return sums, final_pbp


# ---------------------------------------------------------------------------
# F3 merge, scoring, taker arms
# ---------------------------------------------------------------------------
def build_f3_features_552(legs, feats):
    log("merging F3 legs with 2026-27 causal features (ET slate_date, gid + normalized name) ...")
    f26 = feats[feats["season_label"] == "2026-27"].copy()
    allf = [c for c in dict.fromkeys([x for g in FEAT_GROUPS.values() for x in g] + PBP_FEATS)
            if c != "min"]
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
    unmatched = m["pid"].isna()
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
        preds = predict_all_models(fit, z, stat, market_col="mid_yes")
        for k, v in preds.items():
            z[k] = v
        pf = pbp_final.get(stat)
        if pf is not None and "pbp_pb_pts36_10" in z.columns:
            ok = pd.to_numeric(z["pbp_pb_pts36_10"], errors="coerce").notna() | \
                 pd.to_numeric(z.get("pbp_t_pb_pts_10"), errors="coerce").notna()
            if int(ok.sum()) >= MIN_CELL_N:
                pf_c = [c for c in pf["feats"] if c in z.columns]
                X = apply_scaler(z, pf_c, pf["scaler"])
                mlog = np.asarray(logit(pd.to_numeric(z["mid_yes"], errors="coerce")), float)
                p = F.predict_resid_logit(X, mlog, pf["theta"])
                z["p_PBP_ResidLogit"] = np.where(ok, p, np.nan)
        out[stat] = z
        log(f"  F3 scored {stat}: n={len(z):,} "
            f"brier_mid={float(np.mean((z['mid_yes'] - z['y_yes']) ** 2)):.4f} "
            f"ResidCreative={float(np.mean((z['p_ResidLogit_creative'] - z['y_yes']) ** 2)):.4f}")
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
                    brier_mid=float(np.mean((mid - y) ** 2)),
                    brier_mid_band35_65=float(np.mean((mid[m35] - y[m35]) ** 2)) if m35.sum() else None,
                    brier_mid_band35_70=float(np.mean((mid[bands["band35_70"]] - y[bands["band35_70"]]) ** 2)) if bands["band35_70"].sum() else None)
        for mn in ["NB2", "ResidLogit", "HGB"]:
            for grp in ALL_GRPS:
                pc = f"p_{mn}_{grp}"
                if pc in z.columns:
                    p = pd.to_numeric(z[pc], errors="coerce").to_numpy(float)
                    ok = np.isfinite(p)
                    for band, mask in bands.items():
                        mk = mask & ok
                        if int(mk.sum()) < MIN_CELL_N:
                            continue
                        summ[f"brier_{mn}_{grp}_{band}"] = float(np.mean((p[mk] - y[mk]) ** 2))
                        summ[f"mean_p_{mn}_{grp}_{band}"] = float(p[mk].mean())
        if "p_PBP_ResidLogit" in z.columns:
            p = pd.to_numeric(z["p_PBP_ResidLogit"], errors="coerce").to_numpy(float)
            ok = np.isfinite(p)
            if int((ok & m35).sum()) >= MIN_CELL_N:
                summ["brier_PBP_ResidLogit_band35_65"] = float(np.mean((p[ok & m35] - y[ok & m35]) ** 2))
        summaries.append(summ)
        log(f"  F3 {stat}: legs={len(z):,} dates={summ['n_dates']} band35_70={int(m35.sum()):,} "
            f"brier mid={summ['brier_mid']:.4f} "
            f"ResidCreative={summ.get('brier_ResidLogit_creative_band35_70', float('nan')):.4f} "
            f"HGBCreative={summ.get('brier_HGB_creative_band35_70', float('nan')):.4f}")
    return summaries


def _trade_cols(sub, price_arr, won_arr, model_p_arr):
    keep = ["ticker", "gid", "sd", "series", "stat", "N", "line", "mid_yes", "ya", "nb", "na", "result"]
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
    mod_specs = [("ResidLogit", "creative"), ("HGB", "creative"), ("NB2", "creative"),
                 ("ResidLogit", "matchup"), ("HGB", "matchup"), ("ResidLogit", "reb")]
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
                for bname, bmask in [("35_65", gdf["band35_65"].to_numpy(int) == 1),
                                     ("35_70", gdf["band35_70"].to_numpy(int) == 1)]:
                    mask = (bmask & np.isfinite(p_all[idx])
                            & (p_all[idx] - ya_all[idx] - fee_all[idx] > thr))
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    sub = gdf.loc[mask].copy()
                    p = p_all[idx][mask]
                    tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                                     (sub["result"] == "yes").to_numpy(bool), p)
                    arms.append(dict(label=f"{model}_{grp}_{bname}_edge{int(thr * 100)}_{gname}",
                                     trades=tr,
                                     stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                     series=gname, model=f"{model}_{grp}",
                                     kind=f"{bname}_edge{int(thr * 100)}"))
    # PBP model arms (F3 only)
    if "p_PBP_ResidLogit" in all_legs.columns:
        p_all = pd.to_numeric(all_legs["p_PBP_ResidLogit"], errors="coerce").to_numpy(float)
        ya_all = all_legs["ya"].to_numpy(float)
        fee_all = taker_fee(ya_all, TAKER)
        for thr in [0.02, 0.05]:
            for gname, gdf in groups:
                if len(gdf) < MIN_CELL_N:
                    continue
                idx = gdf.index.to_numpy()
                for bname, bmask in [("35_65", gdf["band35_65"].to_numpy(int) == 1),
                                     ("35_70", gdf["band35_70"].to_numpy(int) == 1)]:
                    mask = (bmask & np.isfinite(p_all[idx])
                            & (p_all[idx] - ya_all[idx] - fee_all[idx] > thr))
                    if int(mask.sum()) < MIN_CELL_N:
                        continue
                    sub = gdf.loc[mask].copy()
                    tr = _trade_cols(sub, sub["ya"].to_numpy(float),
                                     (sub["result"] == "yes").to_numpy(bool), p_all[idx][mask])
                    arms.append(dict(label=f"PBP_ResidLogit_{bname}_edge{int(thr * 100)}_{gname}",
                                     trades=tr,
                                     stat="ALL" if gname == "ALL" else str(tr["stat"].iloc[0]),
                                     series=gname, model="PBP_ResidLogit",
                                     kind=f"{bname}_edge{int(thr * 100)}"))
    # creative rebounding-vulnerability filter arms (pure band + creative edge)
    def _num(col, default=0.0):
        if col in all_legs.columns:
            return pd.to_numeric(all_legs[col], errors="coerce").fillna(default).to_numpy(float)
        return np.full(len(all_legs), default)

    is_big_v = _num("is_big")
    is_c_v = _num("is_c")
    zw_v = _num("z_opp_weak")
    zc_v = _num("z_opp_cweak")
    zo_v = _num("z_oreb36")
    oreb_v = _num("oreb36_10")
    zs_v = _num("z_opp_small")
    rvi_v = _num("reb_vuln_idx")
    pbp_pb_v = _num("pbp_pb_pts36_10")
    filters = {
        "filter_big_oppweak": (is_big_v > 0) & (zw_v >= 0.25),
        "filter_oreb_high": oreb_v >= 3.0,
        "filter_oreb_big": (is_big_v > 0) & (oreb_v >= 3.0),
        "filter_c_oppcweak": (is_c_v > 0) & (zc_v >= 0.25),
        "filter_smallball_vuln": zs_v >= 0.25,
        "filter_reb_vuln_idx": rvi_v >= 0.5,
        "filter_big_oreb_oppweak": (is_big_v > 0) & (zo_v >= 0.5) & (zw_v >= 0.5),
        "filter_big_putback": (is_big_v > 0) & (pbp_pb_v >= 0.75),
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
        pcol = "p_ResidLogit_creative"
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
                arms.append(dict(label=f"ResidLogit_creative_edge2_{fname}_ALL", trades=tr,
                                 stat="ALL", series="ALL", model="ResidLogit_creative",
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
        TESTS.append(rec)
        out.append(rec)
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
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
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
            arms_out.append(row)
            continue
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
                    TESTS.append(rec)
                    n_as += 1
        arms_out.append(row)
    log(f"  maker arms matched={sum(1 for a in arms_out if a['n_matched'] >= MIN_CELL_N)}/"
        f"{len(arms_out)} as_tests={n_as} shadow_dates={len(sh['slate_date'].astype(str).unique())}")
    return dict(arms=arms_out, shadow_cache_rows=int(len(sh)),
                n_maker_arms_matched=int(sum(1 for a in arms_out if a["n_matched"] >= MIN_CELL_N)),
                n_as_tests=int(n_as),
                shadow_dates=sorted(sh["slate_date"].astype(str).unique().tolist()),
                note=("maker_fill_simulator.standardize_shadow_cache + cell_stats on "
                      "fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; "
                      "maker fee 0.0175 ceil; raw shadow_quotes.db not touched."))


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
    n_total = len(TESTS)
    n_p = int(np.isfinite(p).sum())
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
        if t is None:
            return False
        ci = t.get("ci") or [None, None]
        q = t.get("q_bh")
        d = t.get("delta")
        return (d is not None and ci[1] is not None and q is not None
                and d < 0 and ci[1] < 0 and q <= 0.05)

    # Historical F1/F2 score tests vs B1_market_close; require both gid & date cluster pass
    hist_cells = {}
    for t in TESTS:
        if (t.get("part") == "hist" and t.get("kind") == "score" and t.get("fold") in ("F1", "F2")
                and t.get("metric") in ("brier", "logloss")
                and t.get("baseline", "").startswith("B1_market_close_consensus_main")
                and t.get("family") in ("hist_brier", "hist_logloss")):
            key = (t.get("stat"), t.get("model"), t.get("metric"), t.get("band"), t.get("fold"))
            hist_cells.setdefault(key, {})[t.get("cluster")] = t
    hist_cell_pass = {}
    for (stat, model, metric, band, fold), d in hist_cells.items():
        if sig(d.get("gid")) and sig(d.get("date")):
            hist_cell_pass.setdefault((stat, model, metric, band), set()).add(fold)
    matched_specs = sorted([list(k) for k, v in hist_cell_pass.items()
                            if "F1" in v and "F2" in v])
    f1_pass = any("F1" in v for v in hist_cell_pass.values())
    f2_pass = any("F2" in v for v in hist_cell_pass.values())
    matched_market = [k for k in matched_specs if str(k[1]).startswith(("NB2", "ResidLogit", "HGB"))]
    hist_matched = bool(matched_market)

    # PBP aux chronological pass (both clusters)
    pbp_cells = {}
    for t in TESTS:
        if t.get("family") == "pbp_aux_f3cre" and t.get("fold") == "PBP25H2":
            key = (t.get("stat"), t.get("metric"), t.get("band"))
            pbp_cells.setdefault(key, {})[t.get("cluster")] = t
    pbp_pass = [k for k, d in pbp_cells.items() if sig(d.get("gid")) and sig(d.get("date"))]

    # |Delta_AS| reduction pass (both clusters)
    as_groups = {}
    for t in TESTS:
        if t.get("family") == "as_reduction" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            as_groups.setdefault(base, {})[t.get("cluster")] = t
    as_pass_both = [b for b, d in as_groups.items() if sig(d.get("gid")) and sig(d.get("date"))]

    roi_groups = {}
    for t in TESTS:
        if t.get("kind") == "roi" and t.get("fold") == "F3":
            base = t["id"].rsplit("|", 1)[0]
            roi_groups.setdefault(base, {})[t.get("cluster")] = t
    roi_pass_both = []
    roi_pass_gid_only = []
    roi_pass_taker_15d = []
    for base, d in roi_groups.items():
        g = d.get("gid")
        dt = d.get("date")

        def ok(t):
            if t is None:
                return False
            v = t.get("roi")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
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
        g = d.get("gid")
        dt = d.get("date")

        def okm(t):
            if t is None:
                return False
            v = t.get("roi_fill")
            ci = t.get("ci") or [None, None]
            q = t.get("q_bh")
            return (v is not None and ci[0] is not None and v > 0 and ci[0] > 0
                    and q is not None and q <= 0.05 and (t.get("n_fill") or 0) >= 20)
        if okm(g) and okm(dt):
            maker_pass_both.append(base)

    f3_gate = bool(f3_cov.get("full_f3_coverage_gate", False))
    shadow_dates = maker_info.get("shadow_dates", []) if isinstance(maker_info, dict) else []
    maker_15d = bool(maker_pass_both) and len(shadow_dates) >= 15
    EDGE = bool(f3_gate and hist_matched and (bool(roi_pass_taker_15d) or maker_15d))
    DEPLOYABLE_FIX = bool(hist_matched or bool(as_pass_both))
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        hist_pass_F1=bool(f1_pass), hist_pass_F2=bool(f2_pass),
        hist_pass_matched=hist_matched,
        hist_pass_matched_market=bool(matched_market),
        n_hist_pass_tests=int(sum(1 for t in TESTS if t.get("part") == "hist"
                                  and t.get("kind") == "score" and sig(t))),
        matched_hist_specs=matched_specs[:60],
        pbp_aux_pass=bool(pbp_pass), n_pbp_aux_pass_tests=len(pbp_pass),
        pbp_aux_examples=[list(k) for k in pbp_pass[:15]],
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
        maker_shadow_dates_ge15=bool(len(shadow_dates) >= 15),
        f3_full_coverage_gate=f3_gate,
        gate_note=("EDGE = F1&F2 both-cluster Brier/log-loss improvement vs B1_market_close "
                   "(BH q<=0.05) AND positive net-of-fee real-ask taker ROI on 15+ ET-date Dec-2026 "
                   "F3 (both gid & ET-date cluster 95% CI >0, BH q<=0.05) OR fill-conditional maker "
                   "ROI with shadow cache >=15 ET dates. DEPLOYABLE_FIX = matched F1&F2 OOS "
                   "improvement vs B1_market_close OR fill-conditional |Delta_AS| reduction "
                   "(F3, both clusters, BH q<=0.05). Beating B1_cont alone never qualifies."))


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
        "p_market": "real Kalshi yes ask (F3); p_model = FBQ-552 offensive-rebound putback model P(YES)"})
    variants = {}
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z):
            b = z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy()
            if len(b) >= 50 and "p_ResidLogit_creative" in b.columns:
                variants[f"F3_{stat}_35_70_ResidLogit_creative_YES"] = b
            if len(b) >= 50 and "p_HGB_creative" in b.columns:
                variants[f"F3_{stat}_35_70_HGB_creative_YES"] = b
    frames = []
    for stat in STATS:
        z = f3_all.get(stat)
        if z is not None and len(z) and "p_ResidLogit_creative" in z.columns:
            frames.append(z[(z["ya"] >= 0.35 - 1e-9) & (z["ya"] <= 0.70 + 1e-9)].copy())
    if frames:
        pcat = pd.concat(frames, ignore_index=True)
        if len(pcat) >= 50:
            variants["F3_PTSREB_35_70_ResidLogit_creative_YES"] = pcat
    blind_summary = None
    for var, z in variants.items():
        try:
            if z is None or len(z) < 50:
                continue
            pcol = "p_HGB_creative" if "HGB" in var else "p_ResidLogit_creative"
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
                   "--family", "fbq552_nba_offensive_rebound_putback",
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
                outj.unlink()
                tmp_csv.unlink()
            except Exception:
                pass
        except Exception as e:
            fsum["variants"][var] = {"error": str(e)}
    try:
        best_var = None
        best_n = -1
        for var, z in variants.items():
            if z is not None and len(z) > best_n:
                best_n = len(z)
                best_var = var
        if best_var is not None and best_n >= 50:
            sub = variants[best_var].reset_index(drop=True)
            pcol = "p_HGB_creative" if "HGB" in best_var else "p_ResidLogit_creative"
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
    g = result["gates"]
    m = result["multiplicity"]
    cov = result["f3_coverage"]
    roi = result["roi_summary"]
    return [
        f"1. **FBQ-552 NBA Offensive-Rebound Putback & Box-Out Vulnerability Index "
        f"(Team DREB% Weakness x Opponent OREB Big; PTS/REB 35-70c YES): "
        f"verdict={result['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
        f"F3 full coverage gate={g['f3_full_coverage_gate']}; tests={m['n_tests']}, "
        f"BH<=0.05={m['n_bh_0_05']}, Holm<=0.05={m['n_holm_0_05']}).",
        f"2. **Hist OOS F1/F2 vs B1_market_close (real-vig fs_parlay consensus_main, "
        f"translated_main_fair used=0):** matched pass={g['hist_pass_matched']} "
        f"(F1={g['hist_pass_F1']}, F2={g['hist_pass_F2']}; market specs="
        f"{len(g['matched_hist_specs'])}); hist pass tests={g['n_hist_pass_tests']}; "
        f"PBP aux chronological pass={g['pbp_aux_pass']} ({g['n_pbp_aux_pass_tests']} tests).",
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
        f"this append; zero translated_main_fair/synthetic rows; real-vig consensus_main / real "
        f"Kalshi asks only; ET slate_date joins; full 15+ date/23k+ leg F3; temp preds deleted; "
        f"no live/API/bets/git push. Next: {result['next_hypothesis'][:220]}",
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
    r = result
    g = r["gates"]
    m = r["multiplicity"]
    cov = r["f3_coverage"]
    L = []
    L.append("# FBQ-552: NBA Offensive-Rebound Putback & Box-Out Vulnerability Index "
             "— Team DREB% Weakness x Opponent OREB Big -> REB & PTS YES (35-70c)")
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
    q = cov.get("quote_time_log", {})
    rr = cov.get("results_jsonl", {})
    L.append(f"- Full F3 coverage gate={cov.get('full_f3_coverage_gate')} | quote_time_log files="
             f"{q.get('n_files')}, rows={q.get('rows')}, unique_legs={q.get('unique_legs')}, "
             f"ET dates={q.get('et_dates')} ({q.get('date_min')}..{q.get('date_max')}); "
             f"results.jsonl rows={rr.get('n_rows')}, settled dates={rr.get('unique_settled_dates')}.")
    L.append(f"- F3 series coverage: {json.dumps(sanitize(r.get('f3_series_coverage', {})))[:700]}")
    ha = r.get("hist_audit", {})
    L.append(f"- Real-vig `consensus_main` audit: total fs_parlay rows={ha.get('total_rows')}, "
             f"NBA consensus_main={ha.get('nba_consensus_main_rows')}, banned translated_main_fair="
             f"{ha.get('nba_translated_main_fair_banned')}, fair==ask rate={fmt(ha.get('fair_eq_ask_rate'), 6)}, "
             f"featured legs={ha.get('featured_rows')}, join match={fmt(ha.get('base_join_match_rate'), 4)}, "
             f"line match={fmt(ha.get('line_match_rate'), 4)}, hit agree={fmt(ha.get('hit_agree_rate'), 4)}; "
             f"translated_main_fair used=0.")
    L.append(f"- Box cache audit: rows={r.get('box_audit', {}).get('rows')}; "
             f"PBP audit={json.dumps(sanitize(r.get('pbp_audit', {})))[:450]}")
    L.append("- ET slate_date joins: game_start_utc -> America/New_York; box/SBN UTC -> ET; "
             "Nov 28-29 excluded; DNP excluded from F3.")
    L.append("")
    L.append("## 2. Hypothesis & Composite Feature Groups")
    L.append("- **Composite causal index:** player prior-10 offensive-rebound rate (OREB/36, OREB share) "
             "x opponent prior-10 defensive-rebounding weakness (1 - DREB%, OREB allowed/100) "
             "x opponent DREB% allowed to centers/bigs (opponent OREB conceded to C/F), plus "
             "team small-ball/switch proxy (opponent center-minute share, opponent 3PA rate, "
             "team height) and prior putback points/attempts from PBP.")
    L.append("- **Feature groups:** `hist` (baseline prior rolling) -> `reb` (+player OREB/DREB "
             "profile, team/opponent DREB weakness, C-OREB-allowed, small-ball context) -> "
             "`matchup` (+causal z composites and player OREB x opponent weakness interactions) "
             "-> `creative` (+t2735u flags/index). PBP aux model adds 2025-26 putback/OREB PBP states.")
    L.append("- **t2735u creative additions:** reb_vuln_idx, reb_c_vuln_idx, smallball_vuln_idx, "
             "big_oreb_x_oppweak, c_oreb_x_oppcweak, big_oreb_x_oppcweak, height_x_oppweak, "
             "reb_putback_index, putback PBP states and big-putback x opponent weakness.")
    L.append("")
    L.append("## 3. Historical OOS F1/F2 vs B1_market_close (real-vig consensus_main)")
    hrows = []
    for s in r.get("hist_summaries", []):
        hrows.append([s["stat"], s["fold"], s["n_train"], s["n_test"], s["n_band35_65"],
                      fmt(s.get("market_brier")), fmt(s.get("brier_B1_cont")),
                      fmt(s.get("brier_ResidLogit_hist")), fmt(s.get("brier_ResidLogit_reb")),
                      fmt(s.get("brier_ResidLogit_matchup")), fmt(s.get("brier_ResidLogit_creative")),
                      fmt(s.get("brier_HGB_creative"))])
    if hrows:
        L.append(md_table(["stat", "fold", "n_train", "n_test", "n_35-65", "mkt_Brier", "B1_cont",
                           "ResidHist", "ResidReb", "ResidMatchup", "ResidCreative", "HGBCreative"], hrows))
    L.append("")
    hp = [t for t in r.get("tests", []) if t.get("part") == "hist" and t.get("kind") == "score"
          and t.get("family") in ("hist_brier", "hist_logloss") and t.get("cluster") == "gid"
          and t.get("fold") in ("F1", "F2")]
    hp = sorted(hp, key=lambda t: (t.get("delta") if t.get("delta") is not None else 9))[:20]
    L.append("Top 20 F1/F2 gid-clustered score delta cells (negative = better than B1_market_close):")
    if hp:
        L.append(md_table(["stat", "fold", "model", "metric", "band", "n", "delta", "CI", "p", "q_BH", "q_Holm"],
                          [[t["stat"], t["fold"], t["model"], t["metric"], t["band"], t["n"],
                            fmt(t["delta"], 5), f"[{fmt(t['ci'][0], 5)}, {fmt(t['ci'][1], 5)}]",
                            fmt(t.get("p_value")), fmt(t.get("q_bh")), fmt(t.get("q_holm"))] for t in hp]))
    else:
        L.append("- No estimable cells.")
    L.append("")
    L.append("## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)")
    if r.get("pbp_summaries"):
        L.append(md_table(["stat", "split_date", "n_train", "n_test", "brier_market", "brier_pbp"],
                          [[s["stat"], s["split_date"], s["n_train"], s["n_test"],
                            fmt(s["brier_market"]), fmt(s["brier_pbp"])] for s in r["pbp_summaries"]]))
    else:
        L.append("- Not estimable (insufficient PBP rows).")
    L.append("")
    L.append("## 5. F3 Dec-2026 Real Kalshi (PTS/REB 35-70c YES)")
    rows = []
    for s in r.get("f3_summaries", []):
        rows.append([s["stat"], s["n_legs"], s["n_dates"], s["n_band35_70"],
                     fmt(s.get("brier_mid_band35_70")),
                     fmt(s.get("brier_ResidLogit_creative_band35_70")),
                     fmt(s.get("brier_HGB_creative_band35_70")),
                     fmt(s.get("brier_ResidLogit_matchup_band35_70"))])
    if rows:
        L.append(md_table(["stat", "legs", "dates", "n_35-70", "mid_Brier", "ResidCreative",
                           "HGBCreative", "ResidMatchup"], rows))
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
    # MASTER_FINDINGS append (5-line block; replace prior FBQ-552 block if rerun)
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        txt = re.sub(r"\n*## FBQ-552 verified summary\n.*?(?=\n## |\Z)", "", txt, flags=re.S)
        block = "\n## FBQ-552 verified summary\n" + "\n".join(build_master_append(result)) + "\n"
        MASTER.write_text(txt.rstrip() + "\n" + block, encoding="utf-8")
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    except Exception as e:
        log(f"MASTER append warning: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("starting FBQ-552 ...")
    f3 = F.load_f3_panel()
    fs_base = pd.read_parquet(FS_BASE)
    fs_base["gid"] = fs_base["gid"].astype(str)
    fs_base["pid"] = fs_base["pid"].astype(str)
    fs_base = fs_base[fs_base["stat"].isin(STATS) & fs_base["actual"].notna() & (fs_base["min"] >= 1)].copy()
    log(f"fs_nba_base rows={len(fs_base):,} by_season_stat="
        f"{fs_base.groupby(['season', 'stat']).size().to_dict()}")
    box = pd.read_pickle(BOX_CACHE)
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str)
    log(f"box rows={len(box):,} seasons={box.groupby('season_label').size().to_dict()}")
    feats = build_features_552(box, fs_base)
    panel, hist_audit = load_hist_panel(fs_base, feats)
    # split checks
    for fold in FOLDS:
        tr = panel[panel["season_label"].isin(fold["train"])]
        te = panel[panel["season_label"] == fold["test"]]
        ov = len(set(tr["gid"]) & set(te["gid"]))
        hist_audit[f"gid_overlap_{fold['name']}"] = int(ov)
        log(f"  split {fold['name']}: train={len(tr):,} test={len(te):,} gid_overlap={ov}")
    hist_sums = run_hist_eval(panel)
    t2735u = run_t2735u_creative(panel)
    pbp_sums, pbp_final = run_pbp_aux(panel)
    final_fits = {}
    for stat in STATS:
        sp = panel[panel["stat"] == stat].copy()
        final_fits[stat] = fit_all_models(sp, stat)
        log(f"  final fit {stat}: n={len(sp):,} "
            f"alpha_creative={final_fits[stat]['nb2']['creative']['alpha']:.4f}")
    f3_m = build_f3_features_552(f3["legs"], feats)
    f3_all = build_f3_models(f3_m, feats, final_fits, pbp_final)
    f3_sums = run_f3_scores(f3_all)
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
    if gates["EDGE"]:
        why = "EDGE gate passed."
    elif gates["DEPLOYABLE_FIX"]:
        why = ("Historical F1/F2 matched OOS improvement vs B1_market_close passed; "
               "F3 real-ask net-of-fee taker/maker ROI did not clear both-cluster BH q<=0.05 with 15+ dates.")
    else:
        why = ("No matched F1/F2 OOS Brier/logloss improvement vs B1_market_close (both clusters, "
               "BH q<=0.05), no positive F3 real-ask taker ROI both-cluster BH pass, and no "
               "fill-conditional |Delta_AS| reduction pass. Opponent DREB weakness x big OREB "
               "did not add incremental information beyond the closing market line.")
    next_h = ("Test in-game/within-season lineup-level small-ball exposure (center minutes and "
              "switch rate inferred from tracking/PBP matchups) rather than team season-average "
              "DREB weakness, and evaluate same-game injury-driven center absences as a causal "
              "box-out vacuum shock with pre-tip known inactive lists.")
    limitations = [
        "Historical panel uses fs_parlay_legs.parquet real-vig consensus_main (devigged consensus, "
        "fair != ask); translated_main_fair and synthetic fair==ask rows are banned and unused.",
        "Consensus_main prices are main-line props clustered near 0.50; B1_market_close is a strong "
        "vig-free probability baseline, so OOS Brier/log-loss improvements are small by construction.",
        "Team DREB% weakness and C-OREB-allowed are prior-10-game box-score rolling estimates "
        "(strict shift(1)); F3 2026-27 season context is only ~2 months of prior games.",
        "PBP putback/OREB features cover 2025-26 and 2026-27 games only (summary_slim + "
        "nba_v2 summary through 2026-12-21); F1/F2 main models are box-derived only and PBP is "
        "tested in a 2025-26 H1->H2 chronological split plus F3 auxiliary model.",
        "F3 settled PTS/REB legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.",
        "Shadow maker cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker "
        "arms are diagnostic and cannot satisfy the 15+ date maker EDGE condition.",
        "Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity "
        "correction applied across all formal tests.",
    ]
    result = dict(
        study=STUDY,
        spec=("FBQ-552 NBA offensive-rebound putback & box-out vulnerability index "
              "(team DREB% weakness x opponent OREB big) -> PTS/REB YES 35-70c"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        f3_coverage=f3["cov_full"], f3_series_coverage=f3["cov_series"],
        hist_audit=hist_audit,
        box_audit=dict(rows=int(len(box)),
                       seasons={str(k): int(v) for k, v in box.groupby("season_label").size().items()}),
        pbp_audit=dict(PBP_AUDIT, note=("summary_slim 2025-26 + nba_v2 summary 2026-27 through 2026-12-21; "
                                        "strictly-prior rolling putback/OREB states")) if PBP_AUDIT else
                  dict(note="feature frame loaded from cache; PBP states embedded"),
        hist_summaries=hist_sums, t2735u_summaries=t2735u[:80],
        t2735u_features=dict(feature_groups=FEAT_GROUPS, pbp_aux=PBP_FEATS),
        pbp_summaries=pbp_sums, f3_summaries=f3_sums,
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
            log("removed fbq552_work caches/temp dumps")
    except Exception as e:
        log(f"cleanup warning: {e}")


if __name__ == "__main__":
    main()
