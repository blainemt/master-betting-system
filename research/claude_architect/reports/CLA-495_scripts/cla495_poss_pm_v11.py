"""cla495.poss_pm.v1_1: possession shadow flags and miss-mechanism tags (research only).

NOT EXECUTED: python3 was refused in the runner that wrote this file. The jq programs in
README.md are the reference. Run `python3 cla495_poss_pm_v11.py --selftest` before any use.

Changes from CLA-442 v1 (cla442_poss_pm.py):
  1. NO-miss tag: TR_SPIKE now needs points above the player's average. A NO miss whose points
     finished at or below average is NONPOINTS_SPIKE on PRA legs, BELOW_AVG_LINE on PTS legs.
     (v1 tagged a Dec 21 PRA miss with 9 points against an 11.6 average as TR_SPIKE.)
  2. Both S1 variants are logged: S1_RAW (the cut CLA-442 tested, no ppg or games floor) and
     S1_SPEC (v1 shadow definition: ppg >= 8 and at least 5 prior games). They differ on 12 of 181
     placed unique legs.
  3. Adds the as-of minutes class (CLA-440 definition) and the number of legs the ticket holds on
     the same player in the same game, so post-mortems can say whether a volume miss was visible
     before tip.
  No field changes any bet. `action` is always "none".
"""
import json
import sys

TRDEP_CUT = 0.18861   # top third of player transition-points share, players 8+ ppg, games before 2026-12-03
APL_LONG = 16.1131    # NCAAB expected seconds per possession, top third, games before 2026-12-03
PROT_FLOOR = 0.96


def s1_raw(leg, p):
    return (leg["sport"] == "nba" and bool(leg.get("prot")) and leg["sd"] == "yes"
            and leg.get("ask") is not None and leg["ask"] < PROT_FLOOR
            and p is not None and p.get("trp") is not None and p["trp"] >= TRDEP_CUT)


def s1_spec(leg, p):
    return s1_raw(leg, p) and p.get("ppg", 0) >= 8 and p.get("g", 0) >= 5


def s2_flag(leg, apl_e):
    return leg["sport"] == "ncaab" and leg["cls"] == "ALT_SPREAD_NO" and apl_e is not None and apl_e >= APL_LONG


def minutes_class(w):
    """w: as-of last-10 window dict(pn, psr, pmsd, nsh), strictly before the slate."""
    if w is None or (w.get("pn") or 0) < 5:
        return "unk"
    if w["psr"] < 0.5:
        return "bench"
    if w["pmsd"] >= 6:
        return "vol"
    if w["pmsd"] < 4 and w.get("nsh", 0) == 0:
        return "stable"
    return "mid"


def mechanism(sd, y, mk, mins, min20, pts, ptp, trp, ppg):
    """Tag a settled PTS or PRA leg. Returns 'hit' for hits. PRA legs are decomposed on points only."""
    if y == 1:
        return "hit"
    te, he = trp * ppg, (1 - trp) * ppg
    nontr = pts - ptp
    if sd == "yes":
        if mins < 0.75 * min20:
            return "VOLUME_MIN"
        if ptp < 0.5 * te and nontr >= 0.9 * he:
            return "TR_SHORTFALL"
        if ptp >= 0.5 * te and nontr < 0.9 * he:
            return "HALFCOURT_SHORTFALL"
        return "BOTH_SHORTFALL"
    if mins > 1.15 * min20:
        return "MIN_SPIKE"
    excess = pts - ppg
    if excess <= 0:
        return "NONPOINTS_SPIKE" if mk == "PRA" else "BELOW_AVG_LINE"
    if (ptp - te) >= 0.5 * excess:
        return "TR_SPIKE"
    return "HALFCOURT_SPIKE"


def shadow_row(leg, p, w, game, same_pg_n, written_utc):
    if p is not None and p.get("ldt") is not None:
        assert p["ldt"] < leg["slate"], "as-of leak"
    flags = []
    if s1_raw(leg, p):
        flags.append("S1_RAW_PROT_TRDEP_LT96")
    if s1_spec(leg, p):
        flags.append("S1_SPEC_PROT_TRDEP_LT96")
    if s2_flag(leg, (game or {}).get("apl_e")):
        flags.append("S2_NCAAB_ALTNO_LONG")
    if same_pg_n is not None and same_pg_n >= 2:
        flags.append("SAME_PLAYER_GAME_2PLUS")
    p, w, game = p or {}, w or {}, game or {}
    return {"schema": "cla495.poss_pm.v1_1", "written_utc": written_utc, "slate": leg["slate"],
            "sport": leg["sport"], "ticket": leg.get("ticket"), "tk": leg["tk"], "sd": leg["sd"],
            "cls": leg["cls"], "mk": leg.get("mk"), "prot": bool(leg.get("prot")), "ask": leg.get("ask"),
            "asof": {"g": p.get("g"), "ldt": p.get("ldt"), "trp": p.get("trp"), "ppg": p.get("ppg"),
                     "pmm": w.get("pmm"), "pmsd": w.get("pmsd"), "psr": w.get("psr"), "nsh": w.get("nsh"),
                     "mc": minutes_class(w if w else None), "sp": game.get("sp"),
                     "trg": game.get("trg"), "hlg": game.get("hlg"), "apl_e": game.get("apl_e")},
            "same_pg_n": same_pg_n, "flags": flags, "action": "none", "post": None}


def _selftest():
    # v1 fixtures, now with the market argument (all PTS)
    assert mechanism("yes", 0, "PTS", 20, 30, 6, 1, 0.25, 16) == "VOLUME_MIN"
    assert mechanism("yes", 0, "PTS", 30, 30, 12, 0, 0.25, 16) == "TR_SHORTFALL"
    assert mechanism("yes", 0, "PTS", 30, 30, 9, 3, 0.25, 16) == "HALFCOURT_SHORTFALL"
    assert mechanism("yes", 0, "PTS", 30, 30, 6, 1, 0.25, 16) == "BOTH_SHORTFALL"
    assert mechanism("no", 0, "PTS", 36, 30, 30, 6, 0.2, 18) == "MIN_SPIKE"
    assert mechanism("no", 0, "PTS", 31, 30, 26, 10, 0.2, 18) == "TR_SPIKE"
    assert mechanism("no", 0, "PTS", 31, 30, 26, 4, 0.2, 18) == "HALFCOURT_SPIKE"
    # the Dec 21 PRA leg v1 mislabelled: 18 min vs 28.2, 9 pts vs 11.6 ppg, 2 transition pts, te 2.5
    assert mechanism("no", 0, "PRA", 18, 28.2, 9, 2, 2.5 / 11.6, 11.6) == "NONPOINTS_SPIKE"
    assert mechanism("no", 0, "PTS", 30, 30, 9, 2, 0.2, 11.6) == "BELOW_AVG_LINE"
    leg = {"sport": "nba", "prot": True, "sd": "yes", "ask": 0.91, "slate": "2026-12-28", "tk": "X", "cls": "PROT_FLOOR_YES"}
    assert s1_raw(leg, {"trp": 0.20, "ppg": 6, "g": 10}) and not s1_spec(leg, {"trp": 0.20, "ppg": 6, "g": 10})
    assert s1_spec(leg, {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_raw(dict(leg, ask=0.97), {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_raw(dict(leg, ask=None), {"trp": 0.20, "ppg": 12, "g": 10})
    assert minutes_class({"pn": 10, "psr": 1, "pmsd": 3.0, "nsh": 0}) == "stable"
    assert minutes_class({"pn": 10, "psr": 0.3, "pmsd": 3.0, "nsh": 0}) == "bench"
    assert minutes_class({"pn": 4, "psr": 1, "pmsd": 3.0, "nsh": 0}) == "unk"
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            r = json.loads(line)
            print(json.dumps(shadow_row(r["leg"], r.get("p"), r.get("w"), r.get("game"),
                                        r.get("same_pg_n"), r.get("written_utc"))))
