#!/usr/bin/env python3
"""FBQ-663 (t2735u-d/e): NBA Physicality, Schedule & Ref Micro-Contexts.

Research only. Zero live wiring. Reads local parquet/pkl/json/JSONL read-only.
Writes only under research/freebuff_runs/. All heavy compute is local
NumPy/SciPy/DuckDB; only compact JSON/Markdown summaries are printed.

Hypothesis: multi-factor fatigue x altitude x ref-whistle x pace interactions
(3-in-4 / 4-in-6 road density, first home game after road trip, Denver/Utah
altitude, ref crew FT/foul rate, age/weight/minutes-load 2H fade vs high-pace
opponents) beat BOTH B1_market_close and Kalshi mid on NBA games/props.

Guardrails (CoS-064):
  1. NO synthetic-ask ROI: historical F1/F2 use real-vig consensus_main only
     (translated_main_fair rows are filtered out). F3 uses real Kalshi asks
     from quote_time_log + results.jsonl (player props) and box-resolved
     game totals/spreads, spread<=0.05, exact ceil taker fees.
  2. ET slate_date everywhere (UTC timestamps converted to America/New_York);
     Nov 28-29 excluded; full Dec-2026 F3 coverage gate audited.
  3. Maker arms only through maker_fill_simulator.py against
     fbq404_work/shadow_sim.parquet (diagnostic: 9 ET dates < 15).

Outputs:
  fbq663_t2735u_de_nba_fatigue_altitude_ref_whistle_2h_fade_micro_contexts.json
  fbq663_t2735u_de_nba_fatigue_altitude_ref_whistle_2h_fade_micro_contexts.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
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
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingRegressor

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
STEM = "fbq663_t2735u_de_nba_fatigue_altitude_ref_whistle_2h_fade_micro_contexts"
WORK = os.path.join(RUN, "fbq663_work")
JSON_PATH = os.path.join(RUN, STEM + ".json")
MD_PATH = os.path.join(RUN, STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")
FROZEN_EVAL = os.path.join(RUN, "frozen_evaluator.py")
BLIND_RECOMPUTE = os.path.join(RUN, "blind_recompute.py")
MAKER_SIM_PATH = os.path.join(RUN, "maker_fill_simulator.py")

BASE_PATH = os.path.join(RUN, "fs_nba_base.parquet")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
PF_PATH = os.path.join(ROOT, "data", "nba_factors", "player_features.pkl")
TG_PATH = os.path.join(ROOT, "data", "nba_factors", "team_games.pkl")
REF_HIST = os.path.join(ROOT, "research", "matchup_features", "from_officials_context",
                        "ref_history", "nba_games_refs.csv")
BOX_CUR_GLOB = os.path.join(ROOT, "data", "raw", "nba_box", "*.json")
BOX_V2_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "box", "*.json")
SUMMARY_GLOB = os.path.join(ROOT, "data", "raw", "nba_v2", "summary", "*.json")
ATHLETES_GLOB = os.path.join(ROOT, "data", "nba_factors", "athletes", "*.json")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_SIM = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")

SEED = 6632026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
FEE_TAKER = 0.07
H29_CUT = 1.0854
STATS_NBA = ("pts", "reb", "ast", "tpm")
SERIES_NBA = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
SEASON_MAP = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27"}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": ["2024-25"]},
    "F2": {"train": ["2023-24", "2024-25"], "test": ["2025-26"]},
    "F3": {"train": ["2023-24", "2024-25", "2025-26"], "test": "Dec-2026"},
}
T0 = time.time()


def log(msg):
    print(f"[FBQ663 {time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(obj):
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp,)):
        return obj.isoformat()
    if obj is None or isinstance(obj, str):
        return obj
    try:
        if pd.isna(obj):
            return None
    except Exception:
        pass
    return obj


def norm_name(s) -> str:
    s = str(s or "").lower().strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


TEAM_FIX = {
    "UTA": "UTAH", "UTH": "UTAH", "NOP": "NO", "NOH": "NO", "NOK": "NO",
    "NYK": "NY", "GSW": "GS", "GOS": "GS", "BRK": "BKN", "NJN": "BKN",
    "PHO": "PHX", "SAS": "SA", "SAN": "SA", "WAS": "WSH", "WASN": "WSH",
    "CHO": "CHA", "CHH": "CHA", "DENV": "DEN", "ARI": "UTA", "WAS": "WSH",
    "LA": "LAL", "LAClippers": "LAC",
}


def norm_team(x) -> str:
    s = str(x or "").strip().upper()
    return TEAM_FIX.get(s, s)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return expit(np.clip(np.asarray(z, dtype=float), -35.0, 35.0))


def fee_ceil_arr(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def utc_to_et_date(raw):
    if raw is None:
        return None
    try:
        ts = pd.Timestamp(raw)
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        return ts.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return None


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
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
    tmp[order] = np.clip(q, 0, 1)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def stable_seed(*parts):
    s = 0
    for p in parts:
        for ch in str(p):
            s = (s * 131 + ord(ch)) % 1000003
    return int(s)


def cluster_boot_diff(diff, clusters, B=B_BOOT, seed=SEED, direction="le0"):
    """Cluster bootstrap of mean(diff). direction='le0' p=P(mean<=0) for ROI>0;
    direction='ge0' p=P(mean>=0) for loss improvement (diff<0)."""
    d = np.asarray(diff, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return {"n": 0, "mean": None, "ci": [None, None], "p": None}
    cl = pd.factorize(pd.Series(clusters).astype(str).iloc[:len(d)], sort=False)
    codes, C = np.asarray(cl[0], int), len(cl[1])
    if C < 2:
        mean = float(d.mean())
        p = 0.5
        return {"n": int(len(d)), "mean": mean, "ci": [mean, mean], "p": p, "n_clusters": C}
    rng = np.random.default_rng(seed + C)
    s = np.bincount(codes, weights=d, minlength=C)
    cnt = np.bincount(codes, minlength=C).astype(float)
    idx = rng.integers(0, C, size=(B, C))
    draws = s[idx].sum(1) / np.maximum(cnt[idx].sum(1), 1e-9)
    if direction == "ge0":
        p = float((np.sum(draws >= 0) + 1) / (B + 1))
    else:
        p = float((np.sum(draws <= 0) + 1) / (B + 1))
    return {"n": int(len(d)), "mean": float(d.mean()),
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": p, "n_clusters": int(C)}


def cluster_boot_ratio(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    ok = np.isfinite(profit) & np.isfinite(cost)
    profit, cost = profit[ok], cost[ok]
    cl = pd.factorize(pd.Series(clusters).astype(str).iloc[:len(profit)], sort=False)
    codes, C = np.asarray(cl[0], int), len(cl[1])
    if len(profit) == 0 or cost.sum() <= 0:
        return {"n": int(len(profit)), "roi": None, "ci": [None, None], "p": None}
    roi = float(profit.sum() / cost.sum())
    if C < 2:
        return {"n": int(len(profit)), "roi": roi, "ci": [roi, roi], "p": 0.5, "n_clusters": C}
    rng = np.random.default_rng(seed + C + 17)
    ps = np.bincount(codes, weights=profit, minlength=C)
    cs = np.bincount(codes, weights=cost, minlength=C)
    idx = rng.integers(0, C, size=(B, C))
    draws = ps[idx].sum(1) / np.maximum(cs[idx].sum(1), 1e-12)
    p = float((np.sum(draws <= 0) + 1) / (B + 1))
    return {"n": int(len(profit)), "roi": roi,
            "ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p": p, "n_clusters": int(C)}


def eval_delta_loss(y, p_mod, p_mkt, gid, date, seed=SEED):
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_mod, float), 1e-6, 1 - 1e-6)
    pk = np.clip(np.asarray(p_mkt, float), 1e-6, 1 - 1e-6)
    bm = (y - pm) ** 2
    bk = (y - pk) ** 2
    lm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    lk = -(y * np.log(pk) + (1 - y) * np.log(1 - pk))
    out = {"n": int(len(y)), "y_mean": float(y.mean()) if len(y) else None,
           "brier_model": float(bm.mean()) if len(y) else None,
           "brier_market": float(bk.mean()) if len(y) else None,
           "brier_delta": float((bm - bk).mean()) if len(y) else None,
           "ll_model": float(lm.mean()) if len(y) else None,
           "ll_market": float(lk.mean()) if len(y) else None,
           "ll_delta": float((lm - lk).mean()) if len(y) else None}
    if len(y) >= 2:
        rb = cluster_boot_diff(bm - bk, gid, seed=seed + 3, direction="ge0")
        rd = cluster_boot_diff(bm - bk, date, seed=seed + 5, direction="ge0")
        lb = cluster_boot_diff(lm - lk, gid, seed=seed + 7, direction="ge0")
        ld = cluster_boot_diff(lm - lk, date, seed=seed + 9, direction="ge0")
        out["brier_ci_gid"] = rb["ci"]
        out["brier_ci_date"] = rd["ci"]
        out["ll_ci_gid"] = lb["ci"]
        out["ll_ci_date"] = ld["ci"]
        out["p_brier_gid"] = rb["p"]
        out["p_brier_date"] = rd["p"]
        out["p_ll_gid"] = lb["p"]
        out["p_ll_date"] = ld["p"]
        out["p_brier"] = float(max(rb["p"], rd["p"]))
        out["p_ll"] = float(max(lb["p"], ld["p"]))
    return out


# ---------------------------------------------------------------------------
# Results map + F3 quote panel
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    counts = {"yes": 0, "no": 0, "scalar": 0, "other": 0}
    global_tickers = set()
    global_dates = set()
    with open(RESULTS_PATH) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get("ticker")
            if not tk:
                continue
            v = str(r.get("result", "")).lower()
            st = str(r.get("status", "")).lower()
            if v in ("yes", "no") and st in ("finalized", ""):
                global_tickers.add(tk)
                m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", tk)
                if m:
                    try:
                        global_dates.add(datetime.strptime(m.group(1), "%y%b%d").strftime("%Y-%m-%d"))
                    except Exception:
                        pass
            pre = tk.split("-")[0]
            if pre in SERIES_NBA:
                if v in ("yes", "no") and st in ("finalized", ""):
                    res[tk] = v
                    counts[v] += 1
                elif "scalar" in v:
                    counts["scalar"] += 1
                else:
                    counts["other"] += 1
            else:
                if v in ("yes", "no"):
                    counts[v] += 1 if pre not in SERIES_NBA else 0
                elif "scalar" in v:
                    counts["scalar"] += 1 if pre not in SERIES_NBA else 0
    audit = {
        "nba_prop_result_tickers": len(res),
        "nba_result_counts": counts,
        "global_binary_tickers": len(global_tickers),
        "global_dates": len(global_dates),
        "global_date_min": min(global_dates) if global_dates else None,
        "global_date_max": max(global_dates) if global_dates else None,
        "scalar_rows": counts["scalar"],
    }
    log(f"results map: NBA props={len(res):,}, global_binary={len(global_tickers):,}, dates={len(global_dates)}")
    return res, audit


def load_f3_panel(con):
    """Nearest-T60 real-Kalshi NBA panel (props + game totals/spreads), ET date."""
    q = f"""
    WITH base AS (
      SELECT t.ticker, t.side, upper(t.sport) AS sport, t.series, t.line, t.player, t.team,
             t.game_key, t.game_id, t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip,
             t.bid, t.ask, 0.5*(t.bid+t.ask) AS mid, t.game_start_utc,
             timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE AS sd
      FROM read_parquet('{SNAP_GLOB}', union_by_name=True) t
      WHERE t.sport='NBA' AND t.side IN ('yes','no') AND t.pregame AND t.ask_valid
        AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<={SPREAD_MAX}
        AND t.minutes_to_tip>=5 AND t.game_start_utc IS NOT NULL
        AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
            BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
        AND strftime(timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE,'%m-%d')
            NOT IN ('11-28','11-29')
        AND t.series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT','KXNBATOTAL','KXNBASPREAD')
    ),
    snap AS (
      SELECT DISTINCT game_key, upper(sport) AS sport, snapshot_id, snapshot_ts_utc, minutes_to_tip,
             row_number() OVER (PARTITION BY game_key, upper(sport)
                 ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) AS rn
      FROM base WHERE minutes_to_tip BETWEEN 5 AND 240
    ),
    picks AS (SELECT game_key, sport, snapshot_id, snapshot_ts_utc FROM snap WHERE rn=1)
    SELECT t.ticker, t.side, t.sport, t.series, t.line, t.player, t.team, t.game_key, t.game_id,
           t.snapshot_id, t.snapshot_ts_utc, t.minutes_to_tip, t.bid, t.ask, t.mid,
           t.game_start_utc, t.sd
    FROM base t JOIN picks p ON t.game_key=p.game_key AND t.sport=p.sport
      AND t.snapshot_id=p.snapshot_id AND t.snapshot_ts_utc=p.snapshot_ts_utc
    """
    df = con.execute(q).fetchdf()
    if not len(df):
        return df
    for c in ["line", "bid", "ask", "mid", "minutes_to_tip"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["date"] = df["sd"].astype(str).str[:10]
    df["game_id"] = df["game_id"].astype(str)
    df["game_key"] = df["game_key"].astype(str)
    df["side_l"] = df["side"].astype(str).str.lower()
    df["spread"] = df["ask"] - df["bid"]
    df["pname"] = df["player"].map(norm_name)
    df["team"] = df["team"].map(norm_team)
    log(f"F3 NBA quote panel rows={len(df):,}, dates={df['date'].nunique()}, games={df['game_id'].nunique()}")
    return df


# ---------------------------------------------------------------------------
# Box parsing (ET dates) + 2026-27 teams/players
# ---------------------------------------------------------------------------
def parse_box_files(paths):
    player_rows, team_rows = [], []
    for p in paths:
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        raw = str(d.get("date", ""))
        date_et = utc_to_et_date(raw) or raw[:10]
        gid = str(d.get("id", ""))
        team_items = d.get("players", []) or []
        game_teams, team_stats = [], []
        for t in team_items:
            team = norm_team((t.get("team") or {}).get("abbreviation", ""))
            if not team:
                continue
            recs = []
            for st in t.get("statistics", []) or []:
                names = st.get("names", []) or []
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    pid = str(ath.get("id", "") or "")
                    disp = str(ath.get("displayName", "") or "")
                    vals = a.get("stats", []) or []

                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None

                    def num(x):
                        try:
                            v = float(x)
                            return v if np.isfinite(v) else np.nan
                        except Exception:
                            return np.nan

                    def split(x):
                        if x is None:
                            return np.nan, np.nan
                        try:
                            a0, a1 = str(x).split("-")
                            return float(a0), float(a1)
                        except Exception:
                            return np.nan, np.nan

                    mn = num(gv("MIN", "minutes"))
                    fgm, fga = split(gv("FG"))
                    tpm, tpa = split(gv("3PT"))
                    ftm, fta = split(gv("FT"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mn)) or (mn <= 0))
                    rec = {
                        "gid": gid, "pid": pid, "date": date_et, "player": disp,
                        "name_norm": norm_name(disp), "team": team, "dnp": dnp,
                        "starter": int(bool(a.get("starter"))),
                        "min": mn, "pts": num(gv("PTS", "points")), "reb": num(gv("REB", "rebounds")),
                        "ast": num(gv("AST", "assists")), "tpm": tpm, "blk": num(gv("BLK")),
                        "oreb": num(gv("OREB")), "dreb": num(gv("DREB")), "stl": num(gv("STL")),
                        "pf": num(gv("PF")), "tov": num(gv("TO", "TOV")),
                        "fgm": fgm, "fga": fga, "tpa": tpa, "ftm": ftm, "fta": fta,
                    }
                    recs.append(rec)
                    player_rows.append(rec)
            if not recs:
                continue
            pdt = pd.DataFrame(recs).drop_duplicates(["pid"], keep="first")
            played = pdt[pdt["dnp"] == 0]
            tot = {c: float(np.nansum(pd.to_numeric(played[c], errors="coerce").to_numpy(float)))
                   for c in ["pts", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb",
                             "ast", "blk", "stl", "pf", "tov", "min"]}
            sm = played[played["starter"] == 1]
            tot["starter_min"] = float(np.nansum(pd.to_numeric(sm["min"], errors="coerce").to_numpy(float)))
            tot["bench_min"] = float(tot["min"] - tot["starter_min"])
            tot["team_height"] = np.nan
            game_teams.append(team)
            team_stats.append((team, tot))
        if len(team_stats) == 2:
            home_team = game_teams[1]
            for i, (team, tot) in enumerate(team_stats):
                opp, o = team_stats[1 - i]
                rec = {"gid": gid, "date": date_et, "team": team, "opp": opp,
                       "home": int(team == home_team)}
                rec.update(tot)
                rec["opp_pts"] = o["pts"]
                team_rows.append(rec)
    box_p = pd.DataFrame(player_rows).drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    box_t = pd.DataFrame(team_rows).drop_duplicates(["gid", "team"]).reset_index(drop=True)
    omap = {(r.gid, r.team): r.opp for r in box_t.itertuples(index=False)}
    if len(box_p):
        box_p["opp"] = [omap.get((r.gid, r.team), "") for r in box_p.itertuples(index=False)]
    return box_p, box_t


def load_bio():
    rows = []
    for p in glob.glob(ATHLETES_GLOB):
        try:
            d = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        pos = d.get("position") or {}
        rows.append({"pid": str(d.get("id", "")),
                     "dob_bio": str(d.get("dateOfBirth", ""))[:10],
                     "height_bio": d.get("height"), "weight_bio": d.get("weight"),
                     "pos_bio": pos.get("abbreviation") or pos.get("name") or ""})
    return pd.DataFrame(rows).drop_duplicates("pid").reset_index(drop=True)


def schedule_from_games(g):
    """Causal schedule features from team-game rows (within one team/season)."""
    g = g.sort_values(["date", "gid"]).reset_index(drop=True)
    dates = [datetime.strptime(str(x)[:10], "%Y-%m-%d").date() for x in g["date"]]
    n = len(g)
    keys = ["rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight", "games_last7",
            "travel_miles", "tz_shift", "tz_abs", "altitude_visitor", "altitude_second_night",
            "trip_game_no", "home_after_trip_len"]
    out = {k: np.full(n, np.nan) for k in keys}
    prev_away = 0
    for i in range(n):
        r = g.iloc[i]
        if i > 0:
            gap = (dates[i] - dates[i - 1]).days
            out["rest_days"][i] = gap
            out["b2b"][i] = 1.0 if gap <= 1 else 0.0
        else:
            out["b2b"][i] = 0.0
        out["three_in_four"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 3) >= 3 else 0.0
        out["four_in_six"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 5) >= 4 else 0.0
        out["five_in_eight"][i] = 1.0 if sum(1 for j in range(i + 1) if 0 <= (dates[i] - dates[j]).days <= 7) >= 5 else 0.0
        out["games_last7"][i] = float(sum(1 for j in range(i) if 1 <= (dates[i] - dates[j]).days <= 7))
        team = norm_team(r.get("team", ""))
        opp = norm_team(r.get("opp", ""))
        home = int(r.get("home", 0) or 0)
        if home == 0:
            out["trip_game_no"][i] = float(prev_away + 1)
            out["home_after_trip_len"][i] = 0.0
            prev_away += 1
        else:
            out["trip_game_no"][i] = 0.0
            out["home_after_trip_len"][i] = float(prev_away)
            prev_away = 0
        city = team if home == 1 else opp
        alt = 1.0 if (city in ("DEN", "UTAH")) else 0.0
        out["altitude_visitor"][i] = 1.0 if (home == 0 and opp in ("DEN", "UTAH")) else 0.0
        if i > 0:
            prev_home = int(g.iloc[i - 1].get("home", 0) or 0)
            p_team = norm_team(g.iloc[i - 1].get("team", ""))
            p_opp = norm_team(g.iloc[i - 1].get("opp", ""))
            prev_city = p_team if prev_home == 1 else p_opp
            cur_city = team if home == 1 else opp
            out["altitude_second_night"][i] = 1.0 if (
                out["b2b"][i] == 1.0 and prev_city in ("DEN", "UTAH") and cur_city != prev_city) else 0.0
            if prev_city in CITY and cur_city in CITY:
                lat1, lon1 = map(math.radians, CITY[prev_city][:2])
                lat2, lon2 = map(math.radians, CITY[cur_city][:2])
                dlat, dlon = lat2 - lat1, lon2 - lon1
                h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
                out["travel_miles"][i] = 3958.8 * 2 * math.asin(min(1.0, math.sqrt(h)))
                tz = CITY[cur_city][2] - CITY[prev_city][2]
                out["tz_shift"][i] = tz
                out["tz_abs"][i] = abs(tz)
        else:
            out["altitude_second_night"][i] = 0.0
    for k, v in out.items():
        g[k] = v
    g["altitude_game"] = [1.0 if ((int(r.home) == 1 and r.team in ("DEN", "UTAH")) or
                                  (int(r.home) == 0 and r.opp in ("DEN", "UTAH"))) else 0.0
                          for r in g.itertuples(index=False)]
    return g


# City map for travel/tz (mirrors models/nba_situ/geo.py)
CITY = {
    'Atlanta': (33.757, -84.396, -5), 'Boston': (42.366, -71.062, -5), 'Brooklyn': (40.683, -73.975, -5),
    'Charlotte': (35.225, -80.839, -5), 'Chicago': (41.881, -87.674, -6), 'Cleveland': (41.496, -81.688, -5),
    'Dallas': (32.790, -96.810, -6), 'Denver': (39.749, -105.008, -7), 'Detroit': (42.341, -83.055, -5),
    'Houston': (29.751, -95.362, -6), 'Indianapolis': (39.764, -86.156, -5),
    'Inglewood': (33.945, -118.343, -8), 'Los Angeles': (34.043, -118.267, -8),
    'Memphis': (35.138, -90.051, -6), 'Miami': (25.781, -80.188, -5), 'Milwaukee': (43.045, -87.917, -6),
    'Minneapolis': (44.979, -93.276, -6), 'New Orleans': (29.949, -90.082, -6),
    'New York': (40.751, -73.993, -5), 'Oklahoma City': (35.463, -97.515, -6),
    'Orlando': (28.539, -81.384, -5), 'Philadelphia': (39.901, -75.172, -5), 'Phoenix': (33.446, -112.071, -7),
    'Portland': (45.532, -122.667, -8), 'Sacramento': (38.580, -121.500, -8),
    'Salt Lake City': (40.768, -111.901, -7), 'San Antonio': (29.427, -98.438, -6),
    'San Francisco': (37.768, -122.388, -8), 'Toronto': (43.643, -79.379, -5), 'Washington': (38.898, -77.021, -5),
    'Las Vegas': (36.103, -115.178, -8), 'Mexico City': (19.404, -99.097, -6),
}
HOME_CITY = {
    'ATL': 'Atlanta', 'BOS': 'Boston', 'BKN': 'Brooklyn', 'CHA': 'Charlotte', 'CHI': 'Chicago',
    'CLE': 'Cleveland', 'DAL': 'Dallas', 'DEN': 'Denver', 'DET': 'Detroit', 'GS': 'San Francisco',
    'HOU': 'Houston', 'IND': 'Indianapolis', 'LAC': 'Inglewood', 'LAL': 'Los Angeles', 'MEM': 'Memphis',
    'MIA': 'Miami', 'MIL': 'Milwaukee', 'MIN': 'Minneapolis', 'NO': 'New Orleans', 'NY': 'New York',
    'OKC': 'Oklahoma City', 'ORL': 'Orlando', 'PHI': 'Philadelphia', 'PHX': 'Phoenix', 'POR': 'Portland',
    'SAC': 'Sacramento', 'SA': 'San Antonio', 'TOR': 'Toronto', 'UTAH': 'Salt Lake City', 'WSH': 'Washington',
}


def build_team_f3(box_t_26, box_p_26, bio, team_hist):
    tf = box_t_26.copy()
    tf["team"] = tf["team"].map(norm_team)
    tf["opp"] = tf["opp"].map(norm_team)
    tf["date"] = tf["date"].astype(str).str[:10]
    tf["season_s"] = "2026-27"
    tf["home"] = pd.to_numeric(tf["home"], errors="coerce").fillna(0).astype(int)
    tf["margin"] = tf["pts"] - tf["opp_pts"]
    tf["pts_total"] = tf["pts"] + tf["opp_pts"]
    tf["poss"] = tf["fga"] + 0.44 * tf["fta"] - tf["oreb"] + tf["tov"]
    game_min = np.where(tf["min"] >= 245, tf["min"] / 5.0, 48.0)
    tf["pace_game"] = tf["poss"] * 48.0 / np.maximum(game_min, 1.0)
    tf["net_rtg_game"] = tf["margin"] / np.maximum(tf["poss"], 1.0) * 100.0
    # prior-season team pace fallback
    th = team_hist.copy()
    th["team"] = th["team"].map(norm_team)
    th["season_s"] = pd.to_numeric(th["season"], errors="coerce").map(SEASON_MAP)
    fallback = th[th["season_s"] == "2025-26"].groupby("team")["pace"].mean().to_dict()
    league_pace = float(th[th["season_s"] == "2025-26"]["pace"].mean()) if len(th) else 100.0
    parts = []
    for (team, season), g in tf.groupby(["team", "season_s"], sort=False):
        g = schedule_from_games(g)
        g = g.sort_values(["date", "gid"]).reset_index(drop=True)
        g["team_pace"] = g["pace_game"].shift(1).expanding(min_periods=1).mean()
        g["team_pace"] = g["team_pace"].fillna(fallback.get(team, league_pace))
        g["team_net_rtg_prior"] = g["net_rtg_game"].shift(1).expanding(min_periods=1).mean().fillna(0.0)
        g["team_starter_min_prior"] = g["starter_min"].shift(1).rolling(10, min_periods=1).mean()
        parts.append(g)
    team_f3 = pd.concat(parts, ignore_index=True)
    own = [c for c in ["rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
                       "games_last7", "travel_miles", "tz_shift", "tz_abs", "altitude_game",
                       "altitude_visitor", "altitude_second_night", "trip_game_no",
                       "home_after_trip_len", "team_pace", "team_net_rtg_prior",
                       "team_starter_min_prior"] if c in team_f3.columns]
    of = team_f3[["gid", "team"] + own].copy()
    of.columns = ["gid", "opp"] + ["opp_" + c for c in own]
    team_f3 = team_f3.merge(of, on=["gid", "opp"], how="left")
    team_f3["rest_adv"] = pd.to_numeric(team_f3["rest_days"], errors="coerce") - pd.to_numeric(team_f3["opp_rest_days"], errors="coerce")
    team_f3["opp_pace"] = team_f3["opp_team_pace"]
    # team prior age/weight from player box + bio (strictly prior games)
    pb = box_p_26.copy()
    pb["pid"] = pb["pid"].astype(str)
    pb = pb.merge(bio[["pid", "dob_bio", "height_bio", "weight_bio"]], on="pid", how="left")
    dob = pd.to_datetime(pb["dob_bio"], errors="coerce")
    gd = pd.to_datetime(pb["date"], errors="coerce")
    pb["age"] = ((gd - dob).dt.days / 365.25).astype(float)
    pb["height"] = pd.to_numeric(pb["height_bio"], errors="coerce")
    pb["weight"] = pd.to_numeric(pb["weight_bio"], errors="coerce")
    pb_ok = pb[(pb["dnp"] == 0) & (pd.to_numeric(pb["min"], errors="coerce") > 0)].copy()
    agg = pb_ok.groupby(["gid", "team"]).agg(
        avg_age=("age", "mean"), avg_weight=("weight", "mean"), avg_height=("height", "mean"),
        starter_n=("starter", "sum"), team_min=("min", "sum")).reset_index()
    team_f3 = team_f3.merge(agg, on=["gid", "team"], how="left")
    team_f3 = team_f3.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    g = team_f3.groupby("team", sort=False)
    for c, out_c in [("avg_age", "team_age_prior"), ("avg_weight", "team_weight_prior"),
                     ("avg_height", "team_height_prior")]:
        team_f3[out_c] = g[c].transform(lambda s: s.shift(1).expanding(min_periods=1).mean())
    return team_f3


def build_player_log(team_hist, team_f3, box_p_26, bio):
    pf = pd.read_pickle(PF_PATH)
    cols = ["gid", "pid", "team", "opp", "date", "season", "min", "pts", "reb", "ast",
            "tpm", "tpa", "fga", "fta", "pf", "starter", "pos", "height", "weight", "dob", "age"]
    pf = pf[[c for c in cols if c in pf.columns]].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].map(norm_team)
    pf["opp"] = pf["opp"].map(norm_team)
    pf["date"] = pf["date"].astype(str).str[:10]
    pf["season_s"] = pd.to_numeric(pf["season"], errors="coerce").map(SEASON_MAP)
    pf = pf[pf["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    pf["min"] = pd.to_numeric(pf["min"], errors="coerce")
    pf = pf[np.isfinite(pf["min"]) & (pf["min"] > 0)].copy()
    pf["dob"] = pf.get("dob", pd.Series(index=pf.index, dtype=object)).astype(str).str[:10]
    pf["source"] = "pf"

    b = box_p_26[(box_p_26["dnp"] == 0) & (pd.to_numeric(box_p_26["min"], errors="coerce") > 0)].copy()
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    b["team"] = b["team"].map(norm_team)
    b["opp"] = b["opp"].map(norm_team)
    b["date"] = b["date"].astype(str).str[:10]
    b["season_s"] = "2026-27"
    b["source"] = "box26"
    for c in ["fga", "fta", "pf", "pos", "height", "weight", "dob", "age"]:
        if c not in b.columns:
            b[c] = np.nan
    pf_bio = pf.sort_values("date").groupby("pid", as_index=False).agg(
        dob_pf=("dob", "last"), height_pf=("height", "last"), weight_pf=("weight", "last"),
        pos_pf=("pos", "last"))
    b = b.merge(bio, on="pid", how="left").merge(pf_bio, on="pid", how="left")
    b["dob"] = b["dob_bio"].where(b["dob_bio"].astype(str).str.len() >= 8, b["dob_pf"]).astype(str).str[:10]
    b["height"] = b["height_bio"].where(b["height_bio"].notna(), b["height_pf"])
    b["weight"] = b["weight_bio"].where(b["weight_bio"].notna(), b["weight_pf"])
    b["pos"] = b["pos_bio"].where(b["pos_bio"].notna() & (b["pos_bio"].astype(str) != ""), b["pos_pf"])
    b = b.drop(columns=["dob_bio", "height_bio", "weight_bio", "pos_bio", "dob_pf", "height_pf",
                        "weight_pf", "pos_pf"], errors="ignore")
    common = ["gid", "pid", "team", "opp", "date", "season_s", "min", "pts", "reb", "ast", "tpm",
              "tpa", "fga", "fta", "pf", "starter", "pos", "height", "weight", "dob", "source"]
    for d_ in (pf, b):
        for c in common:
            if c not in d_.columns:
                d_[c] = np.nan
    pl = pd.concat([pf[common], b[common]], ignore_index=True).drop_duplicates(["gid", "pid"], keep="first")
    pl["date"] = pl["date"].astype(str).str[:10]
    for c in ["min", "pts", "reb", "ast", "tpm", "tpa", "fga", "fta", "pf", "starter", "height", "weight"]:
        pl[c] = pd.to_numeric(pl[c], errors="coerce")
    dob_dt = pd.to_datetime(pl["dob"], errors="coerce")
    gd_dt = pd.to_datetime(pl["date"], errors="coerce")
    pl["age"] = ((gd_dt - dob_dt).dt.days / 365.25).astype(float).fillna(pd.to_numeric(pl.get("age"), errors="coerce"))
    th = team_hist[["gid", "team", "margin", "b2b", "three_in_four"]].drop_duplicates(["gid", "team"])
    t3 = team_f3[["gid", "team", "margin", "b2b", "three_in_four"]].drop_duplicates(["gid", "team"])
    tm = pd.concat([th, t3], ignore_index=True).drop_duplicates(["gid", "team"])
    pl = pl.merge(tm.rename(columns={"margin": "cur_margin", "b2b": "cur_b2b",
                                     "three_in_four": "cur_3in4"}), on=["gid", "team"], how="left")
    pl = pl.sort_values(["pid", "date", "gid"]).reset_index(drop=True)
    g = pl.groupby("pid", sort=False)

    def rmean(col, w, mp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).mean())

    def rsum(col, w, mp=1):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=mp).sum())

    def rsd(col, w=20):
        return g[col].transform(lambda s: s.shift(1).rolling(w, min_periods=3).std())

    pl["prior_min20"] = rmean("min", 20, 1)
    pl["prior_min5"] = rmean("min", 5, 1)
    pl["min_ewm10"] = g["min"].transform(lambda s: s.shift(1).ewm(halflife=5, min_periods=1).mean())
    pl["prev_min"] = g["min"].transform(lambda s: s.shift(1))
    pl["prior_min_sd20"] = rsd("min", 20)
    pl["prior_n20"] = g["min"].transform(lambda s: s.shift(1).rolling(20, min_periods=1).count())
    pl["prior_min_trend"] = pl["prior_min5"] - pl["prior_min20"]
    pl["prior_start_rate10"] = rmean("starter", 10, 1)
    for c in ["pts", "reb", "ast", "tpm", "tpa", "fga", "fta"]:
        pl[f"prior_{c}20"] = rmean(c, 20, 1)
    for c in ["pts", "reb", "ast", "tpm"]:
        pl[f"prior_{c}_sd20"] = rsd(c, 20)
    tpm10 = rsum("tpm", 10, 1); tpa10 = rsum("tpa", 10, 1)
    tpm30 = rsum("tpm", 30, 1); tpa30 = rsum("tpa", 30, 1)
    pl["prior_3p_pct10"] = np.where(tpa10 >= 8, tpm10 / tpa10, np.nan)
    pl["prior_3p_pct30"] = np.where(tpa30 >= 15, tpm30 / tpa30, np.nan)
    pl["prior_3p_trend"] = pl["prior_3p_pct10"] - pl["prior_3p_pct30"]
    pl["prior_tpa5"] = rmean("tpa", 5, 1)
    pl["prior_tpa_trend"] = pl["prior_tpa5"] - pl["prior_tpa20"]
    smin10 = rsum("min", 10, 1)
    pl["prior_tpa_per_min10"] = np.where(smin10 > 0, tpa10 / smin10, np.nan)
    pl["_ord"] = pd.to_datetime(pl["date"], errors="coerce").map(lambda x: x.toordinal() if pd.notna(x) else np.nan)
    pl["player_days_since"] = g["_ord"].transform(lambda s: s.diff())
    # date-aware 7-day minutes load and games played in prior 7 days
    min_last7 = np.full(len(pl), np.nan)
    games_last7 = np.full(len(pl), np.nan)
    for pid, idx in pl.groupby("pid", sort=False).groups.items():
        loc = pl.index.get_indexer(idx)
        d = pl.loc[idx, "date"].astype(str).tolist()
        ordv = np.array([datetime.strptime(x[:10], "%Y-%m-%d").date().toordinal() for x in d])
        mins = pd.to_numeric(pl.loc[idx, "min"], errors="coerce").to_numpy(float)
        for k in range(len(idx)):
            lo = np.searchsorted(ordv, ordv[k] - 7, side="left")
            vals = mins[lo:k]
            vals = vals[np.isfinite(vals)]
            min_last7[loc[k]] = vals.sum() if len(vals) else 0.0
            games_last7[loc[k]] = float(k - lo)
    pl["min_last7"] = min_last7
    pl["games_last7_p"] = games_last7
    # causal FT rate
    gp = pl.groupby("pid", sort=False)
    cf_fta = gp["fta"].transform(lambda s: s.shift(1).fillna(0).cumsum())
    cf_fga = gp["fga"].transform(lambda s: s.shift(1).fillna(0).cumsum())
    cf_min = gp["min"].transform(lambda s: s.shift(1).fillna(0).cumsum())
    pl["p_fta_rate"] = (cf_fta / cf_fga.clip(lower=1)).where(cf_min >= 200)
    pl["star"] = (pd.to_numeric(pl["min_ewm10"], errors="coerce") >= 32).astype(float)
    pl["star"] = pl["star"].where(pl["min_ewm10"].notna())
    pl["_blow_min"] = pl["min"].where(pl["cur_margin"].abs() >= 15)
    pl["_close_min"] = pl["min"].where(pl["cur_margin"].abs() < 10)
    pl["p_blowout_min_gap"] = rmean("_blow_min", 30, 2) - rmean("_close_min", 30, 2)
    pl = pl.drop(columns=[c for c in pl.columns if c.startswith("_")], errors="ignore")
    log(f"player log rows={len(pl):,}, pids={pl['pid'].nunique()}, 2026 rows={int((pl['season_s']=='2026-27').sum()):,}")
    return pl


# ---------------------------------------------------------------------------
# Referee crew as-of table (2023-24 .. 2026-27)
# ---------------------------------------------------------------------------
def build_ref_table(box_t_26):
    hist = pd.read_csv(REF_HIST, dtype={"gid": str})
    hist["gid"] = hist["gid"].astype(str)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist["season_s"] = pd.to_numeric(hist["season"], errors="coerce").map(SEASON_MAP)
    hist = hist[["gid", "date", "season_s", "team_h", "team_a", "pts_tot", "pf_tot", "fta_tot",
                 "poss", "mins", "officials"]].copy()
    hist["team_h"] = hist["team_h"].map(norm_team)
    hist["team_a"] = hist["team_a"].map(norm_team)
    rows = []
    for f in sorted(glob.glob(SUMMARY_GLOB)):
        try:
            o = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        gid = os.path.basename(f)[:-5]
        try:
            c = o["header"]["competitions"][0]
            date_et = utc_to_et_date(c.get("date") or o.get("header", {}).get("date"))
            cs = c.get("competitors", [])
            home = [norm_team(x["team"]["abbreviation"]) for x in cs if x.get("homeAway") == "home"]
            away = [norm_team(x["team"]["abbreviation"]) for x in cs if x.get("homeAway") == "away"]
            off = [x.get("displayName") or x.get("fullName") for x in o.get("gameInfo", {}).get("officials", [])]
            if not date_et or not home or not away or not off:
                continue
            rows.append({"gid": gid, "date": date_et, "season_s": "2026-27",
                         "team_h": home[0], "team_a": away[0], "officials": "|".join(off)})
        except Exception:
            continue
    summ = pd.DataFrame(rows)
    if len(summ):
        bt = box_t_26.copy()
        bt["team"] = bt["team"].map(norm_team)
        bt["poss"] = bt["fga"] + 0.44 * bt["fta"] - bt["oreb"] + bt["tov"]
        bt["ot"] = bt["min"] >= 245
        bt["mins_g"] = np.where(bt["ot"], bt["min"] / 5.0, 48.0)
        agg = bt.groupby("gid").agg(pts_tot=("pts", "sum"), pf_tot=("pf", "sum"),
                                    fta_tot=("fta", "sum"), oreb_tot=("oreb", "sum"),
                                    tov_tot=("tov", "sum"), fga_tot=("fga", "sum"),
                                    min_g=("min", "max")).reset_index()
        # poss from game sums (same formula as build_nba_ref_games: mean of team poss)
        team_poss = bt.groupby(["gid", "team"])["poss"].mean().reset_index()
        poss_g = team_poss.groupby("gid")["poss"].mean().reset_index()
        agg = agg.merge(poss_g, on="gid", how="left")
        agg["mins"] = np.where(agg["min_g"] >= 245, agg["min_g"] / 5.0, 48.0)
        agg["whistle"] = agg["pf_tot"] / agg["poss"].clip(lower=1) * 100.0
        agg["fta_rate"] = agg["fta_tot"] / agg["poss"].clip(lower=1) * 100.0
        agg["pace48"] = agg["poss"] / agg["mins"].clip(lower=1) * 48.0
        summ = summ.merge(agg[["gid", "pts_tot", "pf_tot", "fta_tot", "poss", "mins",
                               "whistle", "fta_rate", "pace48"]], on="gid", how="left")
        summ = summ[["gid", "date", "season_s", "team_h", "team_a", "pts_tot", "pf_tot",
                     "fta_tot", "poss", "mins", "officials", "whistle", "fta_rate", "pace48"]]
    ref = pd.concat([hist[["gid", "date", "season_s", "team_h", "team_a", "pts_tot", "pf_tot",
                           "fta_tot", "poss", "mins", "officials"]],
                     summ], ignore_index=True)
    # compute base game metrics where missing
    ref["poss"] = pd.to_numeric(ref["poss"], errors="coerce")
    ref["mins"] = pd.to_numeric(ref["mins"], errors="coerce").fillna(48.0)
    ref["whistle"] = ref["pf_tot"] / ref["poss"].clip(lower=1) * 100.0
    ref["fta_rate"] = ref["fta_tot"] / ref["poss"].clip(lower=1) * 100.0
    ref["pace48"] = ref["poss"] / ref["mins"].clip(lower=1) * 48.0
    ref = ref.sort_values(["date", "gid"]).reset_index(drop=True)
    metrics = ["whistle", "fta_rate", "pace48", "pts_tot"]
    K, BASE_N = 30.0, 300
    S = {m: {} for m in metrics}
    N = {}
    hist_vals = {m: [] for m in metrics}
    out_idx = {m: np.full(len(ref), np.nan) for m in metrics}
    n_prior = np.full(len(ref), np.nan)
    dates = ref["date"].astype(str).to_numpy()
    i = 0
    while i < len(ref):
        j = i
        while j < len(ref) and dates[j] == dates[i]:
            j += 1
        block = ref.iloc[i:j]
        for ridx, r in block.iterrows():
            offs = str(r["officials"] or "").split("|")
            if len(hist_vals["whistle"]) >= 100:
                bases = {m: float(np.mean(hist_vals[m][-BASE_N:])) for m in metrics}
                for m in metrics:
                    vals = []
                    for o in offs:
                        if o and o in N and N[o] >= 1:
                            vals.append(S[m].get(o, 0.0) / (N[o] + K))
                    if len(vals) >= 2:
                        out_idx[m][ridx] = float(np.mean(vals))
                pv = [N[o] for o in offs if o in N]
                n_prior[ridx] = float(np.mean(pv)) if pv else 0.0
        # commit this date after scoring
        for ridx, r in block.iterrows():
            offs = [o for o in str(r["officials"] or "").split("|") if o]
            if len(hist_vals["whistle"]) >= 100:
                bases = {m: float(np.mean(hist_vals[m][-BASE_N:])) for m in metrics}
                for m in metrics:
                    v = pd.to_numeric(r[m], errors="coerce")
                    if np.isfinite(v):
                        for o in offs:
                            S[m][o] = S[m].get(o, 0.0) + (float(v) - bases[m])
            for o in offs:
                N[o] = N.get(o, 0) + 1
        for m in metrics:
            hist_vals[m].extend(pd.to_numeric(block[m], errors="coerce").tolist())
        i = j
    for m in metrics:
        ref["crew_" + m] = out_idx[m]
    ref["crew_n_prior"] = n_prior
    # standardize with 2023-24 (season 2023) std only
    s23 = ref[ref["season_s"] == "2023-24"]
    for m in metrics:
        sd = float(np.nanstd(s23["crew_" + m])) if len(s23) else float("nan")
        if not np.isfinite(sd) or sd <= 0:
            sd = float(np.nanstd(ref["crew_" + m])) or 1.0
        ref["crew_" + m + "_z"] = ref["crew_" + m] / sd
    ref["crew_sd_used"] = ref.get("crew_whistle_z", np.nan)
    log(f"ref table games={len(ref):,}, 2026-27={int((ref['season_s']=='2026-27').sum())}, "
        f"crew cov={ref['crew_whistle'].notna().mean():.3f}")
    return ref


# ---------------------------------------------------------------------------
# Context feature builder (same definitions for historical and F3)
# ---------------------------------------------------------------------------
def add_context_features(d, is_f3=False):
    d = d.copy()
    num = lambda c: pd.to_numeric(d[c], errors="coerce") if c in d.columns else pd.Series(np.nan, index=d.index)
    # fixed thresholds from 2023-24 train (computed from historical props, no test leak)
    d["road"] = 1.0 - num("home").fillna(1.0)
    if "trip_game_no" not in d.columns:
        d["trip_game_no"] = np.nan
    d["road_density"] = num("three_in_four").fillna(0) + num("four_in_six").fillna(0) + num("five_in_eight").fillna(0) + num("b2b").fillna(0)
    d["road_3in4"] = (num("trip_game_no").fillna(0) > 0).astype(float) * num("three_in_four").fillna(0)
    d["road_4in6"] = (num("trip_game_no").fillna(0) > 0).astype(float) * num("four_in_six").fillna(0)
    d["travel_x_b2b"] = num("travel_miles").fillna(0) / 1000.0 * num("b2b").fillna(0)
    d["alt_x_b2b"] = num("altitude_visitor").fillna(0) * num("b2b").fillna(0)
    d["alt_x_three4"] = num("altitude_visitor").fillna(0) * num("three_in_four").fillna(0)
    d["fat_x_alt"] = num("altitude_visitor").fillna(0) * d["road_density"]
    d["age30"] = np.where(num("age").notna(), (num("age") >= 30).astype(float), np.nan)
    d["age30"] = pd.to_numeric(d["age30"], errors="coerce").fillna(0)
    d["min_load"] = num("min_last7").fillna(0) / 60.0
    team_pace = num("team_pace").fillna(num("t_pace"))
    opp_pace = num("opp_pace").fillna(num("ot_pace"))
    d["team_pace"] = team_pace
    d["opp_pace"] = opp_pace
    d["pace_avg"] = (team_pace + opp_pace) / 2.0
    d["pace_high"] = (d["pace_avg"] > PACE_MEDIAN).astype(float)
    d["age_load_pace"] = d["age30"] * d["min_load"] * d["pace_avg"].fillna(PACE_MEDIAN) / 100.0
    d["fade2h"] = d["age30"] * (num("min_last7").fillna(0) >= 90).astype(float) * d["pace_high"]
    d["weight_z"] = (num("weight") - 215.0) / 25.0
    d["weight_road"] = d["weight_z"] * (d["road_3in4"] + d["road_4in6"])
    d["star_fatigue"] = num("star").fillna(0) * (num("three_in_four").fillna(0) + num("four_in_six").fillna(0) + num("b2b").fillna(0))
    d["home_after_trip_x_age"] = num("home_after_trip_len").fillna(0) * d["age30"]
    d["road_density_x_pace"] = d["road_density"] * d["pace_high"]
    d["alt_2night_pace"] = num("altitude_second_night").fillna(0) * d["pace_high"]
    d["crew_x_pfta"] = num("crew_whistle_z").fillna(0) * num("p_fta_rate").fillna(0)
    d["crew_fta_x_pfta"] = num("crew_fta_rate_z").fillna(0) * num("p_fta_rate").fillna(0)
    d["crew_x_pace"] = num("crew_pace48_z").fillna(0) * d["pace_avg"].fillna(PACE_MEDIAN) / 100.0
    d["alt_x_crew"] = num("altitude_visitor").fillna(0) * num("crew_whistle_z").fillna(0)
    d["fat_x_crew"] = d["road_density"] * num("crew_whistle_z").fillna(0)
    d["crew_whistle_x_pace"] = num("crew_whistle_z").fillna(0) * d["pace_high"]
    # player prior line z / minutes context
    if "line_z" not in d.columns:
        ms = num("mean_stat")
        sd = num("sd_stat")
        d["line_z"] = (num("line") - ms) / sd.replace(0, np.nan).clip(lower=0.1)
    d["line_z"] = pd.to_numeric(d["line_z"], errors="coerce")
    return d


# Feature blocks (only strictly causal pregame fields)
FATIGUE_ROAD = [
    "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight", "games_last7",
    "travel_miles", "tz_abs", "trip_game_no", "home_after_trip_len", "day_after_ot",
    "prev_ot", "early_tip", "rest_adv", "opp_rest_days", "opp_b2b", "opp_three_in_four",
    "opp_travel_miles", "opp_trip_game_no", "road_density", "road_3in4", "road_4in6",
    "travel_x_b2b",
]
ALTITUDE = ["altitude_game", "altitude_visitor", "altitude_second_night", "alt_x_b2b", "alt_x_three4"]
REF_WHISTLE = [
    "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z", "p_fta_rate",
    "crew_x_pfta", "crew_fta_x_pfta", "crew_x_pace", "crew_whistle_x_pace",
]
AGE_FADE = [
    "age30", "age", "weight", "height", "min_ewm10", "min_last7", "prev_min",
    "player_days_since", "star", "min_load", "age_load_pace", "fade2h", "weight_road",
    "star_fatigue",
]
INTERACTIONS = [
    "fat_x_alt", "alt_x_crew", "fat_x_crew", "crew_x_pfta", "crew_fta_x_pfta", "crew_x_pace",
    "age_load_pace", "fade2h", "weight_road", "star_fatigue", "home_after_trip_x_age",
    "road_density_x_pace", "alt_2night_pace", "crew_whistle_x_pace",
]
PACE = ["team_pace", "opp_pace", "pace_avg", "pace_high"]
PRIOR = ["line_z", "mean_stat", "sd_stat", "min_mean", "n_prior", "team_pace", "opp_pace"]
ALL_CONTEXT = list(dict.fromkeys(FATIGUE_ROAD + ALTITUDE + REF_WHISTLE + AGE_FADE +
                                 INTERACTIONS + PACE + PRIOR))
ARMS = {
    "FATIGUE_ROAD": FATIGUE_ROAD,
    "ALTITUDE": ALTITUDE,
    "REF_WHISTLE": REF_WHISTLE,
    "AGE_WEIGHT_2H_FADE": AGE_FADE,
    "INTERACTIONS": INTERACTIONS,
    "ALL_CONTEXT": ALL_CONTEXT,
}
# Monotonic directions for over-probability residual (domain-prior signs)
MONO_SIGN = {
    "rest_days": 1, "b2b": -1, "three_in_four": -1, "four_in_six": -1, "five_in_eight": -1,
    "games_last7": -1, "travel_miles": -1, "tz_abs": -1, "trip_game_no": -1, "day_after_ot": -1,
    "prev_ot": -1, "rest_adv": 1, "opp_b2b": 1, "opp_three_in_four": 1,
    "road_density": -1, "road_3in4": -1, "road_4in6": -1, "travel_x_b2b": -1,
    "altitude_visitor": -1, "altitude_second_night": -1, "alt_x_b2b": -1, "alt_x_three4": -1,
    "fat_x_alt": -1, "age30": -1, "age": -1, "min_last7": -1, "min_load": -1,
    "age_load_pace": -1, "fade2h": -1, "star_fatigue": -1, "home_after_trip_x_age": -1,
    "road_density_x_pace": -1, "alt_2night_pace": -1, "crew_whistle_z": 1,
    "crew_fta_rate_z": 1, "crew_pts_tot_z": 1, "crew_pace48_z": 1, "pace_avg": 1,
    "pace_high": 1, "team_pace": 1, "opp_pace": 1, "fat_x_crew": 1,
    "crew_whistle_x_pace": 1, "crew_x_pace": 1,
}

PACE_MEDIAN = 100.0


# ---------------------------------------------------------------------------
# Historical panel
# ---------------------------------------------------------------------------
def build_hist_panel(ref_table):
    global PACE_MEDIAN
    base = pd.read_parquet(BASE_PATH).copy()
    legs = pd.read_parquet(LEGS_PATH, columns=[
        "sport", "season", "date", "gid", "entity", "market", "side", "line", "ask",
        "fair", "hit", "price_source"]).copy()
    legs = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")].copy()
    mapm = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists",
            "tpm": "player_threes"}
    legs["market_full"] = legs["market"].map(mapm)
    legs["gid"] = legs["gid"].astype(str)
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["enorm"] = legs["entity"].map(norm_name)
    legs["side_u"] = legs["side"].astype(str).str.upper()
    ly = legs[legs["side_u"] == "YES"].copy()
    ln = legs[legs["side_u"] == "NO"].copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["date_et"] = base["date_et"].astype(str).str[:10]
    base["pnorm"] = base["player"].map(norm_name)
    base = base.merge(ly[["gid", "market_full", "line", "enorm", "ask", "fair", "hit",
                          "date", "season"]],
                      left_on=["gid", "market", "line", "pnorm"],
                      right_on=["gid", "market_full", "line", "enorm"], how="inner",
                      suffixes=("", "_leg"))
    base = base.merge(ln[["gid", "market_full", "line", "enorm", "ask", "fair", "hit"]].rename(
        columns={"ask": "ask_no", "fair": "fair_no", "hit": "hit_no"}),
        left_on=["gid", "market", "line", "pnorm"],
        right_on=["gid", "market_full", "line", "enorm"], how="left")
    base = base.drop(columns=[c for c in ["market_full", "enorm", "date_leg", "season_leg"] if c in base.columns])
    base = base.rename(columns={"ask": "ask_yes", "fair": "fair_yes", "hit": "hit_yes"})
    base["stat"] = base["stat"].astype(str)
    base["date"] = base["date_et"].astype(str).str[:10]
    n_bad = int(base["date"].str.slice(5, 10).isin(BAD_MMDD).sum())
    base = base[~base["date"].str.slice(5, 10).isin(BAD_MMDD)].copy()
    # real-vig audit: consensus_main must have real spread; banned translated rows never loaded
    base["real_vig_gap"] = (base["ask_yes"] - base["fair_yes"]).abs()
    log(f"hist props rows={len(base):,}, bad_dates_excl={n_bad}, seasons={base['season'].value_counts().sort_index().to_dict()}, "
        f"fair==ask={(base['fair_yes']==base['ask_yes']).mean():.4f}, ask-fair={((base['ask_yes']-base['fair_yes']).mean()):.4f}")
    # player_features join (strictly prior + schedule facts)
    pfcols = ["gid", "pid", "age", "weight", "height", "min_ewm10", "min_last7", "prev_min",
              "player_days_since", "star", "p_fta_rate", "crew_index", "crew_z",
              "altitude_game", "altitude_second_night", "day_after_ot", "prev_ot",
              "trip_game_no", "home_after_trip_len", "early_tip", "tip_body_hour",
              "opp_rest_days", "opp_b2b", "opp_three_in_four", "opp_travel_miles",
              "opp_trip_game_no", "rest_adv", "three_in_four", "four_in_six", "five_in_eight",
              "b2b", "rest_days", "games_last7", "travel_miles", "tz_abs",
              "altitude_visitor", "opp_altitude_second_night", "missed_before", "first_back",
              "t_pace", "ot_pace", "t_net_rtg", "ot_net_rtg", "t_blowout_game", "t_garbage_game",
              "posg", "arch", "home"]
    pf = pd.read_pickle(PF_PATH)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf = pf[[c for c in pfcols if c in pf.columns]].drop_duplicates(["gid", "pid"])
    pf = pf.rename(columns={c: "pf_" + c for c in pf.columns if c not in ("gid", "pid")})
    base = base.merge(pf, on=["gid", "pid"], how="left")
    # prefer player_features versions where present
    for dst, src in [("age", "pf_age"), ("weight", "pf_weight"), ("height", "pf_height"),
                     ("min_ewm10", "pf_min_ewm10"), ("min_last7", "pf_min_last7"),
                     ("prev_min", "pf_prev_min"), ("player_days_since", "pf_player_days_since"),
                     ("star", "pf_star"), ("p_fta_rate", "pf_p_fta_rate"),
                     ("altitude_game", "pf_altitude_game"), ("altitude_second_night", "pf_altitude_second_night"),
                     ("day_after_ot", "pf_day_after_ot"), ("prev_ot", "pf_prev_ot"),
                     ("trip_game_no", "pf_trip_game_no"), ("home_after_trip_len", "pf_home_after_trip_len"),
                     ("early_tip", "pf_early_tip"), ("opp_rest_days", "pf_opp_rest_days"),
                     ("opp_b2b", "pf_opp_b2b"), ("opp_three_in_four", "pf_opp_three_in_four"),
                     ("opp_travel_miles", "pf_opp_travel_miles"), ("opp_trip_game_no", "pf_opp_trip_game_no"),
                     ("rest_adv", "pf_rest_adv"), ("three_in_four", "pf_three_in_four"),
                     ("four_in_six", "pf_four_in_six"), ("five_in_eight", "pf_five_in_eight"),
                     ("b2b", "pf_b2b"), ("rest_days", "pf_rest_days"), ("games_last7", "pf_games_last7"),
                     ("travel_miles", "pf_travel_miles"), ("tz_abs", "pf_tz_abs"),
                     ("altitude_visitor", "pf_altitude_visitor"), ("home", "pf_home"),
                     ("missed_before", "pf_missed_before"), ("first_back", "pf_first_back")]:
        if src in base.columns:
            v = pd.to_numeric(base[src], errors="coerce")
            if dst in base.columns:
                v = v.combine_first(pd.to_numeric(base[dst], errors="coerce"))
            base[dst] = v
    # pace from base t_pace/ot_pace
    base["team_pace"] = pd.to_numeric(base["t_pace"], errors="coerce")
    base["opp_pace"] = pd.to_numeric(base["ot_pace"], errors="coerce")
    # crew metrics from ref table
    refm = ref_table[["gid", "crew_whistle", "crew_fta_rate", "crew_pace48", "crew_pts_tot",
                       "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z"]].drop_duplicates("gid")
    base = base.merge(refm, on="gid", how="left")
    # fallback whistle from player_features crew_z
    if "pf_crew_z" in base.columns:
        base["crew_whistle_z"] = base["crew_whistle_z"].fillna(pd.to_numeric(base["pf_crew_z"], errors="coerce"))
    base["p_fta_rate"] = pd.to_numeric(base["p_fta_rate"], errors="coerce")
    base["crew_x_fta"] = pd.to_numeric(base["crew_whistle_z"], errors="coerce") * base["p_fta_rate"]
    # line z (prior mean/sd vs line)
    base["line_z"] = (pd.to_numeric(base["line"], errors="coerce") - pd.to_numeric(base["mean_stat"], errors="coerce")) / \
                     pd.to_numeric(base["sd_stat"], errors="coerce").replace(0, np.nan).clip(lower=0.1)
    base["min_mean"] = pd.to_numeric(base["min_mean"], errors="coerce")
    base["n_prior"] = pd.to_numeric(base["n_prior"], errors="coerce")
    # median pace threshold from 2023-24 train only (causal for F1/F2/F3)
    _pa = (pd.to_numeric(base["team_pace"], errors="coerce") +
           pd.to_numeric(base["opp_pace"], errors="coerce")) / 2.0
    _mask23 = base["season"].astype(str) == "2023-24"
    PACE_MEDIAN = float(np.nanmedian(_pa[_mask23 & _pa.notna()])) if (_mask23 & _pa.notna()).any() else 100.0
    if not np.isfinite(PACE_MEDIAN):
        PACE_MEDIAN = 100.0
    base = add_context_features(base, is_f3=False)
    base["p_market"] = pd.to_numeric(base["fair_yes"], errors="coerce")
    base["p_market"] = base["p_market"].clip(0.001, 0.999)
    base["y"] = pd.to_numeric(base["hit_yes"], errors="coerce")
    base["ask"] = pd.to_numeric(base["ask_yes"], errors="coerce")
    base["ask_no"] = pd.to_numeric(base["ask_no"], errors="coerce")
    base["scope_star"] = (pd.to_numeric(base["star"], errors="coerce").fillna(0) >= 1).astype(int)
    base = base.dropna(subset=["p_market", "y", "ask"]).reset_index(drop=True)
    log(f"hist panel final={len(base):,}, pts={int((base['stat']=='pts').sum()):,}, "
        f"star_pts={int(((base['stat']=='pts') & (base['scope_star']==1)).sum()):,}")
    return base, n_bad


# ---------------------------------------------------------------------------
# F3 panels
# ---------------------------------------------------------------------------
def build_f3_props(panel, res_map, box_p_26, plog, team_f3, ref_table, bio):
    props = panel[panel["series"].isin(SERIES_NBA.keys())].copy()
    props["res"] = props["ticker"].map(res_map)
    n_unsettled = int(props["res"].isna().sum())
    props = props[props["res"].notna()].copy()
    props["y_yes"] = (props["res"] == "yes").astype(int)
    props["stat"] = props["series"].map(SERIES_NBA)
    props["y"] = np.where(props["side_l"] == "yes", props["y_yes"], 1 - props["y_yes"]).astype(int)
    props["side_yes"] = (props["side_l"] == "yes").astype(int)
    props["p_market"] = pd.to_numeric(props["mid"], errors="coerce")
    props["ask"] = pd.to_numeric(props["ask"], errors="coerce")
    # match box row by game_id + name_norm (fallback date + name)
    bp = box_p_26.copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["name_norm"] = bp["name_norm"].map(norm_name)
    bp["date"] = bp["date"].astype(str).str[:10]
    bx1 = bp[["gid", "name_norm", "pid", "team", "opp", "dnp"]].drop_duplicates(["gid", "name_norm"]).rename(
        columns={"gid": "b_gid", "name_norm": "b_nn", "pid": "b_pid", "team": "b_team",
                 "opp": "b_opp", "dnp": "b_dnp"})
    bx2 = bp[["date", "name_norm", "pid", "team", "opp", "dnp", "gid"]].drop_duplicates(["date", "name_norm"]).rename(
        columns={"date": "b_date", "name_norm": "b_nn", "pid": "b_pid", "team": "b_team",
                 "opp": "b_opp", "dnp": "b_dnp", "gid": "b_gid"})
    props = props.merge(bx1, left_on=["game_id", "pname"], right_on=["b_gid", "b_nn"], how="left")
    mind = props["b_pid"].isna()
    if mind.any():
        fill = props.loc[mind, ["date", "pname"]].reset_index(drop=True)
        f2 = bx2.rename(columns={"b_date": "date", "b_nn": "pname"})
        fill = fill.merge(f2, on=["date", "pname"], how="left")
        ii = props.index[mind]
        for c in ["b_pid", "b_team", "b_opp", "b_dnp", "b_gid"]:
            props.loc[ii, c] = fill[c].to_numpy()
    props["box_covered"] = props["b_pid"].notna().astype(int)
    n_dnp = int((pd.to_numeric(props["b_dnp"], errors="coerce") == 1).sum())
    props = props[pd.to_numeric(props["b_dnp"], errors="coerce").fillna(0) != 1].copy()
    props["pid"] = props["b_pid"].astype(str)
    props["gid"] = props["b_gid"].astype(str)
    props["team"] = props["b_team"].map(norm_team)
    props["opp"] = props["b_opp"].map(norm_team)
    # player prior features from plog at same game/pid
    pl_cols = ["gid", "pid", "min_ewm10", "min_last7", "prev_min", "player_days_since",
               "star", "p_fta_rate", "age", "height", "weight", "pos",
               "prior_min20", "prior_n20", "prior_min_trend", "prior_min_sd20",
               "prior_start_rate10", "prior_pts20", "prior_reb20", "prior_ast20", "prior_tpm20",
               "prior_pts_sd20", "prior_reb_sd20", "prior_ast_sd20", "prior_tpm_sd20",
               "prior_3p_trend", "prior_tpa_trend", "prior_tpa_per_min10", "p_blowout_min_gap"]
    pl = plog[pl_cols].copy()
    pl = pl.rename(columns={"gid": "gid"})
    props = props.merge(pl, on=["gid", "pid"], how="left")
    # team schedule/prior features
    tf = team_f3.copy()
    tcols = ["gid", "team", "home", "rest_days", "b2b", "three_in_four", "four_in_six",
             "five_in_eight", "games_last7", "travel_miles", "tz_shift", "tz_abs",
             "altitude_game", "altitude_visitor", "altitude_second_night", "trip_game_no",
             "home_after_trip_len", "team_pace", "team_net_rtg_prior", "team_starter_min_prior",
             "rest_adv", "opp_rest_days", "opp_b2b", "opp_three_in_four", "opp_travel_miles",
             "opp_trip_game_no", "opp_altitude_second_night", "opp_team_pace", "opp_pace"]
    tcols = [c for c in tcols if c in tf.columns]
    tf = tf[tcols].drop_duplicates(["gid", "team"])
    props = props.merge(tf, on=["gid", "team"], how="left")
    # crew indices by game_id
    refm = ref_table[["gid", "crew_whistle", "crew_fta_rate", "crew_pace48", "crew_pts_tot",
                       "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z"]].drop_duplicates("gid")
    props = props.merge(refm.rename(columns={"gid": "game_id"}), on="game_id", how="left")
    # stat-specific prior mean/sd/min metrics
    stat = props["stat"].astype(str)
    mean_map = {"pts": "prior_pts20", "reb": "prior_reb20", "ast": "prior_ast20", "tpm": "prior_tpm20"}
    sd_map = {"pts": "prior_pts_sd20", "reb": "prior_reb_sd20", "ast": "prior_ast_sd20", "tpm": "prior_tpm_sd20"}
    props["mean_stat"] = np.nan
    props["sd_stat"] = np.nan
    for st in STATS_NBA:
        msk = stat == st
        props.loc[msk, "mean_stat"] = pd.to_numeric(props.loc[msk, mean_map[st]], errors="coerce")
        props.loc[msk, "sd_stat"] = pd.to_numeric(props.loc[msk, sd_map[st]], errors="coerce")
    props["min_mean"] = pd.to_numeric(props["prior_min20"], errors="coerce")
    props["n_prior"] = pd.to_numeric(props["prior_n20"], errors="coerce")
    props["line"] = pd.to_numeric(props["line"], errors="coerce")
    props["line_z"] = (props["line"] - props["mean_stat"]) / props["sd_stat"].replace(0, np.nan).clip(lower=0.1)
    # fallback bio for age/weight/height via pid
    props = add_context_features(props, is_f3=True)
    props["scope_star"] = (pd.to_numeric(props["star"], errors="coerce").fillna(0) >= 1).astype(int)
    meta = {
        "n_rows_raw_panel": int(len(panel)),
        "n_prop_rows": int(len(props)),
        "n_prop_tickers": int(props["ticker"].nunique()),
        "n_prop_dates": int(props["date"].nunique()),
        "n_prop_games": int(props["gid"].nunique()),
        "date_min": str(props["date"].min()) if len(props) else None,
        "date_max": str(props["date"].max()) if len(props) else None,
        "unsettled_rows_dropped": n_unsettled,
        "dnp_rows_dropped": n_dnp,
        "box_covered": float(props["box_covered"].mean()) if len(props) else None,
        "star_pts_rows": int(((props["stat"] == "pts") & (props["scope_star"] == 1)).sum()),
        "star_pts_tickers": int(props.loc[(props["stat"] == "pts") & (props["scope_star"] == 1), "ticker"].nunique()),
        "n_dates_gate": int(panel["date"].nunique()),
        "n_rows_gate": int(len(panel)),
    }
    log(f"F3 props rows={len(props):,}, tickers={meta['n_prop_tickers']:,}, dates={meta['n_prop_dates']}, "
        f"games={meta['n_prop_games']}, box_cov={meta['box_covered']:.3f}, star_pts={meta['star_pts_rows']:,}")
    return props, meta


def build_f3_games(panel, box_t_26, team_f3, ref_table):
    g = panel[panel["series"].isin(["KXNBATOTAL", "KXNBASPREAD"])].copy()
    bt = box_t_26.copy()
    bt["team"] = bt["team"].map(norm_team)
    bt["gid"] = bt["gid"].astype(str)
    scores = bt.groupby("gid").agg(home_pts=("pts", lambda s: np.nan), total_pts=("pts", "sum")).reset_index()
    # home/away scores from box_t home flag
    h = bt[bt["home"] == 1][["gid", "team", "pts"]].rename(columns={"team": "home_team", "pts": "home_score"})
    a = bt[bt["home"] == 0][["gid", "team", "pts"]].rename(columns={"team": "away_team", "pts": "away_score"})
    sc = h.merge(a, on="gid", how="inner")
    sc["total_pts"] = sc["home_score"] + sc["away_score"]
    sc["home_margin"] = sc["home_score"] - sc["away_score"]
    g["game_id"] = g["game_id"].astype(str)
    g = g.merge(sc, left_on="game_id", right_on="gid", how="left")
    # spread team from ticker suffix
    suf = g["ticker"].str.rsplit("-", n=1).str[-1]
    g["spread_team"] = np.where(g["series"] == "KXNBASPREAD",
                                suf.str.extract(r"^([A-Z]+)")[0].map(norm_team), None)
    g["team_margin"] = np.where(g["spread_team"] == g["home_team"], g["home_margin"],
                                np.where(g["spread_team"] == g["away_team"], -g["home_margin"], np.nan))
    g["y_yes"] = np.where(g["series"] == "KXNBATOTAL",
                          (g["total_pts"] > g["line"]).astype(float),
                          (g["team_margin"] > g["line"]).astype(float))
    g = g[g["y_yes"].notna()].copy()
    g["y_yes"] = g["y_yes"].astype(int)
    g["side_yes"] = (g["side_l"] == "yes").astype(int)
    g["y"] = np.where(g["side_yes"] == 1, g["y_yes"], 1 - g["y_yes"]).astype(int)
    g["p_market"] = pd.to_numeric(g["mid"], errors="coerce")
    g["ask"] = pd.to_numeric(g["ask"], errors="coerce")
    # attach game features: home/away team rows from team_f3
    tf = team_f3.copy()
    tf["gid"] = tf["gid"].astype(str)
    tcols = ["rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
             "travel_miles", "tz_abs", "trip_game_no", "altitude_game", "altitude_visitor",
             "altitude_second_night", "home_after_trip_len", "team_pace", "team_net_rtg_prior",
             "team_age_prior", "team_weight_prior", "team_height_prior", "team_starter_min_prior",
             "rest_adv", "opp_rest_days", "opp_b2b", "opp_three_in_four", "opp_altitude_second_night"]
    tcols = [c for c in tcols if c in tf.columns]
    tfh = tf[tf["home"] == 1][["gid", "team"] + tcols].copy()
    tfh.columns = ["gid", "home_team"] + ["h_" + c for c in tcols]
    tfa = tf[tf["home"] == 0][["gid", "team"] + tcols].copy()
    tfa.columns = ["gid", "away_team"] + ["a_" + c for c in tcols]
    g = g.merge(tfh, on=["gid", "home_team"], how="left").merge(tfa, on=["gid", "away_team"], how="left")
    refm = ref_table[["gid", "crew_whistle", "crew_fta_rate", "crew_pace48", "crew_pts_tot",
                       "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z"]].drop_duplicates("gid")
    g = g.merge(refm.rename(columns={"gid": "game_id"}), on="game_id", how="left")
    g["pace_avg"] = (pd.to_numeric(g["h_team_pace"], errors="coerce") + pd.to_numeric(g["a_team_pace"], errors="coerce")) / 2.0
    g["pace_diff"] = pd.to_numeric(g["h_team_pace"], errors="coerce") - pd.to_numeric(g["a_team_pace"], errors="coerce")
    g["h_fatigue"] = g["h_b2b"].fillna(0) + g["h_three_in_four"].fillna(0) + g["h_four_in_six"].fillna(0)
    g["a_fatigue"] = g["a_b2b"].fillna(0) + g["a_three_in_four"].fillna(0) + g["a_four_in_six"].fillna(0)
    g["fat_diff"] = g["h_fatigue"] - g["a_fatigue"]
    g["alt_visitor"] = g["a_altitude_visitor"].fillna(0)
    g["fat_x_alt"] = g["a_fatigue"] * g["alt_visitor"]
    g["crew_x_pace"] = pd.to_numeric(g["crew_whistle_z"], errors="coerce").fillna(0) * g["pace_avg"].fillna(100.0) / 100.0
    g["crew_x_fatigue"] = pd.to_numeric(g["crew_whistle_z"], errors="coerce").fillna(0) * g["h_fatigue"]
    g["pace_high"] = (g["pace_avg"] > PACE_MEDIAN).astype(float)
    g["age_weight_pace"] = (pd.to_numeric(g["a_team_age_prior"], errors="coerce").fillna(26) * 0 +
                            (pd.to_numeric(g["a_team_age_prior"], errors="coerce").fillna(26) >= 28).astype(float) *
                            g["pace_high"])
    meta = {"n_game_rows": int(len(g)), "n_dates": int(g["date"].nunique()),
            "n_games": int(g["game_id"].nunique()), "total_rows": int((g["series"] == "KXNBATOTAL").sum()),
            "spread_rows": int((g["series"] == "KXNBASPREAD").sum())}
    log(f"F3 game market rows={len(g):,}, games={meta['n_games']}, dates={meta['n_dates']}")
    return g, meta


# ---------------------------------------------------------------------------
# Estimation: residual-over-market logit + monotonic GBDT
# ---------------------------------------------------------------------------
def prep_matrix(train_df, test_df, feats):
    Xtr = train_df.reindex(columns=feats).apply(pd.to_numeric, errors="coerce")
    Xte = test_df.reindex(columns=feats).apply(pd.to_numeric, errors="coerce")
    med = Xtr.median(axis=0, skipna=True)
    med = med.fillna(0.0)
    miss_tr = Xtr.isna().astype(float)
    miss_te = Xte.isna().astype(float)
    Xtr = Xtr.fillna(med)
    Xte = Xte.fillna(med)
    # add missingness indicators only when column has missing in train
    keep_miss = [c for c in feats if miss_tr[c].mean() > 0.01]
    if keep_miss:
        Xtr = pd.concat([Xtr, miss_tr[keep_miss].add_prefix("_miss_")], axis=1)
        Xte = pd.concat([Xte, miss_te[keep_miss].add_prefix("_miss_")], axis=1)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0).replace(0, 1.0).fillna(1.0)
    Xtr_s = ((Xtr - mu) / sd).to_numpy(float)
    Xte_s = ((Xte - mu) / sd).to_numpy(float)
    Xtr_s = np.nan_to_num(Xtr_s, nan=0.0, posinf=0.0, neginf=0.0)
    Xte_s = np.nan_to_num(Xte_s, nan=0.0, posinf=0.0, neginf=0.0)
    return Xtr_s, Xte_s, list(Xtr.columns)


def fit_resid_logit(train_df, test_df, feats, lam=50.0):
    Xtr, Xte, cols = prep_matrix(train_df, test_df, feats)
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    off = logit(train_df["p_market"].to_numpy(float))
    ok = np.isfinite(y) & np.isfinite(off)
    Xtr, y, off = Xtr[ok], y[ok], off[ok]
    n, k = Xtr.shape
    if n < 50 or k == 0:
        p = np.clip(test_df["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
        return p, {"coef": {}}

    def obj(w):
        z = off + w[0] + Xtr @ w[1:]
        p = expit(np.clip(z, -35, 35))
        nll = -np.mean(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12))
        reg = 0.5 * lam * np.sum(w[1:] ** 2) / n
        return nll + reg

    def grad(w):
        z = off + w[0] + Xtr @ w[1:]
        p = expit(np.clip(z, -35, 35))
        r = (p - y) / n
        g = np.empty_like(w)
        g[0] = r.sum()
        g[1:] = Xtr.T @ r + lam * w[1:] / n
        return g

    w0 = np.zeros(k + 1)
    res = minimize(obj, w0, jac=grad, method="L-BFGS-B", options={"maxiter": 120})
    w = res.x
    off_te = logit(test_df["p_market"].to_numpy(float))
    z = off_te + w[0] + Xte @ w[1:]
    p = expit(np.clip(z, -35, 35))
    coefs = {c: float(v) for c, v in zip(cols, w[1:])}
    return p, {"coef_intercept": float(w[0]), "coef": coefs, "train_n": int(n)}


def fit_mono_gbdt(train_df, test_df, feats):
    Xtr, Xte, cols = prep_matrix(train_df, test_df, feats)
    y = pd.to_numeric(train_df["y"], errors="coerce").to_numpy(float)
    pm = np.clip(train_df["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)
    ok = np.isfinite(y) & np.isfinite(pm)
    Xtr, y, pm = Xtr[ok], y[ok], pm[ok]
    if len(y) < 100 or Xtr.shape[1] == 0:
        return np.clip(test_df["p_market"].to_numpy(float), 1e-6, 1 - 1e-6), {"train_n": int(len(y))}
    h = np.clip(pm * (1 - pm), 1e-4, None)
    target = (y - pm) / h
    target = np.clip(target, -5.0, 5.0)
    mono = []
    for c in cols:
        base_c = c[6:] if c.startswith("_miss_") else c
        mono.append(int(MONO_SIGN.get(base_c, 0)))
    gb = HistGradientBoostingRegressor(
        loss="squared_error", learning_rate=0.05, max_iter=80, max_depth=3,
        min_samples_leaf=200, l2_regularization=2.0, monotonic_cst=mono,
        early_stopping=False, random_state=SEED)
    gb.fit(Xtr, target, sample_weight=h)
    pred = gb.predict(Xte)
    pred = np.clip(pred, -1.5, 1.5)
    off_te = logit(test_df["p_market"].to_numpy(float))
    p = expit(np.clip(off_te + 0.5 * pred, -35, 35))
    return p, {"train_n": int(len(y)), "mono_nonzero": int(sum(1 for x in mono if x != 0))}


# ---------------------------------------------------------------------------
# Evaluation helpers
# ---------------------------------------------------------------------------
def add_cell(formal, **kw):
    kw.setdefault("family", "")
    kw.setdefault("fold", "")
    kw.setdefault("scope", "")
    kw.setdefault("arm", "")
    kw.setdefault("estimator", "")
    kw.setdefault("metric", "")
    kw.setdefault("n", None)
    kw.setdefault("value", None)
    kw.setdefault("ci_gid", None)
    kw.setdefault("ci_date", None)
    kw.setdefault("p", None)
    kw.setdefault("extra", {})
    formal.append(kw)
    return kw


def run_hist_fold(hist, fold_name, folds, formal, pred_store):
    train_s = folds[fold_name]["train"]
    test_s = folds[fold_name]["test"]
    tr = hist[(hist["stat"] == "pts") & (hist["season"].isin(train_s))].copy()
    te = hist[(hist["stat"] == "pts") & (hist["season"].isin(test_s))].copy()
    if len(tr) < 100 or len(te) < 100:
        log(f"hist {fold_name} insufficient n tr={len(tr)} te={len(te)}")
        return
    overlap = set(tr["gid"]) & set(te["gid"])
    off = log(f"hist {fold_name} train={len(tr):,} test={len(te):,} gid_overlap={len(overlap)} dates_test={te['date'].nunique()}")
    for arm, feats in ARMS.items():
        feats = [f for f in feats if f in tr.columns and f in te.columns]
        for est_name, fit_fn in [("RESID_LOGIT", fit_resid_logit), ("MONO_GBDT", fit_mono_gbdt)]:
            p_pred, info = fit_fn(tr, te, feats)
            te[f"p_{est_name}"] = p_pred
            for scope_name, mask in [("ALL_PTS", np.ones(len(te), dtype=bool)),
                                     ("STAR_PTS", te["scope_star"].to_numpy() == 1)]:
                sub = te[mask]
                if len(sub) < 30:
                    continue
                y = sub["y"].to_numpy(float)
                pmkt = sub["p_market"].to_numpy(float)
                pmod = sub[f"p_{est_name}"].to_numpy(float)
                ev = eval_delta_loss(y, pmod, pmkt, sub["gid"].astype(str).to_numpy(),
                                     sub["date"].astype(str).to_numpy(), seed=SEED + stable_seed(fold_name, arm, est_name, scope_name))
                add_cell(formal, family="HIST_OOS", fold=fold_name, scope=scope_name,
                         arm=arm, estimator=est_name, metric="brier", n=ev["n"],
                         value=ev["brier_delta"], ci_gid=ev.get("brier_ci_gid"),
                         ci_date=ev.get("brier_ci_date"), p=ev.get("p_brier"),
                         extra={**info, "brier_model": ev["brier_model"], "brier_market": ev["brier_market"],
                                "dLL": ev["ll_delta"]})
                add_cell(formal, family="HIST_OOS", fold=fold_name, scope=scope_name,
                         arm=arm, estimator=est_name, metric="logloss", n=ev["n"],
                         value=ev["ll_delta"], ci_gid=ev.get("ll_ci_gid"),
                         ci_date=ev.get("ll_ci_date"), p=ev.get("p_ll"),
                         extra={"ll_model": ev["ll_model"], "ll_market": ev["ll_market"],
                                "dBrier": ev["brier_delta"]})
    pred_store[fold_name] = te
    log(f"hist {fold_name} done; cells={len(formal)}")


def evaluate_f3_props(f3, hist, formal, pred_store):
    tr = hist[(hist["stat"] == "pts")].copy()
    if len(tr) < 100 or len(f3) < 100:
        return
    # fit each arm/estimator on full historical (2023-26) -> predict F3
    f3_yes = f3[f3["side_l"] == "yes"].copy()
    for arm, feats in ARMS.items():
        feats = [f for f in feats if f in tr.columns and f in f3.columns]
        for est_name, fit_fn in [("RESID_LOGIT", fit_resid_logit), ("MONO_GBDT", fit_mono_gbdt)]:
            p_yes_all, info = fit_fn(tr, f3_yes, feats)
            f3_yes[f"p_{est_name}"] = p_yes_all
            # attach to both-side frame for ROI
            pmap = dict(zip(f3_yes["ticker"], p_yes_all))
            f3[f"p_yes_{est_name}"] = f3["ticker"].map(pmap)
            f3[f"p_side_{est_name}"] = np.where(f3["side_l"] == "yes",
                                                f3[f"p_yes_{est_name}"], 1.0 - f3[f"p_yes_{est_name}"])
            for scope_name, mask_yes in [("ALL_PTS", np.ones(len(f3_yes), dtype=bool)),
                                          ("STAR_PTS", f3_yes["scope_star"].to_numpy() == 1)]:
                sub = f3_yes[mask_yes]
                if len(sub) < 30:
                    continue
                y = sub["y_yes"].to_numpy(float)
                pmkt = sub["p_market"].to_numpy(float)
                pmod = sub[f"p_{est_name}"].to_numpy(float)
                ev = eval_delta_loss(y, pmod, pmkt, sub["game_key"].astype(str).to_numpy(),
                                     sub["date"].astype(str).to_numpy(),
                                     seed=SEED + 9000 + stable_seed(arm, est_name, scope_name))
                add_cell(formal, family="F3_PROPS", fold="F3", scope=scope_name, arm=arm,
                         estimator=est_name, metric="brier_vs_mid", n=ev["n"],
                         value=ev["brier_delta"], ci_gid=ev.get("brier_ci_gid"),
                         ci_date=ev.get("brier_ci_date"), p=ev.get("p_brier"),
                         extra={**info, "brier_model": ev["brier_model"], "brier_market": ev["brier_market"],
                                "dLL": ev["ll_delta"], "n_tickers": int(sub["ticker"].nunique()),
                                "n_dates": int(sub["date"].nunique())})
                add_cell(formal, family="F3_PROPS", fold="F3", scope=scope_name, arm=arm,
                         estimator=est_name, metric="ll_vs_mid", n=ev["n"],
                         value=ev["ll_delta"], ci_gid=ev.get("ll_ci_gid"),
                         ci_date=ev.get("ll_ci_date"), p=ev.get("p_ll"),
                         extra={"ll_model": ev["ll_model"], "ll_market": ev["ll_market"]})
                # taker ROI policy: buy side when p_side - ask - fee > 0.02
                if f3[f"p_side_{est_name}"].notna().any():
                    mask_scope = (f3["stat"] == "pts") & (f3["scope_star"].to_numpy() == 1 if scope_name == "STAR_PTS" else True)
                    sc = f3[mask_scope].copy()
                    pside = pd.to_numeric(sc[f"p_side_{est_name}"], errors="coerce")
                    fee = fee_ceil_arr(sc["ask"].to_numpy(float))
                    cost = sc["ask"].to_numpy(float) + fee
                    edge = pside.to_numpy(float) - cost
                    sel = np.isfinite(edge) & (edge > 0.02)
                    if sel.sum() >= 10:
                        prof = sc["y"].to_numpy(float)[sel] - cost[sel]
                        rb = cluster_boot_ratio(prof, cost[sel], sc["game_key"].astype(str).to_numpy()[sel],
                                                seed=SEED + 20000 + stable_seed(arm, est_name, scope_name))
                        rd = cluster_boot_ratio(prof, cost[sel], sc["date"].astype(str).to_numpy()[sel],
                                                seed=SEED + 30000 + stable_seed(arm, est_name, scope_name))
                        add_cell(formal, family="F3_PROPS_ROI", fold="F3", scope=scope_name, arm=arm,
                                 estimator=est_name, metric="taker_roi_ev02", n=int(sel.sum()),
                                 value=rb["roi"], ci_gid=rb["ci"], ci_date=rd["ci"],
                                 p=max(rb["p"] if rb["p"] is not None else np.nan,
                                       rd["p"] if rd["p"] is not None else np.nan),
                                 extra={"edge_threshold": 0.02, "n_dates": int(sc.loc[sel, "date"].nunique()),
                                        "n_games": int(sc.loc[sel, "game_key"].nunique()),
                                        "mean_ask": float(sc.loc[sel, "ask"].mean()),
                                        "hit": float(sc.loc[sel, "y"].mean())})
                    add_cell(formal, family="F3_PROPS_ROI", fold="F3", scope=scope_name, arm=arm,
                             estimator=est_name, metric="taker_roi_ev00", n=int(
                                 (np.isfinite(edge) & (edge > 0)).sum()),
                             value=None, p=None,
                             extra={"note": "EV>0 count only"})
                    # store full selected metrics if n>=30 for possible gate
                    sel0 = np.isfinite(edge) & (edge > 0)
                    if sel0.sum() >= 30:
                        prof0 = sc["y"].to_numpy(float)[sel0] - cost[sel0]
                        rb0 = cluster_boot_ratio(prof0, cost[sel0], sc["game_key"].astype(str).to_numpy()[sel0],
                                                 seed=SEED + 40000 + stable_seed(arm, est_name, scope_name))
                        rd0 = cluster_boot_ratio(prof0, cost[sel0], sc["date"].astype(str).to_numpy()[sel0],
                                                 seed=SEED + 50000 + stable_seed(arm, est_name, scope_name))
                        formal.append({"family": "F3_PROPS_ROI", "fold": "F3", "scope": scope_name,
                                       "arm": arm, "estimator": est_name, "metric": "taker_roi_ev00_n30",
                                       "n": int(sel0.sum()), "value": rb0["roi"], "ci_gid": rb0["ci"],
                                       "ci_date": rd0["ci"],
                                       "p": max(rb0["p"] if rb0["p"] is not None else np.nan,
                                                rd0["p"] if rd0["p"] is not None else np.nan),
                                       "extra": {"n_dates": int(sc.loc[sel0, "date"].nunique()),
                                                 "n_games": int(sc.loc[sel0, "game_key"].nunique())}})
    pred_store["F3"] = f3
    log("F3 props models done")


# ---------------------------------------------------------------------------
# Game-level model (diagnostic; no historical market baseline)
# ---------------------------------------------------------------------------
def build_game_hist():
    tg = pd.read_pickle(TG_PATH).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["date"] = pd.to_datetime(tg["date"]).dt.strftime("%Y-%m-%d")
    tg["season_s"] = pd.to_numeric(tg["season"], errors="coerce").map(SEASON_MAP)
    tg = tg[tg["season_s"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    # add starter_min prior and net rtg etc already present
    tg = tg.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    tg["team_starter_min_prior"] = tg.groupby("team")["starter_min"].transform(
        lambda s: s.shift(1).rolling(10, min_periods=1).mean())
    tg["team_age_prior"] = np.nan
    tg["team_weight_prior"] = np.nan
    tg["team_height_prior"] = np.nan
    return tg


def build_game_dataset(tg, team_f3, ref_table, cutoff_2026="2026-12-01"):
    tcols = ["gid", "date", "season_s", "team", "opp", "home", "pts", "opp_pts", "margin",
             "pace", "net_rtg", "rest_days", "b2b", "three_in_four", "four_in_six", "five_in_eight",
             "travel_miles", "tz_abs", "trip_game_no", "altitude_game", "altitude_visitor",
             "altitude_second_night", "rest_adv", "opp_rest_days", "opp_b2b", "opp_three_in_four",
             "team_starter_min_prior", "team_age_prior", "team_weight_prior", "team_height_prior"]
    hist = pd.DataFrame()
    if len(tg):
        t = tg.copy()
        if "team_pace" not in t.columns:
            t["team_pace"] = t["pace"]
        t["team_net_rtg_prior"] = t.get("net_rtg", np.nan)
        for c in ["team_age_prior", "team_weight_prior", "team_height_prior"]:
            if c not in t.columns:
                t[c] = np.nan
        hist = t[[c for c in tcols if c in t.columns or c in ("pace", "net_rtg")]].copy()
    f3t = team_f3.copy()
    if len(f3t):
        f3t["date"] = f3t["date"].astype(str).str[:10]
        f3t = f3t[f3t["date"] < cutoff_2026].copy()
        f3t["pace"] = f3t["pace_game"]
        f3t["net_rtg"] = f3t["net_rtg_game"]
        f3t["team_pace"] = f3t["team_pace"]
        f3t["team_net_rtg_prior"] = f3t["team_net_rtg_prior"]
        for c in tcols:
            if c not in f3t.columns:
                f3t[c] = np.nan
        hist = pd.concat([hist, f3t[tcols]], ignore_index=True, sort=False)
    if len(hist) == 0:
        return pd.DataFrame()
    hist["team"] = hist["team"].map(norm_team)
    hist["opp"] = hist["opp"].map(norm_team)
    hist["home"] = pd.to_numeric(hist["home"], errors="coerce").fillna(0).astype(int)
    h = hist[hist["home"] == 1].copy()
    a = hist[hist["home"] == 0].copy()
    tcols2 = [c for c in tcols if c not in ("gid", "date", "season_s", "team", "opp", "home", "pts", "opp_pts", "margin")]
    h = h[["gid", "date", "season_s", "team", "pts", "opp_pts", "margin"] + tcols2].rename(
        columns={c: "h_" + c for c in tcols2} | {"team": "home_team", "pts": "home_pts", "opp_pts": "away_pts"})
    a = a[["gid", "team", "pts"] + tcols2].rename(
        columns={c: "a_" + c for c in tcols2} | {"team": "away_team", "pts": "away_pts2"})
    g = h.merge(a, on="gid", how="inner")
    g["total_pts"] = g["home_pts"] + g["away_pts"]
    g["home_margin"] = g["home_pts"] - g["away_pts"]
    g["pace_avg"] = (pd.to_numeric(g["h_pace"], errors="coerce") + pd.to_numeric(g["a_pace"], errors="coerce")) / 2.0
    g["pace_diff"] = pd.to_numeric(g["h_pace"], errors="coerce") - pd.to_numeric(g["a_pace"], errors="coerce")
    g["h_fatigue"] = pd.to_numeric(g["h_b2b"], errors="coerce").fillna(0) + pd.to_numeric(g["h_three_in_four"], errors="coerce").fillna(0) + pd.to_numeric(g["h_four_in_six"], errors="coerce").fillna(0)
    g["a_fatigue"] = pd.to_numeric(g["a_b2b"], errors="coerce").fillna(0) + pd.to_numeric(g["a_three_in_four"], errors="coerce").fillna(0) + pd.to_numeric(g["a_four_in_six"], errors="coerce").fillna(0)
    g["fat_diff"] = g["h_fatigue"] - g["a_fatigue"]
    g["alt_visitor"] = pd.to_numeric(g["a_altitude_visitor"], errors="coerce").fillna(0)
    g["fat_x_alt"] = g["a_fatigue"] * g["alt_visitor"]
    refm = ref_table[["gid", "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z"]].drop_duplicates("gid")
    g = g.merge(refm, on="gid", how="left")
    g["crew_x_pace"] = pd.to_numeric(g["crew_whistle_z"], errors="coerce").fillna(0) * g["pace_avg"].fillna(PACE_MEDIAN) / 100.0
    g["crew_x_fatigue"] = pd.to_numeric(g["crew_whistle_z"], errors="coerce").fillna(0) * g["h_fatigue"]
    g["pace_high"] = (g["pace_avg"] > PACE_MEDIAN).astype(float)
    g["age_weight_pace"] = ((pd.to_numeric(g["a_team_age_prior"], errors="coerce").fillna(26) >= 28).astype(float) * g["pace_high"])
    return g


def evaluate_game_market(games_f3, formal, pred_store):
    if len(games_f3) == 0:
        return
    tg = build_game_hist()
    gtrain = build_game_dataset(tg, pd.DataFrame(), REF_TABLE, cutoff_2026="2026-12-01")
    gtrain["crew_x_pace"] = pd.to_numeric(gtrain["crew_whistle_z"], errors="coerce").fillna(0) * gtrain["pace_avg"].fillna(PACE_MEDIAN) / 100.0
    gtrain["crew_x_fatigue"] = pd.to_numeric(gtrain["crew_whistle_z"], errors="coerce").fillna(0) * gtrain["h_fatigue"]
    gtrain["pace_high"] = (gtrain["pace_avg"] > PACE_MEDIAN).astype(float)
    gtrain["age_weight_pace"] = ((pd.to_numeric(gtrain["a_team_age_prior"], errors="coerce").fillna(26) >= 28).astype(float) * gtrain["pace_high"])
    # F3 game test features from team_f3 + refs
    gf = games_f3.copy()
    gf["total_pts"] = gf["total_pts"]
    # baseline and context feature lists
    base_feats = ["pace_avg"]
    ctx_feats = ["pace_avg", "fat_diff", "h_fatigue", "a_fatigue", "alt_visitor", "fat_x_alt",
                 "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z", "crew_pts_tot_z",
                 "crew_x_pace", "crew_x_fatigue", "h_rest_adv", "a_rest_adv",
                 "h_travel_miles", "a_travel_miles", "h_tz_abs", "a_tz_abs",
                 "h_team_starter_min_prior", "a_team_starter_min_prior",
                 "h_age_weight_pace'", "age_weight_pace"]
    # standardize column names present
    ctx_feats = [c for c in ["pace_avg", "fat_diff", "h_fatigue", "a_fatigue", "alt_visitor",
                             "fat_x_alt", "crew_whistle_z", "crew_fta_rate_z", "crew_pace48_z",
                             "crew_pts_tot_z", "crew_x_pace", "crew_x_fatigue"]
                 if c in gtrain.columns and (c in gf.columns or c in ("pace_diff", "pace_avg"))]
    # OOS F1/F2/F3-dec game RMSE diagnostics
    splits = {"F1": ("2023-24", "2024-25"), "F2": ("2023-24,2024-25", "2025-26")}
    for fname, (tr_seasons, te_season) in splits.items():
        tr_s = set(tr_seasons.split(","))
        tr = gtrain[gtrain["season_s"].isin(tr_s)]
        te = gtrain[gtrain["season_s"] == te_season]
        if len(tr) < 100 or len(te) < 50:
            continue
        for target, feat_list in [("total_pts", ["pace_avg"] + ctx_feats),
                                  ("home_margin", ["pace_diff"] + ctx_feats)]:
            ytr = pd.to_numeric(tr[target], errors="coerce").to_numpy(float)
            yte = pd.to_numeric(te[target], errors="coerce").to_numpy(float)
            ok_tr = np.isfinite(ytr)
            ok_te = np.isfinite(yte)
            for mname, feats in [("PACE_BASE", ["pace_avg"] if target == "total_pts" else ["pace_diff"]),
                                 ("CONTEXT", feat_list)]:
                feats = [f for f in dict.fromkeys(feats) if f in tr.columns and f in te.columns]
                if not feats:
                    continue
                Xtr = tr[feats].apply(pd.to_numeric, errors="coerce")
                Xte = te[feats].apply(pd.to_numeric, errors="coerce")
                med = Xtr.median().fillna(0)
                Xtr = Xtr.fillna(med).to_numpy(float)
                Xte = Xte.fillna(med).to_numpy(float)
                if mname == "PACE_BASE":
                    # simple OLS baseline
                    A = np.column_stack([np.ones(len(Xtr)), Xtr])
                    beta, *_ = np.linalg.lstsq(A, ytr[ok_tr], rcond=None)
                    pred_te = np.column_stack([np.ones(len(Xte)), Xte]) @ beta
                    pred_tr = A @ beta
                else:
                    gb = HistGradientBoostingRegressor(learning_rate=0.05, max_iter=100,
                                                       max_depth=3, min_samples_leaf=100,
                                                       l2_regularization=2.0, random_state=SEED)
                    gb.fit(Xtr[ok_tr], ytr[ok_tr])
                    pred_te = gb.predict(Xte)
                    pred_tr = gb.predict(Xtr)
                resid_tr = ytr[ok_tr] - pred_tr
                sigma = float(np.sqrt(np.mean(resid_tr ** 2))) if len(resid_tr) else float(np.std(ytr))
                rmse = float(np.sqrt(np.mean((yte[ok_te] - pred_te[ok_te]) ** 2)))
                add_cell(formal, family="GAME_HIST_DIAG", fold=fname, scope="GAME_" + target,
                         arm=mname, estimator="GBDT" if mname == "CONTEXT" else "OLS",
                         metric="rmse", n=int(ok_te.sum()), value=rmse, p=None,
                         extra={"sigma_train": sigma})
    # F3 game ladder evaluation
    gf["game_id"] = gf["game_id"].astype(str)
    # ensure all needed features from team_f3 present; map h_/a_ cols
    tr = gtrain.copy()
    ytot = pd.to_numeric(tr["total_pts"], errors="coerce").to_numpy(float)
    ymrg = pd.to_numeric(tr["home_margin"], errors="coerce").to_numpy(float)
    ok = np.isfinite(ytot) & np.isfinite(ymrg)
    feats_tot = [c for c in dict.fromkeys(["pace_avg"] + ctx_feats) if c in tr.columns and c in gf.columns]
    feats_mrg = [c for c in dict.fromkeys(["pace_diff"] + ctx_feats) if c in tr.columns and c in gf.columns]
    if len(feats_tot) >= 1 and len(feats_mrg) >= 1:
        med_t = tr[feats_tot].apply(pd.to_numeric, errors="coerce").median().fillna(0)
        Xtr_t = tr[feats_tot].apply(pd.to_numeric, errors="coerce").fillna(med_t).to_numpy(float)
        Xgf_t = gf[feats_tot].apply(pd.to_numeric, errors="coerce").fillna(med_t).to_numpy(float)
        gb_t = HistGradientBoostingRegressor(learning_rate=0.05, max_iter=120, max_depth=3,
                                             min_samples_leaf=100, l2_regularization=2.0, random_state=SEED)
        gb_t.fit(Xtr_t[ok], ytot[ok])
        mu_t = gb_t.predict(Xgf_t)
        # residual sigma from chronological 5-fold OOF on train
        order = np.argsort(tr["date"].astype(str).to_numpy())
        n_tr = len(order)
        pred_oof = np.full(n_tr, np.nan)
        for k in range(5):
            lo = int(n_tr * k / 5)
            hi = int(n_tr * (k + 1) / 5)
            val_idx = order[lo:hi]
            tr_idx = np.setdiff1d(order, val_idx)
            if len(val_idx) < 20 or len(tr_idx) < 50:
                continue
            gb_cv = HistGradientBoostingRegressor(learning_rate=0.05, max_iter=80, max_depth=3,
                                                  min_samples_leaf=100, l2_regularization=2.0,
                                                  random_state=SEED + k)
            gb_cv.fit(Xtr_t[tr_idx], ytot[tr_idx])
            pred_oof[val_idx] = gb_cv.predict(Xtr_t[val_idx])
        sigma_t = float(np.sqrt(np.nanmean((ytot - pred_oof) ** 2)))
        if not np.isfinite(sigma_t) or sigma_t <= 0:
            sigma_t = 15.0
        med_m = tr[feats_mrg].apply(pd.to_numeric, errors="coerce").median().fillna(0)
        Xtr_m = tr[feats_mrg].apply(pd.to_numeric, errors="coerce").fillna(med_m).to_numpy(float)
        Xgf_m = gf[feats_mrg].apply(pd.to_numeric, errors="coerce").fillna(med_m).to_numpy(float)
        gb_m = HistGradientBoostingRegressor(learning_rate=0.05, max_iter=120, max_depth=3,
                                             min_samples_leaf=100, l2_regularization=2.0, random_state=SEED + 1)
        gb_m.fit(Xtr_m[ok], ymrg[ok])
        mu_m = gb_m.predict(Xgf_m)
        pred_oof_m = np.full(n_tr, np.nan)
        for k in range(5):
            lo = int(n_tr * k / 5)
            hi = int(n_tr * (k + 1) / 5)
            val_idx = order[lo:hi]
            tr_idx = np.setdiff1d(order, val_idx)
            if len(val_idx) < 20 or len(tr_idx) < 50:
                continue
            gb_cv = HistGradientBoostingRegressor(learning_rate=0.05, max_iter=80, max_depth=3,
                                                  min_samples_leaf=100, l2_regularization=2.0,
                                                  random_state=SEED + 100 + k)
            gb_cv.fit(Xtr_m[tr_idx], ymrg[tr_idx])
            pred_oof_m[val_idx] = gb_cv.predict(Xtr_m[val_idx])
        sigma_m = float(np.sqrt(np.nanmean((ymrg - pred_oof_m) ** 2)))
        if not np.isfinite(sigma_m) or sigma_m <= 0:
            sigma_m = 11.0
        # probabilities vs Kalshi mid for game ladders
        is_tot = (gf["series"] == "KXNBATOTAL").to_numpy()
        mu = np.where(is_tot, mu_t, mu_m)
        # for spread, team_margin is home_margin if spread_team==home else -home_margin
        mu_team = np.where(gf["spread_team"].to_numpy() == gf["home_team"].to_numpy(), mu,
                           -mu)
        mu_use = np.where(is_tot, mu_t, mu_team)
        sig = np.where(is_tot, sigma_t, sigma_m)
        z = (gf["line"].to_numpy(float) - mu_use) / np.maximum(sig, 1e-6)
        p_yes = 1.0 - norm.cdf(z)
        p_yes = np.clip(p_yes, 1e-4, 1 - 1e-4)
        gf["p_model_yes"] = p_yes
        gf["mu_model"] = mu_use
        gf["sigma_model"] = sig
        gf["p_side"] = np.where(gf["side_yes"] == 1, p_yes, 1 - p_yes)
        for series_name, mask in [("KXNBATOTAL", gf["series"] == "KXNBATOTAL"),
                                  ("KXNBASPREAD", gf["series"] == "KXNBASPREAD")]:
            sy = gf[mask & (gf["side_l"] == "yes")]
            if len(sy) >= 30:
                ev = eval_delta_loss(sy["y_yes"].to_numpy(float), sy["p_model_yes"].to_numpy(float),
                                     sy["p_market"].to_numpy(float), sy["game_key"].astype(str).to_numpy(),
                                     sy["date"].astype(str).to_numpy(), seed=SEED + 7000)
                add_cell(formal, family="F3_GAME_DIAG", fold="F3", scope=series_name,
                         arm="ALL_CONTEXT", estimator="MONO_GBDT", metric="brier_vs_mid",
                         n=ev["n"], value=ev["brier_delta"], ci_gid=ev.get("brier_ci_gid"),
                         ci_date=ev.get("brier_ci_date"), p=ev.get("p_brier"),
                         extra={"sigma_total": sigma_t, "sigma_margin": sigma_m,
                                "n_dates": int(sy["date"].nunique()), "n_games": int(sy["game_id"].nunique()),
                                "brier_model": ev["brier_model"], "brier_market": ev["brier_market"],
                                "dLL": ev["ll_delta"], "outcome_source": "box_resolved_not_results_jsonl"})
                add_cell(formal, family="F3_GAME_DIAG", fold="F3", scope=series_name,
                         arm="ALL_CONTEXT", estimator="MONO_GBDT", metric="ll_vs_mid", n=ev["n"],
                         value=ev["ll_delta"], ci_gid=ev.get("ll_ci_gid"),
                         ci_date=ev.get("ll_ci_date"), p=ev.get("p_ll"), extra={})
            sc = gf[mask].copy()
            if len(sc):
                fee = fee_ceil_arr(sc["ask"].to_numpy(float))
                cost = sc["ask"].to_numpy(float) + fee
                edge = sc["p_side"].to_numpy(float) - cost
                sel = np.isfinite(edge) & (edge > 0.02)
                if sel.sum() >= 10:
                    prof = sc["y"].to_numpy(float)[sel] - cost[sel]
                    rb = cluster_boot_ratio(prof, cost[sel], sc["game_key"].astype(str).to_numpy()[sel], seed=SEED + 8001)
                    rd = cluster_boot_ratio(prof, cost[sel], sc["date"].astype(str).to_numpy()[sel], seed=SEED + 8002)
                    add_cell(formal, family="F3_GAME_DIAG_ROI", fold="F3", scope=series_name,
                             arm="ALL_CONTEXT", estimator="MONO_GBDT", metric="taker_roi_ev02",
                             n=int(sel.sum()), value=rb["roi"], ci_gid=rb["ci"], ci_date=rd["ci"],
                             p=max(rb["p"] if rb["p"] is not None else np.nan,
                                   rd["p"] if rd["p"] is not None else np.nan),
                             extra={"n_dates": int(sc.loc[sel, "date"].nunique()),
                                    "n_games": int(sc.loc[sel, "game_id"].nunique())})
    pred_store["F3_GAMES"] = gf
    log("F3 game diagnostic done")


# ---------------------------------------------------------------------------
# Maker simulation diagnostic (guardrail 3)
# ---------------------------------------------------------------------------
def run_maker_diag(f3_props):
    out = {"ok": False}
    try:
        spec = importlib.util.spec_from_file_location("mfs", MAKER_SIM_PATH)
        mfs = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mfs)
        sh = mfs.standardize_shadow_cache(SHADOW_SIM)
        sh = sh[sh["sport"].astype(str).str.upper() == "NBA"].copy()
        if not len(sh):
            return {"ok": False, "reason": "no NBA rows"}
        # join ticker/side features for star/fatigue/altitude/crew
        f3 = f3_props[["ticker", "side_l", "scope_star", "stat", "b2b", "three_in_four",
                       "altitude_visitor", "age", "min_last7", "crew_whistle_z", "pace_high",
                       "star"]].copy()
        f3["side"] = f3["side_l"].str.lower()
        f3 = f3.drop_duplicates(["ticker", "side"])
        sh["side"] = sh["side"].astype(str).str.lower()
        sh = sh.merge(f3, on=["ticker", "side"], how="left", suffixes=("", "_f"))
        variants = [("L_bid", "fill_at_L"), ("L_1c", "fill_at_L_plus_1c")]
        arms = {
            "NBA_ALL": np.ones(len(sh), dtype=bool),
            "NBA_PTS": sh["series"].astype(str).eq("KXNBAPTS").to_numpy() if "series" in sh else np.zeros(len(sh), bool),
            "NBA_STAR_PTS": ((sh["series"].astype(str).eq("KXNBAPTS")) & (sh["scope_star"] == 1)).to_numpy(),
            "NBA_STAR_FATIGUE": ((sh["series"].astype(str).eq("KXNBAPTS")) & (sh["scope_star"] == 1) &
                                 ((sh["b2b"] == 1) | (sh["three_in_four"] == 1) | (sh["altitude_visitor"] == 1))).to_numpy(),
            "NBA_ALTITUDE": (sh["altitude_visitor"] == 1).to_numpy(),
            "NBA_HIGH_CREW": (pd.to_numeric(sh["crew_whistle_z"], errors="coerce") >= 1.0).to_numpy(),
            "NBA_AGE_LOAD_PACE": ((pd.to_numeric(sh["age"], errors="coerce") >= 30) &
                                  (pd.to_numeric(sh["min_last7"], errors="coerce") >= 90) &
                                  (pd.to_numeric(sh["pace_high"], errors="coerce") == 1)).to_numpy(),
            "NBA_STAR_PTS_YES": ((sh["series"].astype(str).eq("KXNBAPTS")) & (sh["scope_star"] == 1) &
                                 (sh["side"] == "yes")).to_numpy(),
        }
        res = {}
        for aname, mask in arms.items():
            d = sh[mask].copy()
            if len(d) < 20:
                res[aname] = {"n": int(len(d)), "skipped": True}
                continue
            cell = {}
            for lcol, fcol in variants:
                if fcol not in d.columns:
                    continue
                c = mfs.cell_stats(d, lcol, fcol, B=500, seed=SEED, include_date=True)
                if c:
                    cell[lcol] = {
                        "n": c["point"]["n"], "n_games": c["point"].get("n_games"),
                        "n_dates": c["point"].get("n_dates"),
                        "fill_rate": c["point"]["fill_rate"],
                        "y_all": c["point"]["y_all"], "y_fill": c["point"]["y_fill"],
                        "adverse_vs_all": c["point"]["adverse_vs_all"],
                        "roi_fill_ceil": c["point"]["roi_fill_ceil"],
                        "roi_fill_ceil_ci_date": c["ci_date"].get("roi_fill_ceil") if "ci_date" in c else None,
                        "roi_fill_ceil_ci_gid": c["ci_gid"].get("roi_fill_ceil") if "ci_gid" in c else None,
                        "p_roi_fill_pos": c["ci_date"].get("p_roi_fill_pos") if "ci_date" in c else None,
                        "adv_ci_date": c["ci_date"].get("adverse_vs_all") if "ci_date" in c else None,
                    }
            res[aname] = cell
        out = {"ok": True, "shadow_rows": int(len(sh)), "nba_rows": int(len(sh)),
               "nba_dates": int(sh["slate_date"].nunique()),
               "date_min": str(sh["slate_date"].min()), "date_max": str(sh["slate_date"].max()),
               "diagnostic_only_below_15_dates": bool(sh["slate_date"].nunique() < 15),
               "arms": res}
    except Exception as e:
        out = {"ok": False, "error": str(e)}
    log(f"maker diag ok={out.get('ok')} dates={out.get('nba_dates')}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (primary F3 slice)
# ---------------------------------------------------------------------------
def run_frozen_eval(f3_preds, scope_name="STAR_PTS", arm="ALL_CONTEXT", estimator="RESID_LOGIT"):
    try:
        sub = f3_preds[(f3_preds["stat"] == "pts") & (f3_preds["side_l"] == "yes")].copy()
        if scope_name == "STAR_PTS":
            sub = sub[sub["scope_star"] == 1].copy()
        pcol = f"p_yes_{estimator}"
        if pcol not in sub.columns:
            return {"ran": False, "reason": f"missing {pcol}"}
        sub = sub.dropna(subset=["ask", pcol, "y_yes"])
        if len(sub) < 50:
            return {"ran": False, "reason": f"n={len(sub)}<50"}
        os.makedirs(WORK, exist_ok=True)
        pfile = os.path.join(WORK, "fbq663_primary_preds.csv")
        pdf = pd.DataFrame({
            "date": sub["date"].astype(str).to_numpy(),
            "outcome": sub["y_yes"].astype(float).to_numpy(),
            "p_market": pd.to_numeric(sub["ask"], errors="coerce").to_numpy(float),
            "p_model": pd.to_numeric(sub[pcol], errors="coerce").to_numpy(float),
            "gid": sub["game_key"].astype(str).to_numpy(),
            "split": "test", "fee_type": "taker", "fee_series": "standard"})
        pdf = pdf.dropna(subset=["p_market", "p_model", "outcome"])
        pdf.to_csv(pfile, index=False)
        ev_json = os.path.join(WORK, "fbq663_frozen_eval_out.json")
        cmd = [sys.executable, FROZEN_EVAL, "eval", "--preds", pfile,
               "--study-id", "FBQ-663", "--variant-id", f"F3_STAR_PTS_{arm}_{estimator}",
               "--family", "fbq663", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", ev_json]
        rr = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        res = {"ran": True, "returncode": rr.returncode, "n": int(len(pdf)),
               "scope": scope_name, "arm": arm, "estimator": estimator,
               "n_dates": int(pdf["date"].nunique())}
        if rr.returncode != 0:
            res["error_tail"] = (rr.stderr or rr.stdout or "")[-500:]
        if os.path.exists(ev_json):
            evd = json.loads(open(ev_json).read())
            met = evd.get("metrics", evd)
            res["metrics"] = {k: met.get(k) for k in (
                "n", "hit_rate", "brier", "log_loss", "brier_market", "log_loss_market",
                "brier_skill_vs_market", "roi_post_fee", "roi_post_fee_boot95_cluster",
                "p_value_roi_post_fee_le0", "date_min", "date_max") if k in met}
            claimed = {k: met.get(k) for k in ("n", "brier", "log_loss", "roi_post_fee", "hit_rate")
                       if met.get(k) is not None}
            cpath = os.path.join(WORK, "fbq663_claimed.json")
            json.dump(claimed, open(cpath, "w"))
            bcmd = [sys.executable, BLIND_RECOMPUTE, "--preds", pfile, "--claimed", cpath,
                    "--tol", "0.01", "--min-n", "40", "--json"]
            try:
                br = subprocess.run(bcmd, capture_output=True, text=True, timeout=300)
                bo = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {}
                res["blind_result"] = {"returncode": br.returncode, "result": bo.get("result"),
                                       "blocks": bo.get("blocks", []),
                                       "n_recomputed": (bo.get("recomputed") or {}).get("n")}
            except Exception as e:
                res["blind_error"] = str(e)
            for pth in (cpath, pfile, ev_json):
                try:
                    os.remove(pth)
                except Exception:
                    pass
        return res
    except Exception as e:
        return {"ran": False, "error": str(e)}


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global REF_TABLE, PACE_MEDIAN
    os.makedirs(WORK, exist_ok=True)
    # no-overwrite guard
    for p in [JSON_PATH, MD_PATH]:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")
    log("starting FBQ-663")
    con = duckdb.connect()
    con.execute("set threads=4"); con.execute("set memory_limit='4GB'")
    res_map, res_audit = load_results_map()
    panel = load_f3_panel(con)
    f3_cov = {
        "panel_rows": int(len(panel)),
        "panel_ticker_sides": int(len(panel)),
        "panel_tickers": int(panel["ticker"].nunique()),
        "panel_games": int(panel["game_id"].nunique()),
        "panel_dates": int(panel["date"].nunique()),
        "date_min": str(panel["date"].min()) if len(panel) else None,
        "date_max": str(panel["date"].max()) if len(panel) else None,
        "gate_15_dates_23k_legs": bool(panel["date"].nunique() >= 15 and len(panel) >= 23000),
    }
    log(f"F3 coverage: {f3_cov}")
    # Box data union
    log("parsing 2026-27 boxes ...")
    bp_cur, bt_cur = parse_box_files(sorted(glob.glob(BOX_CUR_GLOB)))
    bp_v2, bt_v2 = parse_box_files(sorted(glob.glob(BOX_V2_GLOB)))
    box_p_26 = pd.concat([bp_v2, bp_cur], ignore_index=True).drop_duplicates(["gid", "pid"], keep="first").reset_index(drop=True)
    box_t_26 = pd.concat([bt_v2, bt_cur], ignore_index=True).drop_duplicates(["gid", "team"], keep="first").reset_index(drop=True)
    log(f"boxes union: players={len(box_p_26):,}, teams={len(box_t_26):,}, games={box_t_26['gid'].nunique()}, "
        f"dates={box_t_26['date'].min()}..{box_t_26['date'].max()}")
    bio = load_bio()
    log(f"bio rows={len(bio):,}")
    # team_games history
    tg = pd.read_pickle(TG_PATH).copy()
    tg["gid"] = tg["gid"].astype(str)
    tg["team"] = tg["team"].map(norm_team)
    tg["opp"] = tg["opp"].map(norm_team)
    tg["season_s"] = pd.to_numeric(tg["season"], errors="coerce").map(SEASON_MAP)
    team_f3 = build_team_f3(box_t_26, box_p_26, bio, tg)
    ref_table = build_ref_table(box_t_26)
    REF_TABLE = ref_table
    plog = build_player_log(tg, team_f3, box_p_26, bio)
    # Historical panel
    hist, n_bad = build_hist_panel(ref_table)
    # F3 panels
    f3_props, f3_meta = build_f3_props(panel, res_map, box_p_26, plog, team_f3, ref_table, bio)
    f3_games, f3g_meta = build_f3_games(panel, box_t_26, team_f3, ref_table)
    # Need PACE_MEDIAN from historical throughput; already set in build_hist_panel.
    # rebuild F3 panels now that PACE_MEDIAN reflects 2023-24 train only (it was built after hist, fine)
    formal = []
    pred_store = {}
    run_hist_fold(hist, "F1", FOLDS, formal, pred_store)
    run_hist_fold(hist, "F2", FOLDS, formal, pred_store)
    evaluate_f3_props(f3_props, hist, formal, pred_store)
    evaluate_game_market(f3_games, formal, pred_store)
    # Multiplicity adjustments on all formal cells with finite p
    pvals = np.array([c.get("p") if c.get("p") is not None else np.nan for c in formal], float)
    finite = np.isfinite(pvals)
    q_bh = bh_adjust(pvals)
    p_holm = holm_adjust(pvals)
    for i, c in enumerate(formal):
        c["q_bh"] = float(q_bh[i]) if np.isfinite(q_bh[i]) else None
        c["p_holm"] = float(p_holm[i]) if np.isfinite(p_holm[i]) else None
    n_tests = int(len(formal))
    n_finite = int(finite.sum())
    n_sig_bh = int(np.sum(np.isfinite(q_bh) & (q_bh <= 0.05)))
    n_sig_holm = int(np.sum(np.isfinite(p_holm) & (p_holm <= 0.05)))
    # Gate evaluation
    def cells_where(fam=None, fold=None, metric=None, scope=None, arm=None, est=None):
        return [c for c in formal if
                (fam is None or c.get("family") == fam) and
                (fold is None or c.get("fold") == fold) and
                (metric is None or c.get("metric") == metric) and
                (scope is None or c.get("scope") == scope) and
                (arm is None or c.get("arm") == arm) and
                (est is None or c.get("estimator") == est)]
    # strict improvement helper: delta<0, both CIs upper<0, q<=0.05
    def strict_improve(c):
        if c.get("value") is None or c.get("q_bh") is None:
            return False
        if c["value"] >= 0 or c["q_bh"] > 0.05:
            return False
        for k in ("ci_gid", "ci_date"):
            ci = c.get(k)
            if ci is None or ci[1] is None or ci[1] >= 0:
                return False
        return True
    def strict_positive_roi(c):
        if c.get("value") is None or c.get("q_bh") is None:
            return False
        if c["value"] <= 0 or c["q_bh"] > 0.05:
            return False
        for k in ("ci_gid", "ci_date"):
            ci = c.get(k)
            if ci is None or ci[0] is None or ci[0] <= 0:
                return False
        return True
    # Candidate EDGE: F1 & F2 Brier and LL strictly beat B1 for same arm/est/scope AND F3 ROI positive
    edge_candidates = []
    deploy_candidates = []
    hist_fams = cells_where(fam="HIST_OOS")
    f3_roi = cells_where(fam="F3_PROPS_ROI")
    for scope in ["STAR_PTS", "ALL_PTS"]:
        for arm in ARMS.keys():
            for est in ["RESID_LOGIT", "MONO_GBDT"]:
                ok_hist = True
                for fold in ["F1", "F2"]:
                    for met in ["brier", "logloss"]:
                        cs = [c for c in hist_fams if c["fold"] == fold and c["scope"] == scope and
                              c["arm"] == arm and c["estimator"] == est and c["metric"] == met]
                        if not cs or not strict_improve(cs[0]):
                            ok_hist = False
                if not ok_hist:
                    continue
                rois = [c for c in f3_roi if c["scope"] == scope and c["arm"] == arm and
                        c["estimator"] == est and c["metric"] in ("taker_roi_ev02", "taker_roi_ev00_n30")]
                for rc in rois:
                    if strict_positive_roi(rc):
                        edge_candidates.append({"scope": scope, "arm": arm, "estimator": est,
                                                "roi_cell": rc.get("metric"), "n": rc.get("n"),
                                                "roi": rc.get("value"), "q_bh": rc.get("q_bh")})
                        deploy_candidates.append({"scope": scope, "arm": arm, "estimator": est,
                                                  "reason": "F1/F2 dual beat + F3 positive ROI",
                                                  "roi_cell": rc.get("metric")})
                # depl fix if F1/F2 beat + F3 brier/LL improvement
                for met in ["brier_vs_mid", "ll_vs_mid"]:
                    cs = [c for c in cells_where(fam="F3_PROPS", fold="F3", metric=met, scope=scope,
                                                 arm=arm, est=est)]
                    if cs and strict_improve(cs[0]):
                        deploy_candidates.append({"scope": scope, "arm": arm, "estimator": est,
                                                  "reason": f"F3 {met} improvement"})
    EDGE = len(edge_candidates) > 0
    DEPLOYABLE_FIX = len(deploy_candidates) > 0
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    # Maker diagnostic
    maker = run_maker_diag(f3_props)
    # Frozen eval primary slice
    frozen = run_frozen_eval(pred_store.get("F3", f3_props), "STAR_PTS", "ALL_CONTEXT", "RESID_LOGIT")
    # Summaries
    hist_cells = [c for c in formal if c["family"] == "HIST_OOS"]
    f3_cells = [c for c in formal if c["family"] == "F3_PROPS"]
    f3_roi_cells = [c for c in formal if c["family"] in ("F3_PROPS_ROI",)]
    game_cells = [c for c in formal if c["family"].startswith("F3_GAME") or c["family"].startswith("GAME_HIST")]
    # compact tables
    def top_cells(cells, key="value", n=12):
        cc = [c for c in cells if c.get(key) is not None]
        cc = sorted(cc, key=lambda x: x.get(key))
        return cc[:n]
    out = {
        "study": "FBQ-663",
        "stem": STEM,
        "generated": datetime.utcnow().isoformat() + "Z",
        "verdict": verdict,
        "EDGE": bool(EDGE),
        "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "edge_candidates": edge_candidates,
        "deploy_candidates": deploy_candidates,
        "coverage": {
            "results": res_audit,
            "f3_panel": f3_cov,
            "f3_props": f3_meta,
            "f3_games": f3g_meta,
            "hist": {
                "n_rows": int(len(hist)),
                "n_pts_rows": int((hist["stat"] == "pts").sum()),
                "n_star_pts_rows": int(((hist["stat"] == "pts") & (hist["scope_star"] == 1)).sum()),
                "seasons": hist["season"].value_counts().sort_index().to_dict(),
                "bad_dates_excluded": int(n_bad),
                "banned_translated_rows_used": 0,
                "fair_eq_ask_frac": float((hist["fair_yes"] == hist["ask_yes"]).mean()) if len(hist) else None,
                "mean_ask_minus_fair": float((hist["ask_yes"] - hist["fair_yes"]).mean()) if len(hist) else None,
                "n_dates": int(hist["date"].nunique()),
            },
            "feature_coverage": {
                "hist": {a: float(np.isfinite(hist.reindex(columns=[f for f in fs if f in hist.columns]).apply(pd.to_numeric, errors="coerce")).all(axis=1).mean())
                         for a, fs in ARMS.items()},
                "f3_props": {a: float(np.isfinite(f3_props.reindex(columns=[f for f in fs if f in f3_props.columns]).apply(pd.to_numeric, errors="coerce")).all(axis=1).mean())
                             for a, fs in ARMS.items()} if len(f3_props) else {},
            },
        },
        "formal_summary": {
            "n_tests": n_tests, "n_finite_p": n_finite,
            "n_sig_bh_005": n_sig_bh, "n_sig_holm_005": n_sig_holm,
            "families": pd.Series([c["family"] for c in formal]).value_counts().to_dict(),
        },
        "hist_summary": {
            "n_cells": len(hist_cells),
            "best_brier": top_cells([c for c in hist_cells if c["metric"] == "brier"], "value", 8),
            "best_ll": top_cells([c for c in hist_cells if c["metric"] == "logloss"], "value", 8),
            "by_fold_arm": hist_cells,
        },
        "f3_props_summary": {
            "n_cells": len(f3_cells),
            "best_brier": top_cells([c for c in f3_cells if c["metric"] == "brier_vs_mid"], "value", 8),
            "best_ll": top_cells([c for c in f3_cells if c["metric"] == "ll_vs_mid"], "value", 8),
            "roi_cells": f3_roi_cells,
            "cells": f3_cells,
        },
        "game_diagnostic": {
            "cells": game_cells,
            "note": "NBA game totals/spreads historical odds absent; F3 outcomes resolved from official box, not results.jsonl -> diagnostic only.",
        },
        "maker_diagnostic": maker,
        "frozen_eval": frozen,
        "formal_cells": formal,
    }
    out = sanitize(out)
    with open(JSON_PATH, "w") as fh:
        json.dump(out, fh, indent=1)
    log(f"JSON written ({os.path.getsize(JSON_PATH)/1e6:.2f} MB)")
    # Markdown report
    md = build_markdown(out, hist, f3_props, f3_games, formal)
    with open(MD_PATH, "w") as fh:
        fh.write(md)
    log(f"MD written ({os.path.getsize(MD_PATH)/1e3:.1f} KB)")
    # MASTER 5-line summary
    append_master(out)
    log("MASTER updated")
    # Clean work dir (keep no raw prediction dumps)
    try:
        for f in glob.glob(os.path.join(WORK, "*")):
            if os.path.isfile(f):
                os.remove(f)
        if os.path.isdir(WORK):
            os.rmdir(WORK)
    except Exception:
        pass
    # Clean probe files from earlier exploration
    for f in ["_fbq663_probe.py", "_fbq663_probe.log", "fbq663_work_f3_probe.parquet"]:
        try:
            os.remove(os.path.join(RUN, f))
        except Exception:
            pass
    log("done")


def pct(v, nd=2):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "na"
    return f"{100*v:+.{nd}f}%"


def fmt(v, nd=4):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "na"
    return f"{v:+.{nd}f}" if isinstance(v, float) and abs(v) < 1e5 and nd < 6 else f"{v:.{nd}f}"


def build_markdown(o, hist, f3_props, f3_games, formal):
    L = []
    L.append("# FBQ-663 (t2735u-d/e): NBA Physicality, Schedule & Ref Micro-Contexts\n")
    L.append(f"**Verdict: {o['verdict']}** (EDGE={o['EDGE']}, DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']})\n")
    L.append("Research-only offline study. Zero live wiring. All bootstrap CIs are B=2000 game- and ET-date-clustered; formal tests have BH and Holm multiplicity correction across all cells.\n")
    cov = o["coverage"]
    L.append("## 1. Coverage & guardrails")
    L.append(f"- F3 quote_time_log + results.jsonl Dec-2026 real Kalshi bids/asks (spread<=0.05, pregame, ET slate_date, Nov 28-29 excluded): **{cov['f3_panel']['panel_ticker_sides']:,} ticker-sides**, {cov['f3_panel']['panel_tickers']:,} tickers, {cov['f3_panel']['panel_games']} games, **{cov['f3_panel']['panel_dates']} ET dates** ({cov['f3_panel']['date_min']}..{cov['f3_panel']['date_max']}). Gate >=15 dates & >=23k legs: **{cov['f3_panel']['gate_15_dates_23k_legs']}**.")
    L.append(f"- F3 NBA player props settled panel rows={cov['f3_props']['n_prop_rows']:,}; tickers={cov['f3_props']['n_prop_tickers']:,}; dates={cov['f3_props']['n_prop_dates']}; games={cov['f3_props']['n_prop_games']}; box covered={cov['f3_props']['box_covered']:.3f}; DNP dropped={cov['f3_props']['dnp_rows_dropped']}; unsettled dropped={cov['f3_props']['unsettled_rows_dropped']}; STAR_PTS rows={cov['f3_props']['star_pts_rows']:,}.")
    L.append(f"- Historical real-vig `consensus_main` F1/F2 rows={cov['hist']['n_rows']:,} (PTS={cov['hist']['n_pts_rows']:,}, STAR_PTS={cov['hist']['n_star_pts_rows']:,}); seasons {cov['hist']['seasons']}; bad dates excluded={cov['hist']['bad_dates_excluded']}; `translated_main_fair` used=**0**; fair==ask frac={cov['hist']['fair_eq_ask_frac']:.4f}; mean ask-fair={cov['hist']['mean_ask_minus_fair']:.4f}.")
    L.append(f"- DNP/scalar excluded: results map scalar rows={cov['results']['scalar_rows']}; F3 scalar tickers excluded. Exact ceil taker fee `ceil(7*p*(1-p))/100`; H29 RFQ cut {H29_CUT} N/A for singles.")
    L.append(f"- F3 game-market diagnostic rows: totals={cov['f3_games']['total_rows']:,}, spreads={cov['f3_games']['spread_rows']:,}, games={cov['f3_games']['n_games']}, dates={cov['f3_games']['n_dates']} (outcomes resolved from official box scores, not results.jsonl; diagnostic only).")
    L.append("")
    L.append("## 2. Feature arms")
    for a, fs in ARMS.items():
        L.append(f"- **{a}** ({len(fs)}): " + ", ".join(fs))
    L.append("")
    L.append("## 3. Historical F1/F2 OOS vs B1_market_close (real-vig consensus_main; PTS)")
    L.append("| Fold | Scope | Arm | Estimator | n | dBrier | dBrier gid CI | dBrier date CI | dLL | dLL date CI | p_Brier | q_BH |")
    L.append("|---|---|---|---|---:|---:|---|---|---:|---|---:|---:|")
    for c in sorted([c for c in o["formal_cells"] if c["family"] == "HIST_OOS" and c["metric"] == "brier"],
                    key=lambda x: (x["fold"], x["scope"], x["arm"], x["estimator"]))[:60]:
        g = f"{c.get('ci_gid',[None,None])[0]:.6f},{c.get('ci_gid',[None,None])[1]:.6f}" if c.get("ci_gid") and c["ci_gid"][0] is not None else "na"
        d = f"{c.get('ci_date',[None,None])[0]:.6f},{c.get('ci_date',[None,None])[1]:.6f}" if c.get("ci_date") and c["ci_date"][0] is not None else "na"
        L.append(f"| {c['fold']} | {c['scope']} | {c['arm']} | {c['estimator']} | {c['n']} | {c['value']:+.6f} | [{g}] | [{d}] | {c['extra'].get('dLL', float('nan')):+.6f} | na | {c['p']:.4f} | {c['q_bh'] if c['q_bh'] is not None else float('nan'):.4f} |")
    L.append("")
    L.append("## 4. F3 Dec-2026 real Kalshi asks (props; vs Kalshi mid)")
    L.append("| Scope | Arm | Estimator | n | n dates | dBrier vs mid | dBrier date CI | dLL vs mid | p_Brier | q_BH |")
    L.append("|---|---|---|---:|---:|---:|---|---:|---:|---:|")
    for c in sorted([c for c in o["formal_cells"] if c["family"] == "F3_PROPS" and c["metric"] == "brier_vs_mid"],
                    key=lambda x: (x["scope"], x["value"] if x["value"] is not None else 9))[:40]:
        ci = c.get("ci_date") or [None, None]
        cis = f"[{ci[0]:.6f},{ci[1]:.6f}]" if ci[0] is not None else "na"
        L.append(f"| {c['scope']} | {c['arm']} | {c['estimator']} | {c['n']} | {c['extra'].get('n_dates')} | {c['value']:+.6f} | {cis} | {c['extra'].get('dLL', float('nan')):+.6f} | {c['p']:.4f} | {c['q_bh'] if c['q_bh'] is not None else float('nan'):.4f} |")
    L.append("")
    L.append("## 5. F3 taker ROI arms (exact ceil fees; EV>0.02 or EV>0 with n>=30)")
    L.append("| Scope | Arm | Estimator | Metric | n | dates | games | mean ask | hit | ROI | ROI gid CI | ROI date CI | p_ROI | q_BH |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    roi_cells = [c for c in o["formal_cells"] if c["family"] == "F3_PROPS_ROI" and c.get("value") is not None]
    for c in sorted(roi_cells, key=lambda x: x["value"] if x["value"] is not None else 9)[:40]:
        cg, cd = c.get("ci_gid") or [None, None], c.get("ci_date") or [None, None]
        L.append(f"| {c['scope']} | {c['arm']} | {c['estimator']} | {c['metric']} | {c['n']} | {c['extra'].get('n_dates','na')} | {c['extra'].get('n_games','na')} | {c['extra'].get('mean_ask', float('nan')):.4f} | {c['extra'].get('hit', float('nan')):.4f} | {pct(c['value'])} | [{pct(cg[0])},{pct(cg[1])}] | [{pct(cd[0])},{pct(cd[1])}] | {c['p']:.4f} | {c['q_bh'] if c['q_bh'] is not None else float('nan'):.4f} |")
    L.append("")
    L.append("## 6. NBA game totals/spreads diagnostic (F3 Kalshi ladders, box-resolved outcomes)")
    L.append("| Family | Fold | Scope | Arm | Metric | n | value | date CI | p | q_BH |")
    L.append("|---|---|---|---|---|---:|---:|---|---:|---:|")
    for c in o["game_diagnostic"]["cells"][:40]:
        if c.get("value") is None:
            continue
        ci = c.get("ci_date") or [None, None]
        cis = f"[{ci[0]:.6f},{ci[1]:.6f}]" if ci[0] is not None else "na"
        L.append(f"| {c['family']} | {c['fold']} | {c['scope']} | {c['arm']} | {c['metric']} | {c['n']} | {c['value']:.6f} | {cis} | {c['p'] if c['p'] is not None else 'na'} | {c['q_bh'] if c['q_bh'] is not None else 'na'} |")
    L.append("")
    L.append("## 7. Multiplicity & verdict")
    fs = o["formal_summary"]
    L.append(f"- Formal tests={fs['n_tests']}, finite p={fs['n_finite_p']}, BH q<=0.05={fs['n_sig_bh_005']}, Holm p<=0.05={fs['n_sig_holm_005']}; families={fs['families']}.")
    L.append(f"- **EDGE={o['EDGE']}**, **DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']}**, **Verdict={o['verdict']}**. Strict dual baseline requires F1/F2 beat B1_market_close AND Kalshi mid (Kalshi mid is structurally absent in F1/F2 historical consensus_main; zero evidence). F3 requires positive net-of-fee real-ask taker ROI with cluster CI>0 and BH q<=0.05; candidates={len(o['edge_candidates'])}.")
    L.append("")
    L.append("## 8. Maker simulation diagnostic (guardrail 3)")
    mk = o["maker_diagnostic"]
    if mk.get("ok"):
        L.append(f"- shadow_sim rows={mk['shadow_rows']:,}, NBA rows={mk['nba_rows']:,}, ET dates={mk['nba_dates']} ({mk['date_min']}..{mk['date_max']}); diagnostic-only (<15 dates)={mk['diagnostic_only_below_15_dates']}.")
        for arm, cell in mk.get("arms", {}).items():
            if not isinstance(cell, dict) or cell.get("skipped"):
                continue
            for v, c in cell.items():
                if isinstance(c, dict):
                    L.append(f"- {arm} [{v}]: n={c.get('n')}, dates={c.get('n_dates')}, fill_rate={c.get('fill_rate')}, y_all={c.get('y_all')}, y_fill={c.get('y_fill')}, adverse_vs_all={c.get('adverse_vs_all')}, roi_fill_ceil={pct(c.get('roi_fill_ceil'))} dateCI={c.get('roi_fill_ceil_ci_date')}.")
    else:
        L.append(f"- maker diagnostic failed/not available: {mk}")
    L.append("")
    L.append("## 9. Frozen evaluator / blind recompute (primary F3 STAR_PTS ALL_CONTEXT RESID_LOGIT)")
    L.append("```json")
    L.append(json.dumps(o["frozen_eval"], indent=1)[:4000])
    L.append("```")
    L.append("")
    L.append("## 10. Data limits")
    L.append("- Local NBA historical market closes exist only for player props (`consensus_main`); no NBA game total/spread odds history, so the F1/F2 game-market dual-baseline test is structurally unavailable. F3 NBA game ladders (`KXNBATOTAL`/`KXNBASPREAD`) are quoted in quote_time_log but absent from results.jsonl; outcomes were resolved from official ET-dated box scores and reported as diagnostic only.")
    L.append("- `odds_hist.db` has NBA player-prop lines only; `shadow_quotes.db` raw quotes are unavailable (offloaded); maker simulation uses `fbq404_work/shadow_sim.parquet` (NBA 9 ET dates < 15 → diagnostic only).")
    L.append("")
    return "\n".join(L)


def append_master(o):
    cov = o["coverage"]
    lines = [
        "## FBQ-663 verified summary (2026-12-25)",
        f"1. **Verdict:** **{o['verdict']}** (EDGE={o['EDGE']}, DEPLOYABLE_FIX={o['DEPLOYABLE_FIX']}); NBA fatigue/altitude/ref-whistle/age-load micro-contexts (FBQ-663 t2735u-d/e) tested vs B1_market_close and Kalshi mid.",
        f"2. **Coverage:** F1/F2 real-vig consensus_main rows={cov['hist']['n_rows']:,} (PTS={cov['hist']['n_pts_rows']:,}, STAR_PTS={cov['hist']['n_star_pts_rows']:,}; translated_main_fair used=0); F3 real Kalshi panel={cov['f3_panel']['panel_ticker_sides']:,} ticker-sides/{cov['f3_panel']['panel_dates']} ET dates, props rows={cov['f3_props']['n_prop_rows']:,} (STAR_PTS={cov['f3_props']['star_pts_rows']:,}), game diagnostic games={cov['f3_games']['n_games']}; gate={cov['f3_panel']['gate_15_dates_23k_legs']}.",
        f"3. **Multiplicity:** formal tests={o['formal_summary']['n_tests']} (finite p={o['formal_summary']['n_finite_p']}), BH q<=0.05={o['formal_summary']['n_sig_bh_005']}, Holm p<=0.05={o['formal_summary']['n_sig_holm_005']}; edge_candidates={len(o['edge_candidates'])}, deploy_candidates={len(o['deploy_candidates'])}.",
        f"4. **Maker diagnostic:** ok={o['maker_diagnostic'].get('ok')}, NBA dates={o['maker_diagnostic'].get('nba_dates')} (<15, diagnostic only); frozen_evaluator+blind_recompute ran={o['frozen_eval'].get('ran')}, blind_result={(o['frozen_eval'].get('blind_result') or {}).get('result')}.",
        "5. **Artifacts:** `fbq663_t2735u_de_nba_fatigue_altitude_ref_whistle_2h_fade_micro_contexts.py`, `.json`, `.md`; no bets/APIs/secrets/live wiring/git commit/push; raw prediction dumps deleted.",
    ]
    txt = open(MASTER_PATH).read() if os.path.exists(MASTER_PATH) else ""
    pat = re.compile(r"\n?## FBQ-663 verified summary \(2026-12-25\)\n(?:[^\n]*\n){5}")
    txt = pat.sub("", txt).rstrip() + "\n"
    tmp = MASTER_PATH + ".fbq663.tmp"
    with open(tmp, "w") as fh:
        fh.write(txt + "\n" + "\n".join(lines) + "\n")
    os.replace(tmp, MASTER_PATH)


if __name__ == "__main__":
    main()
