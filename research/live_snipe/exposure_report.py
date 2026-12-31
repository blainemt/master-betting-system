#!/usr/bin/env python3
"""GB-228 / N-20261230-05: shared-game and shared-player dollar exposure before accepting a ticket.

Blaine allows several legs per game and several tickets per day, so this report never refuses.
It shows, before each accept, how many dollars (all-in stake) already ride on every game and
player in the candidate ticket across today's filled tickets and the tickets accepted earlier in
this wave, so concentration (Dec 30: two Auburn lines sank three tickets; Shamet on all four PM
tickets) is visible and logged with the fill.

Local reads only.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

FILL_EVENTS = ("combo_fill", "accept_fill", "combo_placed", "accept_fill_reconstructed")
_PROP_PLAYER = re.compile(r"^[A-Z]{2,4}([A-Z]+?)\d*$")


def _f(x) -> Optional[float]:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def game_of(leg: Mapping[str, Any]) -> str:
    gk = leg.get("game_key")
    if gk:
        return str(gk)
    t = str(leg.get("ticker") or leg.get("market_ticker") or "")
    parts = t.split("-")
    if len(parts) >= 2:
        return parts[1]
    return t


def player_of(leg: Mapping[str, Any]) -> Optional[str]:
    p = leg.get("player")
    if p:
        return str(p).strip().lower()
    return None


def prior_exposure(ledger_path, slate_date: str) -> list:
    """Filled tickets for slate_date from the combos ledger: [{ticket, dollars, legs}] (deduped by ticket)."""
    out, seen = [], set()
    p = Path(ledger_path) if ledger_path else None
    if not p or not p.exists():
        return out
    with open(p) as fh:
        for line in fh:
            if '"legs"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("event") not in FILL_EVENTS:
                continue
            if str(r.get("slate_date") or "")[:10] != slate_date:
                continue
            key = r.get("market_ticker") or r.get("ticket_id") or r.get("ticket")
            if key in seen:
                continue
            seen.add(key)
            dollars = _f(r.get("all_in")) or _f(r.get("allin")) or _f(r.get("stake")) or 0.0
            out.append({"ticket": r.get("ticket_id") or r.get("ticket") or r.get("tag"), "dollars": round(dollars, 4),
                        "legs": [{"ticker": l.get("ticker"), "side": l.get("side"), "game_key": l.get("game_key"),
                                  "player": l.get("player")} for l in (r.get("legs") or [])]})
    return out


def ticket_exposure(legs: Iterable[Mapping[str, Any]], stake: float, others: Iterable[Mapping[str, Any]]) -> dict:
    """Shared exposure of a candidate ticket against other tickets ({ticket, dollars, legs})."""
    legs = list(legs or [])
    games = {game_of(l) for l in legs}
    players = {player_of(l) for l in legs} - {None}
    g_rows: dict = {}
    p_rows: dict = {}
    for t in others or []:
        tg = {game_of(l) for l in t.get("legs") or []}
        tp = {player_of(l) for l in t.get("legs") or []} - {None}
        for g in games & tg:
            row = g_rows.setdefault(g, {"tickets": [], "dollars_before": 0.0})
            row["tickets"].append(t.get("ticket"))
            row["dollars_before"] += float(t.get("dollars") or 0.0)
        for pl in players & tp:
            row = p_rows.setdefault(pl, {"tickets": [], "dollars_before": 0.0})
            row["tickets"].append(t.get("ticket"))
            row["dollars_before"] += float(t.get("dollars") or 0.0)
    legs_per_game: dict = {}
    for l in legs:
        legs_per_game[game_of(l)] = legs_per_game.get(game_of(l), 0) + 1
    for g, row in g_rows.items():
        row["dollars_before"] = round(row["dollars_before"], 2)
        row["dollars_with_ticket"] = round(row["dollars_before"] + float(stake or 0.0), 2)
        row["legs_in_ticket"] = legs_per_game.get(g, 0)
    for pl, row in p_rows.items():
        row["dollars_before"] = round(row["dollars_before"], 2)
        row["dollars_with_ticket"] = round(row["dollars_before"] + float(stake or 0.0), 2)
    multi = {g: n for g, n in legs_per_game.items() if n > 1}
    return {"version": "exposure_report_v1", "stake": stake, "games_in_ticket": len(games),
            "multi_leg_games": multi, "shared_games": g_rows, "shared_players": p_rows,
            "max_game_dollars": max((r["dollars_with_ticket"] for r in g_rows.values()), default=float(stake or 0.0)),
            "max_player_dollars": max((r["dollars_with_ticket"] for r in p_rows.values()), default=0.0)}
