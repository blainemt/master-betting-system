#!/usr/bin/env python3
"""CLA-795 s1: build the NBA in-game Kalshi candle-grid panel (Dec 11-26 PT slates).

Read-only inputs (gzipped JSONL, no database):
  research/live_game/forward/{ladder_2026-12-15, dec16_*, dec17_22_*, dec23_*, dec25_*, dec26_*}/*rows_spread_total.jsonl.gz
  (dec27_* is deliberately excluded: Dec 27+ holdout stays sealed)

Each source row is one rung x side x 5-min wall-clock grid point from scheduled tip, priced from the last
completed public Kalshi 1-min candle at or before the grid time (as-of, no look-ahead; see
research/live_game/forward/dec17_22_2026-12-22/candle_grid_grade_dec17_22.py:126-146).

Output: grid795.jsonl, one row per (ticker, side, ts) with
  d (PT slate date), e (event), mkt (SPREAD/TOTAL), side, ask, mid, width, y, m (minutes since grid start),
  per, sec_rem, cls (lane class).
"""
import gzip, json, glob, os, collections
from datetime import datetime, timezone, timedelta

ROOT = "/workspace/master-betting/research/live_game/forward"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grid795.jsonl")
SRC = [
    f"{ROOT}/ladder_2026-12-15/candle_grid_rows.jsonl.gz",
    f"{ROOT}/dec16_2026-12-16/dec16_rows_spread_total.jsonl.gz",
    f"{ROOT}/dec17_22_2026-12-22/dec17_22_rows_spread_total.jsonl.gz",
    f"{ROOT}/dec23_2026-12-23/dec23_rows_spread_total.jsonl.gz",
    f"{ROOT}/dec25_2026-12-25/dec25_rows_spread_total.jsonl.gz",
    f"{ROOT}/dec26_2026-12-26/dec26_rows_spread_total.jsonl.gz",
]


def ep(s):
    return datetime.strptime(s[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def pt_date(t):
    # PT slate date of the first grid point (UTC-8 in December)
    return (datetime.fromtimestamp(t, timezone.utc) - timedelta(hours=8)).strftime("%Y-%m-%d")


def main():
    seen = {}
    for f in SRC:
        for line in gzip.open(f, "rt"):
            r = json.loads(line)
            if r.get("market") not in ("SPREAD", "TOTAL"):
                continue
            k = (r["ticker"], r["side"], r["ts"])
            if k in seen:
                continue
            seen[k] = r
    rows = list(seen.values())
    # pair YES/NO at the same ticker+ts for mid and width
    by = collections.defaultdict(dict)
    for r in rows:
        by[(r["ticker"], r["ts"])][r["side"]] = r["ask"]
    t0 = {}
    for r in rows:
        t = ep(r["ts"])
        t0[r["event_id"]] = min(t0.get(r["event_id"], t), t)
    n = 0
    with open(OUT, "w") as o:
        for r in rows:
            pair = by[(r["ticker"], r["ts"])]
            ya, na = pair.get("YES"), pair.get("NO")
            if ya is None or na is None:
                continue
            if not (0.80 <= r["ask"] < 0.995):   # keep the file small; analyses use 0.85-0.99
                continue
            width = round(ya + na - 1, 4)
            mid_yes = (ya + 1 - na) / 2
            mid = mid_yes if r["side"] == "YES" else 1 - mid_yes
            t = ep(r["ts"])
            mkt = r["market"]
            side = r["side"]
            # lane classes on the 85c+ side
            if mkt == "TOTAL" and side == "NO":
                cls = "TOTAL_NO_OVER"          # tail-total booster form: NO on a high Over rung
            elif mkt == "TOTAL":
                cls = "TOTAL_YES_FLOOR"        # YES on a low Over rung (game-total floor)
            elif side == "NO":
                cls = "SPREAD_NO"              # team does not cover a big spread (tail spread booster)
            else:
                cls = "SPREAD_YES"             # team covers a small spread (winning-side line)
            o.write(json.dumps({
                "d": pt_date(t0[r["event_id"]]), "e": r["event_id"], "tk": r["ticker"], "mkt": mkt,
                "side": side, "line": r.get("line"), "ts": r["ts"], "m": round((t - t0[r["event_id"]]) / 60),
                "per": r.get("period"), "sr": r.get("sec_rem"), "ask": r["ask"], "mid": round(mid, 4),
                "w": width, "y": r["y"], "cls": cls}) + "\n")
            n += 1
    print("rows", n, "events", len(t0))


if __name__ == "__main__":
    main()
