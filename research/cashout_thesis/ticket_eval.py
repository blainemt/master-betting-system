#!/usr/bin/env python3
"""GB-218: evaluate all unsettled legs of open tickets and decide cash-out (shadow)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_base import *  # noqa
from leg_eval import *  # noqa

ESPN_TO_KALSHI = {v: k for k, v in KALSHI_TO_ESPN.items()}


def find_event(league, date, teams_code):
    """Map a Kalshi game code (e.g. 26DEC30NYKUTA -> teams NYKUTA) to an ESPN event id."""
    if not league or not date or not teams_code:
        return None
    sb = fetch_scoreboard(league, date)
    if not sb:
        return None
    best = None
    for e in sb.get("events", []):
        c = e["competitions"][0]
        t = {x["homeAway"]: x["team"]["abbreviation"] for x in c["competitors"]}
        a = ESPN_TO_KALSHI.get(t.get("away"), t.get("away"))
        h = ESPN_TO_KALSHI.get(t.get("home"), t.get("home"))
        if teams_code == f"{a}{h}":
            return e["id"]
        # loose: NCAAB codes sometimes differ; compare prefixes
        if league != "nba" and (teams_code.startswith(a) and teams_code.endswith(h)):
            best = best or e["id"]
    if best:
        return best
    # loose fallback: split by trying every cut and prefix match
    for e in sb.get("events", []):
        c = e["competitions"][0]
        t = {x["homeAway"]: x["team"]["abbreviation"] for x in c["competitors"]}
        a = ESPN_TO_KALSHI.get(t.get("away"), t.get("away"))
        h = ESPN_TO_KALSHI.get(t.get("home"), t.get("home"))
        for i in range(2, len(teams_code) - 1):
            x, y = teams_code[:i], teams_code[i:]
            if (a.startswith(x) or x.startswith(a)) and (h.startswith(y) or y.startswith(h)):
                return e["id"]
    return None


class Context:
    def __init__(self, asof: datetime | None = None):
        self.asof = asof
        self.games = {}

    def game(self, league, date, teams_code):
        key = (league, date, teams_code)
        if key not in self.games:
            eid = find_event(league, date, teams_code)
            if not eid:
                self.games[key] = None
            else:
                summ = fetch_summary(league, eid, asof=self.asof, max_age_s=30)
                gs = GameState(league, eid, summ, asof=self.asof) if summ else None
                self.games[key] = (gs, PlayerBook(gs) if gs and league in ("nba", "ncaab") else None)
        return self.games[key]


def eval_leg(leg: dict, ctx: Context, leg_result: str | None = None) -> dict:
    """leg_result: Kalshi result 'yes'/'no' if the leg market already settled."""
    pl = parse_leg(leg)
    side = pl["side"]
    base = {"ticker": pl["ticker"], "side": side, "title": pl["title"], "kind": pl["kind"], "game": pl["game"]}
    if leg_result in ("yes", "no"):
        won = leg_result == side
        base.update(p=1.0 if won else 0.0, state="won" if won else "lost", thesis=f"settled {'won' if won else 'lost'}")
        return base
    g = ctx.game(pl["league"], pl.get("date"), pl.get("teams_code"))
    if not g or g[0] is None:
        mp = pl.get("model_p")
        base.update(p=mp, state="open", thesis=f"no live game state found; using pregame model p {mp}", fallback=True)
        return base
    gs, book = g
    if not gs.started:
        mp = pl.get("model_p")
        base.update(p=mp, state="open", thesis=f"game not started; pregame model p {mp if mp is None else round(mp, 3)}", pregame=True)
        return base
    try:
        if pl["kind"] == "prop" and book is not None:
            r = prop_eval(pl, gs, book)
        elif pl["kind"] in ("spread", "ml", "total", "team_total"):
            r = game_line_eval(pl, gs, None, None)
        else:
            mp = pl.get("model_p")
            r = {"p": mp, "state": "open", "thesis": f"market type not modeled live; pregame model p {mp}", "fallback": True}
    except Exception as e:
        mp = pl.get("model_p")
        r = {"p": mp, "state": "open", "thesis": f"live eval error {type(e).__name__}; pregame model p {mp}", "fallback": True}
    base.update(r)
    base["game_clock"] = f"P{gs.period} {fmt_clock(gs.clock_sec)} {gs.away_score}-{gs.home_score}"
    return base
