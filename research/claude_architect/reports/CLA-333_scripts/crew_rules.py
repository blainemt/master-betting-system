#!/usr/bin/env python3
"""CLA-333 rule layer: referee crew whistle rate -> leg-selection rules (shadow only).

Sits on top of the CLA-238 (NBA) and CLA-246 (NHL) shadow game rows. It never moves a probability,
a stake or a gate: `p_shift`, `stake_delta_usd` are 0 and `promoted` is False on every row.
Hard results come only from Blaine's standing orders (Protected YES props, no player NO, core sports,
16 Dabble legs). Crew whistle contributes watch tags, a tie-break rank and audit warnings.

No database, network, trading call or production import.
"""
import re
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_GAME = "cla333.crew_rules.game.v1"
SCHEMA_LEG = "cla333.crew_rules.leg.v1"
SCHEMA_TICKET = "cla333.crew_rules.ticket.v1"
SCHEMA_WAVE = "cla333.crew_rules.wave.v1"

Z_EXTREME = 1.0                 # |centred crew z| at or above this is HIGH or LOW
MAX_LEGS_PER_CREW_GAME = 3      # per ticket; a crew is one game
MAX_HEADWIND_LEGS_PER_TICKET = 1
MAX_EXTREME_GAME_WAVE_SHARE = 0.50
MAX_HEADWIND_WAVE_SHARE = 0.25
DABBLE_LEGS = 16
DABBLE_MAX_PER_GAME = 3
DABBLE_MAX_HEADWIND = 2
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
CREW_COVERED = {"NBA", "NHL"}   # pregame officials exist on disk only for these


def whistle_bucket(z: Optional[float], usable: bool) -> str:
    if not usable or z is None:
        return "UNKNOWN"
    if z >= Z_EXTREME:
        return "HIGH"
    if z <= -Z_EXTREME:
        return "LOW"
    return "MID"


def game_rule_row(sport: str, game_key: str, slate_date: str, crew_status: Optional[str], usable_prebet: bool,
                  whistle_z: Optional[float], flags: Iterable[str], crew: Optional[List[str]] = None,
                  state_age_days: Optional[int] = None, bp88_veto: Optional[bool] = None,
                  generated_at_utc: Optional[str] = None) -> Dict[str, Any]:
    sport = (sport or "").upper()
    usable = bool(usable_prebet)
    b = whistle_bucket(whistle_z, usable)
    codes: List[str] = []
    booster = "NONE"
    if sport not in CREW_COVERED:
        codes.append("CR-U0_SPORT_NOT_COVERED")
    elif b == "UNKNOWN":
        codes.append("CR-U1_CREW_UNKNOWN_NEUTRAL")
    if b == "LOW":
        codes.append("CR-W1_LOW_WHISTLE_WATCH")
    if b == "HIGH":
        codes.append("CR-W2_HIGH_WHISTLE_WATCH")
    if "STATE_STALE" in set(flags or []):
        codes.append("CR-U2_STATE_STALE")
    if bp88_veto is True:
        codes.append("CR-B1_BP88_VETO_FIRES")
        booster = "FOLLOW_PRODUCTION_VETO"
    elif bp88_veto is None and sport == "NHL":
        codes.append("CR-B2_BP88_NO_INDEX_FAILS_CLOSED")
        booster = "PRODUCTION_FAILS_CLOSED"
    tie = []
    if sport == "NBA" and b == "HIGH":
        tie.append("TB_NO_OVER_TAIL_LAST")
    if sport == "NBA" and b == "LOW":
        tie.append("TB_NO_UNDER_TAIL_LAST")
    if sport == "NHL" and b == "HIGH":
        tie.append("TB_LOW_TOTAL_FLOOR_FIRST")
    return {"schema_version": SCHEMA_GAME, "feature_set": "ref_crew_whistle_rules", "mode": "shadow",
            "generated_at_utc": generated_at_utc, "sport": sport, "game_key": game_key, "slate_date": slate_date,
            "crew": list(crew or []), "crew_status": crew_status, "usable_prebet": usable,
            "whistle_z": whistle_z, "whistle_bucket": b, "state_age_days": state_age_days,
            "bp88_veto_fires": bp88_veto, "rule_codes": codes, "tie_break_codes": tie,
            "leg_action": "NONE", "booster_action": booster,
            "p_shift": 0, "stake_delta_usd": 0, "promoted": False}


def classify_leg(leg: Dict[str, Any]) -> Dict[str, Any]:
    """Leg class from explicit fields, else from the Kalshi ticker."""
    series = (leg.get("series") or (leg.get("ticker") or "").split("-")[0]).upper()
    side = (leg.get("side") or "yes").lower()
    kind = leg.get("kind")
    if kind is None:
        if "TOTAL" in series:
            kind = "total"
        elif "SPREAD" in series:
            kind = "spread"
        elif "GAME" in series or "WIN" in series:
            kind = "moneyline"
        elif len((leg.get("ticker") or "").split("-")) >= 4 or leg.get("player"):
            kind = "player"
        else:
            kind = "other"
    market = (leg.get("market") or "").lower()
    if not market:
        m = re.match(r"^KX[A-Z]{3}([A-Z0-9]+?)(PROT)?$", series)
        market = {"PTS": "points", "REB": "rebounds", "AST": "assists", "3PT": "threes", "PRA": "pra",
                  "BLK": "blocks", "STL": "steals", "SOG": "shots", "TOTAL": "total", "SPREAD": "spread"}.get(
            m.group(1) if m else "", "other")
    yes_like = side in ("yes", "over", "more")
    return {"series": series, "kind": kind, "market": market, "yes_like": yes_like,
            "prot": series.endswith("PROT") or bool(leg.get("prot"))}


def _whistle_sign(sport: str, c: Dict[str, Any]) -> int:
    """+1 if more whistles help the leg, -1 if they hurt, 0 if no mechanism is claimed."""
    s = 0
    if sport == "NBA" and c["kind"] == "player" and c["market"] in ("points", "pra"):
        s = 1
    elif sport == "NHL" and c["kind"] == "player" and c["market"] == "points":
        s = 1
    elif c["kind"] == "total" and sport in ("NBA", "NHL"):
        s = 1
    return s if c["yes_like"] else -s


def leg_rule_row(leg: Dict[str, Any], game: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    sport = (leg.get("sport") or "").upper()
    platform = (leg.get("platform") or "kalshi").lower()
    c = classify_leg(leg)
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = None if ask is None else (ask if not bid else (ask + bid) / 2.0)
    b = game["whistle_bucket"] if game else "UNKNOWN"
    z = game["whistle_z"] if game else None
    vetoes: List[str] = []
    if sport not in CORE:
        vetoes.append("SPORT_NOT_CORE")
    if platform == "kalshi":
        if sport == "NCAAB":
            vetoes.append("NCAAB_EXCLUDED_ON_KALSHI")
        if c["kind"] == "player" and c["yes_like"] and not c["prot"]:
            vetoes.append("YES_NOT_PROT")
        if c["kind"] == "player" and not c["yes_like"]:
            vetoes.append("NO_PLAYER_CEILING")
    sign = _whistle_sign(sport, c)
    direction = {"HIGH": 1, "LOW": -1}.get(b, 0)
    aligned = sign * direction
    advisory = "WHISTLE_TAILWIND" if aligned > 0 else ("WHISTLE_HEADWIND" if aligned < 0 else "NONE")
    watch: List[str] = []
    if sport == "NBA" and c["kind"] == "player" and c["market"] in ("points", "pra") and c["yes_like"] and b == "LOW":
        watch.append("W1_PTS_YES_LOW_WHISTLE")
    if sport == "NBA" and c["kind"] == "player" and c["market"] == "rebounds" and b == "LOW":
        watch.append("H2_REB_LOW_WHISTLE")
    if sport == "NBA" and c["kind"] == "player" and c["market"] == "assists" and c["yes_like"] and b in ("HIGH", "LOW"):
        watch.append("H3_AST_YES_WHISTLE")
    if sport == "NHL" and c["kind"] == "total" and b == "HIGH":
        watch.append("H4_NHL_TOTAL_HIGH_WHISTLE")
    return {"schema_version": SCHEMA_LEG, "feature_set": "ref_crew_whistle_rules", "mode": "shadow",
            "leg_key": leg.get("leg_key") or leg.get("ticker"), "ticket_id": leg.get("ticket_id"),
            "platform": platform, "sport": sport, "game_key": leg.get("game_key"), "ticker": leg.get("ticker"),
            "player": leg.get("player"), "kind": c["kind"], "market": c["market"], "side": leg.get("side", "yes"),
            "prot": c["prot"], "ask": ask, "bid": bid, "p_book": mid, "p_shadow": mid, "p_shift": 0,
            "whistle_bucket": b, "whistle_z": z, "whistle_sign": sign, "advisory": advisory,
            "watch_codes": watch, "tie_break_rank": aligned, "tie_break_applied": False,
            "vetoes": vetoes, "decision": "VETO" if vetoes else "INCLUDE", "crew_effect": "none",
            "stake_delta_usd": 0, "promoted": False, "outcome": None}


def ticket_lint(leg_rows: List[Dict[str, Any]], stake_usd: float, ticket_id: Optional[str] = None,
                platform: str = "kalshi") -> Dict[str, Any]:
    per_game: Dict[str, int] = {}
    for r in leg_rows:
        k = r.get("game_key") or "?"
        per_game[k] = per_game.get(k, 0) + 1
    head = [r for r in leg_rows if "W1_PTS_YES_LOW_WHISTLE" in r["watch_codes"]]
    warns: List[str] = []
    blocks: List[str] = sorted({v for r in leg_rows for v in r["vetoes"]})
    if platform == "dabble":
        if len(leg_rows) != DABBLE_LEGS:
            blocks.append("DABBLE_NOT_16_LEGS")
        if any(n > DABBLE_MAX_PER_GAME for n in per_game.values()):
            warns.append("CREW_CLUSTER_GT_%d" % DABBLE_MAX_PER_GAME)
        if len(head) > DABBLE_MAX_HEADWIND:
            warns.append("HEADWIND_LEGS_GT_%d" % DABBLE_MAX_HEADWIND)
    else:
        if any(n > MAX_LEGS_PER_CREW_GAME for n in per_game.values()):
            warns.append("CREW_CLUSTER_GT_%d" % MAX_LEGS_PER_CREW_GAME)
        if len(head) > MAX_HEADWIND_LEGS_PER_TICKET:
            warns.append("HEADWIND_LEGS_GT_%d" % MAX_HEADWIND_LEGS_PER_TICKET)
    p = 1.0
    exp_miss = 0.0
    priced = 0
    for r in leg_rows:
        if r.get("p_book") is not None:
            p *= r["p_book"]
            exp_miss += 1 - r["p_book"]
            priced += 1
    ext = sum(1 for r in leg_rows if r["whistle_bucket"] in ("HIGH", "LOW"))
    unk = sum(1 for r in leg_rows if r["whistle_bucket"] == "UNKNOWN")
    return {"schema_version": SCHEMA_TICKET, "mode": "shadow", "ticket_id": ticket_id, "platform": platform,
            "stake_usd": round(float(stake_usd), 2), "n_legs": len(leg_rows), "legs_by_game": per_game,
            "max_legs_one_crew": max(per_game.values()) if per_game else 0,
            "legs_extreme_crew": ext, "legs_unknown_crew": unk, "headwind_legs": len(head),
            "p_all_independent": round(p, 4) if priced == len(leg_rows) and leg_rows else None,
            "expected_misses": round(exp_miss, 3) if priced == len(leg_rows) and leg_rows else None,
            "warnings": warns, "blocks": blocks,
            "status": "BLOCK" if blocks else ("WARN" if warns else "PASS"),
            "crew_effect": "none", "stake_delta_usd": 0, "promoted": False}


def wave_lint(tickets: List[Dict[str, Any]], games: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """tickets: [{ticket_id, stake_usd, legs: [leg rows]}]; games: game_key -> game rule row."""
    total = sum(float(t["stake_usd"]) for t in tickets)
    by_game: Dict[str, float] = {}
    head_usd = 0.0
    refs: Dict[str, set] = {}
    for t in tickets:
        seen = {r.get("game_key") for r in t["legs"]}
        for g in seen:
            by_game[g] = by_game.get(g, 0.0) + float(t["stake_usd"])
        if any("W1_PTS_YES_LOW_WHISTLE" in r["watch_codes"] for r in t["legs"]):
            head_usd += float(t["stake_usd"])
    for k, g in games.items():
        for name in g.get("crew") or []:
            refs.setdefault((g.get("slate_date"), name), set()).add(k)
    warns: List[str] = []
    faults = sorted("DUP_REF_ON_SLATE:%s" % n for (d, n), ks in refs.items() if len(ks) > 1)
    shares = {g: round(v / total, 3) for g, v in by_game.items()} if total > 0 else {}
    for g, s in shares.items():
        if games.get(g, {}).get("whistle_bucket") in ("HIGH", "LOW") and s > MAX_EXTREME_GAME_WAVE_SHARE:
            warns.append("EXTREME_CREW_GAME_SHARE_GT_50PCT:%s" % g)
    if total > 0 and head_usd / total > MAX_HEADWIND_WAVE_SHARE:
        warns.append("HEADWIND_DOLLARS_GT_25PCT")
    return {"schema_version": SCHEMA_WAVE, "mode": "shadow", "tickets": len(tickets), "wave_usd": round(total, 2),
            "usd_by_game": {g: round(v, 2) for g, v in by_game.items()}, "share_by_game": shares,
            "headwind_usd": round(head_usd, 2), "warnings": warns, "faults": faults,
            "status": "FAULT" if faults else ("WARN" if warns else "PASS"), "promoted": False}


def pick_replacement(blocked: Dict[str, Any], candidates: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Rung switch: when the safer rung of a player is at its cap, take another player, never a tighter rung
    on the same player. Among other players, highest p_book first; the crew tie-break rank only orders
    candidates whose p_book is within half a cent."""
    pool = [c for c in candidates if c.get("player") != blocked.get("player") and c["decision"] == "INCLUDE"
            and c.get("p_book") is not None]
    if not pool:
        return None
    pool.sort(key=lambda c: (-round(c["p_book"] * 200) / 200.0, -c["tie_break_rank"], c.get("leg_key") or ""))
    return pool[0]
