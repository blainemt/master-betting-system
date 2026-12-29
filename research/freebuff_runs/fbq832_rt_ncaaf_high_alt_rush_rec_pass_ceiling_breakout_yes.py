#!/usr/bin/env python3
"""FBQ-832: Right-tail ceiling YES T8 -- NCAAF high-alt rushing, receiving and passing ceilings.

Research only. Zero live wiring. No bets/orders/RFQ/API calls. No SQLite writes.
Reads only local derived parquet / raw cfb JSONL / summary JSON / odds API parquet;
writes only inside research/freebuff_runs/.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm, skew

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research", "freebuff_runs")
WORK = os.path.join(HERE, "fbq832_work")
STEM = "fbq832_rt_ncaaf_high_alt_rush_rec_pass_ceiling_breakout_yes"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

CFB = os.path.join(ROOT, "data", "raw", "cfb")
PLAYERS = os.path.join(CFB, "players.jsonl")
GAMES = os.path.join(CFB, "games.jsonl")
SUMMARY_DIR = os.path.join(CFB, "summary")
ODDS_CLOSE_GLOB = os.path.join(ROOT, "data", "odds_api_historical", "event_odds",
                               "sport=ncaaf", "kind=close", "*.parquet")
QLOG_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
FS_PARLAY = os.path.join(HERE, "fs_parlay_legs.parquet")
ODDS_HIST = os.path.join(ROOT, "data", "odds_hist.db")
SHADOW_SIM = os.path.join(HERE, "fbq404_work", "shadow_sim.parquet")
MAKER_SIM_PATH = os.path.join(HERE, "maker_fill_simulator.py")
PAID_DIR = os.path.join(ROOT, "data", "_guardian_paid_feeds")

SEED = 8322026
B_BOOT = 2000
FEE_TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
T0 = time.time()

MARKETS = {
    "player_pass_yds": {"stat": "pass_yds", "short": "pass", "prior_mean": "prior_pass_mean",
                        "prior_sd": "prior_pass_sd"},
    "player_rush_yds": {"stat": "rush_yds", "short": "rush", "prior_mean": "prior_rush_mean",
                        "prior_sd": "prior_rush_sd"},
    "player_reception_yds": {"stat": "rec_yds", "short": "rec", "prior_mean": "prior_rec_mean",
                             "prior_sd": "prior_rec_sd"},
}
SHORT2MKT = {v["short"]: k for k, v in MARKETS.items()}

SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def log(msg):
    print(f"[FBQ-832 {time.time() - T0:7.1f}s] {msg}", flush=True)


def clean_json(o):
    if isinstance(o, dict):
        return {str(k): clean_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean_json(x) for x in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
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
    ok = np.isfinite(v)
    v = v[ok]
    clusters = pd.Series(clusters).astype(str).values[ok]
    cl = pd.factorize(clusters)[0]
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
    ok = np.isfinite(p) & np.isfinite(c)
    p, c = p[ok], c[ok]
    clusters = pd.Series(clusters).astype(str).values[ok]
    cl = pd.factorize(clusters)[0]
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


def name_sig(nm):
    s = str(nm).lower().replace("\u2019", "'")
    toks = [re.sub(r"[^a-z]", "", t) for t in s.split()]
    toks = [t for t in toks if t and t not in SUFFIX]
    if not toks:
        return None
    if len(toks) == 1:
        t = toks[0]
        return (t[0], t[1:]) if len(t) >= 2 else None
    return (toks[0][0], "".join(toks[1:]))


def am2dec(a):
    a = np.asarray(a, float)
    return np.where(a < 0, 1.0 + 100.0 / (-a), 1.0 + a / 100.0)


def parse_float(x):
    if x is None:
        return np.nan
    s = str(x).strip().replace(",", "").replace("%", "")
    if s in ("", "-", "NA", "nan", "None"):
        return np.nan
    try:
        return float(s)
    except Exception:
        return np.nan


def parse_record(x):
    # "14/30" -> (14, 30)
    if x is None:
        return (np.nan, np.nan)
    m = re.match(r"\s*(\d+)\s*/\s*(\d+)", str(x))
    if not m:
        return (np.nan, np.nan)
    return (float(m.group(1)), float(m.group(2)))


# ---------------------------------------------------------------------------
# 1. Parse ESPN summaries: events + team PBP + player PBP (targets/rushes)
# ---------------------------------------------------------------------------
TARGET_RE = re.compile(r"to #(\d+)\s+([A-Z][.\'][A-Za-z\'\-]+(?:\s+(?:Jr\.?|Sr\.?|II|III|IV|V))?)")
RUSH_RE = re.compile(r"#(\d+)\s+([A-Z][.\'][A-Za-z\'\-]+(?:\s+(?:Jr\.?|Sr\.?|II|III|IV|V))?)\s+(?:rush|sacked)")


def parse_summaries():
    p_ev = os.path.join(WORK, "summary_events.parquet")
    p_tp = os.path.join(WORK, "team_pbp.parquet")
    p_pp = os.path.join(WORK, "player_pbp.parquet")
    if os.path.exists(p_ev) and os.path.exists(p_tp) and os.path.exists(p_pp):
        return pd.read_parquet(p_ev), pd.read_parquet(p_tp), pd.read_parquet(p_pp)
    files = [f for f in sorted(glob.glob(os.path.join(SUMMARY_DIR, "*.json")))
             if not os.path.basename(f).endswith(".receipt.json")]
    ev_rows, tp_rows, pp_rows = [], [], []
    n_target_ok = n_target_all = n_rush_ok = n_rush_all = 0
    n_plays_total = 0
    for f in files:
        eid = os.path.basename(f).replace(".json", "")
        try:
            d = json.load(open(f))
        except Exception:
            continue
        try:
            comp = d["header"]["competitions"][0]
        except Exception:
            continue
        home = away = None
        hid = aid = None
        for c in comp.get("competitors", []):
            nm = c.get("team", {}).get("displayName", "")
            tid = str(c.get("team", {}).get("id", ""))
            if c.get("homeAway") == "home":
                home, hid = nm, tid
            elif c.get("homeAway") == "away":
                away, aid = nm, tid
        ev_rows.append({
            "eid": eid, "header_date_utc": comp.get("date"), "home_name": home,
            "away_name": away, "home_id": hid, "away_id": aid,
        })
        # roster per team from boxscore players (for PBP attribution)
        roster = {}       # (team_id, sig) -> player_id
        roster_ids = set()  # player_ids in this event
        for tm in d.get("boxscore", {}).get("players", []):
            tid = str(tm.get("team", {}).get("id", ""))
            for grp in tm.get("statistics", []):
                for ath in grp.get("athletes", []) or []:
                    info = ath.get("athlete", {}) or {}
                    nm = info.get("displayName") or ""
                    pid = str(info.get("id", "")) if info.get("id") is not None else None
                    if not nm or not pid:
                        continue
                    roster_ids.add(pid)
                    sig = name_sig(nm)
                    if sig:
                        roster.setdefault((tid, sig), pid)
        # aggregate team pbp
        tstat = {}

        def trow(tid):
            if tid not in tstat:
                tstat[tid] = {
                    "eid": eid, "team_id": str(tid), "rush_plays": 0, "rush_yds_pbp": 0.0,
                    "exp15": 0, "exp20": 0, "stuffed": 0, "tfl": 0,
                    "pass_att_pbp": 0, "pass_comp_pbp": 0, "pass_yds_pbp": 0.0,
                    "pass_exp20": 0, "sacks": 0, "sack_yds": 0.0, "hurries": 0,
                    "dropbacks": 0, "plays_scrimmage": 0, "targets_named": 0,
                }
            return tstat[tid]

        pstat = {}

        def prow(pid):
            if pid not in pstat:
                pstat[pid] = {
                    "eid": eid, "player_id": str(pid), "pbp_rush_att": 0,
                    "pbp_rush_yds": 0.0, "pbp_exp15": 0, "pbp_exp20": 0,
                    "pbp_targets": 0, "pbp_rec_exp20": 0,
                }
            return pstat[pid]

        plays = []
        for g in d.get("drives", {}).get("previous", []) or []:
            plays.extend(g.get("plays", []) or [])
        n_plays_total += len(plays)
        for p in plays:
            t = p.get("type", {}).get("text")
            txt = p.get("text") or ""
            y = p.get("statYardage")
            y = 0.0 if y is None else float(y)
            off = [tp.get("id") for tp in (p.get("teamParticipants") or [])
                   if tp.get("type") == "offense"]
            if not off:
                continue
            tid = str(off[0])
            a = trow(tid)
            if t in ("Rush", "Rushing Touchdown"):
                a["rush_plays"] += 1
                a["rush_yds_pbp"] += y
                a["exp15"] += int(y >= 15)
                a["exp20"] += int(y >= 20)
                a["stuffed"] += int(y <= 0)
                a["tfl"] += int(y < 0)
                a["plays_scrimmage"] += 1
                n_rush_all += 1
                m = RUSH_RE.search(txt)
                if m:
                    ab = m.group(2)
                    sig = name_sig(ab)
                    pid = roster.get((tid, sig)) if sig else None
                    if pid:
                        pr = prow(pid)
                        pr["pbp_rush_att"] += 1
                        pr["pbp_rush_yds"] += y
                        pr["pbp_exp15"] += int(y >= 15)
                        pr["pbp_exp20"] += int(y >= 20)
                        n_rush_ok += 1
            elif t == "Sack":
                a["sacks"] += 1
                a["sack_yds"] += y if y < 0 else -abs(y)
                a["dropbacks"] += 1
                a["plays_scrimmage"] += 1
                if "QB hurried by" in txt:
                    a["hurries"] += 1
            elif t in ("Pass Reception", "Pass Incompletion", "Passing Touchdown"):
                a["pass_att_pbp"] += 1
                a["dropbacks"] += 1
                a["plays_scrimmage"] += 1
                if "QB hurried by" in txt:
                    a["hurries"] += 1
                m = TARGET_RE.search(txt)
                pid = None
                if m:
                    n_target_all += 1
                    sig = name_sig(m.group(2))
                    pid = roster.get((tid, sig)) if sig else None
                    if pid:
                        n_target_ok += 1
                        a["targets_named"] += 1
                        prow(pid)["pbp_targets"] += 1
                if t in ("Pass Reception", "Passing Touchdown"):
                    a["pass_comp_pbp"] += 1
                    a["pass_yds_pbp"] += y
                    if y >= 20:
                        a["pass_exp20"] += 1
                        if pid:
                            prow(pid)["pbp_rec_exp20"] += 1
            elif t in ("Interception", "Pass Interception Return"):
                a["pass_att_pbp"] += 1
                a["dropbacks"] += 1
                a["plays_scrimmage"] += 1
                if "QB hurried by" in txt:
                    a["hurries"] += 1
        tp_rows.extend(tstat.values())
        pp_rows.extend(pstat.values())
    summary_events = pd.DataFrame(ev_rows)
    team_pbp = pd.DataFrame(tp_rows)
    player_pbp = pd.DataFrame(pp_rows)
    os.makedirs(WORK, exist_ok=True)
    summary_events.to_parquet(p_ev, index=False)
    team_pbp.to_parquet(p_tp, index=False)
    player_pbp.to_parquet(p_pp, index=False)
    log(f"parsed summaries={len(summary_events)} plays={n_plays_total} "
        f"target_map={n_target_ok}/{n_target_all} rush_map={n_rush_ok}/{n_rush_all}")
    return summary_events, team_pbp, player_pbp


# ---------------------------------------------------------------------------
# 2. Build team-game table (box scores + PBP) from games.jsonl
# ---------------------------------------------------------------------------
def build_team_game(summary_events, team_pbp):
    path = os.path.join(WORK, "team_game.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    complete_ids = set(summary_events["eid"])
    ev_meta = summary_events.set_index("eid").to_dict("index")
    rows = []
    with open(GAMES) as f:
        for line in f:
            g = json.loads(line)
            eid = str(g.get("event", ""))
            if eid not in complete_ids or not g.get("completed"):
                continue
            ko = g.get("kickoff")
            if not ko:
                ko = ev_meta.get(eid, {}).get("header_date_utc")
            ko_ts = pd.to_datetime(ko, utc=True, errors="coerce")
            if pd.isna(ko_ts):
                ko_ts = pd.to_datetime(g.get("date"), utc=True, errors="coerce")
            slate_et = ko_ts.tz_convert(ET).strftime("%Y-%m-%d") if not pd.isna(ko_ts) else g.get("date")
            meta = ev_meta.get(eid, {})
            for tm in g.get("teams", []) or []:
                st = tm.get("stats", {}) or {}
                c_att = parse_record(st.get("completionAttempts"))
                td = parse_record(st.get("thirdDownEff"))
                fd = parse_record(st.get("fourthDownEff"))
                poss = st.get("possessionTime") or ""
                poss_sec = np.nan
                m = re.match(r"(\d+):(\d+)", str(poss))
                if m:
                    poss_sec = int(m.group(1)) * 60 + int(m.group(2))
                rows.append({
                    "eid": eid, "team_id": str(tm.get("id", "")),
                    "opp_id": str(tm.get("opponent", "")), "abbr": tm.get("abbr"),
                    "home": bool(tm.get("home")), "team_name": tm.get("team_name"),
                    "score": parse_float(tm.get("score")),
                    "first_downs": parse_float(st.get("firstDowns")),
                    "third_conv": td[0], "third_att": td[1],
                    "fourth_conv": fd[0], "fourth_att": fd[1],
                    "total_yards": parse_float(st.get("totalYards")),
                    "net_pass_yds": parse_float(st.get("netPassingYards")),
                    "pass_comp": c_att[0], "pass_att": c_att[1],
                    "yards_per_pass": parse_float(st.get("yardsPerPass")),
                    "rush_yds": parse_float(st.get("rushingYards")),
                    "rush_att": parse_float(st.get("rushingAttempts")),
                    "ypc": parse_float(st.get("yardsPerRushAttempt")),
                    "turnovers": parse_float(st.get("turnovers")),
                    "ints": parse_float(st.get("interceptions")),
                    "fumbles_lost": parse_float(st.get("fumblesLost")),
                    "poss_sec": poss_sec,
                    "kickoff_utc": ko_ts, "slate_date_et": slate_et,
                    "season": g.get("season"), "neutral": bool(g.get("neutral")),
                    "indoor": g.get("indoor"),
                    "date_raw": g.get("date"),
                })
    tg = pd.DataFrame(rows)
    # attach display names from summary_events
    nm = {}
    for r in summary_events.itertuples():
        nm[(r.eid, str(r.home_id))] = r.home_name
        nm[(r.eid, str(r.away_id))] = r.away_name
    tg["team_name"] = [nm.get((r.eid, r.team_id)) or r.team_name for r in tg.itertuples()]
    tg["opp_name"] = [nm.get((r.eid, r.opp_id)) or r.get("opp_name") if hasattr(r, "get") else nm.get((r.eid, r.opp_id)) for r in tg.itertuples()]
    tg["opp_name"] = [nm.get((r.eid, r.opp_id)) for r in tg.itertuples()]
    # merge PBP team stats
    tp = team_pbp.copy()
    tp["team_id"] = tp["team_id"].astype(str)
    tg = tg.merge(tp, on=["eid", "team_id"], how="left")
    pbp_cols = ["rush_plays", "rush_yds_pbp", "exp15", "exp20", "stuffed", "tfl",
                "pass_att_pbp", "pass_comp_pbp", "pass_yds_pbp", "pass_exp20",
                "sacks", "sack_yds", "hurries", "dropbacks", "plays_scrimmage",
                "targets_named"]
    for c in pbp_cols:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    # QB carries from players.jsonl
    qb_carries = defaultdict(float)
    with open(PLAYERS) as f:
        for line in f:
            d = json.loads(line)
            if d.get("position") == "QB" and d.get("carries") is not None:
                qb_carries[(str(d["event"]), str(d["team"]))] += float(d["carries"])
    tg["qb_carries"] = [qb_carries.get((r.eid, r.team_id), 0.0) for r in tg.itertuples()]
    # derived offense rates
    tg["off_ypc"] = tg["rush_yds"] / tg["rush_att"].clip(lower=1)
    tg["off_ypa"] = tg["net_pass_yds"] / tg["pass_att"].clip(lower=1)
    tg["off_comp_rate"] = tg["pass_comp"] / tg["pass_att"].clip(lower=1)
    tg["off_exp15_rate"] = tg["exp15"] / tg["rush_plays"].clip(lower=1)
    tg["off_exp20_rate"] = tg["exp20"] / tg["rush_plays"].clip(lower=1)
    tg["off_stuffed_rate"] = tg["stuffed"] / tg["rush_plays"].clip(lower=1)
    tg["off_pressure_rate_allowed"] = (tg["sacks"] + tg["hurries"]) / tg["dropbacks"].clip(lower=1)
    tg["off_sack_rate_allowed"] = tg["sacks"] / tg["dropbacks"].clip(lower=1)
    tg["off_pass_exp20_rate"] = tg["pass_exp20"] / tg["pass_att_pbp"].clip(lower=1)
    tg["off_plays_pg"] = tg["plays_scrimmage"]
    tg["off_qb_rush_share"] = tg["qb_carries"] / tg["rush_att"].clip(lower=1)
    # defensive allowed = opponent offense
    off_cols = ["off_ypc", "off_ypa", "off_comp_rate", "off_exp15_rate", "off_exp20_rate",
                "off_stuffed_rate", "off_pressure_rate_allowed", "off_sack_rate_allowed",
                "off_pass_exp20_rate", "off_plays_pg", "off_qb_rush_share"]
    opp_map = {
        "off_ypc": "def_ypc_allowed", "off_ypa": "def_ypa_allowed",
        "off_comp_rate": "def_comp_rate_allowed", "off_exp15_rate": "def_exp15_rate_allowed",
        "off_exp20_rate": "def_exp20_rate_allowed",
        "off_pressure_rate_allowed": "def_pressure_rate",
        "off_sack_rate_allowed": "def_sack_rate_allowed",
        "off_pass_exp20_rate": "def_pass_exp20_rate_allowed",
        "off_plays_pg": "def_plays_allowed", "off_qb_rush_share": "def_qb_rush_share_allowed",
    }
    opp = tg[["eid", "team_id"] + off_cols + ["score"]].copy()
    opp = opp.rename(columns={**opp_map, "team_id": "opp_id", "score": "def_points_allowed"})
    tg = tg.merge(opp, on=["eid", "opp_id"], how="left")
    tg = tg.sort_values(["kickoff_utc", "eid", "team_id"]).reset_index(drop=True)
    os.makedirs(WORK, exist_ok=True)
    tg.to_parquet(path, index=False)
    log(f"team_game rows={len(tg)} events={tg['eid'].nunique()}")
    return tg


# ---------------------------------------------------------------------------
# 3. Build player-game table from players.jsonl (+ PBP targets/rushes)
# ---------------------------------------------------------------------------
def build_player_game(summary_events, player_pbp, team_game):
    path = os.path.join(WORK, "player_game.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    rows = []
    with open(PLAYERS) as f:
        for line in f:
            d = json.loads(line)
            rows.append({
                "eid": str(d.get("event")), "player_id": str(d.get("player_id")),
                "display": d.get("display"), "team_id": str(d.get("team")),
                "pos_raw": d.get("position"),
                "pass_yds": float(d["player_pass_yds"]) if d.get("player_pass_yds") is not None else 0.0,
                "pass_tds": float(d["player_pass_tds"]) if d.get("player_pass_tds") is not None else 0.0,
                "pass_comp": float(d["player_pass_completions"]) if d.get("player_pass_completions") is not None else 0.0,
                "pass_att": float(d["attempts"]) if d.get("attempts") is not None else 0.0,
                "rush_yds": float(d["player_rush_yds"]) if d.get("player_rush_yds") is not None else 0.0,
                "carries": float(d["carries"]) if d.get("carries") is not None else 0.0,
                "rec_yds": float(d["player_reception_yds"]) if d.get("player_reception_yds") is not None else 0.0,
                "receptions": float(d["player_receptions"]) if d.get("player_receptions") is not None else 0.0,
                "has_pass_field": d.get("player_pass_yds") is not None,
                "has_rush_field": d.get("player_rush_yds") is not None,
                "has_rec_field": d.get("player_reception_yds") is not None,
            })
    pg = pd.DataFrame(rows)
    # keep only non-UNK offensive rows in player_game (UNK are defensive depth rows)
    pg = pg[pg["pos_raw"] != "UNK"].copy()
    pg = pg.drop_duplicates(["eid", "player_id"])
    # merge player PBP
    pp = player_pbp.copy()
    if "player_id" not in pp.columns:
        pp = pd.DataFrame(columns=["eid", "player_id", "pbp_rush_att", "pbp_rush_yds",
                                   "pbp_exp15", "pbp_exp20", "pbp_targets", "pbp_rec_exp20"])
    pp["player_id"] = pp["player_id"].astype(str)
    pg = pg.merge(pp, on=["eid", "player_id"], how="left")
    for c in ["pbp_rush_att", "pbp_rush_yds", "pbp_exp15", "pbp_exp20", "pbp_targets", "pbp_rec_exp20"]:
        if c not in pg.columns:
            pg[c] = 0.0
        pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    # event timing from team_game
    ev_time = (team_game[["eid", "kickoff_utc", "slate_date_et", "season"]].drop_duplicates("eid"))
    pg = pg.merge(ev_time, on="eid", how="left")
    pg["mmdd"] = pd.to_datetime(pg["slate_date_et"], errors="coerce").dt.strftime("%m-%d")
    # team context: opp_id + box pass/rush attempts + prior team features attachment later
    ctx = team_game[["eid", "team_id", "opp_id", "team_name", "opp_name", "pass_att", "rush_att",
                     "net_pass_yds"]].rename(columns={
                         "pass_att": "team_pass_att_ctx", "rush_att": "team_rush_att_ctx",
                         "net_pass_yds": "team_net_pass_yds_ctx"})
    pg = pg.merge(ctx, on=["eid", "team_id"], how="left")
    # role flags used for model training populations
    pg["role_pass"] = (pg["pos_raw"] == "QB") | (pg["pass_att"] > 0)
    pg["role_rush"] = pg["pos_raw"].isin(["QB", "RUSH_PROXY"]) | (pg["carries"] > 0)
    pg["role_rec"] = pg["pos_raw"].isin(["REC_PROXY", "RUSH_PROXY"]) | (pg["receptions"] > 0)
    pg = pg.sort_values(["kickoff_utc", "eid", "team_id", "player_id"]).reset_index(drop=True)
    os.makedirs(WORK, exist_ok=True)
    pg.to_parquet(path, index=False)
    log(f"player_game rows={len(pg)} events={pg['eid'].nunique()} players={pg['player_id'].nunique()}")
    return pg


# ---------------------------------------------------------------------------
# 4. Strictly causal prior features (team, opponent, player, target/carry share)
# ---------------------------------------------------------------------------
TP_COLS = ["off_ypc", "off_ypa", "off_comp_rate", "off_exp15_rate", "off_exp20_rate",
           "off_stuffed_rate", "off_pressure_rate_allowed", "off_sack_rate_allowed",
           "off_pass_exp20_rate", "off_plays_pg", "off_qb_rush_share", "score",
           "def_ypc_allowed", "def_ypa_allowed", "def_comp_rate_allowed",
           "def_exp15_rate_allowed", "def_exp20_rate_allowed", "def_pressure_rate",
           "def_sack_rate_allowed", "def_pass_exp20_rate_allowed", "def_plays_allowed",
           "def_qb_rush_share_allowed", "def_points_allowed"]
TP_L3 = ["off_ypc", "off_exp15_rate", "def_ypc_allowed", "def_exp15_rate_allowed"]


def add_prior_features(team_game, player_game):
    p_tg = os.path.join(WORK, "team_game_p.parquet")
    p_pg = os.path.join(WORK, "player_game_p.parquet")
    if os.path.exists(p_tg) and os.path.exists(p_pg):
        return pd.read_parquet(p_tg), pd.read_parquet(p_pg)
    tg = team_game.copy()
    pg = player_game.copy()
    tg["team_id"] = tg["team_id"].astype(str)
    tg["opp_id"] = tg["opp_id"].astype(str)
    pg["team_id"] = pg["team_id"].astype(str)
    pg["opp_id"] = pg["opp_id"].astype(str)
    # pre-index rows by eid
    tg_idx = {e: list(g.index) for e, g in tg.groupby("eid")}
    pg_idx = {e: list(g.index) for e, g in pg.groupby("eid")}
    team_hist = defaultdict(list)          # team_id -> list of team-game dicts
    player_hist = defaultdict(list)        # player_id -> list of player-game dicts
    tt_hist = defaultdict(lambda: {"pass_att_sum": 0.0, "rush_att_sum": 0.0,
                                   "targets": defaultdict(float),
                                   "carries": defaultdict(float)})
    team_prior_rows = {}
    opp_prior_rows = {}
    pg_prior_rows = {}
    # helper to summarise a team history
    def tsummary(hist):
        d = {"n": len(hist)}
        if not hist:
            for c in TP_COLS:
                d[c] = np.nan
            for c in TP_L3:
                d["l3_" + c] = np.nan
            return d
        for c in TP_COLS:
            vals = [h.get(c) for h in hist]
            vals = [float(v) for v in vals if v is not None and np.isfinite(v)]
            d[c] = float(np.mean(vals)) if vals else np.nan
        for c in TP_L3:
            vals = [h.get(c) for h in hist[-3:]]
            vals = [float(v) for v in vals if v is not None and np.isfinite(v)]
            d["l3_" + c] = float(np.mean(vals)) if vals else np.nan
        return d

    # process events grouped by kickoff timestamp (no same-timestamp update before all scored)
    order_cols = ["kickoff_utc", "eid"]
    events_sorted = (tg[["kickoff_utc", "eid"]].drop_duplicates()
                     .sort_values(order_cols).reset_index(drop=True))
    for kt, grp in events_sorted.groupby("kickoff_utc", sort=True):
        eids = grp["eid"].tolist()
        # compute team and opponent priors
        for eid in eids:
            for i in tg_idx.get(eid, []):
                tid = tg.at[i, "team_id"]
                oid = tg.at[i, "opp_id"]
                ts = tsummary(team_hist[tid])
                os_ = tsummary(team_hist[oid])
                team_prior_rows[i] = ts
                opp_prior_rows[i] = os_
        # compute player priors
        for eid in eids:
            for i in pg_idx.get(eid, []):
                pid = pg.at[i, "player_id"]
                tid = pg.at[i, "team_id"]
                hist = player_hist[pid]
                n = len(hist)
                out = {"prior_n_games": n}
                for mkt, col in [("pass", "pass_yds"), ("rush", "rush_yds"), ("rec", "rec_yds")]:
                    vals = np.array([h[col] for h in hist], float) if n else np.array([])
                    out[f"prior_{mkt}_mean"] = float(vals.mean()) if n else np.nan
                    out[f"prior_{mkt}_sd"] = float(vals.std(ddof=1)) if n >= 2 else np.nan
                for key, col in [("prior_pass_att_mean", "pass_att"),
                                 ("prior_pass_comp_mean", "pass_comp"),
                                 ("prior_carries_mean", "carries"),
                                 ("prior_receptions_mean", "receptions"),
                                 ("prior_targets_mean", "pbp_targets"),
                                 ("prior_rush_att_pbp_mean", "pbp_rush_att")]:
                    vals = [h[col] for h in hist]
                    out[key] = float(np.mean(vals)) if n else 0.0
                ts = tt_hist[tid]
                out["prior_target_share"] = (ts["targets"].get(pid, 0.0) / max(ts["pass_att_sum"], 1.0)) \
                    if ts["pass_att_sum"] > 0 else 0.0
                out["prior_carry_share"] = (ts["carries"].get(pid, 0.0) / max(ts["rush_att_sum"], 1.0)) \
                    if ts["rush_att_sum"] > 0 else 0.0
                tot_rush_att = sum(h["pbp_rush_att"] for h in hist)
                tot_exp15 = sum(h["pbp_exp15"] for h in hist)
                out["prior_player_exp15_rate"] = (tot_exp15 / tot_rush_att) if tot_rush_att > 0 else 0.0
                tot_tgt = sum(h["pbp_targets"] for h in hist)
                tot_rec_exp20 = sum(h["pbp_rec_exp20"] for h in hist)
                out["prior_player_rec_exp20_rate"] = (tot_rec_exp20 / tot_tgt) if tot_tgt > 0 else 0.0
                tot_carries = sum(h["carries"] for h in hist)
                tot_rush_yds = sum(h["rush_yds"] for h in hist)
                out["prior_player_ypc"] = (tot_rush_yds / tot_carries) if tot_carries > 0 else np.nan
                tot_rec = sum(h["receptions"] for h in hist)
                tot_rec_yds = sum(h["rec_yds"] for h in hist)
                out["prior_player_ypr"] = (tot_rec_yds / tot_rec) if tot_rec > 0 else np.nan
                out["prior_player_ypt"] = (tot_rec_yds / tot_tgt) if tot_tgt > 0 else np.nan
                pg_prior_rows[i] = out
        # update histories after all features for this timestamp are stored
        for eid in eids:
            for i in tg_idx.get(eid, []):
                tid = tg.at[i, "team_id"]
                team_hist[tid].append(tg.loc[i].to_dict())
            for i in pg_idx.get(eid, []):
                pid = pg.at[i, "player_id"]
                tid = pg.at[i, "team_id"]
                rowd = pg.loc[i].to_dict()
                player_hist[pid].append(rowd)
                tt_hist[tid]["targets"][pid] += float(pg.at[i, "pbp_targets"])
                tt_hist[tid]["carries"][pid] += float(pg.at[i, "carries"])
            for i in tg_idx.get(eid, []):
                tid = tg.at[i, "team_id"]
                tt_hist[tid]["pass_att_sum"] += float(tg.at[i, "pass_att"]) if np.isfinite(tg.at[i, "pass_att"]) else 0.0
                tt_hist[tid]["rush_att_sum"] += float(tg.at[i, "rush_att"]) if np.isfinite(tg.at[i, "rush_att"]) else 0.0

    # attach arrays to team_game
    for c in TP_COLS:
        tg[f"team_prior_{c}"] = [team_prior_rows.get(i, {}).get(c, np.nan) for i in tg.index]
        tg[f"opp_prior_{c}"] = [opp_prior_rows.get(i, {}).get(c, np.nan) for i in tg.index]
    for c in TP_L3:
        tg[f"team_prior_l3_{c}"] = [team_prior_rows.get(i, {}).get("l3_" + c, np.nan) for i in tg.index]
        tg[f"opp_prior_l3_{c}"] = [opp_prior_rows.get(i, {}).get("l3_" + c, np.nan) for i in tg.index]
    tg["team_prior_n_games"] = [team_prior_rows.get(i, {}).get("n", 0) for i in tg.index]
    tg["opp_prior_n_games"] = [opp_prior_rows.get(i, {}).get("n", 0) for i in tg.index]
    # attach player priors
    pp_cols = ["prior_n_games", "prior_pass_mean", "prior_pass_sd", "prior_rush_mean",
               "prior_rush_sd", "prior_rec_mean", "prior_rec_sd", "prior_pass_att_mean",
               "prior_pass_comp_mean", "prior_carries_mean", "prior_receptions_mean",
               "prior_targets_mean", "prior_rush_att_pbp_mean", "prior_target_share",
               "prior_carry_share", "prior_player_exp15_rate", "prior_player_rec_exp20_rate",
               "prior_player_ypc", "prior_player_ypr", "prior_player_ypt"]
    for c in pp_cols:
        pg[c] = [pg_prior_rows.get(i, {}).get(c, np.nan) for i in pg.index]
    pg["prior_n_games"] = pd.to_numeric(pg["prior_n_games"], errors="coerce").fillna(0).astype(int)
    # merge team prior / opp prior features into player_game for candidate masks in train
    team_prior_cols = [f"team_prior_{c}" for c in TP_COLS] + [f"team_prior_l3_{c}" for c in TP_L3]
    opp_prior_cols = [f"opp_prior_{c}" for c in TP_COLS] + [f"opp_prior_l3_{c}" for c in TP_L3]
    tg_attach = tg[["eid", "team_id", "team_prior_n_games", "opp_prior_n_games"] +
                   team_prior_cols + opp_prior_cols].copy()
    pg = pg.merge(tg_attach, on=["eid", "team_id"], how="left")
    os.makedirs(WORK, exist_ok=True)
    tg.to_parquet(p_tg, index=False)
    pg.to_parquet(p_pg, index=False)
    log(f"prior features built tg={len(tg)} pg={len(pg)}")
    return tg, pg


# candidate features computed identically on player_game (train) and panel (test)
def add_candidate_cols(df):
    def col(name, default=np.nan):
        return pd.to_numeric(df[name], errors="coerce") if name in df.columns else pd.Series(default, index=df.index, dtype=float)
    out = df.copy()
    out["oline_talent_gap"] = col("team_prior_off_ypc") - col("opp_prior_def_ypc_allowed")
    out["team_explosive15_prior"] = col("team_prior_off_exp15_rate")
    out["player_explosive15_prior"] = col("prior_player_exp15_rate")
    out["opp_rush_ypc_allowed_prior"] = col("opp_prior_def_ypc_allowed")
    out["qb_mobile_share_prior"] = col("prior_carry_share")
    out["opp_pressure_rate_prior"] = col("opp_prior_def_pressure_rate")
    out["qb_mobile_x_pressure"] = out["qb_mobile_share_prior"] * out["opp_pressure_rate_prior"]
    out["pass_protection_prior"] = col("team_prior_off_pressure_rate_allowed")
    out["wr1_target_share_prior"] = col("prior_target_share")
    out["opp_pass_weakness_prior"] = col("opp_prior_def_ypa_allowed")
    out["wr1_x_weak_cov"] = out["wr1_target_share_prior"] * out["opp_pass_weakness_prior"]
    out["team_pass_exp20_prior"] = col("team_prior_off_pass_exp20_rate")
    return out


# ---------------------------------------------------------------------------
# 5. Assemble NCAAF prop panel (real-vig consensus main lines, Dec 15-26 2026)
# ---------------------------------------------------------------------------
TEAM_FIX = {"Appalachian State Mountaineers": "App State Mountaineers",
            "Louisiana Ragin Cajuns": "Louisiana Ragin' Cajuns"}


def build_prop_panel(summary_events, team_game_p, player_game_p):
    path = os.path.join(WORK, "panel.parquet")
    if os.path.exists(path):
        return pd.read_parquet(path)
    fs = sorted(glob.glob(ODDS_CLOSE_GLOB))
    dfs = [pd.read_parquet(f) for f in fs]
    raw = pd.concat(dfs, ignore_index=True)
    pp = raw[raw["player"].notna()].copy()
    pp = pp[pp["market"].isin(list(MARKETS.keys()))].copy()
    pp["price"] = pd.to_numeric(pp["price"], errors="coerce")
    pp["point"] = pd.to_numeric(pp["point"], errors="coerce")
    pv = pp.pivot_table(index=["event_id", "market", "player", "bookmaker", "point"],
                        columns="outcome", values="price", aggfunc="first").reset_index()
    for c in ["Over", "Under"]:
        if c not in pv.columns:
            pv[c] = np.nan
    two = pv[pv["Over"].notna() & pv["Under"].notna()].copy()
    two["po"] = 1.0 / am2dec(two["Over"])
    two["pu"] = 1.0 / am2dec(two["Under"])
    two["p_over_nv"] = two["po"] / (two["po"] + two["pu"])
    two["ask_over"] = two["po"]
    two["ask_under"] = two["pu"]
    two["overround"] = two["po"] + two["pu"] - 1.0
    # canonical point = modal two-sided point (ties: closest to median, then lower)
    cons_rows = []
    for (ev, mkt, pl), g in two.groupby(["event_id", "market", "player"], sort=False):
        vc = g.groupby("point")["bookmaker"].nunique()
        mx = vc.max()
        cands = vc[vc == mx].index.tolist()
        med = float(g["point"].median())
        cands.sort(key=lambda x: (abs(float(x) - med), float(x)))
        cp = cands[0]
        gc = g[g["point"] == cp]
        p_market = float(gc["p_over_nv"].mean())
        ask = float(gc["ask_over"].mean())
        under_ask = float(gc["ask_under"].mean())
        cons_rows.append({
            "event_id": ev, "market": mkt, "player": pl, "line": float(cp),
            "p_market": p_market, "ask": ask, "under_ask": under_ask,
            "spread": ask - p_market, "n_books": int(gc["bookmaker"].nunique()),
            "best_ask": float(gc["ask_over"].min()),
            "overround": float(gc["overround"].mean()),
            "n_points_books": int(g["point"].nunique()),
            "n_books_all": int(g["bookmaker"].nunique()),
        })
    panel = pd.DataFrame(cons_rows)
    # event meta
    ev_meta = (pp.groupby("event_id").agg(home_team=("home_team", "first"),
                                           away_team=("away_team", "first"),
                                           commence_time=("commence_time", "first")).reset_index())
    panel = panel.merge(ev_meta, on="event_id", how="left")
    # map odds event_id -> ESPN eid
    smap = defaultdict(list)
    for r in summary_events.itertuples():
        key = tuple(sorted([str(r.home_name), str(r.away_name)]))
        smap[key].append((str(r.eid), pd.to_datetime(r.header_date_utc, utc=True, errors="coerce")))
    def map_event(row):
        h = TEAM_FIX.get(row["home_team"], row["home_team"])
        a = TEAM_FIX.get(row["away_team"], row["away_team"])
        key = tuple(sorted([str(h), str(a)]))
        cands = smap.get(key, [])
        if not cands:
            return None
        ct = pd.to_datetime(row["commence_time"], utc=True, errors="coerce")
        if len(cands) == 1 or pd.isna(ct):
            return cands[0][0]
        cands.sort(key=lambda x: abs((x[1] - ct).total_seconds()) if not pd.isna(x[1]) else 1e18)
        return cands[0][0]
    panel["eid"] = panel.apply(map_event, axis=1)
    n_unmatched_ev = int(panel["eid"].isna().sum())
    panel = panel[panel["eid"].notna()].copy()
    panel["gid"] = panel["eid"].astype(str)
    panel["commence_utc"] = pd.to_datetime(panel["commence_time"], utc=True, errors="coerce")
    panel["slate_date_et"] = panel["commence_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    panel["mmdd"] = pd.to_datetime(panel["slate_date_et"], errors="coerce").dt.strftime("%m-%d")
    panel["market_short"] = panel["market"].map({k: v["short"] for k, v in MARKETS.items()})
    # event-player lookup from player_game_p (non-UNK rows)
    evsig = defaultdict(dict)
    for r in player_game_p.itertuples():
        sig = name_sig(r.display)
        if sig and sig not in evsig[str(r.eid)]:
            evsig[str(r.eid)][sig] = str(r.player_id)
    pid_col = []
    for r in panel.itertuples():
        sig = name_sig(r.player)
        pid = evsig.get(str(r.eid), {}).get(sig) if sig else None
        pid_col.append(pid)
    panel["player_id"] = pid_col
    panel["dnp"] = panel["player_id"].isna()
    # merge player prior/team prior features via (eid, player_id)
    pg = player_game_p.copy()
    feature_cols = [c for c in pg.columns if c.startswith("prior_") or c.startswith("team_prior_") or c.startswith("opp_prior_")]
    keep = ["eid", "player_id", "display", "team_id", "opp_id", "team_name", "opp_name", "pos_raw"] + feature_cols
    pg_keep = pg[keep].drop_duplicates(["eid", "player_id"]).copy()
    pg_keep["player_id"] = pg_keep["player_id"].astype(str)
    panel["player_id"] = panel["player_id"].astype(object)
    panel = panel.merge(pg_keep, on=["eid", "player_id"], how="left")
    # outcome actual
    def get_actual(row):
        if pd.isna(row.get("player_id")) or not row.get("display"):
            return np.nan
        stat_col = MARKETS[row["market"]]["stat"]
        return float(row[stat_col]) if stat_col in row and row[stat_col] is not None and np.isfinite(row[stat_col]) else 0.0
    # merge raw stat columns from pg (they are not in feature cols, so pull separately)
    stat_cols = ["eid", "player_id", "pass_yds", "rush_yds", "rec_yds", "pass_att", "carries", "receptions", "pbp_targets", "pbp_rush_att", "pbp_exp15"]
    pg_stats = pg[stat_cols].drop_duplicates(["eid", "player_id"]).copy()
    pg_stats["player_id"] = pg_stats["player_id"].astype(str)
    panel = panel.merge(pg_stats, on=["eid", "player_id"], how="left")
    act = np.full(len(panel), np.nan)
    for i, r in enumerate(panel.itertuples()):
        if pd.isna(r.player_id):
            continue
        sc = MARKETS[r.market]["stat"]
        v = getattr(r, sc, np.nan)
        act[i] = float(v) if np.isfinite(v) else 0.0
    panel["actual"] = act
    panel["y"] = np.where(np.isfinite(panel["actual"]) & (panel["actual"] > panel["line"]), 1.0, np.where(np.isfinite(panel["actual"]), 0.0, np.nan))
    # selected prior mean/sd by market, line-minus-prior-mean and z-line
    pm_map = {k: v["prior_mean"] for k, v in MARKETS.items()}
    ps_map = {k: v["prior_sd"] for k, v in MARKETS.items()}
    panel["prior_mean_mkt"] = np.nan
    panel["prior_sd_mkt"] = np.nan
    for mkt in MARKETS:
        mask = panel["market"] == mkt
        panel.loc[mask, "prior_mean_mkt"] = pd.to_numeric(panel.loc[mask, pm_map[mkt]], errors="coerce")
        panel.loc[mask, "prior_sd_mkt"] = pd.to_numeric(panel.loc[mask, ps_map[mkt]], errors="coerce")
    panel["line_minus_prior_mean"] = panel["line"] - panel["prior_mean_mkt"]
    panel = add_candidate_cols(panel)
    os.makedirs(WORK, exist_ok=True)
    panel.to_parquet(path, index=False)
    log(f"prop panel consensus rows={len(panel)} events={panel['eid'].nunique()} "
        f"et_dates={panel['slate_date_et'].nunique()} unmatched_events={n_unmatched_ev} "
        f"dnp_pm={int(panel['dnp'].sum())} two_sided_book_rows={len(two)}")
    return panel


# ---------------------------------------------------------------------------
# 6. Evaluation helpers
# ---------------------------------------------------------------------------
def logistic_slope(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(y) < 5 or np.std(x) < 1e-8:
        return {"slope": None, "intercept": None, "n": int(len(y))}
    X = np.column_stack([np.ones(len(x)), x])
    beta = np.zeros(2)
    for _ in range(60):
        z = np.clip(X @ beta, -30, 30)
        pr = 1.0 / (1.0 + np.exp(-z))
        W = pr * (1.0 - pr)
        H = X.T @ (X * W[:, None]) + 1e-6 * np.eye(2)
        g = X.T @ (y - pr)
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return {"slope": float(beta[1]), "intercept": float(beta[0]), "n": int(len(y))}


def reliability(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    out = {"overall": logistic_slope(logit(p), y)}
    if len(p) >= 8:
        q = np.quantile(p, 0.75)
        m = p >= q
        out["top_quartile"] = logistic_slope(logit(p[m]), y[m])
    else:
        out["top_quartile"] = {"slope": None, "intercept": None, "n": int(len(p))}
    edges = [0.0, 0.35, 0.45, 0.55, 0.65, 1.0]
    bins = []
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p <= hi if i == len(edges) - 2 else p < hi)
        if m.sum() > 0:
            bins.append({"lo": lo, "hi": hi, "n": int(m.sum()),
                         "mean_pred": float(p[m].mean()), "hit_rate": float(y[m].mean())})
    out["bins"] = bins
    return out


def describe_cell(sub, model_name, family, p_model=None):
    if len(sub) == 0:
        return None
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(sub["p_market"], errors="coerce").to_numpy(float)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    fee = fee1(ask)
    cap = ask + fee
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(ask) & (ask > 0)
    y, mkt, ask, fee, cap = y[ok], mkt[ok], ask[ok], fee[ok], cap[ok]
    if len(y) == 0:
        return None
    act = pd.to_numeric(sub["actual"], errors="coerce").to_numpy(float)[ok]
    profit = y - cap
    out = {
        "model": model_name, "family": family, "n": int(len(y)),
        "player_games": int(sub.loc[ok, ["gid", "player_id"]].dropna().drop_duplicates().shape[0])
        if "player_id" in sub.columns else None,
        "games": int(sub.loc[ok, "gid"].nunique()),
        "et_dates": int(sub.loc[ok, "slate_date_et"].nunique()),
        "hit_rate": float(y.mean()), "mean_market_p": float(mkt.mean()),
        "mean_ask": float(ask.mean()),
        "hit_minus_market": float(y.mean() - mkt.mean()),
        "hit_minus_ask": float(y.mean() - ask.mean()),
        "mean_taker_fee": float(fee.mean()),
        "roi_post_fee_all": float(profit.sum() / max(cap.sum(), 1e-12)),
        "profit_all_dollars": float(profit.sum()), "staked_all_dollars": float(cap.sum()),
        "brier_market": brier(mkt, y), "logloss_market": logloss(mkt, y),
        "ece_market": ece10(mkt, y),
        "empirical_skew": float(skew(act, bias=False)) if len(act) > 2 and np.std(act) > 0 else None,
        "empirical_mean": float(np.mean(act)) if len(act) else None,
        "empirical_sd": float(np.std(act, ddof=1)) if len(act) > 1 else None,
        "exceedance_ratio": float(y.mean() / mkt.mean()) if mkt.mean() > 0 else None,
        "market_implied_skew": None,
        "market_implied_skew_note": "one main-line rung per player-market; no alt player ladder to reconstruct a market-implied distribution",
        "reliability_market": reliability(y, mkt),
    }
    if p_model is not None:
        pm = np.clip(np.asarray(p_model, float)[ok], 1e-4, 1 - 1e-4)
        out.update({
            "mean_p_model": float(pm.mean()),
            "brier_model": brier(pm, y), "logloss_model": logloss(pm, y), "ece_model": ece10(pm, y),
            "reliability_model": reliability(y, pm),
        })
    return out


def eval_cell(sub, p_model, fold, model_name, family):
    if len(sub) == 0:
        return None
    sub = sub.reset_index(drop=True)
    rec = describe_cell(sub, model_name, family, p_model=p_model)
    if rec is None:
        return None
    y = pd.to_numeric(sub["y"], errors="coerce").to_numpy(float)
    mkt = np.clip(pd.to_numeric(sub["p_market"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    pm = np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4)
    ask = pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float)
    gid = sub["gid"].astype(str).to_numpy()
    dte = sub["slate_date_et"].astype(str).to_numpy()
    ok = np.isfinite(y) & np.isfinite(mkt) & np.isfinite(pm) & np.isfinite(ask) & (ask > 0)
    y, mkt, pm, ask, gid, dte = y[ok], mkt[ok], pm[ok], ask[ok], gid[ok], dte[ok]
    fee = fee1(ask)
    cap = ask + fee
    profit = y - cap
    db = (pm - y) ** 2 - (mkt - y) ** 2
    dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - \
         (-(y * np.log(mkt) + (1 - y) * np.log(1 - mkt)))
    bg = boot_mean(db, gid, seed=SEED + 1)
    bd = boot_mean(db, dte, seed=SEED + 2)
    lg = boot_mean(dl, gid, seed=SEED + 3)
    ld = boot_mean(dl, dte, seed=SEED + 4)
    rg = boot_ratio(profit, cap, gid, seed=SEED + 5)
    rd = boot_ratio(profit, cap, dte, seed=SEED + 6)
    sel = (pm - mkt >= 0.05) & (pm >= 0.5)
    n_sel = int(sel.sum())
    roi_sel, roi_sel_g, roi_sel_d, p_sel = None, [None, None], [None, None], None
    if n_sel >= 5:
        roi_sel = float(profit[sel].sum() / max(cap[sel].sum(), 1e-12))
        s_g = boot_ratio(profit[sel], cap[sel], gid[sel], seed=SEED + 7)
        s_d = boot_ratio(profit[sel], cap[sel], dte[sel], seed=SEED + 8)
        roi_sel_g = s_g["ci95"]
        roi_sel_d = s_d["ci95"]
        p_sel = s_g["p_le0"]
    rec.update({
        "fold": fold,
        "dBrier": bg["val"], "dBrier_ci_gid": bg["ci95"], "dBrier_ci_date": bd["ci95"],
        "dBrier_p_gid": bg["p"], "dBrier_p_date": bd["p"],
        "dLogLoss": lg["val"], "dLogLoss_ci_gid": lg["ci95"], "dLogLoss_ci_date": ld["ci95"],
        "dLogLoss_p_gid": lg["p"], "dLogLoss_p_date": ld["p"],
        "roi_all_ci_gid": rg["ci95"], "roi_all_ci_date": rd["ci95"],
        "n_selected": n_sel, "roi_post_fee_selected": roi_sel,
        "roi_selected_ci_gid": roi_sel_g, "roi_selected_ci_date": roi_sel_d,
        "roi_selected_p_gid": p_sel,
    })
    return rec


def placebo_cell_market(pool, p_model, target_mask, seed=SEED + 99):
    pool = pool.reset_index(drop=True)
    target_mask = np.asarray(target_mask, bool)
    base_mask = ~target_mask
    if target_mask.sum() < 5 or base_mask.sum() < 20:
        return None
    ask = pd.to_numeric(pool["ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(pool["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(pool["p_market"], errors="coerce").to_numpy(float)
    pm = np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4)
    bins = np.linspace(0, 1, 21)
    tb = np.clip(np.digitize(ask[target_mask], bins) - 1, 0, 19)
    bb = np.clip(np.digitize(ask[base_mask], bins) - 1, 0, 19)
    base_idx = np.where(base_mask)[0]
    rng = np.random.default_rng(seed)
    picks = []
    for b in np.unique(tb):
        need = int((tb == b).sum())
        pl = np.where(bb == b)[0]
        if len(pl) == 0:
            continue
        picks.append(base_idx[rng.choice(pl, size=need, replace=True)])
    if not picks:
        return None
    idx = np.concatenate(picks)
    yy, mm, pp, aa = y[idx], mkt[idx], pm[idx], ask[idx]
    ok = np.isfinite(yy) & np.isfinite(mm) & np.isfinite(pp) & np.isfinite(aa) & (aa > 0)
    yy, mm, pp, aa = yy[ok], mm[ok], pp[ok], aa[ok]
    if len(yy) < 2:
        return None
    fee = fee1(aa)
    cap = aa + fee
    db = (pp - yy) ** 2 - (mm - yy) ** 2
    dl = (-(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))) - \
         (-(yy * np.log(mm) + (1 - yy) * np.log(1 - mm)))
    return {
        "n": int(len(yy)), "hit_rate_placebo": float(yy.mean()),
        "mean_market_p_placebo": float(mm.mean()), "mean_ask_placebo": float(aa.mean()),
        "dBrier_placebo": float(db.mean()), "dLogLoss_placebo": float(dl.mean()),
        "roi_post_fee_all_placebo": float(np.sum(yy - cap) / max(np.sum(cap), 1e-12)),
    }


def emp_surv(z_train, thresholds):
    z = np.sort(np.asarray(z_train, float))
    z = z[np.isfinite(z)]
    n = len(z)
    thresholds = np.asarray(thresholds, float)
    if n == 0:
        return np.full(len(thresholds), 0.5)
    s = float(np.std(z, ddof=1)) if n > 1 else 1.0
    s = max(s, 1e-6)
    loc = float(np.mean(z))
    out = np.empty(len(thresholds), float)
    for i, x in enumerate(thresholds):
        if x < z[0] or x > z[-1]:
            p = 1.0 - norm.cdf(x, loc=loc, scale=s)
        else:
            k = np.searchsorted(z, x, side="left")
            p = (n - k) / n
        out[i] = p
    return np.clip(out, 1e-4, 1.0 - 1e-4)


def base_params(rows, prior_mean_col, prior_sd_col, global_mean, global_var, k=2.0):
    n = pd.to_numeric(rows["prior_n_games"], errors="coerce").to_numpy(float)
    n = np.where(np.isfinite(n), n, 0.0)
    pm = pd.to_numeric(rows[prior_mean_col], errors="coerce").to_numpy(float)
    ps = pd.to_numeric(rows[prior_sd_col], errors="coerce").to_numpy(float)
    pm = np.where(np.isfinite(pm), pm, global_mean)
    mu = (n * pm + k * global_mean) / (n + k)
    ps2 = np.where(np.isfinite(ps) & (ps >= 0), ps ** 2, global_var)
    var = np.where(n >= 2, ((n - 1.0) * ps2 + k * global_var) / (n - 1.0 + k), global_var)
    sigma = np.sqrt(np.maximum(var, 1e-6))
    return mu, sigma


def fit_univariate(train_df, test_df, stat_col, mu_tr, sig_tr, mu_te, sig_te, feat):
    if feat not in train_df.columns or feat not in test_df.columns:
        return None
    x_tr = pd.to_numeric(train_df[feat], errors="coerce").to_numpy(float)
    x_te = pd.to_numeric(test_df[feat], errors="coerce").to_numpy(float)
    med = np.nanmedian(x_tr) if np.isfinite(x_tr).any() else np.nan
    if not np.isfinite(med):
        return None
    x_tr = np.where(np.isfinite(x_tr), x_tr, med)
    x_te = np.where(np.isfinite(x_te), x_te, med)
    xm = float(np.mean(x_tr))
    sd = float(np.std(x_tr, ddof=1))
    if not np.isfinite(sd) or sd < 1e-9:
        return None
    z_tr = (x_tr - xm) / sd
    z_te = (x_te - xm) / sd
    r = pd.to_numeric(train_df[stat_col], errors="coerce").to_numpy(float) - mu_tr
    X = np.column_stack([np.ones(len(z_tr)), z_tr])
    beta, *_ = np.linalg.lstsq(X, r, rcond=None)
    resid = r - X @ beta
    z_res = resid / sig_tr
    p_te = emp_surv(z_res, (pd.to_numeric(test_df["line"], errors="coerce").to_numpy(float) - (mu_te + beta[0] + beta[1] * z_te)) / sig_te)
    return p_te, {"intercept": float(beta[0]), "coef_per_sd": float(beta[1]),
                  "feat_mean": xm, "feat_sd": sd, "n_train": int(len(train_df))}


CANDIDATES = [
    ("player_rush_yds", "oline_talent_gap", 1),
    ("player_rush_yds", "team_explosive15_prior", 1),
    ("player_rush_yds", "player_explosive15_prior", 1),
    ("player_pass_yds", "qb_mobile_share_prior", 1),
    ("player_pass_yds", "opp_pressure_rate_prior", 1),
    ("player_pass_yds", "qb_mobile_x_pressure", 1),
    ("player_pass_yds", "pass_protection_prior", -1),
    ("player_reception_yds", "wr1_target_share_prior", 1),
    ("player_reception_yds", "opp_pass_weakness_prior", 1),
    ("player_reception_yds", "wr1_x_weak_cov", 1),
    ("player_reception_yds", "team_pass_exp20_prior", 1),
]


def placebo_cell(pool, p_model, target_mask, seed=SEED + 99):
    """Price-matched placebo: same market x ask band, rows outside target mask."""
    pool = pool.reset_index(drop=True)
    target_mask = np.asarray(target_mask, bool)
    base_mask = ~target_mask
    if target_mask.sum() < 5 or base_mask.sum() < 10:
        return None
    ask = pd.to_numeric(pool["ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(pool["y"], errors="coerce").to_numpy(float)
    mkt = pd.to_numeric(pool["p_market"], errors="coerce").to_numpy(float)
    pm = np.clip(np.asarray(p_model, float), 1e-4, 1 - 1e-4)
    mk = pool["market"].astype(str).to_numpy()
    bins = np.linspace(0, 1, 21)
    ask_bin = np.clip(np.digitize(ask, bins) - 1, 0, 19)
    key = np.array([f"{a}|{b}" for a, b in zip(mk, ask_bin)])
    rng = np.random.default_rng(seed)
    picks = []
    for k in np.unique(key[target_mask]):
        need = int((key[target_mask] == k).sum())
        pl = np.where(base_mask & (key == k))[0]
        if len(pl) == 0:
            continue
        picks.append(rng.choice(pl, size=need, replace=True))
    if not picks:
        return None
    idx = np.concatenate(picks)
    yy, mm, pp, aa = y[idx], mkt[idx], pm[idx], ask[idx]
    ok = np.isfinite(yy) & np.isfinite(mm) & np.isfinite(pp) & np.isfinite(aa) & (aa > 0)
    yy, mm, pp, aa = yy[ok], mm[ok], pp[ok], aa[ok]
    if len(yy) < 2:
        return None
    feed = fee1(aa)
    cap = aa + feed
    db = (pp - yy) ** 2 - (mm - yy) ** 2
    dl = (-(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))) - \
         (-(yy * np.log(mm) + (1 - yy) * np.log(1 - mm)))
    return {
        "n": int(len(yy)), "hit_rate_placebo": float(yy.mean()),
        "mean_market_p_placebo": float(mm.mean()), "mean_ask_placebo": float(aa.mean()),
        "dBrier_placebo": float(db.mean()), "dLogLoss_placebo": float(dl.mean()),
        "roi_post_fee_all_placebo": float(np.sum(yy - cap) / max(np.sum(cap), 1e-12)),
    }


def add_formal(formal, rec, model, family, fold):
    if rec is None:
        return
    formal.append({"fold": fold, "model": model, "family": family,
                   "metric": "dBrier", "p": rec.get("dBrier_p_gid"),
                   "ci": rec.get("dBrier_ci_gid"), "ci_date": rec.get("dBrier_ci_date"),
                   "val": rec.get("dBrier")})
    formal.append({"fold": fold, "model": model, "family": family,
                   "metric": "dLogLoss", "p": rec.get("dLogLoss_p_gid"),
                   "ci": rec.get("dLogLoss_ci_gid"), "ci_date": rec.get("dLogLoss_ci_date"),
                   "val": rec.get("dLogLoss")})


def run_walk_forward(valid, pg_p):
    pg_p = add_candidate_cols(pg_p)
    # market outcome scale for z-line fallback (from pre-test games only)
    mkt_scale = {}
    for mkt, info in MARKETS.items():
        col = info["stat"]
        role_col = "role_" + info["short"]
        tr0 = pg_p[(pg_p["slate_date_et"] < "2026-12-15") & (~pg_p["mmdd"].isin(BAD_MMDD)) &
                   pg_p[role_col] & (pg_p["prior_n_games"] >= 1)]
        vals = pd.to_numeric(tr0[col], errors="coerce").dropna()
        mkt_scale[mkt] = float(vals.std(ddof=1)) if len(vals) > 2 else 1.0
    sd_eff = []
    for r in valid.itertuples():
        ps = r.prior_sd_mkt
        if np.isfinite(ps) and ps > 0:
            sd_eff.append(float(ps))
        else:
            sd_eff.append(max(float(mkt_scale.get(r.market, 1.0)), 1.0))
    valid["prior_sd_eff"] = sd_eff
    valid["z_line"] = (valid["line"] - valid["prior_mean_mkt"]) / np.maximum(valid["prior_sd_eff"], 1e-6)
    # prediction columns
    valid["p_prior"] = np.nan
    cand_cols = sorted(set(c[1] for c in CANDIDATES))
    for feat in cand_cols:
        valid[f"p_cand_{feat}"] = np.nan
        valid[f"cell_{feat}"] = False
    coefs = []
    dates = sorted(valid["slate_date_et"].dropna().unique())
    for d in dates:
        for mkt, info in MARKETS.items():
            idx = valid.index[(valid["slate_date_et"] == d) & (valid["market"] == mkt)]
            if len(idx) == 0:
                continue
            test = valid.loc[idx]
            stat_col = info["stat"]
            role_col = "role_" + info["short"]
            pm_col, ps_col = info["prior_mean"], info["prior_sd"]
            train = pg_p[(pg_p["slate_date_et"] < d) & (~pg_p["mmdd"].isin(BAD_MMDD)) &
                         pg_p[role_col] & (pg_p["prior_n_games"] >= 1)]
            if len(train) < 30:
                continue
            tr_stat = pd.to_numeric(train[stat_col], errors="coerce").to_numpy(float)
            gm = float(np.nanmean(tr_stat))
            gv = float(np.nanvar(tr_stat, ddof=1))
            if not np.isfinite(gm) or not np.isfinite(gv) or gv <= 0:
                continue
            mu_tr, sig_tr = base_params(train, pm_col, ps_col, gm, gv)
            mu_te, sig_te = base_params(test, pm_col, ps_col, gm, gv)
            z_tr = (tr_stat - mu_tr) / sig_tr
            p_pr = emp_surv(z_tr, (test["line"].to_numpy(float) - mu_te) / sig_te)
            valid.loc[idx, "p_prior"] = p_pr
            for (m2, feat, direction) in CANDIDATES:
                if m2 != mkt:
                    continue
                res = fit_univariate(train, test, stat_col, mu_tr, sig_tr, mu_te, sig_te, feat)
                if res is None:
                    continue
                p_c, cinfo = res
                valid.loc[idx, f"p_cand_{feat}"] = p_c
                tr_vals = pd.to_numeric(train[feat], errors="coerce").to_numpy(float)
                med = np.nanmedian(tr_vals) if np.isfinite(tr_vals).any() else np.nan
                if np.isfinite(med):
                    te_vals = pd.to_numeric(test[feat], errors="coerce").to_numpy(float)
                    mask = (te_vals >= med) if direction > 0 else (te_vals <= med)
                    valid.loc[idx, f"cell_{feat}"] = mask
                coefs.append(dict(cinfo, date=d, market=mkt, feature=feat, direction=direction,
                                  state_median=float(med) if np.isfinite(med) else None,
                                  n_test=int(len(test))))
    return valid, pd.DataFrame(coefs), mkt_scale


def evaluate_walk_forward(valid, coefs_df):
    cells, formal, placebos = [], [], []
    fold = "WF_2026_within_season"
    # baseline prior model full-market and pooled
    for short, mkt in SHORT2MKT.items():
        sub = valid[(valid["market"] == mkt) & valid["p_prior"].notna()].copy()
        rec = eval_cell(sub, sub["p_prior"].to_numpy(float), fold, "M_PRIOR", short + "_MAIN")
        if rec:
            cells.append(rec)
            add_formal(formal, rec, "M_PRIOR", short + "_MAIN", fold)
    sub_all = valid[valid["p_prior"].notna()].copy()
    rec_all = eval_cell(sub_all, sub_all["p_prior"].to_numpy(float), fold, "M_PRIOR", "ALL_MAIN")
    if rec_all:
        cells.append(rec_all)
        add_formal(formal, rec_all, "M_PRIOR", "ALL_MAIN", fold)
    # candidate feature cells (theory-positive median split) + price-matched placebo
    for (mkt, feat, direction) in CANDIDATES:
        short = MARKETS[mkt]["short"]
        pcol, ccol = f"p_cand_{feat}", f"cell_{feat}"
        if pcol not in valid.columns:
            continue
        pool = valid[(valid["market"] == mkt) & valid[pcol].notna()].copy().reset_index(drop=True)
        if len(pool) < 10:
            continue
        mask = pool[ccol].astype(bool).to_numpy()
        sub = pool[mask].copy()
        if len(sub) < 8:
            continue
        rec = eval_cell(sub, sub[pcol].to_numpy(float), fold, "CAND_" + feat,
                        f"{short}_x_{feat}")
        if rec is None:
            continue
        cf = coefs_df[coefs_df["feature"] == feat] if len(coefs_df) else pd.DataFrame()
        if len(cf):
            rec["mean_coef_per_sd"] = float(cf["coef_per_sd"].mean())
            rec["coef_n_fits"] = int(len(cf))
        cells.append(rec)
        add_formal(formal, rec, "CAND_" + feat, f"{short}_x_{feat}", fold)
        pl = placebo_cell(pool, pool[pcol].to_numpy(float), mask)
        if pl:
            placebos.append(dict(pl, fold=fold, model="CAND_" + feat, family=f"{short}_x_{feat}"))
    # derived high-line family (z_line >= 1) accounting vs B1_market_close
    hl = valid[(valid["z_line"] >= 1.0) & valid["p_prior"].notna()].copy()
    if len(hl) >= 8:
        for short, mkt in list(SHORT2MKT.items()) + [("ALL", None)]:
            pool = valid[valid["p_prior"].notna()].copy().reset_index(drop=True)
            if mkt is not None:
                pool = pool[pool["market"] == mkt].reset_index(drop=True)
            mask = (pool["z_line"] >= 1.0).to_numpy()
            sub = pool[mask].copy()
            if len(sub) < 8:
                continue
            fam = f"{short}_HIGH_LINE_Z1"
            rec = eval_cell(sub, sub["p_prior"].to_numpy(float), fold, "M_PRIOR_HIGHLINE", fam)
            if rec is None:
                continue
            cells.append(rec)
            add_formal(formal, rec, "M_PRIOR_HIGHLINE", fam, fold)
            pl = placebo_cell(pool, pool["p_prior"].to_numpy(float), mask)
            if pl:
                placebos.append(dict(pl, fold=fold, model="M_PRIOR_HIGHLINE", family=fam))
    return cells, formal, placebos


# ---------------------------------------------------------------------------
# 7. Coverage / data audit
# ---------------------------------------------------------------------------
def audit_coverage(summary_events, team_game, player_game, panel):
    out = {}
    # players.jsonl
    n_rows = 0
    evs, teams, dates, seasons = set(), set(), set(), set()
    pos = defaultdict(int)
    dmin, dmax = None, None
    with open(PLAYERS) as f:
        for line in f:
            d = json.loads(line)
            n_rows += 1
            evs.add(str(d.get("event")))
            teams.add(str(d.get("team")))
            dates.add(d.get("date"))
            seasons.add(d.get("season"))
            pos[d.get("position")] += 1
            if d.get("date"):
                dmin = d["date"] if dmin is None or d["date"] < dmin else dmin
                dmax = d["date"] if dmax is None or d["date"] > dmax else dmax
    out["players_jsonl"] = {
        "rows": n_rows, "events": len(evs), "teams": len(teams), "dates": len(dates),
        "seasons": sorted([s for s in seasons if s is not None]),
        "date_min": dmin, "date_max": dmax, "positions": dict(pos),
    }
    # games.jsonl
    gn = gc = 0
    gseasons = set()
    gdmin = gdmax = None
    gdates = set()
    with open(GAMES) as f:
        for line in f:
            g = json.loads(line)
            gn += 1
            if g.get("completed"):
                gc += 1
            gseasons.add(g.get("season"))
            if g.get("date"):
                gdates.add(g["date"])
                gdmin = g["date"] if gdmin is None or g["date"] < gdmin else gdmin
                gdmax = g["date"] if gdmax is None or g["date"] > gdmax else gdmax
    out["games_jsonl"] = {"rows": gn, "completed": gc, "seasons": sorted([s for s in gseasons if s is not None]),
                           "date_min": gdmin, "date_max": gdmax, "dates": len(gdates)}
    out["summaries"] = {
        "games_with_summary": int(len(summary_events)),
        "pbp_events": int(team_game["eid"].nunique()),
        "scrimmage_plays": int(pd.to_numeric(team_game["plays_scrimmage"], errors="coerce").fillna(0).sum()),
        "targets_named": int(pd.to_numeric(team_game["targets_named"], errors="coerce").fillna(0).sum()),
    }
    # prop odds raw closure
    fs = sorted(glob.glob(ODDS_CLOSE_GLOB))
    raw = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    pp = raw[raw["player"].notna()].copy()
    pp = pp[pp["market"].isin(list(MARKETS.keys()))].copy()
    mkt_counts = pp.groupby("market").size().to_dict()
    point_ranges = {}
    for m in MARKETS:
        s = pd.to_numeric(pp.loc[pp["market"] == m, "point"], errors="coerce")
        point_ranges[m] = {"min": float(s.min()), "max": float(s.max()),
                           "n_unique": int(s.nunique())} if len(s) else None
    alt_player_rows = int(raw[raw["player"].notna() &
                             raw["market"].astype(str).str.contains("alternate", case=False, na=False)].shape[0])
    out["odds_api_ncaaf_close"] = {
        "files": len(fs), "total_rows": int(len(raw)), "markets_all": raw["market"].value_counts().to_dict(),
        "player_rows": int(len(pp)), "player_markets": mkt_counts,
        "player_events": int(pp["event_id"].nunique()) if len(pp) else 0,
        "player_books": pp["bookmaker"].value_counts().to_dict() if len(pp) else {},
        "point_ranges": point_ranges,
        "alt_player_ladder_rows": alt_player_rows,
        "et_dates": int(panel["slate_date_et"].nunique()) if len(panel) else 0,
        "et_date_list": sorted(panel["slate_date_et"].dropna().unique().tolist()) if len(panel) else [],
        "consensus_two_sided_player_markets": int(len(panel)),
        "dnp_player_markets": int(panel["dnp"].sum()) if len(panel) else 0,
        "mean_overround": float(panel["overround"].mean()) if len(panel) else None,
        "mean_spread": float(panel["spread"].mean()) if len(panel) else None,
        "n_books_dist": panel["n_books"].value_counts().sort_index().to_dict() if len(panel) else {},
    }
    # quote_time_log (Kalshi) coverage
    try:
        con = duckdb.connect()
        qg = QLOG_GLOB.replace("'", "''")
        tot = con.execute(f"SELECT count(*), count(distinct ticker) FROM read_parquet('{qg}')").fetchone()
        series = con.execute(f"SELECT series AS series, count(*) AS n FROM read_parquet('{qg}') GROUP BY 1 ORDER BY 2 DESC").fetchdf()
        ncaaf = con.execute(
            f"SELECT count(*) FROM read_parquet('{qg}') WHERE UPPER(COALESCE(sport,'')) LIKE '%NCAAF%' "
            f"OR UPPER(COALESCE(series,'')) LIKE '%NCAAF%' OR UPPER(COALESCE(ticker,'')) LIKE '%NCAAF%'"
        ).fetchone()[0]
        try:
            ncaaf_dates = con.execute(
                f"SELECT count(distinct strftime(CAST(game_start_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York', '%Y-%m-%d')) "
                f"FROM read_parquet('{qg}') WHERE UPPER(COALESCE(sport,'')) LIKE '%NCAAF%' "
                f"OR UPPER(COALESCE(series,'')) LIKE '%NCAAF%' OR UPPER(COALESCE(ticker,'')) LIKE '%NCAAF%'"
            ).fetchone()[0]
        except Exception:
            ncaaf_dates = 0
        con.close()
        out["kalshi_quote_time_log"] = {
            "rows": int(tot[0]), "unique_tickers": int(tot[1]),
            "ncaaf_rows": int(ncaaf),
            "ncaaf_et_dates": int(ncaaf_dates or 0),
            "series": {str(r["series"]): int(r["n"]) for r in series.to_dict("records")},
        }
    except Exception as e:
        out["kalshi_quote_time_log"] = {"error": f"{type(e).__name__}: {e}"}
    # results.jsonl
    nres = ncaaf_res = 0
    if os.path.exists(RESULTS_PATH):
        with open(RESULTS_PATH) as fh:
            for line in fh:
                nres += 1
                if "NCAAF" in line[:120].upper():
                    ncaaf_res += 1
    out["kalshi_results_jsonl"] = {"rows": nres, "ncaaf_tickers": ncaaf_res}
    # odds_hist.db read-only
    try:
        con = sqlite3.connect(f"file:{ODDS_HIST}?mode=ro", uri=True)
        cur = con.cursor()
        cur.execute("select name from sqlite_master where type='table'")
        tables = [r[0] for r in cur.fetchall()]
        cur.execute("select sport, count(*) from events group by sport")
        ev_sports = {str(r[0]): int(r[1]) for r in cur.fetchall()}
        cur.execute("select count(*) from prop_lines")
        pl_n = int(cur.fetchone()[0])
        cur.execute("select sport, count(*) from prop_lines group by sport")
        pl_sports = {str(r[0]): int(r[1]) for r in cur.fetchall()}
        con.close()
        out["odds_hist_db_ro"] = {"tables": tables, "event_sports": ev_sports,
                                  "prop_lines_rows": pl_n, "prop_lines_sports": pl_sports,
                                  "ncaaf_events": int(ev_sports.get("americanfootball_ncaaf", 0))}
    except Exception as e:
        out["odds_hist_db_ro"] = {"error": f"{type(e).__name__}: {e}"}
    # fs_parlay_legs (banned translated_main_fair audit)
    try:
        con = duckdb.connect()
        fsp = FS_PARLAY.replace("'", "''")
        sp = con.execute(f"SELECT sport, count(*) FROM read_parquet('{fsp}') GROUP BY 1").fetchall()
        tr = con.execute(f"SELECT count(*) FROM read_parquet('{fsp}') WHERE price_source='translated_main_fair'").fetchone()[0]
        con.close()
        out["fs_parlay_legs"] = {"sports": {str(a): int(b) for a, b in sp},
                                 "ncaaf_rows": 0, "translated_main_fair_rows": int(tr),
                                 "translated_main_fair_used": 0}
    except Exception as e:
        out["fs_parlay_legs"] = {"error": f"{type(e).__name__}: {e}"}
    # shadow_sim maker data
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        out["shadow_sim"] = {"rows": int(len(sh)),
                             "sports": sh["sport"].astype(str).value_counts().to_dict() if "sport" in sh.columns else {},
                             "ncaaf_rows": int((sh["sport"].astype(str) == "NCAAF").sum()) if "sport" in sh.columns else 0}
    except Exception as e:
        out["shadow_sim"] = {"error": f"{type(e).__name__}: {e}"}
    # paid feeds snapshot (single capture; PFF NFL only)
    try:
        man = os.path.join(PAID_DIR, "manifest_2026-12-26.json")
        captured = None
        if os.path.exists(man):
            j = json.load(open(man))
            captured = j.get("captured_at_pt") or j.get("snapshot_date")
        pff_files = sorted(os.listdir(os.path.join(PAID_DIR, "pff", "2026-12-26"))) \
            if os.path.isdir(os.path.join(PAID_DIR, "pff", "2026-12-26")) else []
        walk = []
        for root, dirs, files in os.walk(PAID_DIR):
            for fn in files:
                if "cfb" in fn.lower() or "ncaaf" in fn.lower():
                    walk.append(os.path.relpath(os.path.join(root, fn), PAID_DIR))
        out["paid_feeds_snapshot"] = {
            "captured_at_pt": captured, "sources": sorted(os.listdir(PAID_DIR)) if os.path.isdir(PAID_DIR) else [],
            "pff_files": pff_files, "ncaaf_cfb_files": walk,
            "used_as_pregame_feature": False,
            "note": "single 2026-12-26 09:25 PT capture; PFF snapshot is NFL-only; excluded for pre-capture games and no NCAAF file exists",
        }
    except Exception as e:
        out["paid_feeds_snapshot"] = {"error": f"{type(e).__name__}: {e}"}
    out["season_coverage"] = {
        "seasons_present": sorted([s for s in seasons if s is not None]),
        "seasons_missing_for_fixed_split": [2023, 2024, 2025],
        "f1_2023_24_to_2024_25": "INCONCLUSIVE",
        "f2_2023_24_2024_25_to_2025_26": "INCONCLUSIVE",
        "f3_2026_27_frozen_prior_season_fit": "INCONCLUSIVE",
    }
    return out


def dnp_sensitivity(panel):
    full = panel[panel["p_market"].between(1e-6, 1 - 1e-6) & (panel["ask"] > 0) &
                  (panel["spread"] <= SPREAD_MAX) & (~panel["mmdd"].isin(BAD_MMDD))].copy()
    full["actual_all"] = full["actual"].fillna(0.0)
    full["y_all"] = (full["actual_all"] > full["line"]).astype(float)
    out = {}
    for label, sub in [("PRIMARY_EXCL_DNP", full[~full["dnp"]]),
                       ("SENSITIVITY_DNP_AS_ZERO", full),
                       ("DNP_ROWS_ONLY", full[full["dnp"]])]:
        if len(sub) == 0:
            continue
        y = sub["y_all"].to_numpy(float)
        mkt = sub["p_market"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        fee = fee1(ask)
        cap = ask + fee
        out[label] = {
            "n": int(len(sub)), "player_games": int(sub[["gid", "player"]].drop_duplicates().shape[0]),
            "games": int(sub["gid"].nunique()), "et_dates": int(sub["slate_date_et"].nunique()),
            "hit_rate": float(y.mean()), "mean_market_p": float(mkt.mean()),
            "hit_minus_market": float(y.mean() - mkt.mean()),
            "mean_ask": float(ask.mean()), "roi_post_fee_all": float((y - cap).sum() / max(cap.sum(), 1e-12)),
            "profit_all_dollars": float((y - cap).sum()), "staked_all_dollars": float(cap.sum()),
            "markets": sub["market"].value_counts().to_dict(),
        }
    return out


# ---------------------------------------------------------------------------
# 8. Tail calibration and rung accounting
# ---------------------------------------------------------------------------
def build_rung_accounting(valid, cells):
    rows = []
    main_cells = [c for c in cells if c["model"] == "M_PRIOR" and c["family"].endswith("_MAIN")]
    hl_cells = [c for c in cells if c["model"] == "M_PRIOR_HIGHLINE"]
    for c in main_cells + hl_cells:
        rows.append({
            "family": c["family"], "model": c["model"], "fold": c["fold"],
            "n": c["n"], "player_games": c["player_games"], "games": c["games"],
            "et_dates": c["et_dates"], "hit_rate": c["hit_rate"],
            "mean_market_p": c["mean_market_p"], "mean_ask": c["mean_ask"],
            "hit_minus_market": c["hit_minus_market"], "hit_minus_ask": c["hit_minus_ask"],
            "mean_taker_fee": c["mean_taker_fee"],
            "roi_post_fee_all": c["roi_post_fee_all"],
            "profit_all_dollars": c["profit_all_dollars"],
            "staked_all_dollars": c["staked_all_dollars"],
            "brier_market": c["brier_market"], "brier_model": c["brier_model"],
            "logloss_market": c["logloss_market"], "logloss_model": c["logloss_model"],
            "dBrier": c["dBrier"], "dBrier_ci_gid": c["dBrier_ci_gid"],
            "dLogLoss": c["dLogLoss"], "dLogLoss_ci_gid": c["dLogLoss_ci_gid"],
            "empirical_skew": c["empirical_skew"], "exceedance_ratio": c["exceedance_ratio"],
            "market_implied_skew": None,
            "reliability_model_slope": c.get("reliability_model", {}).get("overall", {}).get("slope"),
            "reliability_model_top_slope": c.get("reliability_model", {}).get("top_quartile", {}).get("slope"),
            "reliability_market_slope": c.get("reliability_market", {}).get("overall", {}).get("slope"),
            "reliability_market_top_slope": c.get("reliability_market", {}).get("top_quartile", {}).get("slope"),
        })
    # extra descriptive z>=0.5 high-line pooled/by market
    extra = []
    for short, mkt in list(SHORT2MKT.items()) + [("ALL", None)]:
        sub = valid[valid["z_line"] >= 0.5].copy()
        if mkt is not None:
            sub = sub[sub["market"] == mkt].copy()
        if len(sub) < 8:
            continue
        d = describe_cell(sub, "DESCRIPTIVE", f"{short}_HIGHLINE_Z05", p_model=sub["p_prior"].to_numpy(float))
        if d:
            d["fold"] = "WF_2026_within_season"
            extra.append(d)
    return rows, extra


INGEST_SPEC = {
    "required_historical_files": [
        "Players/game stats for 2023-24, 2024-25, 2025-26, 2026-27: season, event_id, ET slate_date, team_id, opponent_id, player_id, display_name, position, pass_yds, pass_att, pass_comp, pass_tds, rush_yds, carries, rec_yds, receptions, targets, fumbles, injury/participation flag.",
        "Play-by-play for the same seasons: event_id, drive_id, play_id, offense_team_id, defense_team_id, play_type, stat_yardage, rusher_id, passer_id, target_receiver_id, sack/hurry/pressure flags, penalty flags.",
        "Team box scores per game: event_id, team_id, opponent_id, score, total_yards, net_passing_yards, completion_attempts, rushing_yards, rushing_attempts, turnovers, plays, kickoff_utc, neutral/indoor, pregame weather.",
        "Closing player prop odds for every season: snapshot_ts_utc, event_id, bookmaker, market (pass/rush/reception yds and any alt ladders), player_id/name, line, over_price, under_price; require two-sided real-vig quotes at the same point or documented no-vig consensus method.",
        "Kalshi NCAAF prop quotes (if offered): ticker, series, game_start_utc, ET game_date, yes_bid, yes_ask, spread, settlement, mapped to player_id and line; require 15+ ET dates before any Kalshi-mid OOS gate.",
        "Crosswalk: odds-API player name <-> ESPN player_id <-> team_id per event, with DNP/participation status and bowl opt-out flags.",
    ],
    "split_rules": {
        "F1": "train seasons 2023-24 only -> test 2024-25, no gid overlap",
        "F2": "train 2023-24 + 2024-25 -> test 2025-26, no gid overlap",
        "F3": "2026-27 YTD scored with a frozen prior-season (2025-26) model fit; require 15+ ET dates of Kalshi prop quotes joined to settled results",
        "exclusions": "exclude Nov 28-29 from fitting and scoring; lag all same-game box/PBP stats to strictly prior kickoff; convert all UTC timestamps to America/New_York ET slate_date",
    },
    "quality_gates": [
        "No translated_main_fair rows; real-vig two-sided consensus_main or real Kalshi asks only; spread <= 0.05-0.06",
        "Exact ceil taker fee ceil(7*p*(1-p))/100; DNP scalar settlements excluded or explicitly flagged",
        "Game- and ET-date-clustered bootstrap CIs; BH and Holm q<=0.05 across every formal cell",
        "Beat BOTH B1_market_close and Kalshi mid OOS on Brier/log-loss and show fee-adjusted taker ROI > 0 with >=50 bets for EDGE",
    ],
    "known_blockers_in_current_local_data": [
        "NCAAF player stats are 2026-only (Oct 27-Dec 26; 313 events; 36 dates); no 2023-24/2024-25/2025-26 seasons",
        "NCAAF prop closing odds are Dec 15-26 2026 only (22 events, 9 ET dates, 358 two-sided player-markets, 6 books); no alternate player ladders (only main lines)",
        "quote_time_log and results.jsonl have zero NCAAF/CFB rows; Kalshi NCAAF prop gate has 0 ET dates (<15)",
        "PFF paid snapshot is NFL-only and single-capture; no NCAAF paid feed; no participation/snap data to separate DNP from zero-stat games",
    ],
}


def _pct(x, d=1):
    if x is None or not isinstance(x, (int, float, np.floating)) or not np.isfinite(x):
        return "n/a"
    return f"{100*x:.{d}f}%"


def _num(x, d=2):
    if x is None or not isinstance(x, (int, float, np.floating)) or not np.isfinite(x):
        return "n/a"
    return f"{x:.{d}f}"


def _ci(ci, d=4):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.{d}f}, {ci[1]:+.{d}f}]"


def render_md(res):
    v = res["verdict"]
    cov = res["coverage"]
    L = []
    L.append(f"# FBQ-832: Right-tail ceiling YES T8 - NCAAF high-alt rushing, receiving and passing ceilings")
    L.append("")
    L.append(f"**Verdict: {v['label']}** (`EDGE={v['EDGE']}`, `DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}`). "
             "Research only; zero live wiring; zero bets/orders/APIs/secrets; no SQLite writes; no git commit/push.")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append(res["counterargument_first"])
    L.append("")
    L.append("## 1. Data audit & fail-closed gates (CoS-064 guardrails)")
    pj = cov.get("players_jsonl", {})
    gj = cov.get("games_jsonl", {})
    sm = cov.get("summaries", {})
    od = cov.get("odds_api_ncaaf_close", {})
    kq = cov.get("kalshi_quote_time_log", {})
    kr = cov.get("kalshi_results_jsonl", {})
    L.append(f"- Players: `data/raw/cfb/players.jsonl` rows={pj.get('rows')}, events={pj.get('events')}, "
             f"teams={pj.get('teams')}, dates={pj.get('dates')} ({pj.get('date_min')}..{pj.get('date_max')}), "
             f"seasons={pj.get('seasons')}, positions={pj.get('positions')}. Proxy position labels: QB/RUSH_PROXY/REC_PROXY/UNK.")
    L.append(f"- Games: `data/raw/cfb/games.jsonl` rows={gj.get('rows')}, completed={gj.get('completed')}, "
             f"seasons={gj.get('seasons')} ({gj.get('date_min')}..{gj.get('date_max')}).")
    L.append(f"- Summaries/PBP: games_with_summary={sm.get('games_with_summary')}, pbp_events={sm.get('pbp_events')}, "
             f"scrimmage_plays={sm.get('scrimmage_plays')}, targets_named={sm.get('targets_named')}.")
    L.append(f"- NCAAF player props (`kind=close` parquet): files={od.get('files')}, total_rows={od.get('total_rows')}, "
             f"player_rows={od.get('player_rows')}, player_markets={od.get('player_markets')}, "
             f"player_events={od.get('player_events')}, ET_dates={od.get('et_dates')} {od.get('et_date_list')}; "
             f"books={od.get('player_books')}; mean overround={_num(od.get('mean_overround'),4)}, "
             f"mean spread={_num(od.get('mean_spread'),4)}; point ranges={od.get('point_ranges')}.")
    L.append(f"- Two-sided real-vig consensus main-line player-markets={od.get('consensus_two_sided_player_markets')}; "
             f"DNP/absent player-markets={od.get('dnp_player_markets')}; n_books_dist={od.get('n_books_dist')}. "
             f"**Alternate player ladder rows={od.get('alt_player_ladder_rows')}** (only game alternate_spreads/totals exist; no high-alt player rungs).")
    L.append(f"- Kalshi: quote_time_log rows={kq.get('rows')}, unique_tickers={kq.get('unique_tickers')}, "
             f"NCAAF rows={kq.get('ncaaf_rows')}, NCAAF ET dates={kq.get('ncaaf_et_dates')}; "
             f"results.jsonl rows={kr.get('rows')}, NCAAF tickers={kr.get('ncaaf_tickers')}. **F3 Kalshi-mid gate FAIL / INCONCLUSIVE (<15 ET dates).**")
    L.append(f"- odds_hist.db read-only: {cov.get('odds_hist_db_ro')}.")
    L.append(f"- fs_parlay_legs.parquet: {cov.get('fs_parlay_legs')} (translated_main_fair rows are banned and used=0).")
    L.append(f"- Paid-feed snapshot: {cov.get('paid_feeds_snapshot')}.")
    sc = cov.get("season_coverage", {})
    L.append(f"- Season coverage: present={sc.get('seasons_present')}, missing_for_fixed_split={sc.get('seasons_missing_for_fixed_split')}. "
             f"F1={sc.get('f1_2023_24_to_2024_25')}; F2={sc.get('f2_2023_24_2024_25_to_2025_26')}; F3={sc.get('f3_2026_27_frozen_prior_season_fit')}.")
    L.append("")
    L.append("## 2. Fixed split status and within-2026 diagnostic scope")
    w = res["within_2026_split"]
    L.append(f"- F1/F2 multi-season walk-forward: **INCONCLUSIVE** (local NCAAF player stats are 2026-only; no 2023-24/2024-25/2025-26 seasons; prop prices only Dec 15-26 2026).")
    L.append(f"- F3 2026-27 YTD with frozen prior-season fit: **INCONCLUSIVE** (no 2025-26 local season to fit a frozen prior model; Kalshi NCAAF prop quotes cover 0 ET dates; no alt player ladders).")
    L.append(f"- Non-promotable within-2026 diagnostic (`WF_2026_within_season`): train = all pre-test player-games "
             f"(expanding window by ET dates, Nov 28-29 excluded; training rows at first test date={w.get('train_rows_first_date')}), "
             f"test = Dec 15-26 props with real-vig book closes (n={w.get('test_rows')} player-markets, "
             f"{w.get('test_games')} games, {w.get('test_dates')} ET dates).")
    L.append(f"- Exclusion flow: consensus player-markets={w.get('consensus_pm')} -> non-DNP={w.get('non_dnp_pm')} -> "
             f"spread<={SPREAD_MAX}={w.get('spread_ok_pm')} -> primary valid={w.get('valid_pm')}.")
    L.append("")
    L.append("## 3. Right-tail accounting by rung family (main line only; no alt player ladders)")
    L.append("Local NCAAF props have **no alternate player ladders** (only main lines at half-point puts). "
             "The only available rung family is the normal main-line rung; derived high-line (line >= prior mean + 1 prior SD) cells are reported as non-alt subsets. "
             "Profit/staked dollars are one $1-payout contract per row, exact ceil fee on real YES ask. B1_market_close = mean real-vig no-vig consensus across two-sided books at the modal line.")
    L.append("")
    L.append("| family | n | pg | games | ETdates | hit | mean mkt p | mean ask | hit-mkt | hit-ask | mean fee | ROI post-fee | profit $ | staked $ | emp skew | exceed ratio |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["rung_family_accounting"]:
        L.append(f"| {r['family']} | {r['n']} | {r['player_games']} | {r['games']} | {r['et_dates']} | "
                 f"{_pct(r['hit_rate'])} | {_pct(r['mean_market_p'])} | {_pct(r['mean_ask'])} | "
                 f"{r['hit_minus_market']:+.4f} | {r['hit_minus_ask']:+.4f} | {r['mean_taker_fee']:.4f} | "
                 f"{_pct(r['roi_post_fee_all'])} | {r['profit_all_dollars']:+.2f} | {r['staked_all_dollars']:.2f} | "
                 f"{_num(r['empirical_skew'],3)} | {_num(r['exceedance_ratio'],3)} |")
    L.append("")
    L.append("| family | Brier mkt | Brier model | dBrier [95% CI gid] | dLogLoss [95% CI gid] | rel slope model all/top | rel slope mkt all/top |")
    L.append("|---|---:|---:|---|---|---|---|")
    for r in res["rung_family_accounting"]:
        L.append(f"| {r['family']} | {r['brier_market']:.4f} | {r['brier_model']:.4f} | "
                 f"{r['dBrier']:+.4f} {_ci(r['dBrier_ci_gid'])} | {r['dLogLoss']:+.4f} {_ci(r['dLogLoss_ci_gid'])} | "
                 f"{_num(r['reliability_model_slope'],3)}/{_num(r['reliability_model_top_slope'],3)} | "
                 f"{_num(r['reliability_market_slope'],3)}/{_num(r['reliability_market_top_slope'],3)} |")
    L.append("")
    L.append("- Market-implied skew cannot be reconstructed: one main-line rung per player-market, no alternate ladder. "
             "Exceedance ratio = realized hit rate / mean market-implied main-line probability.")
    if res.get("rung_family_z05_descriptive"):
        L.append("")
        L.append("Derived high-line z>=0.5 descriptive cells (non-alt subset):")
        L.append("| family | n | hit | mean mkt p | hit-mkt | ROI post-fee | profit $ | dBrier | dLogLoss | emp skew | exceed ratio |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for d in res["rung_family_z05_descriptive"]:
            L.append(f"| {d['family']} | {d['n']} | {_pct(d['hit_rate'])} | {_pct(d['mean_market_p'])} | "
                     f"{d['hit_minus_market']:+.4f} | {_pct(d['roi_post_fee_all'])} | {d['profit_all_dollars']:+.2f} | "
                     f"{d.get('brier_model', float('nan')) - d.get('brier_market', float('nan')):+.4f} | "
                     f"{_num(d.get('logloss_model', float('nan')) - d.get('logloss_market', float('nan')),4)} | "
                     f"{_num(d['empirical_skew'],3)} | {_num(d['exceedance_ratio'],3)} |")
    L.append("")
    L.append("### DNP / absent-player sensitivity (guardrail: exclude DNP scalar settlements)")
    L.append("| set | n | pg | games | dates | hit | mean mkt p | hit-mkt | ROI post-fee | profit $ | staked $ |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, d in res["dnp_sensitivity"].items():
        L.append(f"| {k} | {d['n']} | {d['player_games']} | {d['games']} | {d['et_dates']} | {_pct(d['hit_rate'])} | "
                 f"{_pct(d['mean_market_p'])} | {d['hit_minus_market']:+.4f} | {_pct(d['roi_post_fee_all'])} | "
                 f"{d['profit_all_dollars']:+.2f} | {d['staked_all_dollars']:.2f} |")
    L.append("")
    L.append("### Line-vs-prior-mean and high-line cells (step 4)")
    L.append("| market | n | mean line | mean prior mean | mean line-prior | median | n z>=0.5 | hit z>=0.5 | mkt p z>=0.5 | n z>=1 | hit z>=1 | mkt p z>=1 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in res["line_vs_prior"]:
        L.append(f"| {r['market']} | {r['n']} | {_num(r['mean_line'],1)} | {_num(r['mean_prior_mean'],1)} | "
                 f"{_num(r['mean_line_minus_prior_mean'],1)} | {_num(r['median_line_minus_prior_mean'],1)} | "
                 f"{r['n_zhalf']} | {_pct(r['hit_zhalf'])} | {_pct(r['mkt_p_zhalf'])} | "
                 f"{r['n_z1']} | {_pct(r['hit_z1'])} | {_pct(r['mkt_p_z1'])} |")
    L.append("")
    L.append("## 4. Within-2026 chronological diagnostic vs B1_market_close (non-promotable)")
    L.append("Model = strictly causal prior-only location-scale empirical-residual model (player prior mean/SD shrunk to train,"
             " empirical standardized residual survival from training dates); candidate features fit by univariate OLS on train residuals. "
             "Walk-forward by ET date; no market price enters the model. Negative dBrier/dLogLoss = model better than B1_market_close.")
    L.append("")
    L.append("| family | n | hit | mean mkt p | mean model p | Brier mkt | Brier model | dBrier [CI gid] | dLogLoss [CI gid] | ROI post-fee all | rel model top |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for c in res["oos_diagnostic"]["baseline_cells"]:
        L.append(f"| {c['family']} | {c['n']} | {_pct(c['hit_rate'])} | {_pct(c['mean_market_p'])} | {_pct(c['mean_p_model'])} | "
                 f"{c['brier_market']:.4f} | {c['brier_model']:.4f} | {c['dBrier']:+.4f} {_ci(c['dBrier_ci_gid'])} | "
                 f"{c['dLogLoss']:+.4f} {_ci(c['dLogLoss_ci_gid'])} | {_pct(c['roi_post_fee_all'])} | "
                 f"{_num(c.get('reliability_model', {}).get('top_quartile', {}).get('slope'),3)} |")
    L.append("")
    L.append("### Feature discovery: new candidate variables (strict walk-forward OOS, BH/Holm ledger)")
    L.append("Candidate state cell = theory-positive half of the test rows using the training median threshold (direction noted). "
             "Placebo = same market and ask-price bin, rows outside the target mask.")
    L.append("")
    L.append("| cell | n | mean coef/SD | hit | mean mkt p | mean p model | dBrier [CI gid] | dLogLoss [CI gid] | q_BH | q_Holm | ROI all | placebo dBrier | placebo ROI |")
    L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    pl_by_key = {}
    for pl in res["feature_discovery"].get("placebos", []):
        pl_by_key.setdefault(pl["family"], pl)
    ft_by_key = {}
    for ft in res["formal_tests"]:
        ft_by_key.setdefault((ft["model"], ft["family"], ft["metric"]), ft)
    for c in res["oos_diagnostic"]["candidate_cells"]:
        pl = pl_by_key.get(c["family"], {})
        qbh = ft_by_key.get((c["model"], c["family"], "dBrier"), {}).get("q_BH")
        qho = ft_by_key.get((c["model"], c["family"], "dBrier"), {}).get("q_Holm")
        L.append(f"| {c['family']} | {c['n']} | {_num(c.get('mean_coef_per_sd'),3)} | {_pct(c['hit_rate'])} | "
                 f"{_pct(c['mean_market_p'])} | {_pct(c['mean_p_model'])} | {c['dBrier']:+.4f} {_ci(c['dBrier_ci_gid'])} | "
                 f"{c['dLogLoss']:+.4f} {_ci(c['dLogLoss_ci_gid'])} | {_num(qbh,3)} | {_num(qho,3)} | "
                 f"{_pct(c['roi_post_fee_all'])} | {_num(pl.get('dBrier_placebo'),4)} | {_pct(pl.get('roi_post_fee_all_placebo'))} |")
    L.append("")
    L.append("### High-line z>=1 cells (M_PRIOR vs B1_market_close; price-matched placebo)")
    L.append("| family | n | hit | mean mkt p | mean model p | dBrier [CI gid] | dLogLoss [CI gid] | q_BH | placebo dBrier | placebo ROI |")
    L.append("|---|---:|---:|---:|---:|---|---|---:|---:|---:|")
    for c in res["oos_diagnostic"]["high_line_cells"]:
        pl = pl_by_key.get(c["family"], {})
        qbh = ft_by_key.get((c["model"], c["family"], "dBrier"), {}).get("q_BH")
        L.append(f"| {c['family']} | {c['n']} | {_pct(c['hit_rate'])} | {_pct(c['mean_market_p'])} | {_pct(c['mean_p_model'])} | "
                 f"{c['dBrier']:+.4f} {_ci(c['dBrier_ci_gid'])} | {c['dLogLoss']:+.4f} {_ci(c['dLogLoss_ci_gid'])} | "
                 f"{_num(qbh,3)} | {_num(pl.get('dBrier_placebo'),4)} | {_pct(pl.get('roi_post_fee_all_placebo'))} |")
    L.append("")
    L.append("## 5. Tail calibration (predicted vs realized P(stat >= rung))")
    tc = res["tail_calibration"]
    L.append(f"- Pooled model reliability slope (all)={_num(tc['model']['overall']['slope'],3)}; top-quartile slope={_num(tc['model']['top_quartile']['slope'],3)} (n={tc['model']['top_quartile']['n']}).")
    L.append(f"- Pooled market reliability slope (all)={_num(tc['market']['overall']['slope'],3)}; top-quartile slope={_num(tc['market']['top_quartile']['slope'],3)} (n={tc['market']['top_quartile']['n']}).")
    L.append("")
    L.append("| p bin | n model | mean pred model | hit model | n mkt | mean pred mkt | hit mkt |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    mb = {round(b['lo'], 2): b for b in tc["model"].get("bins", [])}
    kb = {round(b['lo'], 2): b for b in tc["market"].get("bins", [])}
    for lo in sorted(set(list(mb.keys()) + list(kb.keys()))):
        a = mb.get(lo, {})
        b = kb.get(lo, {})
        L.append(f"| [{lo:.2f}, {a.get('hi', b.get('hi', lo+0.1)):.2f}) | {a.get('n','n/a')} | {_pct(a.get('mean_pred'))} | "
                 f"{_pct(a.get('hit_rate'))} | {b.get('n','n/a')} | {_pct(b.get('mean_pred'))} | {_pct(b.get('hit_rate'))} |")
    L.append("")
    L.append("## 6. Feature mechanism readout & proposed new variables")
    for k, desc in res["feature_discovery"]["new_candidate_variables"].items():
        L.append(f"- `{k}`: {desc}")
    cf = res["feature_discovery"].get("coef_summary", [])
    if cf:
        L.append("")
        L.append("| feature | market | theory dir | mean coef/SD | median coef | coef min..max | fits |")
        L.append("|---|---|---|---:|---:|---|---:|")
        for r in cf:
            L.append(f"| {r['feature']} | {r['market']} | {r['direction']} | {_num(r['mean_coef'],3)} | "
                     f"{_num(r['median_coef'],3)} | {_num(r['min_coef'],3)}..{_num(r['max_coef'],3)} | {r['fits']} |")
    L.append("")
    L.append("## 7. Multiplicity, F3 Kalshi and verdict")
    m = res["multiplicity"]
    L.append(f"- Formal tests={m['n_tests']}, BH q<=0.05={m['n_BH_q_le_005']}, Holm q<=0.05={m['n_Holm_q_le_005']}; "
             f"significant calibration cells={v['significant_calibration_cells_bh']}; "
             f"positive ROI cells gate={v['positive_roi_cells_gate']}; "
             f"book-only BH signal cells={v['book_only_bh_signal_cells']}.")
    L.append(f"- Kalshi-mid OOS gate: **{v['kalshi_mid_oos_gate']}**; prop ET dates={res['kalshi_f3'].get('prop_eT_dates')}, "
             f"Kalshi NCAAF rows={res['kalshi_f3'].get('ncaaf_rows')}.")
    L.append(f"- Maker diagnostic: {res.get('maker_diagnostic')}.")
    L.append(f"- Why it is {v['label']}: {v['why_it_missed']}")
    L.append(f"- Next hypothesis: {v['next_hypothesis']}")
    L.append("")
    L.append("## 8. Ingest specification for a future multi-season NCAAF study")
    for x in INGEST_SPEC["required_historical_files"]:
        L.append(f"- Required: {x}")
    for k, x in INGEST_SPEC["split_rules"].items():
        L.append(f"- Split {k}: {x}")
    for x in INGEST_SPEC["quality_gates"]:
        L.append(f"- Gate: {x}")
    for x in INGEST_SPEC["known_blockers_in_current_local_data"]:
        L.append(f"- Current blocker: {x}")
    L.append("")
    L.append("## 9. Guardrails summary")
    for g in res["guardrails"]:
        L.append(f"- {g}")
    L.append("")
    L.append("## 10. Artifacts")
    L.append(f"- Script: `{res['artifacts']['script']}`")
    L.append(f"- Metrics JSON: `{res['artifacts']['json']}`")
    L.append(f"- Report: `{res['artifacts']['md']}`")
    L.append(f"- OOS prediction panel: {res['artifacts']['preds_note']}")
    L.append("")
    return "\n".join(L)


def append_master(res):
    marker = "<!-- FBQ-832 verified summary -->"
    try:
        txt = open(MASTER, "r", encoding="utf-8").read()
    except Exception:
        txt = ""
    if marker in txt:
        log("MASTER_FINDINGS already contains FBQ-832 marker; skip append")
        return False
    v = res["verdict"]
    cov = res["coverage"]
    od = cov.get("odds_api_ncaaf_close", {})
    pj = cov.get("players_jsonl", {})
    m = res["multiplicity"]
    kq = cov.get("kalshi_quote_time_log", {})
    dnp = res.get("dnp_sensitivity", {})
    lines = [
        marker,
        "## FBQ-832 verified summary (2026-12-26)",
        f"1. **Verdict: {v['label']}** (`EDGE={v['EDGE']}`, `DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}`); "
        f"F1/F2 multi-season walk-forward and F3 frozen prior-season fit are INCONCLUSIVE (NCAAF player stats are 2026-only, "
        f"{pj.get('dates')} dates/{pj.get('events')} events; props Dec 15-26 2026 only; no alt player ladders); "
        f"counterargument first: no historical seasons/prices and {od.get('dnp_player_markets')} absent/DNP player-markets.",
        f"2. **Coverage/guardrails:** real-vig two-sided consensus player-markets={od.get('consensus_two_sided_player_markets')} "
        f"(ET dates={od.get('et_dates')}, events={od.get('player_events')}, books={list((od.get('player_books') or {}).keys())}); "
        f"alt player ladder rows={od.get('alt_player_ladder_rows')}; translated_main_fair used=0; spread<={SPREAD_MAX}, exact ceil fee, "
        f"DNP excluded (sensitivity includes them as 0); Kalshi NCAAF rows={kq.get('ncaaf_rows')} ({kq.get('ncaaf_et_dates')} ET dates).",
        f"3. **OOS within-2026 diagnostic (non-promotable):** formal tests={m['n_tests']}, BH<=0.05={m['n_BH_q_le_005']}, "
        f"Holm<=0.05={m['n_Holm_q_le_005']}; sig calib cells={v['significant_calibration_cells_bh']}; "
        f"positive ROI cells gate={v['positive_roi_cells_gate']}; no maker-ROI claim.",
        f"4. **Outcomes/tail:** DNP-excluded hit={_pct((dnp.get('PRIMARY_EXCL_DNP') or {}).get('hit_rate'))} vs market "
        f"{_pct((dnp.get('PRIMARY_EXCL_DNP') or {}).get('mean_market_p'))} (DNP-as-zero hit={_pct((dnp.get('SENSITIVITY_DNP_AS_ZERO') or {}).get('hit_rate'))}); "
        f"empirical skew (ALL main)={_num((res.get('tail_accounting_market') or {}).get('empirical_skew'),3)}; "
        f"market-implied skew unavailable (one main-line rung, no ladder); exceedance ratio="
        f"{_num((res.get('tail_accounting_market') or {}).get('exceedance_ratio'),3)}.",
        f"5. **Artifacts:** `{res['artifacts']['script']}`, `{res['artifacts']['json']}`, `{res['artifacts']['md']}`; "
        f"{res['artifacts']['preds_note']}; research only, no DB writes/bets/API/secrets, no git commit/push.",
    ]
    block = "\n".join(lines) + "\n"
    before = os.path.getsize(MASTER) if os.path.exists(MASTER) else 0
    with open(MASTER, "a", encoding="utf-8") as f:
        f.write("\n" + block)
    after = os.path.getsize(MASTER)
    with open(MASTER, "rb") as f:
        f.seek(before)
        appended = f.read()
    assert appended.startswith(b"\n<!-- FBQ-832 verified summary -->")
    assert len(appended) == after - before
    log(f"MASTER_FINDINGS append verified: +{after - before} bytes")
    return True


def main():
    os.makedirs(WORK, exist_ok=True)
    log("parse summaries + PBP")
    summary_events, team_pbp, player_pbp = parse_summaries()
    log("build team_game + player_game")
    team_game = build_team_game(summary_events, team_pbp)
    player_game = build_player_game(summary_events, player_pbp, team_game)
    log("add prior features")
    tg_p, pg_p = add_prior_features(team_game, player_game)
    log("build prop panel")
    panel = build_prop_panel(summary_events, tg_p, pg_p)
    panel = panel.copy()
    panel["spread"] = pd.to_numeric(panel["spread"], errors="coerce")
    base_ok = panel["p_market"].between(1e-6, 1 - 1e-6) & (panel["ask"] > 0)
    non_dnp = ~panel["dnp"]
    spread_ok = panel["spread"] <= SPREAD_MAX
    not_bad = ~panel["mmdd"].isin(BAD_MMDD)
    valid = panel[non_dnp & panel["y"].notna() & base_ok & spread_ok & not_bad].copy().reset_index(drop=True)
    log(f"primary valid panel rows={len(valid)} markets={valid['market'].value_counts().to_dict()}")
    log("walk-forward within-2026 predictions")
    valid, coefs_df, mkt_scale = run_walk_forward(valid, pg_p)
    log("evaluate cells")
    cells, formal, placebos = evaluate_walk_forward(valid, coefs_df)
    # multiplicity
    pvals = [f.get("p") for f in formal]
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for f, q1, q2 in zip(formal, q_bh, q_holm):
        f["q_BH"] = q1
        f["q_Holm"] = q2
    multiplicity = {
        "n_tests": len(formal),
        "n_BH_q_le_005": int(sum((f.get("q_BH") is not None and f["q_BH"] <= 0.05) for f in formal)),
        "n_Holm_q_le_005": int(sum((f.get("q_Holm") is not None and f["q_Holm"] <= 0.05) for f in formal)),
    }
    rung_rows, rung_z05 = build_rung_accounting(valid, cells)
    dnp_sens = dnp_sensitivity(panel)
    # line vs prior mean summary
    line_vs_prior = []
    for short, mkt in list(SHORT2MKT.items()) + [("ALL", None)]:
        s = valid if mkt is None else valid[valid["market"] == mkt]
        if len(s) == 0:
            continue
        zh = s["z_line"] >= 0.5
        z1 = s["z_line"] >= 1.0
        line_vs_prior.append({
            "market": short, "n": int(len(s)),
            "mean_line": float(s["line"].mean()),
            "mean_prior_mean": float(pd.to_numeric(s["prior_mean_mkt"], errors="coerce").mean()),
            "mean_line_minus_prior_mean": float(pd.to_numeric(s["line_minus_prior_mean"], errors="coerce").mean()),
            "median_line_minus_prior_mean": float(pd.to_numeric(s["line_minus_prior_mean"], errors="coerce").median()),
            "n_zhalf": int(zh.sum()), "hit_zhalf": float(s.loc[zh, "y"].mean()) if zh.sum() else None,
            "mkt_p_zhalf": float(s.loc[zh, "p_market"].mean()) if zh.sum() else None,
            "n_z1": int(z1.sum()), "hit_z1": float(s.loc[z1, "y"].mean()) if z1.sum() else None,
            "mkt_p_z1": float(s.loc[z1, "p_market"].mean()) if z1.sum() else None,
        })
    # tail calibration (pooled)
    vp = valid[valid["p_prior"].notna()].copy()
    tail_cal = {"model": reliability(vp["y"].to_numpy(float), vp["p_prior"].to_numpy(float)),
                "market": reliability(vp["y"].to_numpy(float), vp["p_market"].to_numpy(float)),
                "n": int(len(vp))}
    # coef summary
    coef_summary = []
    if len(coefs_df):
        for (feat, mkt), g in coefs_df.groupby(["feature", "market"]):
            coef_summary.append({
                "feature": feat, "market": MARKETS[mkt]["short"],
                "direction": int(g["direction"].iloc[0]),
                "mean_coef": float(g["coef_per_sd"].mean()),
                "median_coef": float(g["coef_per_sd"].median()),
                "min_coef": float(g["coef_per_sd"].min()),
                "max_coef": float(g["coef_per_sd"].max()),
                "fits": int(len(g)),
            })
    # baseline / candidate / highline cell splits
    baseline_cells = [c for c in cells if c["model"] == "M_PRIOR"]
    candidate_cells = [c for c in cells if c["model"].startswith("CAND_")]
    highline_cells = [c for c in cells if c["model"] == "M_PRIOR_HIGHLINE"]
    # coverage audit
    log("audit coverage (Kalshi quote log / results / odds_hist / shadow)")
    coverage = audit_coverage(summary_events, tg_p, pg_p, panel)
    # F3 / Kalshi
    kq = coverage.get("kalshi_quote_time_log", {})
    kr = coverage.get("kalshi_results_jsonl", {})
    prop_et_dates = int(valid["slate_date_et"].nunique())
    kalshi_f3 = {
        "prop_et_dates": prop_et_dates, "prop_eT_dates": prop_et_dates,
        "kalshi_ncaaf_rows": int(kq.get("ncaaf_rows", 0)),
        "kalshi_ncaaf_et_dates": int(kq.get("ncaaf_et_dates", 0)),
        "results_ncaaf_tickers": int(kr.get("ncaaf_tickers", 0)),
        "gate_status": (f"INCONCLUSIVE / forward-shadow pending ({int(kq.get('ncaaf_et_dates', 0))} NCAAF Kalshi ET dates < 15; "
                        f"no alt player ladders)"),
        "alt_player_ladder_available": False,
    }
    # maker diagnostic (CoS-064 G3): no maker claim
    try:
        spec = importlib.util.spec_from_file_location("fbq832_ms", MAKER_SIM_PATH)
        ms = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ms)
        sh = pd.read_parquet(SHADOW_SIM)
        sports = sh["sport"].astype(str).value_counts().to_dict() if "sport" in sh.columns else {}
        maker_diag = {"ok": True, "shadow_rows": int(len(sh)), "sports": sports,
                      "ncaaf_rows": int((sh["sport"].astype(str) == "NCAAF").sum()) if "sport" in sh.columns else 0,
                      "maker_roi_claim": False,
                      "note": "shadow_sim has no football/NCAAF rows; fill-conditional maker sim not applicable to NCAAF; no maker ROI claim"}
    except Exception as e:
        maker_diag = {"ok": False, "error": f"{type(e).__name__}: {e}", "maker_roi_claim": False}
    # verdict gates
    def is_improvement(ft):
        return (ft.get("metric") in ("dBrier", "dLogLoss") and ft.get("val") is not None and
                ft["val"] < 0 and ft.get("ci") is not None and len(ft["ci"]) == 2 and
                ft["ci"][1] is not None and ft["ci"][1] < 0)
    sig_cal = [f for f in formal if f.get("q_BH") is not None and f["q_BH"] <= 0.05 and is_improvement(f)]
    roi_pass = []
    for c in cells:
        if (c.get("n_selected", 0) >= 50 and c.get("roi_post_fee_selected") is not None and
                c["roi_post_fee_selected"] > 0 and
                c.get("roi_selected_ci_gid", [None, None])[0] is not None and c["roi_selected_ci_gid"][0] > 0 and
                c.get("roi_selected_ci_date", [None, None])[0] is not None and c["roi_selected_ci_date"][0] > 0):
            roi_pass.append(c)
    kalshi_gate = kalshi_f3["kalshi_ncaaf_et_dates"] >= 15
    book_sig = int(sum(1 for f in formal if f.get("q_BH") is not None and f["q_BH"] <= 0.05 and is_improvement(f)))
    # coverage insufficient -> INCONCLUSIVE (no multi-season, no prior season, 0 Kalshi ET dates, no alt rungs)
    coverage_insufficient = True
    if coverage_insufficient:
        label = "INCONCLUSIVE"
    elif kalshi_gate and sig_cal and roi_pass:
        label = "EDGE"
    elif kalshi_gate and sig_cal:
        label = "DEPLOYABLE_FIX"
    else:
        label = "NO EDGE"
    verdict = {
        "EDGE": bool(label == "EDGE"), "DEPLOYABLE_FIX": bool(label == "DEPLOYABLE_FIX"),
        "label": label,
        "kalshi_mid_oos_gate": kalshi_f3["gate_status"],
        "significant_calibration_cells_bh": len(sig_cal),
        "positive_roi_cells_gate": len(roi_pass),
        "book_only_bh_signal_cells": book_sig,
        "coverage_insufficient": True,
        "why_it_missed": (
            "Coverage is insufficient for the fixed gate: NCAAF player stats are 2026-only (Oct 27-Dec 26) so F1/F2 seasons are absent; "
            "there is no 2025-26 season for a frozen prior-season F3 fit; NCAAF props exist only Dec 15-26 2026 as main lines "
            "(9 ET dates, 358 two-sided player-markets, 0 alternate player ladders); quote_time_log/results.jsonl contain 0 NCAAF rows "
            "so the Kalshi-mid OOS gate is INCONCLUSIVE. Within-2026 book-close diagnostics show no BH-significant improvement over "
            "B1_market_close and negative taker ROI after vig+fee; strongest bias is DNP exclusion (absent box-score players have hit=0)."
        ),
        "next_hypothesis": (
            "Build a multi-season NCAAF player-game + PBP + closing-prop dataset (2023-26) with player_id crosswalk, participation/DNP flags and "
            "alternate-player ladders; then test OL/DL talent-gap x explosive-run and mobile-QB x pressure cells in the fixed F1/F2/F3 split."
        ),
    }
    # strongest counterargument first
    pd_ = dnp_sens.get("PRIMARY_EXCL_DNP", {})
    ds_ = dnp_sens.get("SENSITIVITY_DNP_AS_ZERO", {})
    counter = (
        f"There is no multi-season NCAAF player-stat history on this box (players.jsonl is {coverage.get('players_jsonl', {}).get('date_min')} to "
        f"{coverage.get('players_jsonl', {}).get('date_max')}, season 2026 only) and no historical NCAAF player prop prices; the fixed "
        f"F1/F2 walk-forward and frozen prior-season F3 fit cannot be run. Local props cover only Dec 15-26 2026, 9 ET dates, main lines "
        f"only (no alternate player ladders), and there are zero NCAAF Kalshi prop quotes. In addition, {coverage.get('odds_api_ncaaf_close', {}).get('dnp_player_markets')} "
        f"player-markets are absent from the box score (likely DNP or zero-stat games); the primary DNP-excluded panel has hit rate "
        f"{_pct(pd_.get('hit_rate'))} vs mean market {_pct(pd_.get('mean_market_p'))}, while counting absent players as zero yields "
        f"{_pct(ds_.get('hit_rate'))} vs {_pct(ds_.get('mean_market_p'))}. Bowl opt-outs add roster noise. Any within-2026 "
        f"book-close result is one-season, non-promotable, and cannot establish an edge."
    )
    within_split = {
        "test_rows": int(len(valid)),
        "test_games": int(valid["gid"].nunique()),
        "test_dates": int(valid["slate_date_et"].nunique()),
        "test_player_games": int(valid[["gid", "player_id"]].dropna().drop_duplicates().shape[0]),
        "train_rows_first_date": int(len(pg_p[(pg_p["slate_date_et"] < valid["slate_date_et"].min()) &
                                                (~pg_p["mmdd"].isin(BAD_MMDD)) & (pg_p["prior_n_games"] >= 1)])),
        "consensus_pm": int(len(panel)),
        "non_dnp_pm": int(((~panel["dnp"]) & base_ok).sum()),
        "spread_ok_pm": int(((~panel["dnp"]) & base_ok & spread_ok).sum()),
        "valid_pm": int(len(valid)),
        "market_scale": mkt_scale,
    }
    tail_mkt = {}
    for r in rung_rows:
        if r["family"] == "ALL_MAIN":
            tail_mkt = r
            break
    artifacts = {
        "script": os.path.relpath(__file__, ROOT),
        "json": os.path.relpath(safe_out(OUT_JSON), ROOT),
        "md": os.path.relpath(safe_out(OUT_MD), ROOT),
    }
    preds_note = ""
    out_json_path = safe_out(OUT_JSON)
    out_md_path = safe_out(OUT_MD)
    preds_path = safe_out(OUT_PREDS)
    if label in ("EDGE", "DEPLOYABLE_FIX"):
        preds_note = f"retained at `{os.path.relpath(preds_path, ROOT)}` per FBQ-667 hygiene (verdict {label})"
    else:
        preds_note = ("written during run then deleted per FBQ-667 hygiene (non-EDGE/INCONCLUSIVE verdict); "
                      "no raw prediction CSV/parquet retained")
    artifacts["preds_note"] = preds_note
    new_candidate_variables = {
        "oline_talent_gap": "team prior rush yards/carry minus opponent prior rush yards/carry allowed (box/PBP OL-DL talent-gap run proxy)",
        "team_explosive15_prior": "team prior share of rush plays >=15 yards (PBP explosive-run history)",
        "player_explosive15_prior": "player prior share of own PBP rush attempts >=15 yards",
        "qb_mobile_share_prior": "player prior carry share (carries / team rush attempts) for pass props (mobile QB scrambling share)",
        "opp_pressure_rate_prior": "opponent prior (sacks + QB hurries) / dropbacks from PBP (blitz/pressure proxy)",
        "qb_mobile_x_pressure": "qb_mobile_share_prior * opp_pressure_rate_prior (mobile QB vs pressure)",
        "pass_protection_prior": "team prior pressure rate allowed (sacks+hurries)/dropbacks",
        "wr1_target_share_prior": "player prior target share (PBP named targets / team pass attempts)",
        "opp_pass_weakness_prior": "opponent prior passing yards allowed per pass attempt (weak coverage proxy)",
        "wr1_x_weak_cov": "wr1_target_share_prior * opp_pass_weakness_prior (WR1 vs weak coverage)",
        "team_pass_exp20_prior": "team prior share of PBP pass attempts >=20 yards (explosive pass play history)",
    }
    res = {
        "study": "FBQ-832",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "counterargument_first": counter,
        "coverage": coverage,
        "within_2026_split": within_split,
        "line_vs_prior": line_vs_prior,
        "rung_family_accounting": rung_rows,
        "rung_family_z05_descriptive": rung_z05,
        "dnp_sensitivity": dnp_sens,
        "tail_accounting_market": tail_mkt,
        "oos_diagnostic": {
            "label": "WF_2026_within_season (non-promotable)",
            "baseline_cells": baseline_cells,
            "candidate_cells": candidate_cells,
            "high_line_cells": highline_cells,
        },
        "tail_calibration": tail_cal,
        "feature_discovery": {
            "new_candidate_variables": new_candidate_variables,
            "candidate_cells": candidate_cells,
            "placebos": placebos,
            "coef_summary": coef_summary,
        },
        "formal_tests": formal,
        "multiplicity": multiplicity,
        "kalshi_f3": kalshi_f3,
        "maker_diagnostic": maker_diag,
        "ingest_spec": INGEST_SPEC,
        "guardrails": [
            "No git commit/push; no secrets; no database writes (odds_hist.db opened ?mode=ro only); no live models/recorders/port 8787 touched.",
            "CoS-064 G1: translated_main_fair used=0; real-vig two-sided consensus at modal line; spread<=0.05; exact ceil taker fee ceil(7*p*(1-p))/100; DNP scalar settlements excluded (sensitivity includes them as zero).",
            "CoS-064 G2: all UTC timestamps converted to America/New_York ET slate_date; prop ET dates=9 (<15) so F3 Kalshi gate INCONCLUSIVE.",
            "CoS-064 G3: maker diagnostic run against fbq404_work/shadow_sim.parquet; no NCAAF rows; no maker-ROI claim.",
            "Paid-feed lookahead ban: PFF snapshot is NFL-only, single capture 2026-12-26 09:25 PT; never used as a pregame feature.",
            "No SGP/RFQ smearing, no naive product SGP baseline, no soft retail triggers; research only, no bets/orders/APIs.",
            "FBQ-667 hygiene: raw OOS prediction panel deleted after non-EDGE/INCONCLUSIVE verdict; intermediate work files removed.",
            "No-overwrite guard: target report/json absent and untracked; safe_out checked before write.",
        ],
        "artifacts": artifacts,
    }
    # write compact OOS preds (then delete if non-winner)
    pred_cols = ["slate_date_et", "gid", "player_id", "player", "market", "line", "actual", "y",
                 "ask", "p_market", "p_prior", "z_line", "line_minus_prior_mean"]
    pred_out = valid[[c for c in pred_cols if c in valid.columns]].copy()
    pred_out["kalshi_mid"] = np.nan
    pred_out["p_model"] = pred_out["p_prior"]
    pred_out["p_b1"] = pred_out["p_market"]
    pred_out["fold"] = "WF_2026_within_season"
    pred_out.to_csv(preds_path, index=False)
    log(f"wrote preds rows={len(pred_out)} to {preds_path}")
    # write JSON + MD
    res_clean = clean_json(res)
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump(res_clean, f, indent=2, allow_nan=False)
    md = render_md(res_clean)
    with open(out_md_path, "w", encoding="utf-8") as f:
        f.write(md)
    log(f"wrote json={out_json_path} md={out_md_path}")
    append_master(res_clean)
    # cleanup raw prediction dump + work intermediates (non-winner)
    if label not in ("EDGE", "DEPLOYABLE_FIX") and os.environ.get("FBQ832_KEEP_WORK") != "1":
        try:
            if os.path.exists(preds_path):
                os.remove(preds_path)
                log(f"deleted raw preds {os.path.basename(preds_path)} per FBQ-667 hygiene")
        except Exception as e:
            log(f"preds delete error: {e}")
        try:
            import shutil
            if os.path.isdir(WORK):
                shutil.rmtree(WORK)
                log("removed fbq832_work intermediates")
        except Exception as e:
            log(f"work cleanup error: {e}")
    # compact summary to stdout
    summary = {
        "verdict": verdict["label"],
        "valid_rows": int(len(valid)),
        "markets": valid["market"].value_counts().to_dict(),
        "et_dates": prop_et_dates,
        "formal_tests": multiplicity["n_tests"],
        "BH_sig": multiplicity["n_BH_q_le_005"],
        "Holm_sig": multiplicity["n_Holm_q_le_005"],
        "baseline_cells": [{k: c.get(k) for k in ("family", "n", "hit_rate", "mean_market_p", "mean_p_model", "dBrier", "dLogLoss", "roi_post_fee_all")} for c in baseline_cells],
        "high_line_cells": [{k: c.get(k) for k in ("family", "n", "hit_rate", "mean_market_p", "dBrier", "dLogLoss", "roi_post_fee_all")} for c in highline_cells],
        "candidate_cells": [{k: c.get(k) for k in ("family", "n", "hit_rate", "mean_market_p", "dBrier", "dLogLoss", "mean_coef_per_sd", "roi_post_fee_all")} for c in candidate_cells],
        "dnp_sensitivity": {k: {kk: d.get(kk) for kk in ("n", "hit_rate", "mean_market_p", "roi_post_fee_all")} for k, d in dnp_sens.items()},
        "kalshi": kalshi_f3,
        "tail_calibration": {"model_overall_slope": tail_cal["model"]["overall"].get("slope"),
                             "model_top_slope": tail_cal["model"]["top_quartile"].get("slope"),
                             "market_overall_slope": tail_cal["market"]["overall"].get("slope"),
                             "market_top_slope": tail_cal["market"]["top_quartile"].get("slope")},
    }
    print(json.dumps(clean_json(summary), indent=2))


if __name__ == "__main__":
    main()
