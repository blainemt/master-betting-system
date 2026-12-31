#!/usr/bin/env python3
"""CLA-961 shadow tagger: cla961.top_trader_audit.v1

STATUS: UNEXECUTED. Python needs approval in the Claude Architect parallel runner, so this
file has never been run. The numbers in the CLA-961 report came from the jq programs in
README.md; this module mirrors them and must be checked against the golden values there
before any use.

Research and shadow only. Standard library only. Reads JSONL given on the command line and
writes JSONL to stdout. It opens no database, makes no network call, places no order and
sends no RFQ. No tag changes a probability, a rank or a stake.
"""
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla961.top_trader_audit.v1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
FEE_RATE = 0.07          # assumed taker fee rate: fee = 0.07 * p * (1 - p); not checked here
TIGHT_WIDTH = 0.05
SHRINK = 200.0           # pseudo-legs in the walk-forward shift
BANDS = [(0.1, "00-10"), (0.2, "10-20"), (0.3, "20-30"), (0.5, "30-50"), (0.6, "50-60"),
         (0.7, "60-70"), (0.85, "70-85"), (0.9, "85-90"), (0.95, "90-95")]


def band(p):
    for hi, name in BANDS:
        if p < hi:
            return name
    return "95+"


def fee(p):
    return FEE_RATE * p * (1.0 - p)


def sport_of(series):
    for prefix, sp in (("KXNBA", "NBA"), ("KXNFL", "NFL"), ("KXNHL", "NHL"), ("KXNCAAF", "NCAAF"),
                       ("KXNCAAMB", "NCAAB"), ("KXNCAAWB", "NCAAB"), ("KXMLB", "MLB")):
        if series.startswith(prefix):
            return sp
    return "OTHER"


def features(side, bid, ask):
    """bid/ask are YES quotes in dollars. Returns None when either is missing."""
    if bid is None or ask is None:
        return None
    mid = (ask + bid) / 2.0
    own_price = ask if side == "yes" else 1.0 - bid
    own_mid = mid if side == "yes" else 1.0 - mid
    width = ask - bid
    tight = bid > 0.001 and ask < 0.999 and width <= TIGHT_WIDTH + 1e-9
    f = fee(own_price)
    return {"own_price": own_price, "own_mid": own_mid, "width": width, "tight": tight,
            "fee": f, "breakeven": own_price + f}


def audit_leg(leg, ts_utc=None, build_id=None):
    """leg: {ticker, side, bid, ask}. Fails closed: a missing quote is NOT_EVALUATED, never PASS."""
    ticker = leg.get("ticker", "")
    side = (leg.get("side") or "yes").lower()
    series = ticker.split("-")[0]
    sport = sport_of(series)
    is_prot = series.endswith("PROT")        # suffix test: a substring test matches the name Protas
    row = {"schema": SCHEMA, "ts_utc": ts_utc, "build_id": build_id, "ticker": ticker, "side": side,
           "sport": sport, "series": series, "is_prot": is_prot, "bid": leg.get("bid"),
           "ask": leg.get("ask"), "result": None}
    if sport not in CORE_SPORTS:
        row.update({"status": "NOT_EVALUATED", "tags": ["TT_OUT_OF_SCOPE_SPORT"], "p_leg": None})
        return row
    f = features(side, leg.get("bid"), leg.get("ask"))
    if f is None:
        row.update({"status": "NOT_EVALUATED", "tags": ["TT_UNPRICED"], "p_leg": None})
        return row
    tags = []
    if 0.50 <= f["own_price"] < 0.70:
        tags.append("TT_BAND_50_70")
    if f["own_price"] < 0.30:
        tags.append("TT_LONGSHOT_LT30")
    if side == "yes" and f["own_price"] < 0.96:
        tags.append("TT_YES_LT96")
    is_prop_ladder = bool(leg.get("is_player_prop"))
    if side == "no" and f["own_mid"] >= 0.90 and is_prop_ladder:
        tags.append("TT_NO_TAIL")
    row.update(f)
    row.update({"status": "LOGGED", "tags": tags,
                "p_leg": f["own_mid"] if f["tight"] else None,
                "s961_1": sport == "MLB" and "TT_NO_TAIL" in tags})
    return row


def audit_requote(rounds):
    """rounds: list of {round, best_fill_mult, fair_mult, swaps}. Flags a re-quote loop that
    raised fill/fair while cutting the multiple offered by more than 5 percent."""
    flags = []
    live = [r for r in rounds if r.get("best_fill_mult") and r.get("fair_mult")]
    if len(live) < 2:
        return flags
    r1 = live[0]
    base = r1["best_fill_mult"] / r1["fair_mult"]
    for r in live[1:]:
        ratio = r["best_fill_mult"] / r["fair_mult"]
        if r["best_fill_mult"] < 0.95 * r1["best_fill_mult"] and ratio > base:
            flags.append({"flag": "TT_REQUOTE_MULT_DROP", "round": r.get("round"),
                          "mult_change": r["best_fill_mult"] / r1["best_fill_mult"] - 1.0,
                          "fill_over_fair_change": ratio - base,
                          "n_swaps": len(r.get("swaps") or [])})
    return flags


def walk_forward_band_shift(rows):
    """rows: dicts with d (date), m (YES mid), y (0/1). Yields each row with dk, the mean of
    y - m in its band over strictly earlier dates, shrunk by SHRINK pseudo-legs. Mirrors P5."""
    by_date = defaultdict(list)
    for r in rows:
        by_date[r["d"]].append(r)
    state = defaultdict(lambda: [0.0, 0.0])       # band -> [sum(y - m), n]
    for i, d in enumerate(sorted(by_date)):
        day = by_date[d]
        for r in day:
            s, n = state[band(r["m"])]
            out = dict(r)
            out.update({"i": i, "k": band(r["m"]), "dk": s / (n + SHRINK)})
            yield out
        for r in day:                              # update only after the date is emitted
            st = state[band(r["m"])]
            st[0] += r["y"] - r["m"]
            st[1] += 1.0


def paired_brier_vs_mid(rows, shift_key="dk", first_index=10):
    """Date-clustered paired Brier difference against the raw mid. Positive = worse. Mirrors P6."""
    sums = defaultdict(float)
    n = 0
    for r in rows:
        if r["i"] < first_index:
            continue
        p = min(0.995, max(0.005, r["m"] + r[shift_key]))
        sums[r["d"]] += (r["y"] - p) ** 2 - (r["y"] - r["m"]) ** 2
        n += 1
    if n == 0:
        return None
    mu = sum(sums.values()) / n
    se = math.sqrt(sum(v * v for v in sums.values())) / n
    return {"n": n, "delta_brier": mu, "z": (mu / se) if se > 0 else None}


def _selftest():
    """Not run in the authoring session. Expected values are hand-computed."""
    f = features("no", 0.05, 0.07)
    assert abs(f["own_price"] - 0.95) < 1e-9 and abs(f["own_mid"] - 0.94) < 1e-9 and f["tight"]
    assert audit_leg({"ticker": "KXNBAPTSPROT-26DEC20AAABBB-X", "side": "yes"})["status"] == "NOT_EVALUATED"
    row = audit_leg({"ticker": "KXNBAPTSPROT-26DEC20AAABBB-X", "side": "yes", "bid": 0.90, "ask": 0.93})
    assert row["is_prot"] and "TT_YES_LT96" in row["tags"] and abs(row["p_leg"] - 0.915) < 1e-9
    rounds = [{"round": 1, "best_fill_mult": 71.4286, "fair_mult": 103.6955, "swaps": []},
              {"round": 3, "best_fill_mult": 55.5556, "fair_mult": 71.3364, "swaps": [1, 2]}]
    assert audit_requote(rounds)[0]["flag"] == "TT_REQUOTE_MULT_DROP"
    print("selftest ok")


def main(argv):
    if len(argv) > 1 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) < 2:
        print("usage: cla961_top_trader_audit_shadow.py <legs.jsonl> | --selftest", file=sys.stderr)
        return 2
    with open(argv[1], "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                print(json.dumps(audit_leg(json.loads(line)), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
