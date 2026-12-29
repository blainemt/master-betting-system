#!/usr/bin/env python3
"""CLA-387 BUM leg-selection rules: per-leg shadow tag and ticket lint.

Research prototype only. Nothing here changes a leg's probability, rank, rung,
stake or inclusion. The BUM tag is a log field (weight 0).

Schemas
  cla387.bum.leg_tag.v1   one row per MLB leg considered (tag_leg)
  cla387.bum.lint.v1      one row per candidate ticket (lint_ticket)
"""
from __future__ import annotations

TERCILE = 0.4307          # normal tercile cut on bum_z
EXT = 1.0                 # |bum_z| >= 1 -> extreme
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
KALSHI_NO_LIVE_SPORTS = {"NCAAB"}   # standing order: no CBB legs on live Kalshi tickets
KALSHI_MLB_ALLOWED_PREFIXES = ("KXMLBTOTAL", "KXMLBTEAMTOTAL", "KXMLBSPREAD", "KXMLBGAME")
PLAYER_MARKETS = {"pitcher_k", "pitcher_outs", "pitcher_bb", "hits_allowed", "batter_prop"}


def bum_tier(ump: dict | None) -> tuple[str, float | None]:
    """Accuracy tier from the stage-C umpire row (CLA-289 schema cla289.bum.game.v1).

    U0 no assignment; U1 unrated/unqualified; L low accuracy; M; H high accuracy.
    """
    if not ump or ump.get("hp_id") is None:
        return "U0", None
    z = ump.get("bum_z")
    if z is None or not ump.get("qualified"):
        return "U1", None
    if z <= -TERCILE:
        return "L", z
    if z >= TERCILE:
        return "H", z
    return "M", z


def _ext(tier: str, z: float | None) -> str | None:
    if z is None:
        return None
    if tier == "L" and z <= -EXT:
        return "L1"
    if tier == "H" and z >= EXT:
        return "H1"
    return None


def tag_leg(leg: dict, ump: dict | None, built_utc: str | None) -> dict:
    """Return the shadow tag. p_leg is always the mid; shift, stake delta and gate are constant."""
    tier, z = bum_tier(ump)
    flags = []
    if tier == "U0":
        flags.append("NO_ASSIGNMENT")
    elif tier == "U1":
        flags.append("UNQUALIFIED_UMP")
    ump = ump or {}
    seen = ump.get("first_seen_utc")
    fp = leg.get("first_pitch_utc")
    public = (seen < fp) if (seen and fp) else None
    if ump.get("assign_src") == "final_backfill":
        flags.append("BACKFILL_ASSIGNMENT")
    if built_utc is None:
        flags.append("NO_CLOCK")
    late = bool(built_utc and fp and built_utc >= fp)
    if late:
        flags.append("TAG_AFTER_FIRST_PITCH")
    return {
        "schema": "cla387.bum.leg_tag.v1",
        "mode": "shadow",
        "leg_key": leg.get("leg_key"),
        "venue": leg.get("venue"),
        "sport": leg.get("sport", "MLB"),
        "slate_date": leg.get("slate_date"),
        "game_pk": leg.get("game_pk"),
        "market": leg.get("market"),
        "side": leg.get("side"),
        "rung": leg.get("rung"),
        "player_id": leg.get("player_id"),
        "mid": leg.get("mid"),
        "ask": leg.get("ask"),
        "ump_id": ump.get("hp_id"),
        "ump_name": ump.get("hp"),
        "bum_shrunk": ump.get("bum_shrunk"),
        "bum_z": z,
        "csae_z": ump.get("csae_z") if tier in ("L", "M", "H") else None,
        "bum_tier": tier,
        "bum_ext": _ext(tier, z),
        "assignment_public_prebet": public,
        "tag_built_utc": built_utc,
        "flags": flags,
        "p_leg": leg.get("mid"),
        "p_shift": 0.0,
        "stake_delta_usd": 0.0,
        "rank_weight": 0.0,
        "action": "log",
        "gate_effect": "none",
        "outcome": None,
    }


def _is_player_prop(l: dict) -> bool:
    return l.get("market") in PLAYER_MARKETS


def lint_ticket(t: dict) -> dict:
    """Lint one candidate ticket. Returns verdict BLOCK / WARN / PASS with codes.

    Ticket fields: ticket_id, venue ('kalshi'|'dabble'), live (bool), legs[], tags{leg_key: tag},
    cap_events[] (optional: {player_id, capped_rung}).
    Leg fields: leg_key, sport, market, side, rung, player_id, ticker, prot, mid, p_leg, ump_action.
    """
    block, warn, info = [], [], []
    legs = t.get("legs", [])
    tags = t.get("tags", {})
    venue = t.get("venue")
    if venue == "dabble" and len(legs) != 16:
        block.append("BUM387_DABBLE_LEGS_NE_16")
    seen_players = {}
    capped = {(c.get("player_id"), c.get("market")): c.get("capped_rung") for c in t.get("cap_events", [])}
    for l in legs:
        sp = l.get("sport")
        if sp not in CORE:
            block.append("BUM387_NON_CORE_SPORT")
        if venue == "kalshi" and t.get("live") and sp in KALSHI_NO_LIVE_SPORTS:
            block.append("BUM387_NCAAB_ON_LIVE_KALSHI")
        if l.get("ump_action") not in (None, "none", "log"):
            block.append("BUM387_UMP_GATE")
        if l.get("p_leg") is not None and l.get("mid") is not None and abs(l["p_leg"] - l["mid"]) > 1e-9:
            block.append("BUM387_PROB_SHIFT")
        if l.get("rank_uses_bum"):
            block.append("BUM387_RANK_USES_BUM")
        if venue == "kalshi":
            tk = l.get("ticker") or ""
            if sp == "MLB" and _is_player_prop(l) and not tk.startswith(KALSHI_MLB_ALLOWED_PREFIXES):
                block.append("BUM387_NO_KALSHI_K_SERIES")
            if _is_player_prop(l) and l.get("side") == "yes" and not l.get("prot"):
                block.append("BUM387_PLAIN_YES")
            if _is_player_prop(l) and l.get("side") == "no":
                block.append("BUM387_PLAYER_NO_CEILING")
        key = (l.get("player_id"), l.get("market"))
        if l.get("player_id") is not None:
            if key in seen_players:
                block.append("BUM387_NESTED_RUNG")
            seen_players[key] = l.get("rung")
            cr = capped.get(key)
            if cr is not None and l.get("rung") is not None and l["rung"] > cr:
                block.append("BUM387_TIGHTER_RUNG_AFTER_CAP")
        if sp == "MLB":
            tg = tags.get(l.get("leg_key"))
            if tg is None:
                warn.append("BUM387_TAG_MISSING")
            else:
                if "TAG_AFTER_FIRST_PITCH" in tg.get("flags", []):
                    warn.append("BUM387_TAG_LATE")
                if tg.get("bum_ext") == "L1":
                    info.append("BUM387_INFO_L1")
                if tg.get("bum_tier") == "U0":
                    info.append("BUM387_INFO_UNASSIGNED")
    dedup = lambda xs: sorted(set(xs))
    block, warn, info = dedup(block), dedup(warn), dedup(info)
    verdict = "BLOCK" if block else ("WARN" if warn else "PASS")
    return {"schema": "cla387.bum.lint.v1", "ticket_id": t.get("ticket_id"), "verdict": verdict,
            "block": block, "warn": warn, "info": info}
