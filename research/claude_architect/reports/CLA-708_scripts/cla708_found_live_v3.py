#!/usr/bin/env python3
"""CLA-708 shadow evidence gate v3 (``cla708.found_live.v3``). Research prototype.

Python port of ``stage_v3.jq`` (the jq stage is what actually ran in the CLA-708 session; this port was
NOT executed there because ``python3`` needed approval in that runner). ``test_cla708_found_live_v3.py``
asserts row-for-row equality with ``fixture_expected.jsonl`` (186 rows produced by the jq stage).

Changes from CLA-674 ``cla674.found_live.v2`` (evidence in the CLA-708 report):
  * Four decisions, not three: BLOCK > REPLACE > REQUOTE > PASS. Hard rules (G0, G0n, G2, G2p, G4n, G6,
    G7, GA, GS) always win. v2 let a G3/G10 REPLACE override a hard block, so an NFL in-play prop without a
    model row was "replaced" instead of blocked (CLA-674 prototype defect D1).
  * Freshness rules (G4 live ask > 60 s, pregame ask > 300 s, G5 booster payload > 30 min, G12 news) are
    REQUOTE actions: re-fetch, then re-run the gate. They are not blocks by themselves.
  * Start time precedence: Odds API commence > pool ``start_utc``; a Kalshi ``occurrence_datetime`` start is
    shifted by -3 h (CLA-649). In the 88 saved pools, 29 legs whose only start was the Kalshi occurrence time
    had in fact started 147-179 min before the pool was built while the pool said ``pregame``.
  * GSU (fail closed, CLA-704 START_UNVERIFIED): a start that is not from the Odds API and is within 3 h of
    ``t_place`` is a BLOCK. On the 88 pools this blocks 122 rows at build time (29 Kalshi-occurrence + 93
    null-source), exactly CLA-704's false-pregame set.
  * Phase is recomputed at ``t_place``; the flip is a note (PH).
  * GO: a prop whose own player is on a fresh ESPN Out/Doubtful run -> REPLACE (void insurance; 0 cases in
    the pools, 0 pregame cases on placed legs).
  * G12 stays a REQUOTE trigger, but the "news not absorbed -> REPLACE" branch of v2 is dropped: on placed
    NBA legs, legs whose last quote pre-dated the news hit at or above price (YES -0.9, NO +2.5 pp).
  * S708_1 is a ranking-only note (PROT floor placed while a teammate is on a fresh Out run): walk-forward
    dBrier +0.0006 (z 0.4) at contract level, so it never changes p; it orders such legs last on ties.
  * p_leg is always the mid (post-requote mid in production). Evidence never raises p.

stdlib only. No network I/O, no order path, no RFQ path.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = "cla708.found_live.v3"
CORE_SPORTS = ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]
PROP_CLASSES = {"PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"}
BOOSTER_CLASSES = {"TAIL_TOTAL_NO", "ALT_SPREAD_NO", "TEAM_TOTAL_NO"}
DELAYS_MIN = (0, 15, 30)          # shadow placement delays after pool build

BID_ONE_SIDED = 0.30              # CLA-637: mid = ask when bid < 0.30
LIVE_ASK_MAX_S = 60
PRE_ASK_MAX_S = 300
SHARP_GAME_MAX_MIN = 30
NEWS_REQUOTE_MIN = 20.01          # Kalshi lags ESPN 10-20 min (CLA-114)
TEAMMATE_NEWS_RANK_MIN = 1440.01
STEAM_BLOCK = -0.0399             # <= -4c (CLA-640)
PROT_YES_MIN_MID = 0.96           # CLA-276/296 research rule (note only)
KALSHI_OCCURRENCE_SHIFT_S = 10800 # CLA-649: Kalshi fallback start is 3 h late
MISSING_SHARP_AGE = 99999
UNVERIFIED_START_WINDOW_S = 10800 # CLA-704 START_UNVERIFIED: fail closed within 3 h of an unverified start


# ---------------------------------------------------------------- helpers (jq-compatible)
def jq_round(x: float) -> float:
    """jq ``round`` = C round(): half away from zero (Python round() is half-to-even)."""
    return float(math.floor(x + 0.5)) if x >= 0 else -float(math.floor(-x + 0.5))


def tsu(s: Optional[str]) -> Optional[int]:
    """Parse '2026-12-28T04:31:01-08:00', '...Z', '...+00:00' or 'YYYY-MM-DD HH:MM:SS' to Unix seconds.

    Same rule as the jq ``tsu``: the first 19 characters are read as UTC, then the +hh:mm/-hh:mm suffix
    (if any) is subtracted. A string with no offset is taken as UTC.
    """
    if s is None:
        return None
    base = datetime.strptime(s[0:10] + "T" + s[11:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    t = int(base.timestamp())
    if len(s) > 19 and s[19] in "+-":
        off = int(s[20:22]) * 3600 + int(s[23:25]) * 60
        t -= off * (-1 if s[19] == "-" else 1)
    return t


def todate(t: int) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def leg_class(leg: Dict[str, Any]) -> str:
    t = leg.get("leg_type") or ""
    s = leg.get("side")
    if t == "prot_yes_floor":
        return "PROT_FLOOR_YES"
    if "prop" in t:
        return "STD_PROP_YES" if s == "yes" else "PROP_CEILING_NO"
    if t == "spread_no":
        return "ALT_SPREAD_NO"
    if t in ("tail_total_no", "game_total_no"):
        return "TAIL_TOTAL_NO"
    if t == "team_total_no":
        return "TEAM_TOTAL_NO"
    if t in ("team_total_yes", "game_total_yes"):
        return "TOTAL_FLOOR_YES"
    if t == "spread_yes":
        return "SPREAD_YES"
    if t == "moneyline_yes":
        return "MONEYLINE_YES"
    return t.upper()


def leg_mid(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None:
        return None
    if bid is not None and bid >= BID_ONE_SIDED:
        return (ask + bid) / 2
    return ask


def start_of(leg: Dict[str, Any]):
    """Return (start_unix_or_None, start_source_label, raw_unshifted_start) with the CLA-708 precedence."""
    ss0 = leg.get("start_source") or "none"
    if ss0 == "odds_api_commence":
        sut, src = leg.get("start_utc"), "odds_api_commence"
    elif leg.get("sharp_commence_utc") is not None:
        sut, src = leg.get("sharp_commence_utc"), "odds_api_commence_sharp"
    else:
        sut = leg.get("start_utc")
        if sut is None:
            src = "none"
        elif "occurrence" in ss0:
            src = "kalshi_occurrence_minus3h"
        else:
            src = ss0          # "none" here means the start_source field was missing but start_utc exists
    raw = tsu(sut)
    s = raw
    if s is not None and src == "kalshi_occurrence_minus3h":
        s -= KALSHI_OCCURRENCE_SHIFT_S
    return s, src, raw


# ---------------------------------------------------------------- the gate
def evaluate_leg(leg: Dict[str, Any], generated_pt: str, delay_min: int) -> Dict[str, Any]:
    G = tsu(generated_pt)
    T = G + delay_min * 60
    c = leg_class(leg)
    sp = (leg.get("sport") or "").lower()
    S, ssrc, R = start_of(leg)
    a, b = leg.get("side_ask"), leg.get("side_bid")
    mid = leg_mid(a, b)
    if S is None:
        php = leg.get("phase") or "pregame"
    else:
        php = "live" if T >= S else "pregame"
    lv = php == "live"
    ip = c in PROP_CLASSES
    ib = c in BOOSTER_CLASSES
    nm = leg.get("model_p") is None
    ni = leg.get("injury_status") is None
    side = leg.get("side")
    news_age = leg.get("news_age_min")
    tm_age = leg.get("teammate_news_age_min")
    sharp_age = leg.get("sharp_age_min")
    steam = leg.get("steam60")

    hard: List[str] = []
    if sp not in CORE_SPORTS:
        hard.append("G0_sport_out_of_scope")
    if sp == "ncaab":
        hard.append("G0n_ncaab_not_on_live_tickets")
    if ip and side == "yes" and not (leg.get("series") or "").endswith("PROT"):
        hard.append("G2_yes_prop_not_prot")
    if ip and side == "yes" and leg.get("protected") is not True:
        hard.append("G2p_prot_flag_false")
    if lv and sp == "nfl":
        hard.append("G4n_nfl_in_play")
    if sp == "nhl" and not lv and leg.get("goalie_state") is not None and leg.get("goalie_state") != "FOUND_FRESH":
        hard.append("G6_goalie_not_confirmed")
    if steam is not None and steam < STEAM_BLOCK and leg.get("sharp_moved_same_way") is not True:
        hard.append("G7_steam_against")
    if a is None:
        hard.append("GA_no_ask")
    if S is None:
        hard.append("GS_start_unknown")
    # CLA-704: a non-Odds-API start can be ~3 h late, so fail closed when the unverified start is within 3 h
    if not ssrc.startswith("odds_api") and R is not None and (R - T) < UNVERIFIED_START_WINDOW_S:
        hard.append("GSU_start_unverified_near_tip")

    rep: List[str] = []
    if ip and not lv and nm and ni:
        rep.append("G3_injury_not_found")
    if ip and nm:
        rep.append("G10_model_missing_prop")
    if news_age is not None and news_age < NEWS_REQUOTE_MIN and leg.get("news_own_downgrade") is True:
        rep.append("G12_own_downgrade")
    if leg.get("news_own_downgrade") is True:
        rep.append("GO_own_player_listed_out")

    rq: List[str] = []
    if lv and delay_min * 60 > LIVE_ASK_MAX_S:
        rq.append("G4_live_ask_requote")
    if not lv and delay_min * 60 > PRE_ASK_MAX_S:
        rq.append("GQ_pregame_ask_requote")
    if ib and ((sharp_age if sharp_age is not None else MISSING_SHARP_AGE) + delay_min) > SHARP_GAME_MAX_MIN:
        rq.append("G5_booster_sharp_refetch")
    if news_age is not None and news_age < NEWS_REQUOTE_MIN:
        rq.append("G12_news_requote")

    notes: List[str] = []
    if c == "PROT_FLOOR_YES" and mid is not None and mid < PROT_YES_MIN_MID:
        notes.append("R96_prot_under_96c")
    if not ip and nm:
        notes.append("G10s_model_missing_nonprop")
    if steam is None:
        notes.append("G8_steam_not_evaluated")
    if sp == "nhl" and not lv and leg.get("goalie_state") is None:
        notes.append("G6x_goalie_input_missing")
    if leg.get("phase") is not None and leg.get("phase") != php:
        notes.append("PH_phase_flip_since_build")
    if ssrc != "odds_api_commence":
        notes.append("ST_start_source_" + ssrc)
    if c == "PROT_FLOOR_YES" and tm_age is not None and tm_age < TEAMMATE_NEWS_RANK_MIN:
        notes.append("S708_1_prot_after_teammate_out_rank_last")

    if hard:
        decision = "BLOCK"
    elif rep:
        decision = "REPLACE"
    elif rq:
        decision = "REQUOTE"
    else:
        decision = "PASS"

    if a is None:
        ask_state = "NOT_FOUND"
    elif (lv and delay_min > 1) or delay_min > 5:
        ask_state = "FOUND_STALE"
    else:
        ask_state = "FOUND_FRESH"
    if not ip:
        inj_state = "NA"
    elif ni and nm:
        inj_state = "NOT_FOUND"
    elif ni:
        inj_state = "FOUND_STALE"
    else:
        inj_state = "FOUND_FRESH"
    if not ib:
        sg_state = "NA"
    elif sharp_age is None:
        sg_state = "NOT_FOUND"
    elif sharp_age + delay_min > SHARP_GAME_MAX_MIN:
        sg_state = "FOUND_STALE"
    else:
        sg_state = "FOUND_FRESH"

    return {
        "schema": SCHEMA, "pool_generated_pt": generated_pt, "delay_min": delay_min, "t_place_utc": todate(T),
        "ticker": leg.get("ticker"), "side": side, "sport": sp, "cls": c, "game_key": leg.get("game_key"),
        "player": leg.get("player"), "series": leg.get("series"), "rung": leg.get("rung"),
        "phase_build": leg.get("phase"), "phase_place": php, "start_source": ssrc,
        "minutes_to_start": None if S is None else jq_round((S - T) / 60 * 10) / 10,
        "ask": a, "bid": b, "mid": mid, "model_p": leg.get("model_p"), "injury_status": leg.get("injury_status"),
        "evidence": {
            "ask": {"state": ask_state, "age_s": delay_min * 60, "source": "pool"},
            "bid": {"state": "NOT_FOUND" if b is None else ("FOUND_STALE" if b < BID_ONE_SIDED else "FOUND_FRESH")},
            "injury": {"state": inj_state, "source": None if ni else "model_file"},
            "model_p": {"state": "NOT_FOUND" if nm else "FOUND_FRESH"},
            "sharp_game": {"state": sg_state, "age_min": None if sharp_age is None else sharp_age + delay_min},
            "news": {"teammate_age_min": tm_age, "any_age_min": news_age,
                     "own_listed_out": leg.get("news_own_downgrade"), "source": leg.get("news_src")},
        },
        "blocks": hard, "replace_reasons": rep, "requote_reasons": rq, "notes": notes,
        "decision": decision, "p_leg": mid, "p_source": "mid", "graded": None,
    }


def evaluate_pool(pool: Dict[str, Any], delays: Iterable[int] = DELAYS_MIN) -> List[Dict[str, Any]]:
    """Same row order as the jq stage: for each leg, for each delay."""
    out: List[Dict[str, Any]] = []
    gp = pool["generated_pt"]
    for leg in pool.get("legs", []):
        for d in delays:
            out.append(evaluate_leg(leg, gp, d))
    return out


# ---------------------------------------------------------------- news enrichment (port of the pools_news join)
def player_self_key(ticker: str) -> tuple:
    parts = ticker.split("-")
    tok = parts[2]
    team = tok[0:3]
    rest = tok[3:]
    i = len(rest)
    while i > 0 and rest[i - 1].isdigit():
        i -= 1
    return team, rest[:i]


def enrich_pool_with_news(pool: Dict[str, Any], events: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Attach leak-free ESPN Out/Doubtful news ages to NBA prop legs.

    An event counts at build time G only if it was public (``e``) AND seen in our snapshot (``snap``) by G,
    is at most 24 h old and its run lasted to within 6 h of G. ``events`` rows follow
    ``CLA-646_scripts/nba_out_events.jsonl``.
    """
    G = tsu(pool["generated_pt"])
    by_team: Dict[str, List[dict]] = {}
    for e in events:
        by_team.setdefault(e["team"], []).append(e)
    legs = []
    for leg in pool.get("legs", []):
        if leg.get("sport") == "NBA" and ("prot" in (leg.get("leg_type") or "") or "prop" in (leg.get("leg_type") or "")):
            team, self_key = player_self_key(leg["ticker"])
            ev = [x for x in by_team.get(team, []) if x["e"] < G + 1 and x["snap"] < G + 1
                  and x["e"] > G - 86401 and x["run_end"] > G - 21601]
            tev = [x for x in ev if not self_key.startswith(x["key"])]
            own = [x for x in ev if self_key.startswith(x["key"])]
            leg = dict(leg)
            leg["teammate_news_age_min"] = jq_round((G - max(x["e"] for x in tev)) / 60) if tev else None
            leg["teammate_news_n"] = len(tev)
            leg["news_age_min"] = jq_round((G - max(x["e"] for x in ev)) / 60) if ev else None
            leg["news_own_downgrade"] = len(own) > 0
            leg["news_src"] = "espn_labels_cla646"
        legs.append(leg)
    return {"generated_pt": pool["generated_pt"], "legs": legs}


# ---------------------------------------------------------------- consumers
def ticket_check(ticket_request: Dict[str, Any], rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pre-bet audit summary for one ticket. G1 reads the ORDER REQUEST payload, never fill rows."""
    blocks = []
    if ticket_request.get("protected_picks") is not True:
        blocks.append("G1_pp_not_requested")
    dec = {}
    for r in rows:
        dec[r["decision"]] = dec.get(r["decision"], 0) + 1
    if any(r["decision"] == "BLOCK" for r in rows):
        blocks.append("LEG_BLOCK")
    if any(r["sport"] == "ncaab" for r in rows):
        blocks.append("G0n_ncaab_leg")
    return {
        "schema": SCHEMA + ".ticket", "label": ticket_request.get("label"),
        "n_legs": len(rows), "decisions": dec, "blocks": blocks,
        "needs_requote": [r["ticker"] for r in rows if r["decision"] == "REQUOTE"],
        "needs_replace": [r["ticker"] for r in rows if r["decision"] == "REPLACE"],
        "phase_flips": [r["ticker"] for r in rows if "PH_phase_flip_since_build" in r["notes"]],
        "start_source_notes": sorted({n for r in rows for n in r["notes"] if n.startswith("ST_")}),
        "ok_to_place": not blocks and dec.get("REPLACE", 0) == 0 and dec.get("REQUOTE", 0) == 0,
        "p_ticket_mid": _prod([r["p_leg"] for r in rows]),
    }


def _prod(xs: List[Optional[float]]) -> Optional[float]:
    p = 1.0
    for x in xs:
        if x is None:
            return None
        p *= x
    return p


def rank_key(r: Dict[str, Any]):
    """Higher p first; S708_1 legs last among equal p (ranking-only, never a p change)."""
    s708 = any(n.startswith("S708_1") for n in r["notes"])
    return (-(r["p_leg"] or 0.0), 1 if s708 else 0, r["ticker"])


def replacement_candidates(rows: List[Dict[str, Any]], replaced: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Same class, same sport, same rung, DIFFERENT player, decision PASS. Never a tighter rung (CLA-306)."""
    out = [r for r in rows if r["decision"] == "PASS" and r["cls"] == replaced["cls"]
           and r["sport"] == replaced["sport"] and r.get("rung") == replaced.get("rung")
           and r.get("player") and r.get("player") != replaced.get("player")]
    return sorted(out, key=rank_key)


def parlay_builder_view(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Legs the parlay builder may use: PASS, or REQUOTE with the re-fetch still owed. Never BLOCK/REPLACE."""
    return sorted([dict(r, needs_requote=(r["decision"] == "REQUOTE")) for r in rows
                   if r["decision"] in ("PASS", "REQUOTE") and r["sport"] != "ncaab"], key=rank_key)


def dabble16(rows: List[Dict[str, Any]], n: int = 16) -> List[Dict[str, Any]]:
    """Exactly 16 legs, one per player/game-line ticker, highest p_leg first. Raises if fewer than 16 qualify."""
    picked: List[Dict[str, Any]] = []
    seen_players = set()
    for r in sorted([r for r in rows if r["decision"] == "PASS" and r["sport"] in CORE_SPORTS
                     and r["sport"] != "ncaab"], key=rank_key):
        who = r.get("player") or r["ticker"]
        if who in seen_players:
            continue
        seen_players.add(who)
        picked.append(r)
        if len(picked) == n:
            return picked
    raise ValueError("only %d PASS legs qualify; a Dabble slip must have exactly %d" % (len(picked), n))


# ---------------------------------------------------------------- CLI
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-708 shadow evidence gate v3 (no network, no orders)")
    ap.add_argument("--pool", required=True, help="prewarm pool JSON (one object) or JSONL of pool objects")
    ap.add_argument("--events", help="optional nba_out_events.jsonl for the news enrichment")
    ap.add_argument("--delays", default="0,15,30")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    delays = [int(x) for x in a.delays.split(",")]
    events = []
    if a.events:
        with open(a.events) as fh:
            events = [json.loads(line) for line in fh if line.strip()]
    with open(a.pool) as fh:
        txt = fh.read()
    try:
        pools = [json.loads(txt)]
    except json.JSONDecodeError:
        pools = [json.loads(line) for line in txt.splitlines() if line.strip()]
    n = 0
    with open(a.out, "w") as out:
        for p in pools:
            if events:
                p = enrich_pool_with_news(p, events)
            for row in evaluate_pool(p, delays):
                out.write(json.dumps(row, sort_keys=True) + "\n")
                n += 1
    print("wrote %d rows to %s" % (n, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
