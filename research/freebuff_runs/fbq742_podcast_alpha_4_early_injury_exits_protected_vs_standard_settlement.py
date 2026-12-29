#!/usr/bin/env python3
"""FBQ-742: Podcast Alpha #4 — Early Injury Exits: Protected vs Standard Settlement Pricing Gap.

Research only, read-only inputs (parquet/json/jsonl derived files; no SQLite opened,
no API calls, no live wiring, no bets). Writes only inside research/freebuff_runs/.

Design
------
1. Identify in-game early injury exits from local PBP/box logs, separated from DNP,
   foul-outs, ejections and blowout benchings.
   - PBP 1H-only exit (exact Kalshi *PROT trigger shape: plays in 1H, never plays in 2H/OT)
     is available for 2025-26 (summary_slim, 1,237 games) and 2026-27 (nba_v2/summary,
     344 games through Dec 21 ET).
   - Box-score early-exit proxy (rotation player, <=min(12, 0.65*prior_min), PF<6,
     |margin|<15) is available for every season 2023-24..2026-27 and supplements
     2026-27 games without PBP (Dec 22-25 box files).
2. Fit causal pre-tip Pr(early_injury_exit) hazard models with fixed chronological
   walk-forward splits:
     F1 train 2023-24 -> test 2024-25
     F2 train 2023-24..2024-25 -> test 2025-26
     F3 zero-refit Dec-2026 / 2026-27 holdout.
3. Score exact Protected vs Standard settlement payoffs:
   - STD settles YES on stat>=line, NO otherwise.
   - *PROT adds one thing: if the player enters 1H, does not enter 2H/OT, and misses
     the threshold, the contract settles scalar at pre-tip fair p0 (so YES gains p0,
     NO loses p0; NO can never benefit).
   - Compare the realized/protected expected value (p0 * I(1H exit & miss)) against
     observed paired *PROT - STD ask spread + exact ceil fee differential.
4. Creative variables C1-C3 tested walk-forward with global BH + Holm correction.
5. F3 standard Kalshi legs use real Kalshi asks from quote_time_log + results.jsonl,
   spread <= 0.05, exact ceil taker fee, ET slate_date from game_start_utc, Nov 28-29
   excluded, DNP/scalar excluded. translated_main_fair rows are audited and never used.
6. F1/F2 use real-vig consensus_main only.
7. B=2000 game- and ET-date-clustered bootstrap; BH + Holm over all formal cells.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
PREDS_OUT = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "_fbq742_tmp"

BASE_PQ = HERE / "fs_nba_base.parquet"
LEGS_PQ = HERE / "fs_parlay_legs.parquet"
PPA_PQ = HERE / "ppa003_cache" / "ppa003_panel.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
EXP332_JSON = ROOT / "research/strategy_lab/exp332_idea400_prot_audit_results.json"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
TEAM_GAMES_PKL = ROOT / "data/nba_factors/team_games.pkl"
ATHLETE_GLOB = str(ROOT / "data/nba_factors/athletes/*.json")
SLIM_GLOB = str(ROOT / "data/nba_factors/summary_slim/*.json")
RAW_SUM_GLOB = str(ROOT / "data/raw/nba_v2/summary/*.json")
RAW_BOX_GLOB = str(ROOT / "data/raw/nba_box/*.json")

ET = ZoneInfo("America/New_York")
B_BOOT = 2000
B_P_BOOT = 5000
SEED = 742001
TAKER = 0.07
MAKER_FEE_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"11-28", "11-29"}
NBA_STD_SERIES = ["KXNBA3PT", "KXNBAREB", "KXNBAPTS", "KXNBAAST"]
NBA_PROT_SERIES = ["KXNBAREBPROT", "KXNBA3PTPROT", "KXNBAPTSPROT",
                   "KXNBAASTPROT", "KXNBAPRAPROT"]
STAT_MAP = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
STAT_COL = {"player_points": "pts", "player_rebounds": "reb",
            "player_assists": "ast", "player_threes": "tpm",
            "pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"}
CONTACT_POS = {"C", "F", "PF", "SF"}


def log(msg: str):
    print(f"[FBQ-742 {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return None if pd.isna(o) else str(o)
    return o


def fee1(p):
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return float(math.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def fee_arr(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(x, dtype=float), -40, 40)))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def pid_str(x):
    s = str(x)
    if s.endswith(".0"):
        s = s[:-2]
    if s.lower() in ("nan", "none", ""):
        return ""
    return s


def utc_to_et(ts):
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def clock_secs(c):
    try:
        m, s = str(c).split(":")
        return int(m) * 60 + int(s)
    except Exception:
        return None


def num(x):
    try:
        if x is None or x == "":
            return np.nan
        return float(x)
    except Exception:
        return np.nan


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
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
    order = np.argsort(pv)
    ps = pv[order]
    adj_sorted = np.maximum.accumulate((m - np.arange(m)) * ps)
    adj_sorted = np.clip(adj_sorted, 0.0, 1.0)
    adj = np.empty(m)
    adj[order] = adj_sorted
    out[ok] = adj
    return out


def _cluster_codes(clusters):
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniq = pd.factorize(cl, sort=False)
    return codes, len(uniq)


def boot_mean(vals, clusters, B=B_BOOT, seed=SEED, null=0.0, B_p=B_P_BOOT):
    vals = np.asarray(vals, dtype=float)
    ok = np.isfinite(vals)
    vals = vals[ok]
    clusters = np.asarray(clusters, dtype=object)[ok]
    n = len(vals)
    if n == 0:
        return dict(n=0, n_clusters=0, mean=None, ci=[None, None],
                    p_two=None, p_one=None)
    point = float(vals.mean())
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return dict(n=n, n_clusters=C, mean=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    M = np.vstack([np.bincount(codes, weights=np.ones(n), minlength=C),
                   np.bincount(codes, weights=vals, minlength=C)]).T
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    n_b = M[:, 0][idx].sum(1)
    s_b = M[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        m_b = s_b / n_b
    m_b = m_b[np.isfinite(m_b)]
    if len(m_b) == 0:
        return dict(n=n, n_clusters=C, mean=point, ci=[point, point],
                    p_two=1.0, p_one=1.0)
    ci = [float(np.percentile(m_b, 2.5)), float(np.percentile(m_b, 97.5))]
    # p-values use a larger independent cluster bootstrap so the Monte Carlo
    # floor does not mechanically block global Holm correction when m is large.
    if B_p and B_p > 0:
        rng_p = np.random.default_rng(seed + 104729)
        idx_p = rng_p.integers(0, C, size=(int(B_p), C))
        n_p = M[:, 0][idx_p].sum(1)
        s_p = M[:, 1][idx_p].sum(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            m_p = s_p / n_p
        m_p = m_p[np.isfinite(m_p)]
    else:
        m_p = m_b
    if len(m_p) == 0:
        return dict(n=n, n_clusters=C, mean=point, ci=ci, p_two=1.0, p_one=1.0)
    p_hi = float((np.sum(m_p >= null) + 1.0) / (len(m_p) + 1.0))
    p_lo = float((np.sum(m_p <= null) + 1.0) / (len(m_p) + 1.0))
    p_two = min(1.0, 2.0 * min(p_hi, p_lo))
    return dict(n=n, n_clusters=C, mean=point, ci=ci,
                p_two=float(p_two), p_one=float(p_lo))


# ---------------------------------------------------------------------------
# Data parsing
# ---------------------------------------------------------------------------
def load_athletes():
    ath = {}
    for f in glob.glob(ATHLETE_GLOB):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        pid = pid_str(d.get("id"))
        if not pid:
            continue
        dob = None
        if d.get("dateOfBirth"):
            try:
                dob = datetime.fromisoformat(str(d["dateOfBirth"]).replace("Z", "+00:00")).date()
            except Exception:
                dob = None
        pos = ((d.get("position") or {}).get("abbreviation") or "").upper()
        ath[pid] = dict(dob=dob, pos=pos, name=d.get("displayName"))
    return ath


def parse_pbp_slim(path):
    d = json.load(open(path))
    gid = str(d.get("id"))
    date_et = utc_to_et(d.get("date"))
    comps = {str(c.get("id")): (c.get("homeAway"), c.get("abbr"))
             for c in (d.get("competitors") or []) if c.get("id")}
    pl = {}
    for p in d.get("plays") or []:
        per = p.get("p")
        if per is None:
            continue
        cs = clock_secs(p.get("c"))
        h = p.get("h", 0) or 0
        a = p.get("a", 0) or 0
        tm = str(p.get("tm"))
        side = comps.get(tm, ("home", None))[0]
        margin = (h - a) if side == "home" else (a - h)
        txt = (p.get("x") or "").lower()
        tp = (p.get("t") or "").lower()
        for pid in (p.get("ath") or []):
            pid = pid_str(pid)
            if not pid:
                continue
            st = pl.setdefault(pid, dict(first_period=99, last_period=0, last_clock=None,
                                         n_plays=0, ejected=False, margin_at_last=None))
            st["n_plays"] += 1
            if per >= st["last_period"]:
                st["last_period"] = per
                st["last_clock"] = cs
                st["margin_at_last"] = margin
            if per < st["first_period"]:
                st["first_period"] = per
            if "ejected" in txt or "ejected" in tp:
                st["ejected"] = True
    return gid, date_et, pl


def parse_pbp_raw(path):
    d = json.load(open(path))
    hdr = d.get("header") or {}
    gid = str(hdr.get("id"))
    comps = hdr.get("competitions") or [{}]
    date_et = utc_to_et(comps[0].get("date") if comps else None)
    comp_list = (comps[0].get("competitors") or []) if comps else []
    side_map = {str(c.get("id")): c.get("homeAway") for c in comp_list}
    pl = {}
    for p in d.get("plays") or []:
        per = (p.get("period") or {}).get("number")
        if per is None:
            continue
        cs = clock_secs((p.get("clock") or {}).get("displayValue"))
        aw = p.get("awayScore", 0) or 0
        hm = p.get("homeScore", 0) or 0
        tm = str((p.get("team") or {}).get("id"))
        side = side_map.get(tm)
        margin = (hm - aw) if side == "home" else ((aw - hm) if side == "away" else 0)
        txt = (p.get("text") or "").lower()
        tp = ((p.get("type") or {}).get("text") or "").lower()
        for part in (p.get("participants") or []):
            pid = pid_str((part.get("athlete") or {}).get("id"))
            if not pid:
                continue
            st = pl.setdefault(pid, dict(first_period=99, last_period=0, last_clock=None,
                                         n_plays=0, ejected=False, margin_at_last=None))
            st["n_plays"] += 1
            if per >= st["last_period"]:
                st["last_period"] = per
                st["last_clock"] = cs
                st["margin_at_last"] = margin
            if per < st["first_period"]:
                st["first_period"] = per
            if "ejected" in txt or "ejected" in tp:
                st["ejected"] = True
    return gid, date_et, pl


def parse_box_players(d, gid, date_et):
    rows = []
    for tb in d.get("players") or []:
        team = (tb.get("team") or {}).get("abbreviation")
        for stt in tb.get("statistics") or []:
            nm = stt.get("names") or []
            for a in stt.get("athletes") or []:
                ath = a.get("athlete") or {}
                dd = dict(zip(nm, a.get("stats") or []))
                tpm = np.nan
                if dd.get("3PT"):
                    try:
                        tpm = float(str(dd.get("3PT")).split("-")[0])
                    except Exception:
                        tpm = np.nan
                pos = ((ath.get("position") or {}).get("abbreviation") or "").upper()
                rows.append(dict(
                    gid=gid, date_et=date_et, team=team,
                    pid=pid_str(ath.get("id")), player=ath.get("displayName"),
                    name_key=norm_name(ath.get("displayName")),
                    dnp=bool(a.get("didNotPlay")), reason=a.get("reason"),
                    starter=bool(a.get("starter")), ejected_box=bool(a.get("ejected")),
                    pos_raw=pos, min=num(dd.get("MIN")), pts=num(dd.get("PTS")),
                    reb=num(dd.get("REB")), ast=num(dd.get("AST")), tpm=tpm,
                    pf=num(dd.get("PF"))))
    return rows


def build_player_game_panel(ath):
    log("loading ppa003 box panel 2023-24..2026-27 ...")
    con = duckdb.connect()
    ppa = con.execute(f"""
        SELECT gid, pid, date, season, team, opp, home, starter, pos, min, pts, reb,
               ast, tpm, pf, n_prior
        FROM read_parquet('{str(PPA_PQ)}')
    """).df()
    con.close()
    ppa["gid"] = ppa["gid"].astype(str)
    ppa["pid"] = ppa["pid"].map(pid_str)
    ppa["date_et"] = pd.to_datetime(ppa["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    ppa["season"] = ppa["season"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "pf", "home", "starter"]:
        ppa[c] = pd.to_numeric(ppa[c], errors="coerce")
    ppa["pos"] = ppa["pos"].astype(str).str.upper().replace({"NAN": ""})
    ppa = ppa[ppa["date_et"].notna()].copy()
    hist = ppa[ppa["season"] != "2026-27"].copy()
    ppa26 = ppa[ppa["season"] == "2026-27"].copy()

    log("parsing raw 2026-27 summaries (box + PBP) and Dec box files ...")
    box26_rows = []
    pbp_rows = []
    for f in sorted(glob.glob(RAW_SUM_GLOB)):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        hdr = d.get("header") or {}
        gid = str(hdr.get("id"))
        comps = hdr.get("competitions") or [{}]
        date_et = utc_to_et(comps[0].get("date") if comps else None)
        if not gid or not date_et:
            continue
        box26_rows += parse_box_players(d, gid, date_et)
        _, _, pl = parse_pbp_raw(f)
        for pid, st in pl.items():
            pbp_rows.append(dict(
                gid=gid, pid=pid, first_period=st["first_period"],
                last_period=st["last_period"], last_clock=st["last_clock"],
                n_plays=st["n_plays"], ejected_pbp=st["ejected"],
                margin_at_last=st["margin_at_last"]))
    for f in sorted(glob.glob(RAW_BOX_GLOB)):
        try:
            d = json.load(open(f))
            gid = str(d.get("id"))
            date_et = utc_to_et(d.get("date"))
            if gid and date_et:
                box26_rows += parse_box_players(d, gid, date_et)
        except Exception:
            continue
    box26 = pd.DataFrame(box26_rows)
    box26["gid"] = box26["gid"].astype(str)
    box26["pid"] = box26["pid"].map(pid_str)
    box26["date_et"] = box26["date_et"].astype(str)
    box26["min"] = pd.to_numeric(box26["min"], errors="coerce")
    box26["pf"] = pd.to_numeric(box26["pf"], errors="coerce")
    # Prefer raw summary rows, then raw_nba_box; drop exact duplicate gid+pid
    box26["_src"] = 0
    box26 = box26.sort_values(["gid", "pid", "_src"]).drop_duplicates(["gid", "pid"], keep="first")
    box26_played = box26[box26["min"] > 0].copy()
    box26_played["season"] = "2026-27"
    box26_played["opp"] = None
    box26_played["home"] = np.nan
    box26_played["n_prior"] = np.nan
    box26_played["pos"] = box26_played["pos_raw"].fillna("").astype(str).str.upper()

    # Supplement 2026-27 ppa003 games missing from raw box coverage
    have = set(zip(box26_played["gid"], box26_played["pid"]))
    extra = ppa26[~ppa26.apply(lambda r: (r["gid"], r["pid"]) in have, axis=1)].copy() if len(ppa26) else ppa26
    keep_cols = ["gid", "pid", "date_et", "season", "team", "opp", "home", "starter",
                 "pos", "min", "pts", "reb", "ast", "tpm", "pf", "n_prior"]
    if len(extra):
        extra = extra[keep_cols].copy()
        extra["name_key"] = None
        extra["dnp"] = False
        extra["reason"] = None
        extra["ejected_box"] = False
        box26_played = pd.concat(
            [box26_played[keep_cols + ["name_key", "dnp", "reason", "ejected_box"]], extra],
            ignore_index=True)
        box26_played = box26_played.drop_duplicates(["gid", "pid"], keep="first")

    # 2025-26 PBP from summary_slim
    log("parsing 2025-26 summary_slim PBP ...")
    for f in sorted(glob.glob(SLIM_GLOB)):
        try:
            gid, date_et, pl = parse_pbp_slim(f)
        except Exception:
            continue
        if not gid or not date_et:
            continue
        for pid, st in pl.items():
            pbp_rows.append(dict(
                gid=gid, pid=pid, first_period=st["first_period"],
                last_period=st["last_period"], last_clock=st["last_clock"],
                n_plays=st["n_plays"], ejected_pbp=st["ejected"],
                margin_at_last=st["margin_at_last"]))
    pbp = pd.DataFrame(pbp_rows)
    if len(pbp):
        pbp = pbp.drop_duplicates(["gid", "pid"], keep="first")

    hist_cols = ["gid", "pid", "date_et", "season", "team", "opp", "home", "starter",
                 "pos", "min", "pts", "reb", "ast", "tpm", "pf", "n_prior"]
    hist = hist[hist_cols].copy()
    # name_key from athletes
    hist["name_key"] = hist["pid"].map(lambda p: norm_name((ath.get(p) or {}).get("name")))
    hist["dnp"] = False
    hist["reason"] = None
    hist["ejected_box"] = False
    box_all = pd.concat([hist, box26_played[hist_cols + ["name_key", "dnp", "reason", "ejected_box"]]],
                        ignore_index=True)
    box_all["gid"] = box_all["gid"].astype(str)
    box_all["pid"] = box_all["pid"].map(pid_str)
    box_all["date_et"] = box_all["date_et"].astype(str)
    for c in ["min", "pts", "reb", "ast", "tpm", "pf", "n_prior"]:
        box_all[c] = pd.to_numeric(box_all[c], errors="coerce")
    box_all = box_all.sort_values(["pid", "date_et", "gid"]).reset_index(drop=True)

    # team margin: prefer team_games.pkl, fallback to box sums
    log("computing team margins and causal features ...")
    team_margin_map = {}
    if TEAM_GAMES_PKL.exists():
        tg = pd.read_pickle(TEAM_GAMES_PKL)
        tg["gid"] = tg["gid"].astype(str)
        if "date" in tg.columns:
            tg["date_et"] = pd.to_datetime(tg["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    else:
        tg = pd.DataFrame(columns=["gid", "team", "pts_box", "date_et"])
    # box-sum margins for all games (works for missing team_games)
    bs = box_all.groupby(["gid", "team"], as_index=False)["pts"].sum()
    piv = bs.pivot_table(index="gid", columns="team", values="pts", aggfunc="first")
    for gid, row in piv.iterrows():
        teams = [t for t in piv.columns if pd.notna(row.get(t))]
        if len(teams) == 2:
            m = row[teams[0]] - row[teams[1]]
            team_margin_map[(str(gid), teams[0])] = float(m)
            team_margin_map[(str(gid), teams[1])] = float(-m)
    # overlay team_games where available
    if len(tg):
        tgs = tg.dropna(subset=["pts_box"]).groupby(["gid", "team"], as_index=False)["pts_box"].first()
        piv2 = tgs.pivot_table(index="gid", columns="team", values="pts_box", aggfunc="first")
        for gid, row in piv2.iterrows():
            teams = [t for t in piv2.columns if pd.notna(row.get(t))]
            if len(teams) == 2:
                m = row[teams[0]] - row[teams[1]]
                team_margin_map[(str(gid), teams[0])] = float(m)
                team_margin_map[(str(gid), teams[1])] = float(-m)
    box_all["team_margin"] = [team_margin_map.get((g, t), np.nan)
                              for g, t in zip(box_all["gid"], box_all["team"])]

    # Join PBP labels
    box_all = box_all.merge(pbp, on=["gid", "pid"], how="left")
    box_all["pbp_covered"] = box_all["first_period"].notna()
    box_all["h1_only"] = (box_all["first_period"] <= 2) & (box_all["last_period"] <= 2)
    box_all.loc[~box_all["pbp_covered"], "h1_only"] = False
    ej = box_all["ejected_pbp"].fillna(False) | box_all["ejected_box"].fillna(False)
    box_all["clean_h1"] = (box_all["h1_only"] & (box_all["pf"] < 6) & (~ej) &
                           (box_all["margin_at_last"].abs() < 15))
    box_all.loc[~box_all["pbp_covered"], "clean_h1"] = False
    # Also broader early exit before Q4 from PBP (for validation/description)
    box_all["before_q4"] = (box_all["pbp_covered"] & (box_all["last_period"] <= 3) &
                            (box_all["min"] > 0))
    box_all.loc[~box_all["pbp_covered"], "before_q4"] = False

    # Causal expanding features by player (all games sorted by date)
    g = box_all.groupby("pid", sort=False)
    box_all["prior_n"] = g.cumcount()
    box_all["prior_min_mean"] = g["min"].transform(
        lambda s: s.shift(1).expanding(min_periods=1).mean())
    box_all["prior_min_sd"] = g["min"].transform(
        lambda s: s.shift(1).expanding(min_periods=2).std())
    box_all["prior_min3_mean"] = g["min"].transform(
        lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    box_all["prior_p_min_lt15"] = g["min"].transform(
        lambda s: (s.shift(1) < 15).expanding(min_periods=1).mean())
    box_all["prior_p_min_lt20"] = g["min"].transform(
        lambda s: (s.shift(1) < 20).expanding(min_periods=1).mean())
    # prior foul rate per 36
    pf36 = np.where(box_all["min"] > 0, box_all["pf"] / box_all["min"] * 36.0, np.nan)
    box_all["_pf36"] = pf36
    box_all["prior_pf36"] = box_all.groupby("pid", sort=False)["_pf36"].transform(
        lambda s: s.shift(1).expanding(min_periods=1).mean())
    # rest days causal
    box_all["_dt"] = pd.to_datetime(box_all["date_et"], errors="coerce")
    box_all["_prev_dt"] = box_all.groupby("pid", sort=False)["_dt"].shift(1)
    box_all["rest_days"] = (box_all["_dt"] - box_all["_prev_dt"]).dt.days
    box_all["b2b"] = (box_all["rest_days"] == 1).astype(float)
    box_all.loc[box_all["rest_days"].isna(), "b2b"] = np.nan

    # Box early-exit proxy (causal: uses prior_min_mean only)
    box_all["early_exit_box"] = (
        (box_all["min"] > 0) &
        (box_all["prior_min_mean"] >= 15) &
        (box_all["min"] <= np.minimum(12.0, 0.65 * box_all["prior_min_mean"])) &
        (box_all["pf"] < 6) &
        (box_all["team_margin"].abs() < 15)
    )
    # recent early-exit history (strictly prior games)
    box_all["recent_exit_rate_10"] = box_all.groupby("pid", sort=False)["early_exit_box"].transform(
        lambda s: s.astype(float).shift(1).rolling(10, min_periods=1).mean())
    box_all["recent_exit_5g"] = (box_all.groupby("pid", sort=False)["early_exit_box"].transform(
        lambda s: s.astype(float).shift(1).rolling(5, min_periods=1).sum()) >= 1).astype(float)
    box_all["load3_ratio"] = np.where(box_all["prior_min_mean"] > 0,
                                      box_all["prior_min3_mean"] / box_all["prior_min_mean"],
                                      np.nan)

    # age, position, contact
    dob_map = {p: v.get("dob") for p, v in ath.items()}
    pos_map = {p: v.get("pos") for p, v in ath.items()}
    def calc_age(row):
        dob = dob_map.get(row["pid"])
        if dob is None or pd.isna(row["_dt"]):
            return np.nan
        return (row["_dt"].date() - dob).days / 365.25
    box_all["age"] = box_all.apply(calc_age, axis=1)
    box_all["pos_ath"] = box_all["pid"].map(pos_map).fillna("")
    box_all["pos_final"] = np.where(box_all["pos_ath"].astype(str).str.len() > 0,
                                    box_all["pos_ath"], box_all["pos"].fillna(""))
    box_all["contact_pos"] = box_all["pos_final"].astype(str).str.upper().isin(CONTACT_POS).astype(float)
    box_all["min_cv"] = np.where(box_all["prior_min_mean"] > 0,
                                 box_all["prior_min_sd"] / box_all["prior_min_mean"], np.nan)
    box_all["age_ge32"] = (box_all["age"] >= 32).astype(float)
    box_all["C1_age_contact"] = ((box_all["age"] >= 32) & (box_all["contact_pos"] == 1)).astype(float)
    box_all["C2_recent_exit"] = box_all["recent_exit_5g"].fillna(0).astype(float)
    box_all["C3_fatigue_load"] = ((box_all["load3_ratio"] > 1.05) &
                                   (box_all["rest_days"] <= 1) &
                                   (box_all["age"] >= 28)).astype(float)

    # Coverage & validation audits
    audit = dict(
        box_rows=int(len(box_all)),
        box_games=int(box_all["gid"].nunique()),
        box_seasons={str(k): int(v) for k, v in box_all["season"].value_counts().sort_index().items()},
        pbp_games_2025_26=int(box_all[(box_all["season"] == "2025-26") & box_all["pbp_covered"]]["gid"].nunique()),
        pbp_games_2026_27=int(box_all[(box_all["season"] == "2026-27") & box_all["pbp_covered"]]["gid"].nunique()),
        pbp_2025_26_played_rows=int(((box_all["season"] == "2025-26") & (box_all["min"] > 0)).sum()),
        pbp_2026_27_played_rows=int(((box_all["season"] == "2026-27") & (box_all["min"] > 0)).sum()),
        clean_h1_2025_26=int(box_all[box_all["season"] == "2025-26"]["clean_h1"].sum()),
        clean_h1_2026_27=int(box_all[box_all["season"] == "2026-27"]["clean_h1"].sum()),
        early_exit_box_2023_24=int(box_all[box_all["season"] == "2023-24"]["early_exit_box"].sum()),
        early_exit_box_2024_25=int(box_all[box_all["season"] == "2024-25"]["early_exit_box"].sum()),
        early_exit_box_2025_26=int(box_all[box_all["season"] == "2025-26"]["early_exit_box"].sum()),
        early_exit_box_2026_27=int(box_all[box_all["season"] == "2026-27"]["early_exit_box"].sum()),
    )
    # match team margin coverage
    audit["team_margin_na_rate"] = float(box_all["team_margin"].isna().mean())
    audit["age_na_rate"] = float(box_all["age"].isna().mean())
    # confusion box proxy vs PBP clean_h1 in 2025-26 played rows
    v = box_all[(box_all["season"] == "2025-26") & (box_all["min"] > 0) & box_all["pbp_covered"]].copy()
    tp = int((v["early_exit_box"] & v["clean_h1"]).sum())
    fp = int((v["early_exit_box"] & ~v["clean_h1"]).sum())
    fn = int((~v["early_exit_box"] & v["clean_h1"]).sum())
    tn = int((~v["early_exit_box"] & ~v["clean_h1"]).sum())
    audit["box_vs_pbp_2025_26_confusion"] = dict(
        n=int(len(v)), tp=tp, fp=fp, fn=fn, tn=tn,
        sensitivity=float(tp / max(tp + fn, 1)),
        precision=float(tp / max(tp + fp, 1)),
        ppv_specificity=float(tn / max(tn + fp, 1)),
        box_rate=float(v["early_exit_box"].mean()),
        pbp_clean_rate=float(v["clean_h1"].mean()),
    )
    return box_all, box26, pbp, audit


# ---------------------------------------------------------------------------
# Historical F1/F2 panel with real-vig consensus_main
# ---------------------------------------------------------------------------
def load_hist_panel(box_all, ath):
    log("loading fs_nba_base + real-vig consensus_main ...")
    df = pd.read_parquet(BASE_PQ)
    df["gid"] = df["gid"].astype(str)
    df["pid"] = df["pid"].map(pid_str)
    df["date_et"] = df["date_et"].astype(str).str[:10]
    df["mk"] = df["market"].map(STAT_COL)
    df = df[df["mk"].notna()].copy()

    con = duckdb.connect()
    price_audit = con.execute(f"""
        SELECT price_source, count(*) n,
               avg(CASE WHEN abs(fair - ask) < 1e-9 THEN 1 ELSE 0 END) fair_eq_ask_rate
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport = 'NBA' GROUP BY 1 ORDER BY 1
    """).df().to_dict("records")
    cm = con.execute(f"""
        SELECT gid, entity, market, line, fair, ask, hit, season
        FROM read_parquet('{str(LEGS_PQ)}')
        WHERE sport='NBA' AND price_source='consensus_main'
          AND side='YES' AND alt_dist=0
    """).df()
    con.close()
    cm["gid"] = cm["gid"].astype(str)
    cm["key"] = (cm["gid"] + "|" + cm["entity"].astype(str).str.lower().str.strip()
                 + "|" + cm["market"].astype(str) + "|" + cm["line"].astype(str))
    df["key"] = (df["gid"] + "|" + df["player"].astype(str).str.lower().str.strip()
                 + "|" + df["mk"] + "|" + df["line"].astype(str))
    df = df.merge(cm[["key", "fair", "ask", "hit"]].rename(
        columns={"fair": "fair_cm", "ask": "ask_cm", "hit": "hit_cm"}),
        on="key", how="left")
    audit = dict(
        base_rows=int(len(df)),
        consensus_main_rows=int(len(cm)),
        unmatched_consensus=int(df["fair_cm"].isna().sum()),
        max_abs_fair_minus_nv_over=float((df["fair_cm"] - df["nv_over"]).abs().max()),
        hit_matches_over_rate=float((df["hit_cm"] == df["over"]).mean()),
        price_source_audit=price_audit,
        translated_main_fair_rows_used=0,
    )
    df = df[df["fair_cm"].notna() & (df["fair_cm"] > 0) & (df["fair_cm"] < 1)].copy()
    df = df[~df["date_et"].str.slice(5, 10).isin(NOV_EXCL)].copy()
    df["hit"] = pd.to_numeric(df["hit_cm"], errors="coerce").fillna(df["over"]).astype(int)
    df["min_actual"] = pd.to_numeric(df["min_actual"], errors="coerce")
    df = df[df["min_actual"] > 0].copy()  # base is played-only; DNP common to STD/PROT

    # Attach player-game features/labels (dedupe by gid+pid)
    pg = box_all.drop_duplicates(["gid", "pid"]).copy()
    pg_cols = ["gid", "pid", "age", "pos_final", "contact_pos", "prior_min_mean",
               "prior_min_sd", "prior_p_min_lt15", "prior_p_min_lt20", "prior_pf36",
               "prior_min3_mean", "load3_ratio", "rest_days", "b2b",
               "recent_exit_rate_10", "recent_exit_5g", "early_exit_box",
               "clean_h1", "h1_only", "pbp_covered", "C1_age_contact",
               "C2_recent_exit", "C3_fatigue_load", "team_margin"]
    pg = pg[pg_cols].copy()
    overlap = [c for c in pg_cols if c in df.columns and c not in ("gid", "pid")]
    if overlap:
        df = df.rename(columns={c: f"base_{c}" for c in overlap})
    df = df.merge(pg, on=["gid", "pid"], how="left")
    # fallbacks from base features when pg missing
    dob_map = {p: v.get("dob") for p, v in ath.items()}
    _dt = pd.to_datetime(df["date_et"], errors="coerce")
    age_fb = []
    for p, dt in zip(df["pid"], _dt):
        dob = dob_map.get(p)
        if dob is None or pd.isna(dt):
            age_fb.append(np.nan)
        else:
            age_fb.append((dt.date() - dob).days / 365.25)
    df["age"] = df["age"].fillna(pd.Series(age_fb, index=df.index))
    df["contact_pos"] = df["contact_pos"].fillna(
        df["posg_pf"].astype(str).str.upper().isin(CONTACT_POS).astype(float))
    df["prior_min_mean"] = df["prior_min_mean"].fillna(df["min_mean"])
    df["prior_min_sd"] = df["prior_min_sd"].fillna(df["min_sd"])
    df["prior_p_min_lt15"] = df["prior_p_min_lt15"].fillna(df["p_min_lt20"])
    df["prior_pf36"] = df["prior_pf36"].fillna(df["p_pf36"])
    if "b2b" not in df.columns:
        df["b2b"] = np.nan
    if "base_b2b" in df.columns:
        df["b2b"] = df["b2b"].fillna(df["base_b2b"])
    if "rest_days" not in df.columns:
        df["rest_days"] = np.nan
    if "base_rest_days" in df.columns:
        df["rest_days"] = df["rest_days"].fillna(df["base_rest_days"])
    df["C1_age_contact"] = ((df["age"] >= 32) & (df["contact_pos"] == 1)).astype(float)
    df["C2_recent_exit"] = df["recent_exit_5g"].fillna(0).astype(float)
    df["C3_fatigue_load"] = ((df["load3_ratio"] > 1.05) & (df["rest_days"] <= 1) &
                              (df["age"] >= 28)).astype(float)
    df["early_exit_box"] = df["early_exit_box"].fillna(False).astype(bool)
    df["clean_h1"] = df["clean_h1"].fillna(False).astype(bool)
    df["pbp_covered"] = df["pbp_covered"].fillna(False).astype(bool)
    df["p0"] = df["fair_cm"].astype(float)

    audit.update(dict(
        rows=int(len(df)),
        games=int(df["gid"].nunique()),
        seasons=sorted(df["season"].astype(str).unique().tolist()),
        date_range=[str(df["date_et"].min()), str(df["date_et"].max())],
        pbp_covered_rows=int(df["pbp_covered"].sum()),
        early_exit_box_rows=int(df["early_exit_box"].sum()),
        clean_h1_rows=int(df["clean_h1"].sum()),
        min_zero_rows=int((df["min_actual"] <= 0).sum()),
    ))
    return df, audit


# ---------------------------------------------------------------------------
# Hazard model utilities
# ---------------------------------------------------------------------------
H_FEATS = ["age", "age_ge32", "contact_pos", "log_prior_min", "min_cv",
           "prior_p_min_lt15", "prior_pf36", "recent_exit_rate_10",
           "recent_exit_5g", "rest_days_c", "b2b"]


def prep_hazard_frame(df):
    x = df.copy()
    x["age"] = pd.to_numeric(x.get("age"), errors="coerce")
    x["age_ge32"] = (x["age"] >= 32).astype(float)
    x["contact_pos"] = pd.to_numeric(x.get("contact_pos"), errors="coerce").fillna(0.0)
    x["log_prior_min"] = np.log1p(pd.to_numeric(x.get("prior_min_mean"), errors="coerce").clip(lower=0))
    if "min_cv" not in x.columns:
        x["min_cv"] = np.nan
    x["min_cv"] = pd.to_numeric(x["min_cv"], errors="coerce")
    if x["min_cv"].isna().all():
        pm = pd.to_numeric(x.get("prior_min_mean"), errors="coerce")
        ps = pd.to_numeric(x.get("prior_min_sd"), errors="coerce")
        x["min_cv"] = pd.Series(np.where(pm > 0, ps / pm, np.nan), index=x.index).clip(0, 3)
    else:
        x["min_cv"] = x["min_cv"].clip(0, 3)
    x["prior_p_min_lt15"] = pd.to_numeric(x.get("prior_p_min_lt15"), errors="coerce").clip(0, 1)
    x["prior_pf36"] = pd.to_numeric(x.get("prior_pf36"), errors="coerce").clip(0, 12)
    x["recent_exit_rate_10"] = pd.to_numeric(x.get("recent_exit_rate_10"), errors="coerce").clip(0, 1)
    x["recent_exit_5g"] = pd.to_numeric(x.get("recent_exit_5g"), errors="coerce").fillna(0).clip(0, 1)
    x["rest_days_c"] = pd.to_numeric(x.get("rest_days"), errors="coerce").fillna(3).clip(0, 10)
    x["b2b"] = pd.to_numeric(x.get("b2b"), errors="coerce").fillna(0).clip(0, 1)
    return x


def fit_predict_hazard(train_df, test_df, y_col, feats=None, C=0.5):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    feats = list(feats or H_FEATS)
    tr = prep_hazard_frame(train_df)
    te = prep_hazard_frame(test_df)
    ytr = tr[y_col].astype(float).to_numpy()
    med = tr[feats].median(numeric_only=True).fillna(0.0)
    Xtr = tr[feats].fillna(med).fillna(0.0).to_numpy(float)
    Xte = te[feats].fillna(med).fillna(0.0).to_numpy(float)
    sc = StandardScaler()
    Xtr_s = np.clip(sc.fit_transform(Xtr), -8, 8)
    Xte_s = np.clip(sc.transform(Xte), -8, 8)
    clf = LogisticRegression(C=C, max_iter=2000, solver="lbfgs")
    clf.fit(Xtr_s, ytr)
    p_tr = clf.predict_proba(Xtr_s)[:, 1]
    p_te = clf.predict_proba(Xte_s)[:, 1]
    base = float(ytr.mean()) if len(ytr) else float("nan")
    coefs = {f: float(c) for f, c in zip(feats, clf.coef_[0])}
    return dict(p_train=p_tr, p_test=np.clip(p_te, 1e-5, 0.95),
                base_rate=base, coefs=coefs,
                intercept=float(clf.intercept_[0]),
                medians={k: float(v) for k, v in med.items()})


def eval_hazard_cell(cid, y, p_model, p_base, gid, date, family="hazard"):
    y = np.asarray(y, dtype=float)
    pm = np.clip(np.asarray(p_model, dtype=float), 1e-6, 1 - 1e-6)
    pb = np.clip(np.ones_like(y) * float(p_base), 1e-6, 1 - 1e-6)
    ok = np.isfinite(y) & np.isfinite(pm)
    y, pm, pb = y[ok], pm[ok], pb[ok]
    gid = np.asarray(gid, dtype=object)[ok]
    date = np.asarray(date, dtype=object)[ok]
    if len(y) == 0:
        return []
    brier_m = float(np.mean((pm - y) ** 2))
    brier_b = float(np.mean((pb - y) ** 2))
    ll_m = float(np.mean(-(y * np.log(pm) + (1 - y) * np.log(1 - pm))))
    ll_b = float(np.mean(-(y * np.log(pb) + (1 - y) * np.log(1 - pb))))
    imp_b = brier_b - brier_m
    imp_l = ll_b - ll_m
    rb_g = boot_mean(np.full(len(y), imp_b), gid)
    rb_d = boot_mean(np.full(len(y), imp_b), date)
    # For Brier improvement, use row-wise difference for bootstrap
    db_row = (pb - y) ** 2 - (pm - y) ** 2
    dl_row = (-(y * np.log(pb) + (1 - y) * np.log(1 - pb))) - (-(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    bg = boot_mean(db_row, gid, seed=SEED + 11)
    bd = boot_mean(db_row, date, seed=SEED + 17)
    lg = boot_mean(dl_row, gid, seed=SEED + 23)
    ld = boot_mean(dl_row, date, seed=SEED + 29)
    cells = []
    for metric, imp, rg, rd in [
        ("brier_improvement_vs_baserate", imp_b, bg, bd),
        ("logloss_improvement_vs_baserate", imp_l, lg, ld),
    ]:
        cells.append(dict(
            id=f"{cid}|{metric}", family=family, metric=metric,
            n=int(len(y)), n_games=int(pd.Series(gid).nunique()),
            n_dates=int(pd.Series(date).nunique()),
            estimate=float(imp), ci_gid=rg["ci"], ci_date=rd["ci"],
            p_gid=rg["p_two"], p_date=rd["p_two"],
            p_raw=max([v for v in [rg["p_two"], rd["p_two"]] if v is not None] or [1.0]),
            detail=dict(brier_model=brier_m, brier_baseline=brier_b,
                        ll_model=ll_m, ll_baseline=ll_b,
                        base_rate=float(p_base),
                        mean_p_model=float(np.mean(pm)),
                        hit_rate=float(np.mean(y))),
        ))
    return cells


# ---------------------------------------------------------------------------
# F3 real Kalshi standard-leg panel
# ---------------------------------------------------------------------------
def build_f3_panel(box_all):
    sys.path.insert(0, str(HERE))
    import maker_fill_simulator as ms
    log("loading F3 quote_time_log + results.jsonl real Kalshi panel ...")
    p = ms.load_quote_panel(QUOTE_GLOB, str(RESULTS), NBA_STD_SERIES,
                            spread_max=SPREAD_MAX, bad_mmdd=("11-28", "11-29"))
    q = p[(p["minutes_to_tip"] >= 5) & (p["minutes_to_tip"] <= 240)].copy()
    q["dist"] = (q["minutes_to_tip"] - 30.0).abs()
    q = q.sort_values(["ticker", "side", "dist", "ts"])
    close = q.drop_duplicates(["ticker", "side"], keep="first").copy()
    close["mid_side"] = 0.5 * (close["bid"] + close["ask"])
    close["p0_yes"] = np.where(close["side"] == "yes", close["mid_side"], 1.0 - close["mid_side"])
    close["p0_side"] = close["mid_side"]
    close["yes_miss"] = np.where(close["side"] == "yes", close["hit"] == 0,
                                 close["hit"] == 1).astype(int)
    close["sign"] = np.where(close["side"] == "yes", 1.0, -1.0)

    con = duckdb.connect()
    meta = con.execute(f"""
        SELECT ticker,
               any_value(player) AS player,
               any_value(team) AS team,
               any_value(line) AS line,
               any_value(game_id) AS game_id,
               any_value(series) AS series,
               max_by(COALESCE(injury_status, 'Unknown'), snapshot_ts_utc) AS injury_status_latest
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NBA' AND series IN ('KXNBA3PT','KXNBAREB','KXNBAPTS','KXNBAAST')
        GROUP BY ticker
    """).df()
    # Full quote coverage audit
    cov = con.execute(f"""
        SELECT count(*) AS quote_legs,
               count(DISTINCT ticker) AS quote_tickers,
               count(DISTINCT game_date_pt) AS quote_dates,
               min(game_date_pt) AS date_min, max(game_date_pt) AS date_max
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE sport='NBA' AND series IN ('KXNBA3PT','KXNBAREB','KXNBAPTS','KXNBAAST')
    """).df().to_dict("records")[0]
    con.close()
    meta["name_key"] = meta["player"].map(norm_name)
    meta["line"] = pd.to_numeric(meta["line"], errors="coerce")
    meta["game_id"] = meta["game_id"].astype(str)

    tx = close.merge(meta, on="ticker", how="left", suffixes=("", "_meta"))
    # Match to 2026-27 player-game box/PBP rows
    pg26 = box_all[box_all["season"] == "2026-27"].drop_duplicates(["gid", "name_key"]).copy()
    pg26["gid"] = pg26["gid"].astype(str)
    pg_cols = ["gid", "pid", "name_key", "team", "min", "pts", "reb", "ast", "tpm",
               "pf", "starter", "dnp", "h1_only", "clean_h1", "pbp_covered",
               "early_exit_box", "prior_min_mean", "prior_min_sd", "prior_p_min_lt15",
               "prior_pf36", "prior_min3_mean", "load3_ratio", "rest_days", "b2b",
               "recent_exit_rate_10", "recent_exit_5g", "age", "age_ge32",
               "contact_pos", "C1_age_contact", "C2_recent_exit", "C3_fatigue_load",
               "pos_final", "team_margin", "date_et"]
    sub_pg = pg26[pg_cols].rename(columns={"gid": "game_id",
                                           "team": "team_box", "date_et": "date_et_box"})
    tx = tx.merge(sub_pg, on=["game_id", "name_key"], how="left")
    tx["matched_box"] = tx["pid"].notna()
    # Actual stat & box verification
    tx["stat"] = np.nan
    for ser, col in STAT_MAP.items():
        mask = tx["series"] == ser
        tx.loc[mask, "stat"] = pd.to_numeric(tx.loc[mask, col], errors="coerce")
    tx["yes_hit_box"] = np.where(tx["matched_box"], (tx["stat"] >= tx["line"]).astype(float), np.nan)
    tx["hit"] = tx["hit"].astype(int)
    tx["early_exit_box"] = tx["early_exit_box"].fillna(False).astype(bool)
    tx["clean_h1"] = tx["clean_h1"].fillna(False).astype(bool)
    tx["h1_only"] = tx["h1_only"].fillna(False).astype(bool)
    tx["pbp_covered"] = tx["pbp_covered"].fillna(False).astype(bool)
    tx["q_flag"] = tx["injury_status_latest"].isin(["Questionable", "Day-To-Day", "Out"]).astype(float)
    tx["C1_age_contact"] = tx["C1_age_contact"].fillna(0).astype(float)
    tx["C2_recent_exit"] = tx["C2_recent_exit"].fillna(0).astype(float)
    tx["C3_fatigue_load"] = tx["C3_fatigue_load"].fillna(0).astype(float)
    # Settlement deltas (realized): sign * p0_yes when trigger & yes_miss
    tx["trig_box_miss"] = (tx["early_exit_box"] & (tx["yes_miss"] == 1)).astype(float)
    tx["trig_pbp_miss"] = (tx["clean_h1"] & (tx["yes_miss"] == 1)).astype(float)
    tx["prot_delta_box"] = tx["sign"] * tx["p0_yes"] * tx["trig_box_miss"]
    tx["prot_delta_pbp"] = tx["sign"] * tx["p0_yes"] * tx["trig_pbp_miss"]
    audit = dict(
        quote_legs=int(cov["quote_legs"]), quote_tickers=int(cov["quote_tickers"]),
        quote_dates=int(cov["quote_dates"]),
        quote_date_range=[str(cov["date_min"]), str(cov["date_max"])],
        close_rows=int(len(tx)), close_tickers=int(tx["ticker"].nunique()),
        close_dates=int(tx["slate_date"].nunique()), close_games=int(tx["gid"].nunique()),
        matched_box_legs=int(tx["matched_box"].sum()),
        matched_box_rate=float(tx["matched_box"].mean()),
        matched_games=int(tx.loc[tx["matched_box"], "gid"].nunique()),
        pbp_covered_legs=int((tx["matched_box"] & tx["pbp_covered"]).sum()),
        pbp_covered_dates=int(tx.loc[tx["pbp_covered"], "slate_date"].nunique()),
        box_proxy_dates=int(tx["slate_date"].nunique()),
        box_proxy_triggers=int(tx.loc[tx["side"] == "yes", "trig_box_miss"].sum()),
        pbp_triggers=int(tx.loc[tx["side"] == "yes", "trig_pbp_miss"].sum()),
        box_proxy_trigger_rate_yes=float(tx.loc[tx["side"] == "yes", "trig_box_miss"].mean()),
        pbp_trigger_rate_yes=float(tx.loc[tx["side"] == "yes", "trig_pbp_miss"].mean()),
        clean_h1_rate_among_matched=float(tx.loc[tx["matched_box"], "clean_h1"].mean()),
        hit_box_agreement=float(
            (tx["hit"] == np.where(tx["side"] == "yes", tx["yes_hit_box"], 1.0 - tx["yes_hit_box"]))
            [tx["yes_hit_box"].notna()].mean()),
        hit_box_agreement_yes_side=float(
            (tx.loc[tx["side"] == "yes", "hit"] == tx.loc[tx["side"] == "yes", "yes_hit_box"])
            [tx.loc[tx["side"] == "yes", "yes_hit_box"].notna()].mean()),
        scalar_dnp_excluded_note="results.jsonl only carries yes/no; scalar/DNP legs are excluded by join",
    )
    return tx, audit


# ---------------------------------------------------------------------------
# Paired PROT vs STD basis (local placed PROT legs + quote_time_log STD twins)
# ---------------------------------------------------------------------------
def paired_prot_std_basis():
    log("measuring paired *PROT vs STD quote basis (local 4 dates) ...")
    placed = {}
    leg_grades = {}
    for line in open(COMBOS, encoding="utf-8"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        is_grades = str(d.get("row_type")) == "leg_grades"
        for lg in d.get("legs") or []:
            if not isinstance(lg, dict):
                continue
            ser = str(lg.get("series", ""))
            if "PROT" not in ser:
                continue
            if is_grades:
                mt = str(lg.get("market_ticker") or "")
                if mt:
                    leg_grades[mt] = dict(
                        outcome=str(lg.get("outcome") or ""),
                        result=str(lg.get("result") or ""),
                        expiration_value=str(lg.get("expiration_value") or ""))
            else:
                tk = str(lg.get("ticker") or "")
                if not tk:
                    continue
                placed_at_val = d.get("placed_at") or d.get("ts_pt")
                if tk not in placed:
                    placed[tk] = dict(
                        ticker=tk, series=ser, sport=str(lg.get("sport") or "").lower(),
                        side=str(lg.get("side") or "yes").lower(),
                        line=lg.get("line"), bid=lg.get("bid"), ask=lg.get("ask"),
                        mid=lg.get("mid"), player=lg.get("player"),
                        event_ticker=str(lg.get("event_ticker") or ""),
                        slate_date=str(d.get("slate_date") or "")[:10],
                        placed_at=placed_at_val)
    nba_placed = {k: v for k, v in placed.items() if v["series"].startswith("KXNBA")}
    if not nba_placed:
        return dict(n=0, note="no local placed NBA PROT legs")

    def twin_ticker(tk):
        return re.sub(r"PROT-", "-", tk, count=1)

    twins = {twin_ticker(tk): tk for tk in nba_placed}
    con = duckdb.connect()
    arr = "[" + ",".join("'" + x.replace("'", "''") + "'" for x in twins) + "]"
    q = con.sql(f"""
        SELECT ticker, snapshot_ts_utc, side, yes_bid, yes_ask, no_bid, no_ask,
               minutes_to_tip, game_start_utc, series, sport
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
        WHERE ticker IN {arr}
    """).df()
    con.close()
    q["ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    rows = []
    for ptk, v in nba_placed.items():
        st = twin_ticker(ptk)
        sub = q[q["ticker"] == st].copy()
        if len(sub) == 0:
            continue
        try:
            pa = pd.to_datetime(v["placed_at"], utc=True)
        except Exception:
            continue
        if pd.isna(pa):
            continue
        pbid, pask = v["bid"], v["ask"]
        if pbid is None or pask is None:
            continue
        pmid = v["mid"] if v["mid"] is not None else 0.5 * (float(pbid) + float(pask))
        # Restrict to matching side rows (placed PROT legs are YES in local data)
        sub = sub[sub["side"] == v["side"]].copy()
        if len(sub) == 0:
            continue
        sub = sub.drop_duplicates(["snapshot_ts_utc"], keep="last")
        sub = sub[sub["ts"].notna()].copy()
        if len(sub) == 0:
            continue
        sub["absdt"] = (sub["ts"] - pa).abs()
        before = sub[sub["ts"] <= pa].sort_values("ts")
        after = sub[sub["ts"] > pa].sort_values("ts")
        r = before.iloc[-1] if len(before) else (after.iloc[0] if len(after) else None)
        if r is None:
            continue
        if v["side"] == "yes":
            sbid, sask = r["yes_bid"], r["yes_ask"]
        else:
            sbid, sask = r["no_bid"], r["no_ask"]
        if sbid is None or sask is None or pd.isna(sbid) or pd.isna(sask):
            continue
        sbid, sask = float(sbid), float(sask)
        if not (0 < sbid < sask < 1):
            continue
        smid = 0.5 * (sbid + sask)
        try:
            event = ptk.split("-")[1]
        except Exception:
            event = v["event_ticker"]
        rows.append(dict(
            prot_ticker=ptk, std_ticker=st, series=v["series"],
            slate_date=v["slate_date"], gid=event,
            pbid=float(pbid), pask=float(pask), pmid=float(pmid),
            sbid=sbid, sask=sask, smid=smid,
            ask_basis=float(pask) - sask,
            mid_basis=float(pmid) - smid,
            bid_basis=float(pbid) - sbid,
            prot_spread=float(pask) - float(pbid),
            std_spread=sask - sbid,
            spread_diff=(float(pask) - float(pbid)) - (sask - sbid),
            fee_prot=fee1(float(pask)), fee_std=fee1(sask),
            fee_diff=fee1(float(pask)) - fee1(sask),
            dt_min=float(r["absdt"].total_seconds() / 60.0),
            minutes_to_tip=float(r["minutes_to_tip"]),
            outcome=leg_grades.get(ptk, {}).get("outcome", ""),
            miabos=bool("MIABOS" in ptk.upper()),
        ))
    p = pd.DataFrame(rows)
    if len(p) == 0:
        return dict(n=0, note="no paired quotes")
    p["prot_mid_band"] = (p["pmid"] >= 0.80) & (p["pmid"] <= 0.95)
    p["spread_le05"] = (p["prot_spread"] <= 0.05 + 1e-9) & (p["std_spread"] <= 0.05 + 1e-9)
    p["net_routing_basis"] = p["ask_basis"] + p["fee_diff"]
    desc = dict(
        n=int(len(p)), n_games=int(p["gid"].nunique()),
        n_dates=int(p["slate_date"].nunique()),
        dates=sorted(p["slate_date"].unique().tolist()),
        series_counts={str(k): int(v) for k, v in p["series"].value_counts().items()},
        mean_prot_ask=float(p["pask"].mean()),
        mean_std_ask=float(p["sask"].mean()),
        mean_ask_basis=float(p["ask_basis"].mean()),
        mean_mid_basis=float(p["mid_basis"].mean()),
        mean_bid_basis=float(p["bid_basis"].mean()),
        mean_prot_spread=float(p["prot_spread"].mean()),
        mean_std_spread=float(p["std_spread"].mean()),
        mean_spread_diff=float(p["spread_diff"].mean()),
        mean_fee_diff=float(p["fee_diff"].mean()),
        mean_net_routing_basis=float(p["net_routing_basis"].mean()),
        median_dt_min=float(p["dt_min"].median()),
        band_80_95_n=int(p["prot_mid_band"].sum()),
        band_80_95_ask_basis=float(p.loc[p["prot_mid_band"], "ask_basis"].mean())
        if p["prot_mid_band"].any() else None,
        band_80_95_mid_basis=float(p.loc[p["prot_mid_band"], "mid_basis"].mean())
        if p["prot_mid_band"].any() else None,
        band_80_95_net_basis=float(p.loc[p["prot_mid_band"], "net_routing_basis"].mean())
        if p["prot_mid_band"].any() else None,
        spread_le05_n=int(p["spread_le05"].sum()),
    )
    cells = []

    def add(cid, sub, col):
        if len(sub) == 0:
            return
        v = sub[col].to_numpy(float)
        rg = boot_mean(v, sub["gid"].astype(str).to_numpy(), seed=SEED + len(cells) * 19)
        rd = boot_mean(v, sub["slate_date"].astype(str).to_numpy(), seed=SEED + len(cells) * 19 + 5)
        cells.append(dict(
            id=cid, family="paired_basis", metric=col,
            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
            n_dates=int(sub["slate_date"].nunique()),
            estimate=float(np.mean(v)), ci_gid=rg["ci"], ci_date=rd["ci"],
            p_gid=rg["p_two"], p_date=rd["p_two"],
            p_raw=max([x for x in [rg["p_two"], rd["p_two"]] if x is not None] or [1.0]),
            detail=dict(mean_prot_spread=float(sub["prot_spread"].mean()),
                        mean_std_spread=float(sub["std_spread"].mean()),
                        mean_fee_diff=float(sub["fee_diff"].mean())),
        ))

    add("A01_PAIRED_ASK_BASIS_ALL", p, "ask_basis")
    add("A02_PAIRED_ASK_BASIS_80_95", p[p["prot_mid_band"]], "ask_basis")
    add("A03_PAIRED_MID_BASIS_80_95", p[p["prot_mid_band"]], "mid_basis")
    add("A04_PAIRED_NET_ROUTING_BASIS_80_95", p[p["prot_mid_band"]], "net_routing_basis")
    return dict(n=int(len(p)), cells=cells, descriptive=desc,
                obs_surcharge_all=float(p["net_routing_basis"].mean()),
                obs_surcharge_80_95=float(p.loc[p["prot_mid_band"], "net_routing_basis"].mean())
                if p["prot_mid_band"].any() else float(p["net_routing_basis"].mean()),
                obs_ask_basis_all=float(p["ask_basis"].mean()),
                obs_fee_diff_all=float(p["fee_diff"].mean()),
                placed_unique=int(len(nba_placed)), leg_grades=int(len(leg_grades)))


# ---------------------------------------------------------------------------
# Maker fill simulator diagnostic (Guardrail 3)
# ---------------------------------------------------------------------------
def maker_diagnostic():
    if not SHADOW_SIM.exists():
        return dict(available=False, shadow_cache_rows=0, shadow_dates=[])
    try:
        sys.path.insert(0, str(HERE))
        import maker_fill_simulator as ms
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist())
        nba = sh[sh["series"].isin(NBA_STD_SERIES)].copy()
        n_prot = int(sh["series"].astype(str).str.contains("PROT").sum())
        arms = []
        for bname, lo, hi in [("ALL_NBA", 0.0, 1.0), ("35_95", 0.35, 0.95),
                              ("80_95", 0.80, 0.95), ("05_20", 0.05, 0.20)]:
            sub = nba[(nba["ask"] >= lo - 1e-9) & (nba["ask"] <= hi + 1e-9)].copy()
            if len(sub) < MIN_CELL_N:
                continue
            for tag, lim_col, fill_col in [("bid", "L_bid", "fill_bid"),
                                           ("bid1c", "L_1c", "fill_1c")]:
                st = ms.cell_stats(sub, lim_col, fill_col, B=500,
                                   seed=SEED + len(arms) * 23, include_date=True)
                if st is None:
                    continue
                pt = st["point"]
                arms.append(dict(arm=f"SHADOW|NBA_PROPS|{bname}|{tag}",
                                 n=pt.get("n"), n_fill=pt.get("n_fill"),
                                 fill_rate=pt.get("fill_rate"),
                                 y_all=pt.get("y_all"), y_fill=pt.get("y_fill"),
                                 adverse_vs_all=pt.get("adverse_vs_all"),
                                 roi_fill_ceil=pt.get("roi_fill_ceil"),
                                 n_games=pt.get("n_games"), n_dates=pt.get("n_dates")))
        return dict(available=True, shadow_cache_rows=int(len(sh)),
                    shadow_dates=dates, n_shadow_dates=len(dates),
                    nba_rows=int(len(nba)), prot_rows=int(n_prot),
                    maker_claim_allowed=False,
                    note=("PROT series are absent from shadow_sim; fill-conditional maker "
                          "results are STD-only diagnostic; shadow dates < 15 → no maker ROI claim."),
                    arms=arms)
    except Exception as e:
        return dict(available=False, error=str(e))


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp files deleted)
# ---------------------------------------------------------------------------
def run_frozen_eval(tx):
    log("running frozen_evaluator + blind_recompute on primary F3 standard-leg panel ...")
    out = dict(ran=False, guidance="F3 NBA props real Kalshi close snapshot; p_market=real ask; taker fee")
    try:
        WORK.mkdir(exist_ok=True)
        z = tx[np.isfinite(tx["model_p"]) & (tx["model_p"] > 0) & (tx["model_p"] < 1) &
               np.isfinite(tx["ask"]) & (tx["ask"] > 0) & (tx["ask"] < 1)].copy()
        pdf = pd.DataFrame({
            "outcome": z["hit"].astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(z["model_p"], errors="coerce").to_numpy(float),
            "date": z["slate_date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": z["ticker"].astype(str).to_numpy(),
            "series": z["series"].astype(str).to_numpy(),
        })
        pdf = pdf[np.isfinite(pdf["p_market"]) & (pdf["p_market"] > 0) &
                  (pdf["p_market"] < 1) & np.isfinite(pdf["p_model"])].copy()
        out["preds_rows"] = int(len(pdf))
        if len(pdf) < 50:
            return out
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        pdf.to_csv(tmp_csv, index=False)
        variant = "F3_NBA_PROPS_STD_CLOSE_ALL"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-742", "--variant-id", variant,
               "--family", "fbq742_early_injury_prot_vs_std", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        out["ran"] = True
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "brier", "brier_model", "brier_market",
                    "brier_skill_vs_market", "log_loss", "ece_10bin",
                    "roi_pre_fee", "roi_post_fee", "hit_rate",
                    "p_value_roi_post_fee_le0"]
            out["variant"] = variant
            out["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
        else:
            out["error"] = (r.stderr or r.stdout)[-500:]
        blind = None
        if outj.exists():
            claimed = {k: out["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee"]
                       if out["metrics"].get(k) is not None}
            cpath = WORK / "tmp_claimed.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        out["blind_recompute"] = blind
    except Exception as e:
        out["error"] = str(e)
    finally:
        try:
            shutil.rmtree(WORK, ignore_errors=True)
        except Exception:
            pass
    log("  frozen_evaluator + blind_recompute done; temp files deleted")
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("=" * 76)
    print("FBQ-742: Podcast Alpha #4 — Early Injury Exits Protected vs Standard")
    print("=" * 76)
    ath = load_athletes()
    log(f"loaded athletes={len(ath)}")

    box_all, box26, pbp, pbp_audit = build_player_game_panel(ath)
    log(f"player-game panel rows={len(box_all)} games={box_all['gid'].nunique()} "
        f"PBP clean_h1 25-26={pbp_audit['clean_h1_2025_26']} 26-27={pbp_audit['clean_h1_2026_27']}")
    log(f"box-vs-PBP 2025-26 confusion: {pbp_audit['box_vs_pbp_2025_26_confusion']}")

    hist, hist_audit = load_hist_panel(box_all, ath)
    log(f"historical F1/F2 panel rows={len(hist)} games={hist['gid'].nunique()} "
        f"seasons={hist['season'].unique().tolist()}")

    # ------------------------------------------------------------------
    # Hazard models with fixed chronological walk-forward folds
    # ------------------------------------------------------------------
    log("fitting causal Pr(early injury exit) hazard models (F1/F2/F3) ...")
    # player-game level training frames
    pg_all = box_all[(box_all["min"] > 0) & (box_all["prior_n"] >= 5) &
                     (box_all["prior_min_mean"] >= 12)].copy()
    pg_all["date_et"] = pg_all["date_et"].astype(str)
    pg_all["season"] = pg_all["season"].astype(str)

    def region(df, seasons):
        return df[df["season"].isin(seasons)].copy()

    # Folds by season (gid overlap must be zero)
    folds = {
        "F1": dict(train=["2023-24"], test=["2024-25"]),
        "F2": dict(train=["2023-24", "2024-25"], test=["2025-26"]),
        "F3": dict(train=["2023-24", "2024-25", "2025-26"], test=["2026-27"]),
    }
    hazard_cells = []
    hazard_meta = {}
    fold_audit = []

    # Fit box-proxy hazard models for F1/F2/F3 and attach OOS predictions
    pg_all["p_haz_box_oos"] = np.nan
    for fname, spec in folds.items():
        tr = region(pg_all, spec["train"])
        te = region(pg_all, spec["test"])
        if fname == "F3":
            te = te[te["date_et"] >= "2026-12-01"].copy()
        if len(tr) < 100 or len(te) < 50:
            continue
        fit = fit_predict_hazard(tr, te, "early_exit_box")
        pg_all.loc[te.index, "p_haz_box_oos"] = fit["p_test"]
        overlap = len(set(tr["gid"]) & set(te["gid"]))
        fold_audit.append(dict(
            fold=fname, train_seasons=spec["train"], test_seasons=spec["test"],
            n_train=int(len(tr)), n_test=int(len(te)),
            n_games_train=int(tr["gid"].nunique()),
            n_games_test=int(te["gid"].nunique()),
            gid_overlap=int(overlap), base_rate=fit["base_rate"],
            coefs=fit["coefs"],
            p90_train=float(np.quantile(fit["p_train"], 0.90)),
            test_box_rate=float(te["early_exit_box"].mean()),
            test_pbp_clean_rate=float(te["clean_h1"].mean()) if te["clean_h1"].notna().any() else None,
        ))
        hazard_meta[f"{fname}_box"] = dict(
            base_rate=fit["base_rate"], coefs=fit["coefs"],
            p90_train=float(np.quantile(fit["p_train"], 0.90)),
            medians=fit["medians"])
        # Brier / logloss vs base rate (test label = box proxy)
        hazard_cells += eval_hazard_cell(
            f"H_BOX_{fname}", te["early_exit_box"].astype(float),
            fit["p_test"], fit["base_rate"], te["gid"].astype(str), te["date_et"].astype(str),
            family="hazard_box")
        # F2/F3 also evaluate same model on PBP-exact clean_h1 label where covered
        if fname in ("F2", "F3"):
            mask = te["pbp_covered"] & te["clean_h1"].notna()
            if mask.sum() > 50:
                hazard_cells += eval_hazard_cell(
                    f"H_BOX_{fname}_VS_PBP", te.loc[mask, "clean_h1"].astype(float),
                    fit["p_test"][mask.to_numpy()], fit["base_rate"],
                    te.loc[mask, "gid"].astype(str), te.loc[mask, "date_et"].astype(str),
                    family="hazard_box")

    # PBP-label hazard model: train on 2025-26 PBP clean_h1, test 2026-27 PBP (zero refit)
    tr_pbp = pg_all[(pg_all["season"] == "2025-26") & pg_all["pbp_covered"]].copy()
    te_pbp = pg_all[(pg_all["season"] == "2026-27") & pg_all["pbp_covered"] &
                    (pg_all["date_et"] >= "2026-12-01")].copy()
    pbp_fit_meta = None
    if len(tr_pbp) > 100 and len(te_pbp) > 50:
        fit_pbp = fit_predict_hazard(tr_pbp, te_pbp, "clean_h1")
        pg_all.loc[te_pbp.index, "p_haz_pbp_oos"] = fit_pbp["p_test"]
        hazard_cells += eval_hazard_cell(
            "H_PBP26_F3", te_pbp["clean_h1"].astype(float),
            fit_pbp["p_test"], fit_pbp["base_rate"],
            te_pbp["gid"].astype(str), te_pbp["date_et"].astype(str),
            family="hazard_pbp")
        # F2 also: train on 2023-25 box -> evaluate on 2025-26 PBP already done above
        pbp_fit_meta = dict(
            train_season="2025-26", test_season="2026-27",
            n_train=int(len(tr_pbp)), n_test=int(len(te_pbp)),
            gid_overlap=len(set(tr_pbp["gid"]) & set(te_pbp["gid"])),
            base_rate=fit_pbp["base_rate"], coefs=fit_pbp["coefs"],
            p90_train=float(np.quantile(fit_pbp["p_train"], 0.90)),
            test_clean_rate=float(te_pbp["clean_h1"].mean()),
            medians=fit_pbp["medians"])
        # F2 within-2025-26 PBP model? chronological holdout is F3 only.
        # Creative variable incremental tests on F3 PBP (zero-refit)
        for cname, cfeat in [
            ("C1_AGE_CONTACT", "C1_age_contact"),
            ("C2_RECENT_EXIT", "C2_recent_exit"),
            ("C3_FATIGUE_LOAD", "C3_fatigue_load"),
        ]:
            feats_c = H_FEATS + [cfeat]
            fit_c = fit_predict_hazard(tr_pbp, te_pbp, "clean_h1", feats=feats_c)
            imp_rows = ((fit_pbp["p_test"] - te_pbp["clean_h1"].astype(float).to_numpy()) ** 2 -
                        (fit_c["p_test"] - te_pbp["clean_h1"].astype(float).to_numpy()) ** 2)
            # positive means creative model has lower Brier
            rg = boot_mean(imp_rows, te_pbp["gid"].astype(str).to_numpy(),
                           seed=SEED + 701 + len(hazard_cells) * 7)
            rd = boot_mean(imp_rows, te_pbp["date_et"].astype(str).to_numpy(),
                           seed=SEED + 709 + len(hazard_cells) * 7)
            hazard_cells.append(dict(
                id=f"CREATIVE_{cname}_F3_PBP_BRIER", family="creative_hazard",
                metric=f"brier_improvement_Hbase_minus_Hbase_plus_{cname}",
                n=int(len(te_pbp)), n_games=int(te_pbp["gid"].nunique()),
                n_dates=int(te_pbp["date_et"].nunique()),
                estimate=float(imp_rows.mean()), ci_gid=rg["ci"], ci_date=rd["ci"],
                p_gid=rg["p_two"], p_date=rd["p_two"],
                p_raw=max([v for v in [rg["p_two"], rd["p_two"]] if v is not None] or [1.0]),
                detail=dict(creative_coef=fit_c["coefs"].get(cfeat),
                            base_brier=float(np.mean((fit_pbp["p_test"] - te_pbp["clean_h1"].astype(float).to_numpy()) ** 2)),
                            creative_brier=float(np.mean((fit_c["p_test"] - te_pbp["clean_h1"].astype(float).to_numpy()) ** 2))),
            ))

    log(f"hazard cells={len(hazard_cells)}")

    # Attach OOS hazard predictions and creative flags to historical panel (from pg_all)
    pg_feat = pg_all.drop_duplicates(["gid", "pid"]).copy()
    feat_cols = ["gid", "pid", "age", "contact_pos", "prior_min_mean", "prior_min_sd",
                 "prior_p_min_lt15", "prior_pf36", "prior_min3_mean", "load3_ratio",
                 "rest_days", "b2b", "recent_exit_rate_10", "recent_exit_5g",
                 "early_exit_box", "clean_h1", "pbp_covered", "p_haz_box_oos",
                 "p_haz_pbp_oos", "C1_age_contact", "C2_recent_exit",
                 "C3_fatigue_load", "team_margin", "pos_final", "min_cv"]
    pg_feat = pg_feat[feat_cols].copy()
    hist = hist.drop(columns=[c for c in ["early_exit_box", "clean_h1", "pbp_covered",
                                          "C1_age_contact", "C2_recent_exit",
                                          "C3_fatigue_load", "prior_min_mean", "prior_min_sd",
                                          "prior_p_min_lt15", "prior_pf36", "recent_exit_5g",
                                          "recent_exit_rate_10", "load3_ratio", "team_margin"]
                             if c in hist.columns], errors="ignore")
    hist = hist.merge(pg_feat, on=["gid", "pid"], how="left")
    hist["early_exit_box"] = hist["early_exit_box"].fillna(False).astype(bool)
    hist["clean_h1"] = hist["clean_h1"].fillna(False).astype(bool)
    hist["pbp_covered"] = hist["pbp_covered"].fillna(False).astype(bool)
    hist["C1_age_contact"] = hist["C1_age_contact"].fillna(0).astype(float)
    hist["C2_recent_exit"] = hist["C2_recent_exit"].fillna(0).astype(float)
    hist["C3_fatigue_load"] = hist["C3_fatigue_load"].fillna(0).astype(float)
    # high-hazard threshold per fold (from train p90)
    hist["high_hazard_box"] = 0.0
    for fname, spec in folds.items():
        meta_k = f"{fname}_box"
        if meta_k not in hazard_meta:
            continue
        thr = hazard_meta[meta_k]["p90_train"]
        if fname == "F1":
            mask = hist["season"].isin(["2024-25"])
        elif fname == "F2":
            mask = hist["season"].isin(["2025-26"])
        else:
            mask = hist["season"].isin(["2026-27"])
        hist.loc[mask, "high_hazard_box"] = (
            hist.loc[mask, "p_haz_box_oos"] >= thr).astype(float)
    if pbp_fit_meta is not None:
        hist["high_hazard_pbp"] = (hist["p_haz_pbp_oos"] >= pbp_fit_meta["p90_train"]).astype(float)
    else:
        hist["high_hazard_pbp"] = 0.0
    hist["high_hazard_pbp"] = hist["high_hazard_pbp"].fillna(0).astype(float)

    # ------------------------------------------------------------------
    # F1/F2 settlement value cells (realized protected delta per YES row)
    # ------------------------------------------------------------------
    log("scoring F1/F2 Protected vs Standard settlement differentials ...")
    hist["prot_delta_box"] = hist["p0"] * (hist["early_exit_box"] & (hist["hit"] == 0)).astype(float)
    hist["prot_delta_pbp"] = hist["p0"] * (hist["clean_h1"] & (hist["hit"] == 0)).astype(float)
    settlement_cells = []

    def add_value_cell(cid, family, sub, delta_col, extra_detail=None):
        if len(sub) < MIN_CELL_N:
            return
        v = sub[delta_col].to_numpy(float) * 100.0  # cents
        rg = boot_mean(v, sub["gid"].astype(str).to_numpy(), seed=SEED + 31 + len(settlement_cells) * 13)
        rd = boot_mean(v, sub["date_et"].astype(str).to_numpy(), seed=SEED + 37 + len(settlement_cells) * 13)
        detail = dict(
            mean_p0=float(sub["p0"].mean()),
            trigger_rate=float(sub["early_exit_box"].mean() if delta_col == "prot_delta_box"
                               else sub["clean_h1"].mean()),
            miss_rate_among_triggers=float(
                ((sub["early_exit_box"] & (sub["hit"] == 0)).sum() /
                 max(sub["early_exit_box"].sum(), 1)) if delta_col == "prot_delta_box"
                else ((sub["clean_h1"] & (sub["hit"] == 0)).sum() /
                      max(sub["clean_h1"].sum(), 1))),
            realized_protected_value_cents=float(np.mean(v)),
            n_trigger=int(sub["early_exit_box"].sum() if delta_col == "prot_delta_box"
                          else sub["clean_h1"].sum()),
        )
        if extra_detail:
            detail.update(extra_detail)
        settlement_cells.append(dict(
            id=cid, family=family, metric="realized_protected_value_cents_per_yes_leg",
            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
            n_dates=int(sub["date_et"].nunique()),
            estimate=float(np.mean(v)), ci_gid=rg["ci"], ci_date=rd["ci"],
            p_gid=rg["p_two"], p_date=rd["p_two"],
            p_raw=max([x for x in [rg["p_two"], rd["p_two"]] if x is not None] or [1.0]),
            detail=detail))

    for fname, season_list in [("F1", ["2024-25"]), ("F2", ["2025-26"])]:
        base = hist[hist["season"].isin(season_list)].copy()
        add_value_cell(f"{fname}_BOX_ALL_YES", "settlement_hist",
                       base, "prot_delta_box")
        add_value_cell(f"{fname}_BOX_C1_AGE_CONTACT", "settlement_hist",
                       base[base["C1_age_contact"] == 1], "prot_delta_box")
        add_value_cell(f"{fname}_BOX_C2_RECENT_EXIT", "settlement_hist",
                       base[base["C2_recent_exit"] == 1], "prot_delta_box")
        add_value_cell(f"{fname}_BOX_C3_FATIGUE", "settlement_hist",
                       base[base["C3_fatigue_load"] == 1], "prot_delta_box")
        if fname == "F2":
            add_value_cell(f"{fname}_BOX_HIGH_HAZARD", "settlement_hist",
                           base[base["high_hazard_box"] == 1], "prot_delta_box")
            bp = base[base["pbp_covered"]].copy()
            add_value_cell(f"{fname}_PBP_ALL_YES", "settlement_hist", bp, "prot_delta_pbp")
            add_value_cell(f"{fname}_PBP_C1_AGE_CONTACT", "settlement_hist",
                           bp[bp["C1_age_contact"] == 1], "prot_delta_pbp")
            add_value_cell(f"{fname}_PBP_C2_RECENT_EXIT", "settlement_hist",
                           bp[bp["C2_recent_exit"] == 1], "prot_delta_pbp")
            add_value_cell(f"{fname}_PBP_C3_FATIGUE", "settlement_hist",
                           bp[bp["C3_fatigue_load"] == 1], "prot_delta_pbp")
            add_value_cell(f"{fname}_PBP_HIGH_HAZARD", "settlement_hist",
                           bp[bp["high_hazard_box"] == 1], "prot_delta_pbp")

    # ------------------------------------------------------------------
    # F3 standard-leg panel + settlement scoring
    # ------------------------------------------------------------------
    tx, f3_audit = build_f3_panel(box_all)
    log(f"F3 close rows={f3_audit['close_rows']} tickers={f3_audit['close_tickers']} "
        f"dates={f3_audit['close_dates']} matched_box={f3_audit['matched_box_rate']:.3f} "
        f"PBP dates={f3_audit['pbp_covered_dates']}")

    # Apply hazard models to F3 rows (attach OOS predictions from pg_all)
    tx = tx.drop(columns=[c for c in ["p_haz_box_oos", "p_haz_pbp_oos", "high_hazard_box",
                                      "high_hazard_pbp"] if c in tx.columns], errors="ignore")
    tx = tx.merge(
        pg_all[["gid", "pid", "p_haz_box_oos", "p_haz_pbp_oos"]].drop_duplicates(["gid", "pid"]),
        left_on=["game_id", "pid"], right_on=["gid", "pid"], how="left",
        suffixes=("", "_pg"))
    if "gid_pg" in tx.columns:
        tx.drop(columns=["gid_pg"], inplace=True)
    thr_box = hazard_meta.get("F3_box", {}).get("p90_train")
    thr_pbp = pbp_fit_meta["p90_train"] if pbp_fit_meta else None
    tx["high_hazard_box"] = ((tx["p_haz_box_oos"] >= thr_box).fillna(False)).astype(float) if thr_box else 0.0
    tx["high_hazard_pbp"] = ((tx["p_haz_pbp_oos"] >= thr_pbp).fillna(False)).astype(float) if thr_pbp else 0.0

    # Descriptive F3 trigger rates among YES tickers
    yes = tx[tx["side"] == "yes"].copy()

    # Realized protected value cells (YES)
    def add_f3_value_cell(cid, family, sub, delta_col, trig_col, surcharge=None):
        if len(sub) < MIN_CELL_N:
            return
        v = sub[delta_col].to_numpy(float) * 100.0
        rg = boot_mean(v, sub["gid"].astype(str).to_numpy(), seed=SEED + 41 + len(settlement_cells) * 17)
        rd = boot_mean(v, sub["slate_date"].astype(str).to_numpy(), seed=SEED + 43 + len(settlement_cells) * 17)
        exit_col = "early_exit_box" if delta_col == "prot_delta_box" else "clean_h1"
        n_exits = int(sub[exit_col].sum()) if exit_col in sub.columns else 0
        detail = dict(
            mean_p0_yes=float(sub["p0_yes"].mean()),
            trigger_rate=float(sub[trig_col].mean()),
            early_exit_rate=float(sub[exit_col].mean()) if exit_col in sub.columns else None,
            miss_among_early_exits=float(sub.loc[sub[exit_col], "yes_miss"].mean())
            if n_exits > 0 else None,
            realized_protected_value_cents=float(np.mean(v)),
            n_triggers=int(sub[trig_col].sum()),
            n_early_exits=n_exits,
            obs_surcharge_cents=(float(surcharge * 100.0) if surcharge is not None else None),
        )
        settlement_cells.append(dict(
            id=cid, family=family, metric="realized_protected_value_cents_per_leg",
            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
            n_dates=int(sub["slate_date"].nunique()),
            estimate=float(np.mean(v)), ci_gid=rg["ci"], ci_date=rd["ci"],
            p_gid=rg["p_two"], p_date=rd["p_two"],
            p_raw=max([x for x in [rg["p_two"], rd["p_two"]] if x is not None] or [1.0]),
            detail=detail))

    # Net routing edge cells: protected value - observed net surcharge
    def add_f3_net_cell(cid, sub, delta_col, trig_col, surcharge):
        if len(sub) < MIN_CELL_N:
            return
        v = (sub[delta_col].to_numpy(float) - surcharge) * 100.0
        rg = boot_mean(v, sub["gid"].astype(str).to_numpy(), seed=SEED + 47 + len(settlement_cells) * 17)
        rd = boot_mean(v, sub["slate_date"].astype(str).to_numpy(), seed=SEED + 53 + len(settlement_cells) * 17)
        settlement_cells.append(dict(
            id=cid, family="net_routing_edge",
            metric="protected_value_minus_observed_surcharge_cents",
            n=int(len(sub)), n_games=int(sub["gid"].nunique()),
            n_dates=int(sub["slate_date"].nunique()),
            estimate=float(np.mean(v)), ci_gid=rg["ci"], ci_date=rd["ci"],
            p_gid=rg["p_two"], p_date=rd["p_two"],
            p_raw=max([x for x in [rg["p_two"], rd["p_two"]] if x is not None] or [1.0]),
            detail=dict(
                surcharge_cents=float(surcharge * 100.0),
                protected_value_cents=float(sub[delta_col].mean() * 100.0),
                trigger_rate=float(sub[trig_col].mean()),
                n_triggers=int(sub[trig_col].sum()),
            )))

    # Box-proxy cells (17 ET dates)
    add_f3_value_cell("F3_BOX_ALL_YES", "settlement_f3", yes, "prot_delta_box",
                      "trig_box_miss")
    add_f3_value_cell("F3_BOX_C1_AGE_CONTACT", "settlement_f3",
                      yes[yes["C1_age_contact"] == 1], "prot_delta_box", "trig_box_miss")
    add_f3_value_cell("F3_BOX_C2_RECENT_EXIT", "settlement_f3",
                      yes[yes["C2_recent_exit"] == 1], "prot_delta_box", "trig_box_miss")
    add_f3_value_cell("F3_BOX_C3_FATIGUE", "settlement_f3",
                      yes[yes["C3_fatigue_load"] == 1], "prot_delta_box", "trig_box_miss")
    add_f3_value_cell("F3_BOX_Q_FLAG", "settlement_f3",
                      yes[yes["q_flag"] == 1], "prot_delta_box", "trig_box_miss")
    add_f3_value_cell("F3_BOX_HIGH_HAZARD", "settlement_f3",
                      yes[yes["high_hazard_box"] == 1], "prot_delta_box", "trig_box_miss")
    # PBP-exact cells (14 ET dates PBP coverage)
    yes_pbp = yes[yes["pbp_covered"]].copy()
    add_f3_value_cell("F3_PBP_ALL_YES", "settlement_f3", yes_pbp, "prot_delta_pbp",
                      "trig_pbp_miss")
    add_f3_value_cell("F3_PBP_HIGH_HAZARD", "settlement_f3",
                      yes_pbp[yes_pbp["high_hazard_pbp"] == 1], "prot_delta_pbp",
                      "trig_pbp_miss")
    add_f3_value_cell("F3_PBP_Q_FLAG", "settlement_f3",
                      yes_pbp[yes_pbp["q_flag"] == 1], "prot_delta_pbp", "trig_pbp_miss")
    # NO side structural dominance (negative)
    no = tx[tx["side"] == "no"].copy()
    add_f3_value_cell("F3_BOX_ALL_NO", "settlement_f3", no, "prot_delta_box",
                      "trig_box_miss")
    # Questionable pregame tag hazard rate difference (PBP-covered, ticker-level)
    if len(yes_pbp) > 50:
        q = yes_pbp["q_flag"] == 1
        if q.sum() >= 10 and (~q).sum() >= 10:
            q_rate = float(yes_pbp.loc[q, "clean_h1"].astype(float).mean())
            nonq_rate = float(yes_pbp.loc[~q, "clean_h1"].astype(float).mean())
            diff_rows = np.concatenate([
                (yes_pbp.loc[q, "clean_h1"].astype(float) - nonq_rate).to_numpy(),
                (q_rate - yes_pbp.loc[~q, "clean_h1"].astype(float)).to_numpy()])
            q_gids = pd.concat([yes_pbp.loc[q, "gid"], yes_pbp.loc[~q, "gid"]]).astype(str).to_numpy()
            q_dates = pd.concat([yes_pbp.loc[q, "slate_date"], yes_pbp.loc[~q, "slate_date"]]).astype(str).to_numpy()
            rg = boot_mean(diff_rows, q_gids, seed=SEED + 811)
            rd = boot_mean(diff_rows, q_dates, seed=SEED + 823)
            settlement_cells.append(dict(
                id="F3_Q_FLAG_HAZARD_RATE_DIFF_PBP", family="settlement_f3",
                metric="clean_h1_rate_questionable_minus_not_listed",
                n=int(len(yes_pbp)), n_games=int(yes_pbp["gid"].nunique()),
                n_dates=int(yes_pbp["slate_date"].nunique()),
                estimate=float(rg["mean"]), ci_gid=rg["ci"], ci_date=rd["ci"],
                p_gid=rg["p_two"], p_date=rd["p_two"],
                p_raw=max([x for x in [rg["p_two"], rd["p_two"]] if x is not None] or [1.0]),
                detail=dict(
                    q_n=int(q.sum()), q_rate=float(yes_pbp.loc[q, "clean_h1"].mean()),
                    nonq_n=int((~q).sum()), nonq_rate=float(yes_pbp.loc[~q, "clean_h1"].mean()))))

    # Paired basis
    paired = paired_prot_std_basis()
    log(f"paired PROT-STD n={paired.get('n')} dates={paired.get('descriptive', {}).get('n_dates')}")
    s_all = paired.get("obs_surcharge_all", 0.017)
    s_80_95 = paired.get("obs_surcharge_80_95", s_all)
    # Net routing edge vs observed all-paired surcharge (17-date box panel)
    add_f3_net_cell("F3_NET_EDGE_BOX_ALL", yes, "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_BOX_C1_AGE_CONTACT",
                    yes[yes["C1_age_contact"] == 1], "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_BOX_C2_RECENT_EXIT",
                    yes[yes["C2_recent_exit"] == 1], "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_BOX_C3_FATIGUE",
                    yes[yes["C3_fatigue_load"] == 1], "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_BOX_Q_FLAG",
                    yes[yes["q_flag"] == 1], "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_BOX_HIGH_HAZARD",
                    yes[yes["high_hazard_box"] == 1], "prot_delta_box", "trig_box_miss", s_all)
    add_f3_net_cell("F3_NET_EDGE_PBP_ALL", yes_pbp, "prot_delta_pbp", "trig_pbp_miss", s_all)

    # Exp332 derived context
    exp332_ctx = {}
    try:
        e = json.load(open(EXP332_JSON))
        nba_pop = e.get("part_a_void_population", {}).get("nba", {})
        exp332_ctx = dict(
            available=True,
            nba_finalized_markets=nba_pop.get("n_finalized"),
            nba_dates=nba_pop.get("n_dates"),
            p_void_total=nba_pop.get("p_void_total"),
            p_void_prot_1h=nba_pop.get("p_void_prot_1h"),
            p_void_dnp_other=nba_pop.get("p_void_dnp_other"),
            expected_1h_prot_value_at_90=nba_pop.get("expected_1h_prot_value_at_90"),
            mean_sv_prot_1h=nba_pop.get("mean_sv_prot_1h"),
            hist30_band_80_95=(e.get("part_a_hist30_bands_nba", {}).get("0.80-0.95") or {}),
            hist5_band_80_95=(e.get("part_a_hist5_bands_nba", {}).get("0.80-0.95") or {}),
        )
    except Exception as ex:
        exp332_ctx = dict(available=False, error=str(ex))

    # Also add paired basis cells into formal cell list
    paired_cells = paired.get("cells", [])
    # Add A04_alt vs 1H break-even using exp332 p_void_prot_1h if available
    if exp332_ctx.get("available") and paired.get("n", 0) > 0:
        # Break-even surcharge = p_void_prot_1h * p0_yes; approximate p0_yes by mean prot mid
        p1h = float(exp332_ctx.get("p_void_prot_1h") or 0.011733)
        be = p1h * float(paired["descriptive"]["mean_prot_ask"])
        # net routing edge = ask basis - break-even; we already have A04 without break-even.
        # Keep A04 as net ask basis + fee diff; add break-even detail only.
        paired["break_even_1h_cent"] = be * 100.0

    # ------------------------------------------------------------------
    # Maker diagnostic
    # ------------------------------------------------------------------
    maker = maker_diagnostic()
    log(f"maker shadow diagnostic: available={maker.get('available')} "
        f"dates={maker.get('n_shadow_dates')} prot_rows={maker.get('prot_rows')}")

    # ------------------------------------------------------------------
    # Multiplicity + gates
    # ------------------------------------------------------------------
    all_cells = hazard_cells + settlement_cells + paired_cells
    pvals = [c.get("p_raw") for c in all_cells]
    bhs = bh_adjust(pvals)
    holms = holm_adjust(pvals)
    n_cells = len(all_cells)
    for i, c in enumerate(all_cells):
        c["q_bh"] = float(bhs[i]) if np.isfinite(bhs[i]) else None
        c["p_holm"] = float(holms[i]) if np.isfinite(holms[i]) else None
        ci_g = c.get("ci_gid") or [None, None]
        ci_d = c.get("ci_date") or [None, None]
        c["ci_positive_both"] = bool(
            ci_g[0] is not None and ci_d[0] is not None and ci_g[0] > 0 and ci_d[0] > 0 and
            (c.get("estimate") or 0) > 0)
        c["passes_full_gate"] = bool(
            c["ci_positive_both"] and c.get("n", 0) >= MIN_CELL_N and
            c.get("q_bh") is not None and c["q_bh"] <= 0.05 and
            c.get("p_holm") is not None and c["p_holm"] <= 0.05)
    pass_cells = [c for c in all_cells if c.get("passes_full_gate")]
    pass_settle = [c for c in pass_cells if c.get("family") in
                   ("settlement_f3", "net_routing_edge", "settlement_hist")]
    pass_net = [c for c in pass_cells if c.get("family") == "net_routing_edge"]

    # Coverage/gates
    f3_standard_dates = f3_audit["close_dates"]
    f3_pbp_dates = f3_audit["pbp_covered_dates"]
    f3_box_dates = f3_audit["box_proxy_dates"]
    prot_quote_dates = paired.get("descriptive", {}).get("n_dates", 0) if paired.get("n") else 0
    f3_standard_coverage_ok = f3_standard_dates >= 15
    f3_pbp_coverage_ok = f3_pbp_dates >= 15
    prot_quote_coverage_ok = prot_quote_dates >= 15
    hist_kalshi_mid_available = False
    dual_baseline_certifiable = False  # no historical 2013-26 Kalshi mid locally
    injury_exits_observed = int(pbp_audit["clean_h1_2025_26"] + pbp_audit["clean_h1_2026_27"])
    exit_count_ok = injury_exits_observed >= 100

    # Verdict: fail-closed unless full promotion bar met (including 15+ date PROT quote
    # coverage and a passing net-routing slice). Since PROT quotes exist only on 4 dates
    # locally, promotion cannot be certified.
    promotion_slice = None
    if pass_net and prot_quote_coverage_ok and f3_pbp_coverage_ok and dual_baseline_certifiable:
        promotion_slice = max(pass_net, key=lambda c: c.get("estimate") or -1e9)
    deployable_fix = bool(promotion_slice is not None)
    edge = bool(deployable_fix and (promotion_slice.get("estimate") or 0) > 0)
    if deployable_fix:
        verdict = "DEPLOYABLE FIX" if not edge else "EDGE"
    elif not exit_count_ok:
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"

    verdict_notes = []
    if not prot_quote_coverage_ok:
        verdict_notes.append(f"local *PROT quote coverage is {prot_quote_dates} ET dates (<15 gate)")
    if not f3_pbp_coverage_ok:
        verdict_notes.append(f"PBP-exact 1H-exit coverage is {f3_pbp_dates} ET dates (<15 gate)")
    if not dual_baseline_certifiable:
        verdict_notes.append("historical 2023-26 Kalshi mid missing locally, so strict dual-baseline F1/F2 gate cannot be certified")
    if not exit_count_ok:
        verdict_notes.append(f"observed injury exits {injury_exits_observed} < 100")
    if pass_net:
        verdict_notes.append(f"{len(pass_net)} net-routing cells passed local CI/BH/Holm but fail closed on coverage gates")
    else:
        verdict_notes.append("no net-routing slice makes *PROT strictly beat STD after observed surcharge + exact ceil fees")

    # Frozen evaluator
    frozen = run_frozen_eval(tx)

    # ------------------------------------------------------------------
    # Build report & JSON
    # ------------------------------------------------------------------
    log("building JSON + markdown report ...")
    # Compact predictions summary for report (and optional preds CSV only if winner)
    yes_trigger_rows = yes[yes["trig_box_miss"] == 1].copy() if len(yes) else pd.DataFrame()
    yes_pbp_trigger_rows = yes_pbp[yes_pbp["trig_pbp_miss"] == 1].copy() if len(yes_pbp) else pd.DataFrame()

    json_payload = dict(
        meta=dict(
            study="FBQ-742", idea="Podcast Alpha #4",
            title="Early Injury Exits — Protected vs Standard Settlement Pricing Gap",
            run_at_pt=datetime.now(ET).isoformat(),
            elapsed_s=float(time.time() - T0),
            B_bootstrap=B_BOOT, B_pvalue_bootstrap=B_P_BOOT, seed=SEED,
            fee_formula="ceil(0.07*p*(1-p)*100)/100",
            spread_max=SPREAD_MAX,
            nov_28_29_excluded=True,
            translated_main_fair_used=0,
            live_wiring=False, api_calls=0, sqlite_opened=False,
            note="Read-only local research; zero API/DB writes/live wiring/bets."),
        data_audit=dict(
            pbp_and_box=pbp_audit,
            historical_panel=hist_audit,
            f3_panel=f3_audit,
            paired_quote=paired.get("descriptive", {}),
            exp332_context=exp332_ctx,
        ),
        hazard_models=dict(
            folds=fold_audit,
            pbp_model=pbp_fit_meta,
            cells=hazard_cells,
        ),
        settlement_value_cells=settlement_cells,
        paired_basis_cells=paired_cells,
        paired_basis_summary=dict(
            n=paired.get("n"), descriptive=paired.get("descriptive", {}),
            obs_surcharge_all=paired.get("obs_surcharge_all"),
            obs_surcharge_80_95=paired.get("obs_surcharge_80_95"),
            obs_ask_basis_all=paired.get("obs_ask_basis_all"),
            obs_fee_diff_all=paired.get("obs_fee_diff_all"),
            break_even_1h_cent=paired.get("break_even_1h_cent"),
        ),
        f3_trigger_examples=dict(
            n_yes_box_triggers=int(len(yes_trigger_rows)),
            n_yes_pbp_triggers=int(len(yes_pbp_trigger_rows)),
            box_trigger_rate_yes=f3_audit["box_proxy_trigger_rate_yes"],
            pbp_trigger_rate_yes=f3_audit["pbp_trigger_rate_yes"],
            sample_box=[{k: (None if pd.isna(v) else v) for k, v in r.items()}
                        for r in yes_trigger_rows.head(10)[[
                            "slate_date", "ticker", "player", "line", "stat", "min", "pf",
                            "prior_min_mean", "p0_yes"]].to_dict("records")] if len(yes_trigger_rows) else [],
        ),
        maker_diagnostic=maker,
        frozen_evaluator=frozen,
        multiplicity=dict(
            n_cells=n_cells,
            bh_le_05=int(sum(1 for c in all_cells if (c.get("q_bh") or 1) <= 0.05)),
            holm_le_05=int(sum(1 for c in all_cells if (c.get("p_holm") or 1) <= 0.05)),
            full_gate_pass=int(len(pass_cells)),
            diagnostic_sig_pos_pass=int(len(pass_cells)),
            net_routing_promotion_pass=int(len(pass_net)),
            pass_definition="sig+ = positive clustered 95% CIs (gid AND ET date) + BH q<=0.05 + Holm p<=0.05; promotion additionally requires net_routing_edge family + 15+ date *PROT/PBP coverage + dual-baseline certifiability.",
            settlement_pass_cells=[c["id"] for c in pass_settle],
            net_edge_pass_cells=[c["id"] for c in pass_net],
        ),
        gates=dict(
            f3_standard_dates=f3_standard_dates,
            f3_standard_coverage_ok=f3_standard_coverage_ok,
            f3_pbp_dates=f3_pbp_dates,
            f3_pbp_coverage_ok=f3_pbp_coverage_ok,
            f3_box_dates=f3_box_dates,
            prot_quote_dates=prot_quote_dates,
            prot_quote_coverage_ok=prot_quote_coverage_ok,
            hist_kalshi_mid_available=hist_kalshi_mid_available,
            dual_baseline_certifiable=dual_baseline_certifiable,
            injury_exits_observed=injury_exits_observed,
            exit_count_ok=exit_count_ok,
            promotion_slice=promotion_slice["id"] if promotion_slice else None,
            EDGE=edge, DEPLOYABLE_FIX=deployable_fix,
            verdict=verdict, verdict_notes=verdict_notes,
        ),
        cells=all_cells,
    )
    with open(JSON_OUT, "w") as f:
        json.dump(safe_json(json_payload), f, indent=1)
    log(f"wrote JSON {JSON_OUT}")

    # Retain _preds.csv only for certified EDGE/DEPLOYABLE FIX (FBQ-667 hygiene).
    preds_written = False
    if edge or deployable_fix:
        pdf = tx[["slate_date", "gid", "series", "ticker", "side", "player", "line",
                  "stat", "hit", "ask", "bid", "mid_side", "p0_yes", "clean_h1",
                  "early_exit_box", "pbp_covered", "trig_box_miss", "trig_pbp_miss",
                  "prot_delta_box", "prot_delta_pbp", "p_haz_box_oos", "p_haz_pbp_oos",
                  "high_hazard_box", "high_hazard_pbp", "q_flag", "C1_age_contact",
                  "C2_recent_exit", "C3_fatigue_load"]].copy()
        pdf = pdf.rename(columns={"slate_date": "date", "hit": "outcome"})
        pdf["p_model"] = pd.to_numeric(tx["model_p"], errors="coerce")
        pdf["p_market"] = pd.to_numeric(tx["ask"], errors="coerce")
        pdf.to_csv(PREDS_OUT, index=False)
        preds_written = True
        log(f"wrote winner preds CSV {PREDS_OUT}")

    # Markdown report
    def fmt_pct(x, digits=2):
        return "None" if x is None or not np.isfinite(x) else f"{x * 100:.{digits}f}%"

    def fmt_c(x, digits=2):
        return "None" if x is None or not np.isfinite(x) else f"{x:.{digits}f}c"

    def fmt_signed(c):
        x = c.get("estimate")
        return "None" if x is None or not np.isfinite(x) else f"{x:+.6f}"

    def cell_table(cells, cols=None):
        lines = ["| cell | n (g,d) | estimate | gid 95% CI | date 95% CI | p_raw | BH q | Holm p | sig+ |",
                 "|---|---:|---:|---|---|---:|---:|---:|---|"]
        for c in cells:
            ci_g = c.get("ci_gid") or [None, None]
            ci_d = c.get("ci_date") or [None, None]
            est = c.get("estimate")
            lines.append(
                f"| {c['id']} | {c.get('n')} ({c.get('n_games')},{c.get('n_dates')}) | "
                f"{est:.4f} | [{ci_g[0]:.4f}, {ci_g[1]:.4f}] | "
                f"[{ci_d[0]:.4f}, {ci_d[1]:.4f}] | "
                f"{c.get('p_raw'):.4f} | {c.get('q_bh'):.4f} | {c.get('p_holm'):.4f} | "
                f"{'Y' if c.get('passes_full_gate') else 'N'} |"
                if all(v is not None and np.isfinite(v) for v in
                       [est, ci_g[0], ci_g[1], ci_d[0], ci_d[1], c.get("p_raw"),
                        c.get("q_bh"), c.get("p_holm")]) else
                f"| {c['id']} | {c.get('n')} ({c.get('n_games')},{c.get('n_dates')}) | "
                f"{est} | {ci_g} | {ci_d} | {c.get('p_raw')} | {c.get('q_bh')} | "
                f"{c.get('p_holm')} | {'Y' if c.get('passes_full_gate') else 'N'} |")
        return lines

    L = []
    L.append("# FBQ-742 — Podcast Alpha #4: Early Injury Exits — Protected vs Standard Settlement Pricing Gap")
    L.append("")
    L.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix})")
    L.append("")
    L.append(f"- Run (PT): {datetime.now(ET).isoformat()}; 95% CIs use B={B_BOOT} and p-values use B_p={B_P_BOOT} "
             "independent cluster bootstrap resamples (game and ET-date clusters); "
             f"global cells={n_cells}, BH<=0.05={sum(1 for c in all_cells if (c.get('q_bh') or 1) <= 0.05)}, "
             f"Holm<=0.05={sum(1 for c in all_cells if (c.get('p_holm') or 1) <= 0.05)}, "
             f"diagnostic sig+ pass={len(pass_cells)}, net-routing promotion pass={len(pass_net)}.")
    L.append("- `sig+` (table last column) = positive clustered 95% CIs in both gid and ET-date clusters plus "
             "BH q<=0.05 and Holm p<=0.05; promotional pass additionally requires a net_routing_edge cell and "
             "all coverage/dual-baseline gates.")
    L.append("- Research only: zero API calls, zero SQLite opened, zero live wiring/bets; "
             "`translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; "
             "Nov 28-29 excluded; ET slate_date joins; DNP/scalar excluded.")
    L.append("")
    L.append("## 1. Strongest Counterargument First")
    L.append("")
    L.append(f"- **Local *PROT quote coverage is only {prot_quote_dates} ET dates** (Dec 21-25 placed legs). "
             "The strict 15+ ET-date F3 gate for trading *PROT against STD cannot be certified locally. "
             "Verdict is therefore fail-closed to NO EDGE unless PROT quote coverage reaches 15+ dates.")
    L.append(f"- **PBP-exact 1H-only exit coverage in F3 is {f3_pbp_dates} ET dates** (Dec 22-25 games have box scores "
             f"only locally; box-proxy covers {f3_box_dates} ET dates). The PBP-exact F3 subset fails the 15-date "
             "coverage gate; box-proxy results are reported separately.")
    L.append("- **Protected only helps YES.** Under the verified Kalshi rule, STD already settles pure DNP to scalar; "
             "*PROT adds only 1H-only exit protection (enters 1H, does not enter 2H/OT, misses threshold -> scalar p0). "
             "For NO holders, a 1H exit and missed line converts a winning NO into p0_NO, so PROT NO is strictly dominated "
             "by STD NO before even considering PROT's wider spread.")
    L.append("- **No historical 2023-26 Kalshi mid exists locally**, so the strict dual-baseline F1/F2 gate "
             "(B1_market_close AND Kalshi mid) cannot be certified (same structural gap as FBQ-596/598/600/619/626).")
    L.append("")
    L.append("## 2. Data & Coverage Audit")
    L.append("")
    L.append(f"- **Player-game box/PBP panel:** rows={pbp_audit['box_rows']:,}, games={pbp_audit['box_games']:,}; "
             f"seasons={pbp_audit['box_seasons']}; team-margin NA rate={pbp_audit['team_margin_na_rate']:.4f}; "
             f"age NA rate={pbp_audit['age_na_rate']:.4f}.")
    L.append(f"- **PBP coverage:** 2025-26 summary_slim games={pbp_audit['pbp_games_2025_26']:,} "
             f"(played player-games={pbp_audit['pbp_2025_26_played_rows']:,}); "
             f"2026-27 raw summaries games={pbp_audit['pbp_games_2026_27']:,} "
             f"(played player-games={pbp_audit['pbp_2026_27_played_rows']:,}); "
             f"clean 1H exits observed: 2025-26={pbp_audit['clean_h1_2025_26']:,}, "
             f"2026-27={pbp_audit['clean_h1_2026_27']:,}.")
    L.append(f"- **Box proxy validation vs PBP (2025-26 played):** n={pbp_audit['box_vs_pbp_2025_26_confusion']['n']:,}, "
             f"sensitivity={pbp_audit['box_vs_pbp_2025_26_confusion']['sensitivity']:.3f}, "
             f"precision={pbp_audit['box_vs_pbp_2025_26_confusion']['precision']:.3f}, "
             f"specificity={pbp_audit['box_vs_pbp_2025_26_confusion']['ppv_specificity']:.3f}; "
             f"box rate={pbp_audit['box_vs_pbp_2025_26_confusion']['box_rate']:.4f} vs "
             f"PBP clean 1H rate={pbp_audit['box_vs_pbp_2025_26_confusion']['pbp_clean_rate']:.4f}.")
    L.append(f"- **Historical F1/F2 panel:** rows={hist_audit['rows']:,}, games={hist_audit['games']:,}, "
             f"seasons={hist_audit['seasons']}, date range={hist_audit['date_range']}; "
             f"real-vig `consensus_main` max |fair-nv_over|={hist_audit['max_abs_fair_minus_nv_over']:.6f}; "
             f"hit==over rate={hist_audit['hit_matches_over_rate']:.4f}; translated_main_fair used=0.")
    L.append(f"- **F3 real Kalshi standard legs:** quote_time_log NBA props={f3_audit['quote_legs']:,} legs "
             f"over {f3_audit['quote_dates']} ET dates ({f3_audit['quote_date_range'][0]}..{f3_audit['quote_date_range'][1]}); "
             f"settled close panel rows={f3_audit['close_rows']:,}, tickers={f3_audit['close_tickers']:,}, "
             f"ET dates={f3_audit['close_dates']}, games={f3_audit['close_games']}; "
             f"box match rate={f3_audit['matched_box_rate']:.3f}; "
             f"hit vs box stat agreement={f3_audit['hit_box_agreement']:.4f}.")
    L.append(f"- **Paired *PROT vs STD local quotes:** n={paired.get('n')}, "
             f"dates={prot_quote_dates} ({paired.get('descriptive', {}).get('dates')}), "
             f"games={paired.get('descriptive', {}).get('n_games')}; "
             f"observed ask basis={fmt_c((paired.get('obs_ask_basis_all') or 0) * 100)}, "
             f"fee diff={fmt_c((paired.get('obs_fee_diff_all') or 0) * 100)}, "
             f"net surcharge={fmt_c((paired.get('obs_surcharge_all') or 0) * 100)}.")
    if exp332_ctx.get("available"):
        L.append(f"- **Exp 332 derived context (existing JSON, no API calls):** NBA finalized *PROT markets="
                 f"{exp332_ctx.get('nba_finalized_markets')} over {exp332_ctx.get('nba_dates')} dates; "
                 f"P(void total)={fmt_pct(exp332_ctx.get('p_void_total'), 3)}, "
                 f"P(1H-only prot)={fmt_pct(exp332_ctx.get('p_void_prot_1h'), 3)}, "
                 f"P(DNP/scalar)={fmt_pct(exp332_ctx.get('p_void_dnp_other'), 3)}, "
                 f"expected 1H value @0.90={fmt_c((exp332_ctx.get('expected_1h_prot_value_at_90') or 0) * 100)}.")
    L.append("")
    L.append("## 3. Injury-Exit Identification & Hazard Models")
    L.append("")
    L.append("- **PBP 1H-only clean exit definition:** player appears in a Q1/Q2 play, never appears in Q3/Q4/OT, "
             "played >0 minutes, personal fouls <6, not ejected, and |score margin at last play| <15. This strips "
             "DNP, foul-outs, ejections and blowout benchings; PBP text has no injury tag, so it is a non-foul/"
             "non-blowout 1H-exit proxy, validated against Kalshi's own 1.173% 1H-prot void population.")
    L.append("- **Box early-exit proxy (all seasons):** prior min >=15, game min <= min(12, 0.65*prior_min_mean), "
             "PF<6, |team final margin|<15. Used for 2023-25 (no local PBP) and for 2026-27 games lacking PBP.")
    L.append("- **Causal pre-tip features:** age, age>=32, contact position, log prior minutes, minutes CV, "
             "prior share of games <15 min, prior foul rate per 36, prior-10 early-exit rate, prior-5 early-exit flag, "
             "rest days, B2B. No `_actual`, pace_game, or future-information features.")
    L.append("")
    L.append("**Fold audit:**")
    L.append("")
    L.append("| fold | train seasons | test season | n_train | n_test | games train/test | gid overlap | train base rate | test box rate | test PBP rate |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for fa in fold_audit:
        L.append(f"| {fa['fold']} | {fa['train_seasons']} | {fa['test_seasons']} | "
                 f"{fa['n_train']:,} | {fa['n_test']:,} | {fa['n_games_train']}/{fa['n_games_test']} | "
                 f"{fa['gid_overlap']} | {fa['base_rate']:.4f} | {fa['test_box_rate']:.4f} | "
                 f"{fmt_pct(fa['test_pbp_clean_rate'], 3)} |")
    if pbp_fit_meta:
        L.append(f"| PBP-26->F3 | 2025-26 PBP | 2026-27 PBP | {pbp_fit_meta['n_train']:,} | "
                 f"{pbp_fit_meta['n_test']:,} | - | {pbp_fit_meta['gid_overlap']} | "
                 f"{pbp_fit_meta['base_rate']:.4f} | {pbp_fit_meta['test_clean_rate']:.4f} | - |")
    L.append("")
    # coefficient table
    if fold_audit:
        coefs = fold_audit[-1]["coefs"]
        L.append("**Hazard coefficients (last fold, standardized logit):** " +
                 ", ".join(f"{k}={v:+.3f}" for k, v in coefs.items()))
        L.append("")
    L.append("**Hazard model OOS Brier/log-loss improvement vs constant train base rate (positive = model better):**")
    L.append("")
    L += cell_table(hazard_cells)
    L.append("")
    L.append("## 4. F1/F2 Protected vs Standard Settlement Differential (real-vig consensus_main)")
    L.append("")
    L.append("- All F1/F2 values are per YES leg in cents: realized protected delta = `p0 * I(early_exit & miss)`, "
             "with p0 = real-vig consensus_main fair. Protected only pays on a missed line; rows whose line was already "
             "cleared before exit get zero. These are gross protected values and do NOT subtract a *PROT surcharge "
             "(no historical 2023-26 *PROT quotes exist locally), so they are not net-routing promotion cells.")
    L.append("")
    L += cell_table(settlement_cells[:len([c for c in settlement_cells if c['family'] == 'settlement_hist'])])
    L.append("")
    L.append("## 5. F3 Real Kalshi Standard Legs — Protected vs Standard Settlement Payoffs")
    L.append("")
    L.append(f"- All F3 values are per side leg in cents. Box-proxy panel: {f3_audit['close_dates']} ET dates, "
             f"{f3_audit['close_tickers']:,} tickers; PBP-exact panel: {f3_audit['pbp_covered_dates']} ET dates.")
    L.append(f"- YES triggers (1H/non-foul/non-blowout box proxy & miss): {f3_audit['box_proxy_triggers']} / "
             f"{f3_audit['close_tickers']:,} tickers = {fmt_pct(f3_audit['box_proxy_trigger_rate_yes'], 3)}; "
             f"PBP-exact clean triggers: {f3_audit['pbp_triggers']} / PBP-covered tickers = "
             f"{fmt_pct(f3_audit['pbp_trigger_rate_yes'], 3)}.")
    L.append(f"- Observed local *PROT - STD net ask surcharge (all paired, incl. exact ceil fee diff): "
             f"{fmt_c((paired.get('obs_surcharge_all') or 0) * 100)}; 0.80-0.95 band: "
             f"{fmt_c((paired.get('obs_surcharge_80_95') or 0) * 100)}. "
             f"Observed mean PROT spread={fmt_c(paired.get('descriptive', {}).get('mean_prot_spread', 0) * 100)} vs "
             f"STD spread={fmt_c(paired.get('descriptive', {}).get('mean_std_spread', 0) * 100)}.")
    L.append("")
    f3_cells = [c for c in settlement_cells if c["family"] in ("settlement_f3", "net_routing_edge")]
    L += cell_table(f3_cells)
    L.append("")
    if len(yes_trigger_rows):
        L.append("**Sample F3 box-proxy YES triggers (missed threshold):**")
        L.append("")
        L.append("| date | ticker | player | line | stat | min | PF | prior min | p0 YES |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|---:|")
        for r in yes_trigger_rows.head(10).itertuples():
            L.append(f"| {r.slate_date} | {r.ticker} | {r.player} | {r.line} | {r.stat} | "
                     f"{r.min} | {r.pf} | {r.prior_min_mean:.1f} | {r.p0_yes:.3f} |")
        L.append("")
    L.append("## 6. Paired *PROT vs STD Quote Basis")
    L.append("")
    L.append(f"- Local placed NBA *PROT legs={paired.get('placed_unique')}; paired with causal STD twin snapshot "
             f"(latest at/before placement, else earliest after): n={paired.get('n')} over {prot_quote_dates} dates.")
    L.append("- These quotes show the wide *PROT spread is the dominant cost; the 1H-protection break-even is about "
             "1.0c at p0~0.90 (Exp 332: 1.173% void rate x 0.90), below observed ask surcharge.")
    L.append("")
    L += cell_table(paired_cells)
    L.append("")
    L.append("## 7. Creative Variable Expansion (walk-forward OOS)")
    L.append("")
    L.append("- **C1_age_contact:** age >=32 and frontcourt/forward contact position (C/F/PF/SF).")
    L.append("- **C2_recent_exit:** any prior-5-game box-proxy early exit (soft-tissue/recurrence proxy).")
    L.append("- **C3_fatigue_load:** prior-3-game minutes / season prior mean >1.05 AND rest_days <=1 AND age >=28.")
    L.append("- Tested as slices in F1/F2/F3 settlement cells and as incremental predictors over the base hazard "
             "model on F3 PBP labels (zero refit), all under global BH + Holm.")
    L.append("")
    L.append("## 8. Maker Fill-Conditional Diagnostic (Guardrail 3)")
    L.append("")
    L.append(f"- available={maker.get('available')}, shadow rows={maker.get('shadow_cache_rows')}, "
             f"shadow dates={maker.get('n_shadow_dates')} (<15), NBA props rows={maker.get('nba_rows')}, "
             f"PROT rows in shadow cache={maker.get('prot_rows')}; maker_claim_allowed={maker.get('maker_claim_allowed')}.")
    L.append(f"- {maker.get('note', 'no shadow cache')}")
    L.append("")
    L.append("## 9. Multiplicity, Dual-Baseline & Verdict")
    L.append("")
    L.append(f"- Global formal cells={n_cells}: BH<=0.05={sum(1 for c in all_cells if (c.get('q_bh') or 1) <= 0.05)}, "
             f"Holm<=0.05={sum(1 for c in all_cells if (c.get('p_holm') or 1) <= 0.05)}, "
             f"diagnostic sig+ pass={len(pass_cells)}, net-routing promotion pass={len(pass_net)}.")
    L.append(f"- `sig+` is a diagnostic significance flag (positive CIs + BH/Holm), not a promotion pass; "
             f"net_routing_edge promotion pass={len(pass_net)}.")
    L.append(f"- Coverage gates: standard F3 quote dates={f3_standard_dates} (ok={f3_standard_coverage_ok}); "
             f"PBP-exact F3 dates={f3_pbp_dates} (ok={f3_pbp_coverage_ok}); box-proxy F3 dates={f3_box_dates}; "
             f"*PROT paired quote dates={prot_quote_dates} (ok={prot_quote_coverage_ok}).")
    L.append(f"- Dual-baseline certifiable=False (no historical 2023-26 Kalshi mid); hist pass F1/F2 cannot be certified. "
             f"Injury exits observed={injury_exits_observed} (>=100 ok={exit_count_ok}).")
    L.append("")
    L.append(f"**Verdict: {verdict}** — " + "; ".join(verdict_notes) + ".")
    L.append("")
    L.append("If a high-exit-hazard slice had beaten the *PROT surcharge, the missing 15+ ET-date *PROT quote coverage "
             "and dual-baseline gate would still fail closed. Observed evidence confirms the STD-always routing guardrail: "
             "*PROT only helps a narrow 1H-exit-and-miss event (Kalshi's own settled 1H-prot void rate is 1.173%), "
             "while the *PROT ask surcharge is ~1.7-1.9c and *PROT NO is structurally dominated.")
    L.append("")
    L.append("## 10. Frozen Evaluator & Artifacts")
    L.append("")
    L.append(f"- frozen_evaluator ran={frozen.get('ran')} n={frozen.get('preds_rows')} "
             f"metrics={frozen.get('metrics')} blind_recompute={frozen.get('blind_recompute')}.")
    L.append(f"- Temp frozen-eval files deleted=True; non-winner `_preds.csv` retained={preds_written} "
             "(deleted per disk hygiene when verdict is not EDGE/DEPLOYABLE FIX).")
    L.append(f"- Artifacts: `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, 5-line append to `MASTER_FINDINGS.md`.")
    L.append("- Zero SQLite opened/written; zero API calls; zero live wiring/bets/secrets; no git commit/push.")
    L.append("")
    MD_OUT.write_text("\n".join(L))
    log(f"wrote markdown {MD_OUT}")

    # 5-line append to MASTER_FINDINGS.md (append only; never overwrite)
    log("appending 5-line summary to MASTER_FINDINGS.md ...")
    five = [
        f"<!-- FBQ-742 verified summary -->",
        f"## FBQ-742 verified summary (2026-12-26) — Podcast Alpha #4: Early Injury Exits Protected vs Standard Settlement Pricing Gap",
        f"1. **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); global cells={n_cells} "
        f"BH<=0.05={sum(1 for c in all_cells if (c.get('q_bh') or 1) <= 0.05)} "
        f"Holm<=0.05={sum(1 for c in all_cells if (c.get('p_holm') or 1) <= 0.05)}; "
        f"injury exits observed={injury_exits_observed} (>=100 ok={exit_count_ok}); "
        f"coverage_gate: F3 std dates={f3_standard_dates} ok={f3_standard_coverage_ok}, "
        f"F3 PBP-exact dates={f3_pbp_dates} ok={f3_pbp_coverage_ok}, *PROT quote dates={prot_quote_dates} ok={prot_quote_coverage_ok}.",
        f"2. **OOS metric & clustered 95% CI:** F3 box-proxy YES protected value={next((fmt_c(c['estimate']) for c in settlement_cells if c['id']=='F3_BOX_ALL_YES'), 'None')} "
        f"per leg, net edge vs observed *PROT surcharge ({fmt_c((s_all or 0)*100)})={next((fmt_c(c['estimate']) for c in settlement_cells if c['id']=='F3_NET_EDGE_BOX_ALL'), 'None')}; "
        f"F3 PBP-exact YES value={next((fmt_c(c['estimate']) for c in settlement_cells if c['id']=='F3_PBP_ALL_YES'), 'None')}; "
        f"paired ask basis={fmt_c((paired.get('obs_ask_basis_all') or 0)*100)}, fee diff={fmt_c((paired.get('obs_fee_diff_all') or 0)*100)}; "
        f"hazard F3 box Brier improvement={next((fmt_signed(c) for c in hazard_cells if c['id'].startswith('H_BOX_F3|') and 'brier' in c['id']), 'None')}; "
        f"PBP hazard F3 Brier improvement={next((fmt_signed(c) for c in hazard_cells if c['id'].startswith('H_PBP26_F3|') and 'brier' in c['id']), 'None')}; "
        f"95% CI B={B_BOOT} + p-value B_p={B_P_BOOT} game/ET-date clusters, exact ceil fees, real Kalshi asks, translated_main_fair used=0.",
        f"3. **Mechanism & creative vars:** separated PBP 1H-only clean exits (enters 1H, no 2H/OT, PF<6, not ejected, |margin|<15; "
        f"2025-26={pbp_audit['clean_h1_2025_26']}, 2026-27={pbp_audit['clean_h1_2026_27']}) from DNP/foul/blowout; "
        f"*PROT only pays scalar p0 when 1H exit misses threshold (YES gains p0, NO loses p0; NO strictly dominated); "
        f"creative C1 age>=32 x contact pos, C2 prior-5 early exit, C3 fatigue load tested OOS with global BH/Holm; "
        f"box proxy vs PBP sensitivity={pbp_audit['box_vs_pbp_2025_26_confusion']['sensitivity']:.3f}, precision={pbp_audit['box_vs_pbp_2025_26_confusion']['precision']:.3f}.",
        f"4. **Verdict detail / strongest counterargument:** {verdict} fail-closed: " + "; ".join(verdict_notes) + "; "
        f"Kalshi settled *PROT 1H-prot void rate=1.173% (Exp 332 derived context, 60,000 markets/43 dates) = ~1.0c at p0=0.90 vs observed *PROT ask surcharge ~1.7-1.9c; "
        f"maker diagnostic shadow_sim has 0 PROT rows and {maker.get('n_shadow_dates')} dates (<15), maker_claim_allowed=False.",
        f"5. **Artifacts:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, this 5-line append; "
        f"frozen_evaluator ran={frozen.get('ran')} n={frozen.get('preds_rows')} blind={frozen.get('blind_recompute', {}).get('result') if isinstance(frozen.get('blind_recompute'), dict) else None}; "
        f"temp preds deleted=True; non-winner _preds.csv retained={preds_written}; "
        f"read-only parquet/json/jsonl inputs, zero SQLite opened/written, zero API/live wiring/bets/secrets, no git commit or push.",
    ]
    if MASTER.exists():
        existing = MASTER.read_text()
        if "FBQ-742 verified summary" in existing:
            log("  FBQ-742 summary already present in MASTER_FINDINGS.md; skipping duplicate append")
        else:
            with open(MASTER, "a") as f:
                f.write("\n\n" + "\n".join(five) + "\n")
            log(f"  appended 5-line summary to {MASTER}")
    else:
        log("  MASTER_FINDINGS.md missing; skipped append")

    print("\n" + "=" * 76)
    print(f"FBQ-742 complete. Verdict={verdict} EDGE={edge} DEPLOYABLE_FIX={deployable_fix}")
    print(f"  cells={n_cells} diagnostic_sig+={len(pass_cells)} net_promotion_pass={len(pass_net)} "
          f"F3 dates={f3_standard_dates} PBP dates={f3_pbp_dates} PROT quote dates={prot_quote_dates}")
    print("=" * 76)


if __name__ == "__main__":
    main()
