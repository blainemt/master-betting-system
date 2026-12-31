"""CLA-838 shadow layer: shortlist gate v3 + ticket lint (research only).

Builds on CLA-794's cla794_shortlist_gate_shadow.py (v2) and fixes the defects found in CLA-838:
  D1  98c+ legs became tier F before any block flag was checked, so an NCAAB, unprotected-YES,
      NO-ceiling or wide-quote leg at 98c+ passed as filler.  v3: blocks first, then F.
  D2  in-play legs could take tiers A/B (placed in-play pass legs: 26/29 tier A, -4.1 pp vs ask).
      v3: phase != pregame -> INPLAY block.
  D3  spread NO legs sat in tier B/A at 85-91c and were 11 of 18 pass-tier misses
      (52 pregame pass legs, 0.865 hit vs 0.882 ask).  v3: SPR_no is tier S (shadow, not pass)
      unless est >= 0.92; v2 tier is kept beside it.
  D4  NO_QUOTE rows lacked mid/ask/info/class_group keys (schema drift).  v3 always emits them.
  D5  The NHL cap matched floor_strike in (5.5, 5); pools carry 5.5 as a float, fine, but the cap is
      applied to every NHL team-total NO at 5.5 regardless of side strength; that is conservative
      (unconditional 6+ rate 9.2-9.8% > dog rate 6.8%) and is now documented, not changed.
Ticket lint (new): legs, sum of (1-est), P(all) at est, wave exposure per leg, k_max for a target.
It places nothing, sends no RFQ, opens no database and reads no result.

Usage:  python3 cla838_gate_shadow_v3.py POOL.json OUT.jsonl        (leg shadow rows)
        python3 cla838_gate_shadow_v3.py --test
"""
import json
import math
import sys

SCHEMA = "cla838.gate_shadow.v3"
NHL_TT_NO_CAP = 0.945          # CLA-794 R5
SPR_NO_MIN_EST = 0.92          # CLA-838 D3
PASS_TIERS = ("A", "B", "F")
MAX_TICKETS_PER_LEG_PER_WAVE = 2   # CLA-838 wave-duplicate rule (shadow)
MAX_LEGS_SHADOW = 10               # CLA-838: tickets > 10 legs went 0/239 vs 3.8 expected


def leg_class(leg):
    t = (leg.get("series") or (leg.get("ticker") or "").split("-")[0]).upper()
    side = (leg.get("side") or "yes").lower()
    prot = "PROT" in t or bool(leg.get("protected"))
    if "TEAMTOTAL" in t:
        return "TT_" + side
    if "SPREAD" in t:
        return "SPR_" + side
    if t.endswith("TOTAL"):
        return "GT_" + side
    if "GAME" in t:
        return "ML_" + side
    if side == "yes":
        return "PROT_YES" if prot else "PROP_YES"
    return "PROP_NO_CEIL"


def side_quote(leg):
    ya, yb = leg.get("yes_ask"), leg.get("yes_bid")
    if ya is None or yb is None or yb <= 0 or ya <= 0:
        return None, None, None
    side = (leg.get("side") or "yes").lower()
    mid = (ya + yb) / 2 if side == "yes" else 1 - (ya + yb) / 2
    ask = ya if side == "yes" else 1 - yb
    return mid, ask, int(round((ya - yb) * 100))


def class_group(cls):
    if cls in ("TT_no", "GT_no"):
        return "TOTAL_NO"
    if cls == "SPR_no":
        return "SPREAD_NO"
    return cls


def classify(leg):
    cls = leg_class(leg)
    sport = (leg.get("sport") or "").lower()
    phase = (leg.get("phase") or "pregame").lower()
    mid, ask, w = side_quote(leg)
    base = {"cls": cls, "class_group": class_group(cls), "mid": None, "ask": None, "width_c": None,
            "est": None, "tier": "X", "v2_tier": "X", "flags": [], "info": [], "log_mult": None}
    if mid is None:
        base["flags"] = ["NO_QUOTE"]
        return base
    flags, info = [], []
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
    est = mid
    p = leg.get("best_p")
    if p is not None and p < mid - 0.03:
        if cls in ("PROT_YES", "PROP_YES", "PROP_NO_CEIL"):
            info.append("MODEL_BELOW_MID_INFO")
        else:
            flags.append("SHARP_BELOW_MID_LINE")
    if p is not None and p > mid + 0.015:
        info.append("SHARP_ABOVE_MID_INFO")
    if sport == "nhl" and cls == "TT_no" and leg.get("floor_strike") in (5.5, 5):
        if est > NHL_TT_NO_CAP:
            info.append("NHL_DOG6_CAP")
            est = NHL_TT_NO_CAP
    # v2 tier (CLA-794 logic, including its F-before-blocks order) for side-by-side grading
    if ask >= 0.98:
        v2 = "F"
    elif flags:
        v2 = "X"
    elif est >= 0.90:
        v2 = "A"
    elif est >= 0.85:
        v2 = "B"
    else:
        v2 = "X"
    # v3: in-play block (D2), blocks before F (D1), spread NO shadow tier (D3)
    if phase != "pregame":
        flags.append("INPLAY")
    if flags:
        tier = "X"
    elif ask >= 0.98:
        tier = "F"
    elif cls == "SPR_no" and 0.85 <= est < SPR_NO_MIN_EST:
        tier = "S"
        info.append("SPREAD_NO_DEMOTE")
    elif est >= 0.90:
        tier = "A"
    elif est >= 0.85:
        tier = "B"
    else:
        tier = "X"
        flags.append("LT85")
    base.update({"mid": round(mid, 4), "ask": round(ask, 4), "width_c": w, "est": round(est, 4),
                 "tier": tier, "v2_tier": v2, "flags": flags, "info": info,
                 "log_mult": round(math.log(1 / ask), 5)})
    return base


def ticket_lint(rows, exposure, target_mult=None):
    """rows: classified legs on one proposed ticket. exposure: dict leg_key -> tickets already using it
    in this wave (updated in place only by the caller after the ticket is accepted)."""
    keys = [r["key"] for r in rows]
    est = [r["est"] for r in rows if r["est"] is not None]
    out = {"legs": len(rows), "non_pass_legs": sum(r["tier"] not in PASS_TIERS for r in rows),
           "exp_misses_est": round(sum(1 - e for e in est), 3),
           "p_all_est": round(math.prod(est), 4) if est else None,
           "mult_at_ask": round(1 / math.prod(r["ask"] for r in rows), 3) if all(r["ask"] for r in rows) else None,
           "over_exposed_legs": [k for k in keys if exposure.get(k, 0) >= MAX_TICKETS_PER_LEG_PER_WAVE],
           "flags": []}
    if out["non_pass_legs"]:
        out["flags"].append("HAS_NON_PASS_LEG")
    if len(rows) > MAX_LEGS_SHADOW:
        out["flags"].append("LONG_TICKET_GT10")
    if out["over_exposed_legs"]:
        out["flags"].append("WAVE_DUP_EXPOSURE")
    games = {}
    for r in rows:
        games[r.get("game_key")] = games.get(r.get("game_key"), 0) + 1
    if any(v > 2 for v in games.values()):
        out["flags"].append("GAME_CAP_GT2")
    if target_mult and out["mult_at_ask"] and out["mult_at_ask"] < target_mult:
        out["flags"].append("BELOW_TARGET_MULT")
    return out


def main(pool_path, out_path):
    with open(pool_path) as f:
        pool = json.load(f)
    legs = pool.get("legs", pool) if isinstance(pool, dict) else pool
    gen = pool.get("generated_pt") if isinstance(pool, dict) else None
    with open(out_path, "w") as out:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            row = {"schema": SCHEMA, "ticker": leg.get("ticker"), "side": leg.get("side", "yes"),
                   "game_key": leg.get("game_key"), "sport": leg.get("sport"), "phase": leg.get("phase"),
                   "start_utc": leg.get("start_utc"), "pool_generated_pt": gen, "outcome": None}
            row.update(classify(leg))
            out.write(json.dumps(row) + "\n")


def _tests():
    a = {"ticker": "KXNBAREBPROT-X", "series": "KXNBAREBPROT", "side": "yes", "yes_ask": 0.96, "yes_bid": 0.93,
         "sport": "NBA", "phase": "pregame"}
    assert classify(a)["tier"] == "A"
    assert "PROT_LT96" in classify(dict(a, yes_ask=0.95))["flags"]
    c = {"series": "KXNHLTEAMTOTAL", "side": "no", "yes_ask": 0.05, "yes_bid": 0.03, "sport": "NHL",
         "floor_strike": 5.5, "phase": "pregame"}
    r = classify(c)
    assert r["est"] == NHL_TT_NO_CAP and "NHL_DOG6_CAP" in r["info"] and r["tier"] == "A"
    assert classify(dict(a, best_p=0.80))["tier"] == "A"
    # D1: 98c+ NCAAB spread NO is blocked in v3 but F in v2
    n = {"series": "KXNCAAMBSPREAD", "side": "no", "yes_ask": 0.02, "yes_bid": 0.01, "sport": "NCAAB",
         "phase": "pregame"}
    rn = classify(n)
    assert rn["v2_tier"] == "F" and rn["tier"] == "X" and "NCAAB_LIVE_EXCLUDED" in rn["flags"]
    u = {"series": "KXNBAPTS", "side": "yes", "yes_ask": 0.99, "yes_bid": 0.97, "sport": "NBA", "phase": "pregame"}
    assert classify(u)["v2_tier"] == "F" and classify(u)["tier"] == "X"
    # D2: in-play
    assert classify(dict(a, phase="live"))["tier"] == "X" and classify(dict(a, phase="live"))["v2_tier"] == "A"
    # D3: spread NO demotion
    s = {"series": "KXNBASPREAD", "side": "no", "yes_ask": 0.13, "yes_bid": 0.11, "sport": "NBA", "phase": "pregame"}
    rs = classify(s)
    assert rs["v2_tier"] == "B" and rs["tier"] == "S" and "SPREAD_NO_DEMOTE" in rs["info"]
    s2 = dict(s, yes_ask=0.07, yes_bid=0.05)
    assert classify(s2)["tier"] == "A"
    # D4: schema completeness on missing quote
    nq = classify({"series": "KXNBAPTSPROT", "side": "yes", "yes_ask": None, "yes_bid": None})
    for k in ("mid", "ask", "info", "class_group", "v2_tier", "log_mult"):
        assert k in nq
    # lint
    rows = [dict(classify(a), key="k%d" % i, game_key="G%d" % (i % 3)) for i in range(12)]
    lint = ticket_lint(rows, {"k0": 2})
    assert "LONG_TICKET_GT10" in lint["flags"] and "WAVE_DUP_EXPOSURE" in lint["flags"]
    assert "GAME_CAP_GT2" in lint["flags"] and lint["legs"] == 12
    lint2 = ticket_lint(rows[:3], {})
    assert lint2["flags"] == [] and abs(lint2["p_all_est"] - 0.945 ** 3) < 1e-3


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--test":
        _tests()
        print("ok")
    else:
        main(sys.argv[1], sys.argv[2])
