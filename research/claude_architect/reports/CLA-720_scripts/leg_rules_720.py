#!/usr/bin/env python3
"""CLA-720 shadow leg-selection rules (research prototype, SHADOW ONLY).

NOT EXECUTED in the CLA-720 session: python3 needed approval in that worker, so every
number in the report came from the jq commands in README.md. Run the self-test with
`python3 -I <abs path>/leg_rules_720.py` before any use.

Nothing imports this file. It never changes p, rank, rung, stake or the production decision.
It only annotates candidate legs and tickets with CLA-720 shadow fields.

Inputs per leg (dict):
  sport, side ('yes'/'no'), market, ticker, player_key, team, game_id,
  mid (float, clean last book), ask, width, is_prot (bool), in_play (bool),
  quote_utc (int seconds), outs: list of {name, team, b10, espn_stamp_utc, captured_utc}
"""
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}          # standing order: no CBB legs on live tickets
S2_LO_MIN, S2_HI_MIN = 180, 360    # S690-2 age window (minutes)
S2_MIN_PRICE = 0.85
TEAMMATE_MIN_B10 = 20.0
ABSORB_WAIT_MIN = 20               # CLA-661 hold window; a channel lag >= this can never hold


def teammate_out_ages(leg):
    """Ages (min) at the quote of 20+ min teammate Outs that were already captured. Look-ahead safe."""
    ages = []
    for o in leg.get("outs", []):
        if o["team"] != leg["team"] or o.get("b10", 0) < TEAMMATE_MIN_B10:
            continue
        if o.get("name_key") == leg["player_key"]:
            continue                                   # own-player Out is not a teammate Out
        if o["captured_utc"] > leg["quote_utc"] or o["espn_stamp_utc"] > leg["quote_utc"]:
            continue                                   # not yet known at the quote (CLA-690 D4/D5)
        ages.append((leg["quote_utc"] - o["espn_stamp_utc"]) / 60.0)
    return ages


def leg_shadow(leg):
    """Return the CLA-720 shadow row for one candidate leg. Production decision is untouched."""
    row = {"ticker": leg["ticker"], "sport": leg["sport"], "side": leg["side"],
           "mid": leg["mid"], "prod_decision": "UNCHANGED"}
    if leg["sport"] not in CORE6:
        row.update(route="out_of_scope", r720="NOT_EVALUATED"); return row
    if leg.get("in_play"):
        row.update(route="in_play", r720="NOT_EVALUATED"); return row
    if leg["sport"] != "nba":
        row.update(route="no_news_proxy", r720="NOT_EVALUATED"); return row
    ages = teammate_out_ages(leg)
    row["tm_out_ages_min"] = [round(a, 1) for a in ages]
    row["tm_out_any"] = bool(ages)
    row["s690_2"] = (leg["side"] == "yes" and leg["mid"] >= S2_MIN_PRICE
                     and any(S2_LO_MIN <= a < S2_HI_MIN for a in ages))
    row["r720"] = "SHADOW_VETO_FLAG" if row["s690_2"] else "PASS"
    return row


def ticket_shadow(legs, kind):
    """Ticket-level shadow checks. kind in {'kalshi_100','kalshi_250','kalshi_500','kalshi_1000','dabble16'}."""
    rows = [leg_shadow(l) for l in legs]
    out = {"kind": kind, "n_legs": len(legs), "violations": [], "shadow_flags": 0}
    if kind == "dabble16" and len(legs) != 16:
        out["violations"].append("DABBLE_NOT_16")
    for l in legs:
        if kind.startswith("kalshi") and l["side"] == "yes" and l["market"].startswith("player") and not l.get("is_prot"):
            out["violations"].append("YES_PROP_WITHOUT_PROT:" + l["ticker"])
        if kind.startswith("kalshi") and l["sport"] in LIVE_EXCLUDED:
            out["violations"].append("NCAAB_ON_LIVE_TICKET:" + l["ticker"])
        if l["sport"] not in CORE6:
            out["violations"].append("NON_CORE_SPORT:" + l["ticker"])
    # independence: at most 1 YES player floor per team when that team has a captured 20+ min teammate Out
    per_team = {}
    for l, r in zip(legs, rows):
        if r.get("tm_out_any") and l["side"] == "yes" and l["market"].startswith("player"):
            per_team.setdefault((l["game_id"], l["team"]), []).append(l["ticker"])
    for k, v in per_team.items():
        if len(v) > 1:
            out["violations"].append("SHADOW_TEAM_OUT_CAP:%s:%d" % (k[1], len(v)))
    # one leg per player (a tighter rung on the same player never replaces a capped safer rung)
    seen = {}
    for l in legs:
        if l["side"] == "yes" and l["market"].startswith("player"):
            key = (l["game_id"], l["player_key"])
            if key in seen:
                out["violations"].append("SAME_PLAYER_TWO_RUNGS:" + l["ticker"])
            seen[key] = 1
    out["shadow_flags"] = sum(1 for r in rows if r.get("s690_2"))
    out["rows"] = rows
    return out


def switch_player(flagged_leg, pool, used_players):
    """If S690-2 is ever promoted: replace a flagged leg with a DIFFERENT player at an equally safe
    rung (mid >= flagged mid - 0.01), never a tighter rung on the same player. Returns leg or None."""
    cands = [c for c in pool
             if c["player_key"] != flagged_leg["player_key"]
             and (c["game_id"], c["player_key"]) not in used_players
             and c["sport"] == flagged_leg["sport"]
             and c["mid"] >= flagged_leg["mid"] - 0.01
             and not leg_shadow(c).get("s690_2")]
    return max(cands, key=lambda c: c["mid"]) if cands else None


def _selftest():
    t0 = 1_800_000_000
    base = dict(sport="nba", side="yes", market="player_rebounds", ticker="T1", player_key="AAA",
                team="MIN", game_id="g1", mid=0.90, ask=0.91, width=0.01, is_prot=True,
                in_play=False, quote_utc=t0)
    out_4h = dict(name_key="BBB", team="MIN", b10=30, espn_stamp_utc=t0 - 240 * 60, captured_utc=t0 - 230 * 60)
    out_future = dict(name_key="CCC", team="MIN", b10=30, espn_stamp_utc=t0 - 240 * 60, captured_utc=t0 + 60)
    assert leg_shadow(dict(base, outs=[out_4h]))["s690_2"] is True
    assert leg_shadow(dict(base, outs=[out_future]))["s690_2"] is False        # captured after quote
    assert leg_shadow(dict(base, side="no", outs=[out_4h]))["s690_2"] is False
    assert leg_shadow(dict(base, mid=0.84, outs=[out_4h]))["s690_2"] is False
    assert leg_shadow(dict(base, sport="nhl", outs=[out_4h]))["r720"] == "NOT_EVALUATED"
    assert leg_shadow(dict(base, sport="soccer"))["route"] == "out_of_scope"
    t = ticket_shadow([dict(base, outs=[out_4h]), dict(base, ticker="T2", player_key="DDD", outs=[out_4h])], "kalshi_100")
    assert any(v.startswith("SHADOW_TEAM_OUT_CAP") for v in t["violations"])
    t = ticket_shadow([dict(base, is_prot=False, outs=[])], "kalshi_100")
    assert any(v.startswith("YES_PROP_WITHOUT_PROT") for v in t["violations"])
    assert "DABBLE_NOT_16" in ticket_shadow([dict(base, outs=[])], "dabble16")["violations"]
    pool = [dict(base, ticker="S1", player_key="AAA", mid=0.88, outs=[]),         # same player, tighter
            dict(base, ticker="S2", player_key="EEE", team="BOS", game_id="g2", mid=0.91, outs=[])]
    assert switch_player(dict(base, outs=[out_4h]), pool, set())["ticker"] == "S2"
    print("leg_rules_720 self-test OK")


if __name__ == "__main__":
    _selftest()
