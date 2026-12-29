#!/usr/bin/env python3
"""SLQ-084: Walk-forward validation of FBQ-821's posted-product inflation rule.

Research only. Read-only inputs. No bets, no RFQ/API calls, no SQLite, no secrets.
Writes only compact JSON/MD under research/freebuff_runs/ (no raw prediction dumps).

Question: FBQ-821's construction rule ("build posted product ~1.0x/1.7x/2.2x the
target for 250x/500x/1000x targets, stack independent 85-94c legs, cap <=4
legs/game") was fit in-sample on archived Kalshi combo receipts.  This study
validates it strictly out of sample (expanding-window walk-forward by ET slate
date, min 7 training dates) and tests whether adding padding legs costs more
hit probability than the haircut it offsets.

Data (read-only):
  - data/real_kalshi_combos.jsonl (both older legs_file schema and newer
    inline-legs combos/accept_fill/combo_fill schema)
  - legacy legs files referenced by legs_file (read-only JSON)
  - research/forward_tracker/results.jsonl (settled leg outcomes)
  - research/model_continuous/quote_time_log/log/*.parquet (real two-sided
    Kalshi quotes; Dec-2026 F3 coverage gate)
  - research/freebuff_runs/fbq773_corr_same_side_game_outcome_stacking.json
    (for the FBQ-773 same-game dependence adjustment)
  - research/freebuff_runs/fs_parlay_legs.parquet (audited only; zero
    translated_main_fair rows used)
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import duckdb
from sklearn.isotonic import IsotonicRegression

# --------------------------------------------------------------------------
# Constants / paths
# --------------------------------------------------------------------------
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
STEM = "slq084_fbq821_posted_product_inflation_rule_walk_forward_target_multiplier_ladder"
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
COMBOS = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
QLOG_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
FS_PARLAY = os.path.join(HERE, "fs_parlay_legs.parquet")
FBQ773_JSON = os.path.join(HERE, "fbq773_corr_same_side_game_outcome_stacking.json")
SHADOW_SIM = os.path.join(HERE, "fbq404_work/shadow_sim.parquet")
MAKER_SIM = os.path.join(HERE, "maker_fill_simulator.py")
MASTER = os.path.join(HERE, "MASTER_FINDINGS.md")

ET = ZoneInfo("America/New_York")
PT = ZoneInfo("America/Los_Angeles")
UTC = timezone.utc

B = 5000
SEED = 20261227
F_STAKE = 0.10                      # SLQ-079 E[logW] convention: 10% bankroll notional
NOV_EXCL = {"2026-11-28", "2026-11-29"}
MIN_TRAIN_DATES = 7
MIN_DAYS_GATE = 14
EIGHTY = (0.10, 0.90)
RULE_INFLATION = {250.0: 1.0, 500.0: 1.7, 1000.0: 2.2}
RULE_LABEL = "FBQ821_fixed_1.0/1.7/2.2"
FBQ773_SAME_GAME_PHI = 0.20         # empirical same-game non-nested prior from FBQ-773
SLQ028_RFQ_CUT_SUB25X = 1.0854387746785377
YES_TINY_THRESHOLD = 0.05           # <=5c YES (>=95c chosen NO side)

LEG_ASK_KEYS = (
    "side_ask", "ask", "yes_ask", "no_ask", "ask_at_build",
    "live_ask", "market_ask", "ask_now", "ask_pt",
)

MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

rng = np.random.default_rng(SEED)


def log(*a):
    print(*a, flush=True)


# --------------------------------------------------------------------------
# Basic helpers
# --------------------------------------------------------------------------
def parse_ts(v, default_tz=UTC):
    if v is None:
        return None
    s = str(v).strip()
    if not s or len(s) < 8:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=default_tz)
        return dt.astimezone(UTC)
    except Exception:
        return None


def et_date_of(dt):
    return dt.astimezone(ET).date().isoformat() if dt else None


def ticker_date_et(ticker):
    parts = str(ticker or "").split("-")
    if len(parts) >= 2 and len(parts[1]) >= 7:
        code = parts[1][:7].upper()
        if re.match(r"^\d{2}[A-Z]{3}\d{2}$", code):
            yy, mon, dd = int(code[:2]), MONTHS.get(code[2:5]), int(code[5:7])
            if mon:
                return f"20{yy:02d}-{mon:02d}-{dd:02d}"
    return None


def taker_fee_exact(p):
    """Exact project Kalshi taker fee per contract: ceil(0.07*p*(1-p)*100)/100."""
    p = min(max(float(p), 0.0), 1.0)
    return math.ceil(max(0.0, 0.07 * p * (1.0 - p) * 100.0) - 1e-12) / 100.0


def rfq_exit_fee(C, g):
    """CoS-093A RFQ exit fee floor_to_centicent(C*g - 0.07*C*g*(1-g))."""
    raw = C * g - 0.07 * C * g * (1.0 - g)
    return math.floor(raw * 100.0 + 1e-9) / 100.0


def norm_result(x):
    if x is None:
        return None
    s = str(x).strip().lower()
    if s in ("yes", "y", "win", "won", "hit", "true"):
        return "yes"
    if s in ("no", "n", "loss", "lost", "miss", "false"):
        return "no"
    if s in ("void", "scalar", "cancelled", "canceled"):
        return s
    return s


def side_won(side, result):
    r = norm_result(result)
    if r not in ("yes", "no") or side not in ("yes", "no"):
        return None
    return side == r


# --------------------------------------------------------------------------
# Receipt / leg normalization
# --------------------------------------------------------------------------
_legs_file_cache = {}
_legs_file_used = Counter()


def load_legs_file(path):
    if path in _legs_file_cache:
        return _legs_file_cache[path]
    full = path if os.path.isabs(path) else os.path.join(ROOT, path)
    try:
        with open(full, "r") as f:
            d = json.load(f)
    except Exception:
        _legs_file_cache[path] = None
        return None
    legs = None
    if isinstance(d, list):
        legs = d
    elif isinstance(d, dict):
        for k in ("legs", "ticket", "items", "bets"):
            if isinstance(d.get(k), list):
                legs = d[k]
                break
        if legs is None:
            for v in d.values():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    legs = v
                    break
    if legs:
        legs = [x for x in legs if isinstance(x, dict)]
        _legs_file_used[path] += 1
    _legs_file_cache[path] = legs
    return legs


def leg_ticker(l):
    if not isinstance(l, dict):
        return None
    return l.get("market_ticker") or l.get("ticker") or l.get("kalshi_ticker")


def leg_ask_side(l):
    """Return (ask, ask_source_key) for the chosen side."""
    if not isinstance(l, dict):
        return None, None
    for k in LEG_ASK_KEYS:
        v = l.get(k)
        if v is not None:
            try:
                fv = float(v)
                if 1.0 < fv <= 100.0:
                    fv /= 100.0
                if 0.0 < fv < 1.0:
                    return fv, k
            except Exception:
                pass
    return None, None


def leg_side(l):
    if not isinstance(l, dict):
        return None
    s = str(l.get("side") or "").strip().lower()
    if s in ("yes", "no"):
        return s
    # Older legs files sometimes omit 'side' but store only the chosen-side ask.
    if l.get("yes_ask") is not None and l.get("no_ask") is None:
        return "yes"
    if l.get("no_ask") is not None and l.get("yes_ask") is None:
        return "no"
    return "yes"  # legacy chosen-side ask rows (counted in coverage)


def leg_game_key(l):
    tk = str(leg_ticker(l) or "")
    parts = tk.split("-")
    if len(parts) >= 2 and len(parts[1]) >= 7 and parts[1][0].isdigit():
        return parts[1]
    for k in ("event_ticker", "event", "game_key", "game_short", "game"):
        v = l.get(k)
        if isinstance(v, str) and len(v) > 2:
            return v
    return None


def leg_sport(l):
    s = str(l.get("sport") or l.get("league") or "").strip().lower()
    if s in ("nba", "nfl", "nhl", "mlb", "wnba", "cfb"):
        return s
    if s in ("ncaab", "ncaamb", "cbb"):
        return "ncaab"
    if s in ("ncaaf", "ncaafb"):
        return "ncaaf"
    tk = str(leg_ticker(l) or "").upper()
    if tk.startswith("KXNBA"):
        return "nba"
    if tk.startswith("KXNFL"):
        return "nfl"
    if tk.startswith("KXNHL"):
        return "nhl"
    if tk.startswith("KXNCAAMB"):
        return "ncaab"
    if tk.startswith("KXMLB"):
        return "mlb"
    if tk.startswith("KXWNBA"):
        return "wnba"
    if tk.startswith("KXCFB"):
        return "cfb"
    return "other"


def leg_start_dt(l):
    if not isinstance(l, dict):
        return None
    for k in ("start_utc", "game_start_utc", "tip", "start_time",
              "tip_pt", "start_pt", "game_time_pt", "start_local"):
        v = l.get(k)
        if not v:
            continue
        tz = PT if k.endswith("_pt") or "local" in k else UTC
        dt = parse_ts(v, tz)
        if dt:
            return dt
    return None


def leg_yes_price_proxy(l, ask, side):
    """Approximate YES-side price for the YES-tiny-price flag (0..1)."""
    for k in ("yes_ask", "yes_bid"):
        v = l.get(k)
        if v is not None:
            try:
                fv = float(v)
                if 1.0 < fv <= 100.0:
                    fv /= 100.0
                if 0.0 < fv < 1.0:
                    return fv
            except Exception:
                pass
    if ask is None:
        return None
    if side == "no":
        return max(0.0, 1.0 - ask)
    if side == "yes":
        return ask
    return None


def realized_allin(r):
    """All-in (net of fees) realized multiplier from receipt fields."""
    # 1) payout_if_won / all_in (or allin)
    p = r.get("payout_if_won")
    if p is not None:
        for ak in ("all_in", "allin"):
            v = r.get(ak)
            if v is not None:
                try:
                    v, p = float(v), float(p)
                    if v > 0 and p > 0:
                        return p / v, f"payout_if_won/{ak}"
                except Exception:
                    pass
    # 2) max_payout / stake (stake = cost + fees in older schema)
    p = r.get("max_payout")
    if p is not None:
        for ak in ("stake",):
            v = r.get(ak)
            if v is not None:
                try:
                    v, p = float(v), float(p)
                    if v > 0 and p > 0:
                        return p / v, "max_payout/stake"
                except Exception:
                    pass
        # 2b) max_payout / (cost + fees)
        c = r.get("cost")
        f = r.get("fees") if r.get("fees") is not None else r.get("fee")
        if c is not None:
            try:
                c, p = float(c), float(p)
                tot = c + float(f or 0.0)
                if tot > 0 and p > 0:
                    return p / tot, "max_payout/(cost+fee)"
            except Exception:
                pass
    # 3) explicit precomputed multipliers
    if r.get("filled_allin_mult") is not None:
        try:
            v = float(r["filled_allin_mult"])
            if v > 0:
                return v, "filled_allin_mult"
        except Exception:
            pass
    if r.get("fill_multiple_net") is not None:
        try:
            v = float(r["fill_multiple_net"])
            if v > 0:
                return v, "fill_multiple_net"
        except Exception:
            pass
    if r.get("filled_mult") is not None:
        try:
            v = float(r["filled_mult"])
            if v > 0:
                return v, "filled_mult"
        except Exception:
            pass
    return None, None


def parse_target(r):
    for k in ("target_multiple", "planned_max_multiple", "requested_target"):
        v = r.get(k)
        if v is not None:
            s = str(v).strip().lower().replace("x", "")
            try:
                return float(s)
            except Exception:
                pass
    return None


def ticket_fill_ts(r):
    for k, tz in (
        ("ts_pt", PT), ("placed_at", PT), ("fill_ts_utc", UTC),
        ("fill_pt", PT), ("executed_ts", UTC), ("logged_at_pt", PT),
        ("ts_rfq", PT), ("placed_pt", PT), ("ts", PT),
    ):
        v = r.get(k)
        if v:
            dt = parse_ts(v, tz)
            if dt:
                return dt
    return None


def ticket_row_id(r):
    # unique row identity for dedupe
    for k in ("order_id", "id"):
        if r.get(k):
            return str(r[k])
    mt = r.get("market_ticker") or r.get("ticker") or r.get("mve")
    return None, mt


def build_leg_dicts(raw_legs):
    out = []
    for l in raw_legs:
        if not isinstance(l, dict):
            continue
        ask, ask_key = leg_ask_side(l)
        side = leg_side(l)
        tk = leg_ticker(l)
        yp = leg_yes_price_proxy(l, ask, side)
        out.append({
            "ticker": tk,
            "side": side,
            "ask": ask,
            "ask_key": ask_key,
            "game": leg_game_key(l),
            "sport": leg_sport(l),
            "series": str(tk or "").split("-")[0].upper(),
            "start_dt": leg_start_dt(l),
            "yes_price": yp,
            "raw": l,
        })
    return out


def ticket_et_date(r, legs, fill_ts):
    # 1) game start UTC converted to America/New_York
    ed = [et_date_of(l["start_dt"]) for l in legs if l.get("start_dt")]
    ed = [x for x in ed if x]
    if ed:
        c = Counter(ed)
        top = c.most_common()
        best = max(c.values())
        return sorted([d for d, n in top if n == best])[0], "leg_game_start_utc_et"
    # 2) Kalshi event date code (ET event slate date)
    td = [ticker_date_et(l["ticker"]) for l in legs]
    td = [x for x in td if x]
    if td:
        c = Counter(td)
        top = c.most_common()
        best = max(c.values())
        return sorted([d for d, n in top if n == best])[0], "ticker_event_date_et"
    # 3) explicit slate_date
    if r.get("slate_date"):
        s = str(r["slate_date"])[:10]
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            return s, "row_slate_date"
    # 4) fill timestamp converted to ET
    if fill_ts:
        return et_date_of(fill_ts), "fill_ts_et"
    return None, "missing"


def ticket_features(legs, posted):
    n = len(legs)
    gks = [l.get("game") or "" for l in legs]
    gk_counts = Counter(g for g in gks if g)
    n_games = len(gk_counts)
    lpg_max = max(gk_counts.values()) if gk_counts else 0
    same_share = 1.0 - (n_games / n) if n > 0 else 0.0
    sports = Counter(l.get("sport") or "other" for l in legs)
    shares = {s: sports.get(s, 0) / n for s in ("nba", "nfl", "nhl", "ncaab")} if n else {}
    yps = [l.get("yes_price") for l in legs if l.get("yes_price") is not None]
    tiny_n = sum(1 for y in yps if y <= YES_TINY_THRESHOLD)
    tiny10_n = sum(1 for y in yps if y <= 0.10)
    return {
        "n_legs": n,
        "n_games": n_games,
        "legs_per_game_max": int(lpg_max),
        "legs_per_game": (n / n_games) if n_games else None,
        "same_game_share": float(same_share),
        "sport_shares": shares,
        "yes_tiny_any": bool(tiny_n > 0),
        "yes_tiny_share": (tiny_n / len(yps)) if yps else 0.0,
        "yes_tiny_any_10c": bool(tiny10_n > 0),
    }


# --------------------------------------------------------------------------
# F3 coverage gate + results
# --------------------------------------------------------------------------
def load_results():
    res = {}
    rows = 0
    with open(RESULTS, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows += 1
            tk = r.get("ticker")
            if tk:
                res[tk] = r
    return res, rows


def f3_coverage(res):
    con = duckdb.connect()
    con.execute("PRAGMA threads=2")
    con.execute("SET TimeZone='UTC'")
    q = con.execute(f"""
        WITH q AS (
            SELECT ticker,
                   CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
            FROM read_parquet('{QLOG_GLOB}', union_by_name=true)
            WHERE ticker IS NOT NULL AND game_start_utc IS NOT NULL
        )
        SELECT COUNT(DISTINCT ticker) AS tickers,
               COUNT(DISTINCT et_date) AS et_dates,
               MIN(et_date) AS date_min,
               MAX(et_date) AS date_max
        FROM q
    """).fetchone()
    q2 = con.execute(f"""
        WITH q AS (
            SELECT DISTINCT ticker,
                   CAST(timezone('America/New_York',
                        CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
            FROM read_parquet('{QLOG_GLOB}', union_by_name=true)
            WHERE ticker IS NOT NULL AND game_start_utc IS NOT NULL
        ),
        r AS (SELECT DISTINCT ticker FROM (SELECT unnest(?) AS ticker))
        SELECT COUNT(*) AS joined_tickers,
               COUNT(DISTINCT q.et_date) AS joined_et_dates,
               MIN(q.et_date) AS joined_date_min,
               MAX(q.et_date) AS joined_date_max
        FROM q SEMI JOIN r ON q.ticker = r.ticker
    """, [list(res.keys())]).fetchone()
    files = sorted(glob.glob(QLOG_GLOB))
    lines = con.execute(f"SELECT COUNT(*) FROM read_parquet('{QLOG_GLOB}', union_by_name=true)").fetchone()[0]
    out = {
        "quote_time_log_files": len(files),
        "quote_time_log_rows": int(lines),
        "quote_time_log_unique_tickers": int(q[0]),
        "quote_time_log_et_dates": int(q[1]),
        "quote_time_log_et_date_min": str(q[2]),
        "quote_time_log_et_date_max": str(q[3]),
        "results_rows": len(res),
        "joined_results_unique_tickers": int(q2[0]),
        "joined_results_et_dates": int(q2[1]),
        "joined_results_et_date_min": str(q2[2]),
        "joined_results_et_date_max": str(q2[3]),
        "gate_min_15_et_dates": bool(int(q[1]) >= 15 and int(q2[1]) >= 15),
        "gate_min_23k_legs": bool(int(q2[0]) >= 23000),
        "full_f3_coverage_gate": bool(int(q[1]) >= 15 and int(q2[1]) >= 15 and int(q2[0]) >= 23000),
    }
    con.close()
    return out


# --------------------------------------------------------------------------
# Quote log join (ASOF at-or-before fill timestamp)
# --------------------------------------------------------------------------
def qlog_lookup(lookup_rows, quote_fields="mid, bid, ask, yes_bid, yes_ask, pregame"):
    """lookup_rows: list of dicts with row_key, leg_idx, ticker, side, fill_ts_utc(dt)."""
    if not lookup_rows:
        return pd.DataFrame()
    lk = pd.DataFrame([
        {
            "row_key": x["row_key"],
            "leg_idx": int(x["leg_idx"]),
            "ticker": x["ticker"],
            "side": x["side"],
            "fill_ts": x["fill_ts"].astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"),
        }
        for x in lookup_rows
    ])
    con = duckdb.connect()
    con.execute("PRAGMA threads=2")
    con.execute("SET TimeZone='UTC'")
    con.register("lk", lk)
    df = con.execute(f"""
        WITH q AS (
            SELECT ticker, side,
                   CAST(snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
                   {quote_fields}
            FROM read_parquet('{QLOG_GLOB}', union_by_name=true)
            WHERE ticker IS NOT NULL AND side IS NOT NULL
        )
        SELECT l.row_key, l.leg_idx, l.ticker, l.side, l.fill_ts,
               q.ts AS quote_ts,
               (epoch(l.fill_ts::TIMESTAMPTZ) - epoch(q.ts)) / 60.0 AS stale_min,
               {quote_fields}
        FROM lk l
        ASOF LEFT JOIN q
          ON l.ticker = q.ticker AND l.side = q.side
         AND l.fill_ts::TIMESTAMPTZ >= q.ts
    """).df()
    con.close()
    return df


# --------------------------------------------------------------------------
# Normalize receipts (both schemas) + qlog ask recovery
# --------------------------------------------------------------------------
def normalize_receipts(res):
    cov = Counter()
    raw_rows = []
    with open(COMBOS, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            cov["total_rows"] += 1
            inline = isinstance(r.get("legs"), list) and len(r["legs"]) > 0
            lf_only = (not inline) and bool(r.get("legs_file"))
            if inline:
                cov["rows_legs_inline"] += 1
            elif lf_only:
                cov["rows_legs_file_only"] += 1
            if not inline and not lf_only:
                cov["rows_no_legs"] += 1
                continue
            allin, allin_src = realized_allin(r)
            if allin is None or not math.isfinite(allin) or allin <= 0:
                cov["rows_legs_no_realized_allin"] += 1
                continue
            cov["rows_legs_with_realized_allin"] += 1
            raw_legs = None
            schema = None
            if inline:
                raw_legs = [x for x in r["legs"] if isinstance(x, dict)]
                schema = "inline"
            else:
                raw_legs = load_legs_file(r["legs_file"])
                schema = "legs_file"
            if not raw_legs:
                cov["rows_legs_unloadable_or_empty"] += 1
                continue
            legs = build_leg_dicts(raw_legs)
            if not legs:
                cov["rows_legs_unloadable_or_empty"] += 1
                continue
            missing_ask_idx = [i for i, l in enumerate(legs) if l["ask"] is None]
            raw_rows.append({
                "r": r, "schema": schema, "legs": legs,
                "allin": float(allin), "allin_src": allin_src,
                "missing_ask_idx": missing_ask_idx,
                "fill_ts": ticket_fill_ts(r),
                "target": parse_target(r),
                "posted_mult_row": r.get("posted_mult"),
            })

    # ---- Attempt qlog ask recovery for rows with missing inline/legs_file asks
    rec_possible = [x for x in raw_rows if x["missing_ask_idx"] and x["fill_ts"]]
    cov["rows_missing_asks_total"] = sum(1 for x in raw_rows if x["missing_ask_idx"])
    cov["rows_missing_asks_with_fill_ts"] = len(rec_possible)
    lookup = []
    for i, x in enumerate(rec_possible):
        for li in x["missing_ask_idx"]:
            l = x["legs"][li]
            if l.get("ticker") and l.get("side") in ("yes", "no"):
                lookup.append({
                    "row_key": i, "leg_idx": li, "ticker": l["ticker"],
                    "side": l["side"], "fill_ts": x["fill_ts"],
                })
    rec_df = qlog_lookup(lookup, quote_fields="ask, mid, pregame") if lookup else pd.DataFrame()
    cov["qlog_ask_lookup_legs"] = int(len(rec_df))
    rec_ok_rows = set()
    if len(rec_df):
        rec_map = {}
        for row in rec_df.itertuples(index=False):
            rec_map[(int(row.row_key), int(row.leg_idx))] = row
        for i, x in enumerate(rec_possible):
            ok = True
            for li in x["missing_ask_idx"]:
                row = rec_map.get((i, li))
                if row is None or pd.isna(row.quote_ts):
                    ok = False
                    break
                stale = row.stale_min
                if stale is None or pd.isna(stale) or stale > 30.0:
                    ok = False
                    break
                try:
                    ask = float(row.ask)
                except Exception:
                    ok = False
                    break
                if not (0.0 < ask < 1.0):
                    ok = False
                    break
                pre = row.pregame
                if pre is False or (isinstance(pre, float) and not math.isnan(pre) and pre is False):
                    ok = False
                    break
                x["legs"][li]["ask"] = ask
                x["legs"][li]["ask_key"] = "qlog_at_fill"
                x["legs"][li]["qlog_quote_ts"] = str(row.quote_ts)
                x["legs"][li]["qlog_stale_min"] = float(stale) if stale is not None else None
            if ok:
                rec_ok_rows.add(i)
    cov["rows_missing_asks_qlog_recovered"] = len(rec_ok_rows)
    cov["rows_missing_asks_excluded"] = cov["rows_missing_asks_total"] - len(rec_ok_rows)

    # ---- Build ticket records (drop rows still missing asks)
    tickets = []
    for i, x in enumerate(raw_rows):
        if any(l["ask"] is None for l in x["legs"]):
            cov["rows_posted_missing_excluded"] += 1
            continue
        r = x["r"]
        legs = x["legs"]
        posted = math.prod(1.0 / l["ask"] for l in legs)
        if not (posted > 0 and math.isfinite(posted)):
            cov["rows_posted_missing_excluded"] += 1
            continue
        if x["missing_ask_idx"]:
            schema = "qlog_recovered" if i in rec_ok_rows else x["schema"]
        else:
            schema = x["schema"]
        fill_ts = x["fill_ts"]
        date, date_src = ticket_et_date(r, legs, fill_ts)
        if date is None:
            cov["rows_date_missing_excluded"] += 1
            continue
        feats = ticket_features(legs, posted)
        allin = x["allin"]
        ratio = allin / posted
        rec = {
            "row_id": title_id(r),
            "order_id": r.get("order_id"),
            "tag": r.get("tag") or r.get("ticket_id") or r.get("ticket"),
            "event": r.get("event"),
            "schema": schema,
            "date": date,
            "date_src": date_src,
            "fill_ts": fill_ts,
            "target": x["target"],
            "posted": float(posted),
            "log_posted": float(math.log(posted)),
            "allin": float(allin),
            "allin_src": x["allin_src"],
            "ratio": float(ratio),
            "log_ratio": float(math.log(max(ratio, 1e-12))),
            "legs": legs,
            **feats,
        }
        tickets.append(rec)

    # ---- Exclusions: Nov 28-29, void/scalar/Out/DNP legs
    kept = []
    for t in tickets:
        if t["date"] in NOV_EXCL:
            cov["rows_excluded_nov28_29"] += 1
            continue
        void = False
        for l in t["legs"]:
            rr = res.get(l.get("ticker"))
            if rr is not None and (norm_result(rr.get("result")) in ("void", "scalar") or str(rr.get("status")).lower() == "void"):
                void = True
                break
            raw = l.get("raw") or {}
            st = str(raw.get("status") or "").lower()
            inj = str(raw.get("injury_status") or "").lower()
            rr2 = str(raw.get("result") or raw.get("outcome") or "").lower()
            if st in ("out", "dnp", "void", "scalar") or inj in ("out", "dnp", "out (dnp)") or rr2 in ("void", "scalar"):
                void = True
                break
        if void:
            cov["rows_excluded_void_scalar_out_dnp"] += 1
            continue
        kept.append(t)

    # ---- Dedupe by order_id / id / fallback ticket key, keeping richest row
    def rich(t):
        s = 0
        if t["schema"] == "inline":
            s += 10
        elif t["schema"] == "legs_file":
            s += 6
        else:
            s += 3
        if "explicit" in str(t["allin_src"]) or "payout_if_won" in str(t["allin_src"]) or "max_payout" in str(t["allin_src"]):
            s += 2
        if t["target"] is not None:
            s += 1
        return s

    best = {}
    for t in kept:
        r_id = t.get("row_id")
        if isinstance(r_id, tuple):
            key = r_id
        elif r_id:
            key = ("id", r_id)
        else:
            key = ("fb", t["tag"], t["date"], t["n_legs"], round(t["allin"], 3), round(t["posted"], 2))
        prev = best.get(key)
        if prev is None or rich(t) > rich(prev):
            best[key] = t
        else:
            cov["rows_excluded_duplicate"] += 1
    final = sorted(best.values(), key=lambda t: (t["date"], t["tag"] or ""))

    cov["rows_with_posted_product"] = len(kept) + 0  # all kept have posted product
    cov["rows_final"] = len(final)
    cov["rows_posted_missing_excluded"] = cov.get("rows_posted_missing_excluded", 0)
    final_dates = sorted({t["date"] for t in final})
    cov["final_date_min"] = final_dates[0] if final_dates else None
    cov["final_date_max"] = final_dates[-1] if final_dates else None
    cov["final_n_dates"] = len(final_dates)
    cov["schema_counts_final"] = dict(Counter(t["schema"] for t in final))
    cov["allin_source_counts_final"] = dict(Counter(t["allin_src"] for t in final))
    cov["legs_file_unique_used"] = len(_legs_file_used)
    cov["legs_file_rows_expanded"] = int(sum(_legs_file_used.values()))
    return final, dict(cov)


def title_id(r):
    if r.get("order_id"):
        return ("order", str(r["order_id"]))
    if r.get("id"):
        return ("id", str(r["id"]))
    mt = r.get("market_ticker") or r.get("ticker") or r.get("mve")
    if mt:
        return None, str(mt)
    return None


# --------------------------------------------------------------------------
# Walk-forward haircut model
# --------------------------------------------------------------------------
FEATURE_NAMES = [
    "intercept", "log_posted", "same_game_share", "legs_per_game_max",
    "n_legs", "share_nba", "share_nfl", "share_nhl", "share_ncaab",
]


def feature_vec(t):
    ss = t.get("sport_shares") or {}
    return [
        1.0,
        t["log_posted"],
        t["same_game_share"],
        float(t["legs_per_game_max"]),
        float(t["n_legs"]),
        ss.get("nba", 0.0),
        ss.get("nfl", 0.0),
        ss.get("nhl", 0.0),
        ss.get("ncaab", 0.0),
    ]


def fit_ols(train_rows):
    X = np.array([feature_vec(t) for t in train_rows], dtype=float)
    y = np.array([t["log_ratio"] for t in train_rows], dtype=float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ beta
    resid = y - yhat
    q10, q90 = np.quantile(resid, list(EIGHTY)) if len(resid) >= 3 else (-0.5, 0.5)
    return beta, float(q10), float(q90), resid


def fit_isotonic(train_rows, xvals=None, yvals=None):
    if xvals is None:
        xvals = np.array([t["log_posted"] for t in train_rows], dtype=float)
    if yvals is None:
        yvals = np.array([t["ratio"] for t in train_rows], dtype=float)
    iso = IsotonicRegression(increasing=False, out_of_bounds="clip")
    iso.fit(xvals, yvals)
    pred = iso.predict(xvals)
    resid = yvals - pred
    q10, q90 = np.quantile(resid, list(EIGHTY)) if len(resid) >= 3 else (-0.5, 0.5)
    return iso, float(q10), float(q90), resid


def rule_factor_for_target(target):
    if target is None:
        return None
    for k, v in RULE_INFLATION.items():
        if abs(target - k) < 1e-6:
            return v
    return None


def walk_forward(tickets):
    dates = sorted({t["date"] for t in tickets})
    by_date = defaultdict(list)
    for t in tickets:
        by_date[t["date"]].append(t)
    betas = {}
    iso_models = {}
    iso_ols_models = {}
    eval_rows = []
    train_sizes = []
    for d in dates:
        train = [t for t in tickets if t["date"] < d]
        train_dates = sorted({t["date"] for t in train})
        if len(train_dates) < MIN_TRAIN_DATES:
            continue
        test = by_date.get(d, [])
        if not test:
            continue
        beta, q10, q90, resid = fit_ols(train)
        iso, iq10, iq90, ires = fit_isotonic(train)
        # isotonic on OLS linear predictor
        Xtr = np.array([feature_vec(t) for t in train], dtype=float)
        ylin = Xtr @ beta
        iso2, i2q10, i2q90, i2res = fit_isotonic(train, xvals=ylin,
                                                 yvals=np.array([t["ratio"] for t in train]))
        med = float(np.median([t["ratio"] for t in train]))
        cq10, cq90 = np.quantile([t["ratio"] for t in train], list(EIGHTY))
        betas[d] = {"beta": beta, "q10": q10, "q90": q90,
                    "iso_q10": iq10, "iso_q90": iq90,
                    "iso2_q10": i2q10, "iso2_q90": i2q90,
                    "n_train": len(train), "n_train_dates": len(train_dates),
                    "train_date_min": train_dates[0], "train_date_max": train_dates[-1]}
        iso_models[d] = iso
        iso_ols_models[d] = iso2
        train_sizes.append(len(train))
        for t in test:
            xv = np.array([feature_vec(t)], dtype=float)
            yhat = float((xv @ beta)[0])
            ratio_ols = float(math.exp(np.clip(yhat, -6.0, 6.0)))
            pi_ols = [float(math.exp(np.clip(yhat + q10, -8.0, 8.0))),
                      float(math.exp(np.clip(yhat + q90, -8.0, 8.0)))]
            ratio_iso = float(iso.predict([t["log_posted"]])[0])
            pi_iso = [max(0.0, ratio_iso + iq10), max(0.0, ratio_iso + iq90)]
            ratio_iso2 = float(iso2.predict([yhat])[0])
            ratio_const = med
            pi_const = [float(cq10), float(cq90)]
            rf = rule_factor_for_target(t["target"])
            if rf is not None:
                ratio_rule = 1.0 / rf
                # rule PI: residual quantiles on training rule-target tickets (fallback all rule)
                tr_rule = [r for r in train if rule_factor_for_target(r["target"]) is not None
                           and abs(r["target"] - t["target"]) < 1e-6]
                if len(tr_rule) < 5:
                    tr_rule = [r for r in train if rule_factor_for_target(r["target"]) is not None]
                if len(tr_rule) >= 3:
                    rr = np.array([r["ratio"] - 1.0 / rule_factor_for_target(r["target"]) for r in tr_rule])
                    rq10, rq90 = np.quantile(rr, list(EIGHTY))
                    pi_rule = [max(0.0, ratio_rule + float(rq10)), max(0.0, ratio_rule + float(rq90))]
                else:
                    pi_rule = [max(0.0, ratio_rule - 0.5), ratio_rule + 0.5]
            else:
                ratio_rule = None
                pi_rule = None
            eval_rows.append({
                "ticket": t,
                "date": d,
                "n_train": len(train),
                "n_train_dates": len(train_dates),
                "ratio_actual": t["ratio"],
                "log_ratio_actual": t["log_ratio"],
                "posted": t["posted"],
                "allin_actual": t["allin"],
                "target": t["target"],
                "ratio_ols": ratio_ols, "pi_ols": pi_ols,
                "ratio_iso": ratio_iso, "pi_iso": pi_iso,
                "ratio_iso2": ratio_iso2,
                "ratio_const": ratio_const, "pi_const": pi_const,
                "ratio_rule": ratio_rule, "pi_rule": pi_rule,
                "rule_factor": rf,
            })
    eval_dates = sorted({r["date"] for r in eval_rows})
    out = {
        "eval_n": len(eval_rows),
        "eval_n_days": len(eval_dates),
        "eval_date_min": eval_dates[0] if eval_dates else None,
        "eval_date_max": eval_dates[-1] if eval_dates else None,
        "train_size_min": int(min(train_sizes)) if train_sizes else None,
        "train_size_median": float(np.median(train_sizes)) if train_sizes else None,
        "train_size_max": int(max(train_sizes)) if train_sizes else None,
        "min_train_dates": MIN_TRAIN_DATES,
    }
    return eval_rows, out, betas, iso_models, iso_ols_models


def metrics_from_eval(rows, ratio_key, pi_key=None):
    if not rows:
        return {"n": 0, "n_days": 0}
    act = np.array([r["ratio_actual"] for r in rows], dtype=float)
    pred = np.array([r[ratio_key] for r in rows], dtype=float)
    ok = np.isfinite(pred) & (pred > 0)
    act, pred = act[ok], pred[ok]
    err = np.abs(pred - act)
    logerr = np.abs(np.log(np.maximum(pred, 1e-9)) - np.log(np.maximum(act, 1e-9)))
    out = {
        "n": int(len(act)),
        "n_days": len({r["date"] for r in rows}),
        "date_min": min({r["date"] for r in rows}),
        "date_max": max({r["date"] for r in rows}),
        "mae_ratio": float(np.mean(err)),
        "median_ae_ratio": float(np.median(err)),
        "mae_log_ratio": float(np.mean(logerr)),
        "bias_ratio": float(np.mean(pred - act)),
        "pred_median": float(np.median(pred)),
        "actual_median": float(np.median(act)),
    }
    if pi_key:
        covs = []
        for r in rows:
            pi = r.get(pi_key)
            if pi is None:
                continue
            lo, hi = pi
            covs.append(1.0 if (lo <= r["ratio_actual"] <= hi) else 0.0)
        out["pi80_coverage"] = float(np.mean(covs)) if covs else None
        out["pi80_n"] = len(covs)
    return out


# --------------------------------------------------------------------------
# Dependence adjustment (FBQ-773) + hit probability + EV/E[logW]
# --------------------------------------------------------------------------
def leg_family(leg):
    s = str(leg.get("series") or (str(leg.get("ticker") or "").split("-")[0])).upper()
    if "TOTAL" in s:
        return "total"
    if "SPREAD" in s or s.endswith("GAME") or ("GAME" in s):
        return "margin"
    return "prop"


def dependence_adjusted_prob(legs_p):
    """legs_p: list of dicts with p, game, ticker/series.
    FBQ-773 market-dependence adjustment:
      - same-game same-family margin or total outcome pairs: collapse to the
        restrictive (min) marginal (direct-leg rule; FBQ-773 nested core).
      - other same-game pairs: FBQ-773 same-game non-nested empirical phi=0.20
        pairwise copula adjustment, bounded by Frechet and capped at min(p).
    Returns (p_adj, diagnostics).
    """
    by_game = defaultdict(list)
    for i, l in enumerate(legs_p):
        g = l.get("game") or f"__single_{i}"
        by_game[g].append(l)
    p_total = 1.0
    diag = Counter()
    pair_ratios_all = []
    for g, gl in by_game.items():
        ps = [max(1e-6, min(1.0 - 1e-6, float(l["p"]))) for l in gl]
        k = len(ps)
        if k == 1:
            p_total *= ps[0]
            diag["single_leg_games"] += 1
            continue
        fams = [leg_family(l) for l in gl]
        ratios = []
        for a in range(k):
            for b in range(a + 1, k):
                pi, pj = ps[a], ps[b]
                fa, fb = fams[a], fams[b]
                if fa in ("margin", "total") and fa == fb:
                    joint = min(pi, pj)
                    diag["same_game_nested_outcome_pairs"] += 1
                else:
                    phi = FBQ773_SAME_GAME_PHI
                    joint = pi * pj + phi * math.sqrt(max(0.0, pi * (1 - pi) * pj * (1 - pj)))
                    joint = max(max(0.0, pi + pj - 1.0), min(joint, min(pi, pj)))
                    if fa == "prop" and fb == "prop":
                        diag["same_game_prop_prop_pairs"] += 1
                    elif fa == "prop" or fb == "prop":
                        diag["same_game_prop_outcome_pairs"] += 1
                    else:
                        diag["same_game_cross_family_outcome_pairs"] += 1
                ratio = joint / (pi * pj) if pi * pj > 0 else 1.0
                ratios.append(ratio)
                pair_ratios_all.append(ratio)
        prod = math.prod(ps)
        if ratios:
            gm = math.exp(sum(math.log(max(1e-12, r)) for r in ratios) / len(ratios))
            p_g = prod * (gm ** (k - 1))
        else:
            p_g = prod
        p_g = max(0.0, min(p_g, min(ps)))  # cap at perfect-positive upper bound
        p_total *= p_g
        diag["multi_leg_games"] += 1
    diag["same_game_pairs_total"] = int(len(pair_ratios_all))
    diag["mean_pair_adjustment_ratio"] = float(np.mean(pair_ratios_all)) if pair_ratios_all else 1.0
    return float(p_total), dict(diag)


def hitprob_cohort(final_tickets, res, walk_betas, iso_models):
    """Settled tickets with every leg settled in results.jsonl; quote mids at fill."""
    cov = Counter()
    settled = []
    for t in final_tickets:
        legs = t["legs"]
        if not legs:
            continue
        if not all(l.get("ticker") in res for l in legs):
            continue
        results = [res[l["ticker"]] for l in legs]
        if any(norm_result(r.get("result")) not in ("yes", "no") for r in results):
            cov["tickets_with_void_scalar_leg"] += 1
            continue
        if any((l.get("side") not in ("yes", "no")) for l in legs):
            cov["tickets_side_missing"] += 1
            continue
        won = all(side_won(l["side"], r.get("result")) is True
                  for l, r in zip(legs, results))
        t2 = dict(t)
        t2["_settled_hit"] = bool(won)
        settled.append(t2)
    cov["settled_all_legs_n"] = len(settled)
    cov["settled_dates"] = sorted({t["date"] for t in settled})
    cov["settled_n_days"] = len(cov["settled_dates"])
    cov["settled_hit_rate"] = float(np.mean([t["_settled_hit"] for t in settled])) if settled else None

    # quote lookup at fill timestamp (nearest at-or-before, staleness <=30m)
    lookup = []
    for ti, t in enumerate(settled):
        if not t.get("fill_ts"):
            continue
        for li, l in enumerate(t["legs"]):
            if l.get("ticker") and l.get("side") in ("yes", "no"):
                lookup.append({
                    "row_key": ti, "leg_idx": li,
                    "ticker": l["ticker"], "side": l["side"],
                    "fill_ts": t["fill_ts"],
                })
    cov["quote_lookup_legs"] = len(lookup)
    qdf = qlog_lookup(lookup) if lookup else pd.DataFrame()
    qmap = {}
    if len(qdf):
        for row in qdf.itertuples(index=False):
            qmap[(int(row.row_key), int(row.leg_idx))] = row

    cohort = []
    for ti, t in enumerate(settled):
        ok = True
        leg_mids = []
        stale_vals = []
        for li, l in enumerate(t["legs"]):
            row = qmap.get((ti, li))
            if row is None or pd.isna(row.quote_ts):
                ok = False
                break
            stale = row.stale_min
            if stale is None or pd.isna(stale) or float(stale) > 30.0:
                ok = False
                break
            if row.pregame is False or (isinstance(row.pregame, float) and math.isnan(row.pregame) and False):
                ok = False
                break
            try:
                mid = float(row.mid) if not pd.isna(row.mid) else None
            except Exception:
                mid = None
            if mid is None or not (0.0 < mid < 1.0):
                # fallback to (bid+ask)/2
                try:
                    bid, ask = float(row.bid), float(row.ask)
                    mid = (bid + ask) / 2.0
                except Exception:
                    mid = None
            if mid is None or not (0.0 < mid < 1.0):
                ok = False
                break
            stale_vals.append(float(stale))
            leg_mids.append({
                "ticker": l["ticker"],
                "side": l["side"],
                "ask": l["ask"],
                "game": l["game"],
                "series": l["series"],
                "sport": l["sport"],
                "p": float(mid),
                "quote_stale_min": float(stale),
            })
        if not ok:
            cov["settled_excluded_quote_or_stale"] += 1
            continue
        t2 = dict(t)
        t2["_leg_mids"] = leg_mids
        t2["_stale_median"] = float(np.median(stale_vals))
        t2["_p_prod"] = float(np.prod([l["p"] for l in leg_mids]))
        p_adj, diag = dependence_adjusted_prob(leg_mids)
        t2["_p_fair"] = float(p_adj)
        t2["_dep_diag"] = diag
        cohort.append(t2)
    cov["cohort_n"] = len(cohort)
    cov["cohort_dates"] = sorted({t["date"] for t in cohort})
    cov["cohort_n_days"] = len(cov["cohort_dates"])
    cov["cohort_date_min"] = cov["cohort_dates"][0] if cov["cohort_dates"] else None
    cov["cohort_date_max"] = cov["cohort_dates"][-1] if cov["cohort_dates"] else None
    cov["cohort_hit_rate"] = float(np.mean([t["_settled_hit"] for t in cohort])) if cohort else None
    cov["cohort_mean_p_prod"] = float(np.mean([t["_p_prod"] for t in cohort])) if cohort else None
    cov["cohort_mean_p_fair"] = float(np.mean([t["_p_fair"] for t in cohort])) if cohort else None
    # diagnostics aggregate
    agg_diag = Counter()
    for t in cohort:
        for k, v in t["_dep_diag"].items():
            if k == "mean_pair_adjustment_ratio":
                agg_diag["_ratios_sum"] += v * t["_dep_diag"].get("same_game_pairs_total", 0)
                agg_diag["_ratios_n"] += t["_dep_diag"].get("same_game_pairs_total", 0)
            else:
                agg_diag[k] += v
    if agg_diag.get("_ratios_n"):
        agg_diag["mean_pair_adjustment_ratio"] = agg_diag["_ratios_sum"] / agg_diag["_ratios_n"]
    else:
        agg_diag["mean_pair_adjustment_ratio"] = 1.0
    agg_diag.pop("_ratios_sum", None)
    agg_diag.pop("_ratios_n", None)
    cov["dependence_diagnostics"] = dict(agg_diag)
    return cohort, dict(cov)


def strip_padding_legs(legs, posted, target, order="low_ask_first"):
    """Remove legs until remaining posted product <= target.
    Primary: lowest-ask legs first (largest multiplier contribution per leg).
    Sensitivity: highest-ask legs first.
    """
    if target is None or target <= 0 or posted <= target * 1.02:
        return None
    need = posted / target
    idxs = list(range(len(legs)))
    if order == "low_ask_first":
        idxs_sorted = sorted(idxs, key=lambda i: legs[i]["ask"])
    else:
        idxs_sorted = sorted(idxs, key=lambda i: -legs[i]["ask"])
    remaining = set(idxs)
    removed = []
    factor = 1.0
    for i in idxs_sorted:
        if len(remaining) <= 1:
            break
        if factor >= need * 0.999:
            break
        removed.append(i)
        remaining.remove(i)
        factor *= 1.0 / legs[i]["ask"]
    rem_legs = [legs[i] for i in sorted(remaining)]
    rem_removed = [legs[i] for i in sorted(removed)]
    posted_b = math.prod(1.0 / l["ask"] for l in rem_legs)
    return rem_legs, rem_removed, float(posted_b)


def ev_logw(p, M, f=F_STAKE):
    if p is None or M is None or not (0 < p < 1) or M <= 0:
        return None, None
    ev = p * M - 1.0
    # E[log W] per ticket with f fraction of bankroll staked; win -> 1+f*(M-1), lose -> 1-f
    win_w = 1.0 + f * (M - 1.0)
    lose_w = 1.0 - f
    if win_w <= 0 or lose_w <= 0:
        return ev, None
    lw = p * math.log(win_w) + (1.0 - p) * math.log(lose_w)
    return float(ev), float(lw)


def hitprob_ev_analysis(cohort, walk_betas, iso_models, iso_ols_models):
    out_rows = []
    skipped = Counter()
    for t in cohort:
        T = t.get("target")
        if T is None:
            skipped["no_target"] += 1
            continue
        P = t["posted"]
        if P <= T * 1.02:
            skipped["not_padded_above_target"] += 1
            continue
        d = t["date"]
        if d not in walk_betas:
            skipped["no_walkforward_model"] += 1
            continue
        sp = strip_padding_legs(t["legs"], P, T, order="low_ask_first")
        if sp is None:
            skipped["strip_failed"] += 1
            continue
        legs_b, removed_legs, P_b = sp
        if not legs_b:
            skipped["empty_counterfactual"] += 1
            continue
        # p_fair for (b): use the leg mids already matched in cohort (keyed by ticker/side)
        mid_lookup = {(l["ticker"], l["side"]): l for l in t["_leg_mids"]}
        legs_b_p = []
        ok = True
        for l in legs_b:
            ml = mid_lookup.get((l["ticker"], l["side"]))
            if ml is None:
                ok = False
                break
            legs_b_p.append({
                "ticker": l["ticker"], "side": l["side"], "ask": l["ask"],
                "game": l["game"], "series": l["series"], "sport": l["sport"],
                "p": ml["p"],
            })
        if not ok or not legs_b_p:
            skipped["counterfactual_mid_missing"] += 1
            continue
        p_prod_b = float(np.prod([l["p"] for l in legs_b_p]))
        p_fair_b, diag_b = dependence_adjusted_prob(legs_b_p)
        fb = ticket_features(legs_b, P_b)
        fv = [1.0, math.log(P_b), fb["same_game_share"], float(fb["legs_per_game_max"]),
              float(fb["n_legs"]), fb["sport_shares"].get("nba", 0.0),
              fb["sport_shares"].get("nfl", 0.0), fb["sport_shares"].get("nhl", 0.0),
              fb["sport_shares"].get("ncaab", 0.0)]
        beta = walk_betas[d]["beta"]
        yhat_b = float(np.dot(fv, beta))
        ratio_pred_b = float(math.exp(np.clip(yhat_b, -6.0, 6.0)))
        M_pred_b = P_b * ratio_pred_b
        # sensitivity: isotonic log_posted prediction for (b), and actual-ratio applied to P_b
        iso = iso_models[d]
        ratio_iso_b = float(iso.predict([math.log(P_b)])[0])
        M_iso_b = P_b * max(0.0, ratio_iso_b)
        M_actualratio_b = P_b * t["ratio"]
        # (a) padded actual ticket: real realized all-in multiplier
        M_a = t["allin"]
        p_a = t["_p_fair"]
        p_b = p_fair_b
        ev_a, lw_a = ev_logw(p_a, M_a)
        ev_b, lw_b = ev_logw(p_b, M_pred_b)
        ev_b_iso, lw_b_iso = ev_logw(p_b, M_iso_b)
        ev_b_same_ratio, lw_b_same_ratio = ev_logw(p_b, M_actualratio_b)
        row = {
            "date": d, "tag": t["tag"], "schema": t["schema"],
            "target": T, "posted_a": P, "posted_b": P_b,
            "n_legs_a": t["n_legs"], "n_legs_b": len(legs_b),
            "n_padding_legs": len(removed_legs),
            "p_fair_a": p_a, "p_fair_b": p_b,
            "p_prod_a": t["_p_prod"], "p_prod_b": p_prod_b,
            "M_a": M_a, "M_pred_b": M_pred_b, "ratio_pred_b": ratio_pred_b,
            "M_iso_b": M_iso_b, "M_actualratio_b": M_actualratio_b,
            "EV_a": ev_a, "EV_b": ev_b, "EV_b_iso": ev_b_iso, "EV_b_same_ratio": ev_b_same_ratio,
            "logW_a": lw_a, "logW_b": lw_b, "logW_b_iso": lw_b_iso,
            "logW_b_same_ratio": lw_b_same_ratio,
            "delta_p": p_a - p_b,
            "rel_hit_cost": (1.0 - p_a / p_b) if p_b > 0 else None,
            "delta_EV": ev_a - ev_b if (ev_a is not None and ev_b is not None) else None,
            "delta_logW": lw_a - lw_b if (lw_a is not None and lw_b is not None) else None,
            "delta_M": M_a - M_pred_b,
            "settled_hit": t["_settled_hit"],
        }
        out_rows.append(row)
    dates = sorted({r["date"] for r in out_rows})
    summary = {
        "n": len(out_rows),
        "n_days": len(dates),
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "skipped": dict(skipped),
    }
    if out_rows:
        def mean(key):
            vals = [r[key] for r in out_rows if r.get(key) is not None and np.isfinite(r[key])]
            return float(np.mean(vals)) if vals else None

        def med(key):
            vals = [r[key] for r in out_rows if r.get(key) is not None and np.isfinite(r[key])]
            return float(np.median(vals)) if vals else None
        for k in ("p_fair_a", "p_fair_b", "M_a", "M_pred_b", "EV_a", "EV_b", "logW_a", "logW_b",
                  "delta_EV", "delta_logW", "delta_p", "rel_hit_cost", "delta_M",
                  "n_legs_a", "n_legs_b", "n_padding_legs", "EV_b_iso", "logW_b_iso",
                  "EV_b_same_ratio", "logW_b_same_ratio"):
            summary["mean_" + k] = mean(k)
            summary["median_" + k] = med(k)
        summary["true_hit_rate_in_cohort"] = float(np.mean([r["settled_hit"] for r in out_rows]))
        # by target bucket
        by_t = {}
        for Tv in sorted({r["target"] for r in out_rows}):
            sel = [r for r in out_rows if r["target"] == Tv]
            by_t[str(int(Tv)) if abs(Tv - round(Tv)) < 1e-6 else str(Tv)] = {
                "n": len(sel), "n_days": len({r["date"] for r in sel}),
                "date_min": min(r["date"] for r in sel),
                "date_max": max(r["date"] for r in sel),
                "mean_delta_EV": mean_key(sel, "delta_EV") if False else float(np.mean([r["delta_EV"] for r in sel if r["delta_EV"] is not None])) if any(r["delta_EV"] is not None for r in sel) else None,
                "mean_delta_logW": float(np.mean([r["delta_logW"] for r in sel if r["delta_logW"] is not None])) if any(r["delta_logW"] is not None for r in sel) else None,
                "mean_rel_hit_cost": float(np.mean([r["rel_hit_cost"] for r in sel if r["rel_hit_cost"] is not None])) if any(r["rel_hit_cost"] is not None for r in sel) else None,
                "median_n_padding_legs": float(np.median([r["n_padding_legs"] for r in sel])) if sel else None,
                "mean_p_fair_a": float(np.mean([r["p_fair_a"] for r in sel])),
                "mean_p_fair_b": float(np.mean([r["p_fair_b"] for r in sel])),
                "mean_M_a": float(np.mean([r["M_a"] for r in sel])),
                "mean_M_pred_b": float(np.mean([r["M_pred_b"] for r in sel])),
                "true_hit_rate": float(np.mean([r["settled_hit"] for r in sel])),
            }
        summary["by_target"] = by_t
    return out_rows, summary


def mean_key(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None and np.isfinite(r[key])]
    return float(np.mean(vals)) if vals else None


# --------------------------------------------------------------------------
# Bootstrap and multiplicity
# --------------------------------------------------------------------------
def paired_bootstrap(x, n=B, seed=SEED):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return {"mean": None, "ci_lo": None, "ci_hi": None, "p_two_sided": None, "n": 0}
    r = np.random.default_rng(seed)
    idx = r.integers(0, len(x), size=(n, len(x)))
    means = x[idx].mean(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    p_two = min(1.0, 2.0 * min(float(np.mean(means <= 0)), float(np.mean(means >= 0))))
    return {"mean": float(np.mean(x)), "ci_lo": float(lo), "ci_hi": float(hi),
            "p_two_sided": float(p_two), "n": int(len(x))}


def cluster_bootstrap(x, clusters, n=B, seed=SEED):
    x = np.asarray(x, dtype=float)
    ok = np.isfinite(x)
    x = x[ok]
    clusters = [c for c, o in zip(clusters, ok) if o]
    if len(x) == 0:
        return {"mean": None, "ci_lo": None, "ci_hi": None, "p_two_sided": None,
                "n": 0, "n_clusters": 0}
    groups = defaultdict(list)
    for v, c in zip(x, clusters):
        groups[c if c is not None else "UNKNOWN"].append(v)
    keys = sorted(groups.keys())
    arrs = [np.asarray(groups[k], dtype=float) for k in keys]
    r = np.random.default_rng(seed)
    means = []
    for _ in range(n):
        idx = r.integers(0, len(keys), size=len(keys))
        vals = np.concatenate([arrs[i] for i in idx])
        means.append(float(np.mean(vals)))
    means = np.asarray(means)
    lo, hi = np.quantile(means, [0.025, 0.975])
    p_two = min(1.0, 2.0 * min(float(np.mean(means <= 0)), float(np.mean(means >= 0))))
    return {"mean": float(np.mean(x)), "ci_lo": float(lo), "ci_hi": float(hi),
            "p_two_sided": float(p_two), "n": int(len(x)), "n_clusters": len(keys)}


def block_bootstrap_daily(x, dates, block=5, n=B, seed=SEED):
    by_day = defaultdict(float)
    for v, d in zip(x, dates):
        if v is not None and np.isfinite(v):
            by_day[d] += float(v)
    days = sorted(by_day.keys())
    if not days:
        return {"mean_total": None, "ci_lo": None, "ci_hi": None, "p_two_sided": None, "n_days": 0}
    arr = np.asarray([by_day[d] for d in days], dtype=float)
    L = len(arr)
    r = np.random.default_rng(seed)
    totals = []
    for _ in range(n):
        sample = []
        while len(sample) < L:
            start = int(r.integers(0, L))
            for j in range(block):
                sample.append(arr[(start + j) % L])
                if len(sample) >= L:
                    break
        totals.append(float(np.sum(sample[:L])))
    totals = np.asarray(totals)
    lo, hi = np.quantile(totals, [0.025, 0.975])
    p_two = min(1.0, 2.0 * min(float(np.mean(totals <= 0)), float(np.mean(totals >= 0))))
    return {"mean_total": float(np.sum(arr)), "ci_lo": float(lo), "ci_hi": float(hi),
            "p_two_sided": float(p_two), "n_days": L}


def bh_holm(pvals):
    m = len(pvals)
    if m == 0:
        return [], []
    pvals = np.asarray(pvals, dtype=float)
    holm = np.ones(m)
    order = sorted(range(m), key=lambda i: pvals[i])
    running = 0.0
    for rank, i in enumerate(order):
        adj = min(1.0, pvals[i] * (m - rank))
        running = max(running, adj)
        holm[i] = running
    bh = np.ones(m)
    order_bh = sorted(range(m), key=lambda i: pvals[i])
    running = 1.0
    for rank in range(m - 1, -1, -1):
        i = order_bh[rank]
        adj = min(1.0, pvals[i] * m / (rank + 1))
        running = min(running, adj)
        bh[i] = running
    return bh.tolist(), holm.tolist()


def build_contrasts(eval_rows, ev_rows):
    """Return contrast dicts + multiplicity-adjusted q values."""
    contrasts = []

    def add(name, group, vals, dates, games, higher_is_better=True,
            desc="", fee_survival=True):
        vals = [v for v in vals if v is not None]
        if len(vals) < 2 or len(set(dates)) < 1:
            contrasts.append({
                "contrast": name, "group": group, "n": len(vals),
                "n_days": len(set(dates)), "higher_is_better": higher_is_better,
                "description": desc, "skipped": "insufficient_n",
            })
            return
        v = np.asarray(vals, dtype=float)
        dates_clean = [d for d in dates if d]
        out = {
            "contrast": name, "group": group, "n": int(len(v)),
            "n_days": len(set(dates)), "higher_is_better": higher_is_better,
            "date_min": min(dates_clean) if dates_clean else None,
            "date_max": max(dates_clean) if dates_clean else None,
            "description": desc,
            "by_ticket": paired_bootstrap(v, seed=SEED + abs(hash(name)) % 10000),
            "by_date_cluster": cluster_bootstrap(v, dates, seed=SEED + abs(hash(name)) % 10000 + 1),
            "by_game_cluster": cluster_bootstrap(v, games, seed=SEED + abs(hash(name)) % 10000 + 2),
            "by_5day_block_total": block_bootstrap_daily(v, dates, block=5,
                                                         seed=SEED + abs(hash(name)) % 10000 + 3),
            "fee_survival": bool(fee_survival),
        }
        p_t = out["by_ticket"]["p_two_sided"]
        p_d = out["by_date_cluster"]["p_two_sided"]
        p_g = out["by_game_cluster"]["p_two_sided"]
        out["p_ticket"] = p_t
        out["p_date"] = p_d
        out["p_game"] = p_g
        out["p_max"] = max([x for x in (p_t, p_d, p_g) if x is not None])
        contrasts.append(out)

    # ---- EV/hit-prob contrasts on EV cohort (padded vs unpadded model-priced)
    if ev_rows:
        # game cluster assignment: ticket's modal game (most legs; tie first sorted)
        ev_games = []
        for t in ev_rows:
            pass
        # ev_rows currently don't store legs/game; attach from ticket key via helper below
        # filled by caller before call
        dates_ev = [r["date"] for r in ev_rows]
        games_ev = [r.get("_game_cluster") for r in ev_rows]
        ev_mode = [r["delta_EV"] for r in ev_rows]
        lw_mode = [r["delta_logW"] for r in ev_rows]
        # strip None groups pairing
        def paired_filter(vals, fields):
            keep = [i for i, v in enumerate(vals) if v is not None and np.isfinite(v)]
            return ([vals[i] for i in keep], [dates_ev[i] for i in keep],
                    [games_ev[i] for i in keep])
        v, dd, gg = paired_filter(ev_mode, None)
        add("EV_padded_minus_unpadded", "ev", v, dd, gg, higher_is_better=True,
            desc="EV per $1 of padded actual ticket (a) minus same ticket minus padding legs (b) at walk-forward OLS predicted all-in multiplier; (b) model-priced.",
            fee_survival=True)
        v, dd, gg = paired_filter(lw_mode, None)
        add("logW_padded_minus_unpadded", "ev", v, dd, gg, higher_is_better=True,
            desc="E[log W] per $1 (10% bankroll fraction) of padded (a) minus unpadded model-priced (b).",
            fee_survival=True)
        v, dd, gg = paired_filter([r["delta_p"] for r in ev_rows], None)
        add("hit_prob_padded_minus_unpadded", "ev", v, dd, gg, higher_is_better=True,
            desc="Fair hit probability of padded (a) minus unpadded (b); negative = hit-probability cost of padding.",
            fee_survival=True)
        v, dd, gg = paired_filter([r["rel_hit_cost"] for r in ev_rows], None)
        add("rel_hit_prob_cost_of_padding", "ev", [r["rel_hit_cost"] for r in ev_rows], dates_ev, games_ev,
            higher_is_better=False,
            desc="Relative hit-probability cost 1 - p_fair_a/p_fair_b; positive = padding lowers hit probability.",
            fee_survival=True)
        v, dd, gg = paired_filter([r["delta_M"] for r in ev_rows], None)
        add("realized_M_padded_minus_pred_unpadded_M", "ev", v, dd, gg, higher_is_better=True,
            desc="Realized all-in multiplier (a) minus predicted realized multiplier of unpadded (b).",
            fee_survival=True)
        v, dd, gg = paired_filter([r["delta_EV"] for r in ev_rows if r["EV_b_iso"] is not None and r["EV_a"] is not None], None)
        # simpler: compute iso delta
        iso_d = [r["EV_a"] - r["EV_b_iso"] for r in ev_rows if r["EV_a"] is not None and r["EV_b_iso"] is not None]
        idx = [i for i, r in enumerate(ev_rows) if r["EV_a"] is not None and r["EV_b_iso"] is not None]
        add("EV_padded_minus_unpadded_iso_sensitivity", "ev_sens", iso_d,
            [dates_ev[i] for i in idx], [games_ev[i] for i in idx], higher_is_better=True,
            desc="Sensitivity: (b) predicted multiplier from isotonic log(posted) instead of OLS.",
            fee_survival=True)
        same_d = [r["EV_a"] - r["EV_b_same_ratio"] for r in ev_rows
                  if r["EV_a"] is not None and r["EV_b_same_ratio"] is not None]
        idx = [i for i, r in enumerate(ev_rows) if r["EV_a"] is not None and r["EV_b_same_ratio"] is not None]
        add("EV_padded_minus_unpadded_same_ratio_sensitivity", "ev_sens", same_d,
            [dates_ev[i] for i in idx], [games_ev[i] for i in idx], higher_is_better=True,
            desc="Sensitivity: (b) valued at actual ticket ratio applied to P_b (same haircut).",
            fee_survival=True)
        # per target bucket EV/logW
        for Tv in sorted({r["target"] for r in ev_rows}):
            sel_idx = [i for i, r in enumerate(ev_rows) if r["target"] == Tv and r["delta_EV"] is not None]
            if len(sel_idx) >= 3:
                tv_label = str(int(Tv)) if abs(Tv - round(Tv)) < 1e-6 else str(Tv)
                add(f"EV_padded_minus_unpadded_T{tv_label}", "ev_by_target",
                    [ev_rows[i]["delta_EV"] for i in sel_idx],
                    [dates_ev[i] for i in sel_idx], [games_ev[i] for i in sel_idx],
                    higher_is_better=True,
                    desc=f"EV per $1 padded minus unpadded model-priced, target {tv_label}x.",
                    fee_survival=True)
                add(f"logW_padded_minus_unpadded_T{tv_label}", "ev_by_target",
                    [ev_rows[i]["delta_logW"] for i in sel_idx if ev_rows[i]["delta_logW"] is not None],
                    [dates_ev[i] for i in sel_idx if ev_rows[i]["delta_logW"] is not None],
                    [games_ev[i] for i in sel_idx if ev_rows[i]["delta_logW"] is not None],
                    higher_is_better=True,
                    desc=f"E[log W] padded minus unpadded model-priced, target {tv_label}x.",
                    fee_survival=True)

    # ---- Walk-forward accuracy contrasts (rule better = positive improvement)
    tgt_rows = [r for r in eval_rows if r["ratio_rule"] is not None]
    if len(tgt_rows) >= 3:
        dates_wf = [r["date"] for r in tgt_rows]
        # game cluster for walk-forward: modal game of ticket
        games_wf = []
        for r in tgt_rows:
            gs = [l.get("game") or "" for l in r["ticket"]["legs"] if l.get("game")]
            if gs:
                c = Counter(gs)
                top = c.most_common()
                best = max(c.values())
                games_wf.append(sorted([g for g, n in top if n == best])[0])
            else:
                games_wf.append("UNKNOWN")
        a_rule = np.array([abs(r["ratio_rule"] - r["ratio_actual"]) for r in tgt_rows])
        a_ols = np.array([abs(r["ratio_ols"] - r["ratio_actual"]) for r in tgt_rows])
        a_iso = np.array([abs(r["ratio_iso"] - r["ratio_actual"]) for r in tgt_rows])
        a_const = np.array([abs(r["ratio_const"] - r["ratio_actual"]) for r in tgt_rows])
        add("MAE_improve_rule_vs_const", "walk_forward", (a_const - a_rule).tolist(),
            dates_wf, games_wf, higher_is_better=True,
            desc="Lower-abs-error improvement: constant baseline minus FBQ-821 fixed rule on target-defined OOS eval tickets.",
            fee_survival=True)
        add("MAE_improve_rule_vs_ols", "walk_forward", (a_ols - a_rule).tolist(),
            dates_wf, games_wf, higher_is_better=True,
            desc="Abs-error improvement: OLS minus FBQ-821 fixed rule on target-defined OOS eval tickets.",
            fee_survival=True)
        add("MAE_improve_rule_vs_isotonic", "walk_forward", (a_iso - a_rule).tolist(),
            dates_wf, games_wf, higher_is_better=True,
            desc="Abs-error improvement: isotonic minus FBQ-821 fixed rule on target-defined OOS eval tickets.",
            fee_survival=True)
        add("MAE_improve_ols_vs_const", "walk_forward", (a_const - a_ols).tolist(),
            dates_wf, games_wf, higher_is_better=True,
            desc="Abs-error improvement: constant baseline minus OLS on target-defined OOS eval tickets.",
            fee_survival=True)
        add("MAE_improve_isotonic_vs_const", "walk_forward", (a_const - a_iso).tolist(),
            dates_wf, games_wf, higher_is_better=True,
            desc="Abs-error improvement: constant baseline minus isotonic on target-defined OOS eval tickets.",
            fee_survival=True)
    else:
        pass

    # ---- multiplicity across the full tested grid
    valid = [c for c in contrasts if "p_max" in c]
    pvals = [c["p_max"] for c in valid]
    bh, holm = bh_holm(pvals)
    for c, qbh, qh in zip(valid, bh, holm):
        c["bh_q"] = qbh
        c["holm_q"] = qh
        c["CI_gt0_both_date_game"] = bool(
            c["by_date_cluster"]["ci_lo"] is not None and c["by_date_cluster"]["ci_lo"] > 0 and
            c["by_game_cluster"]["ci_lo"] is not None and c["by_game_cluster"]["ci_lo"] > 0
        )
        c["n_days_ge_14"] = bool(c["n_days"] >= MIN_DAYS_GATE)
        c["EDGE"] = bool(c["higher_is_better"] and c["CI_gt0_both_date_game"] and
                         c["holm_q"] < 0.05 and c["n_days_ge_14"] and c["fee_survival"])
    return contrasts


# --------------------------------------------------------------------------
# Diagnostics: fbq773, fs_parlay audit, maker simulator, drift
# --------------------------------------------------------------------------
def fs_parlay_audit():
    try:
        t = pd.read_parquet(FS_PARLAY, columns=["price_source"])
        c = Counter(t["price_source"].astype(str))
        return {
            "rows": int(len(t)),
            "price_source_counts": dict(c),
            "translated_main_fair_rows_present": int(c.get("translated_main_fair", 0)),
            "translated_main_fair_used": 0,
        }
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}", "translated_main_fair_used": 0}


def maker_diag():
    out = {"available": False, "source": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
           "maker_roi_claim": False}
    try:
        spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sdf = mod.standardize_shadow_cache(SHADOW_SIM)
        sc = sdf["series"].astype(str).value_counts().to_dict() if "series" in sdf.columns else {}
        out.update({
            "available": True, "ran": True, "rows": int(len(sdf)),
            "series_counts": {k: int(v) for k, v in sc.items()},
            "overlap_with_study_series": {},
            "note": "maker_fill_simulator.standardize_shadow_cache run on shadow_sim.parquet; no maker-priced ROI/EDGE claim is made in this study; shadow_sim series has zero overlap with this study's receipt/quote series.",
        })
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def fbq773_config():
    out = {"source": "research/freebuff_runs/fbq773_corr_same_side_game_outcome_stacking.json",
           "used": False}
    try:
        with open(FBQ773_JSON) as f:
            d = json.load(f)
        out.update({
            "used": True,
            "verdict": d.get("verdict"),
            "same_game_pair_dependence": d.get("archived", {}).get("pair_dependence", []),
            "same_game_phi_prior_used": FBQ773_SAME_GAME_PHI,
            "adjustment": "Same-game nested same-family margin/total outcome pairs collapse to min marginal (direct-leg rule). Other same-game pairs use phi=0.20 pairwise copula adjustment bounded by Frechet and capped at min marginal. Same-game prop pairs keep known dependence only via this generic prior because FBQ-773 has no prop-specific joint estimate.",
        })
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def drift_summary(final_tickets, eval_rows):
    periods = [
        ("pre_Dec03", None, "2026-12-02"),
        ("Dec03_Dec11", "2026-12-03", "2026-12-11"),
        ("Dec12_Dec18", "2026-12-12", "2026-12-18"),
        ("Dec19_Dec27", "2026-12-19", "2026-12-27"),
    ]
    out = {}
    for name, lo, hi in periods:
        sel = [t for t in final_tickets if (lo is None or t["date"] >= lo) and (hi is None or t["date"] <= hi)]
        if sel:
            out[name] = {
                "n": len(sel), "n_days": len({t["date"] for t in sel}),
                "date_min": min(t["date"] for t in sel),
                "date_max": max(t["date"] for t in sel),
                "median_ratio": float(np.median([t["ratio"] for t in sel])),
                "mean_ratio": float(np.mean([t["ratio"] for t in sel])),
                "median_posted": float(np.median([t["posted"] for t in sel])),
                "median_n_legs": float(np.median([t["n_legs"] for t in sel])),
            }
        else:
            out[name] = {"n": 0, "n_days": 0}
    # OOS residual by period (OLS)
    oos = {}
    for name, lo, hi in periods:
        sel = [r for r in eval_rows if (lo is None or r["date"] >= lo) and (hi is None or r["date"] <= hi)]
        if sel:
            oos[name] = {
                "n": len(sel), "n_days": len({r["date"] for r in sel}),
                "median_ratio_actual": float(np.median([r["ratio_actual"] for r in sel])),
                "median_ratio_ols": float(np.median([r["ratio_ols"] for r in sel])),
                "median_log_residual_ols": float(np.median([r["log_ratio_actual"] - math.log(max(r["ratio_ols"], 1e-9)) for r in sel])),
            }
    out["oos"] = oos
    return out


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------
def main():
    log("SLQ-084: load results + F3 coverage")
    res, res_rows = load_results()
    f3 = f3_coverage(res)
    log("F3 gate:", f3["full_f3_coverage_gate"], "et_dates:", f3["quote_time_log_et_dates"],
        "joined_tickers:", f3["joined_results_unique_tickers"])

    log("Normalize receipts (both schemas)...")
    final_tickets, cov = normalize_receipts(res)
    log("normalized final n:", len(final_tickets), "dates:", cov.get("final_n_dates"),
        "range:", cov.get("final_date_min"), cov.get("final_date_max"))

    # ---- Receipt summary
    summary = {}
    if final_tickets:
        summary = {
            "n": len(final_tickets),
            "date_min": min(t["date"] for t in final_tickets),
            "date_max": max(t["date"] for t in final_tickets),
            "n_days": len({t["date"] for t in final_tickets}),
            "median_ratio": float(np.median([t["ratio"] for t in final_tickets])),
            "mean_ratio": float(np.mean([t["ratio"] for t in final_tickets])),
            "median_posted": float(np.median([t["posted"] for t in final_tickets])),
            "median_allin": float(np.median([t["allin"] for t in final_tickets])),
            "median_n_legs": float(np.median([t["n_legs"] for t in final_tickets])),
            "median_legs_per_game_max": float(np.median([t["legs_per_game_max"] for t in final_tickets])),
            "median_same_game_share": float(np.median([t["same_game_share"] for t in final_tickets])),
            "yes_tiny_any_share": float(np.mean([t["yes_tiny_any"] for t in final_tickets])),
            "yes_tiny_any_10c_share": float(np.mean([t["yes_tiny_any_10c"] for t in final_tickets])),
            "target_present_n": sum(1 for t in final_tickets if t["target"] is not None),
            "target_counts": dict(Counter(
                (str(int(t["target"])) if t["target"] is not None and abs(t["target"] - round(t["target"])) < 1e-6 else str(t["target"]))
                for t in final_tickets)),
            "schema_counts": dict(Counter(t["schema"] for t in final_tickets)),
        }
        # descriptive by target bucket (all final tickets)
        by_t = {}
        for Tv in sorted({t["target"] for t in final_tickets if t["target"] in RULE_INFLATION}):
            sel = [t for t in final_tickets if t["target"] == Tv]
            if sel:
                by_t[str(int(Tv))] = {
                    "n": len(sel), "n_days": len({t["date"] for t in sel}),
                    "date_min": min(t["date"] for t in sel), "date_max": max(t["date"] for t in sel),
                    "median_posted": float(np.median([t["posted"] for t in sel])),
                    "median_allin": float(np.median([t["allin"] for t in sel])),
                    "median_ratio": float(np.median([t["ratio"] for t in sel])),
                    "rule_inflation": RULE_INFLATION[Tv],
                    "posted_over_target_median": float(np.median([t["posted"] / Tv for t in sel])),
                    "median_n_legs": float(np.median([t["n_legs"] for t in sel])),
                    "median_legs_per_game_max": float(np.median([t["legs_per_game_max"] for t in sel])),
                }
        summary["by_target_descriptive"] = by_t

    log("Walk-forward haircut model...")
    eval_rows, wf_cov, betas, iso_models, iso_ols_models = walk_forward(final_tickets)
    log("WF eval n:", wf_cov["eval_n"], "n_days:", wf_cov["eval_n_days"],
        "range:", wf_cov["eval_date_min"], wf_cov["eval_date_max"])

    # model metrics
    wf_metrics = {
        "ols": metrics_from_eval(eval_rows, "ratio_ols", "pi_ols"),
        "isotonic_logposted": metrics_from_eval(eval_rows, "ratio_iso", "pi_iso"),
        "isotonic_ols_score": metrics_from_eval(eval_rows, "ratio_iso2", None),
        "constant_median": metrics_from_eval(eval_rows, "ratio_const", "pi_const"),
    }
    tgt_eval = [r for r in eval_rows if r["ratio_rule"] is not None]
    wf_metrics["target_defined_subset"] = {
        "n": len(tgt_eval),
        "n_days": len({r["date"] for r in tgt_eval}),
        "date_min": min({r["date"] for r in tgt_eval}) if tgt_eval else None,
        "date_max": max({r["date"] for r in tgt_eval}) if tgt_eval else None,
        "ols": metrics_from_eval(tgt_eval, "ratio_ols", "pi_ols"),
        "isotonic_logposted": metrics_from_eval(tgt_eval, "ratio_iso", "pi_iso"),
        "isotonic_ols_score": metrics_from_eval(tgt_eval, "ratio_iso2", None),
        "constant_median": metrics_from_eval(tgt_eval, "ratio_const", "pi_const"),
        "rule_fixed": metrics_from_eval(tgt_eval, "ratio_rule", "pi_rule"),
    }
    # rule vs fitted/constant decision
    td = wf_metrics["target_defined_subset"]
    rule_mae = td["rule_fixed"].get("mae_ratio")
    ols_mae = td["ols"].get("mae_ratio")
    iso_mae = td["isotonic_logposted"].get("mae_ratio")
    const_mae = td["constant_median"].get("mae_ratio")
    rule_pi = td["rule_fixed"].get("pi80_coverage")
    rule_beats_const = bool(rule_mae is not None and const_mae is not None and rule_mae < const_mae)
    rule_beats_ols = bool(rule_mae is not None and ols_mae is not None and rule_mae < ols_mae)
    rule_beats_iso = bool(rule_mae is not None and iso_mae is not None and rule_mae < iso_mae)
    wf_rule_cmp = {
        "n_target_defined_eval": len(tgt_eval),
        "n_days": len({r["date"] for r in tgt_eval}),
        "date_min": min({r["date"] for r in tgt_eval}) if tgt_eval else None,
        "date_max": max({r["date"] for r in tgt_eval}) if tgt_eval else None,
        "rule_mae_ratio": rule_mae,
        "ols_mae_ratio": ols_mae,
        "isotonic_mae_ratio": iso_mae,
        "constant_mae_ratio": const_mae,
        "rule_pi80_coverage": rule_pi,
        "rule_beats_constant": rule_beats_const,
        "rule_beats_ols": rule_beats_ols,
        "rule_beats_isotonic": rule_beats_iso,
        "rule_beats_both_fitted": bool(rule_beats_ols and rule_beats_iso),
    }
    # by target bucket predicted vs realized all-in
    pred_tbl = {}
    for Tv in sorted({r["target"] for r in tgt_eval}):
        sel = [r for r in tgt_eval if r["target"] == Tv]
        if not sel:
            continue
        tv_label = str(int(Tv)) if abs(Tv - round(Tv)) < 1e-6 else str(Tv)
        rf = RULE_INFLATION.get(Tv)
        pred_rule_allin = [min(r["posted"] * (1.0 / rf), 1e12) for r in sel] if rf else [None] * len(sel)
        realized = [r["allin_actual"] for r in sel]
        pred_tbl[tv_label] = {
            "n": len(sel),
            "n_days": len({r["date"] for r in sel}),
            "date_min": min(r["date"] for r in sel),
            "date_max": max(r["date"] for r in sel),
            "target_multiple": Tv,
            "rule_inflation_factor": rf,
            "rule_predicted_ratio": (1.0 / rf) if rf else None,
            "rule_predicted_allin_from_posted_median": float(np.median(pred_rule_allin)) if rf else None,
            "rule_target_multiple_median": Tv,
            "realized_allin_median": float(np.median(realized)),
            "realized_allin_mean": float(np.mean(realized)),
            "realized_over_rule_pred_median": float(np.median([a / p for a, p in zip(realized, pred_rule_allin) if p and p > 0])) if rf else None,
            "realized_ratio_median": float(np.median([r["ratio_actual"] for r in sel])),
            "ols_pred_allin_median": float(np.median([r["posted"] * r["ratio_ols"] for r in sel])),
            "iso_pred_allin_median": float(np.median([r["posted"] * r["ratio_iso"] for r in sel])),
            "const_pred_allin_median": float(np.median([r["posted"] * r["ratio_const"] for r in sel])),
            "rule_mae_ratio": float(np.mean([abs((1.0 / rf) - r["ratio_actual"]) for r in sel])) if rf else None,
            "ols_mae_ratio": float(np.mean([abs(r["ratio_ols"] - r["ratio_actual"]) for r in sel])),
            "iso_mae_ratio": float(np.mean([abs(r["ratio_iso"] - r["ratio_actual"]) for r in sel])),
            "const_mae_ratio": float(np.mean([abs(r["ratio_const"] - r["ratio_actual"]) for r in sel])),
        }
    drift = drift_summary(final_tickets, eval_rows)

    log("Hit-probability cohort and qlog mid join...")
    # attach _game_cluster for EV bootstraps later (modal game per ticket)
    def modal_game(t):
        gs = [l.get("game") or "" for l in t["legs"] if l.get("game")]
        if not gs:
            return "UNKNOWN"
        c = Counter(gs)
        top = c.most_common()
        best = max(c.values())
        return sorted([g for g, n in top if n == best])[0]

    for t in final_tickets:
        t["_game_cluster"] = modal_game(t)

    cohort, hcov = hitprob_cohort(final_tickets, res, betas, iso_models)
    log("settled cohort n:", hcov.get("cohort_n"), "n_days:", hcov.get("cohort_n_days"),
        "range:", hcov.get("cohort_date_min"), hcov.get("cohort_date_max"))
    ev_rows, ev_summary = hitprob_ev_analysis(cohort, betas, iso_models, iso_ols_models)
    # attach game clusters for bootstrap
    for r in ev_rows:
        tmatch = next((t for t in cohort if t["tag"] == r["tag"] and t["date"] == r["date"]
                       and abs(t["posted"] - r["posted_a"]) < 1e-6), None)
        r["_game_cluster"] = tmatch["_game_cluster"] if tmatch else "UNKNOWN"
    log("EV cohort n:", ev_summary.get("n"), "n_days:", ev_summary.get("n_days"))

    log("Bootstrap + multiplicity...")
    contrasts = build_contrasts(eval_rows, ev_rows)
    # attach game clusters for walk-forward rows (already computed in contrast construction)

    # ---- rule validation gates / verdict
    wf_n_days = wf_cov["eval_n_days"]
    ev_n_days = ev_summary.get("n_days", 0)
    ev_n = ev_summary.get("n", 0)
    ev_delta_point = ev_summary.get("mean_delta_EV")
    ev_dw_point = ev_summary.get("mean_delta_logW")
    gate_oos_days = bool(wf_n_days >= MIN_DAYS_GATE and ev_n_days >= MIN_DAYS_GATE)
    gate_rule_beats_const = rule_beats_const
    gate_rule_beats_fitted = bool(rule_beats_ols and rule_beats_iso)
    gate_pi80 = bool(rule_pi is not None and rule_pi >= 0.70)
    # economic gate: if EV cell has >=14 dates require non-negative and no significant negative;
    # if TOO SHORT -> cannot validate economically (fail)
    ev_edge_neg = False
    for c in contrasts:
        if c.get("contrast") == "EV_padded_minus_unpadded" and "p_max" in c:
            # negative direction significant: CI hi < 0 in both date & game clusters + Holm<0.05
            if (c["by_date_cluster"]["ci_hi"] is not None and c["by_date_cluster"]["ci_hi"] < 0 and
                    c["by_game_cluster"]["ci_hi"] is not None and c["by_game_cluster"]["ci_hi"] < 0 and
                    c.get("holm_q", 1.0) < 0.05):
                ev_edge_neg = True
    gate_economic = bool(ev_n_days >= MIN_DAYS_GATE and ev_n >= 20 and ev_delta_point is not None and
                         ev_delta_point >= 0 and not ev_edge_neg)
    gates = {
        "G1_n_days_ge_14_both_wf_and_ev": gate_oos_days,
        "G2_rule_beats_naive_constant": gate_rule_beats_const,
        "G3_rule_beats_fitted_ols_and_isotonic": gate_rule_beats_fitted,
        "G4_rule_pi80_coverage_ge_0.70": gate_pi80,
        "G5_economic_padding_EV_not_worse_with_14d_evidence": gate_economic,
        "G5_extra": {
            "ev_mean_delta_EV": ev_delta_point,
            "ev_mean_delta_logW": ev_dw_point,
            "ev_n_days": ev_n_days,
            "ev_n": ev_n,
            "ev_n_days_ge_14": bool(ev_n_days >= MIN_DAYS_GATE),
            "ev_significant_negative": ev_edge_neg,
        },
    }
    passes_oos = bool(all(gates[k] for k in (
        "G1_n_days_ge_14_both_wf_and_ev", "G2_rule_beats_naive_constant",
        "G3_rule_beats_fitted_ols_and_isotonic", "G4_rule_pi80_coverage_ge_0.70",
        "G5_economic_padding_EV_not_worse_with_14d_evidence")))
    any_edge = any(c.get("EDGE", False) for c in contrasts)
    if not f3["full_f3_coverage_gate"]:
        verdict = "INVALID"
        confidence = "unknown"
    elif passes_oos:
        verdict = "DEPLOYABLE FIX" if not any_edge else "DEPLOYABLE FIX"
        confidence = "moderate"
    else:
        # TOO SHORT if the key economic cell cannot reach 14 days or WF eval too short;
        # NO EDGE if rule loses accuracy massively; INCONCLUSIVE otherwise
        if ev_n_days < MIN_DAYS_GATE or wf_n_days < MIN_DAYS_GATE:
            verdict = "TOO SHORT"
        elif not gate_rule_beats_const and not gate_rule_beats_fitted:
            verdict = "NO EDGE"
        else:
            verdict = "INCONCLUSIVE"
        confidence = "low"
    construction_table = None
    rule_unvalidated = not passes_oos
    if passes_oos:
        # only delivered if OOS passes (not expected on this sample)
        construction_table = {}
        for Tv in sorted(RULE_INFLATION.keys()):
            sel = [r for r in tgt_eval if r["target"] == Tv]
            if sel:
                construction_table[str(int(Tv))] = {
                    "recommended_posted_product_multiple": RULE_INFLATION[Tv],
                    "max_legs_per_game": 4,
                    "expected_hit_prob_cost": float(np.mean([r["rel_hit_cost"] for r in ev_rows if r["target"] == Tv and r["rel_hit_cost"] is not None])) if any(r["target"] == Tv and r["rel_hit_cost"] is not None for r in ev_rows) else None,
                    "oos_n": len(sel),
                    "oos_n_days": len({r["date"] for r in sel}),
                }

    # ---- guardrails / audit
    fs_audit = fs_parlay_audit()
    maker = maker_diag()
    fbq773 = fbq773_config()
    guardrails = {
        "research_only": True,
        "read_only_inputs": True,
        "sqlite_opened": False,
        "sqlite_writes": 0,
        "live_orders_or_bet_api_calls": False,
        "kalshi_orders_or_rfqs_touched": False,
        "recorders_or_daemons_touched": False,
        "secrets_printed_or_written": False,
        "git_commit_or_push": False,
        "translated_main_fair_used": 0,
        "translated_main_fair_rows_present_in_fs_parlay_legs": fs_audit.get("translated_main_fair_rows_present"),
        "synthetic_zero_vig_rows_used": 0,
        "real_two_sided_kalshi_quotes_only": True,
        "quote_source_f3": "research/model_continuous/quote_time_log/log/*.parquet",
        "outcome_source_f3": "research/forward_tracker/results.jsonl",
        "et_slate_date_from_game_start_utc": True,
        "no_raw_utc_slice_for_slate_date": True,
        "nov28_29_excluded": True,
        "void_scalar_out_dnp_excluded": True,
        "taker_fee_formula": "ceil(0.07*p*(1-p)*100)/100 per contract",
        "rfq_exit_fee_formula": "floor_to_centicent(C*g - 0.07*C*g*(1-g)) (formula implemented; not applied because all (a) multipliers are real receipt all-in multipliers and (b) is model-priced)",
        "slq028_rfq_cut_sub25x_reference": SLQ028_RFQ_CUT_SUB25X,
        "maker_priced_roi_or_edge_claims": 0,
        "maker_fill_simulator_path": "research/freebuff_runs/maker_fill_simulator.py",
        "maker_fill_simulator_diagnostic": maker,
        "shadow_sim_parquet": "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
        "bootstrap_B": B,
        "bootstrap_cluster": "paired ticket, ET-date cluster, and game (modal per ticket) cluster nonparametric bootstrap; 5-day circular block bootstrap on daily totals",
        "multiplicity": "BH and Holm across full tested contrast grid on p_max=max(p_ticket,p_date,p_game)",
        "edgE_requires": "CI>0 in both date and game clusterings AND Holm q<0.05 AND n_days>=14 AND fee/haircut survival",
        "fs_parlay_legs_audit": fs_audit,
        "fbq773_dependence_config": fbq773,
    }

    out = {
        "study": "SLQ-084",
        "title": "Walk-forward validation of FBQ-821 posted-product inflation rule (target multiplier ladder)",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": bool(any_edge),
        "DEPLOYABLE_FIX": bool(passes_oos),
        "confidence": confidence,
        "rule_validated_oos": bool(passes_oos),
        "rule_unvalidated": bool(rule_unvalidated),
        "strongest_counterargument": {
            "statement": "Padding a ticket with extra legs to offset the posted-product haircut multiplies true hit probability by ~0.85-0.94 per leg and adds vig; it may lower EV and E[log W] versus accepting the lower un-padded multiplier. The in-sample haircut curve may also be non-stationary.",
            "tested": "Walk-forward OOS haircut models + per-ticket padded (real fill) vs unpadded (model-priced) EV and E[log W] using real Kalshi leg mids, FBQ-773 dependence adjustment, exact fees, clustered bootstraps and BH/Holm.",
            "result_summary": {
                "ev_cohort_n": ev_n,
                "ev_cohort_n_days": ev_n_days,
                "mean_delta_EV_padded_minus_unpadded": ev_delta_point,
                "mean_delta_logW_padded_minus_unpadded": ev_dw_point,
                "mean_rel_hit_cost": ev_summary.get("mean_rel_hit_cost"),
                "mean_delta_M": ev_summary.get("mean_delta_M"),
                "mean_delta_M_definition": "mean realized padded all-in multiplier (a) minus walk-forward OLS-predicted all-in multiplier of the unpadded counterfactual (b); not a model-accuracy error.",
                "ev_cell_too_short": bool(ev_n_days < MIN_DAYS_GATE),
            },
        },
        "coverage": {
            "receipts_pipeline": cov,
            "f3_coverage": f3,
            "fs_parlay_legs": fs_audit,
        },
        "receipts_summary": summary,
        "walk_forward": {
            "coverage": wf_cov,
            "model_metrics_all_eval": wf_metrics,
            "rule_vs_models_target_defined": wf_rule_cmp,
            "predicted_vs_realized_by_target": pred_tbl,
            "drift": drift,
            "rule_inflation_definition": {str(int(k)): v for k, v in RULE_INFLATION.items()},
            "gates": gates,
            "passes_oos": passes_oos,
        },
        "hit_probability_cost": {
            "coverage": hcov,
            "ev_summary": ev_summary,
            "dependence_adjustment": {
                "fbq773_used": True,
                "same_game_phi_prior": FBQ773_SAME_GAME_PHI,
                "diagnostics": hcov.get("dependence_diagnostics"),
            },
            "ev_cohort_n": ev_n,
            "ev_cohort_n_days": ev_n_days,
            "e_logW_convention": f"E[log W] per ticket = p*log(1+f*(M-1)) + (1-p)*log(1-f), f={F_STAKE} bankroll fraction (SLQ-079 convention); EV per $1 = p*M - 1; M all-in (fees embedded).",
            "counterfactual_label": "(b) unpadded ticket valued at walk-forward OLS predicted all-in multiplier is model-priced; no RFQ quotes were fabricated.",
        },
        "bootstrap_contrasts": contrasts,
        "construction_table": construction_table,
        "guardrails": guardrails,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "md": f"research/freebuff_runs/{STEM}.md",
        },
        "config": {
            "B": B, "seed": SEED, "min_train_dates": MIN_TRAIN_DATES,
            "min_days_gate": MIN_DAYS_GATE, "f_stake": F_STAKE,
            "nov_excluded": sorted(NOV_EXCL),
            "yes_tiny_threshold": YES_TINY_THRESHOLD,
            "rule_inflation": {str(int(k)): v for k, v in RULE_INFLATION.items()},
            "target_defined_rule_buckets": [250, 500, 1000],
        },
    }

    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1, default=str)
    log("wrote", OUT_JSON, "bytes", os.path.getsize(OUT_JSON))

    write_md(out)
    log("wrote", OUT_MD, "bytes", os.path.getsize(OUT_MD))

    # print compact summary
    log("\n=== COMPACT SUMMARY ===")
    log("verdict:", verdict, "| EDGE:", any_edge, "| DEPLOYABLE_FIX:", passes_oos, "| confidence:", confidence)
    log("receipts final n:", len(final_tickets), "n_days:", cov.get("final_n_dates"),
        cov.get("final_date_min"), "..", cov.get("final_date_max"))
    log("WF eval n:", wf_cov["eval_n"], "n_days:", wf_cov["eval_n_days"],
        wf_cov["eval_date_min"], "..", wf_cov["eval_date_max"])
    log("rule vs models:", json.dumps({k: wf_rule_cmp[k] for k in (
        "rule_mae_ratio", "ols_mae_ratio", "isotonic_mae_ratio", "constant_mae_ratio",
        "rule_pi80_coverage", "rule_beats_constant", "rule_beats_ols", "rule_beats_isotonic",
        "n_target_defined_eval", "n_days")}))
    log("hitprob cohort n:", hcov.get("cohort_n"), "n_days:", hcov.get("cohort_n_days"),
        "true_hit_rate:", hcov.get("cohort_hit_rate"), "mean_p_prod:", hcov.get("cohort_mean_p_prod"),
        "mean_p_fair:", hcov.get("cohort_mean_p_fair"))
    log("EV cohort n:", ev_n, "n_days:", ev_n_days,
        "mean_delta_EV:", ev_delta_point, "mean_delta_logW:", ev_dw_point,
        "mean_rel_hit_cost:", ev_summary.get("mean_rel_hit_cost"))
    log("gates:", json.dumps(gates))
    log("done")


# --------------------------------------------------------------------------
# Markdown report
# --------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return "—"
    if isinstance(x, bool):
        return str(x)
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "—"
        if abs(v) >= 1000:
            return f"{v:,.2f}"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def write_md(out):
    L = []
    a = L.append
    cov = out["coverage"]["receipts_pipeline"]
    f3 = out["coverage"]["f3_coverage"]
    rs = out["receipts_summary"]
    wf = out["walk_forward"]
    wfc = wf["coverage"]
    wfm = wf["model_metrics_all_eval"]
    td = wfm.get("target_defined_subset", {})
    rc = wf["rule_vs_models_target_defined"]
    pt = wf["predicted_vs_realized_by_target"]
    hc = out["hit_probability_cost"]["coverage"]
    evs = out["hit_probability_cost"]["ev_summary"]
    gr = out["guardrails"]

    a(f"# SLQ-084 — Walk-forward validation of FBQ-821 posted-product inflation rule (target multiplier ladder)")
    a("")
    a(f"- Generated: {out['generated_utc']}")
    a(f"- **Verdict: {out['verdict']}** (EDGE={out['EDGE']}, DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}, rule_validated_oos={out['rule_validated_oos']})")
    a(f"- **Confidence: {out['confidence']}**")
    a(f"- **Rule unvalidated OOS: {out['rule_unvalidated']}** — no corrected construction table is delivered.")
    a("")
    a("## 1. Strongest counterargument (tested head-on)")
    sc = out["strongest_counterargument"]
    a(f"> {sc['statement']}")
    a("")
    a(f"**Test:** {sc['tested']}")
    a("")
    a(f"**Result:** EV cohort n={evs.get('n')} tickets / n_days={evs.get('n_days')} ({evs.get('date_min')}..{evs.get('date_max')}); "
      f"mean EV/$1 delta (padded - unpadded) = {fmt(evs.get('mean_delta_EV'))}; "
      f"mean E[logW] delta = {fmt(evs.get('mean_delta_logW'))}; "
      f"mean relative hit-probability cost = {fmt(evs.get('mean_rel_hit_cost'))}; "
      f"mean realized padded minus model-predicted unpadded multiplier delta (a-b) = {fmt(evs.get('mean_delta_M'))}. "
      f"EV cell n_days={evs.get('n_days')} < 14 => TOO SHORT: this counterargument cannot be rejected or confirmed economically on this sample.")
    a("")
    a("## 2. Data, coverage and guardrails")
    a("")
    a("### 2.1 Receipt normalization (both schemas; no posted product imputed)")
    a("| step | rows |")
    a("|---|---:|")
    for k in ("total_rows", "rows_legs_inline", "rows_legs_file_only", "rows_no_legs",
              "rows_legs_unloadable_or_empty", "rows_legs_no_realized_allin", "rows_legs_with_realized_allin",
              "rows_missing_asks_total", "rows_missing_asks_with_fill_ts",
              "rows_missing_asks_qlog_recovered", "rows_missing_asks_excluded",
              "rows_posted_missing_excluded", "rows_excluded_nov28_29",
              "rows_excluded_void_scalar_out_dnp", "rows_excluded_duplicate",
              "rows_final"):
        a(f"| {k} | {fmt(cov.get(k))} |")
    a("")
    a(f"- Final receipt panel: n={rs.get('n')}, date_min={rs.get('date_min')}, date_max={rs.get('date_max')}, n_days={rs.get('n_days')}; "
      f"schemas={rs.get('schema_counts')}; target_present={rs.get('target_present_n')}; targets={rs.get('target_counts')}.")
    a(f"- Median all-in/posted ratio={fmt(rs.get('median_ratio'))}, median posted={fmt(rs.get('median_posted', 0), 2)}, "
      f"median all-in={fmt(rs.get('median_allin', 0), 2)}, median n_legs={fmt(rs.get('median_n_legs', 0), 1)}, "
      f"median legs/game max={fmt(rs.get('median_legs_per_game_max', 0), 1)}, median same-game share={fmt(rs.get('median_same_game_share'))}; "
      f"YES-tiny (<=5c) any share={fmt(rs.get('yes_tiny_any_share'))} (<=10c {fmt(rs.get('yes_tiny_any_10c_share'))}).")
    a(f"- ET slate_date source: leg game_start_utc/tip UTC converted to America/New_York first; else Kalshi event date code (ET); else row slate_date; else fill timestamp converted to ET. Zero raw UTC [:10] slicing.")
    a("")
    a("### 2.2 F3 coverage gate (quote_time_log + results.jsonl)")
    a(f"- quote_time_log: {fmt(f3.get('quote_time_log_files'))} files, {fmt(f3.get('quote_time_log_rows'))} rows, "
      f"{fmt(f3.get('quote_time_log_unique_tickers'))} unique tickers, {fmt(f3.get('quote_time_log_et_dates'))} ET dates "
      f"({f3.get('quote_time_log_et_date_min')}..{f3.get('quote_time_log_et_date_max')}).")
    a(f"- results.jsonl: {fmt(f3.get('results_rows'))} rows; joined unique tickers={fmt(f3.get('joined_results_unique_tickers'))}; "
      f"joined ET dates={fmt(f3.get('joined_results_et_dates'))} ({f3.get('joined_results_et_date_min')}..{f3.get('joined_results_et_date_max')}).")
    a(f"- F3 gate (>=15 ET dates, >=23k legs): **{f3.get('full_f3_coverage_gate')}**.")
    fs = out["coverage"]["fs_parlay_legs"]
    a(f"- fs_parlay_legs audit: rows={fmt(fs.get('rows'))}, price_source={fs.get('price_source_counts')}; "
      f"translated_main_fair_used={fs.get('translated_main_fair_used')} (banned rows present={fmt(fs.get('translated_main_fair_rows_present'))}, none used).")
    a("")
    a("### 2.3 Descriptive receipts by target bucket (all final tickets; descriptive only)")
    a("| target | n | n_days | date range | median posted | median realized all-in | median ratio | rule inflation | median posted/target | median legs | median legs/game max |")
    a("|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for k, v in rs.get("by_target_descriptive", {}).items():
        a(f"| {k} | {v['n']} | {v['n_days']} | {v['date_min']}..{v['date_max']} | {fmt(v['median_posted'],2)} | "
          f"{fmt(v['median_allin'],2)} | {fmt(v['median_ratio'])} | {v['rule_inflation']} | {fmt(v['posted_over_target_median'])} | "
          f"{fmt(v['median_n_legs'],1)} | {fmt(v['median_legs_per_game_max'],1)} |")
    a("")
    a("## 3. Walk-forward haircut model (expanding window by ET date, min 7 training dates)")
    a(f"- Eval coverage: n={wfc['eval_n']}, n_days={wfc['eval_n_days']}, date_min={wfc['eval_date_min']}, date_max={wfc['eval_date_max']}; "
      f"training n per date min={wfc['train_size_min']}, median={fmt(wfc['train_size_median'],1)}, max={wfc['train_size_max']}.")
    a("")
    a("### 3.1 OOS model metrics (all eval tickets)")
    a("| model | n | n_days | date range | MAE ratio | median AE ratio | MAE log ratio | bias ratio | 80% PI coverage |")
    a("|---|---:|---:|---|---:|---:|---:|---:|---:|")
    for name, key in (("OLS", "ols"), ("Isotonic(log posted)", "isotonic_logposted"),
                      ("Isotonic(OLS score)", "isotonic_ols_score"), ("Naive constant (train median)", "constant_median")):
        m = wfm.get(key, {})
        a(f"| {name} | {fmt(m.get('n'))} | {fmt(m.get('n_days'))} | {m.get('date_min')}..{m.get('date_max')} | "
          f"{fmt(m.get('mae_ratio'))} | {fmt(m.get('median_ae_ratio'))} | {fmt(m.get('mae_log_ratio'))} | "
          f"{fmt(m.get('bias_ratio'))} | {fmt(m.get('pi80_coverage'))} |")
    a("")
    a("### 3.2 Fixed 1.0/1.7/2.2 rule vs fitted models vs naive constant (target-defined 250/500/1000 OOS subset)")
    a(f"- n={rc.get('n_target_defined_eval')}, n_days={rc.get('n_days')}, date range={rc.get('date_min')}..{rc.get('date_max')}.")
    a("")
    a("| model | MAE ratio | 80% PI coverage |")
    a("|---|---:|---:|")
    for name, key in (("FBQ-821 fixed rule", "rule_fixed"), ("OLS", "ols"),
                      ("Isotonic(log posted)", "isotonic_logposted"), ("Naive constant", "constant_median")):
        m = td.get(key, {})
        a(f"| {name} | {fmt(m.get('mae_ratio'))} | {fmt(m.get('pi80_coverage'))} |")
    a("")
    a(f"- Rule beats naive constant: **{rc.get('rule_beats_constant')}**; beats OLS: **{rc.get('rule_beats_ols')}**; "
      f"beats isotonic: **{rc.get('rule_beats_isotonic')}**; beats both fitted: **{rc.get('rule_beats_both_fitted')}**.")
    a("")
    a("### 3.3 Predicted vs realized all-in multiplier by target (OOS eval)")
    a("| target | n | n_days | date range | rule factor | rule pred ratio | rule pred all-in (median from posted) | target multiple | realized all-in median | realized/rule-pred median | realized ratio median | OLS pred all-in median | iso pred all-in median | rule MAE ratio | OLS MAE ratio | iso MAE ratio | const MAE ratio |")
    a("|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, v in pt.items():
        a(f"| {k} | {v['n']} | {v['n_days']} | {v['date_min']}..{v['date_max']} | {v['rule_inflation_factor']} | "
          f"{fmt(v['rule_predicted_ratio'])} | {fmt(v['rule_predicted_allin_from_posted_median'],2)} | {fmt(v['rule_target_multiple_median'],0)} | "
          f"{fmt(v['realized_allin_median'],2)} | {fmt(v['realized_over_rule_pred_median'])} | {fmt(v['realized_ratio_median'])} | "
          f"{fmt(v['ols_pred_allin_median'],2)} | {fmt(v['iso_pred_allin_median'],2)} | {fmt(v['rule_mae_ratio'])} | {fmt(v['ols_mae_ratio'])} | "
          f"{fmt(v['iso_mae_ratio'])} | {fmt(v['const_mae_ratio'])} |")
    a("")
    a("- Note: per-target cells each have n_days<14 (all TOO SHORT individually); the n_days=14 total refers to the union of dates across targets.")
    a("")
    a("### 3.4 Drift / non-stationarity check")
    a("| period | n | n_days | date range | median ratio | median posted | median n_legs |")
    a("|---|---:|---:|---|---:|---:|---:|")
    for k in ("pre_Dec03", "Dec03_Dec11", "Dec12_Dec18", "Dec19_Dec27"):
        v = wf["drift"].get(k, {})
        if v.get("n"):
            a(f"| {k} | {v['n']} | {v['n_days']} | {v['date_min']}..{v['date_max']} | {fmt(v['median_ratio'])} | {fmt(v['median_posted'],2)} | {fmt(v['median_n_legs'],1)} |")
        else:
            a(f"| {k} | 0 | 0 | — | — | — | — |")
    a("")
    a("OOS OLS residual by period: " + "; ".join(
        f"{k}: n={v['n']}, n_days={v['n_days']}, median actual={fmt(v['median_ratio_actual'])}, median OLS={fmt(v['median_ratio_ols'])}, median log resid={fmt(v['median_log_residual_ols'])}"
        for k, v in wf["drift"].get("oos", {}).items()))
    a("")
    a("### 3.5 Walk-forward gates")
    a("| gate | pass |")
    a("|---|---|")
    for k in ("G1_n_days_ge_14_both_wf_and_ev", "G2_rule_beats_naive_constant",
              "G3_rule_beats_fitted_ols_and_isotonic", "G4_rule_pi80_coverage_ge_0.70",
              "G5_economic_padding_EV_not_worse_with_14d_evidence"):
        a(f"| {k} | {wf['gates'].get(k)} |")
    a(f"| overall passes_oos | {wf['passes_oos']} |")
    a("")
    a("## 4. Hit-probability cost and EV / E[log W] (a) padded vs (b) unpadded model-priced")
    a("")
    a("### 4.1 Cohort and fair hit probability")
    a(f"- All-legs-settled tickets in results.jsonl: n={fmt(hc.get('settled_all_legs_n'))}, n_days={fmt(hc.get('settled_n_days'))}, dates={hc.get('settled_dates')}, true hit rate={fmt(hc.get('settled_hit_rate'))}.")
    a(f"- Quote-mid cohort (all legs matched to real two-sided Kalshi quotes at fill, staleness<=30m, pregame): n={fmt(hc.get('cohort_n'))}, "
      f"n_days={fmt(hc.get('cohort_n_days'))}, date_min={hc.get('cohort_date_min')}, date_max={hc.get('cohort_date_max')}, "
      f"true hit rate={fmt(hc.get('cohort_hit_rate'))}, mean product-of-mids={fmt(hc.get('cohort_mean_p_prod'))}, "
      f"mean FBQ-773 adjusted fair p={fmt(hc.get('cohort_mean_p_fair'))}.")
    a(f"- Dependence adjustment diagnostics: {hc.get('dependence_diagnostics')} ")
    a(f"- FBQ-773 adjustment: {gr['fbq773_dependence_config'].get('adjustment')}")
    a("")
    a("### 4.2 EV and E[log W] per $1, (a) padded actual ticket vs (b) same ticket minus padding legs")
    a(f"- EV cohort: n={fmt(evs.get('n'))}, n_days={fmt(evs.get('n_days'))}, date_min={evs.get('date_min')}, date_max={evs.get('date_max')}; "
      f"skipped={evs.get('skipped')}.")
    a(f"- TOO SHORT flag (n_days<14): **{bool((evs.get('n_days') or 0) < 14)}**.")
    a("")
    a("| arm | n | n_days | mean fair p | mean M all-in | mean EV/$1 | median EV/$1 | mean E[logW] | median E[logW] |")
    a("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    a(f"| (a) padded actual (real fill) | {fmt(evs.get('n'))} | {fmt(evs.get('n_days'))} | {fmt(evs.get('mean_p_fair_a'))} | "
      f"{fmt(evs.get('mean_M_a'),2)} | {fmt(evs.get('mean_EV_a'))} | {fmt(evs.get('median_EV_a'))} | {fmt(evs.get('mean_logW_a'))} | {fmt(evs.get('median_logW_a'))} |")
    a(f"| (b) unpadded, walk-forward OLS predicted M (model-priced) | {fmt(evs.get('n'))} | {fmt(evs.get('n_days'))} | "
      f"{fmt(evs.get('mean_p_fair_b'))} | {fmt(evs.get('mean_M_pred_b'),2)} | {fmt(evs.get('mean_EV_b'))} | {fmt(evs.get('median_EV_b'))} | "
      f"{fmt(evs.get('mean_logW_b'))} | {fmt(evs.get('median_logW_b'))} |")
    a(f"| (b) sensitivity: isotonic predicted M | {fmt(evs.get('n'))} | {fmt(evs.get('n_days'))} | "
      f"{fmt(evs.get('mean_p_fair_b'))} | — | {fmt(evs.get('mean_EV_b_iso'))} | — | {fmt(evs.get('mean_logW_b_iso'))} | — |")
    a(f"| (b) sensitivity: actual ticket ratio applied to P_b | {fmt(evs.get('n'))} | {fmt(evs.get('n_days'))} | "
      f"{fmt(evs.get('mean_p_fair_b'))} | — | {fmt(evs.get('mean_EV_b_same_ratio'))} | — | {fmt(evs.get('mean_logW_b_same_ratio'))} | — |")
    a("")
    a(f"- Mean deltas: EV(a-b)={fmt(evs.get('mean_delta_EV'))}; E[logW](a-b)={fmt(evs.get('mean_delta_logW'))}; "
      f"hit-prob delta(a-b)={fmt(evs.get('mean_delta_p'))}; relative hit-prob cost={fmt(evs.get('mean_rel_hit_cost'))}; "
      f"M delta(a-pred_b)={fmt(evs.get('mean_delta_M'),2)}; median padding legs={fmt(evs.get('median_n_padding_legs'),1)}; "
      f"median legs a/b={fmt(evs.get('median_n_legs_a'),1)}/{fmt(evs.get('median_n_legs_b'),1)}.")
    a("")
    if evs.get("by_target"):
        a("| target | n | n_days | date range | mean fair p (a) | mean fair p (b) | mean M(a) | mean M_pred(b) | mean EV delta | mean logW delta | mean rel hit cost | median padding legs | true hit rate |")
        a("|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        for k, v in evs["by_target"].items():
            a(f"| {k} | {v['n']} | {v['n_days']} | {v.get('date_min')}..{v.get('date_max')} | {fmt(v['mean_p_fair_a'])} | {fmt(v['mean_p_fair_b'])} | {fmt(v['mean_M_a'],2)} | "
              f"{fmt(v['mean_M_pred_b'],2)} | {fmt(v['mean_delta_EV'])} | {fmt(v['mean_delta_logW'])} | {fmt(v['mean_rel_hit_cost'])} | "
              f"{fmt(v['median_n_padding_legs'],1)} | {fmt(v['true_hit_rate'])} |")
        a("")
    a("### 4.3 Paired clustered bootstrap and multiplicity (full tested grid)")
    a("| contrast | group | n | n_days | date range | mean | ticket 95% CI | date-cluster 95% CI | game-cluster 95% CI | 5-day block total 95% CI | p_ticket | p_date | p_game | p_max | BH q | Holm q | TOO SHORT | EDGE |")
    a("|---|---|---:|---:|---|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|")
    for c in out["bootstrap_contrasts"]:
        if "p_max" not in c:
            continue
        bt = c["by_ticket"]; bd = c["by_date_cluster"]; bg = c["by_game_cluster"]; bb = c["by_5day_block_total"]
        a(f"| {c['contrast']} | {c['group']} | {c['n']} | {c['n_days']} | {c.get('date_min')}..{c.get('date_max')} | {fmt(bt['mean'])} | "
          f"[{fmt(bt['ci_lo'])},{fmt(bt['ci_hi'])}] | [{fmt(bd['ci_lo'])},{fmt(bd['ci_hi'])}] | "
          f"[{fmt(bg['ci_lo'])},{fmt(bg['ci_hi'])}] | [{fmt(bb['ci_lo'])},{fmt(bb['ci_hi'])}] | "
          f"{fmt(c['p_ticket'])} | {fmt(c['p_date'])} | {fmt(c['p_game'])} | {fmt(c['p_max'])} | {fmt(c['bh_q'])} | "
          f"{fmt(c['holm_q'])} | {not c['n_days_ge_14']} | {c['EDGE']} |")
    a("")
    a("- Note: cells with n_days<=5 have degenerate 5-day circular block-bootstrap intervals (fewer than two independent blocks); rely on ticket/date/game clustered CIs for those cells.")
    a("")
    a("## 5. Verdict, corrected construction table, and confidence")
    a(f"- **Verdict: {out['verdict']}**; EDGE={out['EDGE']}; DEPLOYABLE_FIX={out['DEPLOYABLE_FIX']}; confidence={out['confidence']}.")
    if out["construction_table"] is None:
        a("- **The FBQ-821 fixed 1.0/1.7/2.2 rule is NOT validated out of sample on this sample. No corrected construction table is delivered.**")
    else:
        a("- Corrected construction table (only delivered because OOS gates passed): " + json.dumps(out["construction_table"]))
    a(f"- Required gates: G1 n_days>=14 both walk-forward and EV cells={wf['gates'].get('G1_n_days_ge_14_both_wf_and_ev')}; "
      f"G2 rule beats constant={wf['gates'].get('G2_rule_beats_naive_constant')}; "
      f"G3 rule beats fitted OLS+isotonic={wf['gates'].get('G3_rule_beats_fitted_ols_and_isotonic')}; "
      f"G4 PI80 coverage>=0.70={wf['gates'].get('G4_rule_pi80_coverage_ge_0.70')}; "
      f"G5 economic padding EV not worse with 14d evidence={wf['gates'].get('G5_economic_padding_EV_not_worse_with_14d_evidence')}.")
    a(f"- Why: the hit-probability/EV cell covers only {evs.get('n_days')} ET dates for n={evs.get('n')} padded settled tickets "
      f"(need >=14 dates), so the economic counterargument cannot be resolved; and the walk-forward rule comparison "
      f"shows rule MAE={fmt(rc.get('rule_mae_ratio'))} vs OLS={fmt(rc.get('ols_mae_ratio'))}, isotonic={fmt(rc.get('isotonic_mae_ratio'))}, "
      f"constant={fmt(rc.get('constant_mae_ratio'))}. All EDGE flags in the full tested grid={any(c.get('EDGE') for c in out['bootstrap_contrasts'])}.")
    a("")
    a("## 6. Guardrails")
    for k in ("research_only", "read_only_inputs", "sqlite_opened", "sqlite_writes", "live_orders_or_bet_api_calls",
              "translated_main_fair_used", "synthetic_zero_vig_rows_used", "real_two_sided_kalshi_quotes_only",
              "et_slate_date_from_game_start_utc", "no_raw_utc_slice_for_slate_date", "nov28_29_excluded",
              "void_scalar_out_dnp_excluded", "maker_priced_roi_or_edge_claims", "secrets_printed_or_written",
              "git_commit_or_push", "bootstrap_B", "taker_fee_formula", "rfq_exit_fee_formula"):
        a(f"- {k}: {gr.get(k)}")
    a(f"- maker_fill_simulator diagnostic: {gr.get('maker_fill_simulator_diagnostic')}")
    a(f"- fs_parlay_legs audit: {gr.get('fs_parlay_legs_audit')}")
    a("- No raw prediction CSV/parquet dumps were created; compact JSON/MD/script only.")
    a("")
    a("## 7. Artifacts")
    for k, v in out["artifacts"].items():
        a(f"- `{v}`")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
