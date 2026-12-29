#!/usr/bin/env python3
"""CLA-213 prototype: quote class v2 (empty-book veto, mid ranking, twin fields).

Research prototype only. Reads JSONL, writes JSONL. It does not call Kalshi,
does not open any database and is not wired into the placer.

NOT EXECUTED: python3 is refused in the research runner. The same logic was
executed as a jq program (README.md, program P9) on the 18 vectors below.
First step for whoever picks this up:
    python3 cla213_quote_class_v2.py --selftest      # must print "selftest ok"

Usage:
    python3 cla213_quote_class_v2.py classify legs.jsonl > shadow_rows.jsonl
    python3 cla213_quote_class_v2.py rank     legs.jsonl > ranked_rows.jsonl

Input leg row: ticker, side, ask, bid (own side, dollars 0-1); optional
    lead_min (minutes from quote to scheduled start), game_state
    ("pre", "live", "final"), ask_size (contracts), model_p (raw model),
    cal_p, twin_ask, twin_bid (standard twin of a *PROT YES leg, same moment).
"""
import json
import sys

BAND_LO = 0.80            # GB-145 table definition
BAND_HI = 0.98            # GB-145 table definition; 98c rung on shadow watch
TIGHT_MAX_WIDTH_C = 4     # matches preplacement_gate.OOS_MAX_SPREAD
WIDE_MIN_WIDTH_C = 8      # 8c+ with a real bid: audit at the mid
EMPTY_BOOK_BID = 0.30     # bid under 30c: 96 legs hit 38.5% vs a 93.0c ask
MIN_SIZE = 5              # GB-145 definition; untested (no size history)
MIN_LEAD_MIN = 5.0
PROT_PREMIUM = 0.023      # mean protected ask minus twin mid (238 legs)
EPS = 1e-4
RULE_VERSION = "cla213-v2"


def series_of(ticker):
    return (ticker or "").split("-")[0]


def twin_ticker_of(ticker):
    """Standard twin of a *PROT ticker, else None."""
    if ticker and "PROT-" in ticker.split("-")[0] + "-":
        return ticker.replace("PROT-", "-", 1)
    return None


def _class(ask, bid, lead_min=None, game_state=None, ask_size=None):
    """Return (quote_class, width_c, mid). First matching rule wins."""
    if ask is None or bid is None or bid <= 0:
        return "NO_BID", None, None
    width_c = int(round((ask - bid) * 100))
    mid = round((ask + bid) / 2.0, 4)
    if game_state in ("live", "final") or (lead_min is not None and lead_min < MIN_LEAD_MIN):
        return "IN_PLAY_OR_AT_START", width_c, mid
    if ask < BAND_LO - EPS or ask > BAND_HI + EPS:
        return "OUT_OF_BAND", width_c, mid
    if ask_size is not None and ask_size < MIN_SIZE:
        return "THIN", width_c, mid
    if bid < EMPTY_BOOK_BID - EPS:
        return "EMPTY_BOOK", width_c, mid
    if width_c >= WIDE_MIN_WIDTH_C:
        return "WIDE_BID_BACKED", width_c, mid
    if width_c > TIGHT_MAX_WIDTH_C:
        return "WIDE_5_7C", width_c, mid
    return "TIGHT", width_c, mid


def classify(leg):
    """Shadow row for one candidate leg. Fails closed on a missing bid."""
    ask, bid = leg.get("ask"), leg.get("bid")
    qc, width_c, mid = _class(ask, bid, leg.get("lead_min"), leg.get("game_state"),
                              leg.get("ask_size"))
    model_p = leg.get("model_p")
    if qc == "NO_BID":
        p_use = None
    elif qc == "EMPTY_BOOK" and model_p is not None:
        p_use = min(mid, model_p)
    else:
        p_use = mid
    reasons = []
    if leg.get("ask_size") is None:
        reasons.append("size_unknown")
    if qc != "TIGHT":
        reasons.append(qc.lower())
    out = {
        "ticker": leg.get("ticker"), "side": leg.get("side"),
        "series": series_of(leg.get("ticker")),
        "ask": ask, "bid": bid, "width_c": width_c, "mid": mid, "p_use": p_use,
        "model_p": model_p, "cal_p": leg.get("cal_p"),
        "ask_size": leg.get("ask_size"), "lead_min": leg.get("lead_min"),
        "quote_class": qc, "eligible": qc == "TIGHT",
        "twin_ticker": None, "twin_mid": None, "twin_class": None, "p_prot": None,
        "reasons": reasons, "rule_version": RULE_VERSION,
    }
    twin = twin_ticker_of(leg.get("ticker"))
    if twin and leg.get("side") == "yes":
        out["twin_ticker"] = twin
        tqc, _, tmid = _class(leg.get("twin_ask"), leg.get("twin_bid"),
                              leg.get("lead_min"), leg.get("game_state"))
        out["twin_class"], out["twin_mid"] = tqc, tmid
        if tqc == "TIGHT":
            out["p_prot"] = tmid                       # shadow: twin mid
        elif ask is not None:
            out["p_prot"] = round(ask - PROT_PREMIUM, 4)  # shadow: flat premium
    return out


def rank(legs):
    """Eligible legs sorted by p_use (the mid), highest first. Never by ask or cal_p."""
    rows = [classify(l) for l in legs]
    keep = [r for r in rows if r["eligible"]]
    keep.sort(key=lambda r: (-r["p_use"], -(r["cal_p"] or 0.0), r["ticker"] or ""))
    return keep


def monitor_z(n, gap, se, min_legs=1000):
    """z for the nightly series monitor; None for small cells (do not print it)."""
    if n < min_legs or not se:
        return None
    return gap / se


def _selftest():
    v = [  # (ask, bid, lead_min, extra, expected class)
        (0.98, 0.96, 46.8, {}, "TIGHT"),
        (0.93, 0.88, 46.8, {}, "WIDE_5_7C"),
        (0.93, 0.86, 46.8, {}, "WIDE_5_7C"),
        (0.93, 0.76, 46.8, {}, "WIDE_BID_BACKED"),
        (0.99, 0.98, 46.8, {}, "OUT_OF_BAND"),
        (0.93, None, 46.8, {}, "NO_BID"),
        (0.93, 0.92, 46.8, {"ask_size": 2}, "THIN"),
        (0.93, 0.92, -2.0, {}, "IN_PLAY_OR_AT_START"),
        (0.93, 0.91, 46.8, {}, "TIGHT"),
        (0.92, 0.14, 300.0, {"model_p": 0.36}, "EMPTY_BOOK"),
        (0.92, 0.29, 300.0, {}, "EMPTY_BOOK"),
        (0.92, 0.30, 300.0, {}, "WIDE_BID_BACKED"),
        (0.94, 0.90, 5.0, {}, "TIGHT"),
        (0.94, 0.90, 4.9, {}, "IN_PLAY_OR_AT_START"),
        (0.80, 0.76, 60.0, {}, "TIGHT"),
        (0.79, 0.78, 60.0, {}, "OUT_OF_BAND"),
        (0.93, 0.0, 60.0, {}, "NO_BID"),
        (0.93, 0.89, None, {"game_state": "live"}, "IN_PLAY_OR_AT_START"),
    ]
    for ask, bid, lead, extra, want in v:
        leg = {"ticker": "KXNBAREB-26DEC26PHXDAL-PHXDBOOKER15-8", "side": "no",
               "ask": ask, "bid": bid, "lead_min": lead}
        leg.update(extra)
        got = classify(leg)
        assert got["quote_class"] == want, (ask, bid, lead, got["quote_class"], want)
    row = classify({"ticker": "X-1", "side": "no", "ask": 0.92, "bid": 0.14,
                    "lead_min": 300.0, "model_p": 0.36})
    assert row["p_use"] == 0.36 and row["eligible"] is False
    prot = classify({"ticker": "KXNBAREBPROT-26DEC22DALGSW-GSWCBASSEY28-8", "side": "yes",
                     "ask": 0.94, "bid": 0.88, "lead_min": 120.0,
                     "twin_ask": 0.92, "twin_bid": 0.90})
    assert prot["twin_ticker"] == "KXNBAREB-26DEC22DALGSW-GSWCBASSEY28-8"
    assert prot["twin_class"] == "TIGHT" and abs(prot["p_prot"] - 0.91) < 1e-9
    assert prot["quote_class"] == "WIDE_5_7C"
    ranked = rank([
        {"ticker": "A", "side": "no", "ask": 0.98, "bid": 0.94, "lead_min": 60.0},
        {"ticker": "B", "side": "no", "ask": 0.97, "bid": 0.96, "lead_min": 60.0},
        {"ticker": "C", "side": "no", "ask": 0.98, "bid": 0.20, "lead_min": 60.0},
    ])
    assert [r["ticker"] for r in ranked] == ["B", "A"]
    assert monitor_z(5, 0.18, 0.0066) is None and monitor_z(1584, 0.0178, 0.0091) is not None
    print("selftest ok")


def main(argv):
    if len(argv) >= 2 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) == 3 and argv[1] in ("classify", "rank"):
        with open(argv[2]) as fh:
            legs = [json.loads(line) for line in fh if line.strip()]
        out = [classify(l) for l in legs] if argv[1] == "classify" else rank(legs)
        for r in out:
            print(json.dumps(r))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
