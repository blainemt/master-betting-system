#!/usr/bin/env python3
"""FBQ-611: CoS-085C #2 Same-Game Simultaneous Co-Bust Tail Audit and
Joint-Sim Correlation-Adjusted Ticket Risk Filter (Heat @ Celtics post-mortem).

Research only. Read-only derived parquet/json + read-only SQLite (URI mode=ro).
No live wiring, no bets, no order/RFQ APIs, no secrets, no git commit/push.
Writes only compact JSON/MD artifacts under research/freebuff_runs/ and
appends a 5-line verified summary to MASTER_FINDINGS.md after verify PASS.
"""
from __future__ import annotations

import gc
import glob
import hashlib
import importlib.util
import itertools
import json
import math
import os
import re
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
import unicodedata
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats as sp_stats
from scipy.special import ndtr

warnings.filterwarnings("ignore")

T0 = time.time()
STUDY = "FBQ-611"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"
STEM = "fbq611_cos085c_co_bust_tail_audit_parlay_correlation_filter"
SCRIPT = HERE / "fbq611_co_bust_tail_filter.py"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"

NBA_BASE = HERE / "fs_nba_base.parquet"
LEGS_PATH = HERE / "fs_parlay_legs.parquet"
COMBOS_PATH = ROOT / "data" / "real_kalshi_combos.jsonl"
SNAP_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS_PATH = ROOT / "research" / "forward_tracker" / "results.jsonl"
BOX_GLOBS = [str(ROOT / "data" / "raw" / "nba_v2" / "box" / "*.json"),
             str(ROOT / "data" / "raw" / "nba_box" / "*.json")]
GAME_LINES_DB = ROOT / "data" / "game_lines.db"
ODDS_DB = ROOT / "data" / "odds_hist.db"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
MC_MODULE = ROOT / "research" / "model_researcher" / "cos085c_joint_gamescript_mc_2026-12-25" / "joint_gamescript_mc.py"
NBA_PF = ROOT / "data" / "nba_factors" / "player_features.pkl"
NBA_TG = ROOT / "data" / "nba_factors" / "team_games.pkl"
RECEIPT_GLOB = str(ROOT / "data" / "real_bets" / "dec25*.json")

SMOKE = os.environ.get("FBQ611_SMOKE", "0") == "1"
S_DRAWS = 2000 if SMOKE else 50000
B_BOOT = 200 if SMOKE else 2000
SEED = 6112026
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"11-28", "11-29"}
TAKER = 0.07
SPREAD_MAX = 0.05
H29_CUT = 1.0854
H29_CI = [1.0276, 1.1788]
TAU_PRIMARY = 0.95
SLATE_CAP_PRIMARY = 0.30
MIN_PAIR_N = 50
MIN_CELL_N = 20
BANDS = {
    "75_85": {"lo": 0.75, "hi": 0.85, "center": 0.80},
    "85_94": {"lo": 0.85, "hi": 0.94, "center": 0.895},
    "35_70": {"lo": 0.35, "hi": 0.70, "center": 0.525},
}
BAND_LIST = ["75_85", "85_94", "35_70"]
HIGH_BANDS = {"75_85", "85_94"}
STAT_ORDER = ["pts", "reb", "ast", "tpm"]
STAT_LABEL = {"pts": "PTS", "reb": "REB", "ast": "AST", "tpm": "3PM"}
SERIES_TO_STAT = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
TEAM_FIX = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
NAME_TO_ABBR = {
    "atlanta hawks": "ATL", "boston celtics": "BOS", "brooklyn nets": "BKN",
    "charlotte hornets": "CHA", "chicago bulls": "CHI", "cleveland cavaliers": "CLE",
    "dallas mavericks": "DAL", "denver nuggets": "DEN", "detroit pistons": "DET",
    "golden state warriors": "GSW", "houston rockets": "HOU", "indiana pacers": "IND",
    "los angeles clippers": "LAC", "la clippers": "LAC", "los angeles lakers": "LAL",
    "memphis grizzlies": "MEM", "miami heat": "MIA", "milwaukee bucks": "MIL",
    "minnesota timberwolves": "MIN", "new orleans pelicans": "NOP", "new york knicks": "NYK",
    "oklahoma city thunder": "OKC", "orlando magic": "ORL", "philadelphia 76ers": "PHI",
    "phoenix suns": "PHX", "portland trail blazers": "POR", "sacramento kings": "SAC",
    "san antonio spurs": "SAS", "toronto raptors": "TOR", "utah jazz": "UTA",
    "washington wizards": "WAS",
}
POPCOUNT = np.array([bin(i).count("1") for i in range(256)], dtype=np.int32)
MISSED_DEC25 = [
    "KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8",
    "KXNBA3PTPROT-26DEC25MIABOS-MIAKTHOMPSON11-2",
    "KXNBAPRAPROT-26DEC25MIABOS-MIAKTHOMPSON11-10",
    "KXNBAASTPROT-26DEC25MIABOS-MIADMITCHELL2-4",
    "KXNBAPTSPROT-26DEC25MIABOS-BOSPGEORGE13-10",
]


def log(msg):
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    print(f"[{STUDY} {time.time()-T0:7.1f}s | RSS {rss:5.1f}MB] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, (np.ndarray,)):
        return safe_json(o.tolist())
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(safe_json(obj), fh, indent=2, allow_nan=False)


def md_bad(date_arr):
    s = pd.Series(date_arr).astype(str).str.slice(5, 10)
    return s.isin(NOV_EXCL).to_numpy()


def norm_name(s):
    if not isinstance(s, str):
        return ""
    x = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    x = x.lower().strip()
    x = re.sub(r"[^a-z0-9 ]+", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", x)
    x = re.sub(r"\s+", " ", x).strip()
    return x


def canon_team(x):
    if x is None:
        return None
    s = str(x).strip().upper()
    if not s or s in ("NAN", "NONE"):
        return None
    return TEAM_FIX.get(s, s)


def kalshi_fee_ceil(q, rate=TAKER):
    q = np.clip(np.asarray(q, dtype=float), 0.0, 1.0)
    return np.ceil(rate * q * (1.0 - q) * 100.0 - 1e-12) / 100.0


def brier(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def ece_bins(p, y, bins=10):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    if len(p) == 0:
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    num, den = 0.0, 0
    for b in range(bins):
        m = idx == b
        c = int(m.sum())
        if c:
            num += c * abs(float(p[m].mean()) - float(y[m].mean()))
            den += c
    return float(num / den) if den else None


def boot_mean_ci(vals, clusters, B=B_BOOT, seed=0):
    v = np.asarray(vals, float)
    c = np.asarray(clusters)
    m = np.isfinite(v)
    v = v[m]
    c = c[m]
    n = len(v)
    if n == 0:
        return {"mean": None, "ci_date": [None, None], "p_raw": None, "n": 0, "n_dates": 0}
    uniq, inv = np.unique(c, return_inverse=True)
    k = len(uniq)
    sums = np.bincount(inv, weights=v, minlength=k)
    cnts = np.bincount(inv, minlength=k).astype(float)
    est = float(sums.sum() / max(cnts.sum(), 1.0))
    if k < 2:
        return {"mean": est, "ci_date": [est, est], "p_raw": 1.0, "n": int(n), "n_dates": int(k)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bs = sums[idx].sum(axis=1)
    bc = cnts[idx].sum(axis=1)
    boots = bs / np.maximum(bc, 1.0)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    p_le = (float(np.sum(boots <= 0.0)) + 1.0) / (B + 1.0)
    p_ge = (float(np.sum(boots >= 0.0)) + 1.0) / (B + 1.0)
    p_raw = min(1.0, 2.0 * min(p_le, p_ge))
    return {"mean": est, "ci_date": [float(lo), float(hi)], "p_raw": float(p_raw),
            "n": int(n), "n_dates": int(k)}


def boot_roi_ci(profit, cost, clusters, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    c = np.asarray(clusters)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    profit, cost, c = profit[m], cost[m], c[m]
    n = len(profit)
    if n == 0:
        return {"roi": None, "ci_date": [None, None], "p_raw": None, "p_raw_one": None,
                "n": 0, "n_dates": 0, "profit_sum": 0.0, "cost_sum": 0.0}
    uniq, inv = np.unique(c, return_inverse=True)
    k = len(uniq)
    ps = np.bincount(inv, weights=profit, minlength=k)
    cs = np.bincount(inv, weights=cost, minlength=k)
    est = float(ps.sum() / max(cs.sum(), 1e-12))
    if k < 2:
        return {"roi": est, "ci_date": [est, est], "p_raw": 1.0, "p_raw_one": 1.0,
                "n": int(n), "n_dates": int(k), "profit_sum": float(ps.sum()), "cost_sum": float(cs.sum())}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bps = ps[idx].sum(axis=1)
    bcs = cs[idx].sum(axis=1)
    boots = bps / np.maximum(bcs, 1e-12)
    lo, hi = np.quantile(boots, [0.025, 0.975])
    p_le = (float(np.sum(boots <= 0.0)) + 1.0) / (B + 1.0)
    p_ge = (float(np.sum(boots >= 0.0)) + 1.0) / (B + 1.0)
    return {"roi": est, "ci_date": [float(lo), float(hi)],
            "p_raw": float(min(1.0, 2.0 * min(p_le, p_ge))),
            "p_raw_one": float(p_le), "n": int(n), "n_dates": int(k),
            "profit_sum": float(ps.sum()), "cost_sum": float(cs.sum())}


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    q = np.empty(n, float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        rank = i + 1
        val = p[order[i]] * n / rank
        prev = min(prev, val)
        q[order[i]] = min(1.0, max(0.0, prev))
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    out = np.empty(n, float)
    prev = 0.0
    for i in range(n):
        val = (n - i) * p[order[i]]
        prev = max(prev, val)
        out[order[i]] = min(1.0, prev)
    return out


def load_jsm():
    spec = importlib.util.spec_from_file_location("jsm_cos085c", str(MC_MODULE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


JSM = load_jsm()


# ---------------------------------------------------------------------------
# Data loaders
# ---------------------------------------------------------------------------
def load_historical_alt_legs():
    cols = ["gid", "pid", "date_et", "season", "market", "stat", "player", "team", "opp",
            "blowout_proxy", "pace_game", "spread_proxy_home"]
    d = pd.read_parquet(NBA_BASE, columns=cols + [
        f"alt_line_yes_{k}" for k in range(1, 7)
    ] + [f"p_implied_yes_{k}" for k in range(1, 7)] + [
        f"hit_yes_{k}" for k in range(1, 7)
    ])
    before = len(d)
    d = d[~md_bad(d["date_et"].to_numpy())].copy()
    audit = {"base_rows": int(before), "nov28_29_excluded_rows": int(before - len(d))}
    pieces = []
    for k in range(1, 7):
        t = pd.DataFrame({
            "gid": d["gid"].astype(str).to_numpy(),
            "pid": d["pid"].astype(str).to_numpy(),
            "date": d["date_et"].astype(str).to_numpy(),
            "season": d["season"].astype(str).to_numpy(),
            "market": d["stat"].astype(str).to_numpy(),
            "stat": d["stat"].astype(str).to_numpy(),
            "player": d["player"].astype(str).to_numpy(),
            "team": d["team"].astype(str).str.upper().to_numpy(),
            "opp": d["opp"].astype(str).str.upper().to_numpy(),
            "line": pd.to_numeric(d[f"alt_line_yes_{k}"], errors="coerce").to_numpy(),
            "p_mkt": pd.to_numeric(d[f"p_implied_yes_{k}"], errors="coerce").to_numpy(),
            "hit": pd.to_numeric(d[f"hit_yes_{k}"], errors="coerce").to_numpy(),
            "spread_abs": pd.to_numeric(d["blowout_proxy"], errors="coerce").to_numpy(),
            "pace_total": pd.to_numeric(d["pace_game"], errors="coerce").to_numpy(),
            "k": k,
        })
        ok = (np.isfinite(t["p_mkt"]) & np.isfinite(t["line"]) & t["hit"].isin([0, 1]) &
              (t["p_mkt"] > 0.0) & (t["p_mkt"] < 1.0))
        t = t[ok].copy()
        pieces.append(t)
    legs = pd.concat(pieces, ignore_index=True)
    legs["player_key"] = legs["player"].map(norm_name)
    legs["source"] = "hist_alt_yes"
    legs["ask"] = np.nan
    legs["bid"] = np.nan
    legs["mid"] = legs["p_mkt"]
    legs["p_model_served"] = np.nan
    legs["band"] = "none"
    for bname, spec in BANDS.items():
        if bname == "75_85":
            m = (legs["p_mkt"] >= 0.75) & (legs["p_mkt"] < 0.85)
        elif bname == "85_94":
            m = (legs["p_mkt"] >= 0.85) & (legs["p_mkt"] <= 0.94)
        else:
            m = (legs["p_mkt"] >= 0.35) & (legs["p_mkt"] <= 0.70)
        legs.loc[m, "band"] = bname
    legs = legs[legs["band"] != "none"].copy().reset_index(drop=True)
    audit["alt_legs_total"] = int(len(legs))
    audit["by_season"] = legs["season"].value_counts().sort_index().to_dict()
    audit["by_band"] = legs["band"].value_counts().to_dict()
    audit["n_gids"] = int(legs["gid"].nunique())
    audit["n_dates"] = int(legs["date"].nunique())
    audit["date_min"] = str(legs["date"].min())
    audit["date_max"] = str(legs["date"].max())
    audit["note"] = ("Historical alt-line probabilities p_implied_yes_k are derived from "
                     "real-vig consensus main-line no-vig probabilities; probability-only, "
                     "no historical alt-line real asks -> no historical ROI/EDGE claim.")
    return legs, audit


def load_hist_realvig_main():
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market",
            "side", "line", "ask", "fair", "hit", "price_source"]
    d = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"rows_loaded": int(len(d))}
    d = d[(d["sport"] == "NBA") & (d["price_source"] == "consensus_main")].copy()
    before = len(d)
    d = d[~md_bad(d["date"].to_numpy())].copy()
    audit["nov28_29_excluded_rows"] = int(before - len(d))
    for c in ["ask", "fair", "hit", "line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[np.isfinite(d["ask"]) & np.isfinite(d["fair"]) & d["hit"].isin([0, 1]) &
          (d["ask"] > 0) & (d["ask"] < 1) & (d["fair"] > 0) & (d["fair"] < 1)].copy()
    d["side"] = d["side"].astype(str).str.upper()
    d["player_key"] = d["player_key"].astype(str)
    d["gid"] = d["gid"].astype(str)
    d["date"] = d["date"].astype(str)
    # map team/opp from fs_nba_base
    nb = pd.read_parquet(NBA_BASE, columns=["gid", "player", "team", "opp", "blowout_proxy", "pace_game"])
    nb["gid"] = nb["gid"].astype(str)
    nb["player"] = nb["player"].astype(str)
    nb = nb.drop_duplicates(["gid", "player"]).rename(columns={
        "player": "entity", "blowout_proxy": "spread_abs", "pace_game": "pace_total"})
    d = d.merge(nb, on=["gid", "entity"], how="left")
    d["band"] = "none"
    d.loc[(d["ask"] >= 0.75) & (d["ask"] < 0.85), "band"] = "75_85"
    d.loc[(d["ask"] >= 0.85) & (d["ask"] <= 0.94), "band"] = "85_94"
    d.loc[(d["ask"] >= 0.35) & (d["ask"] <= 0.70), "band"] = "35_70"
    d["stat"] = d["market"].astype(str)
    d["p_mkt"] = d["fair"].astype(float)
    d["p_model_served"] = np.nan
    d["mid"] = d["fair"].astype(float)
    d["bid"] = np.nan
    d["source"] = "hist_realvig_main"
    d["player"] = d["entity"]
    audit["realvig_nba_main_rows"] = int(len(d))
    audit["by_band"] = d["band"].value_counts().to_dict()
    audit["by_season"] = d["season"].astype(str).value_counts().sort_index().to_dict()
    audit["n_gids"] = int(d["gid"].nunique())
    audit["n_dates"] = int(d["date"].nunique())
    audit["note"] = ("Real-vig consensus_main NBA main lines; ask is real-vig ask, fair is "
                     "consensus fair. Main lines cluster near 50c so high bands are sparse.")
    return d, audit


def dedup_bands(legs, key_cols):
    out = []
    for bname in BAND_LIST:
        spec = BANDS[bname]
        sub = legs[legs["band"] == bname].copy()
        if len(sub) == 0:
            continue
        sub["_dist"] = (sub["p_mkt"] - spec["center"]).abs()
        sub = sub.sort_values(key_cols + ["_dist"]).drop_duplicates(key_cols, keep="first")
        sub = sub.drop(columns=["_dist"]).reset_index(drop=True)
        out.append(sub)
    if not out:
        return legs.iloc[0:0].copy()
    return pd.concat(out, ignore_index=True)


def parse_box26_all():
    """Load Dec-2026 nba box history (UTC->ET slate_date) and DNP set."""
    rows = []
    dnp_set = set()
    seen_gid = set()
    box_dates = set()
    n_files = 0
    files = sorted(glob.glob(BOX_GLOBS[0])) + sorted(glob.glob(BOX_GLOBS[1]))
    for fp in files:
        try:
            with open(fp, "r", encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            continue
        gid = str(d.get("id", os.path.basename(fp).replace(".json", "")))
        if gid in seen_gid:
            continue
        seen_gid.add(gid)
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            date_et = dt.astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            date_et = raw[:10]
        if not date_et.startswith("2026-12"):
            continue
        n_files += 1
        box_dates.add(date_et)
        for t_entry in d.get("players", []) or []:
            team_abbr = canon_team(t_entry.get("team", {}).get("abbreviation", ""))
            stats_blocks = t_entry.get("statistics", []) or []
            if not stats_blocks:
                continue
            sb = stats_blocks[0]
            names = sb.get("names", []) or []
            idx_map = {nm: i for i, nm in enumerate(names)}
            for ath in sb.get("athletes", []) or []:
                ath_info = ath.get("athlete", {}) or {}
                disp = str(ath_info.get("displayName", "") or "")
                if not disp:
                    continue
                vals = ath.get("stats", []) or []
                mn = np.nan
                for k in ("MIN", "minutes"):
                    if k in idx_map and idx_map[k] < len(vals):
                        try:
                            mn = float(str(vals[idx_map[k]]).split(":")[0])
                        except Exception:
                            mn = np.nan
                        break
                if bool(ath.get("didNotPlay")) or (not np.isfinite(mn)) or mn <= 0:
                    dnp_set.add((date_et, norm_name(disp)))
                    continue
                def _get_f(col, default=0.0):
                    if col not in idx_map or idx_map[col] >= len(vals):
                        return default
                    v = str(vals[idx_map[col]])
                    if "-" in v:
                        v = v.split("-")[0]
                    try:
                        return float(v)
                    except Exception:
                        return default
                rows.append({
                    "gid": gid,
                    "slate_date_et": date_et,
                    "player_key": norm_name(disp),
                    "team": team_abbr,
                    "starter": 1 if ath.get("starter") else 0,
                    "min": mn,
                    "pts": _get_f("PTS"),
                    "reb": _get_f("REB"),
                    "ast": _get_f("AST"),
                    "tpm": _get_f("3PT"),
                })
    box_df = pd.DataFrame(rows)
    if len(box_df):
        box_df = box_df.sort_values(["slate_date_et", "gid", "player_key"]).reset_index(drop=True)
    audit = {"box_dec_files": int(n_files), "box_dec_dates": int(len(box_dates)),
             "box_player_games": int(len(box_df)), "box_dnp_name_dates": int(len(dnp_set))}
    return box_df, dnp_set, audit


def load_game_lines_maps_ro():
    con = sqlite3.connect(f"file:{GAME_LINES_DB}?mode=ro", uri=True)
    rows = con.execute("""
        SELECT game_date, home, away, market, line, is_close
        FROM game_lines
        WHERE LOWER(sport)='nba' AND season=2026 AND market IN ('spread','total')
          AND line IS NOT NULL
    """).fetchall()
    con.close()
    by = defaultdict(lambda: defaultdict(list))
    for gdate, home, away, market, line, is_close in rows:
        h_ab = NAME_TO_ABBR.get(str(home).lower().strip())
        a_ab = NAME_TO_ABBR.get(str(away).lower().strip())
        if not h_ab or not a_ab:
            continue
        key = (str(gdate), h_ab, a_ab)
        by[key][market].append((int(is_close or 0), float(line)))
    spread_map, total_map = {}, {}
    for key, mk in by.items():
        for market, out in (("spread", spread_map), ("total", total_map)):
            vals = mk.get(market, [])
            if not vals:
                continue
            close_vals = [v for ic, v in vals if ic == 1]
            use = close_vals if close_vals else [v for _, v in vals]
            med = float(np.median(use))
            if market == "spread":
                out[key] = -med  # exp home margin positive = home favored
            else:
                out[key] = med
    return spread_map, total_map


def load_f3_legs_and_meta(box_dnp):
    res = {}
    with open(RESULTS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            if "KXNBA" not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no"):
                res[o["ticker"]] = 1 if o["result"] == "yes" else 0
    snaps = sorted(glob.glob(SNAP_GLOB))
    series = set(SERIES_TO_STAT)
    cols = ["series", "event_ticker", "game_key", "ticker", "line", "game_id",
            "game_start_utc", "minutes_to_tip", "pregame", "player", "team",
            "proj_minutes", "side", "bid", "ask", "ask_valid", "mid", "model_p",
            "model_p_raw", "injury_status"]
    latest = {}
    raw_quote_rows = 0
    for i in range(0, len(snaps), 50):
        dfs = []
        for p in snaps[i:i + 50]:
            try:
                df = pd.read_parquet(p, columns=cols)
            except Exception:
                df = pd.read_parquet(p)
                df = df[[c for c in cols if c in df.columns]]
            raw_quote_rows += len(df)
            f = df[df["series"].isin(series) & (df["pregame"] == True) &
                   df["ticker"].isin(res) & df["minutes_to_tip"].notna() &
                   (df["minutes_to_tip"] >= 0) & df["side"].isin(["yes", "no"])]
            if len(f):
                dfs.append(f)
        if not dfs:
            continue
        ch = pd.concat(dfs, ignore_index=True).sort_values("minutes_to_tip")
        ch = ch.drop_duplicates(["ticker", "side"], keep="first")
        for row in ch.to_dict("records"):
            key = (row["ticker"], row["side"])
            if key not in latest or row["minutes_to_tip"] < latest[key]["minutes_to_tip"]:
                latest[key] = row
        del dfs, ch
        gc.collect()
    f3 = pd.DataFrame(list(latest.values()))
    audit = {"quote_snapshots": len(snaps), "raw_quote_rows_scanned": int(raw_quote_rows),
             "finalized_kxnba_tickers": int(len(res))}
    if len(f3) == 0:
        return f3, f3, audit, {}, (None, None)

    def _to_et(s):
        try:
            return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(ET).strftime("%Y-%m-%d")
        except Exception:
            return "unknown"
    f3["slate_date_et"] = f3["game_start_utc"].map(_to_et)
    f3["date"] = f3["slate_date_et"]
    f3["stat"] = f3["series"].map(SERIES_TO_STAT)
    f3["market"] = f3["stat"]
    f3["player_key"] = f3["player"].map(norm_name)
    f3["player"] = f3["player"].astype(str)
    f3["team"] = f3["team"].map(canon_team)
    f3["game_code"] = f3["event_ticker"].astype(str).str.split("-").str[1]
    f3["gid"] = f3["game_code"]
    f3["y_yes"] = f3["ticker"].map(res)
    f3 = f3[f3["y_yes"].notna()].copy()
    f3["y_yes"] = f3["y_yes"].astype(int)
    f3["side_l"] = f3["side"].astype(str).str.lower()
    f3["hit"] = np.where(f3["side_l"] == "yes", f3["y_yes"], 1 - f3["y_yes"]).astype(int)
    for c in ["line", "bid", "ask", "mid", "model_p", "model_p_raw", "proj_minutes", "minutes_to_tip"]:
        f3[c] = pd.to_numeric(f3[c], errors="coerce")
    f3["spread"] = f3["ask"] - f3["bid"]
    audit["leg_sides_pre_filter"] = int(len(f3))
    audit["unique_tickers_pre_filter"] = int(f3["ticker"].nunique())
    audit["et_dates_pre_filter"] = int(f3["slate_date_et"].nunique())
    # DNP exclusion and valid quote filter
    out_mask = f3["injury_status"].astype(str).str.lower().eq("out")
    audit["injury_out_rows_dropped"] = int(out_mask.sum())
    f3 = f3[~out_mask].copy()
    is_dnp = np.array([(r.slate_date_et, r.player_key) in box_dnp for r in f3.itertuples(index=False)])
    audit["box_dnp_rows_dropped"] = int(is_dnp.sum())
    f3 = f3[~is_dnp].copy()
    valid = (f3["ask_valid"] == True) & f3["bid"].notna() & f3["ask"].notna() & \
            (f3["bid"] > 0) & (f3["ask"] > 0) & (f3["ask"] < 1) & \
            (f3["spread"] >= 0) & (f3["spread"] <= SPREAD_MAX) & f3["y_yes"].notna()
    f3_valid = f3[valid].copy().reset_index(drop=True)
    audit["leg_sides_valid_spread_dnp"] = int(len(f3_valid))
    audit["unique_tickers_valid"] = int(f3_valid["ticker"].nunique())
    audit["et_dates_valid"] = int(f3_valid["slate_date_et"].nunique())
    audit["dates_valid"] = sorted(f3_valid["slate_date_et"].unique().tolist())
    audit["n_gids_valid"] = int(f3_valid["gid"].nunique())
    audit["by_side_valid"] = f3_valid["side_l"].value_counts().to_dict()
    audit["by_sport_series"] = f3_valid["series"].value_counts().to_dict()
    # attach F3 game spreads/totals (real, read-only game_lines.db)
    spread_map, total_map = load_game_lines_maps_ro()
    meta = {}
    for gid, g in f3_valid.groupby("gid", sort=False):
        date = str(g["slate_date_et"].iloc[0])
        teams = sorted([t for t in g["team"].dropna().unique().tolist()])
        home_team, away_team = None, None
        exp_margin_home = None
        total = None
        if len(teams) >= 2:
            t0, t1 = teams[0], teams[1]
            if (date, t0, t1) in spread_map:
                home_team, away_team = t0, t1
                exp_margin_home = spread_map[(date, t0, t1)]
            elif (date, t1, t0) in spread_map:
                home_team, away_team = t1, t0
                exp_margin_home = spread_map[(date, t1, t0)]
            if (date, t0, t1) in total_map:
                total = total_map[(date, t0, t1)]
            elif (date, t1, t0) in total_map:
                total = total_map[(date, t1, t0)]
        if home_team is None:
            home_team = teams[-1] if teams else None
            exp_margin_home = float(HCA_DEFAULT)
        meta[gid] = {
            "gid": gid, "date": date, "teams": teams,
            "home_team": home_team, "away_team": away_team,
            "exp_margin_home": exp_margin_home,
            "abs_spread": abs(exp_margin_home) if exp_margin_home is not None else np.nan,
            "total": total,
        }
    f3_valid["home_team"] = f3_valid["gid"].map(lambda x: meta[x]["home_team"])
    f3_valid["exp_margin_home"] = f3_valid["gid"].map(lambda x: meta[x]["exp_margin_home"])
    f3_valid["abs_spread"] = f3_valid["gid"].map(lambda x: meta[x]["abs_spread"])
    f3_valid["spread_abs"] = f3_valid["abs_spread"]
    f3_valid["game_total"] = f3_valid["gid"].map(lambda x: meta[x]["total"])
    f3_valid["pace_total"] = f3_valid["game_total"]
    f3_valid["p_mkt"] = np.clip(f3_valid["mid"].astype(float), 1e-4, 1.0 - 1e-4)
    f3_valid["p_model_served"] = np.clip(f3_valid["model_p"].astype(float), 1e-4, 1.0 - 1e-4)
    f3_valid["band"] = "none"
    ask = f3_valid["ask"].astype(float)
    f3_valid.loc[(ask >= 0.75) & (ask < 0.85), "band"] = "75_85"
    f3_valid.loc[(ask >= 0.85) & (ask <= 0.94), "band"] = "85_94"
    f3_valid.loc[(ask >= 0.35) & (ask <= 0.70), "band"] = "35_70"
    f3_yes = f3_valid[f3_valid["side_l"] == "yes"].copy().reset_index(drop=True)
    audit["yes_rows_valid"] = int(len(f3_yes))
    audit["yes_by_band"] = f3_yes["band"].value_counts().to_dict()
    audit["yes_bands_with_dates"] = {
        b: int(f3_yes[f3_yes["band"] == b]["slate_date_et"].nunique()) for b in BAND_LIST
    }
    audit["spread_coverage_games"] = int(sum(1 for m in meta.values() if m["abs_spread"] == m["abs_spread"]))
    audit["total_coverage_games"] = int(sum(1 for m in meta.values() if m["total"] is not None))
    audit["n_games_meta"] = int(len(meta))
    audit["full_f3_coverage_gate"] = bool(
        audit["et_dates_valid"] >= 15 and audit["leg_sides_valid_spread_dnp"] >= 23000 and
        audit["unique_tickers_valid"] >= 10000
    )
    return f3_valid, f3_yes, audit, meta, (spread_map, total_map)


HCA_DEFAULT = 2.5


# ---------------------------------------------------------------------------
# Empirical co-bust pair audit
# ---------------------------------------------------------------------------
def build_taxonomy_labels():
    pairs = []
    for i, s1 in enumerate(STAT_ORDER):
        for j in range(i, len(STAT_ORDER)):
            s2 = STAT_ORDER[j]
            pairs.append((s1, s2, f"{STAT_LABEL[s1]}+{STAT_LABEL[s2]}"))
    tax = []
    for rel in ["same_player", "same_team", "opposing"]:
        for s1, s2, lbl in pairs:
            tax.append((rel, s1, s2, f"{rel}|{lbl}"))
    return pairs, tax


PAIR_LIST, TAX_LIST = build_taxonomy_labels()


def compute_pair_audit(legs, panel_name, spread_col, pace_col, min_ci_n=MIN_PAIR_N):
    if len(legs) == 0:
        return [], {"n_pairs": 0}
    df = legs.copy()
    # spread buckets
    sp = pd.to_numeric(df[spread_col], errors="coerce")
    df["_sb"] = np.where(sp < 5.0, 0, np.where(sp < 10.0, 1, 2))
    df.loc[~np.isfinite(sp), "_sb"] = 3
    # pace/total buckets by unique-game quantiles
    gvals = df.groupby("gid")[pace_col].median().dropna()
    if len(gvals) >= 3:
        q1, q2 = np.quantile(gvals, [1 / 3, 2 / 3])
    else:
        q1, q2 = -np.inf, np.inf
    pc = pd.to_numeric(df[pace_col], errors="coerce")
    df["_pb"] = np.where(pc <= q1, 0, np.where(pc <= q2, 1, 2))
    df.loc[~np.isfinite(pc), "_pb"] = 3
    df["_band_i"] = df["band"].map({b: i for i, b in enumerate(BAND_LIST)}).fillna(-1).astype(int)
    df["_stat_i"] = df["stat"].map({s: i for i, s in enumerate(STAT_ORDER)}).fillna(-1).astype(int)
    dates = sorted(df["date"].astype(str).unique().tolist())
    dmap = {d: i for i, d in enumerate(dates)}
    df["_date_i"] = df["date"].astype(str).map(dmap).astype(int)
    nd = len(dates)
    # arrays [date, band, spread_bucket, pace_bucket, tax]
    shp = (nd, 3, 4, 4, len(TAX_LIST))
    CM = np.zeros(shp, dtype=np.float64)
    IND = np.zeros(shp, dtype=np.float64)
    CH = np.zeros(shp, dtype=np.float64)
    IH = np.zeros(shp, dtype=np.float64)
    CNT = np.zeros(shp, dtype=np.float64)
    pair_idx = {(s1, s2): k for k, (s1, s2, _) in enumerate(PAIR_LIST)}
    rel_code = {"same_player": 0, "same_team": 1, "opposing": 2}
    for (band_i, gid), g in df.groupby(["_band_i", "gid"], sort=False):
        if band_i < 0 or len(g) < 2:
            continue
        n = len(g)
        p = g["p_mkt"].to_numpy(float)
        h = g["hit"].to_numpy(float)
        team = g["team"].astype(str).to_numpy()
        pkey = g["player_key"].astype(str).to_numpy()
        stat = g["_stat_i"].to_numpy(int)
        iu, ju = np.triu_indices(n, 1)
        s1 = stat[iu]
        s2 = stat[ju]
        valid = (s1 >= 0) & (s2 >= 0)
        if not valid.any():
            continue
        iu, ju, s1, s2 = iu[valid], ju[valid], s1[valid], s2[valid]
        same_pl = pkey[iu] == pkey[ju]
        same_tm = (team[iu] == team[ju]) & (~same_pl)
        rel = np.where(same_pl, 0, np.where(same_tm, 1, 2))
        # canonical stat pair index
        a = np.minimum(s1, s2)
        b = np.maximum(s1, s2)
        pidx = np.empty(len(a), dtype=int)
        for k, (x, y, _) in enumerate(PAIR_LIST):
            si = STAT_ORDER.index(x)
            sj = STAT_ORDER.index(y)
            m = (a == si) & (b == sj)
            pidx[m] = k
        tax = rel * len(PAIR_LIST) + pidx
        p1 = p[iu]
        p2 = p[ju]
        h1 = h[iu]
        h2 = h[ju]
        cm = (1.0 - h1) * (1.0 - h2)
        ind = (1.0 - p1) * (1.0 - p2)
        ch = h1 * h2
        ih = p1 * p2
        di = int(g["_date_i"].iloc[0])
        sb = int(g["_sb"].iloc[0])
        pb = int(g["_pb"].iloc[0])
        cc = np.bincount(tax, minlength=len(TAX_LIST))
        cmb = np.bincount(tax, weights=cm, minlength=len(TAX_LIST))
        indb = np.bincount(tax, weights=ind, minlength=len(TAX_LIST))
        chb = np.bincount(tax, weights=ch, minlength=len(TAX_LIST))
        ihb = np.bincount(tax, weights=ih, minlength=len(TAX_LIST))
        CM[di, band_i, sb, pb, :] += cmb
        IND[di, band_i, sb, pb, :] += indb
        CH[di, band_i, sb, pb, :] += chb
        IH[di, band_i, sb, pb, :] += ihb
        CNT[di, band_i, sb, pb, :] += cc

    rng = np.random.default_rng(SEED + 611)

    def ratio_boot(date_cm, date_ind, n_pairs):
        tot_cm = float(date_cm.sum())
        tot_ind = float(date_ind.sum())
        if n_pairs < 1 or tot_ind <= 0:
            return None, [None, None], None
        mult = tot_cm / tot_ind
        if n_pairs < min_ci_n or nd < 2:
            return mult, [None, None], None
        idx = rng.integers(0, nd, size=(B_BOOT, nd))
        bcm = date_cm[idx].sum(axis=1)
        bind = date_ind[idx].sum(axis=1)
        boots = bcm / np.maximum(bind, 1e-12)
        lo, hi = np.quantile(boots, [0.025, 0.975])
        p_le = (float(np.sum(boots <= 1.0)) + 1.0) / (B_BOOT + 1.0)
        p_ge = (float(np.sum(boots >= 1.0)) + 1.0) / (B_BOOT + 1.0)
        return float(mult), [float(lo), float(hi)], float(min(1.0, 2.0 * min(p_le, p_ge)))

    records = []
    # main taxonomy x band (pooled over spread/pace)
    for band_i, bname in enumerate(BAND_LIST):
        for t_i, (rel, s1, s2, tlabel) in enumerate(TAX_LIST):
            a_cm = CM[:, band_i, :, :, t_i].sum(axis=(1, 2))
            a_ind = IND[:, band_i, :, :, t_i].sum(axis=(1, 2))
            a_ch = CH[:, band_i, :, :, t_i].sum(axis=(1, 2))
            a_ih = IH[:, band_i, :, :, t_i].sum(axis=(1, 2))
            a_cnt = CNT[:, band_i, :, :, t_i].sum(axis=(1, 2))
            n_pairs = int(a_cnt.sum())
            if n_pairs == 0:
                continue
            mult, ci, pval = ratio_boot(a_cm, a_ind, n_pairs)
            cohit = float(a_ch.sum() / max(a_ih.sum(), 1e-12))
            records.append({
                "stratum": "main", "panel": panel_name, "band": bname,
                "taxonomy": tlabel, "relation": rel, "stat_pair": f"{s1}_{s2}",
                "spread_bucket": "all", "pace_bucket": "all",
                "n_pairs": n_pairs, "n_dates": int((a_cnt > 0).sum()),
                "co_bust_multiplier": mult, "co_bust_ci": ci, "p_vs_1": pval,
                "co_hit_lift": cohit,
                "emp_co_miss": float(a_cm.sum() / max(n_pairs, 1)),
                "indep_co_miss": float(a_ind.sum() / max(n_pairs, 1)),
            })
    # stratified key taxonomies by spread and by pace
    key_tax = [
        "same_team|PTS+PTS", "same_team|PTS+AST", "same_team|PTS+REB",
        "same_team|PTS+3PM", "opposing|PTS+PTS", "opposing|PTS+AST",
        "opposing|PTS+REB", "opposing|PTS+3PM", "same_player|PTS+AST",
        "same_player|PTS+REB", "same_player|PTS+3PM",
    ]
    tax_lookup = {t[3]: i for i, t in enumerate(TAX_LIST)}
    spread_labels = ["<5", "5_10", "10+", "unknown"]
    pace_labels = ["low", "mid", "high", "unknown"]
    for band_i, bname in enumerate(BAND_LIST):
        for tlabel in key_tax:
            t_i = tax_lookup[tlabel]
            rel, s1, s2, _ = TAX_LIST[t_i]
            for sb, slab in enumerate(spread_labels):
                a_cm = CM[:, band_i, sb, :, t_i].sum(axis=1)
                a_ind = IND[:, band_i, sb, :, t_i].sum(axis=1)
                a_cnt = CNT[:, band_i, sb, :, t_i].sum(axis=1)
                n_pairs = int(a_cnt.sum())
                if n_pairs == 0:
                    continue
                mult, ci, pval = ratio_boot(a_cm, a_ind, n_pairs)
                records.append({
                    "stratum": "spread", "panel": panel_name, "band": bname,
                    "taxonomy": tlabel, "relation": rel, "stat_pair": f"{s1}_{s2}",
                    "spread_bucket": slab, "pace_bucket": "all",
                    "n_pairs": n_pairs, "n_dates": int((a_cnt > 0).sum()),
                    "co_bust_multiplier": mult, "co_bust_ci": ci, "p_vs_1": pval,
                    "co_hit_lift": float(CH[:, band_i, sb, :, t_i].sum() /
                                         max(IH[:, band_i, sb, :, t_i].sum(), 1e-12)),
                    "emp_co_miss": float(a_cm.sum() / max(n_pairs, 1)),
                    "indep_co_miss": float(a_ind.sum() / max(n_pairs, 1)),
                })
            for pb, plab in enumerate(pace_labels):
                a_cm = CM[:, band_i, :, pb, t_i].sum(axis=1)
                a_ind = IND[:, band_i, :, pb, t_i].sum(axis=1)
                a_cnt = CNT[:, band_i, :, pb, t_i].sum(axis=1)
                n_pairs = int(a_cnt.sum())
                if n_pairs == 0:
                    continue
                mult, ci, pval = ratio_boot(a_cm, a_ind, n_pairs)
                records.append({
                    "stratum": "pace_total", "panel": panel_name, "band": bname,
                    "taxonomy": tlabel, "relation": rel, "stat_pair": f"{s1}_{s2}",
                    "spread_bucket": "all", "pace_bucket": plab,
                    "n_pairs": n_pairs, "n_dates": int((a_cnt > 0).sum()),
                    "co_bust_multiplier": mult, "co_bust_ci": ci, "p_vs_1": pval,
                    "co_hit_lift": float(CH[:, band_i, :, pb, t_i].sum() /
                                         max(IH[:, band_i, :, pb, t_i].sum(), 1e-12)),
                    "emp_co_miss": float(a_cm.sum() / max(n_pairs, 1)),
                    "indep_co_miss": float(a_ind.sum() / max(n_pairs, 1)),
                })
    total_pairs = int(CNT.sum())
    audit = {
        "panel": panel_name, "n_pairs_total": total_pairs,
        "n_dates": nd, "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "spread_thresholds": [5.0, 10.0],
        "pace_total_q33_q67": [float(q1), float(q2)],
        "n_cells": len(records),
    }
    return records, audit


# ---------------------------------------------------------------------------
# Read-only DB / shadow audits
# ---------------------------------------------------------------------------
def audit_ro_dbs():
    out = {}
    try:
        con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        sp = "basketball_nba"
        out["odds_hist_db_uri_ro"] = str(ODDS_DB.relative_to(ROOT)) + "?mode=ro"
        out["odds_hist_sports"] = con.execute(
            "SELECT sport, COUNT(*) FROM prop_lines GROUP BY sport").fetchall()
        out["odds_hist_nba_rows"] = int(con.execute(
            "SELECT COUNT(*) FROM prop_lines WHERE sport=?", (sp,)).fetchone()[0])
        out["odds_hist_nba_date_range"] = con.execute(
            "SELECT MIN(commence_time), MAX(commence_time) FROM prop_lines WHERE sport=?", (sp,)).fetchone()
        out["odds_hist_nba_markets"] = con.execute(
            "SELECT market, COUNT(*) FROM prop_lines WHERE sport=? GROUP BY market", (sp,)).fetchall()
        out["odds_hist_note"] = ("Read-only audit only: odds_hist.db NBA prop_lines are main-line "
                                 "American odds (over_price range -400..1800), no alt-line 75-94c asks; "
                                 "cannot supply real-vig alt-line asks for F1/F2 ROI.")
        con.close()
    except Exception as e:
        out["odds_hist_error"] = repr(e)
    out["shadow_quotes_db_file_present"] = bool((ROOT / "research" / "strategy_lab" / "shadow_quotes.db").exists())
    out["shadow_sim_parquet_present"] = SHADOW_SIM.exists()
    out["maker_fill_simulator_present"] = MAKER_SIM.exists()
    if SHADOW_SIM.exists():
        try:
            sd = pd.read_parquet(SHADOW_SIM, columns=["sport", "slate_date", "series", "hit", "ask", "bid"])
            out["shadow_sim_rows"] = int(len(sd))
            out["shadow_sim_by_sport"] = sd["sport"].value_counts().to_dict()
            out["shadow_sim_nba_rows"] = int((sd["sport"] == "NBA").sum())
            out["shadow_sim_dates"] = int(sd["slate_date"].astype(str).nunique())
            out["shadow_note"] = ("FBQ-404 shadow_sim.parquet present (raw shadow_quotes.db offloaded); "
                                  "maker fill-conditional sim can be run via maker_fill_simulator.py. "
                                  "FBQ-611 makes no maker-ROI claim; maker fee shown only as sensitivity.")
        except Exception as e:
            out["shadow_sim_error"] = repr(e)
    return out


def audit_combos_h29():
    """Read-only real_kalshi_combos H29 cut audit; uses 1/fill_fair logic not needed here."""
    n_lines, n_with_legs, ratios = 0, 0, []
    with open(COMBOS_PATH, "r", encoding="utf-8") as fh:
        for line in fh:
            n_lines += 1
            try:
                d = json.loads(line)
            except Exception:
                continue
            legs = d.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            asks = []
            for lg in legs:
                if not isinstance(lg, dict):
                    continue
                a = lg.get("ask", lg.get("ask_at_build", lg.get("side_ask")))
                try:
                    a = float(a)
                    if 0 < a < 1:
                        asks.append(a)
                except Exception:
                    pass
            if len(asks) < 2:
                continue
            price = d.get("yes_price")
            try:
                price = float(price)
            except Exception:
                price = None
            if price is None:
                try:
                    price = float(d.get("cost")) / float(d.get("contracts"))
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            prod_ask = float(np.prod(asks))
            if prod_ask > 0:
                n_with_legs += 1
                ratios.append(price / prod_ask)
    return {
        "combo_jsonl_lines": int(n_lines),
        "combo_rows_with_leg_asks_and_price": int(n_with_legs),
        "price_over_prod_ask_median": float(np.median(ratios)) if ratios else None,
        "price_over_prod_ask_q25": float(np.quantile(ratios, 0.25)) if ratios else None,
        "price_over_prod_ask_q75": float(np.quantile(ratios, 0.75)) if ratios else None,
        "h29_cut_primary": H29_CUT,
        "h29_cut_ci95": H29_CI,
        "h29_source": "SLQ-028/FBQ-404 <25x posted-multiplier median 1.0854 (used for 2-6 leg combo RFQ proxy)",
    }


# ---------------------------------------------------------------------------
# Lean 50k-draw game-script simulator (only requested player-stat pairs)
# ---------------------------------------------------------------------------
GAMMA_LUT_CACHE = {}


def _gamma_unit_lut(alpha, n_grid=4097):
    key = (round(float(alpha), 6), int(n_grid))
    if key not in GAMMA_LUT_CACHE:
        r = 1.0 / max(float(alpha), 1e-4)
        u = np.linspace(1e-6, 1.0 - 1e-6, n_grid)
        v = sp_stats.gamma.ppf(u, a=r, scale=1.0 / r)
        GAMMA_LUT_CACHE[key] = (u, v.astype(np.float64))
    return GAMMA_LUT_CACHE[key]


def simulate_game_lean(players, game_ctx, params, requested, S, seed):
    rng = np.random.default_rng(seed)
    n_p = len(players)
    if n_p == 0 or not requested:
        return {}
    mu_m = float(game_ctx.get("exp_margin_home", params["hca"]))
    eps_m = sp_stats.t.rvs(df=params["margin_t_df"], loc=0.0,
                           scale=params["margin_t_scale"], size=S, random_state=rng)
    margin_home = mu_m + eps_m
    abs_margin = np.abs(margin_home)
    m_bkt = JSM._margin_bucket_idx(abs_margin)
    pace_base = float(game_ctx.get("pace_scale", 1.0))
    z_pace = rng.normal(0.0, params["sigma_pace"], size=S)
    pace_mult = np.clip(pace_base * np.exp(z_pace - 0.5 * params["sigma_pace"] ** 2), 0.80, 1.25)
    e_diff = params["slope_ediff_m"] * eps_m + rng.normal(0.0, params["sigma_ediff_resid"], size=S)
    e_sum = rng.normal(0.0, params["sigma_esum"], size=S)
    e_home = np.clip(0.5 * (e_sum + e_diff), -0.35, 0.35)
    e_away = np.clip(0.5 * (e_sum - e_diff), -0.35, 0.35)
    is_home = np.array([int(p["is_home"]) for p in players], dtype=np.int32)
    starter = np.array([int(p["starter"]) for p in players], dtype=np.int32)
    exp_min = np.array([float(p["exp_min"]) for p in players], dtype=np.float64)
    bm = params["blowout_mult"]
    b_tbl = np.ones((6, 2, 2), dtype=np.float64)
    for bi, bl in enumerate(JSM.MARGIN_BIN_LABELS):
        for s_i in (0, 1):
            for l_i in (0, 1):
                b_tbl[bi, s_i, l_i] = bm.get(f"{bl}_s{s_i}_l{l_i}", 1.0)
    player_leading = np.where(
        is_home[None, :] == 1,
        (margin_home[:, None] > 0).astype(np.int32),
        (margin_home[:, None] < 0).astype(np.int32),
    )
    blow_m = b_tbl[m_bkt[:, None], starter[None, :], player_leading]
    u_mix = rng.random((S, n_p))
    min_shock = np.ones((S, n_p), dtype=np.float64)
    for s_i in (0, 1):
        cols = np.where(starter == s_i)[0]
        if len(cols) == 0:
            continue
        cfg = params["min_mixture"][str(s_i)]
        is_short = u_mix[:, cols] < cfg["p_short"]
        short_draw = np.clip(rng.normal(cfg["short_mean"], cfg["short_std"], size=(S, len(cols))), 0.10, 0.65)
        norm_draw = np.clip(np.exp(rng.normal(cfg["norm_mu"], cfg["norm_sd"], size=(S, len(cols)))), 0.65, 1.75)
        raw = np.where(is_short, short_draw, norm_draw)
        min_shock[:, cols] = raw / max(cfg["mix_mean"], 0.5)
    sim_min = exp_min[None, :] * blow_m * min_shock
    for h_flag in (0, 1):
        cols = np.where(is_home == h_flag)[0]
        if len(cols) >= 6:
            target_sum = float(np.sum(exp_min[cols]))
            cur_sum = np.sum(sim_min[:, cols], axis=1, keepdims=True)
            scale = np.clip((target_sum / np.maximum(cur_sum, 1.0)) ** 0.55, 0.85, 1.18)
            sim_min[:, cols] *= scale
    sim_min = np.clip(sim_min, 0.0, 48.0)
    el = params["elasticities"]
    e_team_p = np.where(is_home[None, :] == 1, e_home[:, None], e_away[:, None])
    e_opp_p = np.where(is_home[None, :] == 1, e_away[:, None], e_home[:, None])
    # requested is list of (player_idx, stat)
    m = len(requested)
    C = np.eye(m, dtype=np.float64)
    sp = params["sp_corr"]
    tm = params["tm_corr"]
    for a in range(m):
        ia, sa = requested[a]
        for b in range(a + 1, m):
            ib, sb = requested[b]
            if ia == ib:
                r = sp.get(f"{sa}_{sb}", sp.get(f"{sb}_{sa}", 0.0))
            elif players[ia]["team"] == players[ib]["team"]:
                r = tm.get(f"{sa}_{sb}", 0.0)
            else:
                r = 0.0
            r = float(np.clip(r, -0.95, 0.99))
            C[a, b] = C[b, a] = r
    C = JSM._nearest_psd(C)
    L = np.linalg.cholesky(C)
    Z = rng.standard_normal((S, m)) @ L.T
    U = ndtr(Z)
    U = np.clip(U, 1e-6, 1.0 - 1e-6)
    out = {}
    for a, (i, stat) in enumerate(requested):
        base_pm = float(players[i][f"exp_{stat}_pm"])
        if stat in ("pts", "tpm", "ast"):
            eff_m = np.exp(el[f"beta_{stat}_eteam"] * e_team_p[:, i])
        else:
            eff_m = np.exp(el["beta_reb_eteam"] * e_team_p[:, i] + el["beta_reb_eopp"] * e_opp_p[:, i])
        mu = np.maximum(sim_min[:, i] * base_pm * pace_mult * eff_m, 1e-4)
        alpha = float(params["alpha_cond"][stat])
        ug, vg = _gamma_unit_lut(alpha)
        gamma_unit = np.interp(U[:, a], ug, vg)
        lam = np.maximum(mu * gamma_unit, 1e-6)
        counts = rng.poisson(lam).astype(np.int32)
        out[(i, stat)] = (counts, lam.astype(np.float32))
    return out


def anchor_hits_side(counts, latent, p, side="yes"):
    S = len(counts)
    p = float(np.clip(p, 1e-6, 1.0 - 1e-6))
    score = counts.astype(np.float64) + 1e-4 * np.argsort(np.argsort(latent)) / float(S)
    if side == "no":
        score = -score
    n_hits = int(round(p * S))
    n_hits = max(1, min(S - 1, n_hits))
    order = np.argsort(score)
    hits = np.zeros(S, dtype=bool)
    hits[order[-n_hits:]] = True
    return hits


# ---------------------------------------------------------------------------
# Ticket construction + fold simulation/evaluation
# ---------------------------------------------------------------------------
def build_candidate_tickets(legs_df, fold_name, max_sel=6, max_per_k=2):
    """Deterministically sample same-game + cross-game/mixed candidate tickets per band."""
    tickets = []
    selected = set()
    legs_df = legs_df.reset_index(drop=True)
    for bname in BAND_LIST:
        sub = legs_df[legs_df["band"] == bname]
        if len(sub) == 0:
            continue
        # selected legs per game
        by_game = {}
        for gid, g in sub.groupby("gid", sort=True):
            idx = g.index.to_numpy()
            seed = int(hashlib.md5(f"{fold_name}|{bname}|{gid}".encode()).hexdigest()[:8], 16)
            rng = np.random.default_rng(SEED + seed)
            n_sel = min(max_sel, len(idx))
            pick = rng.choice(idx, size=n_sel, replace=False) if n_sel < len(idx) else idx
            pick = list(np.sort(pick))
            by_game[gid] = pick
            selected.update(pick)
        # same-game combos
        for gid, pick in by_game.items():
            n = len(pick)
            if n < 2:
                continue
            date = str(legs_df.at[pick[0], "date"])
            rng = np.random.default_rng(SEED + int(hashlib.md5(
                f"{fold_name}|{bname}|{gid}|sg".encode()).hexdigest()[:8], 16))
            for k in range(2, min(6, n) + 1):
                combos = list(itertools.combinations(pick, k))
                if len(combos) > max_per_k:
                    ci = rng.choice(len(combos), size=max_per_k, replace=False)
                    combos = [combos[int(i)] for i in sorted(ci)]
                for cb in combos:
                    tickets.append({
                        "fold": fold_name, "date": date, "band": bname,
                        "kind": "same_game", "leg_idx": list(cb),
                        "n_legs": len(cb), "gids": [gid],
                    })
        # cross-game / mixed per date
        date_groups = defaultdict(list)
        for gid, pick in by_game.items():
            date = str(legs_df.at[pick[0], "date"])
            date_groups[date].append(gid)
        for date, glist in date_groups.items():
            if len(glist) < 2:
                continue
            rng = np.random.default_rng(SEED + int(hashlib.md5(
                f"{fold_name}|{bname}|{date}|xg".encode()).hexdigest()[:8], 16))
            # 1 leg per game cross tickets
            for _ in range(4):
                k = int(rng.integers(2, min(6, len(glist)) + 1))
                gs = list(rng.choice(glist, size=k, replace=False))
                lg = [int(rng.choice(by_game[g])) for g in gs]
                tickets.append({
                    "fold": fold_name, "date": date, "band": bname,
                    "kind": "cross_game", "leg_idx": lg, "n_legs": len(lg), "gids": gs,
                })
            # mixed: heavy game contributes 2 legs + others 1
            for _ in range(2):
                heavy_candidates = [g for g in glist if len(by_game[g]) >= 2]
                if not heavy_candidates:
                    continue
                heavy = str(rng.choice(heavy_candidates))
                others = [g for g in glist if g != heavy]
                if not others:
                    continue
                n_other = int(rng.integers(1, min(4, len(others)) + 1))
                oth = list(rng.choice(others, size=n_other, replace=False))
                h2 = list(rng.choice(by_game[heavy], size=2, replace=False))
                lg = [int(x) for x in h2] + [int(rng.choice(by_game[g])) for g in oth]
                if len(lg) > 6:
                    lg = lg[:6]
                tickets.append({
                    "fold": fold_name, "date": date, "band": bname,
                    "kind": "mixed", "leg_idx": lg, "n_legs": len(lg),
                    "gids": [heavy] + oth,
                })
    return tickets, selected


def build_hist_context():
    pf = pd.read_pickle(NBA_PF)
    tg = pd.read_pickle(NBA_TG)
    pf_hist = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    pfx = JSM.compute_lag1_player_expectations(pf_hist)
    pfx["gid_s"] = pfx["gid"].astype(str)
    pfx["pid_s"] = pfx["pid"].astype(str)
    tg_hist = tg[tg["season"].isin([2023, 2024, 2025])].copy()
    tg_exp = JSM.compute_lag1_team_expectations(tg_hist)
    tg_exp["gid_s"] = tg_exp["gid"].astype(str)
    return pf, tg, pfx, tg_exp


def fit_params_for_train(pf, tg, seasons):
    tr_pf = pf[pf["season"].isin(seasons)].copy()
    tr_tg = tg[tg["season"].isin(seasons)].copy()
    return JSM.fit_gamescript_params(tr_pf, tr_tg)


def hist_game_players_and_margin(gid, pfx, tg_exp, params):
    g = pfx[pfx["gid_s"] == gid]
    players = []
    pidx = {}
    for r in g.to_dict("records"):
        pid = str(r["pid_s"])
        pidx[pid] = len(players)
        players.append({
            "pid": pid,
            "team": str(r["team"]),
            "is_home": int(r["home"]),
            "starter": int(r["starter"]),
            "exp_min": float(r["exp_min"]),
            "exp_pts_pm": float(r["exp_pts_pm"]),
            "exp_reb_pm": float(r["exp_reb_pm"]),
            "exp_ast_pm": float(r["exp_ast_pm"]),
            "exp_tpm_pm": float(r["exp_tpm_pm"]),
        })
    exp_m = float(params["hca"])
    gg = tg_exp[tg_exp["gid_s"] == gid]
    if len(gg):
        h = gg[gg["home"] == 1]
        a = gg[gg["home"] == 0]
        if len(h) and len(a):
            exp_m = float(params["hca"] + 0.85 * (h["exp_net_rtg"].iloc[0] - a["exp_net_rtg"].iloc[0]))
    return players, pidx, {"exp_margin_home": exp_m}


def f3_game_players(gdf, gid, game_meta, box_by_p, params):
    meta = game_meta.get(gid, {})
    date = str(gdf["date"].iloc[0])
    home_team = meta.get("home_team")
    exp_margin = meta.get("exp_margin_home")
    if exp_margin is None or not np.isfinite(exp_margin):
        exp_margin = float(params["hca"])
    role_rates = {"pts": {1: 0.50, 0: 0.42}, "reb": {1: 0.19, 0: 0.18},
                  "ast": {1: 0.11, 0: 0.09}, "tpm": {1: 0.055, 0: 0.048}}
    p_rows = gdf.groupby("player_key", sort=True).first().reset_index()
    proj_map = gdf.groupby("player_key")["proj_minutes"].median().to_dict()
    team_map = gdf.groupby("player_key")["team"].first().to_dict()
    players = []
    pidx = {}
    for pr in p_rows.to_dict("records"):
        pk = str(pr["player_key"])
        proj_m = proj_map.get(pk, np.nan)
        proj_m = float(proj_m) if pd.notna(proj_m) and float(proj_m) > 4 else 24.0
        hist = [r for r in box_by_p.get(pk, []) if r["slate_date_et"] < date]
        n_h = len(hist)
        starter = 1 if (n_h > 0 and np.mean([r["starter"] for r in hist[-5:]]) >= 0.5) or \
                         (n_h == 0 and proj_m >= 26.0) else 0
        tot_min = sum(r["min"] for r in hist)
        prior_min = 6.0 * (30.0 if starter else 18.0)
        rates = {}
        for s in STATS:
            tot_s = sum(r[s] for r in hist)
            pr_r = role_rates[s][starter]
            rates[s] = float(np.clip((tot_s + prior_min * pr_r) / max(tot_min + prior_min, 1.0), 0.002, 2.0))
        team = canon_team(team_map.get(pk, pr.get("team")))
        pidx[pk] = len(players)
        players.append({
            "pid": pk, "team": team,
            "is_home": 1 if team == home_team else 0,
            "starter": starter,
            "exp_min": float(np.clip(proj_m, 5.0, 42.0)),
            "exp_pts_pm": rates["pts"], "exp_reb_pm": rates["reb"],
            "exp_ast_pm": rates["ast"], "exp_tpm_pm": rates["tpm"],
        })
    return players, pidx, {"exp_margin_home": float(exp_margin)}


STATS = ("pts", "reb", "ast", "tpm")


def packed_from_bool(hits):
    return np.packbits(np.asarray(hits, dtype=bool), bitorder="little")


def packed_bitcount(packed):
    arr = np.asarray(packed, dtype=np.uint8)
    return int(POPCOUNT[arr].sum())


def poisson_binomial_p0_p1(p_arr):
    p = np.asarray(p_arr, float)
    n = len(p)
    if n == 0:
        return 1.0, 0.0, 0.0
    pref = np.ones(n + 1, float)
    suff = np.ones(n + 1, float)
    for i in range(n):
        pref[i + 1] = pref[i] * p[i]
    for i in range(n - 1, -1, -1):
        suff[i] = suff[i + 1] * p[i]
    p0 = pref[n]
    p1 = 0.0
    for j in range(n):
        p1 += (1.0 - p[j]) * pref[j] * suff[j + 1]
    return float(p0), float(p1), float(max(0.0, 1.0 - p0 - p1))


def pb_tail(probs, k):
    probs = np.asarray(probs, float)
    n = len(probs)
    if n == 0:
        return 0.0
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    dp = np.zeros(n + 1, float)
    dp[0] = 1.0
    cur = 0
    for p in probs:
        p = float(np.clip(p, 0.0, 1.0))
        cur += 1
        for j in range(cur, 0, -1):
            dp[j] = dp[j] * (1.0 - p) + dp[j - 1] * p
        dp[0] *= (1.0 - p)
    return float(dp[k:].sum())


def eval_metrics(p, y, n_dates, n_games=None):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    if len(p) == 0:
        return {"n": 0}
    return {
        "n": int(len(p)), "n_dates": int(n_dates),
        "n_games": int(n_games) if n_games is not None else None,
        "mean_p": float(p.mean()), "emp_rate": float(y.mean()),
        "bias_pp": float((p.mean() - y.mean()) * 100.0),
        "brier": float(brier(p, y).mean()),
        "logloss": float(logloss(p, y).mean()),
        "ece10": ece_bins(p, y, 10),
    }


def simulate_fold(fold_name, panel, test_legs, params, ctx, S):
    test_legs = test_legs.reset_index(drop=True).copy()
    test_legs["leg_id"] = np.arange(len(test_legs))
    tickets, selected = build_candidate_tickets(test_legs, fold_name)
    if SMOKE:
        gids_keep = sorted(test_legs["gid"].astype(str).unique().tolist())[:8]
        test_legs = test_legs[test_legs["gid"].astype(str).isin(gids_keep)].reset_index(drop=True)
        test_legs["leg_id"] = np.arange(len(test_legs))
        tickets, selected = build_candidate_tickets(test_legs, fold_name)
    log(f"  {fold_name}: candidate legs_band={len(test_legs)} selected={len(selected)} tickets={len(tickets)}")
    if len(tickets) == 0:
        return {"fold": fold_name, "panel": panel, "n_tickets": 0, "formal": [], "status": "no_tickets"}

    # group selected legs by gid
    by_gid = defaultdict(list)
    for idx in sorted(selected):
        by_gid[str(test_legs.at[idx, "gid"])].append(int(idx))
    leg_info = {}
    leg_packed = {"mkt": {}, "model": {}, "raw": {}}
    for gid, idxs in by_gid.items():
        gdf = test_legs.loc[idxs]
        if panel == "hist":
            players, pidx_map, game_ctx = hist_game_players_and_margin(
                gid, ctx["pfx"], ctx["tg_exp"], params)
            gdf_all = ctx["pfx"][ctx["pfx"]["gid_s"] == gid]
            # include all players in game: players built from pfx rows
        else:
            players, pidx_map, game_ctx = f3_game_players(
                gdf, gid, ctx["game_meta"], ctx["box_by_p"], params)
        if len(players) < 2:
            continue
        req_pairs = []
        req_map = {}
        leg_pair = {}
        for idx in idxs:
            row = test_legs.loc[idx]
            pid = str(row["pid"]) if panel == "hist" else str(row["player_key"])
            if pid not in pidx_map:
                # fallback for F3: add player row
                continue
            stat = str(row["stat"])
            pi = pidx_map[pid]
            pair = (pi, stat)
            if pair not in req_map:
                req_map[pair] = len(req_pairs)
                req_pairs.append(pair)
            leg_pair[idx] = pair
        if not req_pairs:
            continue
        seed = int(hashlib.md5(f"{fold_name}|{gid}".encode()).hexdigest()[:8], 16)
        sim = simulate_game_lean(players, game_ctx, params, req_pairs, S, SEED + seed)
        valid_s = np.packbits(np.ones(S, dtype=bool), bitorder="little")
        for idx in idxs:
            row = test_legs.loc[idx]
            pair = leg_pair.get(idx)
            if pair is None or pair not in sim:
                continue
            counts, latent = sim[pair]
            stat = pair[1]
            line = float(row["line"])
            p_mkt = float(np.clip(row["p_mkt"], 1e-4, 1.0 - 1e-4))
            if panel == "hist":
                pid = str(row["pid"])
                pi = pidx_map[pid]
                p_obj = players[pi]
                mu = max(p_obj["exp_min"] * p_obj[f"exp_{stat}_pm"], 1e-6)
                p_nb = JSM.indep_nb_prob(mu, params["alpha_uncond"][stat], line)
                p_model = float(np.clip(p_nb, 1e-4, 1.0 - 1e-4))
            else:
                pm = row["p_model_served"]
                p_model = float(np.clip(pm, 1e-4, 1.0 - 1e-4)) if pd.notna(pm) and np.isfinite(pm) else p_mkt
                p_nb = None
            p_mc = float(np.clip(np.mean(counts > line), 1e-4, 1.0 - 1e-4))
            hit_mkt = anchor_hits_side(counts, latent, p_mkt, "yes")
            hit_model = anchor_hits_side(counts, latent, p_model, "yes")
            hit_raw = counts > line
            leg_info[idx] = {
                "p_mkt": p_mkt, "p_model": p_model, "p_nb": p_nb, "p_mc": p_mc,
                "hit_actual": int(row["hit"]),
                "ask": float(row["ask"]) if pd.notna(row["ask"]) and np.isfinite(row["ask"]) else None,
                "bid": float(row["bid"]) if "bid" in row and pd.notna(row["bid"]) and np.isfinite(row["bid"]) else None,
                "mid": float(row["mid"]) if pd.notna(row["mid"]) and np.isfinite(row["mid"]) else p_mkt,
                "line": line, "stat": stat, "player_key": str(row["player_key"]) if "player_key" in row else str(row["pid"]),
            }
            leg_packed["mkt"][idx] = packed_from_bool(hit_mkt)
            leg_packed["model"][idx] = packed_from_bool(hit_model)
            leg_packed["raw"][idx] = packed_from_bool(hit_raw)
        del sim
        gc.collect()

    valid_packed = np.packbits(np.ones(S, dtype=bool), bitorder="little")
    # Compute ticket-level stats
    ticket_rows = []
    bust_packed = []
    for ti, t in enumerate(tickets):
        lids = [int(x) for x in t["leg_idx"]]
        if any(l not in leg_info for l in lids):
            continue
        p_mkt_arr = np.array([leg_info[l]["p_mkt"] for l in lids], float)
        p_mod_arr = np.array([leg_info[l]["p_model"] for l in lids], float)
        actual = np.array([leg_info[l]["hit_actual"] for l in lids], int)
        p_indep_mkt = float(np.prod(p_mkt_arr))
        p_indep_model = float(np.prod(p_mod_arr))
        hits_m = [leg_packed["mkt"][l] for l in lids]
        hits_d = [leg_packed["model"][l] for l in lids]
        hits_r = [leg_packed["raw"][l] for l in lids]
        and_m = np.bitwise_and.reduce(hits_m)
        and_d = np.bitwise_and.reduce(hits_d)
        and_r = np.bitwise_and.reduce(hits_r)
        p_joint_mkt = packed_bitcount(and_m) / float(S)
        p_joint_model = packed_bitcount(and_d) / float(S)
        p_joint_raw = packed_bitcount(and_r) / float(S)
        # co-bust mask (>=2 misses) from packed hits
        or_one = np.zeros_like(valid_packed)
        for j, hj in enumerate(hits_m):
            not_hj = np.bitwise_xor(hj, valid_packed)
            if len(hits_m) == 1:
                all_except = valid_packed
            else:
                all_except = np.bitwise_and.reduce([hits_m[k] for k in range(len(hits_m)) if k != j])
            or_one |= (all_except & not_hj)
        two_plus = np.bitwise_xor(valid_packed, np.bitwise_or(and_m, or_one))
        p2_joint_mkt = packed_bitcount(two_plus) / float(S)
        bust_m = np.bitwise_xor(valid_packed, and_m)
        p2_i_mkt = poisson_binomial_p0_p1(p_mkt_arr)[2]
        p2_i_mod = poisson_binomial_p0_p1(p_mod_arr)[2]
        y_joint = 1 if int(actual.sum()) == len(actual) else 0
        y_2miss = 1 if int((1 - actual).sum()) >= 2 else 0
        asks = []
        for l in lids:
            a = leg_info[l]["ask"]
            if a is not None:
                asks.append(float(a))
        has_ask = (len(asks) == len(lids)) and len(asks) > 0
        prod_ask = float(np.prod(asks)) if has_ask else None
        q_rfq = None
        fee = None
        cost = None
        if has_ask:
            q_rfq = float(np.clip(prod_ask * H29_CUT, 0.01, 0.99))
            fee = float(kalshi_fee_ceil(q_rfq))
            cost = float(q_rfq + fee)
        ratio_mkt = p_joint_mkt / max(p_indep_mkt, 1e-12)
        ratio_model = p_joint_model / max(p_indep_model, 1e-12)
        gids_unique = sorted(set(str(test_legs.at[l, "gid"]) for l in lids))
        game_counts = Counter(str(test_legs.at[l, "gid"]) for l in lids)
        max_game_count = max(game_counts.values()) if game_counts else 0
        ticket_rows.append({
            "ticket_id": ti, "fold": fold_name, "date": t["date"], "band": t["band"],
            "kind": t["kind"], "n_legs": len(lids),
            "gid_primary": gids_unique[0] if gids_unique else "",
            "max_game_count": int(max_game_count),
            "p_indep_mkt": p_indep_mkt, "p_indep_model": p_indep_model,
            "p_joint_mkt": p_joint_mkt, "p_joint_model": p_joint_model,
            "p_joint_raw": p_joint_raw, "p2_indep_mkt": p2_i_mkt,
            "p2_indep_model": p2_i_mod, "p2_joint_mkt": p2_joint_mkt,
            "ratio_mkt": ratio_mkt, "ratio_model": ratio_model,
            "y_joint": y_joint, "y_2miss": y_2miss,
            "prod_ask": prod_ask, "q_rfq": q_rfq, "fee": fee, "cost": cost,
            "has_ask": has_ask,
        })
        bust_packed.append(bust_m)
    if not ticket_rows:
        return {"fold": fold_name, "panel": panel, "n_tickets": 0, "formal": [], "status": "no_sim_tickets"}
    tdf = pd.DataFrame(ticket_rows)
    # Control masks
    A_mask = np.ones(len(tdf), dtype=bool)
    B_mask = (tdf["max_game_count"].to_numpy() <= 1)
    C_mask = np.zeros(len(tdf), dtype=bool)
    # Slate cap greedy per date
    for date, idx in tdf.groupby("date", sort=True).groups.items():
        idx = list(idx)
        cand = [i for i in idx if tdf.at[i, "ratio_mkt"] >= TAU_PRIMARY]
        if not cand:
            continue
        # unpack bust for date candidate tickets once
        bmat = {i: np.unpackbits(bust_packed[i], bitorder="little")[:S].astype(np.uint8) for i in cand}
        counts = np.zeros(S, dtype=np.uint16)
        for i in cand:
            counts += bmat[i]
        cur = cand
        while len(cur) > 0:
            m = len(cur)
            kthr = int(math.ceil(0.5 * m))
            p_wipe = float(np.mean(counts >= kthr))
            if p_wipe <= SLATE_CAP_PRIMARY:
                break
            wipe_mask = counts >= kthr
            contrib = np.array([int(bmat[i][wipe_mask].sum()) for i in cur])
            rem = cur[int(np.argmax(contrib))]
            cur.remove(rem)
            counts = counts - bmat[rem]
        for i in cur:
            C_mask[i] = True
    tdf["ctrl_A"] = A_mask
    tdf["ctrl_B"] = B_mask
    tdf["ctrl_C"] = C_mask
    tdf["control_set"] = "A"
    tdf.loc[tdf["ctrl_B"], "control_set"] += "_B" if False else ""
    # save light ticket arrays in memory only for evaluation
    # Evaluation of ticket calibration by control/band_group
    groups = {
        "all": np.ones(len(tdf), dtype=bool),
        "high": tdf["band"].isin(list(HIGH_BANDS)).to_numpy(),
        "75_85": (tdf["band"] == "75_85").to_numpy(),
        "85_94": (tdf["band"] == "85_94").to_numpy(),
        "35_70": (tdf["band"] == "35_70").to_numpy(),
    }
    ctrl_masks = {"A": A_mask, "B": B_mask, "C": C_mask}
    models = [("indep_model", "p_indep_model"), ("b1_market", "p_indep_mkt"),
              ("joint_mkt", "p_joint_mkt"), ("joint_model", "p_joint_model"),
              ("joint_raw", "p_joint_raw")]
    p2_models = [("indep_model", "p2_indep_model"), ("b1_market", "p2_indep_mkt"),
                 ("joint_mkt", "p2_joint_mkt")]
    ticket_metrics = {}
    for cname, cm in ctrl_masks.items():
        for gname, gm in groups.items():
            mask = cm & gm
            n_dates = int(tdf.loc[mask, "date"].nunique()) if mask.any() else 0
            entry = {"n_tickets": int(mask.sum()), "n_dates": n_dates,
                     "joint_hit": {}, "co_bust": {}}
            if mask.any():
                y = tdf.loc[mask, "y_joint"].to_numpy()
                y2 = tdf.loc[mask, "y_2miss"].to_numpy()
                for mname, col in models:
                    entry["joint_hit"][mname] = eval_metrics(
                        tdf.loc[mask, col].to_numpy(), y, n_dates,
                        int(tdf.loc[mask, "gid_primary"].nunique()))
                for mname, col in p2_models:
                    entry["co_bust"][mname] = eval_metrics(
                        tdf.loc[mask, col].to_numpy(), y2, n_dates,
                        int(tdf.loc[mask, "gid_primary"].nunique()))
            ticket_metrics[f"{cname}|{gname}"] = entry

    formal = []
    def add_formal(family, comparison, metric, delta_vals, clusters, extra=None):
        if len(delta_vals) == 0:
            return
        st = boot_mean_ci(delta_vals, clusters, B=B_BOOT,
                          seed=SEED + len(formal) + int(hashlib.md5(f"{family}|{comparison}|{metric}".encode()).hexdigest()[:6], 16))
        rec = {
            "id": f"{fold_name}|{family}|{comparison}|{metric}",
            "family": family, "fold": fold_name, "panel": panel,
            "comparison": comparison, "metric": metric,
            "n": st["n"], "n_dates": st["n_dates"],
            "delta": st["mean"], "ci_date": st["ci_date"], "p_raw": st["p_raw"],
        }
        if extra:
            rec.update(extra)
        formal.append(rec)

    # Paired pricing tests on all tickets and on C-accepted tickets
    for sel_name, sel_mask in [("ALL", A_mask), ("C", C_mask)]:
        if not sel_mask.any():
            continue
        dates = tdf.loc[sel_mask, "date"].astype(str).to_numpy()
        y = tdf.loc[sel_mask, "y_joint"].to_numpy(float)
        y2 = tdf.loc[sel_mask, "y_2miss"].to_numpy(float)
        for base_name, base_col in [("indep_model", "p_indep_model"), ("b1_market", "p_indep_mkt")]:
            for metric, fn in [("joint_brier", brier), ("joint_logloss", logloss)]:
                dv = (fn(tdf.loc[sel_mask, "p_joint_mkt"].to_numpy(), y) -
                      fn(tdf.loc[sel_mask, base_col].to_numpy(), y))
                add_formal("pricing", f"{sel_name}_joint_vs_{base_name}", metric, dv, dates,
                           {"higher_is_better": False})
        for base_name, base_col in [("indep_model", "p2_indep_model"), ("b1_market", "p2_indep_mkt")]:
            for metric, fn in [("co_bust_brier", brier), ("co_bust_logloss", logloss)]:
                dv = (fn(tdf.loc[sel_mask, "p2_joint_mkt"].to_numpy(), y2) -
                      fn(tdf.loc[sel_mask, base_col].to_numpy(), y2))
                add_formal("pricing", f"{sel_name}_joint_vs_{base_name}", metric, dv, dates,
                           {"higher_is_better": False})

    # Slate-level wipeout evaluation per control
    slate_rows = []
    for cname, cm in ctrl_masks.items():
        sub = tdf.loc[cm].copy()
        if len(sub) == 0:
            continue
        # map global index to bust packed
        sub_indices = np.where(cm)[0]
        by_date = defaultdict(list)
        for local_i, global_i in enumerate(sub_indices):
            by_date[str(tdf.at[global_i, "date"])].append((global_i, local_i))
        for date, pairs in sorted(by_date.items()):
            m = len(pairs)
            kthr = int(math.ceil(0.5 * m))
            gidx = [p[0] for p in pairs]
            lidx = [p[1] for p in pairs]
            ybust = 1 - sub.iloc[lidx]["y_joint"].to_numpy()
            actual_wipe = 1 if int(ybust.sum()) >= kthr else 0
            actual_bust_frac = float(ybust.mean())
            p_b_i_mod = 1.0 - sub.iloc[lidx]["p_indep_model"].to_numpy()
            p_b_b1 = 1.0 - sub.iloc[lidx]["p_indep_mkt"].to_numpy()
            pred_wipe_mod = pb_tail(p_b_i_mod, kthr)
            pred_wipe_b1 = pb_tail(p_b_b1, kthr)
            # joint sim wipeout from bust packed
            counts = np.zeros(S, dtype=np.uint16)
            for gi in gidx:
                counts += np.unpackbits(bust_packed[gi], bitorder="little")[:S].astype(np.uint8)
            pred_wipe_joint = float(np.mean(counts >= kthr))
            pred_bust_frac_joint = float(np.mean([1.0 - sub.iloc[lidx]["p_joint_mkt"].to_numpy()]))
            slate_rows.append({
                "fold": fold_name, "control": cname, "date": date, "n_tickets": m,
                "actual_wipe": actual_wipe, "actual_bust_frac": actual_bust_frac,
                "pred_wipe_indep_model": pred_wipe_mod,
                "pred_wipe_b1_market": pred_wipe_b1,
                "pred_wipe_joint_mkt": pred_wipe_joint,
                "pred_bust_frac_indep_model": float(p_b_i_mod.mean()),
                "pred_bust_frac_b1_market": float(p_b_b1.mean()),
                "pred_bust_frac_joint_mkt": pred_bust_frac_joint,
            })
    sdf = pd.DataFrame(slate_rows)
    slate_metrics = {}
    if len(sdf):
        for cname, g in sdf.groupby("control"):
            n_d = int(len(g))
            ent = {
                "n_dates": n_d,
                "actual_wipe_freq": float(g["actual_wipe"].mean()),
                "actual_bust_frac_mean": float(g["actual_bust_frac"].mean()),
                "actual_worst_bust_frac": float(g["actual_bust_frac"].max()),
                "pred_wipe_mean_indep_model": float(g["pred_wipe_indep_model"].mean()),
                "pred_wipe_mean_b1_market": float(g["pred_wipe_b1_market"].mean()),
                "pred_wipe_mean_joint_mkt": float(g["pred_wipe_joint_mkt"].mean()),
                "brier_wipe_indep_model": float(brier(g["pred_wipe_indep_model"], g["actual_wipe"]).mean()),
                "brier_wipe_b1_market": float(brier(g["pred_wipe_b1_market"], g["actual_wipe"]).mean()),
                "brier_wipe_joint_mkt": float(brier(g["pred_wipe_joint_mkt"], g["actual_wipe"]).mean()),
                "brier_bust_frac_indep_model": float(np.mean((g["pred_bust_frac_indep_model"] - g["actual_bust_frac"]) ** 2)),
                "brier_bust_frac_b1_market": float(np.mean((g["pred_bust_frac_b1_market"] - g["actual_bust_frac"]) ** 2)),
                "brier_bust_frac_joint_mkt": float(np.mean((g["pred_bust_frac_joint_mkt"] - g["actual_bust_frac"]) ** 2)),
            }
            slate_metrics[cname] = ent
        # Paired slate tests C vs A/B on actual wipeout freq and bust fraction (same dates)
        for cmp_ctrl in ["A", "B"]:
            ga = sdf[sdf["control"] == cmp_ctrl].set_index("date")
            gc_ = sdf[sdf["control"] == "C"].set_index("date")
            common = sorted(set(ga.index) & set(gc_.index))
            if len(common) >= 2:
                dc = (gc_.loc[common, "actual_wipe"] - ga.loc[common, "actual_wipe"]).to_numpy(float)
                add_formal("slate", f"C_vs_{cmp_ctrl}", "actual_wipeout_freq_delta", dc,
                           np.array(common), {"higher_is_better": False})
                db = (gc_.loc[common, "actual_bust_frac"] - ga.loc[common, "actual_bust_frac"]).to_numpy(float)
                add_formal("slate", f"C_vs_{cmp_ctrl}", "actual_bust_frac_delta", db,
                           np.array(common), {"higher_is_better": False})
                # paired Brier on deployed slate predictions: C joint vs baseline B1 market
                bl_c = brier(gc_.loc[common, "pred_wipe_joint_mkt"].to_numpy(),
                             gc_.loc[common, "actual_wipe"].to_numpy())
                bl_a = brier(ga.loc[common, "pred_wipe_b1_market"].to_numpy(),
                             ga.loc[common, "actual_wipe"].to_numpy())
                add_formal("slate", f"C_vs_{cmp_ctrl}", "wipeout_brier_C_joint_minus_base_b1",
                           bl_c - bl_a, np.array(common), {"higher_is_better": False})
                add_formal("slate", f"C_vs_{cmp_ctrl}", "wipeout_brier_C_joint_minus_base_indep",
                           bl_c - brier(ga.loc[common, "pred_wipe_indep_model"].to_numpy(),
                                        ga.loc[common, "actual_wipe"].to_numpy()),
                           np.array(common), {"higher_is_better": False})

    # ROI on F3 real Kalshi asks
    roi_out = {}
    if panel == "f3":
        for cname, cm in ctrl_masks.items():
            for gname, gm in groups.items():
                if gname not in ("all", "high"):
                    continue
                mask = cm & gm & tdf["has_ask"].to_numpy() & tdf["cost"].notna().to_numpy()
                if not mask.any():
                    continue
                sub = tdf.loc[mask]
                dates = sub["date"].astype(str).to_numpy()
                profit = sub["y_joint"].to_numpy(float) - sub["cost"].to_numpy(float)
                cost = sub["cost"].to_numpy(float)
                st_all = boot_roi_ci(profit, cost, dates, B=B_BOOT, seed=SEED + 701)
                # edge selected: C uses joint p; A/B use own market/model p
                if cname == "C":
                    p_sel = sub["p_joint_mkt"].to_numpy()
                elif cname == "A":
                    p_sel = sub["p_indep_mkt"].to_numpy()
                else:
                    p_sel = sub["p_indep_mkt"].to_numpy()
                sel = (p_sel > cost + 1e-12) & (cost < 1.0)
                st_edge = boot_roi_ci(profit[sel], cost[sel], dates[sel], B=B_BOOT, seed=SEED + 702)
                roi_out[f"{cname}|{gname}"] = {
                    "all_accepted": st_all, "edge_selected": {
                        **st_edge, "n_selected": int(sel.sum()),
                        "selection_rate": float(sel.mean()),
                    },
                }
                if cname == "C":
                    for tag, st in [("all", st_all), ("edge", st_edge)]:
                        rec = {
                            "id": f"{fold_name}|roi|C_{tag}|all",
                            "family": "F3_ROI", "fold": fold_name, "panel": panel,
                            "comparison": f"ROI_C_{tag}", "metric": "roi_taker_H29",
                            "n": st["n"], "n_dates": st["n_dates"],
                            "delta": st["roi"], "ci_date": st["ci_date"],
                            "p_raw": st["p_raw"], "p_raw_one": st["p_raw_one"],
                            "profit_sum": st.get("profit_sum"), "cost_sum": st.get("cost_sum"),
                            "higher_is_better": True,
                        }
                        formal.append(rec)

    return {
        "fold": fold_name, "panel": panel,
        "n_games_simulated": int(len(by_gid)),
        "n_legs_selected": int(len(leg_info)),
        "n_tickets": int(len(tdf)),
        "n_tickets_A": int(A_mask.sum()), "n_tickets_B": int(B_mask.sum()),
        "n_tickets_C": int(C_mask.sum()),
        "ticket_metrics": ticket_metrics,
        "slate_metrics": slate_metrics,
        "roi": roi_out,
        "formal": formal,
        "status": "ok",
    }


def incident_mia_bos_replay(params, box_by_p, spread_map, S):
    """Replay the 12 Dec-25 MIA@BOS tickets with the joint simulator (post-mortem)."""
    files = sorted(glob.glob(RECEIPT_GLOB))
    tickets = []
    all_mia_legs = {}
    for f in files:
        try:
            d = json.load(open(f, "r", encoding="utf-8"))
        except Exception:
            continue
        if "legs" not in d:
            continue
        legs = d.get("legs", [])
        mia = []
        for l in legs:
            tk = str(l.get("ticker", ""))
            if "26DEC25MIABOS" in tk:
                mia.append(l)
                if tk not in all_mia_legs:
                    all_mia_legs[tk] = l
        missed_on_ticket = [str(l.get("ticker", "")) for l in mia if str(l.get("ticker", "")) in set(MISSED_DEC25)]
        tickets.append({
            "file_stem": os.path.splitext(os.path.basename(f))[0],
            "ticket_id": d.get("ticket_id"),
            "target_multiple": d.get("target_multiple"),
            "n_legs": len(legs),
            "n_mia_bos_legs": len(mia),
            "mia_bos_legs": [str(l.get("ticker", "")) for l in mia],
            "n_missed_mia_bos_legs": len(missed_on_ticket),
            "busted_by_mia_bos": len(missed_on_ticket) > 0,
            "model_p": d.get("model_p"),
            "side_ask": d.get("side_ask"),
            "prod_model_p_mia": float(np.prod([float(l.get("model_p") or 0.0) for l in mia])) if mia else None,
            "prod_ask_mia": float(np.prod([float(l.get("side_ask") or 0.0) for l in mia])) if mia else None,
        })
    # load Dec-25 pregame quotes for MIA@BOS receipt tickers
    tickers = set(all_mia_legs.keys())
    snaps = sorted(glob.glob(str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_20261225*.parquet")))
    latest = {}
    for p in snaps:
        try:
            df = pd.read_parquet(p, columns=["ticker", "side", "ask", "bid", "mid", "model_p",
                                             "minutes_to_tip", "pregame", "player", "team",
                                             "line", "event_ticker", "game_start_utc", "proj_minutes"])
        except Exception:
            continue
        df = df[df["ticker"].isin(tickers) & (df["pregame"] == True) &
                df["minutes_to_tip"].notna() & (df["minutes_to_tip"] >= 0)]
        for row in df.to_dict("records"):
            key = (row["ticker"], str(row["side"]).lower())
            if key not in latest or row["minutes_to_tip"] < latest[key]["minutes_to_tip"]:
                latest[key] = row
    # build players from unique players in all_mia_legs
    players = []
    pidx = {}
    leg_quotes = {}
    role_rates = {"pts": {1: 0.50, 0: 0.42}, "reb": {1: 0.19, 0: 0.18},
                  "ast": {1: 0.11, 0: 0.09}, "tpm": {1: 0.055, 0: 0.048}}
    stat_map = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm", "pra": "pts"}
    meta_pending = {}
    for tk, l in all_mia_legs.items():
        side = str(l.get("side", "yes")).lower()
        q = latest.get((tk, side))
        if q is None:
            # try opposite side quote and derive
            q2 = latest.get((tk, "no" if side == "yes" else "yes"))
            if q2 is not None:
                q = dict(q2)
                q["side"] = side
                q["mid"] = 1.0 - float(q2["mid"])
                q["ask"] = 1.0 - float(q2["bid"])
                q["bid"] = 1.0 - float(q2["ask"])
                q["model_p"] = 1.0 - float(q2["model_p"])
        player = str(l.get("player", ""))
        pk = norm_name(player)
        team = canon_team(l.get("team")) or (canon_team(q.get("team")) if q else None)
        line = float(l.get("line", q.get("line") if q else 0.0) or 0.0)
        stat_raw = str(l.get("market", "")).lower()
        stat = stat_map.get(stat_raw, stat_raw)
        if stat == "pra":
            stat = "pts"  # fallback for player build if PRA; use pts rate
        quote_mid = float(q["mid"]) if q is not None and pd.notna(q.get("mid")) else None
        quote_ask = float(q["ask"]) if q is not None and pd.notna(q.get("ask")) else float(l.get("side_ask") or np.nan)
        quote_model = float(q["model_p"]) if q is not None and pd.notna(q.get("model_p")) else float(l.get("model_p") or np.nan)
        proj_m = float(q["proj_minutes"]) if q is not None and pd.notna(q.get("proj_minutes")) else 24.0
        leg_quotes[tk] = {
            "ticker": tk, "player": player, "player_key": pk, "team": team,
            "side": side, "line": line, "market_raw": stat_raw, "stat": stat,
            "ask": quote_ask, "mid": quote_mid if quote_mid is not None else quote_ask,
            "model_p": quote_model, "proj_min": proj_m,
        }
        meta_pending.setdefault(pk, {"team": team, "proj_min": proj_m})
    # build player sim entries using Dec box history (< 2026-12-25)
    for pk, mp in meta_pending.items():
        hist = [r for r in box_by_p.get(pk, []) if r["slate_date_et"] < "2026-12-25"]
        n_h = len(hist)
        proj_m = mp["proj_min"] if mp["proj_min"] and mp["proj_min"] > 4 else 24.0
        starter = 1 if (n_h > 0 and np.mean([r["starter"] for r in hist[-5:]]) >= 0.5) or \
                         (n_h == 0 and proj_m >= 26.0) else 0
        tot_min = sum(r["min"] for r in hist)
        prior_min = 6.0 * (30.0 if starter else 18.0)
        rates = {}
        for s in STATS:
            tot_s = sum(r[s] for r in hist)
            rates[s] = float(np.clip((tot_s + prior_min * role_rates[s][starter]) /
                                     max(tot_min + prior_min, 1.0), 0.002, 2.0))
        pidx[pk] = len(players)
        players.append({
            "pid": pk, "team": mp["team"],
            "is_home": 1 if mp["team"] == "BOS" else 0,
            "starter": starter, "exp_min": float(np.clip(proj_m, 5.0, 42.0)),
            "exp_pts_pm": rates["pts"], "exp_reb_pm": rates["reb"],
            "exp_ast_pm": rates["ast"], "exp_tpm_pm": rates["tpm"],
        })
    req_pairs = []
    req_map = {}
    for tk, lq in leg_quotes.items():
        pk = lq["player_key"]
        if pk not in pidx:
            continue
        pair = (pidx[pk], lq["stat"])
        if pair not in req_map:
            req_map[pair] = len(req_pairs)
            req_pairs.append(pair)
    exp_margin = spread_map.get(("2026-12-25", "BOS", "MIA"))
    exp_margin = float(exp_margin) if exp_margin is not None else 6.5
    seed = int(hashlib.md5(b"incident|26DEC25MIABOS").hexdigest()[:8], 16)
    sim = simulate_game_lean(players, {"exp_margin_home": exp_margin}, params, req_pairs, S, SEED + seed)
    # anchored hits for each MIA leg, side-aware
    leg_hits = {}
    valid_packed = np.packbits(np.ones(S, dtype=bool), bitorder="little")
    for tk, lq in leg_quotes.items():
        pk = lq["player_key"]
        if pk not in pidx:
            continue
        pair = (pidx[pk], lq["stat"])
        if pair not in sim:
            continue
        counts, latent = sim[pair]
        line = lq["line"]
        anchor = lq["mid"] if lq["mid"] is not None and np.isfinite(lq["mid"]) else 0.5
        hit = anchor_hits_side(counts, latent, float(anchor), lq["side"])
        # for PRA leg raw counts not pts+reb+ast; replace with side hit approximate from anchor-only
        if lq["market_raw"] == "pra":
            # PRA: use anchored hits with p but no extra simulation (rare: 3 legs)
            hit = anchor_hits_side(counts, latent, float(anchor), lq["side"])
        leg_hits[tk] = packed_from_bool(hit)
    # ticket-level MIA subset filter scores
    for t in tickets:
        lids = [tk for tk in t["mia_bos_legs"] if tk in leg_hits]
        if not lids:
            t["prod_mid_mia"] = None
            t["joint_mid_mia"] = None
            t["ratio_mid_mia"] = None
            t["co_bust_mia"] = None
            t["filter_reject_ratio"] = None
            t["filter_reject_max1"] = None
            continue
        mids = np.array([float(leg_quotes[tk]["mid"]) for tk in lids], float)
        p_ind = float(np.prod(mids))
        and_m = np.bitwise_and.reduce([leg_hits[tk] for tk in lids])
        p_joint = packed_bitcount(and_m) / float(S)
        t["prod_mid_mia"] = p_ind
        t["joint_mid_mia"] = p_joint
        t["ratio_mid_mia"] = p_joint / max(p_ind, 1e-12)
        # co-bust >=2 misses among MIA legs
        two_plus_count = 0
        if len(lids) >= 2:
            or_one = np.zeros_like(valid_packed)
            for j, tk in enumerate(lids):
                not_h = np.bitwise_xor(leg_hits[tk], valid_packed)
                all_except = np.bitwise_and.reduce([leg_hits[lids[k]] for k in range(len(lids)) if k != j])
                or_one |= (all_except & not_h)
            two_plus = np.bitwise_xor(valid_packed, np.bitwise_or(and_m, or_one))
            two_plus_count = packed_bitcount(two_plus) / float(S)
        t["co_bust_mia"] = two_plus_count
        t["filter_reject_ratio"] = bool(t["ratio_mid_mia"] < TAU_PRIMARY)
        t["filter_reject_max1"] = bool(t["n_mia_bos_legs"] > 1)
    # missed leg pair multiplier (all 5 missed observed = 1.0 each)
    miss_mids = []
    for tk in MISSED_DEC25:
        if tk in leg_quotes and leg_quotes[tk]["mid"] is not None:
            miss_mids.append(float(leg_quotes[tk]["mid"]))
    pair_mult = None
    pair_indep = None
    if len(miss_mids) >= 2:
        inds = []
        for i in range(len(miss_mids)):
            for j in range(i + 1, len(miss_mids)):
                inds.append((1.0 - miss_mids[i]) * (1.0 - miss_mids[j]))
        pair_indep = float(np.mean(inds))
        pair_mult = float(1.0 / max(pair_indep, 1e-12))
    n_busted_receipts = int(sum(1 for t in tickets if t["busted_by_mia_bos"]))
    n_reject_ratio = int(sum(1 for t in tickets if t.get("filter_reject_ratio") is True))
    n_reject_max1 = int(sum(1 for t in tickets if t.get("filter_reject_max1") is True))
    return {
        "n_tickets": int(len(tickets)),
        "n_tickets_busted_by_mia_bos_autopsy": n_busted_receipts,
        "unique_mia_bos_legs": int(len(all_mia_legs)),
        "max_mia_bos_legs_on_ticket": int(max([t["n_mia_bos_legs"] for t in tickets]) if tickets else 0),
        "n_tickets_with_ge2_mia_legs": int(sum(1 for t in tickets if t["n_mia_bos_legs"] >= 2)),
        "n_tickets_rejected_by_max1_game": n_reject_max1,
        "n_tickets_rejected_by_ratio_tau": n_reject_ratio,
        "missed_legs": MISSED_DEC25,
        "missed_leg_mids": miss_mids,
        "missed_pairs_indep_co_miss_mean": pair_indep,
        "missed_pairs_empirical_co_bust_multiplier": pair_mult,
        "tickets": tickets,
    }


def main():
    log("FBQ-611 start (SMOKE=%s, S=%d, B=%d)" % (SMOKE, S_DRAWS, B_BOOT))
    log("loading historical alt legs ...")
    hist_legs, hist_audit = load_historical_alt_legs()
    log(f"  hist alt legs={hist_audit['alt_legs_total']:,} gids={hist_audit['n_gids']} bands={hist_audit['by_band']}")
    log("loading historical real-vig consensus_main NBA main lines ...")
    rv_main, rv_audit = load_hist_realvig_main()
    log(f"  realvig main rows={len(rv_main):,} bands={rv_audit['by_band']}")
    log("parsing Dec-2026 box history + DNP ...")
    box_df, box_dnp, box_audit = parse_box26_all()
    log(f"  box={box_audit}")
    log("loading F3 real Kalshi quote_time_log + results.jsonl + game_lines (read-only) ...")
    f3_valid, f3_yes, f3_audit, game_meta, gl_maps = load_f3_legs_and_meta(box_dnp)
    log(f"  F3 leg-sides valid={f3_audit['leg_sides_valid_spread_dnp']:,} yes={f3_audit['yes_rows_valid']:,} "
        f"dates={f3_audit['et_dates_valid']} gids={f3_audit['n_gids_valid']} bands={f3_audit['yes_by_band']} "
        f"coverage_gate={f3_audit['full_f3_coverage_gate']}")
    log("auditing read-only DBs / shadow_sim / combos H29 ...")
    ro_audit = audit_ro_dbs()
    combo_audit = audit_combos_h29()
    log(f"  shadow_sim rows={ro_audit.get('shadow_sim_rows')} nba={ro_audit.get('shadow_sim_nba_rows')} "
        f"H29={combo_audit['h29_cut_primary']}")

    log("building band dedup legs + empirical co-bust pair audit ...")
    hist_band = dedup_bands(hist_legs, ["gid", "pid", "market"])
    f3_band = dedup_bands(f3_yes, ["gid", "player_key", "stat"])
    log(f"  hist_band={len(hist_band):,} f3_band={len(f3_band):,}")
    emp_hist, emp_hist_audit = compute_pair_audit(hist_band, "hist_alt_yes", "spread_abs", "pace_total")
    emp_f3, emp_f3_audit = compute_pair_audit(f3_band, "F3_real_kalshi_yes", "spread_abs", "pace_total")
    rv_band = dedup_bands(rv_main[rv_main["band"] == "35_70"], ["gid", "entity", "market", "side"])
    emp_rv, emp_rv_audit = compute_pair_audit(rv_band, "hist_realvig_main_35_70", "spread_abs", "pace_total")
    log(f"  empirical cells hist={len(emp_hist)} F3={len(emp_f3)} realvig={len(emp_rv)} "
        f"pairs hist={emp_hist_audit['n_pairs_total']:,} F3={emp_f3_audit['n_pairs_total']:,}")

    log("building historical player expectations + F3 box history ...")
    pf, tg, pfx, tg_exp = build_hist_context()
    box_by_p = defaultdict(list)
    if len(box_df):
        for pk, grp in box_df.groupby("player_key", sort=False):
            box_by_p[pk] = grp[["slate_date_et", "min", "pts", "reb", "ast", "tpm", "starter"]].to_dict("records")
    log("fitting Joint Game-Script MC params per expanding-WF fold ...")
    params_f1 = fit_params_for_train(pf, tg, [2023])
    params_f2 = fit_params_for_train(pf, tg, [2023, 2024])
    params_f3 = fit_params_for_train(pf, tg, [2023, 2024, 2025])
    log(f"  params trained: F1 games={params_f1['train_games']} F2 games={params_f2['train_games']} "
        f"F3 games={params_f3['train_games']}")

    fold_results = {}
    all_formal = []
    hist_context = {"pfx": pfx, "tg_exp": tg_exp}
    f3_context = {"box_by_p": box_by_p, "game_meta": game_meta, "spread_map": gl_maps[0]}
    specs = [
        ("F1", "hist", hist_band[hist_band["season"] == "2024-25"].copy(), params_f1, hist_context),
        ("F2", "hist", hist_band[hist_band["season"] == "2025-26"].copy(), params_f2, hist_context),
        ("F3", "f3", f3_band.copy(), params_f3, f3_context),
    ]
    for fold_name, panel, tlegs, params, ctx in specs:
        log(f"simulating {fold_name} ({panel}) test legs={len(tlegs):,} ...")
        res = simulate_fold(fold_name, panel, tlegs, params, ctx, S_DRAWS)
        fold_results[fold_name] = res
        all_formal.extend(res.get("formal", []))
        log(f"  {fold_name} done: tickets={res.get('n_tickets')} A/B/C="
            f"{res.get('n_tickets_A')}/{res.get('n_tickets_B')}/{res.get('n_tickets_C')} "
            f"formal={len(res.get('formal', []))}")
        gc.collect()

    log("running MIA@BOS Dec-25 incident replay ...")
    incident = incident_mia_bos_replay(params_f3, box_by_p, gl_maps[0], S_DRAWS)
    log(f"  incident: tickets={incident['n_tickets']} busted={incident['n_tickets_busted_by_mia_bos_autopsy']} "
        f"max_mia_legs={incident['max_mia_bos_legs_on_ticket']} reject_max1={incident['n_tickets_rejected_by_max1_game']} "
        f"reject_ratio={incident['n_tickets_rejected_by_ratio_tau']}")

    # Multiplicity
    if all_formal:
        pvals = np.array([r["p_raw"] if r.get("p_raw") is not None else 1.0 for r in all_formal], float)
        qbh = bh_adjust(pvals)
        pholm = holm_adjust(pvals)
        for r, q, ph in zip(all_formal, qbh, pholm):
            r["q_bh"] = float(q)
            r["p_holm"] = float(ph)
            r["bh_pass"] = bool(q <= 0.05)
            r["holm_pass"] = bool(ph <= 0.05)
    n_bh_pass = int(sum(1 for r in all_formal if r.get("bh_pass")))
    n_holm_pass = int(sum(1 for r in all_formal if r.get("holm_pass")))
    log(f"formal tests={len(all_formal)} BH pass={n_bh_pass} Holm pass={n_holm_pass}")

    # Gate helpers
    def find_rec(fold, comparison, metric, family=None):
        for r in all_formal:
            if r["fold"] == fold and r["comparison"] == comparison and r["metric"] == metric and \
               (family is None or r["family"] == family):
                return r
        return None

    def improved(rec, want_positive=False):
        if rec is None:
            return False
        ci = rec.get("ci_date") or [None, None]
        if ci[0] is None or ci[1] is None:
            return False
        if want_positive:
            ok_ci = ci[0] > 0 and (rec["delta"] or 0) > 0
        else:
            ok_ci = ci[1] < 0 and (rec["delta"] or 0) < 0
        return bool(ok_ci and rec.get("q_bh") is not None and rec["q_bh"] <= 0.05)

    folds = ["F1", "F2", "F3"]
    co_bust_vs_indep = {f: improved(find_rec(f, "C_joint_vs_indep_model", "co_bust_brier", "pricing")) for f in folds}
    co_bust_vs_b1 = {f: improved(find_rec(f, "C_joint_vs_b1_market", "co_bust_brier", "pricing")) for f in folds}
    joint_vs_indep = {f: improved(find_rec(f, "C_joint_vs_indep_model", "joint_brier", "pricing")) for f in folds}
    joint_vs_b1 = {f: improved(find_rec(f, "C_joint_vs_b1_market", "joint_brier", "pricing")) for f in folds}
    slate_freq_vs_A = {f: improved(find_rec(f, "C_vs_A", "actual_wipeout_freq_delta", "slate")) for f in folds}
    slate_freq_vs_B = {f: improved(find_rec(f, "C_vs_B", "actual_wipeout_freq_delta", "slate")) for f in folds}
    roi_c_all = find_rec("F3", "ROI_C_all", "roi_taker_H29", "F3_ROI")
    roi_c_edge = find_rec("F3", "ROI_C_edge", "roi_taker_H29", "F3_ROI")
    roi_pass_all = improved(roi_c_all, want_positive=True)
    roi_pass_edge = improved(roi_c_edge, want_positive=True)
    deployable_fix = bool(
        all(co_bust_vs_indep.values()) and all(co_bust_vs_b1.values()) and
        all(slate_freq_vs_A.values())
    )
    edge = bool(deployable_fix and all(joint_vs_indep[f] for f in ["F1", "F2"]) and
                all(joint_vs_b1[f] for f in ["F1", "F2"]) and (roi_pass_all or roi_pass_edge))
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")
    log(f"gates: co_bust_vs_indep={co_bust_vs_indep} co_bust_vs_b1={co_bust_vs_b1} "
        f"slate_freq_vs_A={slate_freq_vs_A} roi_all={roi_pass_all} roi_edge={roi_pass_edge} "
        f"=> EDGE={edge} DEPLOYABLE_FIX={deployable_fix} verdict={verdict}")

    # Build result JSON
    result = {
        "study": STUDY,
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": verdict,
        "EDGE": edge,
        "DEPLOYABLE_FIX": deployable_fix,
        "config": {
            "S_draws": S_DRAWS, "B_boot": B_BOOT, "seed": SEED,
            "tau_primary": TAU_PRIMARY, "slate_cap_primary": SLATE_CAP_PRIMARY,
            "H29_cut": H29_CUT, "H29_ci95": H29_CI, "taker_fee_rate": TAKER,
            "spread_max": SPREAD_MAX, "bands": BANDS, "fold_split": {
                "F1": "train 2023-24 -> test 2024-25",
                "F2": "train 2023-24..2024-25 -> test 2025-26",
                "F3": "train 2023-24..2025-26 -> test Dec-2026 ET real Kalshi (zero refit)",
            },
        },
        "data_audit": {
            "historical_alt": hist_audit,
            "historical_realvig_main": rv_audit,
            "f3": f3_audit,
            "box": box_audit,
            "ro_dbs_and_shadow": ro_audit,
            "combos_h29": combo_audit,
            "guardrails": {
                "translated_main_fair_used_for_roi_edge": 0,
                "nov28_29_excluded": True,
                "et_slate_date_joins": True,
                "dnp_excluded": True,
                "spread_max": SPREAD_MAX,
                "f3_coverage_gate": f3_audit.get("full_f3_coverage_gate"),
                "historical_alt_probability_only_note": hist_audit["note"],
                "maker_roi_claim": False,
                "maker_fill_simulator_available": bool(ro_audit.get("maker_fill_simulator_present")),
                "shadow_quotes_db_file_present": bool(ro_audit.get("shadow_quotes_db_file_present")),
            },
        },
        "empirical_co_bust": {
            "hist_alt_audit": emp_hist_audit,
            "f3_audit": emp_f3_audit,
            "realvig_main_35_70_audit": emp_rv_audit,
            "hist_alt_records": emp_hist,
            "f3_records": emp_f3,
            "realvig_main_35_70_records": emp_rv,
        },
        "folds": fold_results,
        "mia_bos_incident_replay": incident,
        "formal_tests": all_formal,
        "multiplicity": {
            "n_formal_tests": len(all_formal),
            "n_bh_q_le_05": n_bh_pass,
            "n_holm_q_le_05": n_holm_pass,
            "families": dict(Counter(r["family"] for r in all_formal)),
        },
        "gates": {
            "co_bust_brier_improved_vs_indep_model": co_bust_vs_indep,
            "co_bust_brier_improved_vs_b1_market": co_bust_vs_b1,
            "joint_brier_improved_vs_indep_model": joint_vs_indep,
            "joint_brier_improved_vs_b1_market": joint_vs_b1,
            "slate_wipeout_freq_reduced_vs_A": slate_freq_vs_A,
            "slate_wipeout_freq_reduced_vs_B": slate_freq_vs_B,
            "f3_roi_C_all_pass": roi_pass_all,
            "f3_roi_C_edge_pass": roi_pass_edge,
            "f3_roi_C_all": roi_c_all,
            "f3_roi_C_edge": roi_c_edge,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
        },
    }

    # Markdown report
    L = []
    A = L.append
    A("# FBQ-611: CoS-085C #2 Same-Game Simultaneous Co-Bust Tail Audit & Joint-Sim Correlation-Adjusted Ticket Risk Filter")
    A("")
    A(f"Generated: {result['generated_utc']} (UTC). Research only. Read-only derived inputs + read-only SQLite (`?mode=ro`). Zero live wiring, zero bets/API calls, zero secrets, zero git push.")
    A("")
    A("## Bottom line")
    A(f"- **Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}).")
    A(f"- Joint-sim ticket assembly C vs naive independent A / max-1-per-game B on F1/F2/F3 OOS joint calibration: "
      f"joint Brier improved vs indep model F1/F2/F3={joint_vs_indep}; vs B1 market={joint_vs_b1}.")
    A(f"- Co-bust Brier improved on C-accepted tickets vs indep model={co_bust_vs_indep}; vs B1 market={co_bust_vs_b1} (BH q<=0.05, clustered 95% CI).")
    A(f"- Slate wipeout frequency reduced C vs A={slate_freq_vs_A}; C vs B={slate_freq_vs_B}; F3 real-ask H29-RFQ ROI pass all={roi_pass_all}, edge-selected={roi_pass_edge}.")
    A(f"- Formal tests={len(all_formal)}; BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}; B={B_BOOT} ET-date clustered bootstrap; S={S_DRAWS} draws/ticket game.")
    A("")
    A("## 1. Data, fixed split, and guardrails")
    A(f"- Historical alt-line panel from `fs_nba_base.parquet`: {hist_audit['alt_legs_total']:,} YES alt legs, "
      f"{hist_audit['n_gids']} games, {hist_audit['n_dates']} ET dates ({hist_audit['date_min']}..{hist_audit['date_max']}); "
      f"by season={hist_audit['by_season']}; by band={hist_audit['by_band']}. Excluded Nov 28-29 rows={hist_audit['nov28_29_excluded_rows']}.")
    A(f"- Historical real-vig consensus_main NBA main lines: {rv_audit['realvig_nba_main_rows']:,} rows; by band={rv_audit['by_band']}. "
      "Main lines cluster near 50c; historical alt-line bands have no real alt asks, so historical results are probability-only and never used for ROI/EDGE.")
    A(f"- F3 Dec-2026 real Kalshi: quote snapshots={f3_audit['quote_snapshots']}, leg-sides valid (spread<=0.05, bid>0, DNP/out excluded)="
      f"{f3_audit['leg_sides_valid_spread_dnp']:,} over {f3_audit['et_dates_valid']} ET dates and {f3_audit['n_gids_valid']} games "
      f"(unique tickers={f3_audit['unique_tickers_valid']:,}); YES rows={f3_audit['yes_rows_valid']:,}; YES bands={f3_audit['yes_by_band']}; "
      f"coverage gate (>=15 ET dates, >=23k leg-sides)={f3_audit['full_f3_coverage_gate']}.")
    A(f"- UTC->America/New_York ET slate_date joins; box DNP dropped={f3_audit['box_dnp_rows_dropped']}, injury_out dropped={f3_audit['injury_out_rows_dropped']}; "
      f"box Dec history rows={box_audit['box_player_games']:,} across {box_audit['box_dec_dates']} ET dates; real pregame spread/total from `data/game_lines.db?mode=ro` "
      f"cover {f3_audit['spread_coverage_games']}/{f3_audit['n_games_meta']} F3 games.")
    A(f"- CoS-064 guardrails: translated_main_fair rows used for ROI/EDGE = 0; historical alt probabilities are probability-only; "
      f"F3 uses real Kalshi asks/mids, exact ceil taker fee 0.07, spread<=0.05, DNP excluded. H29 RFQ cut={H29_CUT} (CI95 {H29_CI}). "
      f"Read-only `data/odds_hist.db?mode=ro` audit: NBA rows={ro_audit.get('odds_hist_nba_rows')}, main-line American odds only, no alt 75-94c asks. "
      f"`fbq404_work/shadow_sim.parquet` rows={ro_audit.get('shadow_sim_rows')} (NBA {ro_audit.get('shadow_sim_nba_rows')}); shadow_quotes.db present={ro_audit.get('shadow_quotes_db_file_present')}; "
      "no maker-ROI claim made.")
    A("")
    A("## 2. Empirical same-game co-bust multipliers")
    A("Multiplier = P_empirical(both miss) / ((1-p1)*(1-p2)); p is market fair (`p_implied_yes_k` historical, Kalshi mid F3); "
      "stratified by ask/probability band, pregame |spread| bucket (<5, 5-10, 10+), and pace/total bucket (terciles; historical pace_game proxy, F3 real total).")
    A(f"- Pair counts: historical alt={emp_hist_audit['n_pairs_total']:,} pairs over {emp_hist_audit['n_dates']} dates; "
      f"F3 real Kalshi={emp_f3_audit['n_pairs_total']:,} pairs over {emp_f3_audit['n_dates']} dates; real-vig main 35-70={emp_rv_audit['n_pairs_total']:,} pairs.")
    # main table top cells
    A("")
    A("| Panel | Band | Taxonomy | n pairs | Co-bust multiplier | CI95 (ET-date boot) | Co-hit lift |")
    A("|---|---|---|---:|---:|---|---:|")
    for rec in sorted([r for r in emp_hist if r["stratum"] == "main" and r["n_pairs"] >= 1000],
                      key=lambda x: -(x["co_bust_multiplier"] or 0))[:12]:
        A(f"| {rec['panel']} | {rec['band']} | {rec['taxonomy']} | {rec['n_pairs']:,} | "
          f"{rec['co_bust_multiplier']:.3f} | {fmt_ci(rec['co_bust_ci'])} | {rec['co_hit_lift']:.3f} |")
    for rec in sorted([r for r in emp_f3 if r["stratum"] == "main" and r["n_pairs"] >= 150],
                      key=lambda x: -(x["co_bust_multiplier"] or 0))[:10]:
        A(f"| {rec['panel']} | {rec['band']} | {rec['taxonomy']} | {rec['n_pairs']:,} | "
          f"{rec['co_bust_multiplier']:.3f} | {fmt_ci(rec['co_bust_ci'])} | {rec['co_hit_lift']:.3f} |")
    A("")
    A("- Full main + stratified cells (taxonomy x band x spread/pace buckets) are in the JSON (`empirical_co_bust`).")
    A("")
    A("## 3. Ticket assembly controls: F1/F2/F3 OOS")
    A("Controls: (A) naive independent prod(p_i); (B) hard max-1-leg-per-game cap; (C) Joint-Sim Correlation-Adjusted Assembly "
      f"(50k-draw game-script sim, reject P_joint/prod(p_mkt) < {TAU_PRIMARY} or slate correlated wipeout tail > {SLATE_CAP_PRIMARY}). "
      "Joint-sim is anchored to market marginals (Sklar) to isolate game-script correlation; standalone/raw and model-anchored are also reported.")
    A("")
    for fold in folds:
        fr = fold_results.get(fold, {})
        A(f"### {fold} ({fr.get('panel')})")
        A(f"- Candidate legs selected={fr.get('n_legs_selected')}; tickets={fr.get('n_tickets')}; accepted A/B/C={fr.get('n_tickets_A')}/{fr.get('n_tickets_B')}/{fr.get('n_tickets_C')}.")
        tm = fr.get("ticket_metrics", {})
        for gname in ["all", "high", "75_85", "85_94", "35_70"]:
            ea = tm.get(f"A|{gname}", {}); eb = tm.get(f"B|{gname}", {}); ec = tm.get(f"C|{gname}", {})
            if not ea.get("n_tickets"):
                continue
            jh_a = ea.get("joint_hit", {}); jh_c = ec.get("joint_hit", {})
            cb_a = ea.get("co_bust", {}); cb_c = ec.get("co_bust", {})
            A(f"  - {gname}: A n={ea.get('n_tickets')} dates={ea.get('n_dates')}; B n={eb.get('n_tickets')}; C n={ec.get('n_tickets')}. "
              f"Joint Brier A[b1={fmt(jh_a.get('b1_market',{}).get('brier'))}, indep_model={fmt(jh_a.get('indep_model',{}).get('brier'))}, joint={fmt(jh_a.get('joint_mkt',{}).get('brier'))}] "
              f"C[joint={fmt(jh_c.get('joint_mkt',{}).get('brier'))}]; "
              f"co-bust Brier A[b1={fmt(cb_a.get('b1_market',{}).get('brier'))}, joint={fmt(cb_a.get('joint_mkt',{}).get('brier'))}] "
              f"C[joint={fmt(cb_c.get('joint_mkt',{}).get('brier'))}]; "
              f"Brier A/B/C joint={fmt(jh_a.get('joint_mkt',{}).get('brier'))}/{fmt(tm.get(f'B|{gname}',{}).get('joint_hit',{}).get('joint_mkt',{}).get('brier'))}/{fmt(jh_c.get('joint_mkt',{}).get('brier'))}.")
        sm = fr.get("slate_metrics", {})
        for cname in ["A", "B", "C"]:
            if cname in sm:
                s = sm[cname]
                A(f"  - Slate {cname}: dates={s['n_dates']}, actual wipeout freq={s['actual_wipe_freq']:.3f}, "
                  f"mean bust frac={s['actual_bust_frac_mean']:.3f} (worst {s['actual_worst_bust_frac']:.3f}), "
                  f"pred wipe mean indep/b1/joint={s['pred_wipe_mean_indep_model']:.3f}/{s['pred_wipe_mean_b1_market']:.3f}/{s['pred_wipe_mean_joint_mkt']:.3f}, "
                  f"wipe Brier indep/b1/joint={s['brier_wipe_indep_model']:.3f}/{s['brier_wipe_b1_market']:.3f}/{s['brier_wipe_joint_mkt']:.3f}.")
        if fold == "F3" and fr.get("roi"):
            for key, v in fr["roi"].items():
                if key.startswith("C|"):
                    A(f"  - F3 ROI {key}: all-accepted n={v['all_accepted']['n']} ROI={fmt_pct(v['all_accepted']['roi'])} "
                      f"CI95={fmt_ci_pct(v['all_accepted']['ci_date'])} p={fmt(v['all_accepted']['p_raw'])}; "
                      f"edge-selected n={v['edge_selected']['n_selected']} ROI={fmt_pct(v['edge_selected']['roi'])} "
                      f"CI95={fmt_ci_pct(v['edge_selected']['ci_date'])} p={fmt(v['edge_selected']['p_raw'])}.")
        A("")
    A("## 4. Formal tests, multiplicity, and gates")
    A(f"- Formal tests={len(all_formal)}; families={dict(Counter(r['family'] for r in all_formal))}; BH q<=0.05={n_bh_pass}; Holm q<=0.05={n_holm_pass}.")
    A("- Gate booleans: co_bust Brier improved vs indep=" + str(co_bust_vs_indep) + "; vs B1=" + str(co_bust_vs_b1) +
      "; joint Brier vs indep=" + str(joint_vs_indep) + "; vs B1=" + str(joint_vs_b1) +
      "; slate wipeout freq reduced vs A=" + str(slate_freq_vs_A) + "; vs B=" + str(slate_freq_vs_B) +
      f"; F3 ROI pass all={roi_pass_all}, edge={roi_pass_edge}.")
    A("- Gate definitions: EDGE requires joint-sim assembly beats naive independent AND B1_market_close/Kalshi-mid on F1/F2 OOS joint calibration AND positive F3 net-of-fee/H29-RFQ ROI (cluster CI>0, BH q<=0.05). "
      "DEPLOYABLE FIX requires strictly lower joint co-bust calibration error and catastrophic slate wipeout frequency OOS across F1, F2, AND F3 vs independent and B1/Kalshi mid (BH q<=0.05).")
    A("")
    A("## 5. MIA@BOS Dec-25 incident replay (post-mortem diagnostic)")
    A(f"- 12 automated tickets replayed read-only: {incident['n_tickets_busted_by_mia_bos_autopsy']} busted by MIA@BOS legs (autopsy match); "
      f"{incident['unique_mia_bos_legs']} unique MIA@BOS legs; max MIA@BOS legs on one ticket={incident['max_mia_bos_legs_on_ticket']}; "
      f"tickets with >=2 MIA@BOS legs={incident['n_tickets_with_ge2_mia_legs']}.")
    A(f"- Missed-leg pair empirical co-bust multiplier (all 5 missed observed 1.0; market mids { [round(x,3) for x in incident['missed_leg_mids']] }): "
      f"indep co-miss mean={fmt(incident['missed_pairs_indep_co_miss_mean'],4)}, empirical multiplier={fmt(incident['missed_pairs_empirical_co_bust_multiplier'],2)}.")
    A(f"- Replay filter: tickets rejected by max-1-leg-per-game cap={incident['n_tickets_rejected_by_max1_game']}/12; "
      f"rejected by joint-sim ratio <{TAU_PRIMARY} on their MIA@BOS subset={incident['n_tickets_rejected_by_ratio_tau']}/12. "
      "This replay is a diagnostic, not part of the OOS gates (Dec 25 not settled in results.jsonl and no full multi-game simulator rerun for all 12 tickets).")
    A("")
    A("## 6. Why it missed / next hypothesis")
    A("- Empirical co-bust multipliers and OOS gate outcomes are reported above. If the verdict is NO EDGE, the joint game-script filter does not clear both the independent and B1 market/Kalshi-mid baselines across all folds with BH q<=0.05 and/or F3 real-ask H29-RFQ ROI. "
      "Historical alt-line bands are probability-only (no real alt asks), and F3 F3 panel has only 16-17 ET dates so date-clustered CIs are wide.")
    A("- Next hypothesis: collect real alt-line asks for 2025-26/2026-27 historical season (or shadow maker quotes) and re-test the slate-level correlation cap with more ET dates; keep zero live wiring until OOS verified.")
    A("")
    A("## Guardrails & artifacts")
    A(f"- Artifacts: `fbq611_co_bust_tail_filter.py`, `{STEM}.json`, `{STEM}.md`; no raw prediction dumps written; all new files under `research/freebuff_runs/`.")
    A("- Read-only: derived parquet/json + `research/model_continuous/quote_time_log/` + `research/forward_tracker/results.jsonl` + read-only SQLite (`data/odds_hist.db?mode=ro`, `data/game_lines.db?mode=ro`); no writes to any DB; no live processes/recorders/models touched; no bets/APIs/secrets/git commit/push.")
    A("- ET slate_date UTC->America/New_York joins; Nov 28-29 excluded; translated_main_fair rows used=0; spread<=0.05; exact ceil fees; DNP/injury-out excluded.")
    md_text = "\n".join(L).rstrip() + "\n"

    write_json(JSON_OUT, result)
    MD_OUT.write_text(md_text, encoding="utf-8")
    log(f"wrote {JSON_OUT.name} ({JSON_OUT.stat().st_size:,}B) and {MD_OUT.name} ({MD_OUT.stat().st_size:,}B)")

    log("running verify_study_evidence.py ...")
    vr = subprocess.run([sys.executable, str(VERIFY), str(JSON_OUT), "--json"],
                        capture_output=True, text=True)
    try:
        vj = json.loads(vr.stdout)
    except Exception:
        vj = {"result": "UNPARSED", "stdout": vr.stdout[-500:], "stderr": vr.stderr[-500:]}
    log(f"verify rc={vr.returncode} result={vj.get('result')} fails={vj.get('failures')}")
    if vr.returncode == 0:
        lines = [
            "## FBQ-611 verified summary (2026-12-25)",
            f"1. **FBQ-611 CoS-085C same-game co-bust tail audit + joint-sim correlation-adjusted ticket filter: verdict={verdict}** "
            f"(EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; formal={len(all_formal)}, BH q<=0.05={n_bh_pass}, Holm q<=0.05={n_holm_pass}; "
            f"B={B_BOOT} ET-date cluster bootstrap, S={S_DRAWS} game-script draws; F3 coverage gate={f3_audit.get('full_f3_coverage_gate')}).",
            f"2. **Empirical co-bust:** historical alt pairs={emp_hist_audit['n_pairs_total']:,} over {emp_hist_audit['n_dates']} dates; "
            f"F3 real Kalshi pairs={emp_f3_audit['n_pairs_total']:,} over {emp_f3_audit['n_dates']} dates; "
            f"real-vig main 35-70 pairs={emp_rv_audit['n_pairs_total']:,}; full taxonomy x band x spread/pace tables in JSON.",
            f"3. **OOS controls F1/F2/F3:** joint Brier improved vs indep={joint_vs_indep}, vs B1={joint_vs_b1}; "
            f"co-bust Brier improved vs indep={co_bust_vs_indep}, vs B1={co_bust_vs_b1}; "
            f"slate wipeout freq reduced C vs A={slate_freq_vs_A}, vs B={slate_freq_vs_B}; "
            f"F3 real-ask H29-RFQ ROI pass all={roi_pass_all}, edge={roi_pass_edge}.",
            f"4. **MIA@BOS Dec-25 replay:** 12 receipts, {incident['n_tickets_busted_by_mia_bos_autopsy']} busted by MIA@BOS legs, "
            f"max MIA@BOS legs on one ticket={incident['max_mia_bos_legs_on_ticket']}, unique MIA@BOS legs={incident['unique_mia_bos_legs']}; "
            f"max-1-game cap would reject {incident['n_tickets_rejected_by_max1_game']}/12, joint ratio<{TAU_PRIMARY} rejects "
            f"{incident['n_tickets_rejected_by_ratio_tau']}/12 on MIA@BOS subsets; missed-leg empirical pair multiplier="
            f"{fmt(incident['missed_pairs_empirical_co_bust_multiplier'],2)}.",
            f"5. **Artifacts/guardrails:** `fbq611_co_bust_tail_filter.py`, `{STEM}.json`, `{STEM}.md`; translated_main_fair ROI/EDGE rows=0, "
            f"historical alt probability-only; ET slate_date joins, Nov28-29 excluded, spread<=0.05, DNP excluded; "
            f"read-only DBs only, no bets/API/secrets/live wiring/git push; no raw prediction dumps written.",
        ]
        existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        pat = re.compile(r"\n*## FBQ-611 verified summary \(2026-12-25\)\n(?:[1-5]\.[^\n]*\n){5}")
        existing = pat.sub("", existing).rstrip()
        tmp_master = str(MASTER) + ".fbq611.tmp"
        with open(tmp_master, "w", encoding="utf-8") as fh:
            fh.write(existing + "\n\n" + "\n".join(lines) + "\n")
        os.replace(tmp_master, MASTER)
        log("appended 5-line verified summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS append skipped (verify did not pass)")
    log("done")


def fmt(x, nd=3):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "-"
        return f"{v:.{nd}f}"
    except Exception:
        return "-"


def fmt_ci(ci, nd=3):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def fmt_pct(x):
    if x is None:
        return "-"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "-"
        return f"{v*100:.2f}%"
    except Exception:
        return "-"


def fmt_ci_pct(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    return f"[{ci[0]*100:.2f}%, {ci[1]*100:.2f}%]"


if __name__ == "__main__":
    main()
