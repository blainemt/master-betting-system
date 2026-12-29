"""cla442.poss_pm.v1: possession shadow flags and miss-mechanism tags.

Research only. Written 2026-12-27 by Claude Architect Worker 6 (CLA-442). NEVER EXECUTED in the
session that wrote it (python3 was refused); the jq programs in README.md are the reference.
Run `python3 cla442_poss_pm.py --selftest` before any use.

Input for the stream mode: one JSON object per line {"leg": {...}, "p": {...} | null, "game": {...} | null,
"written_utc": "..."}; output: one cla442.poss_pm.v1 shadow row per line (action is always "none").
"""
import json
import sys

TRDEP_CUT = 0.18861   # top third of player transition-points share (players 8+ ppg, games before 2026-12-03)
APL_LONG = 16.1131    # NCAAB expected seconds per possession, top third (games before 2026-12-03)
PROT_FLOOR = 0.96


def s1_flag(leg, p):
    """S1_PROT_TRDEP_LT96. leg: dict(sport, prot, sd, ask); p: as-of player dict(trp, ppg, g) or None."""
    return bool(
        leg["sport"] == "nba" and leg.get("prot") and leg["sd"] == "yes"
        and leg.get("ask") is not None and leg["ask"] < PROT_FLOOR
        and p is not None and p.get("g", 0) >= 5 and p.get("ppg", 0) >= 8
        and p.get("trp") is not None and p["trp"] >= TRDEP_CUT
    )


def s2_flag(leg, apl_e):
    """S2_NCAAB_ALTNO_LONG (research only; NCAAB stays off live tickets)."""
    return bool(leg["sport"] == "ncaab" and leg["cls"] == "ALT_SPREAD_NO" and apl_e is not None and apl_e >= APL_LONG)


def mechanism(sd, y, mins, min20, pts, ptp, trp, ppg):
    """Report section 5 tag for a settled PTS or PRA leg. Returns 'hit' for hits."""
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
    if (ptp - te) >= 0.5 * (pts - ppg):
        return "TR_SPIKE"
    return "HALFCOURT_SPIKE"


def shadow_row(leg, p, game, written_utc):
    p = p or None
    game = game or {}
    flags = []
    if s1_flag(leg, p):
        flags.append("S1_PROT_TRDEP_LT96")
    if s2_flag(leg, game.get("apl_e")):
        flags.append("S2_NCAAB_ALTNO_LONG")
    if p is not None and p.get("ldt") is not None:
        assert p["ldt"] < leg["slate"], "as-of leak: feature date not before slate"
    pp = p or {}
    return {
        "schema": "cla442.poss_pm.v1", "written_utc": written_utc, "slate": leg["slate"],
        "sport": leg["sport"], "ticket": leg.get("ticket"), "tk": leg["tk"], "sd": leg["sd"],
        "cls": leg["cls"], "prot": bool(leg.get("prot")), "ask": leg.get("ask"),
        "asof": {"g": pp.get("g"), "ldt": pp.get("ldt"), "trp": pp.get("trp"), "lcp": pp.get("lcp"),
                 "ppg": pp.get("ppg"), "trg": game.get("trg"), "hlg": game.get("hlg"),
                 "team_tr": game.get("team_tr"), "apl_e": game.get("apl_e"), "tr_e": game.get("tr_e")},
        "flags": flags, "action": "none", "post": None,
    }


def post_fill(row, y, mins, min20, pts, ptp, trp, ppg, team_tr_shock=None):
    """Attach the post-mortem block after settlement (PTS/PRA legs with a box)."""
    row["post"] = {"y": y, "min": mins, "min20": min20, "pts": pts, "ptp": ptp,
                   "te": trp * ppg, "he": (1 - trp) * ppg, "team_tr_shock": team_tr_shock,
                   "mode": mechanism(row["sd"], y, mins, min20, pts, ptp, trp, ppg)}
    return row


def _selftest():
    assert mechanism("yes", 0, 20, 30, 6, 1, 0.25, 16) == "VOLUME_MIN"
    assert mechanism("yes", 0, 30, 30, 12, 0, 0.25, 16) == "TR_SHORTFALL"
    assert mechanism("yes", 0, 30, 30, 9, 3, 0.25, 16) == "HALFCOURT_SHORTFALL"
    assert mechanism("yes", 0, 30, 30, 6, 1, 0.25, 16) == "BOTH_SHORTFALL"
    assert mechanism("no", 0, 36, 30, 30, 6, 0.2, 18) == "MIN_SPIKE"
    assert mechanism("no", 0, 31, 30, 26, 10, 0.2, 18) == "TR_SPIKE"
    assert mechanism("no", 0, 31, 30, 26, 4, 0.2, 18) == "HALFCOURT_SPIKE"
    assert mechanism("yes", 1, 10, 30, 0, 0, 0.2, 18) == "hit"
    leg = {"sport": "nba", "prot": True, "sd": "yes", "ask": 0.91, "slate": "2026-12-28",
           "tk": "X", "cls": "PROT_FLOOR_YES"}
    assert s1_flag(leg, {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_flag(dict(leg, ask=0.97), {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_flag(leg, {"trp": 0.18, "ppg": 12, "g": 10})
    assert not s1_flag(dict(leg, prot=False), {"trp": 0.20, "ppg": 12, "g": 10})
    assert not s1_flag(leg, None)
    assert s2_flag({"sport": "ncaab", "cls": "ALT_SPREAD_NO"}, 16.2)
    assert not s2_flag({"sport": "ncaab", "cls": "ALT_SPREAD_NO"}, 16.0)
    r = shadow_row(leg, {"trp": 0.2, "ppg": 12, "g": 10, "ldt": "2026-12-26"}, {"trg": 0.15}, "t")
    assert r["flags"] == ["S1_PROT_TRDEP_LT96"] and r["action"] == "none"
    try:
        shadow_row(leg, {"trp": 0.2, "ppg": 12, "g": 10, "ldt": "2026-12-28"}, {}, "t")
        raise SystemExit("leak check failed to fire")
    except AssertionError:
        pass
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
    else:
        for line in sys.stdin:
            if not line.strip():
                continue
            r = json.loads(line)
            print(json.dumps(shadow_row(r["leg"], r.get("p"), r.get("game"), r.get("written_utc"))))
