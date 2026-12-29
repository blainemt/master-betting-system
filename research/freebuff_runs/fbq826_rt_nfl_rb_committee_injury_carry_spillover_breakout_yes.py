#!/usr/bin/env python3
"""FBQ-826: Right-tail ceiling YES T2 -- NFL RB committee and injury carry-spillover breakouts.

Research only. Zero live wiring. No bets/orders/RFQ/API calls. No SQLite writes.
Reads only local derived parquet / raw weekly / snap-count / play-by-play / injury
snapshot files; writes only inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import skew

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq826_work")
STEM = "fbq826_rt_nfl_rb_committee_injury_carry_spillover_breakout_yes"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
PANEL_825 = os.path.join(HERE, "fbq825_work", "panel.parquet")
CLEAN = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028",
                     "fs_nfl_contracts_features_clean.parquet")
WEEK_GLOB = os.path.join(ROOT, "data", "raw", "nfl_week_20*.csv")
SNAP_GLOB = os.path.join(ROOT, "data", "raw", "nfl_v2", "snap_counts_20*.csv")
INJ_GLOB = os.path.join(ROOT, "data", "raw", "nfl_v4", "injuries_current_*.json")
QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")

SEED = 8262026
B_BOOT = 1000
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()

TEAM_ABBR_FULL = {
    "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
    "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
    "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
    "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
    "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
    "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers",
    "LA": "Los Angeles Rams", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
    "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
    "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
    "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks", "TB": "Tampa Bay Buccaneers",
    "TEN": "Tennessee Titans", "WAS": "Washington Commanders",
}
FULL_TEAM_ABBR = {v: k for k, v in TEAM_ABBR_FULL.items()}


def log(msg):
    print(f"[FBQ-826 {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(x) for x in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return [clean_json(x) for x in o.tolist()]
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fee1(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-z))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece10(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    e = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & (p <= edges[i + 1] if i == bins - 1 else p < edges[i + 1])
        if m.any():
            e += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(e)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    v = np.asarray(vals, dtype=float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    if g < 2 or len(v) == 0:
        return {"val": float(v.mean()) if len(v) else None, "ci95": [None, None], "p": None}
    sums = np.bincount(cl, weights=v, minlength=g)
    cnt = np.bincount(cl, minlength=g).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bs = sums[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1.0)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge0 = float((np.sum(bs >= 0.0) + 1.0) / (B + 1.0))
    return {"val": float(v.mean()), "ci95": [float(lo), float(hi)], "p": p_ge0}


def boot_ratio(profit, capital, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(capital, float)
    cl = pd.factorize(pd.Series(clusters).astype(str).values)[0]
    g = int(cl.max()) + 1 if len(cl) else 0
    den = float(c.sum())
    val = float(p.sum() / den) if den > 0 else None
    if g < 2 or den <= 0:
        return {"val": val, "ci95": [None, None], "p_le0": None}
    sp = np.bincount(cl, weights=p, minlength=g)
    sc = np.bincount(cl, weights=c, minlength=g)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(B, g))
    bd = sc[idx].sum(axis=1)
    bs = np.where(bd > 1e-12, sp[idx].sum(axis=1) / np.maximum(bd, 1e-12), np.nan)
    bs = bs[np.isfinite(bs)]
    lo, hi = np.percentile(bs, [2.5, 97.5]) if len(bs) else (None, None)
    p_le0 = float((np.sum(bs <= 0.0) + 1.0) / (len(bs) + 1.0)) if len(bs) else None
    return {"val": val, "ci95": [float(lo) if lo is not None else None,
                                 float(hi) if hi is not None else None], "p_le0": p_le0}


def bh_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        q[i] = prev = min(prev, p[i] * n / (rank + 1))
    return q.tolist()


def holm_adjust(pvals):
    p = np.asarray([1.0 if (v is None or not np.isfinite(v)) else float(np.clip(v, 0, 1))
                    for v in pvals], dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order):
        q[i] = prev = min(1.0, max(prev, p[i] * (n - rank)))
    return q.tolist()


def git_tracked(path):
    r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                        os.path.relpath(path, ROOT)], capture_output=True, text=True)
    return r.returncode == 0


def safe_out(path):
    if os.path.exists(path) and git_tracked(path):
        base, ext = os.path.splitext(path)
        k = 2
        while os.path.exists(f"{base}_v{k}{ext}"):
            k += 1
        return f"{base}_v{k}{ext}"
    return path


def normname(x):
    s = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ---------------------------------------------------------------------------
# 1. Strictly causal RB committee carry/snap share features (2020-2026)
# ---------------------------------------------------------------------------
def build_committee_features():
    path = os.path.join(WORK, "committee_features.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    parts = []
    for yr in range(2020, 2027):
        w = pd.read_csv(
            os.path.join(ROOT, "data", "raw", f"nfl_week_{yr}.csv"),
            usecols=["season", "week", "season_type", "game_id", "team",
                     "player_id", "player_display_name", "position", "carries",
                     "rushing_yards", "targets"],
            low_memory=False)
        w = w[(w["season_type"] == "REG") & (w["position"] == "RB")].copy()
        w["nname"] = w["player_display_name"].map(normname)
        sp = os.path.join(ROOT, "data", "raw", "nfl_v2", f"snap_counts_{yr}.csv")
        sn = pd.read_csv(sp, usecols=["game_id", "team", "player", "position",
                                      "offense_snaps", "offense_pct"], low_memory=False)
        sn = sn[sn["position"] == "RB"].copy()
        sn["nname"] = sn["player"].map(normname)
        sn = sn.drop_duplicates(["game_id", "team", "nname"])
        w = w.merge(sn[["game_id", "team", "nname", "offense_snaps", "offense_pct"]],
                    on=["game_id", "team", "nname"], how="left")
        parts.append(w[["season", "week", "game_id", "team", "player_id",
                        "player_display_name", "nname", "carries", "rushing_yards",
                        "targets", "offense_snaps", "offense_pct"]])
    d = pd.concat(parts, ignore_index=True)
    for c in ["carries", "rushing_yards", "targets", "offense_snaps", "offense_pct"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d = d.sort_values(["team", "season", "week", "game_id", "player_id"]).reset_index(drop=True)

    out = []
    for team, s in d.groupby("team", sort=False):
        games = (s[["season", "week", "game_id"]].drop_duplicates()
                 .sort_values(["season", "week", "game_id"]).reset_index(drop=True))
        gids = games["game_id"].tolist()
        players = s["player_id"].astype(str).unique().tolist()
        pidx = {p: i for i, p in enumerate(players)}
        gidx = {g: i for i, g in enumerate(gids)}
        nG, nP = len(gids), len(players)
        C = np.zeros((nG, nP))
        S = np.zeros((nG, nP))
        Y = np.zeros((nG, nP))
        for r in s.itertuples(index=False):
            gi = gidx[r.game_id]
            pi = pidx[str(r.player_id)]
            C[gi, pi] = r.carries
            S[gi, pi] = r.offense_pct
            Y[gi, pi] = r.rushing_yards
        tot = C.sum(axis=1)
        # last-known display name per player
        names = {}
        for r in s.itertuples(index=False):
            if r.player_display_name and r.player_display_name == r.player_display_name:
                names[str(r.player_id)] = str(r.player_display_name)
        for i in range(nG):
            w3 = slice(max(0, i - 3), i)
            den3 = float(tot[w3].sum()) if i > 0 else 0.0
            if i < 1 or den3 <= 0:
                continue
            sh3 = C[w3].sum(axis=0) / den3
            car3_pg = C[w3].sum(axis=0) / max(w3.stop - w3.start, 1)
            yds3_pg = Y[w3].sum(axis=0) / max(w3.stop - w3.start, 1)
            w5 = slice(max(0, i - 5), i)
            yds5_pg = Y[w5].sum(axis=0) / max(w5.stop - w5.start, 1)
            snap3 = S[w3].mean(axis=0) if i > 0 else np.zeros(nP)
            # window strictly before previous game (t-4 .. t-2)
            wbp = slice(max(0, i - 4), max(0, i - 1))
            if wbp.stop > wbp.start and float(tot[wbp].sum()) > 0:
                shbp = C[wbp].sum(axis=0) / float(tot[wbp].sum())
                snapbp = S[wbp].mean(axis=0)
                has_bp = True
            else:
                shbp = sh3
                snapbp = snap3
                has_bp = False
            prev_tot = float(tot[i - 1])
            hhi = float(np.sum(sh3 ** 2))
            for pi in range(nP):
                others = [q for q in range(nP) if q != pi]
                cands = [q for q in others if shbp[q] >= 0.15]
                if cands:
                    q = max(cands, key=lambda x: shbp[x])
                else:
                    q = max(others, key=lambda x: shbp[x]) if others else None
                if q is None:
                    continue
                co_abs = bool(C[i - 1, q] == 0 and S[i - 1, q] == 0)
                co_prev_active = bool(C[i - 1, q] > 0 or S[i - 1, q] > 0)
                co_share = float(shbp[q])
                streak = 0
                if co_abs:
                    j = i - 1
                    while j >= 0 and C[j, q] == 0 and S[j, q] == 0 and streak < 5:
                        streak += 1
                        j -= 1
                share_prev = float(C[i - 1, pi] / prev_tot) if prev_tot > 0 else 0.0
                snap_prev = float(S[i - 1, pi])
                share_jump = share_prev - float(shbp[pi]) if has_bp else np.nan
                snap_jump = snap_prev - float(snapbp[pi]) if has_bp else np.nan
                n_rb10 = int(sum(1 for q2 in others if sh3[q2] >= 0.10))
                out.append({
                    "gid": gids[i], "team": team, "pid": players[pi],
                    "rb_prior3_share": float(sh3[pi]),
                    "rb_prior3_carries_pg": float(car3_pg[pi]),
                    "rb_prior3_yds_pg": float(yds3_pg[pi]),
                    "rb_prior5_yds_pg": float(yds5_pg[pi]),
                    "rb_prior3_snap": float(snap3[pi]),
                    "rb_share_prev": share_prev,
                    "rb_snap_prev": snap_prev,
                    "rb_share_jump_prev": share_jump,
                    "rb_snap_jump_prev": snap_jump,
                    "backfield_hhi_prior3": hhi,
                    "n_rb_other_gt10": n_rb10,
                    "co_rb_pid": players[q],
                    "co_rb_name": names.get(players[q], ""),
                    "co_rb_prior_share": co_share,
                    "co_rb_absent_prev": int(co_abs),
                    "co_rb_active_prev": int(co_prev_active),
                    "co_rb_abs_streak": int(streak),
                })
    res = pd.DataFrame(out)
    res = res.drop_duplicates(["gid", "team", "pid"])
    res.to_parquet(path, index=False)
    return res


# ---------------------------------------------------------------------------
# 2. 2026 pregame ESPN injury snapshots (latest before kickoff only)
# ---------------------------------------------------------------------------
def build_injury_pregame(panel26):
    """Return 2026 panel rows with co-RB Out/Doubtful from latest pregame snapshot."""
    snaps = {}
    files = [f for f in sorted(glob.glob(INJ_GLOB)) if not f.endswith(".receipt.json")]
    for fn in files:
        try:
            j = json.load(open(fn))
        except Exception:
            continue
        ts = pd.to_datetime(j.get("timestamp"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        rows = []
        for tm in j.get("injuries", []):
            abbr = FULL_TEAM_ABBR.get(tm.get("displayName"))
            for inj in tm.get("injuries", []):
                ath = inj.get("athlete") or {}
                nm = ath.get("displayName")
                if not nm:
                    continue
                rows.append((abbr, normname(nm), inj.get("status")))
        snaps[ts] = pd.DataFrame(rows, columns=["team", "nname", "status"])
    snap_ts = sorted(snaps.keys())
    out = (panel26[["gid", "team", "pid", "co_rb_name", "co_rb_prior_share",
                    "co_rb_absent_prev", "start_utc"]]
           .drop_duplicates(["gid", "team", "pid"]).reset_index(drop=True).copy())
    out["kickoff_utc"] = pd.to_datetime(out["start_utc"], utc=True, errors="coerce")
    out["snapshot_utc"] = None
    out["co_rb_report_status"] = None
    out["co_rb_out_report"] = 0
    for idx, r in out.iterrows():
        ko = r["kickoff_utc"]
        if pd.isna(ko):
            continue
        prior = [t for t in snap_ts if t < ko]
        if not prior:
            continue
        ts = prior[-1]
        out.at[idx, "snapshot_utc"] = str(ts)
        nm = normname(r["co_rb_name"]) if r["co_rb_name"] else ""
        df_s = snaps[ts]
        hit = df_s[(df_s["team"] == r["team"]) & (df_s["nname"] == nm)]
        if len(hit):
            st = hit["status"].iloc[-1]
            out.at[idx, "co_rb_report_status"] = st
            if str(st) in ("Out", "Doubtful"):
                out.at[idx, "co_rb_out_report"] = 1
    return out[["gid", "team", "pid", "snapshot_utc", "co_rb_report_status",
                "co_rb_out_report"]]


# ---------------------------------------------------------------------------
# 3. Assemble study panel from FBQ-825 causal panel (shared derived input)
# ---------------------------------------------------------------------------
def build_panel():
    path = os.path.join(WORK, "panel826.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    fallback = not os.path.exists(PANEL_825)
    if fallback:
        raise RuntimeError("fbq825_work/panel.parquet missing; cannot assemble panel")
    p = pd.read_parquet(PANEL_825)
    p = p[(p["market"] == "player_rush_yds") & (p["position"] == "RB")].copy()
    for c in ["gid", "pid", "team", "opponent", "player", "alt_dir"]:
        p[c] = p[c].astype(str)
    p["date"] = pd.to_datetime(p["date"], errors="coerce")
    p["slate_date"] = p["date"].dt.strftime("%Y-%m-%d")
    p["mmdd"] = p["date"].dt.strftime("%m-%d")
    p["start_utc"] = pd.to_datetime(p["start_utc"], utc=True, errors="coerce")
    # F3 uses ET-converted slate date from start_utc
    p["slate_date_et"] = p["start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    p["slate_date"] = np.where(p["nfl_season"] == 2026, p["slate_date_et"], p["slate_date"])
    p["actual"] = pd.to_numeric(p["actual"], errors="coerce")
    p["line"] = pd.to_numeric(p["line"], errors="coerce")
    p["market_p"] = pd.to_numeric(p["market_p"], errors="coerce")
    p["over_decimal"] = pd.to_numeric(p["over_decimal"], errors="coerce")
    p["yes_ask"] = pd.to_numeric(p["yes_ask"], errors="coerce")
    p["yes_bid"] = pd.to_numeric(p["yes_bid"], errors="coerce")
    p["kalshi_spread"] = pd.to_numeric(p["kalshi_spread"], errors="coerce")
    p["modal_line"] = pd.to_numeric(p["modal_line"], errors="coerce")
    is_book = p["nfl_season"].isin([2023, 2024, 2025])
    p["ask"] = np.where(is_book, 1.0 / p["over_decimal"].replace(0, np.nan), p["yes_ask"])
    p["spread"] = np.where(is_book, p["ask"] - p["market_p"], p["kalshi_spread"])
    p["offset"] = p["line"] - p["modal_line"]
    p["FAM_MAIN"] = (p["alt_dir"] == "main").astype(int)
    p["FAM_HIGH_ALT"] = (p["line"] >= 79.5).astype(int)
    p["FAM_EXT_ALT"] = (p["line"] >= 99.5).astype(int)
    p["FAM_MOD_ALT"] = ((p["alt_dir"] == "high") & p["offset"].between(5, 20)).astype(int)

    cf = build_committee_features()
    p = p.merge(cf, on=["gid", "team", "pid"], how="left")
    # spillover states (strictly pregame)
    p["co_rb_out_prev"] = ((p["co_rb_absent_prev"] == 1) &
                           (p["co_rb_prior_share"] >= 0.15)).astype(float)
    p["share_jump_prev"] = pd.to_numeric(p["rb_share_jump_prev"], errors="coerce")
    p["snap_jump_prev"] = pd.to_numeric(p["rb_snap_jump_prev"], errors="coerce")
    p["share_jump15"] = (p["share_jump_prev"] >= 0.15).astype(float)
    p["snap_jump15"] = (p["snap_jump_prev"] >= 0.15).astype(float)
    p["committee_known"] = p["rb_prior3_share"].notna().astype(int)
    p["any_spillover"] = np.where(
        p["committee_known"] == 1,
        ((p["co_rb_out_prev"] == 1) | (p["share_jump15"] == 1) | (p["snap_jump15"] == 1)).astype(float),
        np.nan)
    p["persist"] = np.where(p["committee_known"] == 1,
                            (p["co_rb_abs_streak"] >= 2).astype(float), np.nan)
    p["co_persist"] = ((p["co_rb_out_prev"] == 1) & (p["co_rb_abs_streak"] >= 2)).astype(float)
    # new candidate mechanism variable: vacated role size times light-box
    stacked = pd.to_numeric(p.get("tb_nfl_opp_stacked_box_rate"), errors="coerce")
    p["co_rb_vac_x_lightbox"] = p["co_rb_out_prev"] * (1.0 - stacked) * p["co_rb_prior_share"]
    p["co_rb_vac_x_avgbox"] = p["co_rb_out_prev"] * (5.0 - pd.to_numeric(
        p.get("tb_nfl_opp_avg_box"), errors="coerce"))
    p["pbp_light_x_role"] = p["rb_prior3_share"] * pd.to_numeric(
        p.get("pbp_light_att_share_prior"), errors="coerce")
    p["line_gap_prior5"] = p["modal_line"] - pd.to_numeric(
        p.get("rb_prior5_yds_pg"), errors="coerce")
    # settle 2026 Kalshi rows from nfl_week_2026 (week 16)
    w26 = pd.read_csv(os.path.join(ROOT, "data", "raw", "nfl_week_2026.csv"),
                      usecols=["season", "week", "season_type", "game_id", "player_id",
                               "player_display_name", "position", "carries",
                               "rushing_yards", "targets"], low_memory=False)
    w26 = w26[w26["season_type"] == "REG"]
    w26 = w26.rename(columns={"rushing_yards": "actual_2026", "carries": "carries_2026"})
    p = p.merge(w26[["game_id", "player_id", "actual_2026", "carries_2026"]],
                left_on=["gid", "pid"], right_on=["game_id", "player_id"], how="left")
    p["actual"] = np.where(p["nfl_season"] == 2026,
                           pd.to_numeric(p["actual_2026"], errors="coerce"), p["actual"])
    p = p.drop(columns=["game_id", "player_id", "actual_2026", "carries_2026"], errors="ignore")
    p["y"] = np.where(p["actual"].notna(), (p["actual"] > p["line"]).astype(float), np.nan)
    # 2026 only: ESPN pregame injury snapshots
    p["co_rb_out_report"] = np.nan
    p["co_rb_report_status"] = None
    p["injury_snapshot_utc"] = None
    p26 = p[p["nfl_season"] == 2026].copy()
    if len(p26):
        inj = build_injury_pregame(p26)
        p = p.merge(inj, on=["gid", "team", "pid"], how="left", suffixes=("", "_inj"))
        if "co_rb_out_report_inj" in p.columns:
            p["co_rb_out_report"] = p["co_rb_out_report_inj"]
            p = p.drop(columns=["co_rb_out_report_inj"])
        if "co_rb_report_status_inj" in p.columns:
            p["co_rb_report_status"] = p["co_rb_report_status_inj"]
            p = p.drop(columns=["co_rb_report_status_inj"])
        if "snapshot_utc" in p.columns:
            p["injury_snapshot_utc"] = p["snapshot_utc"]
            p = p.drop(columns=["snapshot_utc"])
        p["co_rb_out_report"] = pd.to_numeric(p["co_rb_out_report"], errors="coerce").fillna(0)
    else:
        p["co_rb_out_report"] = 0.0
    p.to_parquet(path, index=False)
    return p


# ---------------------------------------------------------------------------
# 4. Models and metrics
# ---------------------------------------------------------------------------
SPILL_FEATURES = [
    "any_spillover", "co_rb_out_prev", "co_rb_prior_share", "rb_share_jump_prev",
    "rb_snap_jump_prev", "co_rb_abs_streak", "backfield_hhi_prior3",
    "rb_prior3_share", "rb_prior3_carries_pg", "co_rb_vac_x_lightbox",
]
DISCOVERY_CANDS = [
    "backfield_hhi_prior3", "co_rb_vac_x_lightbox", "co_rb_abs_streak",
    "rb_share_jump_prev", "rb_snap_jump_prev", "co_rb_prior_share",
    "pbp_light_x_role", "line_gap_prior5",
]
FAMILIES = ["ALL", "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT"]
STATES = {
    "ST_ANY_SPILL": "any_spillover",
    "ST_CO_RB_OUT": "co_rb_out_prev",
    "ST_SHARE_JUMP": "share_jump15",
    "ST_SNAP_JUMP": "snap_jump15",
    "ST_PERSIST": "persist",
    "ST_CO_PERSIST": "co_persist",
}


def impute(df, cols, fit=None):
    X = df.reindex(columns=cols).apply(pd.to_numeric, errors="coerce")
    if fit is not None:
        med, mu, sd = fit
    else:
        med = X.median(axis=0).fillna(0.0)
        Xf = X.fillna(med).fillna(0.0)
        mu = np.array(Xf.mean(axis=0).to_numpy(float), dtype=float, copy=True)
        sd = np.array(Xf.std(axis=0).to_numpy(float), dtype=float, copy=True)
        sd[~np.isfinite(sd) | (sd < 1e-6)] = 1.0
        fit = (med, mu, sd)
    Z = (X.fillna(med).fillna(0.0).to_numpy(float) - mu) / sd
    return np.nan_to_num(Z, nan=0.0, posinf=0.0, neginf=0.0), fit


def enforce_monotone(df, p):
    p = np.asarray(p, dtype=float).copy()
    out = df[["gid", "pid", "line"]].reset_index(drop=True).copy()
    out["_p"] = p
    out["_i"] = np.arange(len(out))
    out = out.sort_values(["gid", "pid", "line", "_i"])
    vals = np.array(out["_p"].to_numpy(float), dtype=float, copy=True)
    for _, idx in out.groupby(["gid", "pid"], sort=False).indices.items():
        vals[idx] = np.minimum.accumulate(vals[idx])
    out["_p"] = vals
    return out.sort_values("_i")["_p"].to_numpy(float)


def fit_spill_model(train, test, cols=SPILL_FEATURES, C=1.0):
    from sklearn.linear_model import LogisticRegression
    lv_tr = logit(train["market_p"].to_numpy(float))
    lv_te = logit(test["market_p"].to_numpy(float))
    Xtr, fit = impute(train, cols, fit=None)
    Xte, _ = impute(test, cols, fit=fit)
    A = np.column_stack([lv_tr, Xtr])
    B = np.column_stack([lv_te, Xte])
    y = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(A).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(A[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(B))[:, 1]
    return np.clip(enforce_monotone(test, p), 1e-4, 1 - 1e-4), clf


def fit_univariate_anchor(train, test, cand):
    from sklearn.linear_model import LogisticRegression
    Xtr, fit = impute(train, [cand], fit=None)
    Xte, _ = impute(test, [cand], fit=fit)
    A = np.column_stack([logit(train["market_p"].to_numpy(float)), Xtr[:, 0]])
    B = np.column_stack([logit(test["market_p"].to_numpy(float)), Xte[:, 0]])
    y = pd.to_numeric(train["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(A).all(axis=1) & np.isfinite(y)
    clf = LogisticRegression(C=10.0, max_iter=1000, solver="lbfgs")
    clf.fit(A[ok], y[ok])
    p = clf.predict_proba(np.nan_to_num(B))[:, 1]
    return np.clip(enforce_monotone(test, p), 1e-4, 1 - 1e-4), float(clf.coef_[0, 1])


def tail_calibration(sub, p_model):
    p = np.asarray(p_model, float)
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) < 10:
        return {}
    hi = p >= np.quantile(p, 0.80)
    slope = None
    if hi.sum() >= 10 and np.std(p[hi]) > 1e-6:
        slope = float(np.cov(p[hi], y[hi])[0, 1] / np.var(p[hi]))
    return {
        "slope_top20pct": slope,
        "calib_ratio_all": float(y.mean() / max(p.mean(), 1e-6)),
        "calib_ratio_top20pct": float(y[hi].mean() / max(p[hi].mean(), 1e-6)) if hi.any() else None,
        "calib_gap_top20pct": float((p[hi] - y[hi]).mean()) if hi.any() else None,
    }


def eval_cell(sub, p_model, fold, model_name, family, ask_col="ask"):
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(sub["market_p"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub[ask_col], errors="coerce").to_numpy(float)
    p = np.asarray(p_model, float)
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(p) & np.isfinite(ask) & (ask > 0)
    y, mkt, p, ask = y[ok], mkt[ok], p[ok], ask[ok]
    s = sub.iloc[np.where(ok)[0]]
    if len(y) < 2:
        return None
    db = (p - y) ** 2 - (mkt - y) ** 2
    dl = (-(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))
          + (y * np.log(np.clip(mkt, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - mkt, 1e-6, 1))))
    gid = s["gid"].astype(str).to_numpy()
    date = s["slate_date"].astype(str).to_numpy()
    bg = boot_mean(db, gid, seed=SEED + 11)
    bd = boot_mean(db, date, seed=SEED + 12)
    lg = boot_mean(dl, gid, seed=SEED + 13)
    ld = boot_mean(dl, date, seed=SEED + 14)
    fee = fee1(ask)
    cap = ask + fee
    roi_all = float(np.sum(y - cap) / max(np.sum(cap), 1e-12))
    sel = np.isfinite(ask) & (p >= cap)
    roi_sel = None
    roi_sel_ci = [None, None]
    roi_sel_date_ci = [None, None]
    roi_sel_p = None
    n_sel = int(sel.sum())
    if n_sel >= 2:
        br = boot_ratio((y - cap)[sel], cap[sel], gid[sel], seed=SEED + 21)
        roi_sel = br["val"]
        roi_sel_ci = br["ci95"]
        roi_sel_p = br["p_le0"]
        brd = boot_ratio((y - cap)[sel], cap[sel], date[sel], seed=SEED + 22)
        roi_sel_date_ci = brd["ci95"]
    tc = tail_calibration(s, p)
    return {
        "fold": fold, "model": model_name, "family": family,
        "n": int(len(y)), "player_games": int(s.groupby(["gid", "pid"]).ngroups),
        "games": int(s["gid"].nunique()), "et_dates": int(s["slate_date"].nunique()),
        "hit_rate": float(y.mean()),
        "mean_market_p": float(mkt.mean()),
        "mean_ask": float(ask.mean()) if np.isfinite(ask).any() else None,
        "mean_yes_price": float(mkt.mean()),
        "hit_minus_market": float(y.mean() - mkt.mean()),
        "hit_minus_ask": float(y.mean() - ask.mean()),
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": roi_all,
        "profit_all_dollars": float(np.sum(y - cap)),
        "staked_all_dollars": float(np.sum(cap)),
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_sel_ci, "roi_selected_ci_date": roi_sel_date_ci,
        "roi_selected_p_gid": roi_sel_p,
        "brier_market": brier(mkt, y), "brier_model": brier(p, y),
        "logloss_market": logloss(mkt, y), "logloss_model": logloss(p, y),
        "ece_model": ece10(p, y), "ece_market": ece10(mkt, y),
        "dBrier": bg["val"], "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["val"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_ci_date": ld["ci95"],
        "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        **tc,
    }


def placebo_cell_mask(te, pm, target_mask, seed=SEED + 99):
    """Price-matched placebo: same ask band, rows outside the target mask."""
    target_mask = np.asarray(target_mask, bool)
    base_mask = ~target_mask
    if target_mask.sum() < 10 or base_mask.sum() < 50:
        return None
    ask = pd.to_numeric(te["ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(te["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(te["market_p"], errors="coerce").to_numpy(float)
    bins = np.linspace(0, 1, 21)
    tb = np.clip(np.digitize(ask[target_mask], bins) - 1, 0, 19)
    bb = np.clip(np.digitize(ask[base_mask], bins) - 1, 0, 19)
    base_idx = np.where(base_mask)[0]
    rng = np.random.default_rng(seed)
    picks = []
    for b in np.unique(tb):
        need = int((tb == b).sum())
        pool_local = np.where(bb == b)[0]
        if len(pool_local) == 0:
            continue
        picks.append(base_idx[rng.choice(pool_local, size=need, replace=True)])
    if not picks:
        return None
    idx = np.concatenate(picks)
    yy = y[idx]
    mm = mkt[idx]
    aa = ask[idx]
    pp = pm[idx]
    ok = np.isfinite(yy) & np.isfinite(mm) & np.isfinite(pp) & np.isfinite(aa)
    yy, mm, pp, aa = yy[ok], mm[ok], pp[ok], aa[ok]
    if len(yy) < 2:
        return None
    db = (pp - yy) ** 2 - (mm - yy) ** 2
    dl = (-(yy * np.log(np.clip(pp, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - pp, 1e-6, 1)))
          + (yy * np.log(np.clip(mm, 1e-6, 1)) + (1 - yy) * np.log(np.clip(1 - mm, 1e-6, 1))))
    fee = fee1(aa)
    cap = aa + fee
    return {
        "n": int(len(yy)),
        "dBrier_placebo": float(db.mean()),
        "dLogLoss_placebo": float(dl.mean()),
        "roi_post_fee_all_placebo": float(np.sum(yy - cap) / max(np.sum(cap), 1e-12)),
        "hit_rate_placebo": float(yy.mean()),
        "mean_ask_placebo": float(aa.mean()),
    }


def market_implied_tail(b):
    """Empirical vs market-ladder-implied P(>=80)/P(>=100) and skew on player-games."""
    if len(b) == 0:
        return {}
    pg_rows = []
    for (gid, pid), s in b.groupby(["gid", "pid"]):
        s = s.sort_values("line")
        lines = s["line"].to_numpy(float)
        surv = pd.to_numeric(s["market_p"], errors="coerce").to_numpy(float)
        ok = np.isfinite(lines) & np.isfinite(surv)
        lines, surv = lines[ok], surv[ok]
        if len(lines) < 2:
            continue
        lg = np.r_[0.0, lines]
        p0 = np.r_[1.0, surv]
        p0 = np.minimum.accumulate(p0)
        mass = np.maximum(p0[:-1] - p0[1:], 0.0)
        mid = (lg[:-1] + lg[1:]) / 2.0
        pg_rows.append((mid, mass, surv, lines))
    out_act = (b.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"])
               ["actual"].dropna().to_numpy(float))
    a80 = float(np.mean(out_act >= 80)) if len(out_act) else None
    a100 = float(np.mean(out_act >= 100)) if len(out_act) else None
    base = {
        "player_games": int(len(out_act)),
        "empirical_skew": float(skew(out_act, bias=False)) if len(out_act) > 2 else None,
        "empirical_P_ge80": a80, "empirical_P_ge100": a100,
        "market_implied_skew": None, "market_implied_mean": None, "market_implied_sd": None,
        "market_implied_P_ge80": None, "market_implied_P_ge100": None,
        "exceedance_ratio_80": None, "exceedance_ratio_100": None,
    }
    if not pg_rows:
        return base
    all_mid = np.concatenate([r[0] for r in pg_rows])
    all_mass = np.concatenate([r[1] for r in pg_rows])
    mu = float(np.sum(all_mid * all_mass) / max(np.sum(all_mass), 1e-9))
    sd = float(np.sqrt(np.sum((all_mid - mu) ** 2 * all_mass) / max(np.sum(all_mass), 1e-9)))
    sk = float(np.sum(((all_mid - mu) / max(sd, 1e-9)) ** 3 * all_mass) / max(np.sum(all_mass), 1e-9))
    imp80, imp100 = [], []
    for _, _, surv, lines in pg_rows:
        imp80.append(float(np.interp(79.5, lines, surv)) if lines[0] <= 79.5 <= lines[-1] else np.nan)
        imp100.append(float(np.interp(99.5, lines, surv)) if lines[0] <= 99.5 <= lines[-1] else np.nan)
    m80 = float(np.nanmean(imp80)) if np.isfinite(imp80).any() else None
    m100 = float(np.nanmean(imp100)) if np.isfinite(imp100).any() else None
    base.update({
        "market_implied_skew": sk, "market_implied_mean": mu, "market_implied_sd": sd,
        "market_implied_P_ge80": m80, "market_implied_P_ge100": m100,
        "exceedance_ratio_80": float(a80 / m80) if (a80 is not None and m80 and m80 > 0) else None,
        "exceedance_ratio_100": float(a100 / m100) if (a100 is not None and m100 and m100 > 0) else None,
    })
    return base


def outcome_distribution(pg, mask_col=None, mask=None):
    if mask is not None:
        s = pg[mask]
    else:
        s = pg
    if len(s) < 2:
        return None
    a = s["actual"].dropna().to_numpy(float)
    if len(a) < 2:
        return None
    return {
        "player_games": int(len(a)),
        "mean_yds": float(np.mean(a)),
        "sd_yds": float(np.std(a, ddof=1)),
        "skew": float(skew(a, bias=False)) if len(a) > 2 else None,
        "P_ge80": float(np.mean(a >= 80)),
        "P_ge100": float(np.mean(a >= 100)),
        "P_ge_line_main": float(s["y_main"].mean()) if "y_main" in s.columns else None,
        "mean_modal_line": float(s["modal_line"].mean()),
        "mean_prior5_yds": float(s["rb_prior5_yds_pg"].mean()) if "rb_prior5_yds_pg" in s.columns else None,
        "line_minus_prior5_yds": float((s["modal_line"] - s["rb_prior5_yds_pg"]).mean())
        if "rb_prior5_yds_pg" in s.columns else None,
    }


def audit_coverage():
    out = {}
    con = duckdb.connect()
    qlog = QLOG_GLOB.replace("'", "''")
    try:
        tot = con.execute(f"SELECT count(*), count(distinct ticker) FROM read_parquet('{qlog}')").fetchone()
        bs = con.execute(
            f"SELECT series, count(*) rows FROM read_parquet('{qlog}') GROUP BY 1 ORDER BY 2 DESC").fetchdf()
        et = con.execute(
            f"""SELECT strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)),'%Y-%m-%d') d,
                       count(distinct ticker) legs
                FROM read_parquet('{qlog}') WHERE game_start_utc IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchdf()
        out["quote_time_log"] = {
            "rows": int(tot[0]), "unique_legs": int(tot[1]), "et_dates": int(len(et)),
            "nfl_prop_series": [str(s) for s in bs["series"]
                                if str(s).startswith("KXNFL") and str(s) not in
                                ("KXNFLGAME", "KXNFLSPREAD", "KXNFLTOTAL")],
            "nfl_prop_rows": int(bs.loc[bs["series"].astype(str).str.startswith("KXNFLRSHYDS"), "rows"].sum()),
        }
    except Exception as e:
        out["quote_time_log"] = {"error": f"{type(e).__name__}: {e}"}
    con.close()
    nres, kxnfl = 0, 0
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH) as fh:
            for line in fh:
                nres += 1
                if "KXNFL" in line[:80]:
                    kxnfl += 1
    out["results_jsonl"] = {"rows": nres, "kxnfl_rows": kxnfl}
    return out


# ---------------------------------------------------------------------------
# 5. Main
# ---------------------------------------------------------------------------
def main():
    os.makedirs(WORK, exist_ok=True)
    res = {"study": "FBQ-826", "generated_utc": datetime.now(timezone.utc).isoformat()}
    log("loading / building panel")
    p = build_panel()
    res["coverage"] = audit_coverage()

    b_all = p[p["nfl_season"].isin([2023, 2024, 2025])].copy()
    base = (b_all["actual"].notna() & (b_all["ask"] > 0)
            & b_all["market_p"].between(1e-6, 1 - 1e-6) & (b_all["line"] > 0))
    tight = base & (b_all["spread"] <= SPREAD_MAX) & (~b_all["mmdd"].isin(BAD_MMDD))
    b = b_all[tight].copy().sort_values(["date", "gid", "pid", "line"]).reset_index(drop=True)
    b["y"] = (b["actual"] > b["line"]).astype(float)
    log(f"book RB tight panel rows={len(b)} pg={b.groupby(['gid','pid']).ngroups}")

    # coverage block
    pg_b = b.sort_values(["date", "gid", "pid"]).drop_duplicates(["gid", "pid"]).copy()
    pg_b["y_main"] = (pg_b["modal_line"].notna()).astype(float)
    main_rows = b[b["FAM_MAIN"] == 1].drop_duplicates(["gid", "pid"])
    pg_b = pg_b.merge(main_rows[["gid", "pid", "line"]].rename(columns={"line": "main_line"}),
                      on=["gid", "pid"], how="left")
    pg_b["y_main"] = (pg_b["actual"] > pg_b["main_line"]).astype(float)
    res["coverage"]["historical_rb_panel"] = {
        "rows_base_valid": int(base.sum()),
        "rows_tight_nov2829_excl": int(len(b)),
        "player_games": int(pg_b.shape[0]),
        "games": int(b["gid"].nunique()),
        "et_dates": int(b["slate_date"].nunique()),
        "by_season_rows": {str(k): int(v) for k, v in b.groupby("nfl_season").size().items()},
        "by_season_pg": {str(k): int(v) for k, v in
                         b.groupby("nfl_season").apply(lambda d: d.groupby(["gid", "pid"]).ngroups).items()},
        "translated_main_fair_used": 0,
        "overround_mean": float((1 / b["over_decimal"] + 1 / b["under_decimal"] - 1).mean()),
        "spread_le_005_mean": float(b["spread"].mean()),
        "families": {f: int(b[f].sum()) for f in ["FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_EXT_ALT"]},
        "families_pg": {f: int(b[b[f] == 1].groupby(["gid", "pid"]).ngroups)
                        for f in ["FAM_MAIN", "FAM_MOD_ALT", "FAM_HIGH_ALT", "FAM_EXT_ALT"]},
        "state_rows_2023_2025": {
            "committee_known": int((b["committee_known"] == 1).sum()),
            "any_spillover": int((b["any_spillover"] == 1).sum()),
            "co_rb_out_prev": int((b["co_rb_out_prev"] == 1).sum()),
            "share_jump15": int((b["share_jump15"] == 1).sum()),
            "snap_jump15": int((b["snap_jump15"] == 1).sum()),
            "persist": int((b["persist"] == 1).sum()),
            "co_persist": int((b["co_persist"] == 1).sum()),
        },
        "state_pg_2023_2025": {
            "committee_known": int(pg_b["committee_known"].sum()),
            "any_spillover": int((pg_b["any_spillover"] == 1).sum()),
            "co_rb_out_prev": int((pg_b["co_rb_out_prev"] == 1).sum()),
            "share_jump15": int((pg_b["share_jump15"] == 1).sum()),
            "snap_jump15": int((pg_b["snap_jump15"] == 1).sum()),
            "persist": int((pg_b["persist"] == 1).sum()),
        },
    }
    log(f"states on rows: any={int((b['any_spillover']==1).sum())} co_out={int((b['co_rb_out_prev']==1).sum())} "
        f"jump={int((b['share_jump15']==1).sum())} snapjump={int((b['snap_jump15']==1).sum())} "
        f"persist={int((b['persist']==1).sum())}")

    # Outcome distributions and line movement (player-games)
    od = {"definition": "player-games (gid,pid) from 2023-25 tight real-vig RB rush panel; states strictly pregame"}
    states_pg = {
        "ALL": pg_b["committee_known"] == 1,
        "CO_RB_OUT_PREV": pg_b["co_rb_out_prev"] == 1,
        "SHARE_JUMP15": pg_b["share_jump15"] == 1,
        "SNAP_JUMP15": pg_b["snap_jump15"] == 1,
        "ANY_SPILLOVER": pg_b["any_spillover"] == 1,
        "PERSIST": pg_b["persist"] == 1,
        "CO_PERSIST": pg_b["co_persist"] == 1,
    }
    od["spillover"] = {k: outcome_distribution(pg_b[pg_b["committee_known"] == 1], mask=v)
                       for k, v in states_pg.items() if k != "ALL"}
    od["non_spillover"] = outcome_distribution(pg_b[pg_b["committee_known"] == 1],
                                               mask=(pg_b["committee_known"] == 1) & (pg_b["any_spillover"] == 0))
    od["pooled_committee_known"] = outcome_distribution(pg_b[pg_b["committee_known"] == 1])
    # line movement test: modal line relative to trailing 5-game rush yards
    lm = {"definition": "modal (main) rushing line minus trailing 5-game rushing yards (prior team games), player-games 2023-25"}
    ns_mask = (pg_b["committee_known"] == 1) & (pg_b["any_spillover"] == 0)
    states_lm = dict(states_pg)
    states_lm["NON_SPILLOVER"] = ns_mask
    for k, v in states_lm.items():
        s = pg_b[v] if k != "ALL" else pg_b[pg_b["committee_known"] == 1]
        if len(s) < 2:
            continue
        gap = (s["modal_line"] - s["rb_prior5_yds_pg"]).dropna().to_numpy(float)
        bm = boot_mean(gap, s.loc[s["rb_prior5_yds_pg"].notna(), "gid"].astype(str).to_numpy(),
                       seed=SEED + 31)
        lm[k] = {"n": int(len(gap)), "mean_line_minus_prior5": bm["val"],
                 "ci95_gid": bm["ci95"],
                 "mean_line": float(s["modal_line"].mean()),
                 "mean_prior5": float(s["rb_prior5_yds_pg"].mean())}
    res["outcome_distributions"] = od
    res["line_movement"] = lm
    # market-implied vs empirical tail by state (rows with ladders)
    tail_by_state = {}
    for k, v in states_pg.items():
        if k == "ALL":
            continue
        sub = b[b["gid"].isin(pg_b.loc[v, "gid"]) & b["pid"].isin(pg_b.loc[v, "pid"])]
        sub = sub.merge(pg_b.loc[v, ["gid", "pid"]].assign(_keep=1), on=["gid", "pid"], how="inner")
        tail_by_state[k] = market_implied_tail(sub)
    res["tail_accounting_by_state"] = tail_by_state
    res["tail_accounting_market"] = market_implied_tail(b)

    # -----------------------------------------------------------------------
    # Walk-forward folds F1/F2
    # -----------------------------------------------------------------------
    folds = [("F1", [2023], 2024), ("F2", [2023, 2024], 2025)]
    preds = []
    cells = []
    formal = []
    placebos = []
    rung_accounting = []
    for fold, tr_yrs, te_yr in folds:
        tr = b[b["nfl_season"].isin(tr_yrs)].reset_index(drop=True)
        te = b[b["nfl_season"] == te_yr].reset_index(drop=True)
        tr_max, te_min = tr["date"].max(), te["date"].min()
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        assert tr_max < te_min and overlap == 0
        res.setdefault("split_checks", {})[fold] = {
            "train_rows": len(tr), "test_rows": len(te), "gid_overlap": overlap,
            "train_max": str(tr_max), "test_min": str(te_min),
        }
        log(f"{fold}: train={len(tr)} test={len(te)} overlap={overlap}")
        p_sp, spill_clf = fit_spill_model(tr, te)
        res.setdefault("spill_model_coefs", {})[fold] = {
            c: float(v) for c, v in zip(["logit_market"] + SPILL_FEATURES, spill_clf.coef_[0])}
        # baseline and model cells on families
        te["p_model"] = p_sp
        for fam in FAMILIES:
            fmask = np.ones(len(te), bool) if fam == "ALL" else (te[fam].to_numpy() == 1)
            if fmask.sum() < 2:
                continue
            sub = te[fmask]
            rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), fold, "B1_MARKET_CLOSE", fam)
            if rec_b:
                cells.append(rec_b)
                if fam in ("ALL", "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT"):
                    rec_b.update(market_implied_tail(sub))
                    rung_accounting.append(rec_b)
            rec_m = eval_cell(sub, p_sp[fmask], fold, "M_SPILL", fam)
            if rec_m:
                cells.append(rec_m)
                formal.append({"fold": fold, "model": "M_SPILL", "family": fam,
                               "metric": "dBrier", "p": rec_m["dBrier_p_gid"],
                               "ci": rec_m["dBrier_ci_gid"], "val": rec_m["dBrier"]})
                formal.append({"fold": fold, "model": "M_SPILL", "family": fam,
                               "metric": "dLogLoss", "p": rec_m["dLogLoss_p_gid"],
                               "ci": rec_m["dLogLoss_ci_gid"], "val": rec_m["dLogLoss"]})
                pl = placebo_cell_mask(te.reset_index(drop=True), p_sp, fmask)
                if pl:
                    placebos.append(dict(pl, fold=fold, model="M_SPILL", family=fam))
        # state subset cells (model + baseline descriptive)
        for st_name, st_col in STATES.items():
            smask = (te[st_col].to_numpy() == 1)
            if smask.sum() < 10:
                continue
            for fam in ["ALL", "FAM_MAIN", "FAM_HIGH_ALT"]:
                if fam == "ALL":
                    mask = smask
                else:
                    mask = smask & (te[fam].to_numpy() == 1)
                if mask.sum() < 10:
                    continue
                sub = te[mask]
                rec_m = eval_cell(sub, p_sp[mask], fold, "M_SPILL", f"{fam}_x_{st_name}")
                if rec_m:
                    cells.append(rec_m)
                    formal.append({"fold": fold, "model": "M_SPILL", "family": f"{fam}_x_{st_name}",
                                   "metric": "dBrier", "p": rec_m["dBrier_p_gid"],
                                   "ci": rec_m["dBrier_ci_gid"], "val": rec_m["dBrier"]})
                    formal.append({"fold": fold, "model": "M_SPILL", "family": f"{fam}_x_{st_name}",
                                   "metric": "dLogLoss", "p": rec_m["dLogLoss_p_gid"],
                                   "ci": rec_m["dLogLoss_ci_gid"], "val": rec_m["dLogLoss"]})
                rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), fold,
                                  "B1_MARKET_CLOSE", f"{fam}_x_{st_name}")
                if rec_b:
                    cells.append(rec_b)
                    rec_b.update(market_implied_tail(sub))
                    rung_accounting.append(rec_b)
                pl = placebo_cell_mask(te.reset_index(drop=True), p_sp, mask)
                if pl:
                    placebos.append(dict(pl, fold=fold, model="M_SPILL", family=f"{fam}_x_{st_name}"))
        # Feature discovery: univariate anchored candidates (walk-forward)
        for cand in DISCOVERY_CANDS:
            pcand, coef = fit_univariate_anchor(tr, te, cand)
            for fam in ["ALL", "FAM_HIGH_ALT"]:
                fmask = np.ones(len(te), bool) if fam == "ALL" else (te[fam].to_numpy() == 1)
                if fmask.sum() < 15:
                    continue
                rec = eval_cell(te[fmask], pcand[fmask], fold, "CAND_" + cand, fam)
                if rec is None:
                    continue
                rec["cand_coef"] = coef
                cells.append(rec)
                formal.append({"fold": fold, "model": "CAND_" + cand, "family": fam,
                               "metric": "dBrier", "p": rec["dBrier_p_gid"],
                               "ci": rec["dBrier_ci_gid"], "val": rec["dBrier"], "coef": coef})
                formal.append({"fold": fold, "model": "CAND_" + cand, "family": fam,
                               "metric": "dLogLoss", "p": rec["dLogLoss_p_gid"],
                               "ci": rec["dLogLoss_ci_gid"], "val": rec["dLogLoss"], "coef": coef})
                pl = placebo_cell_mask(te.reset_index(drop=True), pcand, fmask)
                if pl:
                    placebos.append(dict(pl, fold=fold, model="CAND_" + cand, family=fam))
                if fam == "FAM_HIGH_ALT":
                    rec.update(market_implied_tail(te[fmask]))
                    rung_accounting.append(rec)
        # OOS preds panel
        out = te[["date", "slate_date", "gid", "pid", "player", "line", "modal_line",
                  "alt_dir", "actual", "y", "ask", "market_p", "spread", "nfl_season",
                  "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT",
                  "committee_known", "any_spillover", "co_rb_out_prev", "share_jump15",
                  "co_rb_abs_streak", "persist", "co_persist"]].copy()
        out["fold"] = fold
        out["p_b1"] = out["market_p"]
        out["p_model"] = p_sp
        out["kalshi_mid"] = np.nan
        preds.append(out)

    # -----------------------------------------------------------------------
    # F3: Dec-2026 Kalshi zero-refit secondary check (settled games only)
    # -----------------------------------------------------------------------
    k = p[p["nfl_season"] == 2026].copy()
    k = k[(k["ask"] > 0) & (k["spread"] <= SPREAD_MAX) & k["y"].notna()].copy()
    k["co_rb_out_report"] = pd.to_numeric(k.get("co_rb_out_report"), errors="coerce").fillna(0)
    k["any_spillover_2026"] = np.where(
        k["committee_known"] == 1,
        ((k["any_spillover"] == 1) | (k["co_rb_out_report"] == 1)).astype(float), np.nan)
    if len(k):
        p_k_sp, spill_clf = fit_spill_model(b.reset_index(drop=True), k.reset_index(drop=True))
        k["p_model"] = p_k_sp
        k["p_b1"] = k["market_p"]
        k["fold"] = "F3_dec2026_kalshi"
        k["kalshi_mid"] = k["market_p"]
        kout = k[["date", "slate_date", "gid", "pid", "player", "line", "modal_line",
                  "alt_dir", "actual", "y", "ask", "market_p", "spread",
                  "FAM_MAIN", "FAM_HIGH_ALT", "FAM_EXT_ALT",
                  "committee_known", "any_spillover", "co_rb_out_prev", "share_jump15",
                  "co_rb_abs_streak", "persist", "co_persist", "co_rb_out_report",
                  "any_spillover_2026", "p_b1", "p_model", "kalshi_mid", "fold"]].copy()
        preds.append(kout)
        f3 = {}
        for fam in FAMILIES:
            fmask = np.ones(len(k), bool) if fam == "ALL" else (k[fam].to_numpy() == 1)
            if fmask.sum() < 2:
                continue
            sub = k[fmask]
            rec = eval_cell(sub, p_k_sp[fmask], "F3_dec2026_kalshi", "M_SPILL", fam)
            rec_b = eval_cell(sub, sub["market_p"].to_numpy(float), "F3_dec2026_kalshi",
                              "B1_KALSHI_MID", fam)
            f3[fam] = {"M_SPILL": rec, "B1_KALSHI_MID": rec_b}
        # 2026 spillover states with injury report (descriptive only)
        f3_states = {}
        for st_name, st_col in [("ST_ANY_2026", "any_spillover_2026"),
                                ("ST_CO_RB_REPORT_OUT", "co_rb_out_report"),
                                ("ST_CO_RB_OUT_PREV", "co_rb_out_prev")]:
            sm = (k[st_col].to_numpy() == 1)
            if sm.sum() >= 3:
                sub = k[sm]
                f3_states[st_name] = eval_cell(
                    sub, p_k_sp[sm], "F3_dec2026_kalshi", "M_SPILL", f"ALL_x_{st_name}")
        res["dec2026_kalshi_forward_shadow"] = {
            "rows_settled_non_dnp": int(len(k)),
            "player_games": int(k.groupby(["gid", "pid"]).ngroups),
            "games": int(k["gid"].nunique()),
            "et_dates": int(k["slate_date"].nunique()),
            "et_date_list": sorted(k["slate_date"].dropna().unique().tolist()),
            "all_dec2026_kalshi_rb_rows": int((p["nfl_season"] == 2026).sum()),
            "all_dec2026_kalshi_et_dates": int(p.loc[p["nfl_season"] == 2026, "slate_date"].nunique()),
            "kalshi_mid_gate_status": "INCONCLUSIVE (<15 ET dates)",
            "co_rb_out_report_rows": int((k["co_rb_out_report"] == 1).sum()),
            "any_spillover_2026_rows": int((k["any_spillover_2026"] == 1).sum()),
            "injury_snapshot_used_rows": int(k["injury_snapshot_utc"].notna().sum())
            if "injury_snapshot_utc" in k.columns else None,
            "cells": f3, "state_cells": f3_states,
        }
        log(f"F3 settled Kalshi rows={len(k)} pg={k.groupby(['gid','pid']).ngroups} "
            f"dates={k['slate_date'].nunique()}")
    else:
        res["dec2026_kalshi_forward_shadow"] = {"rows_settled_non_dnp": 0,
                                                "kalshi_mid_gate_status": "INCONCLUSIVE"}

    # Multiplicity
    q_bh = bh_adjust([f["p"] for f in formal])
    q_holm = holm_adjust([f["p"] for f in formal])
    for f, q1, q2 in zip(formal, q_bh, q_holm):
        f["q_BH"] = q1
        f["q_Holm"] = q2
    res["multiplicity"] = {
        "n_tests": len(formal),
        "n_BH_q_le_005": int(sum(f["q_BH"] <= 0.05 for f in formal)),
        "n_Holm_q_le_005": int(sum(f["q_Holm"] <= 0.05 for f in formal)),
    }

    # Taker fee-adjusted ROI at real asks + tail calibration summary
    hist_cells = [c for c in cells if c["fold"] in ("F1", "F2")]
    model_cells = [c for c in hist_cells if c["model"] == "M_SPILL"]
    sig_cal = [f for f in formal if f["model"] in ("M_SPILL",) and f["fold"] in ("F1", "F2")
               and f["q_BH"] <= 0.05 and f["ci"][0] is not None and f["ci"][0] > 0]
    roi_pass = [c for c in model_cells if c["n_selected"] >= 50
                and c["roi_post_fee_selected"] is not None
                and c["roi_selected_ci_gid"][0] is not None
                and c["roi_selected_ci_gid"][0] > 0
                and c["roi_selected_ci_date"][0] is not None
                and c["roi_selected_ci_date"][0] > 0]
    kalshi_gate = (res["dec2026_kalshi_forward_shadow"].get("et_dates", 0) >= 15)
    res["verdict"] = {
        "EDGE": bool(kalshi_gate and sig_cal and roi_pass),
        "DEPLOYABLE_FIX": bool(kalshi_gate and sig_cal),
        "label": "EDGE" if (kalshi_gate and sig_cal and roi_pass) else
                 ("DEPLOYABLE_FIX" if (kalshi_gate and sig_cal) else "NO EDGE"),
        "kalshi_mid_oos_gate": "INCONCLUSIVE / forward-shadow pending (<15 ET dates)",
        "significant_calibration_cells_bh": len(sig_cal),
        "positive_roi_cells_gate": len(roi_pass),
        "book_only_bh_signal_cells": int(sum(
            1 for f in formal if f["fold"] in ("F1", "F2") and f["q_BH"] <= 0.05
            and f["ci"][0] is not None and f["ci"][0] > 0)),
        "why_it_missed": (
            "Lines already move with the spillover: in co-RB-out states the modal rushing line "
            "sits about +11.5 yards above the player's trailing 5-game rushing average versus "
            "about -0.2 yards in non-spillover games, so the real-vig close already prices the "
            "carried role jump. Spillover-state model cells do not beat B1_market_close at BH "
            "q<=0.05; the F2 high-alt discovery signals (committee concentration and vacated-role "
            "x light-box) flip sign in F1, so they are not durable. Kalshi prop quotes cover 5 ET "
            "dates (2 settled, 15 player-games), so the Kalshi-mid OOS gate is INCONCLUSIVE."),
        "next_hypothesis": (
            "Test whether a carry-share + pregame injury-report model predicts the timing/size of "
            "line movement from the early-week line to the close (bet the stale early line), "
            "rather than trying to beat the closing real-vig consensus."),
    }

    # Maker fill-conditional diagnostic (Guardrail 3)
    try:
        spec = importlib.util.spec_from_file_location("fbq826_ms", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = pd.read_parquet(SHADOW_SIM)
        res["maker_diagnostic"] = {
            "ok": True, "shadow_rows": int(len(sh)),
            "nfl_rows": int((sh["sport"].astype(str) == "NFL").sum()) if "sport" in sh.columns else 0,
            "maker_roi_claim": False,
        }
    except Exception as e:
        res["maker_diagnostic"] = {"ok": False, "error": f"{type(e).__name__}: {e}",
                                   "maker_roi_claim": False}

    res["cells"] = cells
    res["rung_family_accounting"] = rung_accounting
    res["formal_tests"] = formal
    res["placebos"] = placebos
    res["feature_discovery"] = {
        "new_candidate_variables": {
            "backfield_hhi_prior3": "Herfindahl concentration of prior-3-game RB carry shares (weekly/snap local tables)",
            "co_rb_vac_x_lightbox": "co-RB absent-prev indicator x (1 - opponent stacked-box rate) x co-RB prior share",
            "co_rb_abs_streak": "consecutive prior games with co-RB at zero snaps and zero carries (persistence)",
            "rb_share_jump_prev": "prior-game carry share minus carry share in the 1-3 games before that game",
            "rb_snap_jump_prev": "prior-game snap share minus snap share in the 1-3 games before that game",
            "co_rb_prior_share": "co-RB prior-3-game carry share (size of vacated role)",
            "pbp_light_x_role": "prior-3 carry share x PBP light-box attempt share prior (scheme geometry; 2023-25)",
            "line_gap_prior5": "modal line minus prior-5-game rushing yards (market line anchoring / microstructure)",
        },
        "walk_forward_univariate_cells": [
            {k: c.get(k) for k in ("fold", "model", "family", "n", "hit_rate", "mean_market_p",
                                   "dBrier", "dBrier_ci_gid", "dLogLoss", "dLogLoss_ci_gid",
                                   "cand_coef")}
            for c in cells if c["model"].startswith("CAND_")],
    }
    res["artifacts"] = {"script": os.path.relpath(__file__, ROOT),
                        "json": os.path.relpath(safe_out(OUT_JSON), ROOT),
                        "md": os.path.relpath(safe_out(OUT_MD), ROOT),
                        "preds": os.path.relpath(OUT_PREDS, ROOT)}

    # On-disk outputs
    pred_df = pd.concat(preds, ignore_index=True)
    pred_df.to_csv(OUT_PREDS, index=False)
    json_path = safe_out(OUT_JSON)
    with open(json_path, "w") as f:
        json.dump(clean_json(res), f, indent=1)
    log(f"WROTE JSON {json_path} and preds rows={len(pred_df)}")
    render_md(res, safe_out(OUT_MD))
    append_master(res)
    # FBQ-667 / disk hygiene: keep raw preds only for EDGE / DEPLOYABLE FIX
    if res["verdict"]["label"] not in ("EDGE", "DEPLOYABLE_FIX"):
        if os.path.exists(OUT_PREDS):
            os.remove(OUT_PREDS)
            log("deleted _preds.csv per FBQ-667 hygiene (verdict not EDGE/DEPLOYABLE FIX)")
        res["artifacts"]["preds_retained"] = False
        res["artifacts"]["preds_note"] = "deleted per FBQ-667 hygiene (verdict not EDGE/DEPLOYABLE FIX)"
        with open(json_path, "w") as f:
            json.dump(clean_json(res), f, indent=1)
    log("DONE")


def render_md(res, md_path):
    v = res["verdict"]
    cov = res["coverage"]
    h = cov["historical_rb_panel"]
    lines = [
        "# FBQ-826: Right-tail ceiling YES T2 -- NFL RB committee and injury carry-spillover breakouts",
        "",
        "Research only. Zero live wiring; no bets/RFQs/API calls; no SQLite writes.",
        f"Generated: {res['generated_utc']}",
        "",
        f"**Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']})",
        "- Strongest counterargument first: injury news is public before kickoff and books move "
        "quickly; FBQ-542 (game-day inactive shocks) and prior usage-redistribution studies showed "
        "no durable edge, and spillover games are few. If lines already move with the news, the "
        "spillover gap versus the real-vig close should be near zero.",
        f"- Kalshi-mid OOS gate: {v['kalshi_mid_oos_gate']}; historical F1/F2 use real-vig book "
        "closes/ladders only; F3 Dec-2026 Kalshi is a zero-refit descriptive check.",
        "",
        "## 1. Coverage and guardrails",
        f"- `quote_time_log`: {cov['quote_time_log'].get('rows')} rows / "
        f"{cov['quote_time_log'].get('unique_legs')} legs / {cov['quote_time_log'].get('et_dates')} "
        f"ET dates; KXNFLRSHYDS rows={cov['quote_time_log'].get('nfl_prop_rows')}; NFL prop series="
        f"{cov['quote_time_log'].get('nfl_prop_series')}.",
        f"- `results.jsonl`: {cov['results_jsonl']['rows']} rows, KXNFL={cov['results_jsonl']['kxnfl_rows']}.",
        f"- RB book panel 2023-2025: base valid={h['rows_base_valid']}, tight spread<=0.05 & "
        f"Nov28-29 excl={h['rows_tight_nov2829_excl']} rows / {h['player_games']} player-games / "
        f"{h['games']} games / {h['et_dates']} ET dates; by season rows={h['by_season_rows']}.",
        f"- Rung families (rows): {h['families']}; player-games={h['families_pg']}; mean overround="
        f"{h['overround_mean']:.4f}; mean spread={h['spread_le_005_mean']:.4f}; "
        "translated_main_fair used=0.",
        f"- Pregame spillover states on 2023-25 rows: {h['state_rows_2023_2025']}; "
        f"player-games: {h['state_pg_2023_2025']}.",
        "- CoS-064 Guardrail 1: only real-vig book consensus closes/ladders (F1/F2) and real Kalshi "
        "YES asks (F3) used for ROI; exact ceil taker fee ceil(7*p*(1-p))/100; spread<=0.05; DNP "
        "excluded; zero synthetic translated_main_fair rows.",
        "- CoS-064 Guardrail 2: F3 slate dates converted from start_utc to America/New_York; "
        "Nov 28-29 excluded from fitting and scoring; quote_time_log + results.jsonl coverage above.",
        "- CoS-064 Guardrail 3: no maker-ROI claim (maker diagnostic below).",
        "- Paid-feed snapshots unused; every feature uses only strictly prior weekly/snap/PBP rows "
        "or dated pregame injury snapshots. 2026 has no PBP participation file; depth-chart rank "
        "is absent from the local weekly roster file, so promotion is proxied by snap/carry jumps.",
        "",
        "## 2. Spillover state definitions (strictly pregame)",
        "- Committee: team RBs ranked by prior-3-game carry share from local weekly + snap tables.",
        "- CO_RB_OUT_PREV: the team's other top RB (prior-3 carry share >= 15% before the previous "
        "game) recorded zero snaps and zero carries in the previous game.",
        "- SHARE_JUMP15 / SNAP_JUMP15: candidate's previous-game carry/snap share minus his "
        "1-3-game baseline before that game is >= +15 percentage points.",
        "- PERSIST: co-RB zero snaps and zero carries in each of the prior 2+ consecutive games.",
        "- 2026 only: co-RB listed Out/Doubtful in the latest ESPN injury snapshot strictly before "
        "kickoff (no 2023-25 injury timing data; target-game zero snaps used only as outcome "
        "descriptor, never as a feature).",
        "",
        "## 3. Outcome distributions and line movement (2023-25 player-games)",
        "| state | n pg | mean yds | sd | skew | P>=80 | P>=100 | mean line | mean prior5 yds | line - prior5 [gid CI] |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for k, val in res["outcome_distributions"]["spillover"].items():
        if not val:
            continue
        lm = res["line_movement"].get(k, {})
        ci = lm.get("ci95_gid", [None, None])
        ci_s = f"[{ci[0]:+.2f},{ci[1]:+.2f}]" if ci[0] is not None else "n/a"
        lines.append(
            f"| {k} | {val['player_games']} | {val['mean_yds']:.2f} | {val['sd_yds']:.2f} | "
            f"{(val['skew'] if val['skew'] is not None else float('nan')):.2f} | "
            f"{val['P_ge80']:.3f} | {val['P_ge100']:.3f} | "
            f"{val['mean_modal_line']:.2f} | {val['mean_prior5_yds']:.2f} | "
            f"{lm.get('mean_line_minus_prior5', float('nan')):+.2f} {ci_s} |")
    ns = res["outcome_distributions"].get("non_spillover")
    if ns:
        lmn = res["line_movement"].get("NON_SPILLOVER", {})
        lines.append(
            f"| NON_SPILL | {ns['player_games']} | {ns['mean_yds']:.2f} | {ns['sd_yds']:.2f} | "
            f"{(ns['skew'] if ns['skew'] is not None else float('nan')):.2f} | "
            f"{ns['P_ge80']:.3f} | {ns['P_ge100']:.3f} | "
            f"{ns['mean_modal_line']:.2f} | {ns['mean_prior5_yds']:.2f} | "
            f"{lmn.get('mean_line_minus_prior5', float('nan')):+.2f} |")
    lines += [
        "",
        "## 4. Rung-family right-tail accounting (pooled baseline + model cells)",
        "| fold | model | family | n | pg | games | dates | hit | mean mkt | mean ask | hit-ask | fee | ROI all | profit $ | staked $ | Brier mkt | LL mkt | tail slope | skew emp/mkt | ex80 | ex100 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|",
    ]
    for c in res["rung_family_accounting"]:
        def _f(x, nd=2):
            return "n/a" if x is None else f"{x:.{nd}f}"
        lines.append(
            f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['player_games']} | "
            f"{c['games']} | {c['et_dates']} | {c['hit_rate']:.4f} | {c['mean_market_p']:.4f} | "
            f"{c['mean_ask']:.4f} | {c['hit_minus_ask']:+.4f} | {c['mean_taker_fee']:.4f} | "
            f"{c['roi_post_fee_all']*100:+.2f}% | {c['profit_all_dollars']:+.2f} | "
            f"{c['staked_all_dollars']:.2f} | {c['brier_market']:.5f} | {c['logloss_market']:.5f} | "
            f"{_f(c.get('slope_top20pct'), 3)} | {_f(c.get('empirical_skew'))}/"
            f"{_f(c.get('market_implied_skew'))} | {_f(c.get('exceedance_ratio_80'))} | "
            f"{_f(c.get('exceedance_ratio_100'))} |")
    lines += [
        "",
        "## 5. Walk-forward OOS cells (M_SPILL and discovery candidates vs B1)",
        "| fold | model | family | n | hit | mean ask | hit-ask | ROI all | n sel | ROI sel [gid CI] | dBrier [gid CI] | qBH | dLogLoss [gid CI] | qBH | calib ratio top20 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|---:|",
    ]
    fmap = {(f["fold"], f["model"], f["family"], f["metric"]): f["q_BH"] for f in res["formal_tests"]}
    for c in res["cells"]:
        if c["model"] in ("B1_MARKET_CLOSE", "B1_KALSHI_MID"):
            continue
        if not (c["family"] in FAMILIES or "_x_" in c["family"]):
            continue
        qb = fmap.get((c["fold"], c["model"], c["family"], "dBrier"), 1.0)
        ql = fmap.get((c["fold"], c["model"], c["family"], "dLogLoss"), 1.0)
        rs = "n/a" if c["roi_post_fee_selected"] is None else (
            f"{c['roi_post_fee_selected']*100:+.2f}% "
            f"[{c['roi_selected_ci_gid'][0]*100:+.2f}%,{c['roi_selected_ci_gid'][1]*100:+.2f}%]"
            if c["roi_selected_ci_gid"][0] is not None else f"{c['roi_post_fee_selected']*100:+.2f}%")
        cr = c.get("calib_ratio_top20pct")
        def _ci(ci):
            if ci is None or ci[0] is None or ci[1] is None:
                return "n/a"
            return f"[{ci[0]:+.5f},{ci[1]:+.5f}]"
        lines.append(
            f"| {c['fold']} | {c['model']} | {c['family']} | {c['n']} | {c['hit_rate']:.4f} | "
            f"{c['mean_ask']:.4f} | {c['hit_minus_ask']:+.4f} | {c['roi_post_fee_all']*100:+.2f}% | "
            f"{c['n_selected']} | {rs} | {c['dBrier']:+.5f} "
            f"{_ci(c['dBrier_ci_gid'])} | {qb:.3f} | "
            f"{c['dLogLoss']:+.5f} {_ci(c['dLogLoss_ci_gid'])} | "
            f"{ql:.3f} | {(f'{cr:.3f}' if cr is not None else 'n/a')} |")
    lines += [
        "",
        "### Price-matched placebo cells",
        "| fold | model | family | n | dBrier placebo | dLogLoss placebo | ROI all placebo | hit placebo |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    for pl in res["placebos"]:
        lines.append(
            f"| {pl['fold']} | {pl['model']} | {pl['family']} | {pl['n']} | "
            f"{pl['dBrier_placebo']:+.5f} | {pl['dLogLoss_placebo']:+.5f} | "
            f"{pl['roi_post_fee_all_placebo']*100:+.2f}% | {pl['hit_rate_placebo']:.4f} |")
    ta = res.get("tail_accounting_market", {})
    lines += [
        "",
        "## 6. Tail shape vs market-implied ladder",
        f"- Pooled 2023-25: empirical skew={ta.get('empirical_skew')} vs market-implied="
        f"{ta.get('market_implied_skew')}; P>=80 empirical={ta.get('empirical_P_ge80')} vs market="
        f"{ta.get('market_implied_P_ge80')} (ratio={ta.get('exceedance_ratio_80')}); P>=100 "
        f"empirical={ta.get('empirical_P_ge100')} vs market={ta.get('market_implied_P_ge100')} "
        f"(ratio={ta.get('exceedance_ratio_100')}).",
        "- Parent-study benchmark: FBQ-825 (right-tail T1, skew-mixture anchored model) also "
        "returned NO EDGE; its F2 high-alt (>=79.5) mixture cell had dBrier=-0.0244 due to the "
        "2025 high-line cohort underperforming its ~0.50 real-vig prices, while its anchored "
        "model lost (dBrier=+0.0432, dLogLoss=+0.0886). FBQ-826 spillover cells do not improve "
        "on that and discovery gains are F2-only and book-only.",
        "- Line-movement counterargument confirmed: modal lines sit far above trailing usage in "
        "spillover states (see Section 3), so books already adjust for the role jump.",
        "",
        "## 7. Multiplicity, F3 Kalshi and verdict",
        f"- Formal tests={res['multiplicity']['n_tests']}, BH q<=0.05={res['multiplicity']['n_BH_q_le_005']}, "
        f"Holm q<=0.05={res['multiplicity']['n_Holm_q_le_005']}; significant M_SPILL calibration "
        f"cells={v['significant_calibration_cells_bh']}; positive ROI cells with n>=50 and both "
        f"gid/date CI lower>0={v['positive_roi_cells_gate']}.",
        f"- Dec-2026 Kalshi shadow: settled rows={res.get('dec2026_kalshi_forward_shadow', {}).get('rows_settled_non_dnp')}, "
        f"player-games={res.get('dec2026_kalshi_forward_shadow', {}).get('player_games')}, "
        f"games={res.get('dec2026_kalshi_forward_shadow', {}).get('games')}, "
        f"settled ET dates={res.get('dec2026_kalshi_forward_shadow', {}).get('et_date_list')} of "
        f"{res.get('dec2026_kalshi_forward_shadow', {}).get('all_dec2026_kalshi_et_dates')} covered dates; "
        f"co-RB report Out/Doubtful rows={res.get('dec2026_kalshi_forward_shadow', {}).get('co_rb_out_report_rows')}; "
        f"gate={res.get('dec2026_kalshi_forward_shadow', {}).get('kalshi_mid_gate_status')}.",
        "| F3 family | model | n | hit | mean Kalshi mid | mean ask | dBrier | dLogLoss | ROI all |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for fam, cm in (res.get("dec2026_kalshi_forward_shadow", {}).get("cells") or {}).items():
        for mn, r in cm.items():
            if r:
                lines.append(
                    f"| {fam} | {mn} | {r['n']} | {r['hit_rate']:.3f} | {r['mean_market_p']:.3f} | "
                    f"{r['mean_ask']:.3f} | {r['dBrier']:+.5f} | {r['dLogLoss']:+.5f} | "
                    f"{r['roi_post_fee_all']*100:+.2f}% |")
    lines += [
        f"- Maker diagnostic: {res.get('maker_diagnostic')}",
        f"- Why it missed: {v.get('why_it_missed')}",
        f"- Next hypothesis: {v.get('next_hypothesis')}",
        "",
        "## 8. Guardrails summary",
        "- No git commit/push; no secrets; no database writes; no live models/recorders/port 8787 touched.",
        "- FBQ-667 hygiene: raw OOS prediction panel removed because verdict is not EDGE/DEPLOYABLE FIX.",
    ]
    with open(md_path, "w") as f:
        f.write("\n".join(lines) + "\n")


def append_master(res):
    if os.path.exists(MASTER):
        with open(MASTER, "r", errors="ignore") as f:
            if "<!-- FBQ-826 verified summary -->" in f.read():
                log("MASTER_FINDINGS already has FBQ-826 summary; skip duplicate append")
                return
    before = os.path.getsize(MASTER)
    v = res["verdict"]
    h = res["coverage"]["historical_rb_panel"]
    cells = res["cells"]
    ac = [c for c in cells if c["fold"] == "F2" and c["model"] == "M_SPILL" and c["family"] == "FAM_HIGH_ALT"]
    ac_str = (f"F2 high-alt dBrier={ac[0]['dBrier']:+.5f} dLogLoss={ac[0]['dLogLoss']:+.5f} "
              f"ROI_all={ac[0]['roi_post_fee_all']*100:+.2f}%") if ac else "F2 high-alt n/a"
    od = res["outcome_distributions"]
    co = od["spillover"].get("CO_RB_OUT_PREV") or {}
    ns = od.get("non_spillover") or {}
    s = [
        "",
        f"<!-- FBQ-826 verified summary -->",
        "## FBQ-826 verified summary (2026-12-26)",
        f"1. **Verdict: {v['label']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}); "
        "RB committee/injury carry-spillover YES vs B1_market_close; counterargument first: injury "
        "news is public and books move fast; FBQ-542 showed no durable inactive-shock edge.",
        f"2. **Coverage/guardrails:** RB real-vig book rows={h['rows_tight_nov2829_excl']} "
        f"pg={h['player_games']} games={h['games']} dates={h['et_dates']}; high-alt(>=79.5)="
        f"{h['families']['FAM_HIGH_ALT']} ext(>=99.5)={h['families']['FAM_EXT_ALT']}; "
        f"spillover rows={h['state_rows_2023_2025']['any_spillover']} (co-RB out prev="
        f"{h['state_rows_2023_2025']['co_rb_out_prev']}); translated_main_fair used=0; ET "
        "slate_date, Nov28-29 excl, spread<=0.05, exact ceil fee, DNP excl; F3 Kalshi gate "
        "INCONCLUSIVE (<15 ET dates).",
        f"3. **OOS metrics:** {ac_str}; formal tests={res['multiplicity']['n_tests']}, "
        f"BH<=0.05={res['multiplicity']['n_BH_q_le_005']}, Holm<=0.05="
        f"{res['multiplicity']['n_Holm_q_le_005']}; sig calib cells="
        f"{v['significant_calibration_cells_bh']}; positive ROI cells gate="
        f"{v['positive_roi_cells_gate']}; no maker-ROI claim.",
        f"4. **Outcomes/tail:** co-RB-out prev-games mean yds="
        f"{round(co.get('mean_yds', float('nan')), 2)} P>=80="
        f"{round(co.get('P_ge80', float('nan')), 3)} vs non-spill mean yds="
        f"{round(ns.get('mean_yds', float('nan')), 2)} P>=80="
        f"{round(ns.get('P_ge80', float('nan')), 3)}; "
        f"line-minus-prior5 co-RB-out="
        f"{round(res['line_movement'].get('CO_RB_OUT_PREV', {}).get('mean_line_minus_prior5', float('nan')), 2)} "
        f"vs non-spill="
        f"{round(res['line_movement'].get('NON_SPILLOVER', {}).get('mean_line_minus_prior5', float('nan')), 2)}; "
        f"empirical skew={res['tail_accounting_market'].get('empirical_skew')} vs market-implied="
        f"{res['tail_accounting_market'].get('market_implied_skew')}; Dec-2026 Kalshi settled rows="
        f"{res.get('dec2026_kalshi_forward_shadow', {}).get('rows_settled_non_dnp')} dates="
        f"{res.get('dec2026_kalshi_forward_shadow', {}).get('et_dates')}.",
        f"5. **Artifacts:** `{res['artifacts']['script']}`, `{res['artifacts']['json']}`, "
        f"`{res['artifacts']['md']}`; raw preds deleted per FBQ-667 hygiene (non-EDGE verdict); "
        "research only, no DB writes/bets/API/secrets, no git commit/push.",
    ]
    with open(MASTER, "a") as f:
        f.write("\n".join(s) + "\n")
    after = os.path.getsize(MASTER)
    with open(MASTER, "rb") as f:
        f.seek(before)
        appended = f.read()
    assert appended.startswith(b"\n<!-- FBQ-826 verified summary -->")
    assert len(appended) == after - before
    log(f"MASTER_FINDINGS append verified: +{after - before} bytes")


if __name__ == "__main__":
    main()
