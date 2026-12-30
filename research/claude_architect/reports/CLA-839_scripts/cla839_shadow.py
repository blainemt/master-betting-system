#!/usr/bin/env python3
"""CLA-839 shadow prototype: placement-compliance lint (S839-A), the narrowed mid gate
(S839-B), leg-exposure concentration (S839-C) and post-mortem coverage (S839-D).

Research only. NOT EXECUTED in the CLA-839 run (python3 is refused in the parallel
runner); every number in the report comes from the jq programs in README.md.
It reads JSON legs and writes JSONL. It opens no database, sends no orders or RFQs,
and imports nothing from production code.

Leg dict fields (same names as b839.jsonl):
  sport (nba/nfl/nhl/cbb/ncaaf/mlb), ticker, side (yes/no), mk (series), ask, m (mid or None),
  combo (ticket id), date (slate YYYY-MM-DD), lead_h (hours from placement to start; <0 = live)
"""
import json
import sys
from collections import Counter, defaultdict

PROT_MIN_ASK = 0.96          # standing research rule: *PROT YES needs a 96c+ quote
MID_GATE_BAND = (0.90, 0.96)  # S839-B applies only to asks in [0.90, 0.96)
EXPOSURE_WARN = 4             # S839-C: same leg in more than 4 tickets on a slate -> WARN
GAMELINE_RE = ("TOTAL", "SPREAD", "GAME", "ML")


def leg_class(leg):
    mk = leg.get("mk") or ""
    side = leg.get("side", "yes")
    if "PROT" in mk:
        return "PROT_YES" if side == "yes" else "PROT_NO"
    if any(t in mk for t in GAMELINE_RE):
        return "GAMELINE_" + side.upper()
    return "PLAYER_NO" if side == "no" else "PLAYER_YES_UNPROT"


def s839_leg_verdict(leg, floor):
    """Return (verdict, reasons). verdict in PASS / WARN / BLOCK."""
    reasons = []
    cls = leg_class(leg)
    ask = leg.get("ask")
    mid = leg.get("m")
    sport = leg.get("sport")
    if sport not in ("nba", "nfl", "nhl", "cbb", "ncaaf", "mlb"):
        reasons.append("NOT_CORE_SPORT")
    if sport == "cbb":
        reasons.append("NCAAB_EXCLUDED")
    if cls == "PLAYER_YES_UNPROT":
        reasons.append("YES_PROP_NOT_PROT")
    if ask is None:
        reasons.append("NO_ASK")
    else:
        if cls == "PROT_YES" and ask < PROT_MIN_ASK:
            reasons.append("PROT_YES_UNDER_96")
        if ask < floor:
            reasons.append("ASK_UNDER_FLOOR")
    block = bool(reasons)
    # S839-B: narrowed mid gate (shadow WARN only; never a BLOCK until promoted)
    if (not block and sport == "nba" and cls == "PLAYER_NO" and ask is not None
            and MID_GATE_BAND[0] <= ask < MID_GATE_BAND[1]):
        if mid is None:
            reasons.append("NO_MID")
        elif mid < floor:
            reasons.append("ASK_PASSES_MID_FAILS")
    if leg.get("lead_h") is not None and leg["lead_h"] < 0:
        reasons.append("LIVE_LEG")  # audit tag only; live legs hit ~4 pp under ask at 90c+
    if block:
        return "BLOCK", reasons
    return ("WARN" if reasons else "PASS"), reasons


def s839_ticket_audit(legs, floor, slate_exposure):
    """Ticket-level lint. slate_exposure: Counter of (ticker, side) -> tickets on this slate."""
    rows = [(leg, *s839_leg_verdict(leg, floor)) for leg in legs]
    n = len(rows)
    n_block = sum(1 for _, v, _ in rows if v == "BLOCK")
    p_pass = 1.0
    for leg, v, _ in rows:
        if v != "BLOCK" and leg.get("ask") is not None:
            p_pass *= leg["ask"]
    exposure = [slate_exposure[(l["ticker"], l["side"])] for l in legs]
    reasons = Counter(r for _, _, rs in rows for r in rs)
    return {
        "combo": legs[0].get("combo") if legs else None,
        "n_legs": n,
        "n_block": n_block,
        "block_share": round(n_block / n, 4) if n else None,
        "ticket_verdict": "BLOCK" if n_block else ("WARN" if any(v == "WARN" for _, v, _ in rows) else "PASS"),
        "reason_counts": dict(reasons),
        "p_clean_ask": round(p_pass, 6),
        "posted_mult": round(1.0 / p_pass, 3) if p_pass > 0 else None,
        "max_leg_exposure": max(exposure) if exposure else 0,
        "exposure_warn": any(e > EXPOSURE_WARN for e in exposure),
    }


def postmortem_coverage(legs):
    """S839-D: share of graded legs per slate carrying the post-mortem context fields."""
    by = defaultdict(list)
    for l in legs:
        by[l.get("date")].append(l)
    out = {}
    for d, L in sorted(by.items()):
        n = len(L)
        out[d] = {k: round(sum(1 for l in L if l.get(k) is not None) / n, 3)
                  for k in ("m", "l10s", "mins", "lead_h", "gm")}
        out[d]["n"] = n
        out[d]["flag"] = any(out[d][k] < 0.5 for k in ("mins", "lead_h", "gm"))
    return out


def _selftest():
    floor = 0.90
    L = [
        dict(sport="nba", ticker="KXNBAPTSPROT-26DEC26A-X-20", side="yes", mk="KXNBAPTSPROT", ask=0.97, m=0.88, combo="c1", date="2026-12-26"),
        dict(sport="nba", ticker="KXNBAPTSPROT-26DEC26A-Y-20", side="yes", mk="KXNBAPTSPROT", ask=0.92, m=0.93, combo="c1", date="2026-12-26"),
        dict(sport="nba", ticker="KXNBAREB-26DEC26A-Z-10", side="no", mk="KXNBAREB", ask=0.92, m=0.87, combo="c1", date="2026-12-26"),
        dict(sport="nhl", ticker="KXNHLPTS-26DEC26B-W-2", side="no", mk="KXNHLPTS", ask=0.92, m=0.87, combo="c1", date="2026-12-26"),
        dict(sport="nba", ticker="KXNBAAST-26DEC26A-V-4", side="yes", mk="KXNBAAST", ask=0.93, m=0.93, combo="c1", date="2026-12-26"),
        dict(sport="cbb", ticker="KXNCAAMBTOTAL-26DEC26C-150", side="no", mk="KXNCAAMBTOTAL", ask=0.95, m=0.95, combo="c1", date="2026-12-26"),
    ]
    v = [s839_leg_verdict(l, floor) for l in L]
    assert v[0] == ("PASS", []), v[0]                       # PROT >= 96c passes even with a low mid
    assert v[1][0] == "BLOCK" and "PROT_YES_UNDER_96" in v[1][1], v[1]
    assert v[2] == ("WARN", ["ASK_PASSES_MID_FAILS"]), v[2]  # NBA player NO in the 90-96 band
    assert v[3] == ("PASS", []), v[3]                       # NHL player NO exempt from the mid gate
    assert v[4][0] == "BLOCK" and "YES_PROP_NOT_PROT" in v[4][1], v[4]
    assert v[5][0] == "BLOCK" and "NCAAB_EXCLUDED" in v[5][1], v[5]
    exp = Counter({(l["ticker"], l["side"]): 1 for l in L})
    exp[(L[0]["ticker"], "yes")] = 6
    t = s839_ticket_audit(L, floor, exp)
    assert t["n_block"] == 3 and t["ticket_verdict"] == "BLOCK" and t["exposure_warn"], t
    assert abs(t["p_clean_ask"] - 0.97 * 0.92 * 0.92) < 1e-9, t
    cov = postmortem_coverage(L)
    assert cov["2026-12-26"]["flag"] is True
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
        sys.exit(0)
    # usage: cla839_shadow.py LEGS.jsonl FLOOR > shadow_s839.jsonl
    path, floor = sys.argv[1], float(sys.argv[2])
    legs = [json.loads(x) for x in open(path) if x.strip()]
    by_slate = defaultdict(Counter)
    for l in legs:
        by_slate[l.get("date")][(l["ticker"], l["side"])] += 1
    by_combo = defaultdict(list)
    for l in legs:
        by_combo[l["combo"]].append(l)
    for c, L in by_combo.items():
        row = s839_ticket_audit(L, floor, by_slate[L[0].get("date")])
        row["slate"] = L[0].get("date")
        print(json.dumps(row))
