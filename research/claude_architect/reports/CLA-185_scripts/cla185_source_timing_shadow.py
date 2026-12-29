"""CLA-185 prototype: per-leg source-timing shadow row.

NOT EXECUTED. Python was refused in the session that wrote this file, so the
code is untested. It is a specification in code form for report section 10.2.

Shadow only: `timing_row` never blocks, never edits a ticket and never calls a
trading API. The caller appends one JSON line per leg per placement attempt to
`data/shadow/source_timing_YYYY-MM-DD.jsonl`; the grader later fills `result`
and `settled_utc` from Kalshi settlement.

Flags (see report section 10.1):
  flag_after_tip_unlabelled  leg bought after scheduled tip on a ticket or leg
                             that carries no live marker
  flag_drift_down            bid/ask midpoint is 2c or more below the midpoint
                             recorded when the leg was selected
Logged with no rule (rejected in the walk-forward tests): model_age_h,
horizon_bucket, quote_age_s.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

DRIFT_DOWN_C = 2.0  # cents; fixed before outcomes were read


def _dt(x: Any) -> Optional[datetime]:
    """Parse an ISO stamp to an aware UTC datetime. None if missing or naive."""
    if not x:
        return None
    try:
        d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d.astimezone(timezone.utc) if d.tzinfo else None


def _bucket(mins: Optional[float]) -> Optional[str]:
    if mins is None:
        return None
    if mins < 0:
        return "after"
    if mins < 60:
        return "0-60"
    if mins < 180:
        return "60-180"
    if mins < 480:
        return "180-480"
    return "480+"


def timing_row(leg: Mapping[str, Any], ticket_tag: str, now: datetime, is_live: bool) -> dict:
    """One shadow row for one leg at one placement attempt.

    `leg` needs: ticker, side; optional: sport, leg_class, tip, quote_ts, bid,
    ask, sel_mid, sel_ts, model_generated, p_used, p_source.
    `now` must be timezone-aware. `is_live` is the builder's own live marker
    (for example preplacement_gate.leg_is_live(leg) or a live ticket tag).
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(timezone.utc)
    tip = _dt(leg.get("tip"))
    q_ts = _dt(leg.get("quote_ts"))
    sel_ts = _dt(leg.get("sel_ts"))
    mg = _dt(leg.get("model_generated"))
    bid, ask = leg.get("bid"), leg.get("ask")
    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
    mins = (tip - now).total_seconds() / 60 if tip else None
    sel_mid = leg.get("sel_mid")
    drift = 100 * (mid - sel_mid) if mid is not None and sel_mid is not None else None
    return {
        "ts_utc": now.isoformat(),
        "ticket_tag": ticket_tag,
        "ticker": leg["ticker"],
        "side": leg["side"],
        "sport": leg.get("sport"),
        "leg_class": leg.get("leg_class"),
        "tip_utc": tip.isoformat() if tip else None,
        "mins_to_tip": None if mins is None else round(mins, 1),
        "horizon_bucket": _bucket(mins),
        "live_label": bool(is_live),
        "flag_after_tip_unlabelled": bool(mins is not None and mins < 0 and not is_live),
        "quote_age_s": (now - q_ts).total_seconds() if q_ts else None,
        "bid": bid,
        "ask": ask,
        "mid": mid,
        "width_c": None if mid is None else round(100 * (ask - bid), 1),
        "sel_mid": sel_mid,
        "sel_ts": sel_ts.isoformat() if sel_ts else None,
        "drift_c": None if drift is None else round(drift, 1),
        "flag_drift_down": bool(drift is not None and drift <= -DRIFT_DOWN_C),
        "model_age_h": (now - mg).total_seconds() / 3600 if mg else None,
        "p_used": leg.get("p_used"),
        "p_source": leg.get("p_source"),
        "result": None,
        "settled_utc": None,
    }


def append_rows(path: str, legs, ticket_tag: str, now: datetime, live_fn) -> int:
    """Append one row per leg. `live_fn(leg)` returns the builder's live marker."""
    n = 0
    with open(path, "a", encoding="utf-8") as fh:
        for leg in legs:
            fh.write(json.dumps(timing_row(leg, ticket_tag, now, bool(live_fn(leg)))) + "\n")
            n += 1
    return n
