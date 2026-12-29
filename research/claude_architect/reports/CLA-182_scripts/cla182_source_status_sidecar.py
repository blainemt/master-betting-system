#!/usr/bin/env python3
"""CLA-182 source-status sidecar (SHADOW ONLY).

NEVER EXECUTED: the research runner refuses python3, so this file was written
and checked by reading only. Run `python3 cla182_source_status_sidecar.py --selftest`
before trusting it.

Purpose
-------
Attach a per-leg "source status" record to every candidate leg at decision time,
so the pre-bet audit and the post-mortem can read one row per leg that says how
old each input was when the leg was priced. The CLA-182 walk-forward found that
these fields do NOT predict hit rate against the Kalshi mid, so this module
never vetoes, never re-prices and never changes a stake. It writes telemetry.

Inputs (read-only files; no database is opened)
-----------------------------------------------
  --tracker   JSONL in the research/forward_tracker/log.jsonl layout
              (fields: leg, ticker, sport, market, side, tip, logged_at,
               model_generated, ask, bid, cal_p, model_p, injury, cal_method)
  --asof      ISO-8601 decision time (default: now, UTC)
  --out       output JSONL path (default: stdout)

Output schema: cla182.source_status.v1 (one JSON object per leg)
  schema, asof_utc, leg, ticker, sport, market, side, prot,
  tip_utc, min_to_tip, phase,
  model_generated_utc, model_age_h, quote_logged_utc, quote_age_min,
  ask, bid, mid, width_c, p_ref, p_model,
  inj_label, inj_class, p_source,
  flags[], status, action
`action` is always "none" while the module is in shadow.
"""
import argparse
import datetime as dt
import json
import sys
from typing import Dict, Iterable, List, Optional

SCHEMA = "cla182.source_status.v1"

# Thresholds fixed before the CLA-182 backtest was run (not fitted).
MODEL_STALE_H = 6.0       # model snapshot older than this at decision time
QUOTE_STALE_MIN = 90.0    # tracker cadence is hourly; 90 min = one missed slot
QUOTE_WIDE_C = 4.5        # ask - bid of 5 cents or more (float-safe cut)
LIVE_GRACE_MIN = 15.0     # scheduled tip to real start allowance

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SPORT_ALIASES = {"cbb": "ncaab", "cfb": "ncaaf"}


def parse_ts(s: Optional[str]) -> Optional[dt.datetime]:
    """Parse an ISO-8601 stamp with or without offset; return aware UTC."""
    if not s or len(s) < 19:
        return None
    txt = s.strip()
    if txt.endswith("Z"):
        txt = txt[:-1] + "+00:00"
    try:
        t = dt.datetime.fromisoformat(txt)
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return t.astimezone(dt.timezone.utc)


def _iso(t: Optional[dt.datetime]) -> Optional[str]:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def norm_sport(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    s = s.lower()
    return SPORT_ALIASES.get(s, s)


def latest_quote_asof(rows: Iterable[dict], asof: dt.datetime) -> Dict[str, dict]:
    """Keep, per leg, the last tracker row logged at or before `asof`.

    Rows logged after `asof` are ignored, which is what makes the record
    usable in a backtest (no look-ahead)."""
    best: Dict[str, dict] = {}
    for r in rows:
        t = parse_ts(r.get("logged_at"))
        if t is None or t > asof:
            continue
        k = r.get("leg")
        if not k:
            continue
        if k not in best or t > best[k]["_t"]:
            r = dict(r)
            r["_t"] = t
            best[k] = r
    return best


def leg_status(row: dict, asof: dt.datetime, has_live_p: bool = False) -> Optional[dict]:
    """Build one status record from the latest as-of tracker row for a leg."""
    sport = norm_sport(row.get("sport"))
    if sport not in CORE_SPORTS:
        return None  # standing rule: six core sports only
    tip = parse_ts(row.get("tip"))
    mg = parse_ts(row.get("model_generated"))
    qt = row.get("_t") or parse_ts(row.get("logged_at"))
    ask, bid = row.get("ask"), row.get("bid")
    mid = None
    width_c = None
    if ask is not None:
        if bid is not None and bid > 0:
            mid = (ask + bid) / 2.0
            width_c = round((ask - bid) * 100.0, 2)
        else:
            mid = ask  # one-sided quote: no bid to average with
    min_to_tip = (tip - asof).total_seconds() / 60.0 if tip else None
    model_age_h = (asof - mg).total_seconds() / 3600.0 if mg else None
    quote_age_min = (asof - qt).total_seconds() / 60.0 if qt else None

    if min_to_tip is None:
        phase = "unknown"
    elif min_to_tip >= 0:
        phase = "pre"
    elif min_to_tip >= -LIVE_GRACE_MIN:
        phase = "tipping"
    else:
        phase = "live"

    inj = row.get("injury")
    if sport != "nba" or inj is None:
        inj_class = "unknown"
    elif inj == "Not listed":
        inj_class = "clean"
    else:
        inj_class = "listed"

    p_model = row.get("cal_p")
    p_source = "model" if p_model is not None else ("market_fallback" if mid is not None else "none")

    flags: List[str] = []
    if model_age_h is not None and model_age_h >= MODEL_STALE_H:
        flags.append("MODEL_STALE_6H")
    if quote_age_min is None or quote_age_min > QUOTE_STALE_MIN:
        flags.append("QUOTE_STALE_90M")
    if width_c is not None and width_c >= QUOTE_WIDE_C:
        flags.append("QUOTE_WIDE_5C")
    if bid is None or (bid is not None and bid <= 0):
        flags.append("QUOTE_ONE_SIDED")
    if inj_class == "listed":
        flags.append("INJ_LISTED")
    if p_model is None:
        flags.append("NO_MODEL_P")
    if phase == "live" and not has_live_p:
        flags.append("PHASE_LIVE_NO_LIVE_P")

    # RED is reserved for a correctness fault (a pre-game number on a live leg).
    # Everything else is AMBER telemetry: CLA-182 found no hit-rate penalty.
    if "PHASE_LIVE_NO_LIVE_P" in flags:
        status = "RED"
    elif flags:
        status = "AMBER"
    else:
        status = "GREEN"

    ticker = row.get("ticker") or ""
    return {
        "schema": SCHEMA,
        "asof_utc": _iso(asof),
        "leg": row.get("leg"),
        "ticker": ticker,
        "sport": sport,
        "market": row.get("market"),
        "side": row.get("side"),
        "prot": "PROT" in ticker,
        "tip_utc": _iso(tip),
        "min_to_tip": None if min_to_tip is None else round(min_to_tip, 1),
        "phase": phase,
        "model_generated_utc": _iso(mg),
        "model_age_h": None if model_age_h is None else round(model_age_h, 2),
        "quote_logged_utc": _iso(qt),
        "quote_age_min": None if quote_age_min is None else round(quote_age_min, 1),
        "ask": ask,
        "bid": bid,
        "mid": None if mid is None else round(mid, 4),
        "width_c": width_c,
        "p_ref": None if mid is None else round(mid, 4),  # the calibrated number
        "p_model": p_model,
        "inj_label": inj,
        "inj_class": inj_class,
        "p_source": p_source,
        "flags": flags,
        "status": status,
        "action": "none",  # shadow: never veto, never re-price, never resize
    }


def build(rows: Iterable[dict], asof: dt.datetime) -> List[dict]:
    out = []
    for r in latest_quote_asof(rows, asof).values():
        rec = leg_status(r, asof)
        if rec is not None:
            out.append(rec)
    return out


def _selftest() -> None:
    asof = parse_ts("2026-12-03T23:00:00+00:00")
    base = {
        "sport": "nba", "market": "player_points", "side": "no",
        "ticker": "KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25",
        "leg": "KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25:no",
        "tip": "2026-12-03T19:00:00-08:00",            # 03:00 UTC Dec 4
        "model_generated": "2026-12-03T22:40:00+00:00",  # 20 min old
        "logged_at": "2026-12-03T14:45:00-08:00",        # 22:45 UTC, 15 min old
        "ask": 0.94, "bid": 0.92, "cal_p": 0.935, "injury": "Not listed",
    }
    r = build([base], asof)[0]
    assert r["status"] == "GREEN" and r["flags"] == [], r
    assert abs(r["mid"] - 0.93) < 1e-9 and r["width_c"] == 2.0
    assert r["phase"] == "pre" and r["min_to_tip"] == 240.0
    assert abs(r["model_age_h"] - 0.33) < 0.01 and r["quote_age_min"] == 15.0

    stale = dict(base, model_generated="2026-12-03T10:00:00+00:00")
    assert build([stale], asof)[0]["flags"] == ["MODEL_STALE_6H"]

    wide = dict(base, ask=0.97, bid=0.91)
    assert "QUOTE_WIDE_5C" in build([wide], asof)[0]["flags"]

    listed = dict(base, injury="Day-To-Day")
    assert build([listed], asof)[0]["inj_class"] == "listed"

    # a quote logged after the decision time must be ignored (no look-ahead)
    future = dict(base, logged_at="2026-12-03T16:30:00-08:00", ask=0.99, bid=0.98)
    r2 = build([base, future], asof)[0]
    assert r2["ask"] == 0.94, r2

    # pre-game number on a leg whose game started 40 minutes ago
    late = parse_ts("2026-12-04T03:40:00+00:00")
    r3 = build([base], late)[0]
    assert r3["phase"] == "live" and r3["status"] == "RED"
    assert "PHASE_LIVE_NO_LIVE_P" in r3["flags"] and r3["action"] == "none"

    # college labels are normalised; non-core sports are dropped
    assert build([dict(base, sport="cbb")], asof)[0]["sport"] == "ncaab"
    assert build([dict(base, sport="soccer")], asof) == []
    print("selftest ok")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tracker")
    ap.add_argument("--asof")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        _selftest()
        return 0
    if not a.tracker:
        ap.error("--tracker is required")
    asof = parse_ts(a.asof) if a.asof else dt.datetime.now(dt.timezone.utc)
    if asof is None:
        ap.error("--asof is not an ISO-8601 time")
    rows = []
    with open(a.tracker, "r") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    recs = build(rows, asof)
    out = open(a.out, "w") if a.out else sys.stdout
    try:
        for rec in recs:
            out.write(json.dumps(rec, sort_keys=True) + "\n")
    finally:
        if a.out:
            out.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
