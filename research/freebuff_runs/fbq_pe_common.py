#!/usr/bin/env python3
"""Shared helpers for the sportsbook/Kalshi pricing-engine reverse-engineering study.

Research only. Read-only inputs. All outputs stay under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
INPUTS = FR / "w3_d27_sharp_work/input"
QTL_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
REAL_BETS = ROOT / "data/real_bets"
PERIOD_DIR = ROOT / "research/strategy_lab/leg_selection_grid_data/periods"
KALSHI_PROPS = FR / "fbq834_work/kalshi_props.parquet"
NBA_SUMMARY_DIR = ROOT / "data/raw/nba_v2/summary"
NBA_TEAMS_JSON = ROOT / "research/offfeed_edges/data/nba_teams.json"
ET = ZoneInfo("America/New_York")
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MAX_DATE = "2026-12-26"


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def dump_json(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(sanitize(obj), f, indent=1, default=str)


def american_to_prob(price):
    p = np.asarray(price, dtype=float)
    out = np.where(p < 0, (-p) / ((-p) + 100.0), 100.0 / (p + 100.0))
    out = np.where(np.isfinite(p), out, np.nan)
    return out


def devig_pair(p_over, p_under):
    a = np.asarray(p_over, dtype=float)
    b = np.asarray(p_under, dtype=float)
    s = a + b
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(s > 0, a / s, np.nan)
    return q


def et_date_from_utc(ts):
    t = pd.to_datetime(ts, utc=True, errors="coerce")
    return t.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def parse_bool(v):
    if isinstance(v, bool):
        return v
    if v is None:
        return None
    s = str(v).strip().lower()
    if s in ("true", "1", "yes", "y"):
        return True
    if s in ("false", "0", "no", "n"):
        return False
    return None


def norm_player(s):
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    x = str(s).lower()
    for ch in ".',-’":
        x = x.replace(ch, " ")
    x = "".join(c for c in x if c.isalpha() or c.isspace())
    return " ".join(x.split())


def norm_game(g):
    """Normalize Kalshi game code (strip optional date prefix)."""
    if g is None or (isinstance(g, float) and math.isnan(g)):
        return ""
    s = str(g).strip().upper()
    # strip leading date token like 26DEC26
    import re
    s = re.sub(r"^\d{2}[A-Z]{3}\d{2}", "", s)
    return s


def summary_table(rows, cols=None):
    if not rows:
        return "| (empty) |\n|---|\n"
    df = pd.DataFrame(rows)
    if cols:
        df = df[[c for c in cols if c in df.columns]]
    out = "| " + " | ".join(str(c) for c in df.columns) + " |\n"
    out += "|" + "|".join(["---"] * len(df.columns)) + "|\n"
    for _, r in df.iterrows():
        vals = []
        for c in df.columns:
            v = r[c]
            if isinstance(v, float):
                vals.append("" if not np.isfinite(v) else f"{v:.4f}")
            else:
                vals.append("" if v is None else str(v))
        out += "| " + " | ".join(vals) + " |\n"
    return out
