"""CLA-384 leg-selection rules prototype (research / shadow only).

NOT EXECUTED in the CLA-384 session: every python3 form was refused there.
The logic mirrors the jq stages S1 (leg admission) and S2/T7 (ticket builder)
in README.md, which did run. Port check before use:
    python3 -I cla384_leg_rules.py legs  <pool_seed.jsonl>  > s1.jsonl
    diff against s1_shadow_legs_2026-12-27.jsonl (compare parsed JSON)

Safety: no network, no credentials, no database, no order or RFQ code.
Stdlib only.
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict

LIVE_SPORTS = {"nba", "nfl", "nhl", "ncaaf", "mlb"}  # NCAAB = research only
BAND_LO = 0.85          # V3: mid below this is not a combo leg
PRICE_WASTE = 0.98      # V4: ask at or above this is multiplier waste
PROT_FLOOR = 0.96       # V5: *PROT YES twin ask must be >= 0.96
MAX_WIDTH_C = 5         # V2: quote wider than 5c (or missing) is vetoed
GAME_CAP = 5            # C2: legs per game per ticket
GAME_SHARE_CAP = 0.25   # C2b: max share of ticket legs from one game
WAVE_PLAYER_CAP = 2     # C3: tickets per wave that may carry one player


def _half_away(x: float) -> int:
    """jq round: half away from zero (not Python banker's rounding)."""
    return int(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def thr_of(ticker: str) -> float:
    return float(ticker.split("-")[-1])


def admit_legs(rows: list[dict]) -> list[dict]:
    """S1: per-leg vetoes. rows = CLA-286 seed rows (cla286.niche_repo.leg.v1)."""
    for r in rows:
        r["_thr"] = thr_of(r["ticker"])
    # safest eligible rung per (player, family): highest NO threshold, lowest YES threshold
    no_pool = defaultdict(list)
    yes_pool = defaultdict(list)
    for r in rows:
        if r["class5"] == "NO_PROP" and r["tight_quote"] and r["ask"] < PRICE_WASTE and r["mid"] >= BAND_LO:
            no_pool[(r["player"], r["family"])].append(r)
        if r["class5"] == "YES_PROP" and r["tight_quote"] and PROT_FLOOR <= r["ask"] < PRICE_WASTE:
            yes_pool[(r["player"], r["family"])].append(r)
    no_eli = {max(v, key=lambda x: x["_thr"])["leg_id"] for v in no_pool.values()}
    yes_eli = {min(v, key=lambda x: x["_thr"])["leg_id"] for v in yes_pool.values()}
    out = []
    for r in rows:
        v = []
        if r.get("LIVE_EXCLUDED_SPORT") or r["sport"] not in LIVE_SPORTS:
            v.append("V1_SPORT")
        if not r["tight_quote"]:
            v.append("V2_WIDE")
        if r["mid"] < BAND_LO:
            v.append("V3_BAND_LOW")
        if r["ask"] >= PRICE_WASTE:
            v.append("V4_PRICE98")
        if r["class5"] == "YES_PROP" and r["ask"] < PROT_FLOOR:
            v.append("V5_PROT_SUB96")
        if (r["class5"] == "NO_PROP" and r["tight_quote"] and r["ask"] < PRICE_WASTE
                and r["mid"] >= BAND_LO and r["leg_id"] not in no_eli):
            v.append("V6_TIGHTER_RUNG")
        if (r["class5"] == "YES_PROP" and r["tight_quote"] and PROT_FLOOR <= r["ask"] < PRICE_WASTE
                and r["leg_id"] not in yes_eli):
            v.append("V6_TIGHTER_RUNG")
        role = {"YES_PROP": "PROT_FLOOR", "NO_PROP": "NO_CEIL"}.get(r["class5"], "LINE")
        out.append({
            "schema": "cla384.leg_rules.leg.v1", "shadow_only": True,
            "asof_date": r.get("asof_date"), "leg_id": r["leg_id"], "ticker": r["ticker"],
            "side": r["side"], "sport": r["sport"], "family": r["family"], "player": r.get("player"),
            "game_id": r["game_id"], "class5": r["class5"], "rung_thr": r["_thr"],
            "ask": r["ask"], "bid": r.get("bid"), "mid": r["mid"], "width_c": r.get("width_c"),
            "hours_to_start": _half_away(((r["tip"] - r["quote_t"]) / 360)) / 10,
            "p_leg": r["mid"] if r["tight_quote"] else None,
            "band": ("B98" if r["mid"] >= 0.98 else "B95_97" if r["mid"] >= 0.95
                     else "B85_95" if r["mid"] >= BAND_LO else "BLOW"),
            "role": role, "needs_prot_twin": r["class5"] == "YES_PROP",
            "veto": v, "admit": not v,
            "model_gap_display": r.get("model_gap"),
            "new_category_display": r.get("NEW_CATEGORY"), "result": None,
        })
    return out


def eff(leg: dict) -> float:
    """Spread efficiency ln(mid)/ln(ask); 1.0 = paying the mid; lower is better."""
    return math.log(leg["mid"]) / math.log(leg["ask"])


def build_ticket(admitted: list[dict], target_ask_mult: float, ranker: str = "eff",
                 wave_use: dict | None = None) -> dict:
    """T7/S2 greedy builder. Anchors (PROT floors) first, then other admitted legs.
    Stops once the product of asks reaches the target multiplier.
    Never relaxes a veto to reach the target."""
    wave_use = wave_use if wave_use is not None else {}
    key = (lambda l: (eff(l), -l["mid"])) if ranker == "eff" else (lambda l: -l["mid"])
    anchors = sorted([l for l in admitted if l["role"] == "PROT_FLOOR"], key=key)
    rest = sorted([l for l in admitted if l["role"] != "PROT_FLOOR"], key=key)
    legs, la, lm, per_game, players = [], 0.0, 0.0, defaultdict(int), set()
    for l in anchors + rest:
        if la >= math.log(target_ask_mult):
            break
        if per_game[l["game_id"]] >= GAME_CAP or l["player"] in players:
            continue
        if wave_use.get(l["player"], 0) >= WAVE_PLAYER_CAP:
            continue
        legs.append(l)
        la += -math.log(l["ask"])
        lm += -math.log(l["mid"])
        per_game[l["game_id"]] += 1
        players.add(l["player"])
    reached = la >= math.log(target_ask_mult)
    share = max(per_game.values()) / len(legs) if legs else None
    return {
        "schema": "cla384.leg_rules.ticket.v1", "shadow_only": True,
        "ask_mult_target": target_ask_mult, "reached": reached,
        "share_ok": share is not None and share <= GAME_SHARE_CAP,
        "legs": [l["leg_id"] for l in legs], "n_legs": len(legs),
        "ask_mult": math.exp(la), "p_win_mid": math.exp(-lm),
        "value_per_usd_at_ask_product": math.exp(la - lm),
        "exp_miss_mid": sum(1 - l["mid"] for l in legs),
    }


def dabble16(legs: list[dict], max_per_game: int = 4, p_floor: float = 0.70) -> dict | None:
    """Dabble: exactly 16 legs, ranked by engine p (or tight mid), one per player.
    Returns None if 16 legs at p >= p_floor cannot be found (do not pad)."""
    pick, players, per_game = [], set(), defaultdict(int)
    for l in sorted(legs, key=lambda x: -x["p"]):
        if l["p"] < p_floor or l["player"] in players or per_game[l["game_id"]] >= max_per_game:
            continue
        pick.append(l)
        players.add(l["player"])
        per_game[l["game_id"]] += 1
        if len(pick) == 16:
            break
    if len(pick) != 16:
        return None
    return {"schema": "cla384.dabble16.v1", "shadow_only": True,
            "legs": [l["key"] for l in pick],
            "exp_hits": sum(l["p"] for l in pick),
            "p_16_of_16": math.prod(l["p"] for l in pick)}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "legs":
        with open(sys.argv[2]) as fh:
            rows = [json.loads(x) for x in fh if x.strip()]
        for o in admit_legs(rows):
            print(json.dumps(o, separators=(",", ":")))
    else:
        print("usage: cla384_leg_rules.py legs <seed.jsonl>", file=sys.stderr)
        sys.exit(2)
