#!/usr/bin/env python3
"""CLA-174 prototype: quote-quality class and by-series shadow monitor.

Research prototype only. It reads JSONL files and writes JSONL files. It does
not call Kalshi, does not open any database and is not wired into the placer.

Usage:
    python3 cla174_series_tight_monitor.py --selftest
    python3 cla174_series_tight_monitor.py classify  legs.jsonl  > shadow_rows.jsonl
    python3 cla174_series_tight_monitor.py monitor   graded.jsonl > series_cells.jsonl

Input leg row (classify): ticker, side, ask, bid (own side, dollars 0-1),
    optional ask_size (contracts), quote_ts and start_ts (ISO 8601, same offset),
    optional game_state ("pre", "live", "final").
Input graded row (monitor): series, side, date (YYYY-MM-DD), ask, bid, y (0/1).
"""
import json
import math
import sys
from collections import defaultdict

BAND_LO = 0.80          # GB-145 table definition
BAND_HI = 0.98          # GB-145 table definition
TIGHT_MAX_WIDTH = 0.04  # matches preplacement_gate.OOS_MAX_SPREAD (BP-87)
TABLE_MAX_WIDTH = 0.05  # GB-145 table definition; 5c rows are shadow-only here
HARD_WIDE_WIDTH = 0.08  # measured cliff: 8c+ quotes hit 64% against a 91c ask
MIN_SIZE = 5            # GB-145 table definition; untested (no size history)
MIN_LEAD_MIN = 5        # quote must be at least this many minutes before start
EPS = 1e-9

# Monitor alert rule (sections 6.3 and 6.5 of the report)
ALERT_MIN_LEGS = 1000
ALERT_MIN_DATES = 10
ALERT_Z = 3.0


def series_of(ticker):
    return ticker.split("-")[0]


def _minutes_between(a, b):
    """Minutes from ISO string a to ISO string b; None when either is missing."""
    if not a or not b:
        return None
    from datetime import datetime
    try:
        ta = datetime.fromisoformat(a.replace("Z", "+00:00"))
        tb = datetime.fromisoformat(b.replace("Z", "+00:00"))
    except ValueError:
        return None
    if (ta.tzinfo is None) != (tb.tzinfo is None):
        return None
    return (tb - ta).total_seconds() / 60.0


def classify(leg):
    """Return the shadow row for one candidate leg. Fails closed on missing data."""
    ask, bid = leg.get("ask"), leg.get("bid")
    out = {
        "ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "series": series_of(leg.get("ticker", "")),
        "ask": ask,
        "bid": bid,
        "width": None,
        "mid": None,
        "p_use": None,
        "quote_class": None,
        "reasons": [],
        "lead_min": None,
        "ask_size": leg.get("ask_size"),
        "rule_version": "cla174-v1",
    }
    if ask is None or bid is None or bid <= 0:
        out["quote_class"] = "NO_BID"
        out["reasons"].append("missing_or_zero_bid")
        return out
    width = round(ask - bid, 4)
    mid = (ask + bid) / 2.0
    out["width"], out["mid"], out["p_use"] = width, round(mid, 4), round(mid, 4)

    lead = _minutes_between(leg.get("quote_ts"), leg.get("start_ts"))
    out["lead_min"] = None if lead is None else round(lead, 1)
    state = leg.get("game_state")
    if state in ("live", "final") or (lead is not None and lead < MIN_LEAD_MIN):
        out["quote_class"] = "IN_PLAY_OR_AT_START"
        out["reasons"].append("not_a_pregame_quote")
        return out
    if lead is None and state != "pre":
        out["reasons"].append("start_time_unknown")

    if ask < BAND_LO - EPS or ask > BAND_HI + EPS:
        out["quote_class"] = "OUT_OF_BAND"
        out["reasons"].append("ask_outside_80_98")
        return out
    size = leg.get("ask_size")
    if size is not None and size < MIN_SIZE:
        out["quote_class"] = "THIN"
        out["reasons"].append("ask_size_below_5")
        return out
    if width >= HARD_WIDE_WIDTH - EPS:
        out["quote_class"] = "WIDE_8C_PLUS"
        out["reasons"].append("width_ge_8c")
    elif width > TABLE_MAX_WIDTH + EPS:
        out["quote_class"] = "WIDE_6_7C"
        out["reasons"].append("width_6_7c")
    elif width > TIGHT_MAX_WIDTH + EPS:
        out["quote_class"] = "TABLE_ONLY_5C"
        out["reasons"].append("width_5c_passes_table_fails_gate")
    else:
        out["quote_class"] = "TIGHT"
    if size is None:
        out["reasons"].append("size_unknown")
    return out


def cell_stats(rows):
    """Date-clustered gap of outcome minus mid for one series-side cell."""
    n = len(rows)
    if n == 0:
        return None
    resid = [(r["y"] - (r["ask"] + r["bid"]) / 2.0, r["date"]) for r in rows]
    gap = sum(x for x, _ in resid) / n
    by_date = defaultdict(float)
    for x, d in resid:
        by_date[d] += x - gap
    dates = len(by_date)
    se = None
    if dates > 1:
        se = math.sqrt(dates / (dates - 1.0) * sum(v * v for v in by_date.values())) / n
    return {"n": n, "dates": dates, "gap_vs_mid": gap, "se": se,
            "z": (gap / se) if se else None,
            "hit": sum(r["y"] for r in rows) / n,
            "mean_ask": sum(r["ask"] for r in rows) / n}


def monitor(graded):
    """One row per series-side cell on TIGHT legs; alert flag is for review only."""
    cells = defaultdict(list)
    for r in graded:
        if r.get("ask") is None or r.get("bid") is None:
            continue
        if not (BAND_LO - EPS <= r["ask"] <= BAND_HI + EPS):
            continue
        if r["ask"] - r["bid"] > TIGHT_MAX_WIDTH + EPS:
            continue
        cells[(r["series"], r["side"])].append(r)
    out = []
    for (series, side), rows in sorted(cells.items()):
        st = cell_stats(rows)
        dates = sorted({r["date"] for r in rows})
        half = dates[len(dates) // 2] if dates else None
        h1 = cell_stats([r for r in rows if r["date"] < half]) if half else None
        h2 = cell_stats([r for r in rows if r["date"] >= half]) if half else None
        same_sign = bool(h1 and h2 and h1["gap_vs_mid"] * h2["gap_vs_mid"] > 0)
        alert = bool(st["n"] >= ALERT_MIN_LEGS and st["dates"] >= ALERT_MIN_DATES
                     and st["z"] is not None and abs(st["z"]) >= ALERT_Z and same_sign)
        out.append({"series": series, "side": side, **st,
                    "h1_gap": h1["gap_vs_mid"] if h1 else None,
                    "h2_gap": h2["gap_vs_mid"] if h2 else None,
                    "same_sign_halves": same_sign, "alert_for_review": alert,
                    "action": "none_shadow_only", "rule_version": "cla174-v1"})
    return out


def _selftest():
    base = {"ticker": "KXNBAREB-26DEC26PHXDAL-PHXDBOOKER15-8", "side": "no",
            "quote_ts": "2026-12-26T16:13:15-08:00", "start_ts": "2026-12-26T17:00:00-08:00"}
    assert classify({**base, "ask": 0.98, "bid": 0.96})["quote_class"] == "TIGHT"
    assert classify({**base, "ask": 0.93, "bid": 0.88})["quote_class"] == "TABLE_ONLY_5C"
    assert classify({**base, "ask": 0.93, "bid": 0.86})["quote_class"] == "WIDE_6_7C"
    assert classify({**base, "ask": 0.93, "bid": 0.76})["quote_class"] == "WIDE_8C_PLUS"
    assert classify({**base, "ask": 0.99, "bid": 0.98})["quote_class"] == "OUT_OF_BAND"
    assert classify({**base, "ask": 0.93, "bid": None})["quote_class"] == "NO_BID"
    assert classify({**base, "ask": 0.93, "bid": 0.92, "ask_size": 2})["quote_class"] == "THIN"
    late = {**base, "quote_ts": "2026-12-26T17:02:00-08:00"}
    assert classify({**late, "ask": 0.93, "bid": 0.92})["quote_class"] == "IN_PLAY_OR_AT_START"
    row = classify({**base, "ask": 0.93, "bid": 0.91})
    assert abs(row["p_use"] - 0.92) < 1e-9 and row["series"] == "KXNBAREB"
    graded = []
    for i in range(1200):
        graded.append({"series": "KXTEST", "side": "no", "date": "2026-12-%02d" % (1 + i % 12),
                       "ask": 0.91, "bid": 0.89, "y": 0 if i % 10 == 0 else 1})
    cells = monitor(graded)
    assert len(cells) == 1 and cells[0]["n"] == 1200 and abs(cells[0]["gap_vs_mid"]) < 1e-9
    assert cells[0]["alert_for_review"] is False
    print("selftest ok")


def main(argv):
    if len(argv) >= 2 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) == 3 and argv[1] in ("classify", "monitor"):
        with open(argv[2]) as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        out = [classify(r) for r in rows] if argv[1] == "classify" else monitor(rows)
        for r in out:
            print(json.dumps(r))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
