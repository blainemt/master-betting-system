"""CLA-752 shadow tagger: cross-sport teammate-absence flags (research only).

NOT EXECUTED in the CLA-752 session (python3 is refused in the parallel runner).
Run `python3 -I <abs path>/shadow_752.py` to execute the self-test before any use.
Nothing imports this file. It never changes p_leg, rank, rung, count or stake.

Inputs per candidate leg (dict):
  sport, side, market, ticker, game_id, team, player_key, mid, ask, bid, quote_utc
Inputs per team-game (dict keyed by (game_id, team)):
  regulars: list of {player_key, usage}   # usage = mpg (NBA/NCAAB), dressed-all-of-last-5 (NHL),
                                          # carries+targets per game (NFL/NCAAF), PA per game (MLB)
  absent:   list of {player_key, usage, stamp_utc or None}  # stamp None = realised-only (oracle)
"""

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
REG_USAGE = {"nba": 20.0, "ncaab": 25.0, "nfl": 5.0, "ncaaf": 5.0, "mlb": 3.0, "nhl": 0.0}
BIG_USAGE = {"ncaab": 30.0, "nba": 34.0}


def clean_mid(leg):
    a, b = leg.get("ask"), leg.get("bid")
    if a is None or b is None:
        return None
    if a - b > 0.0501 or b < 0.30 or a > 0.99:
        return None
    return (a + b) / 2.0


def leg_shadow(leg, team_games):
    sport = leg["sport"]
    row = {"ticker": leg["ticker"], "sport": sport, "side": leg["side"],
           "prod_decision": "UNCHANGED"}
    if sport not in CORE6:
        row["route"] = "out_of_scope"
        return row
    m = clean_mid(leg)
    row["mid"] = m
    tg = team_games.get((leg["game_id"], leg.get("team")))
    if tg is None:
        row["route"] = "no_absence_source"
        return row
    # look-ahead guard: a stamped absence counts only if stamped before the quote
    usable = [x for x in tg["absent"]
              if x["player_key"] != leg.get("player_key")
              and x["usage"] >= REG_USAGE[sport]
              and (x.get("stamp_utc") is not None and x["stamp_utc"] <= leg["quote_utc"])]
    oracle = [x for x in tg["absent"]
              if x["player_key"] != leg.get("player_key") and x["usage"] >= REG_USAGE[sport]]
    row["route"] = "evaluated" if usable or not oracle else "oracle_only"
    row["n_abs_stamped"] = len(usable)
    row["n_abs_oracle"] = len(oracle)
    row["abs_max_usage"] = max([x["usage"] for x in oracle], default=0.0)
    # S690-2 (NBA only; window frozen at [180, 360) minutes)
    ages = [(leg["quote_utc"] - x["stamp_utc"]) / 60.0 for x in usable]
    row["s690_2"] = (sport == "nba" and leg["side"] == "yes" and m is not None and m >= 0.85
                     and any(180 <= a < 360 for a in ages))
    # S752-1 (NCAAB game totals; research only, NCAAB barred from live tickets)
    row["s752_1"] = None
    if sport == "ncaab" and leg["market"] == "total" and m is not None and m >= 0.85:
        big = row["abs_max_usage"] >= BIG_USAGE["ncaab"]
        row["s752_1"] = ("under_tilt" if big else None)
        row["s752_1_dir"] = (1 if leg["side"] == "no" else -1) if big else 0
    return row


def ticket_lints(legs, rows):
    """Lints only. Returns a list of strings."""
    out = []
    by_team = {}
    for leg, r in zip(legs, rows):
        if leg["sport"] == "ncaab":
            out.append("NCAAB_ON_LIVE_TICKET:" + leg["ticker"])
        key = (leg["game_id"], leg.get("team"), leg["sport"])
        by_team.setdefault(key, []).append(leg)
    for (g, t, s), ls in by_team.items():
        props = [x for x in ls if x.get("player_key")]
        if s == "nhl" and len(props) >= 2:
            out.append("NHL_SAME_TEAM_PROPS_%d:%s" % (len(props), t))  # coupling ~0.12 regardless of absences
    return out


def _selftest():
    tg = {("g1", "BOS"): {"regulars": [], "absent": [
        {"player_key": "AAA", "usage": 32.0, "stamp_utc": None}]}}
    leg = {"sport": "ncaab", "side": "no", "market": "total", "ticker": "T1", "game_id": "g1",
           "team": "BOS", "player_key": None, "ask": 0.92, "bid": 0.90, "quote_utc": 1000}
    r = leg_shadow(leg, tg)
    assert r["route"] == "oracle_only" and r["s752_1"] == "under_tilt" and r["s752_1_dir"] == 1
    assert r["prod_decision"] == "UNCHANGED"
    leg2 = dict(leg, sport="nba", side="yes", market="player_points", player_key="BBB", quote_utc=20000)
    tg2 = {("g1", "BOS"): {"regulars": [], "absent": [
        {"player_key": "AAA", "usage": 30.0, "stamp_utc": 20000 - 200 * 60}]}}
    r2 = leg_shadow(leg2, tg2)
    assert r2["s690_2"] is True and r2["route"] == "evaluated"
    tg3 = {("g1", "BOS"): {"regulars": [], "absent": [
        {"player_key": "AAA", "usage": 30.0, "stamp_utc": 20000 + 60}]}}
    assert leg_shadow(leg2, tg3)["n_abs_stamped"] == 0  # stamped after quote: excluded
    assert leg_shadow(dict(leg, sport="soccer"), tg)["route"] == "out_of_scope"
    wide = dict(leg, ask=0.97, bid=0.85)
    assert leg_shadow(wide, tg)["mid"] is None
    print("selftest ok")


if __name__ == "__main__":
    _selftest()
