"""CLA-794 shadow layer: shortlist gate v2 (research only, UNEXECUTED in the runner).

Reads a prewarm pool JSON (list of legs or {"legs": [...]}) and writes one shadow row per
leg. It never places orders, never sends RFQs, and never opens any SQLite database.

Usage (offline):  python3 cla794_shortlist_gate_shadow.py POOL.json OUT.jsonl
"""
import json
import math
import sys

SCHEMA = "cla794.shortlist_gate_shadow.v1"

# NHL "underdog team over 5.5 goals" base-rate ceiling for the NO side (CLA-794 N1):
# form-based dogs scored 6+ in 6.78% (SE 0.47) of 2,832 team-games 2023-26.
NHL_DOG6_FLOOR = 0.055  # conservative lower bound of P(dog 6+) ~ mean - 2.5 SE
NHL_TT_NO_CAP = 1.0 - NHL_DOG6_FLOOR  # 0.945


def leg_class(leg):
    t = (leg.get("series") or leg.get("ticker", "").split("-")[0]).upper()
    side = (leg.get("side") or "yes").lower()
    prot = "PROT" in t or bool(leg.get("protected"))
    if "TEAMTOTAL" in t:
        return "TT_" + side
    if "SPREAD" in t:
        return "SPR_" + side
    if t.endswith("TOTAL"):
        return "GT_" + side
    if "GAME" in t:
        return "ML"
    if side == "yes":
        return "PROT_YES" if prot else "PROP_YES"
    return "PROP_NO_CEIL"


def side_quote(leg):
    ya, yb = leg.get("yes_ask"), leg.get("yes_bid")
    if ya is None or yb is None or yb <= 0:
        return None, None, None
    side = (leg.get("side") or "yes").lower()
    mid = (ya + yb) / 2 if side == "yes" else 1 - (ya + yb) / 2
    ask = ya if side == "yes" else 1 - yb
    width_c = round((ya - yb) * 100)
    return mid, ask, width_c


def classify(leg):
    cls = leg_class(leg)
    sport = (leg.get("sport") or "").lower()
    mid, ask, w = side_quote(leg)
    flags = []
    if mid is None:
        return {"cls": cls, "tier": "X", "flags": ["NO_QUOTE"], "est": None}
    if sport in ("ncaab", "cbb"):
        flags.append("NCAAB_LIVE_EXCLUDED")
    if cls == "PROP_NO_CEIL":
        flags.append("NO_CEILING_STANDING_ORDER")
    if cls == "PROP_YES":
        flags.append("UNPROT_YES_STANDING_ORDER")
    if cls == "PROT_YES" and w > 4:
        flags.append("WIDE_PROT")
    if cls != "PROT_YES" and w > 5:
        flags.append("WIDE")
    if cls == "PROT_YES" and ask < 0.96:
        flags.append("PROT_LT96")
    # v2 change 1: est = mid for every class (MODEL_BELOW_MID dropped as a block, kept as info).
    est = mid
    p = leg.get("best_p")
    info = []
    if p is not None and p < mid - 0.03:
        if cls in ("PROT_YES", "PROP_YES", "PROP_NO_CEIL"):
            # tracker test T2/T3: model gap carries no information on props -> info only
            info.append("MODEL_BELOW_MID_INFO")
        else:
            # team/game lines: the gap is usually a sharp-book number; untested here -> keep the block
            flags.append("SHARP_BELOW_MID_LINE")
    if p is not None and p > mid + 0.015:
        info.append("SHARP_ABOVE_MID_INFO")
    # v2 change 2: NHL underdog team-total over 5.5 NO capped by the base-rate ceiling.
    if sport == "nhl" and cls == "TT_no" and leg.get("floor_strike") in (5.5, 5):
        if est > NHL_TT_NO_CAP:
            info.append("NHL_DOG6_CAP")
            est = NHL_TT_NO_CAP
    if ask >= 0.98:
        tier = "F"
    elif flags:
        tier = "X"
    elif est >= 0.90:
        tier = "A"
    elif est >= 0.85:
        tier = "B"
    else:
        tier = "X"
        flags.append("LT85")
    return {"cls": cls, "tier": tier, "flags": flags, "info": info, "est": round(est, 4),
            "mid": round(mid, 4), "ask": round(ask, 4), "width_c": w,
            "class_group": ("TOTAL_NO" if cls in ("TT_no", "GT_no") else
                            "SPREAD_NO" if cls == "SPR_no" else cls),
            "log_mult": round(math.log(1 / ask), 5) if ask > 0 else None}


def main(pool_path, out_path):
    with open(pool_path) as f:
        pool = json.load(f)
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    with open(out_path, "w") as out:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            row = {"schema": SCHEMA, "ticker": leg.get("ticker"), "side": leg.get("side", "yes"),
                   "game_key": leg.get("game_key"), "sport": leg.get("sport")}
            row.update(classify(leg))
            out.write(json.dumps(row) + "\n")


def _tests():
    a = {"ticker": "KXNBAREBPROT-X", "series": "KXNBAREBPROT", "side": "yes", "yes_ask": 0.96, "yes_bid": 0.93, "sport": "NBA"}
    assert classify(a)["tier"] == "A"
    b = dict(a, yes_ask=0.95)
    assert "PROT_LT96" in classify(b)["flags"]
    c = {"series": "KXNHLTEAMTOTAL", "side": "no", "yes_ask": 0.05, "yes_bid": 0.03, "sport": "NHL", "floor_strike": 5.5}
    r = classify(c)
    assert r["est"] == NHL_TT_NO_CAP and "NHL_DOG6_CAP" in r["info"]
    d = dict(a, best_p=0.80)
    assert classify(d)["tier"] == "A" and "MODEL_BELOW_MID_INFO" in classify(d)["info"]


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--test":
        _tests()
        print("ok")
    else:
        main(sys.argv[1], sys.argv[2])
