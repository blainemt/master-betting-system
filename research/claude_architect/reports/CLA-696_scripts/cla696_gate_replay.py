#!/usr/bin/env python3
"""CLA-696 gate replay and ticket audit (prototype, research only).

NOT EXECUTED in the CLA-696 run (python3 needed approval). Run first:
    python3 -I cla696_gate_replay.py --selftest          -> prints PASS
    python3 -I cla696_gate_replay.py --legs a1_legs.jsonl --out replay.jsonl

Pure functions, no network, no database. It ports stage A1 (gate action per placed
ticket-leg) and the A3/A4 ticket audit from README.md, with one intended difference:
a null ask maps to BLOCK_NO_QUOTE (the jq stage treats null < 0.96 as true and
mislabels 1,316 null-ask rows; every CLA-696 table excludes those rows, so the
tables are unaffected).

Shadow schema: cla696.gate_replay.v1 (one line per ticket) — see the report, section 5.
"""
import json
import re
import sys

CORE_SPORTS = {"nba", "nfl", "nhl", "cbb", "cfb", "mlb"}  # cbb = NCAAB, cfb = NCAAF
GAME_RE = re.compile(r"GAME|SPREAD|TOTAL|1H|1Q")
NBA_START_SHIFT_MIN = 10       # ESPN scheduled + 10 = actual NBA start (CLA-649)
INPLAY_MIN = 2                 # verified minutes to start below this = in play
PROT_FLOOR = 0.96              # *PROT YES anchor floor (CLA-276/296; CLA-696 LODO)
CORE_FLOOR = 0.90
BOOSTER_LO, BOOSTER_HI = 0.85, 0.90
MAX_WIDTH = 0.045              # 4c, float-safe


def verified_minutes(leg):
    lead = leg.get("lead")
    if lead is None:
        return None
    return lead + NBA_START_SHIFT_MIN if leg.get("sp") == "nba" else lead


def leg_class(leg):
    game = bool(GAME_RE.search(leg.get("ser") or ""))
    side = leg.get("s")
    if leg.get("prot"):
        return "prot_yes"
    if not game:
        return "prop_no_ceiling" if side == "no" else "prop_yes_unprot"
    return "game_no" if side == "no" else "game_yes"


def leg_action(leg):
    """Gate action for one placed leg, first matching rule wins."""
    sp = leg.get("sp")
    if sp not in CORE_SPORTS:
        return "BLOCK_SPORT"
    if sp == "cbb":
        return "BLOCK_NCAAB"
    vm = verified_minutes(leg)
    if vm is None:
        return "BLOCK_NO_CLOCK"
    if vm < INPLAY_MIN:
        return "BLOCK_INPLAY"
    cls = leg_class(leg)
    if cls == "prop_yes_unprot":
        return "BLOCK_UNPROT_YES"
    ask = leg.get("a")
    if ask is None:
        return "BLOCK_NO_QUOTE"
    if cls == "prot_yes":
        return "ANCHOR_OK" if ask >= PROT_FLOOR else "BLOCK_PROT_UNDER_96"
    w = leg.get("w")
    if w is not None and w > MAX_WIDTH:
        return "HOLD_WIDE"
    mid = leg.get("mid")
    p = mid if mid is not None else ask
    if cls == "game_no" and BOOSTER_LO <= p < BOOSTER_HI:
        return "BOOSTER_OK"
    if p >= CORE_FLOOR:
        return "CORE_OK"
    return "BOOSTER_ONLY"


def is_ok(action):
    return action.endswith("_OK")


def ticket_audit(legs):
    """legs: list of dicts for one ticket (same tk). Returns the shadow row."""
    acts = [leg_action(l) for l in legs]
    graded = [(l, a) for l, a in zip(legs, acts) if l.get("hit") is not None and l.get("a") is not None]
    ok_e = sum(1 - l["a"] for l, a in graded if is_ok(a))
    ok_r = sum(1 - l["hit"] for l, a in graded if is_ok(a))
    bl_e = sum(1 - l["a"] for l, a in graded if not is_ok(a))
    bl_r = sum(1 - l["hit"] for l, a in graded if not is_ok(a))
    counts = {}
    for a in acts:
        counts[a] = counts.get(a, 0) + 1
    n_anchor = counts.get("ANCHOR_OK", 0)
    p_ok = 1.0
    for l, a in zip(legs, acts):
        if is_ok(a):
            p_ok *= l["a"]
    blocked = [a for a in acts if not is_ok(a)]
    return {
        "schema": "cla696.gate_replay.v1",
        "tk": legs[0].get("tk"),
        "d": legs[0].get("d"),
        "n_legs": len(legs),
        "n_ok": len(legs) - len(blocked),
        "n_anchor": n_anchor,
        "actions": counts,
        "ticket_verdict": ("PASS" if not blocked and n_anchor > 0
                           else "NO_PROTECTED_ANCHOR" if not blocked else "BLOCK"),
        "first_block": blocked[0] if blocked else None,
        "ok_exp_miss": round(ok_e, 4),
        "ok_real_miss": ok_r if graded else None,
        "blocked_exp_miss": round(bl_e, 4),
        "blocked_real_miss": bl_r if graded else None,
        "p_ok_product_at_ask": round(p_ok, 6),
    }


def replay(rows):
    by_tk = {}
    for r in rows:
        by_tk.setdefault(r["tk"], []).append(r)
    return [ticket_audit(v) for _, v in sorted(by_tk.items())]


def _selftest():
    base = {"tk": "T1", "d": "2026-12-21", "sp": "nba", "s": "yes", "lead": 120, "hit": 1}
    cases = [
        (dict(base, ser="KXNBAPTSPROT", prot=True, a=0.97), "ANCHOR_OK"),
        (dict(base, ser="KXNBAPTSPROT", prot=True, a=0.95), "BLOCK_PROT_UNDER_96"),
        (dict(base, ser="KXNBAPTSPROT", prot=True, a=None), "BLOCK_NO_QUOTE"),
        (dict(base, ser="KXNBAPTS", prot=False, a=0.97), "BLOCK_UNPROT_YES"),
        (dict(base, ser="KXNBAPTS", s="no", prot=False, a=0.92), "CORE_OK"),
        (dict(base, ser="KXNBAPTS", s="no", prot=False, a=0.88), "BOOSTER_ONLY"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.88), "BOOSTER_OK"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.88, mid=0.91, w=0.01), "CORE_OK"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.93, mid=0.90, w=0.06), "HOLD_WIDE"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.93, lead=-9), "BLOCK_INPLAY"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.93, lead=-7), "CORE_OK"),  # NBA +10 shift
        (dict(base, ser="KXNHLTOTAL", sp="nhl", s="no", prot=False, a=0.93, lead=1), "BLOCK_INPLAY"),
        (dict(base, ser="KXNCAAMBTOTAL", sp="cbb", s="no", prot=False, a=0.93), "BLOCK_NCAAB"),
        (dict(base, ser="KXNBATOTAL", s="no", prot=False, a=0.93, lead=None), "BLOCK_NO_CLOCK"),
        (dict(base, ser="KXEPLGAME", sp="epl", prot=False, a=0.93), "BLOCK_SPORT"),
    ]
    bad = [(c, e, leg_action(c)) for c, e in cases if leg_action(c) != e]
    t = ticket_audit([cases[0][0], dict(cases[4][0], hit=0), cases[3][0]])
    checks = [
        t["ticket_verdict"] == "BLOCK",
        t["first_block"] == "BLOCK_UNPROT_YES",
        t["n_anchor"] == 1 and t["n_ok"] == 2,
        t["ok_real_miss"] == 1 and abs(t["ok_exp_miss"] - 0.11) < 1e-9,
        abs(t["p_ok_product_at_ask"] - round(0.97 * 0.92, 6)) < 1e-9,
        ticket_audit([cases[4][0]])["ticket_verdict"] == "NO_PROTECTED_ANCHOR",
        ticket_audit([cases[0][0], cases[4][0]])["ticket_verdict"] == "PASS",
    ]
    if bad or not all(checks):
        print("FAIL", bad, checks)
        return 1
    print("PASS")
    return 0


def main(argv):
    if "--selftest" in argv:
        return _selftest()
    src = argv[argv.index("--legs") + 1]
    out = argv[argv.index("--out") + 1]
    with open(src) as f:
        rows = [json.loads(x) for x in f if x.strip()]
    with open(out, "w") as f:
        for r in replay(rows):
            f.write(json.dumps(r, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
