#!/usr/bin/env python3
"""H1 / H4 extract on pm.db Kalshi outcome candles.

WARNING (2026-12-01): A first close_time snapshot without unit correction is INVALID.
Do not use sweep1_pm_flb_results.json numbers from that pass (file overwritten
with an invalidation note). Prices appear stored as dollars/100; close_time is
often expiry, not tip. See sweep1_findings_2026-12-01.md and the handoff spec.

The extract to /workspace/scratch/market_scout_2026-12-01/pm_kalshi_slim.db remains
usable as a raw candle dump for a later tip-joined, unit-corrected run.

from __future__ import annotations

import json
import math
import random
import sqlite3
import statistics
import time
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_CEILING
from pathlib import Path

ROOT = Path("/workspace/master-betting")
SCRATCH = Path("/workspace/scratch/market_scout_2026-12-01")
OUT = ROOT / "research/market_scout"
SRC = "file:/workspace/master-betting/data/pm.db?mode=ro&immutable=1"
SLIM = SCRATCH / "pm_kalshi_slim.db"
SEED = 20261201


def fee_c1_pdf(p: float) -> float:
    """1-contract fee matching the official PDF table (ceil fee to a cent)."""
    p = Decimal(str(p))
    if not (0 < p < 1):
        return 0.0
    return float((Decimal("0.07") * p * (1 - p) * 100).to_integral_value(rounding=ROUND_CEILING) / 100)


def fee_order_centicent_c1(p: float) -> float:
    cost = Decimal(str(p))
    raw = Decimal("0.07") * cost * (1 - cost)
    total = (cost + raw).quantize(Decimal("0.0001"), rounding=ROUND_CEILING)
    return float(total - cost)


def bucket(p: float) -> str:
    if p < 0.20:
        return "L1_0.01-0.20"
    if p < 0.40:
        return "L2_0.20-0.40"
    if p < 0.60:
        return "mid_0.40-0.60"
    if p < 0.80:
        return "F1_0.60-0.80"
    if p < 0.90:
        return "F2_0.80-0.90"
    if p < 0.95:
        return "F3_0.90-0.95"
    return "F4_0.95-0.99"


def parse_ts(s):
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    # trim over-precise fractions
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        if "." in s:
            head, rest = s.split(".", 1)
            frac = "".join(ch for ch in rest if ch.isdigit())[:6]
            tz = rest[len("".join(ch for ch in rest if ch.isdigit() or ch == ".")):] or "+00:00"
            if tz.startswith("Z"):
                tz = "+00:00"
            try:
                return datetime.fromisoformat(f"{head}.{frac}{tz}")
            except ValueError:
                return None
        return None


def bootstrap_roi_clustered(events, n_boot=2000, seed=SEED):
    """events: list of lists of (pnl, cost) for sides in that event."""
    n = len(events)
    if n == 0:
        return None
    def roi(evs):
        c = sum(cost for e in evs for _, cost in e)
        p = sum(pnl for e in evs for pnl, _ in e)
        return p / c if c else None
    point = roi(events)
    if n < 15:
        return {"point": point, "lo": None, "hi": None, "unstable": True, "n_events": n}
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        sample = [events[rng.randrange(n)] for _ in range(n)]
        r = roi(sample)
        if r is not None:
            stats.append(r)
    stats.sort()
    return {
        "point": point,
        "lo": stats[int(0.025 * (len(stats) - 1))],
        "hi": stats[int(0.975 * (len(stats) - 1))],
        "unstable": False,
        "n_events": n,
    }


def extract_slim():
    t0 = time.time()
    if SLIM.exists():
        SLIM.unlink()
    src = sqlite3.connect(SRC, uri=True, timeout=30)
    src.execute("PRAGMA query_only=ON")
    dst = sqlite3.connect(str(SLIM))
    dst.execute("PRAGMA journal_mode=OFF")
    dst.execute("PRAGMA synchronous=OFF")
    dst.execute("""
    CREATE TABLE markets (
      market_id TEXT PRIMARY KEY,
      event_id TEXT,
      sport TEXT,
      kind TEXT,
      team TEXT,
      side TEXT,
      line REAL,
      close_time TEXT,
      game_start TEXT,
      result TEXT,
      season TEXT
    )""")
    print("copying markets with prices...", flush=True)
    rows = src.execute("""
    SELECT market_id, event_id, sport, kind, team, side, line, close_time, game_start, result, season
    FROM pm_markets
    WHERE venue='kalshi' AND result IN ('yes','no') AND kind='outcome'
      AND EXISTS (SELECT 1 FROM pm_prices p WHERE p.venue='kalshi' AND p.market_id=pm_markets.market_id)
    """).fetchall()
    dst.executemany("INSERT INTO markets VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    dst.commit()
    print(f"  markets {len(rows)} in {time.time()-t0:.1f}s", flush=True)

    print("copying prices for those markets...", flush=True)
    dst.execute("""
    CREATE TABLE prices (
      market_id TEXT,
      ts INTEGER,
      yes_bid REAL,
      yes_ask REAL,
      last REAL,
      volume REAL,
      interval INTEGER
    )""")
    dst.execute("CREATE INDEX prices_m_ts ON prices(market_id, ts)")
    # stream
    cur = src.execute("""
    SELECT p.market_id, p.ts, p.yes_bid, p.yes_ask, p.last, p.volume, p.interval
    FROM pm_prices p
    WHERE p.venue='kalshi'
      AND EXISTS (SELECT 1 FROM pm_markets m
                  WHERE m.venue='kalshi' AND m.market_id=p.market_id
                    AND m.result IN ('yes','no') AND m.kind='outcome')
    """)
    n = 0
    batch = []
    while True:
        chunk = cur.fetchmany(20000)
        if not chunk:
            break
        batch.extend(chunk)
        if len(batch) >= 50000:
            dst.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)", batch)
            n += len(batch)
            batch = []
            dst.commit()
    if batch:
        dst.executemany("INSERT INTO prices VALUES (?,?,?,?,?,?,?)", batch)
        n += len(batch)
        dst.commit()
    print(f"  prices {n} in {time.time()-t0:.1f}s", flush=True)
    src.close()
    dst.close()
    return n


def analyze():
    con = sqlite3.connect(str(SLIM))
    con.row_factory = sqlite3.Row
    markets = list(con.execute("SELECT * FROM markets"))
    print("analyzing", len(markets), "markets")
    rows = []
    dropped_no_snap = 0
    for m in markets:
        close = parse_ts(m["close_time"])
        start = parse_ts(m["game_start"])
        tip = start or close
        if tip is None:
            dropped_no_snap += 1
            continue
        tip = tip.astimezone(timezone.utc) if tip.tzinfo else tip.replace(tzinfo=timezone.utc)
        close_u = int(close.astimezone(timezone.utc).timestamp()) if close else None
        start_u = int(start.astimezone(timezone.utc).timestamp()) if start else None
        # cutoff: 2 minutes before start if known, else 2 minutes before close
        cutoff = (start_u if start_u else close_u) - 120
        snap = con.execute(
            """SELECT ts, yes_bid, yes_ask, last FROM prices
               WHERE market_id=? AND yes_ask IS NOT NULL AND yes_ask>0 AND yes_ask<1
                 AND ts<=? ORDER BY ts DESC LIMIT 1""",
            (m["market_id"], cutoff),
        ).fetchone()
        if not snap:
            dropped_no_snap += 1
            continue
        ask = float(snap["yes_ask"])
        bid = float(snap["yes_bid"]) if snap["yes_bid"] is not None else None
        fee = fee_c1_pdf(ask)
        cost = ask + fee
        y = 1 if m["result"] == "yes" else 0
        pnl = y * 1.0 - cost
        # H4 drifts: asks at T-6h,-3h,-1h,-30m and last snap, relative to tip
        tip_u = start_u if start_u else close_u
        def ask_at(seconds_before):
            ts = tip_u - seconds_before
            r = con.execute(
                """SELECT ts, yes_ask FROM prices
                   WHERE market_id=? AND yes_ask IS NOT NULL AND yes_ask>0 AND yes_ask<1
                     AND ts<=? ORDER BY ts DESC LIMIT 1""",
                (m["market_id"], ts),
            ).fetchone()
            if not r:
                return None, None
            # only accept if the candle is within 90 minutes of the target (not a day-old leftover)
            if ts - r["ts"] > 90 * 60:
                return None, None
            return float(r["yes_ask"]), int(r["ts"])

        a6, _ = ask_at(6 * 3600)
        a3, _ = ask_at(3 * 3600)
        a1, _ = ask_at(1 * 3600)
        a30, _ = ask_at(30 * 60)
        rows.append({
            "market_id": m["market_id"],
            "event_id": m["event_id"],
            "sport": m["sport"],
            "ask": ask,
            "bid": bid,
            "spread": (ask - bid) if bid is not None else None,
            "fee_c1": fee,
            "cost": cost,
            "y": y,
            "pnl": pnl,
            "bucket": bucket(ask),
            "tip_source": "game_start" if start_u else "close_time_proxy",
            "snap_ts": snap["ts"],
            "cutoff": cutoff,
            "close_time": m["close_time"],
            "game_start": m["game_start"],
            "ask_t6h": a6,
            "ask_t3h": a3,
            "ask_t1h": a1,
            "ask_t30m": a30,
            "drift_close_minus_6h": (ask - a6) if a6 is not None else None,
            "drift_close_minus_3h": (ask - a3) if a3 is not None else None,
            "drift_close_minus_1h": (ask - a1) if a1 is not None else None,
        })
    con.close()
    print("usable", len(rows), "dropped_no_snap", dropped_no_snap)

    def summarize(subset, label):
        if not subset:
            return {"label": label, "n": 0}
        # cluster by event_id
        ev = defaultdict(list)
        for r in subset:
            ev[r["event_id"] or r["market_id"]].append((r["pnl"], r["cost"]))
        ci = bootstrap_roi_clustered(list(ev.values()))
        hits = sum(r["y"] for r in subset)
        be = sum(r["cost"] for r in subset) / len(subset)
        return {
            "label": label,
            "n": len(subset),
            "n_events": len(ev),
            "hits": hits,
            "hit_rate": round(hits / len(subset), 4),
            "mean_ask": round(sum(r["ask"] for r in subset) / len(subset), 4),
            "mean_cost_be": round(be, 4),
            "hit_minus_be": round(hits / len(subset) - be, 4),
            "stake": round(sum(r["cost"] for r in subset), 4),
            "pnl": round(sum(r["pnl"] for r in subset), 4),
            "roi_after_fees": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in ci.items()} if ci else None,
        }

    # chronological split by close_time
    dated = sorted(rows, key=lambda r: r["close_time"] or "")
    mid = len(dated) // 2

    slices = {"all": summarize(rows, "all_outcome")}
    for sport in ("NBA", "NFL", "NHL"):
        ss = [r for r in rows if r["sport"] == sport]
        slices[sport] = summarize(ss, sport)
        for b in ("L1_0.01-0.20", "L2_0.20-0.40", "mid_0.40-0.60", "F1_0.60-0.80",
                  "F2_0.80-0.90", "F3_0.90-0.95", "F4_0.95-0.99"):
            slices[f"{sport}|{b}"] = summarize([r for r in ss if r["bucket"] == b], f"{sport}|{b}")
    for b in ("L1_0.01-0.20", "L2_0.20-0.40", "mid_0.40-0.60", "F1_0.60-0.80",
              "F2_0.80-0.90", "F3_0.90-0.95", "F4_0.95-0.99"):
        slices[b] = summarize([r for r in rows if r["bucket"] == b], b)
    slices["first_half"] = summarize(dated[:mid], "first_half")
    slices["second_half"] = summarize(dated[mid:], "second_half")
    # split within favorite buckets
    fav = [r for r in rows if r["bucket"] in ("F2_0.80-0.90", "F3_0.90-0.95", "F4_0.95-0.99")]
    dog = [r for r in rows if r["bucket"] in ("L1_0.01-0.20", "L2_0.20-0.40")]
    slices["favorites_F2-F4"] = summarize(fav, "favorites_F2-F4")
    slices["longshots_L1-L2"] = summarize(dog, "longshots_L1-L2")
    fav_d = sorted(fav, key=lambda r: r["close_time"] or "")
    dog_d = sorted(dog, key=lambda r: r["close_time"] or "")
    if fav_d:
        m = len(fav_d) // 2
        slices["favorites_first_half"] = summarize(fav_d[:m], "favorites_first_half")
        slices["favorites_second_half"] = summarize(fav_d[m:], "favorites_second_half")
    if dog_d:
        m = len(dog_d) // 2
        slices["longshots_first_half"] = summarize(dog_d[:m], "longshots_first_half")
        slices["longshots_second_half"] = summarize(dog_d[m:], "longshots_second_half")

    def drift_summary(key, label):
        vs = [r[key] for r in rows if r.get(key) is not None]
        if not vs:
            return {"label": label, "n": 0}
        # also tradable: early ask ROI vs close ask ROI for those with early quote
        early_key = {"drift_close_minus_6h": "ask_t6h", "drift_close_minus_3h": "ask_t3h",
                     "drift_close_minus_1h": "ask_t1h"}[key]
        both = [r for r in rows if r.get(early_key) is not None]
        early_rows = []
        close_rows = []
        for r in both:
            a = r[early_key]
            fee = fee_c1_pdf(a)
            cost = a + fee
            early_rows.append({"pnl": r["y"] * 1.0 - cost, "cost": cost, "event_id": r["event_id"] or r["market_id"]})
            close_rows.append({"pnl": r["pnl"], "cost": r["cost"], "event_id": r["event_id"] or r["market_id"]})

        def ev_ci(rs):
            ev = defaultdict(list)
            for x in rs:
                ev[x["event_id"]].append((x["pnl"], x["cost"]))
            return bootstrap_roi_clustered(list(ev.values()))

        return {
            "label": label,
            "n": len(vs),
            "mean_drift": round(sum(vs) / len(vs), 5),
            "median_drift": round(statistics.median(vs), 5),
            "n_up": sum(1 for v in vs if v > 0),
            "n_down": sum(1 for v in vs if v < 0),
            "n_flat": sum(1 for v in vs if v == 0),
            "early_roi": ev_ci(early_rows),
            "same_set_close_roi": ev_ci(close_rows),
        }

    h4 = {
        "tip_source_counts": {
            "game_start": sum(1 for r in rows if r["tip_source"] == "game_start"),
            "close_time_proxy": sum(1 for r in rows if r["tip_source"] == "close_time_proxy"),
        },
        "T-6h": drift_summary("drift_close_minus_6h", "T-6h"),
        "T-3h": drift_summary("drift_close_minus_3h", "T-3h"),
        "T-1h": drift_summary("drift_close_minus_1h", "T-1h"),
    }
    # by sport mean drift 6h
    h4["by_sport_T-6h"] = {}
    for sport in ("NBA", "NFL", "NHL"):
        vs = [r["drift_close_minus_6h"] for r in rows if r["sport"] == sport and r.get("drift_close_minus_6h") is not None]
        h4["by_sport_T-6h"][sport] = {
            "n": len(vs),
            "mean": round(sum(vs) / len(vs), 5) if vs else None,
            "median": round(statistics.median(vs), 5) if vs else None,
        }

    # spread descriptive
    spreads = [r["spread"] for r in rows if r.get("spread") is not None]
    h5 = {
        "n_with_bid": len(spreads),
        "median_spread": round(statistics.median(spreads), 4) if spreads else None,
        "mean_spread": round(sum(spreads) / len(spreads), 4) if spreads else None,
        "by_bucket": {},
    }
    for b in ("L1_0.01-0.20", "L2_0.20-0.40", "mid_0.40-0.60", "F1_0.60-0.80",
              "F2_0.80-0.90", "F3_0.90-0.95", "F4_0.95-0.99"):
        vs = [r["spread"] for r in rows if r["bucket"] == b and r.get("spread") is not None]
        h5["by_bucket"][b] = {
            "n": len(vs),
            "median": round(statistics.median(vs), 4) if vs else None,
        }

    out = {
        "generated_pt": datetime.now().strftime("%Y-%m-%d %H:%M:%S PT"),
        "source": "pm.db (frozen 2026-10-28), Kalshi kind=outcome markets with price candles",
        "coverage_note": (
            "pm.db has ~158k settled Kalshi markets but price candles only for moneyline/outcome "
            "(NBA/NFL/NHL). Spreads, totals, alts, and props have no prices here. "
            "Price window roughly 2025-04 to early/mid 2026 depending on sport. "
            "game_start is usually missing; snapshot uses close_time-2m as tip proxy."
        ),
        "n_markets_priced": len(markets),
        "n_usable_snapshots": len(rows),
        "dropped_no_snap": dropped_no_snap,
        "fee_convention_1_contract": "PDF/repo ceil-to-cent (matches official 1-contract table)",
        "h1_slices": slices,
        "h4": {k: ({kk: ({a: (round(b, 4) if isinstance(b, float) else b) for a, b in vv.items()} if isinstance(vv, dict) else vv)
                     if isinstance(vv, dict) else (round(vv, 4) if isinstance(vv, float) else vv)
                     for kk, vv in v.items()} if isinstance(v, dict) else v)
               for k, v in h4.items()},
        "h5_spreads": h5,
    }
    # fix h4 rounding mess - just dump with default
    out["h4"] = h4
    dest = OUT / "sweep1_pm_flb_results.json"
    dest.write_text(json.dumps(out, indent=2, default=str))
    (SCRATCH / "sweep1_pm_flb_results.json").write_text(json.dumps(out, indent=2, default=str))
    print("Wrote", dest)
    # print key slices
    for k in ("all", "NBA", "NFL", "NHL", "L1_0.01-0.20", "L2_0.20-0.40", "mid_0.40-0.60",
              "F1_0.60-0.80", "F2_0.80-0.90", "F3_0.90-0.95", "F4_0.95-0.99",
              "favorites_F2-F4", "longshots_L1-L2", "first_half", "second_half",
              "favorites_first_half", "favorites_second_half",
              "longshots_first_half", "longshots_second_half"):
        if k in slices:
            s = slices[k]
            print(k, "n=", s.get("n"), "events=", s.get("n_events"),
                  "hit=", s.get("hit_rate"), "be=", s.get("mean_cost_be"),
                  "edge=", s.get("hit_minus_be"), "roi=", s.get("roi_after_fees"))
    print("H4", json.dumps({k: h4[k] for k in ("tip_source_counts", "T-6h", "T-3h", "T-1h", "by_sport_T-6h")}, indent=2, default=str)[:4000])


if __name__ == "__main__":
    t0 = time.time()
    extract_slim()
    analyze()
    print("total", time.time() - t0, "s")
