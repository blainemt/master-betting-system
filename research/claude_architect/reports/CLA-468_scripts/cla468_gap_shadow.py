#!/usr/bin/env python3
"""CLA-468 shadow-flag prototype (research only; UNEXECUTED in the parallel runner).

Reads a candidate pool (list of legs, or {"legs": [...]}) and a CLA-189-style
feature JSONL keyed by Kalshi ticker, and writes one shadow JSON line per leg
with the CLA-468 gap flags and the audit fields (fair / worst-acceptable price).

No network, no database, no orders, no RFQs.  Output never feeds the placer.

Usage:
  python3 -I cla468_gap_shadow.py --pool pool.json --features feats.jsonl \
      --slate 2026-12-28 --out shadow_cla468.jsonl
Feature rows need: ticker, side, pp, pf, sd, qp, qanc, l10, opp_p_n1 (any may be null).
"""
import argparse
import json
from collections import Counter
from datetime import datetime, timezone

RULE_VERSION = "468-shadow-1"
HL_UP = 0.151        # top decile of placed NBA legs, Dec 3-25
ANCH_AG = -0.055     # bottom decile of an = qanc - qp on points legs
PROT_MIN = 0.96      # standing Protected YES floor (CLA-276/296)
WIDE_C = 4.0         # CLA-125 quote-width trap (filter quotes under 5c)


def load_pool(path):
    with open(path) as fh:
        data = json.load(fh)
    legs = data.get("legs", data) if isinstance(data, dict) else data
    out = []
    for leg in legs:
        if isinstance(leg, str):
            leg = {"ticker": leg, "side": "yes"}
        leg.setdefault("side", "yes")
        out.append(leg)
    return out


def load_features(path):
    feats = {}
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                r = json.loads(line)
                feats[(r["ticker"], r.get("side", "yes"))] = r
    return feats


def num(x):
    return None if x is None else float(x)


def flags_for(leg, f):
    side = leg.get("side", "yes")
    s = 1.0 if side == "yes" else -1.0
    tk = leg["ticker"]
    protected = "PROT" in tk.split("-")[0]
    ask = num(leg.get("ask") or leg.get("yes_ask" if side == "yes" else "no_ask"))
    bid = num(leg.get("bid") or leg.get("yes_bid" if side == "yes" else "no_bid"))
    fair = (ask + bid) / 2 if ask is not None and bid is not None else None
    pp, pf, sd = num(f.get("pp")), num(f.get("pf")), num(f.get("sd"))
    hd = s * (pp - pf) / sd if None not in (pp, pf, sd) and sd > 0 else None
    qp, qanc = num(f.get("qp")), num(f.get("qanc"))
    an = qanc - qp if None not in (qp, qanc) and "PTS" in tk.split("-")[0] else None
    fl = []
    if hd is not None and hd >= HL_UP:
        fl.append("HL_UP")
        if side == "yes" and (not protected or (ask is not None and ask < PROT_MIN)):
            fl.append("HL_UP_GUARD")          # retired region: sub-96c PROT / std YES
    if an is not None and an <= ANCH_AG:
        fl.append("ANCH_AG")
    if protected and side == "yes" and ask is None:
        fl.append("PROT_NO_ASK")              # trap 7: must BLOCK in the pre-bet audit
    width = None if ask is None or bid is None else round(100 * (ask - bid), 1)
    if width is not None and width > WIDE_C and not protected:
        fl.append("WIDE_STD")
    return {
        "ticker": tk, "side": side, "protected": protected,
        "ask": ask, "bid": bid, "fair_p": fair, "worst_ok_p": fair,
        "over_fair_c": None if fair is None else round(100 * (ask - fair), 1),
        "width_c": width,
        "hd": None if hd is None else round(hd, 4),
        "an": None if an is None else round(an, 4),
        "l10": f.get("l10"), "opp_p_n1": f.get("opp_p_n1"),
        "flags": fl,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True)
    ap.add_argument("--features", required=True)
    ap.add_argument("--slate", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    legs = load_pool(a.pool)
    feats = load_features(a.features)
    ts = datetime.now(timezone.utc).isoformat()
    counts = Counter()
    with open(a.out, "w") as out:
        for leg in legs:
            f = feats.get((leg["ticker"], leg.get("side", "yes")), {})
            row = {"brief": "CLA-468", "v": 1, "slate": a.slate, "ts": ts,
                   "rule_version": RULE_VERSION, "would_drop": False,
                   "outcome": None}
            row.update(flags_for(leg, f))
            counts.update(row["flags"])
            out.write(json.dumps(row) + "\n")
    print(json.dumps({"legs": len(legs), "flag_counts": counts}, default=dict))


if __name__ == "__main__":
    main()
