"""CLA-946 status stamp v2 (shadow only, UNEXECUTED).

python3 needs approval in the Claude Architect parallel runner, so this file
was written against the executed jq programs in README.md and has never run.
It logs; it never gates, re-prices or places anything.

Schema: cla946.status_stamp.v2 (report section 9.4).
"""

SCHEMA = "cla946.status_stamp.v2"

# CLA-180 frozen shifts (log-odds), kept only to score the sealed forward test.
FROZEN_SHIFT = {
    "LIVE_0_15MIN": -0.381,
    "LIVE_15_60MIN": -0.249,
    "LIVE_60MIN_PLUS": -0.142,
}


def status_from_lead(lead_min):
    """Clock status from minutes between placement and the trusted start."""
    if lead_min is None:
        return "UNKNOWN"
    if lead_min >= 360:
        return "PRE_6H_PLUS"
    if lead_min >= 15:
        return "PRE"
    if lead_min >= 0:
        return "PRE_LAST_15MIN"
    if lead_min >= -15:
        return "LIVE_0_15MIN"
    if lead_min >= -60:
        return "LIVE_15_60MIN"
    return "LIVE_60MIN_PLUS"


def trusted_start(espn_or_odds_start, kalshi_start):
    """Earliest known start (epoch seconds); None if neither is present."""
    known = [t for t in (espn_or_odds_start, kalshi_start) if t is not None]
    return min(known) if known else None


def quote_shape(ask, bid):
    if ask is None or bid is None or bid < 0.30:
        return "ONE_SIDED"
    width_c = int(round((ask - bid) * 100))  # whole cents; avoids float edge at 5c
    return "TIGHT" if width_c <= 4 else "WIDE"


def p_leg(ask, bid):
    """Leg probability used for a floor check: min(ask, mid) on a tight book."""
    shape = quote_shape(ask, bid)
    if shape == "ONE_SIDED":
        return None
    mid = (ask + bid) / 2.0
    return min(ask, mid) if shape == "TIGHT" else mid


def slate_running_resid(done_legs, min_legs=50):
    """Mean (hit - mid) over legs in games finished 30+ min before placement.

    Logged only: CLA-946 section 5 found no predictive content.
    """
    if len(done_legs) < min_legs:
        return None
    return sum(hit - mid for hit, mid in done_legs) / float(len(done_legs))


def flags_for(status, shape, running_resid, ledger_live=None):
    out = []
    live = status.startswith("LIVE_")
    if status in ("LIVE_0_15MIN", "LIVE_15_60MIN"):
        out.append("CLOCK_FIRST_HOUR")  # log only
    if live and shape == "WIDE":
        out.append("WIDE_INPLAY")  # already handled by the mid floor
    if status == "UNKNOWN":
        out.append("START_UNKNOWN")  # audit: not evaluated, never "pre-game"
    if running_resid is not None and running_resid <= -0.03:
        out.append("SLATE_RUNNING_UNDER")  # log only
    if ledger_live is not None and status != "UNKNOWN" and live != bool(ledger_live):
        out.append("LEDGER_LIVE_FLAG_MISMATCH")
    return out


def stamp(leg, placed_at, done_legs=()):
    """leg: dict with ticker, side, ask, bid, espn_start, kalshi_start, live."""
    start = trusted_start(leg.get("espn_start"), leg.get("kalshi_start"))
    lead = None if start is None else (start - placed_at) / 60.0
    status = status_from_lead(lead)
    shape = quote_shape(leg.get("ask"), leg.get("bid"))
    resid = slate_running_resid(list(done_legs))
    return {
        "schema": SCHEMA,
        "leg_ticker": leg.get("ticker"),
        "side": leg.get("side"),
        "ask": leg.get("ask"),
        "bid": leg.get("bid"),
        "quote_shape": shape,
        "p_leg": p_leg(leg.get("ask"), leg.get("bid")),
        "lead_min": lead,
        "status_at_placement": status,
        "slate_running_resid": resid,
        "slate_done_legs": len(done_legs),
        "flags": flags_for(status, shape, resid, leg.get("live")),
        "enforced": False,
        "result": None,
    }


def score_sealed(units):
    """units: dicts with a (ask), p_frozen, y (0/1). Run only after the holdout opens."""
    n = len(units)
    if n == 0:
        return None
    hits = sum(u["y"] for u in units)
    return {
        "n": n,
        "hits": hits,
        "expected_ask": sum(u["a"] for u in units),
        "expected_frozen": sum(u["p_frozen"] for u in units),
        "brier_ask": sum((u["y"] - u["a"]) ** 2 for u in units) / n,
        "brier_frozen": sum((u["y"] - u["p_frozen"]) ** 2 for u in units) / n,
    }


def _self_test():
    assert status_from_lead(None) == "UNKNOWN"
    assert status_from_lead(400) == "PRE_6H_PLUS"
    assert status_from_lead(15) == "PRE"
    assert status_from_lead(0) == "PRE_LAST_15MIN"
    assert status_from_lead(-15) == "LIVE_0_15MIN"
    assert status_from_lead(-35) == "LIVE_15_60MIN"
    assert status_from_lead(-61) == "LIVE_60MIN_PLUS"
    assert quote_shape(0.95, 0.91) == "TIGHT"
    assert quote_shape(0.95, 0.90) == "WIDE"
    assert quote_shape(0.95, 0.10) == "ONE_SIDED"
    assert p_leg(0.95, 0.10) is None
    assert abs(p_leg(0.95, 0.93) - 0.94) < 1e-9
    assert slate_running_resid([(1, 0.9)] * 10) is None
    assert trusted_start(None, None) is None
    assert trusted_start(100, 700) == 100
    row = stamp({"ticker": "X", "side": "yes", "ask": 0.86, "bid": 0.82,
                 "espn_start": 0, "kalshi_start": 600, "live": False}, 2100)
    assert row["status_at_placement"] == "LIVE_15_60MIN"
    assert "CLOCK_FIRST_HOUR" in row["flags"]
    assert "LEDGER_LIVE_FLAG_MISMATCH" in row["flags"]
    return "selftest ok"


if __name__ == "__main__":
    print(_self_test())
