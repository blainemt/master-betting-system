"""CLA-519 cross-sport official-whistle shadow tagger (prototype, research only, log-only).

Never selects, vetoes or re-rungs a leg. Emits one row per leg with schema cla519.official_whistle.leg.v1.
Inputs are plain dicts so it can sit beside any pool adapter; nothing here calls an API or opens a database.

Per-sport chain constants are the CLA-519 measurements (results.json / checks.json):
  r1   = corr(as-of official index, realised whistle residual)
  orc  = tail-hit slope per SD of realised whistle (oracle), by leg family, line-relative
  The implied leg shift per SD of the official index is r1 * orc (chain bound), capped by CAP_PP.
"""
import json
import sys

SCHEMA = "cla519.official_whistle.leg.v1"
CAP_PP = 0.01  # never log a shift larger than 1.0 point: no measured pre-bet effect exceeds it out of sample

# r1 and oracle slopes (probability per SD); sign convention: + raises the leg's hit probability
CHAIN = {
    "NBA":   {"r1": 0.112, "pre_bet": True,  "src": "official.nba.com (research/context/<date>.json games.<k>.officials)",
              "orc": {"NO_OVER_TAIL": -0.043, "YES_OVER_FLOOR": 0.042, "PLAYER_FLOOR": 0.0, "PLAYER_CEILING": 0.0}},
    "NHL":   {"r1": 0.106, "pre_bet": True,  "src": "scoutingtherefs.com (research/context/<date>.json)",
              "orc": {"NO_OVER_TAIL": -0.023, "YES_OVER_FLOOR": 0.025, "PLAYER_FLOOR": 0.0, "PLAYER_CEILING": 0.0}},
    "NCAAB": {"r1": 0.200, "pre_bet": False, "src": "ESPN gameInfo.officials (post-tip only)",
              "orc": {"NO_OVER_TAIL": -0.058, "YES_OVER_FLOOR": 0.047, "PLAYER_FLOOR": 0.0, "PLAYER_CEILING": 0.0}},
    "NFL":   {"r1": 0.0,   "pre_bet": True,  "src": "nflverse games.referee (weekly assignment)",
              "orc": {}},
    "NCAAF": {"r1": None,  "pre_bet": False, "src": "none on disk", "orc": {}},
    "MLB":   {"r1": None,  "pre_bet": "tiered", "src": "statsapi boxscore officials; see CLA-095/CLA-355 MLB06 tag", "orc": {}},
}
ALLOWED = set(CHAIN)


def tag_leg(leg, official_z, official_status, decision_ts):
    """leg: {sport, ticker, side, family, game_key, mid, prot (bool), yes_player_prop (bool)}
    official_z: season-centred as-of index (strictly prior games, scored with the latest snapshot before the slate) or None.
    official_status: 'PUBLISHED_PREGAME' | 'POSTGAME_PROXY' | 'MISSING' | 'NOT_COVERED'.
    """
    sp = leg["sport"]
    if sp not in ALLOWED:
        raise ValueError("sport outside the core six: %s" % sp)
    if leg.get("yes_player_prop") and leg.get("side") == "yes" and not leg.get("prot"):
        lint = "PROT_REQUIRED"
    else:
        lint = "OK"
    c = CHAIN[sp]
    orc = c["orc"].get(leg.get("family"))
    usable = (official_z is not None and official_status == "PUBLISHED_PREGAME" and c["r1"] not in (None, 0.0)
              and orc is not None)
    if usable:
        shift = c["r1"] * orc * max(-2.5, min(2.5, official_z))
        shift = max(-CAP_PP, min(CAP_PP, shift))
    else:
        shift = 0.0
    if official_z is None:
        bucket = "NONE"
    elif official_z >= 1.0:
        bucket = "HIGH"
    elif official_z <= -1.0:
        bucket = "LOW"
    else:
        bucket = "MID"
    return {
        "schema": SCHEMA, "decision_ts": decision_ts, "sport": sp, "ticker": leg["ticker"], "side": leg["side"],
        "family": leg.get("family"), "game_key": leg.get("game_key"), "mid": leg.get("mid"),
        "official_status": official_status, "official_z": official_z, "official_bucket": bucket,
        "chain_r1": c["r1"], "oracle_slope": orc, "implied_shift_pp": round(100 * shift, 3),
        "p_shadow": None if leg.get("mid") is None else round(min(0.995, max(0.005, leg["mid"] + shift)), 4),
        "action": "LOG_ONLY", "prot_lint": lint, "outcome": None, "graded_ts": None,
    }


def _selftest():
    rows = [
        tag_leg({"sport": "NBA", "ticker": "KXNBATOTAL-X", "side": "no", "family": "NO_OVER_TAIL", "game_key": "g1", "mid": 0.90,
                 "prot": False, "yes_player_prop": False}, 1.8, "PUBLISHED_PREGAME", "2026-12-28T17:00:00Z"),
        tag_leg({"sport": "NCAAB", "ticker": "KXNCAAMBTOTAL-X", "side": "yes", "family": "YES_OVER_FLOOR", "game_key": "g2", "mid": 0.90,
                 "prot": False, "yes_player_prop": False}, 2.0, "MISSING", "2026-12-28T17:00:00Z"),
        tag_leg({"sport": "NBA", "ticker": "KXNBAPTS-X", "side": "yes", "family": "PLAYER_FLOOR", "game_key": "g1", "mid": 0.96,
                 "prot": False, "yes_player_prop": True}, 1.2, "PUBLISHED_PREGAME", "2026-12-28T17:00:00Z"),
    ]
    assert rows[0]["implied_shift_pp"] == round(100 * 0.112 * -0.043 * 1.8, 3)
    assert rows[1]["implied_shift_pp"] == 0.0 and rows[1]["official_bucket"] == "HIGH"
    assert rows[2]["prot_lint"] == "PROT_REQUIRED" and rows[2]["implied_shift_pp"] == 0.0
    try:
        tag_leg({"sport": "EPL", "ticker": "x", "side": "yes"}, None, "MISSING", "t")
        raise AssertionError("non-core sport accepted")
    except ValueError:
        pass
    for r in rows:
        print(json.dumps(r))
    print("selftest OK")


if __name__ == "__main__":
    _selftest() if len(sys.argv) == 1 else None
