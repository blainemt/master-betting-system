"""CLA-702 placement-time leg gate v3 (`cla702.gate_leg.v3`): Python port of programs/stage_b_gate_v3.jq.

NOT EXECUTED in this runner (python3 was refused). The jq stage is the reference that did run:
fixtures/gate_expected.jsonl is its output on fixtures/gate_inputs.jsonl, and test_gate702.py
asserts this port reproduces it.

Research / spec only. No network calls, no orders, no RFQs, no database reads. The caller passes
quotes it already fetched with GET-only code. Nothing here is wired into the live placer.

Rule order (first rule that fires sets `action`):
  R0c  sport outside the core 6 (NBA, NFL, NHL, NCAAB, NCAAF, MLB) -> BLOCK_SPORT_NONCORE
  R0a  tip unknown or tip_source not espn/league                    -> HOLD_TIP
  R0   now >= tip                                                    -> BLOCK_LIVE
  R0n  NCAAB on a Kalshi ticket, or on Dabble unless include_ncaab   -> BLOCK_SPORT
  R11a Kalshi, standard (non-*PROT) player YES                       -> DROP_NOT_PROT
  R11b Kalshi, player NO ceiling (standard or *PROT)                 -> DROP_PLAYER_NO
  R10  placement quote older than 5 min                              -> HOLD_REQUOTE
  R9   screened leg and pool older than 120 min                      -> HOLD_RESCREEN
  R1a  width > 5c or bid < 30c -> HOLD_BOOK on the first look, DROP_BOOK once book_holds > 0
  R6   ESPN status stamp <= 20 min old and Kalshi mid not yet moved 2c -> HOLD_NEWS
  R7   fresh (<= 10 min) book move >= 4 pts, Kalshi mid not yet moved -> HOLD_SHARP
  R5   *PROT YES floor with ask < 96c                                -> DROP_PROT_BAND (switch player)
  R12  ask > 98c                                                     -> DROP_ASK_GT98
  R1b  qualifier < floor (qualifier = mid; NCAAB min(cal_p, mid) when ncaab_calp_cap) -> DROP_REQUOTE
  else KEEP (screened) or ADD_LATE (not in the screen)

Arithmetic is in integer cents exactly as the jq: ac = round(ask*100), bc = round(bid*100),
m2 = ac + bc (twice the mid, cents) and the floor test is q2 < 2*fc. jq round() rounds half away
from zero, so jround() is used everywhere the jq rounds (Python round() is banker's rounding).
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional

SCHEMA_LEG = "cla702.gate_leg.v3"
SCHEMA_TICKET = "cla702.gate_ticket.v3"
CORE6 = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
TIP_SOURCES_OK = ("espn", "league")
KALSHI_OK_CLASSES_PREFIX = ("prot_yes_floor", "total_", "spread_", "ml_")


# ---------------------------------------------------------------- jq semantics helpers
def jround(x: float) -> int:
    """jq round(): half away from zero."""
    return math.floor(x + 0.5) if x >= 0 else -math.floor(-x + 0.5)


def jtruthy(v: Any) -> bool:
    """jq truthiness: only null and false are false (0 and "" are true)."""
    return v is not None and v is not False


def jalt(v: Any, default: Any) -> Any:
    """jq `v // default`: default when v is null or false."""
    return v if jtruthy(v) else default


def r4(x: float) -> float:
    return jround(x * 10000) / 10000


def _abs(x: float) -> float:
    return 0 - x if x < 0 else x


# ---------------------------------------------------------------- leg class
def derive_leg_class(leg: str, market: Optional[str], prot_twin: Any = False) -> str:
    parts = leg.split(":")
    tk = parts[0]
    sd = jalt(parts[1] if len(parts) > 1 else None, "yes")
    se = tk.split("-")[0]
    mk = jalt(market, "")
    if "PROT" in se:
        k = "prot"
    elif mk.startswith("player_"):
        k = "player"
    elif mk == "total" or "TOTAL" in se:
        k = "total"
    elif mk == "spread" or "SPREAD" in se:
        k = "spread"
    elif mk == "moneyline" or "GAME" in se:
        k = "ml"
    else:
        k = "player"
    if k == "prot":
        return "prot_yes_floor" if sd == "yes" else "prot_no"
    if k == "player":
        if sd == "yes":
            return "prot_yes_floor" if jalt(prot_twin, False) else "player_yes_std"
        return "player_no"
    return k + "_" + sd


# ---------------------------------------------------------------- leg gate
def gate_leg(x: Dict[str, Any]) -> Dict[str, Any]:
    """One `cla702.gate_leg.v3` shadow row from one `cla702.gate_input.v1` row."""
    ac = jround(x["ask_place"] * 100)
    bc = jround(x["bid_place"] * 100)
    wc = ac - bc
    m2 = ac + bc
    fc = jround(jalt(x.get("floor"), 0.90) * 100)
    s2 = None if x.get("ask_screen") is None else jround(x["ask_screen"] * 100) + jround(x["bid_screen"] * 100)
    p2 = None if x.get("ask_prev") is None else jround(x["ask_prev"] * 100) + jround(x["bid_prev"] * 100)
    lc = derive_leg_class(x["leg"], x.get("market"), x.get("prot_twin"))
    sport = x.get("sport")
    cal_p = x.get("cal_p")
    if sport == "ncaab" and cal_p is not None and x.get("ncaab_calp_cap") is not False:
        q2 = min(cal_p * 200, m2)
    else:
        q2 = m2
    pa = (x["now"] - x["pool_t"]) / 60
    qa = (x["now"] - x["t_place"]) / 60
    vn = jalt(x.get("venue"), "kalshi")
    ban = (vn == "kalshi") or (vn == "dabble" and not jtruthy(jalt(x.get("include_ncaab"), False)))
    tip = x.get("tip")
    news = x.get("news_age_min")
    sharp = x.get("sharp_move_pts")
    sharp_age = x.get("sharp_update_age_min")

    if sport not in CORE6:
        act = ("BLOCK_SPORT_NONCORE", "R0c")
    elif tip is None or x.get("tip_source") not in TIP_SOURCES_OK:
        act = ("HOLD_TIP", "R0a")
    elif x["now"] >= tip:
        act = ("BLOCK_LIVE", "R0")
    elif ban and sport == "ncaab":
        act = ("BLOCK_SPORT", "R0n")
    elif vn == "kalshi" and lc == "player_yes_std":
        act = ("DROP_NOT_PROT", "R11a")
    elif vn == "kalshi" and lc in ("player_no", "prot_no"):
        act = ("DROP_PLAYER_NO", "R11b")
    elif qa > 5:
        act = ("HOLD_REQUOTE", "R10")
    elif jtruthy(x.get("screened")) and pa > 120:
        act = ("HOLD_RESCREEN", "R9")
    elif wc > 5 or bc < 30:
        act = ("DROP_BOOK", "R1a") if jalt(x.get("book_holds"), 0) > 0 else ("HOLD_BOOK", "R1a")
    elif news is not None and news <= 20 and p2 is not None and _abs(m2 - p2) < 4:
        act = ("HOLD_NEWS", "R6")
    elif (sharp is not None and sharp >= 4 and sharp_age is not None and sharp_age <= 10
          and p2 is not None and _abs(m2 - p2) < 4):
        act = ("HOLD_SHARP", "R7")
    elif lc == "prot_yes_floor" and ac < 96:
        act = ("DROP_PROT_BAND", "R5")
    elif ac > 98:
        act = ("DROP_ASK_GT98", "R12")
    elif q2 < 2 * fc:
        act = ("DROP_REQUOTE", "R1b")
    elif jtruthy(x.get("screened")):
        act = ("KEEP", "OK")
    else:
        act = ("ADD_LATE", "OK")

    fl: List[str] = []
    if s2 is not None and (m2 - s2) <= -4:
        fl.append("STEAM_AGAINST")
    if s2 is not None and (m2 - s2) >= 4 and s2 >= 180:
        fl.append("S645_1_UPSTEAM")
    if p2 is not None and x.get("t_prev") is not None and (m2 - p2) <= -4 and (x["t_place"] - x["t_prev"]) <= 4500:
        fl.append("S675_1_FRESH_DROP")
    if tip is not None and 43200 <= (tip - x["t_place"]) < 86400:
        fl.append("S675_2_OVERNIGHT")
    if cal_p is not None and (cal_p * 200 - m2) > 10:
        fl.append("MODEL_MINUS_MID_GT5C")
    if not jtruthy(x.get("screened")) and jtruthy(jalt(x.get("seen_at_screen"), False)):
        fl.append("S702_MOVED_IN")
    if 5 < wc <= 8:
        fl.append("PLACER_WIDE_ADMIT")
    if ac >= fc and m2 < 2 * fc:
        fl.append("PLACER_ASK_ONLY_ADMIT")

    return {
        "schema": SCHEMA_LEG, "leg": x["leg"], "sport": sport, "market": x.get("market"),
        "game": x.get("game"), "player": x.get("player"), "leg_class": lc, "venue": vn,
        "tip_ts": tip, "tip_source": x.get("tip_source"), "pool_t": x["pool_t"],
        "t_screen": x.get("t_screen"), "t_place": x["t_place"], "now": x["now"],
        "pool_age_min": jround(pa * 10) / 10, "quote_age_min": jround(qa * 100) / 100,
        "lead_min_place": None if tip is None else jround((tip - x["t_place"]) / 60),
        "ask_screen": x.get("ask_screen"), "bid_screen": x.get("bid_screen"),
        "mid_screen": None if s2 is None else r4(s2 / 200),
        "ask_place": x["ask_place"], "bid_place": x["bid_place"], "mid_place": r4(m2 / 200),
        "width_c": wc, "drift_c": None if s2 is None else (m2 - s2) / 2,
        "qual_place": r4(q2 / 200), "floor": fc / 100, "p_leg": r4(m2 / 200),
        "edge_exempt": False,
        "news_age_min": news, "sharp_move_pts": sharp, "sharp_update_age_min": sharp_age,
        "action": act[0], "rule": act[1], "flags": fl,
        "placeable_leg": act[0] in ("KEEP", "ADD_LATE"),
        "d": x.get("d"), "y": x.get("y"),
    }


# ---------------------------------------------------------------- helpers for assembly
def game_key(r: Dict[str, Any]) -> str:
    if r.get("game"):
        return str(r["game"])
    tk = r["leg"].split(":")[0].split("-")
    return tk[1] if len(tk) > 1 else tk[0]


def entity_key(r: Dict[str, Any]) -> str:
    """One ladder per (game, player); game markets use the ticker without its last rung token."""
    if r.get("player"):
        return game_key(r) + "|" + str(r["player"])
    tk = r["leg"].split(":")[0]
    return game_key(r) + "|" + tk.rsplit("-", 1)[0] + "|" + r["leg"].split(":")[-1]


def _blocking(r: Dict[str, Any]) -> bool:
    a = r["action"]
    return a.startswith("HOLD") or a.startswith("BLOCK")


# ---------------------------------------------------------------- Kalshi ticket
def assemble_kalshi_ticket(rows: List[Dict[str, Any]], exposure: Dict[str, int], cap_per_entity: int,
                           n_legs: int, *, stake_usd: float, ticket_tag: str = "",
                           intended: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Pick n_legs gate-passing legs. Per (game, player) entity take only the SAFEST rung
    (highest p_leg). If the entity is at its exposure cap, skip the entity (switch player);
    never fall back to a tighter rung of the same player. One leg per game unless n_legs exceeds
    the games available. NCAAB never. Protected Picks always on. Stake in dollars, required."""
    if stake_usd is None or not isinstance(stake_usd, (int, float)) or stake_usd <= 0:
        raise ValueError("stake_usd must be a positive dollar amount")
    ok = [r for r in rows if r.get("placeable_leg") and r.get("sport") != "ncaab"
          and r.get("venue") == "kalshi" and r.get("leg_class", "").startswith(KALSHI_OK_CLASSES_PREFIX)]
    best: Dict[str, Dict[str, Any]] = {}
    for r in ok:
        e = entity_key(r)
        if e not in best or r["p_leg"] > best[e]["p_leg"]:
            best[e] = r
    skipped_capped = sorted(e for e in best if exposure.get(e, 0) >= cap_per_entity)
    cands = sorted((r for e, r in best.items() if e not in skipped_capped), key=lambda r: (-r["p_leg"], r["leg"]))
    chosen: List[Dict[str, Any]] = []
    games = set()
    for r in cands:                      # pass 1: one leg per game
        if len(chosen) == n_legs:
            break
        if game_key(r) not in games:
            chosen.append(r)
            games.add(game_key(r))
    for r in cands:                      # pass 2: only if games run out
        if len(chosen) == n_legs:
            break
        if r not in chosen:
            chosen.append(r)
    chosen_entities = {entity_key(r) for r in chosen}
    if intended is None:
        intended_rows = [r for r in rows if entity_key(r) in chosen_entities]
    else:
        ids = set(intended)
        intended_rows = [r for r in rows if r["leg"] in ids]
    a_prod = math.prod(r["ask_place"] for r in chosen) if chosen else None
    sports = sorted({r["sport"] for r in chosen})
    return {
        "schema": SCHEMA_TICKET, "ticket_tag": ticket_tag, "venue": "kalshi",
        "protected_picks": True,
        "legs": [r["leg"] for r in chosen], "n_legs": len(chosen), "n_legs_requested": n_legs,
        "sports": sports, "split_sport": len(sports) > 1,
        "skipped_capped_entities": skipped_capped,
        "exp_miss": round(sum(1.0 - r["p_leg"] for r in chosen), 4),
        "p_all": math.prod(r["p_leg"] for r in chosen) if chosen else None,
        "ask_product": a_prod,
        "stake_usd": float(stake_usd),
        "any_hold_or_block": any(_blocking(r) for r in intended_rows),
        "placeable": len(chosen) == n_legs and not any(_blocking(r) for r in intended_rows),
    }


# ---------------------------------------------------------------- Dabble 16
def dabble_finalize(rows: List[Dict[str, Any]], n: int = 16, include_ncaab: bool = False) -> List[Dict[str, Any]]:
    """Exactly n (16) gate-passing legs, one per game where possible, ranked by p_leg.
    Raises rather than pads. Blaine places Dabble slips himself; this only builds the list."""
    ok = [r for r in rows if r.get("placeable_leg") and (include_ncaab or r.get("sport") != "ncaab")
          and r.get("sport") in CORE6]
    ok.sort(key=lambda r: (-r["p_leg"], r["leg"]))
    out: List[Dict[str, Any]] = []
    games = set()
    for r in ok:
        if game_key(r) in games:
            continue
        out.append(r)
        games.add(game_key(r))
        if len(out) == n:
            return out
    for r in ok:
        if r not in out:
            out.append(r)
            if len(out) == n:
                return out
    raise RuntimeError("fewer than %d clean legs; do not pad a Dabble slip" % n)
