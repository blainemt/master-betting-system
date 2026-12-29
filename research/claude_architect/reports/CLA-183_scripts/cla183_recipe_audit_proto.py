#!/usr/bin/env python3
"""CLA-183 prototype: shadow audit of probability "recipes" (clip, sharpen, blend) against a price anchor.

NOT EXECUTED. The research runner refuses Python, so this file has never been run.
First test once Python is available:

    python3 cla183_recipe_audit_proto.py --selftest      # must print: selftest ok

Research / shadow only. It reads leg dicts and returns audit rows. It places nothing,
opens no database and writes nothing unless --out is given.

Why it exists (CLA-183 report, sections 3, 6, 8, 10):
  * Sharpening 97%+ probabilities to 0.999 worsened Brier on every panel tested.
  * Clipping helps only an over-confident input (NCAAB cal_p) and then recovers about a
    tenth of what the Kalshi mid recovers.
  * The useful number at ticket level is joint_ratio = prod(cal_p) / prod(anchor).
    On 13 walk-forward 16-leg slates ranked by cal_p it ran 1.91 to 3.56, and the realized
    all-hit rate (4 of 13) matched the anchor's joint claim (30.5%), not the model's (78.5%).

Input leg dict (all values known before placement):
  ticker, sport, leg_class, side, ask, bid, cal_p,
  optional: is_prot (bool), twin_ask, twin_bid (standard twin of a *PROT series),
            table_p (walk-forward distance-table probability for a tail total).
"""
import argparse
import json
import math
import sys

SCHEMA = "cla183.recipe_audit.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

WIDTH_CAP = 0.05      # a mid is trusted only on quotes this tight or tighter
OVER_ANCHOR = 0.05    # CLA-103 disagreement threshold (cal_p minus anchor)
RATIO_FLAG = 1.5      # rule A1; judgment, below the lowest observed model-ranked slate (1.91)
N_OVER_FLAG = 4       # rule A1; lowest observed count on those slates
SHARP_AT, SHARP_TO = 0.97, 0.999
CLIP_AT = 0.95
EPS = 1e-9


def mid_of(ask, bid):
    """Own-side mid, or None when the quote is one-sided or wider than WIDTH_CAP."""
    if ask is None or bid is None:
        return None
    if not (0.0 < ask < 1.0) or bid <= 0.0 or bid > ask:
        return None
    if (ask - bid) > WIDTH_CAP + EPS:
        return None
    return (ask + bid) / 2.0


def anchor(leg):
    """Return (p_anchor, anchor_src). Order: own mid, standard twin mid (for *PROT), table, none."""
    m = mid_of(leg.get("ask"), leg.get("bid"))
    if m is not None:
        return m, "mid"
    if leg.get("is_prot"):
        tm = mid_of(leg.get("twin_ask"), leg.get("twin_bid"))
        if tm is not None:
            return tm, "twin_mid"
    tp = leg.get("table_p")
    if tp is not None and 0.0 < tp < 1.0:
        return tp, "table"
    return None, "none"


def leg_row(leg):
    sport = str(leg.get("sport", "")).lower()
    if sport not in CORE_SPORTS:
        raise ValueError("out-of-scope sport: %r" % (leg.get("sport"),))
    c = float(leg["cal_p"])
    if not (0.0 < c < 1.0):
        raise ValueError("cal_p must be in (0, 1): %r" % (c,))
    a, src = anchor(leg)
    ask, bid = leg.get("ask"), leg.get("bid")
    return {
        "ticker": leg.get("ticker"),
        "sport": sport,
        "leg_class": leg.get("leg_class"),
        "side": leg.get("side"),
        "ask": ask,
        "bid": bid,
        "width": None if ask is None or bid is None else round(ask - bid, 4),
        "cal_p": c,
        "p_anchor": a,
        "anchor_src": src,
        "p_clip95": min(c, CLIP_AT),
        "p_sharp97": SHARP_TO if c >= SHARP_AT else c,
        "p_blend80": None if a is None else 0.8 * c + 0.2 * a,
        "d_model_anchor": None if a is None else c - a,
        "flag_over_anchor_5pp": a is not None and (c - a) > OVER_ANCHOR + EPS,
        "flag_97_unanchored": c >= SHARP_AT and (a is None or a < SHARP_AT),
        "result": None,
        "graded_ts_utc": None,
    }


def _joint(ps):
    return math.exp(sum(math.log(p) for p in ps))


def ticket_row(legs, ticket_id=None, venue="kalshi", stake_usd=0.0, posted_multiplier=None, ts_utc=None):
    """Audit one ticket. stake_usd is recorded only; shadow rows carry 0.0."""
    rows = [leg_row(l) for l in legs]
    joint_cal = _joint([r["cal_p"] for r in rows])
    all_anchored = all(r["p_anchor"] is not None for r in rows)
    joint_anchor = _joint([r["p_anchor"] for r in rows]) if all_anchored else None
    ratio = None if joint_anchor is None else joint_cal / joint_anchor
    n_over = sum(1 for r in rows if r["flag_over_anchor_5pp"])
    return {
        "schema": SCHEMA,
        "ts_utc": ts_utc,
        "ticket_id": ticket_id,
        "venue": venue,
        "stake_usd": float(stake_usd),
        "n_legs": len(rows),
        "posted_multiplier": posted_multiplier,
        "joint_cal": joint_cal,
        "joint_clip95": _joint([r["p_clip95"] for r in rows]),
        "joint_sharp97": _joint([r["p_sharp97"] for r in rows]),
        "joint_anchor": joint_anchor,
        "joint_ratio": ratio,
        "breakeven_mult_anchor": None if not joint_anchor else 1.0 / joint_anchor,
        "n_over_anchor_5pp": n_over,
        "n_97_unanchored": sum(1 for r in rows if r["flag_97_unanchored"]),
        "n_unanchored": sum(1 for r in rows if r["p_anchor"] is None),
        "audit_overclaim": (ratio is not None and ratio > RATIO_FLAG) or n_over >= N_OVER_FLAG,
        "legs": rows,
    }


def sharpen_breakeven(mean_q, sharp_to=SHARP_TO):
    """Hit rate above which moving mean_q to sharp_to lowers the Brier score."""
    return (mean_q + sharp_to) / 2.0


def _selftest():
    # Ticket A: two tight legs, model close to the mid.
    a = ticket_row([
        {"ticker": "A1", "sport": "nba", "leg_class": "NO_CEILING", "side": "no", "ask": 0.95, "bid": 0.93, "cal_p": 0.975},
        {"ticker": "A2", "sport": "nhl", "leg_class": "NO_CEILING", "side": "no", "ask": 0.93, "bid": 0.91, "cal_p": 0.92},
    ])
    assert abs(a["joint_cal"] - 0.8970) < 1e-4, a["joint_cal"]
    assert abs(a["joint_anchor"] - 0.8648) < 1e-4, a["joint_anchor"]
    assert abs(a["joint_ratio"] - 1.0372) < 1e-3, a["joint_ratio"]
    assert a["n_over_anchor_5pp"] == 0 and a["n_97_unanchored"] == 1
    assert a["audit_overclaim"] is False

    # Ticket B: sixteen legs, model 5.5 points above a 0.93 mid on each.
    legs = [{"ticker": "B%d" % i, "sport": "ncaab", "leg_class": "TAIL_TOTAL_NO", "side": "no",
             "ask": 0.94, "bid": 0.92, "cal_p": 0.985} for i in range(16)]
    b = ticket_row(legs)
    assert b["n_legs"] == 16
    assert abs(b["joint_cal"] - 0.7852) < 1e-3, b["joint_cal"]
    assert abs(b["joint_anchor"] - 0.3131) < 1e-3, b["joint_anchor"]
    assert abs(b["joint_ratio"] - 2.5076) < 5e-3, b["joint_ratio"]
    assert b["n_over_anchor_5pp"] == 16 and b["audit_overclaim"] is True
    assert b["joint_sharp97"] > b["joint_cal"] > b["joint_clip95"]

    # Wide quote: no mid; *PROT falls back to the twin; otherwise to the table; otherwise none.
    assert mid_of(0.95, 0.85) is None
    pa, src = anchor({"ask": 0.95, "bid": 0.85, "is_prot": True, "twin_ask": 0.92, "twin_bid": 0.90})
    assert src == "twin_mid" and abs(pa - 0.91) < 1e-9, (pa, src)
    assert anchor({"ask": 0.95, "bid": None, "table_p": 0.93}) == (0.93, "table")
    assert anchor({"ask": 0.95, "bid": None}) == (None, "none")

    # Break-even used in report section 8.
    assert abs(sharpen_breakeven(0.9765) - 0.98775) < 1e-9

    # Scope guard.
    try:
        leg_row({"sport": "soccer", "cal_p": 0.9})
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-scope sport accepted")
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-183 recipe audit (shadow only)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--tickets", help="JSONL file: one object per line with a 'legs' list")
    ap.add_argument("--out", help="write audit rows here (JSONL); default stdout")
    args = ap.parse_args(argv)
    if args.selftest:
        _selftest()
        return 0
    if not args.tickets:
        ap.error("give --selftest or --tickets")
    out = open(args.out, "w") if args.out else sys.stdout
    try:
        with open(args.tickets) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                t = json.loads(line)
                row = ticket_row(t["legs"], ticket_id=t.get("ticket_id"), venue=t.get("venue", "kalshi"),
                                 stake_usd=0.0, posted_multiplier=t.get("posted_multiplier"),
                                 ts_utc=t.get("ts_utc"))
                out.write(json.dumps(row) + "\n")
    finally:
        if args.out:
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
