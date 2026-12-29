"""CLA-620 shadow gate: NHL referee whistle x sharp steam x injury/goalie news x live state.

PROTOTYPE, NOT EXECUTED (python3 needed approval in the research runner; the jq programs in
README.md are the reference). Shadow only: it never shifts a probability, never vetoes, never
places, quotes or RFQs anything. It writes one row per leg evaluation with schema
cla620.nhl_whistle_live.leg.v1.

Inputs are plain dicts built from pool files, research/context/<date>.json, an Odds API 5M
snapshot and research/live_game/capture rows. No database access.
"""
from __future__ import annotations

import json
import math
import unicodedata
from datetime import datetime, timezone
from typing import Any, Mapping, Optional

SCHEMA = "cla620.nhl_whistle_live.leg.v1"
PEN_PER_60 = 6.33            # league penalty plays per regulation 60, 2026-27 (g620)
CREW_HI, CREW_LO = 1.0, -1.0
MIN_REF_GAMES = 25
CREW_MAX_AGE_H = 18.0
INDEX_MAX_AGE_D = 7
STEAM_MAX_AGE_MIN = 10.0
STEAM_PP = 2.0               # leg-probability points
NEWS_HOLD_MIN = 20.0
LIVE_MAX_AGE_S = 120.0
# norm_name already strips the typographic apostrophe in "Frederick L’Ecuyer"; aliases cover
# nickname-vs-legal-name splits between scoutingtherefs and the NHL API.
ALIASES = {"tjluxmore": "thomasjohnluxmore"}


def norm_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = "".join(ch for ch in s if ch.isalnum())
    return ALIASES.get(s, s)


def _age_hours(stamp: Optional[str], now: datetime) -> Optional[float]:
    if not stamp:
        return None
    t = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    return (now - t).total_seconds() / 3600.0


def crew_bucket(crew: Optional[Mapping[str, Any]], slate: str, now: datetime) -> tuple[str, list[str]]:
    reasons: list[str] = []
    if not crew or not crew.get("ref_names"):
        return "MISSING", ["no_pregame_crew"]
    if crew.get("ref_source") != "pregame":
        return "MISSING", ["postgame_identity"]
    if min(crew.get("ref_n", [0])) < MIN_REF_GAMES:
        return "MISSING", ["thin_ref_history"]
    if crew.get("snapshot_date", "9999") >= slate:
        return "STALE", ["snapshot_not_before_slate"]
    age = _age_hours(crew.get("fetched_at"), now)
    if age is None or age > CREW_MAX_AGE_H:
        return "STALE", ["crew_fetch_old"]
    if crew.get("index_age_days", 99) > INDEX_MAX_AGE_D:
        reasons.append("production_index_frozen")
    z = crew.get("z")
    if z is None:
        return "MISSING", reasons + ["unrated_name"]
    return ("HIGH" if z >= CREW_HI else "LOW" if z <= CREW_LO else "MID"), reasons


def direction(leg: Mapping[str, Any], more_whistle: bool) -> str:
    """More whistle means more goals: tailwind for YES Over / team-total YES, headwind for NO Over."""
    goals_up_helps = (leg["market"] in ("TOTAL", "TEAMTOTAL")) == (leg["side"] == "yes")
    if leg["market"] == "SPREAD":
        return "n/a"
    return "tailwind" if goals_up_helps == more_whistle else "headwind"


def live_penalty_z(state: Mapping[str, Any], pen_clock_s: list[int]) -> tuple[Optional[float], int]:
    el = 3600 - state["sec_remaining"]
    if state["period"] > 3 or el < 600:
        return None, 0
    n = sum(1 for s in pen_clock_s if s <= el)
    pp = sum(1 for s in pen_clock_s if el - 120 < s <= el)
    ex = PEN_PER_60 * el / 3600.0
    return (n - ex) / math.sqrt(ex), pp


def evaluate(leg: Mapping[str, Any], ctx: Mapping[str, Any], now: Optional[datetime] = None) -> dict:
    now = now or datetime.now(timezone.utc)
    reasons: list[str] = []
    action = "SHADOW_TAG_ONLY"
    mid = (leg["bid"] + leg["ask"]) / 2.0
    p_leg = min(leg.get("model_p", mid), mid)            # standing price anchor
    if leg["ask"] - leg["bid"] > 0.05:
        reasons.append("wide_quote")

    news = ctx.get("news") or {}
    if news.get("material_out_age_min") is not None and news["material_out_age_min"] < NEWS_HOLD_MIN:
        action, reasons = "HOLD_REQUOTE", reasons + ["injury_or_goalie_news_fresh"]

    steam = ctx.get("steam") or {}
    steam_fresh = steam.get("age_min") is not None and steam["age_min"] <= STEAM_MAX_AGE_MIN
    steam_pp = steam.get("pp_against")
    if not steam_fresh:
        reasons.append("steam_stale_or_missing")
    elif steam_pp is not None and steam_pp >= STEAM_PP and action != "HOLD_REQUOTE":
        action, reasons = "REQUOTE", reasons + ["steam_against"]

    bucket, why = crew_bucket(ctx.get("crew"), leg["slate"], now)
    reasons += why
    crew_dir = "neutral"
    if bucket in ("HIGH", "LOW"):
        crew_dir = direction(leg, bucket == "HIGH")

    live_tag, zp, pp = "PREGAME", None, 0
    state = ctx.get("live_state")
    if state is not None:
        if state.get("last_play_age_s", 1e9) > LIVE_MAX_AGE_S or state.get("score_mismatch"):
            live_tag = "LIVE_STALE"
        else:
            zp, pp = live_penalty_z(state, ctx.get("pen_clock_s", []))
            live_tag = ("LIVE_PP_ACTIVE" if pp else
                        "LIVE_WHISTLE_HIGH" if (zp or 0) >= 1 else
                        "LIVE_WHISTLE_LOW" if (zp or 0) <= -1 else "LIVE_NEUTRAL")
        reasons.append("live_leg_unmodeled")

    return {
        "schema": SCHEMA, "leg_id": leg["leg_id"], "ticker": leg["ticker"], "side": leg["side"],
        "sport": "NHL", "market": leg["market"], "leg_class": leg.get("leg_class", "tail_total"),
        "ts_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "kalshi_mid": round(mid, 4),
        "kalshi_ask": leg["ask"], "p_leg": round(p_leg, 4), "p_shift": 0.0,
        "crew_z": (ctx.get("crew") or {}).get("z"), "crew_bucket": bucket, "crew_direction": crew_dir,
        "steam_pp_against": steam_pp, "steam_fresh": steam_fresh,
        "open_to_now_mean_move": steam.get("mean_move_goals"),
        "live_pen_z": None if zp is None else round(zp, 3), "live_pp_active": pp,
        "live_tag": live_tag, "action": action, "reasons": reasons,
        "outcome": None, "pen_plays_actual": None, "miss_cause": None,
    }


if __name__ == "__main__":
    demo_leg = {"leg_id": "x1", "ticker": "KXNHLTOTAL-26DEC09DETNJ-10", "side": "no", "market": "TOTAL",
                "bid": 0.92, "ask": 0.94, "slate": "2026-12-09"}
    demo_ctx = {"crew": {"ref_names": ["Carter Sandlak", "Furman South"], "ref_source": "pregame",
                         "ref_n": [60, 80], "snapshot_date": "2026-12-08",
                         "fetched_at": "2026-12-09T18:05:00Z", "index_age_days": 1, "z": 1.2},
                "steam": {"age_min": 4, "pp_against": 0.5, "mean_move_goals": 0.05}}
    print(json.dumps(evaluate(demo_leg, demo_ctx, datetime(2026, 12, 9, 22, tzinfo=timezone.utc))))
