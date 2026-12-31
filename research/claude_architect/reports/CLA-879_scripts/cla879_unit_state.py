"""CLA-879 unit-state audit (shadow only). UNEXECUTED: python3 needs approval in the worker that wrote it.

Research prototype. It reads dicts handed to it and returns dicts. It opens no database, makes no
network call, places nothing and changes no selection (selection_effect = "none").

Pieces
  price_basis      G879-1: a leg enters joint statistics only with a valid two-sided tight mid
  unit_of          (game, team, sign) for player legs; None for game lines
  phase_of         PREGAME / LIVE_EARLY / LIVE_LATE / START_UNVERIFIED (fail closed)
  unit_state_audit cla879.unit_state_audit.v1
  pair_decomposition, null_sim   the dispersion audit, same generator as the jq version
"""
import math
import sys

GAME_MIN = {"nba": 140, "nhl": 155, "nfl": 190, "ncaab": 125, "ncaaf": 210, "mlb": 180}
EARLY_FRAC = 0.25
QUOTE_MAX_AGE_S = 90
SHARP_MAX_AGE_S = 600
INJURY_MAX_AGE_S = 1200
STEAM_AGAINST_C = -2.0
M31 = 2147483647


def price_basis(bid, ask, cap_c=5.0):
    """Return ("MID", mid) or ("NO_BASIS", None)."""
    if bid is None or ask is None or bid <= 0 or ask <= bid:
        return "NO_BASIS", None
    if (ask - bid) * 100.0 > cap_c + 1e-9:
        return "NO_BASIS", None
    return "MID", (ask + bid) / 2.0


def unit_of(ticker, side):
    """KXNHLPTS-26DEC03WSHEDM-WSHTWILSON43-2 -> ("26DEC03WSHEDM", "WSH", -1 for no / +1 for yes)."""
    parts = ticker.split("-")
    if len(parts) < 4:
        return None  # game line: series-game-entity
    game, ent = parts[1], parts[2]
    teams = game[7:]
    for k in (3, 2, 4):
        code = ent[:k]
        if teams.startswith(code) and len(teams) - k >= 2:
            return game, code, (1 if side == "yes" else -1)
        if teams.endswith(code) and len(teams) - k >= 2:
            return game, code, (1 if side == "yes" else -1)
    return None


def phase_of(lead_min, sport):
    """lead_min = minutes until the trusted start; None means the start is not verified."""
    if lead_min is None or sport not in GAME_MIN:
        return "START_UNVERIFIED"
    if lead_min >= 0:
        return "PREGAME"
    return "LIVE_EARLY" if (-lead_min) / GAME_MIN[sport] < EARLY_FRAC else "LIVE_LATE"


def unit_state_audit(wave, now, starts, feeds, steam=None, news=None, scores=None):
    """wave: list of tickets, each a list of legs {ticker, side, bid, ask, quote_ts, sport}.
    starts: {game: [epoch from each source]}; feeds: {sharp_age_s, sharp_changed_age_s, injury_age_s}.
    steam: {ticker: half-cent move since pool build}; news: {(game, team): bool}; scores: {(game, team): goals}.
    """
    steam, news, scores = steam or {}, news or {}, scores or {}
    units, leg_actions, n_no_basis = {}, [], 0
    steam_state = "EVALUATED"
    if feeds.get("sharp_changed_age_s") is None or (feeds.get("sharp_age_s") or 1e9) > SHARP_MAX_AGE_S:
        steam_state = "NOT_EVALUATED"
    for ti, ticket in enumerate(wave):
        for leg in ticket:
            basis, mid = price_basis(leg.get("bid"), leg.get("ask"), leg.get("cap_c", 5.0))
            action = "KEEP"
            if basis == "NO_BASIS":
                n_no_basis += 1
                action = "EXCLUDE_FROM_AUDIT"
            elif now - leg.get("quote_ts", 0) > QUOTE_MAX_AGE_S:
                action = "REFETCH"
            u = unit_of(leg["ticker"], leg["side"])
            game = leg["ticker"].split("-")[1]
            src = [s for s in starts.get(game, []) if s is not None]
            lead = None
            if src and (max(src) - min(src)) <= 600:
                lead = (min(src) - now) / 60.0
            ph = phase_of(lead, leg.get("sport"))
            if ph in ("LIVE_EARLY", "START_UNVERIFIED"):
                action = "BLOCK"
            st = steam.get(leg["ticker"]) if steam_state == "EVALUATED" else None
            if action == "KEEP" and st is not None and st <= STEAM_AGAINST_C:
                action = "REFETCH"
            leg_actions.append({"leg": leg["ticker"] + ":" + leg["side"], "basis": basis, "action": action})
            if u is None:
                continue
            d = units.setdefault(u, {"unit": "%s|%s|%s" % (u[0], u[1], "over" if u[2] > 0 else "under"),
                                     "sport": leg.get("sport"), "n_legs": 0, "tix": set(), "phase": ph,
                                     "lead_min": lead, "steams": [], "flags": set()})
            d["n_legs"] += 1
            d["tix"].add(ti)
            if st is not None:
                d["steams"].append(st)
    out_units = []
    for u, d in sorted(units.items()):
        if d["sport"] == "nhl" and u[2] < 0:
            d["flags"].add("NHL_GOAL_UNIT")
        goals = scores.get((u[0], u[1]))
        if d["sport"] == "nhl" and u[2] < 0 and goals is not None and goals >= 3 and d["phase"] != "PREGAME":
            d["flags"].add("NHL_GOAL_STATE_HOLD")
        if news.get((u[0], u[1])):
            d["flags"].add("NEWS_REFETCH_UNIT")
        if (feeds.get("injury_age_s") or 1e9) > INJURY_MAX_AGE_S and d["lead_min"] is not None and d["lead_min"] <= 120:
            d["flags"].add("HOLD_NEWS")
        ms = sum(d["steams"]) / len(d["steams"]) if len(d["steams"]) >= 3 else None
        if ms is not None and ms <= -1.0 and d["sport"] == "nhl" and u[2] < 0:
            d["flags"].add("S879_2_MATE_STEAM_DOWN")
        out_units.append({"unit": d["unit"], "sport": d["sport"], "n_legs": d["n_legs"], "tickets": len(d["tix"]),
                          "share": round(len(d["tix"]) / max(1, len(wave)), 3), "phase": d["phase"],
                          "lead_min": d["lead_min"], "mate_steam_c": ms, "team_goals_now": goals,
                          "flags": sorted(d["flags"]), "action": "LOG"})
    return {"schema": "cla879.unit_state_audit.v1", "asof": now, "feeds": dict(feeds, steam=steam_state),
            "n_tickets": len(wave), "n_legs": sum(len(t) for t in wave), "n_no_basis": n_no_basis,
            "units": out_units, "leg_actions": leg_actions,
            "selection_effect": "none", "promotion_status": "SHADOW_ONLY"}


def pair_decomposition(tickets):
    """tickets: list of lists of legs {g, p, y}. Returns diag, same-game and cross-game pair sums."""
    diag = same = cross = disp = 0.0
    for legs in tickets:
        by_game = {}
        for l in legs:
            by_game.setdefault(l["g"], []).append(l["y"] - l["p"])
        s = sum(sum(v) for v in by_game.values())
        gg = sum(sum(v) ** 2 for v in by_game.values())
        d = sum(r * r for v in by_game.values() for r in v)
        diag += d
        same += (gg - d) / 2.0
        cross += (s * s - gg) / 2.0
        disp += s * s
    return {"diag": diag, "same_game": same, "cross_game": cross, "sum_sq_dev": disp}


def null_sim(tickets, n=1000, seed=879003, shift=0.0):
    """tickets: list of {d, legs:[{l, g, p}]}. One draw per (d, l); Park-Miller as in the jq program."""
    probs = {}
    for t in tickets:
        for l in t["legs"]:
            probs.setdefault(t["d"] + "|" + l["l"], []).append(l["p"])
    keys = sorted(probs)
    pbar = [sum(probs[k]) / len(probs[k]) - shift for k in keys]
    x, out = seed, []
    for _ in range(n):
        y = {}
        for k, p in zip(keys, pbar):
            x = (16807 * x) % M31
            y[k] = 1 if x / M31 < p else 0
        sim = [[{"g": l["g"], "p": l["p"], "y": y[t["d"] + "|" + l["l"]]} for l in t["legs"]] for t in tickets]
        dec = pair_decomposition(sim)
        dec["wins"] = sum(1 for legs in sim if all(l["y"] == 1 for l in legs))
        out.append(dec)
    return out


def _selftest():
    assert price_basis(0.95, 0.97) == ("MID", 0.96)
    assert price_basis(0.0, 0.97)[0] == "NO_BASIS"
    assert price_basis(0.80, 0.97)[0] == "NO_BASIS"
    assert unit_of("KXNHLPTS-26DEC03WSHEDM-WSHTWILSON43-2", "no") == ("26DEC03WSHEDM", "WSH", -1)
    assert unit_of("KXNHLPTS-26DEC03MINLA-LAAKOPITAR11-2", "no") == ("26DEC03MINLA", "LA", -1)
    assert unit_of("KXNHLTOTAL-26DEC03WSHEDM-9", "no") is None
    assert phase_of(None, "nba") == "START_UNVERIFIED"
    assert phase_of(30, "nba") == "PREGAME" and phase_of(-10, "nba") == "LIVE_EARLY" and phase_of(-90, "nba") == "LIVE_LATE"
    two = [[{"g": "A", "p": 0.9, "y": 1}, {"g": "B", "p": 0.9, "y": 0}]]
    dec = pair_decomposition(two)
    assert math.isclose(dec["cross_game"], 0.1 * -0.9) and math.isclose(dec["same_game"], 0.0)
    sims = null_sim([{"d": "x", "legs": [{"l": "a", "g": "A", "p": 0.9}, {"l": "b", "g": "B", "p": 0.9}]}], n=200)
    assert abs(sum(s["cross_game"] for s in sims) / 200) < 0.05
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
