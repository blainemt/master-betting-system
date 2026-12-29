#!/usr/bin/env python3
"""CLA-674 shadow evidence gate v2 (``cla674.found_live.v2``). Research prototype, NOT EXECUTED.

Follow-through on CLA-650 ``cla650.found_live.v1``. Changes vs v1 (evidence in the CLA-674 report):
  * S650-1 (shallow quote history) retired: one-game artefact, walk-forward dBrier -0.00026 (z -0.03).
  * Injury NOT_FOUND is judged against the MODEL FILE player row (plus any official report row),
    never against ESPN tracker labels (that source would flag 24.5% of legs with no accuracy gain).
  * Hard blocks G3/G4/G10 are void/audit insurance, not accuracy filters (blocked legs hit at or
    above price). Player-prop blocks therefore REPLACE (switch player), never tighten the rung.
  * G10 (missing model_p) is split: player props stay BLOCK/REPLACE; non-prop classes become
    NOT_EVALUATED with p = mid (shadow only, needs Blaine's sign-off before any live use).
  * Phase is recomputed at placement time; ``phase_build`` vs ``phase_place`` flip is logged.
  * Injury news inside the Kalshi lag window (20 min, CLA-114) forces a REQUOTE; the leg is priced
    at the post-news mid (CLA-645), and blocked if the player himself was downgraded and the mid has
    not moved (news not absorbed).
  * Sharp age is our own fetch age of the Odds API payload (bookmaker last_update is a poll stamp,
    CLA-646), with per-use maxima.

stdlib only. No network I/O, no order path, no RFQ path. Inputs are plain dicts.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

FOUND_FRESH, FOUND_STALE, NOT_FOUND = "FOUND_FRESH", "FOUND_STALE", "NOT_FOUND"
PROP_CLASSES = {"PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"}
BOOSTER_CLASSES = {"TAIL_TOTAL_NO", "ALT_SPREAD_NO"}
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# thresholds (seconds unless noted)
ASK_FRESH_PRE_S = 300          # pregame orderbook GET age
ASK_FRESH_LIVE_S = 60          # in-play orderbook GET age
SHARP_GAME_FRESH_MIN = 30      # booster consensus total, our fetch age
SHARP_PROP_FRESH_MIN = 60
SHARP_PROP_MAX_MIN = 720       # current prewarm acceptance; STALE above 60
NEWS_LAG_MIN = 20              # Kalshi lags ESPN 10-20 min (CLA-114)
NEWS_ABSORB_MOVE = 0.03        # mid must have moved >= 3c against after own-player downgrade
STEAM_BLOCK = -0.04            # CLA-640
BID_ONE_SIDED = 0.30           # CLA-637
PROT_YES_MIN_MID = 0.96        # CLA-276/296 (*PROT YES under 96c fails)


def _age_s(t_place: datetime, ts: Optional[str]) -> Optional[float]:
    if not ts:
        return None
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return (t_place - t).total_seconds()


def evidence(leg: Dict[str, Any], t_place: datetime, book: Optional[dict], model_row: Optional[dict],
             report_row: Optional[dict], sharp: Optional[dict]) -> Dict[str, dict]:
    ev: Dict[str, dict] = {}
    live = leg.get("phase_place") == "live"
    # ask / bid from a fresh orderbook GET at t_place (the G8 fallback is now mandatory)
    if book and book.get("ask") is not None:
        a = _age_s(t_place, book.get("fetched_utc"))
        lim = ASK_FRESH_LIVE_S if live else ASK_FRESH_PRE_S
        ev["ask"] = {"state": FOUND_FRESH if a is not None and a <= lim else FOUND_STALE, "age_s": a, "source": "orderbook_get"}
    else:
        ev["ask"] = {"state": NOT_FOUND, "age_s": None, "source": None}
    bid = (book or {}).get("bid")
    ev["bid"] = {"state": NOT_FOUND if not bid else (FOUND_FRESH if bid >= BID_ONE_SIDED else FOUND_STALE), "age_s": None, "source": "orderbook_get"}
    # injury: model-file player row OR official report row; ESPN tracker label is NOT a source
    if leg.get("cls") in PROP_CLASSES:
        if model_row is None and report_row is None:
            ev["injury"] = {"state": NOT_FOUND, "age_s": None, "source": None}
        else:
            src = "report" if report_row else "model_file"
            a = _age_s(t_place, (report_row or model_row or {}).get("reported_utc"))
            ev["injury"] = {"state": FOUND_FRESH if a is not None and a <= 7200 else FOUND_STALE, "age_s": a, "source": src}
    # sharp game payload: our fetch age (bookmaker last_update is a poll stamp)
    if leg.get("cls") in BOOSTER_CLASSES:
        if not sharp:
            ev["sharp_game"] = {"state": NOT_FOUND, "age_s": None, "source": None}
        else:
            a = _age_s(t_place, sharp.get("fetched_utc"))
            ev["sharp_game"] = {"state": FOUND_FRESH if a is not None and a <= SHARP_GAME_FRESH_MIN * 60 else FOUND_STALE, "age_s": a, "source": "odds_api_fetch"}
    ev["model_p"] = {"state": FOUND_FRESH if leg.get("model_p") is not None else NOT_FOUND, "age_s": None, "source": "pool"}
    return ev


def decide(leg: Dict[str, Any], ticket: Dict[str, Any], t_place: datetime, ev: Dict[str, dict],
           news: Optional[dict], book_after: Optional[dict]) -> Dict[str, Any]:
    blocks: List[str] = []
    notes: List[str] = []
    action = "PASS"
    cls = leg.get("cls")
    is_prop = cls in PROP_CLASSES
    live = leg.get("phase_place") == "live"
    mid = leg.get("mid")
    if leg.get("sport") not in CORE_SPORTS:
        blocks.append("G0_sport_out_of_scope")
    if ticket.get("protected_picks_request") is not True:       # read the REQUEST payload, not fill rows
        blocks.append("G1_pp_not_requested")
    if is_prop and leg.get("side") == "yes" and not str(leg.get("series", "")).endswith("PROT"):
        blocks.append("G2_yes_prop_not_prot")
    if cls == "PROT_FLOOR_YES" and mid is not None and mid < PROT_YES_MIN_MID:
        notes.append("R96_prot_under_96c")                       # existing research rule, unchanged
    if is_prop and not live and ev.get("injury", {}).get("state") == NOT_FOUND:
        blocks.append("G3_injury_not_found"); action = "REPLACE"
    if live and ev["ask"]["state"] != FOUND_FRESH:
        blocks.append("G4_live_ask_not_fresh")
    if live and leg.get("sport") == "nfl":
        blocks.append("G4n_nfl_in_play")                         # CLA-641 / CLA-650 / CLA-674 6.
    if cls in BOOSTER_CLASSES and ev.get("sharp_game", {}).get("state") != FOUND_FRESH:
        blocks.append("G5_booster_sharp_not_fresh")
    if leg.get("sport") == "nhl" and not live and leg.get("goalie_state") != FOUND_FRESH:
        blocks.append("G6_goalie")
    s60 = leg.get("steam60")
    if s60 is not None and s60 <= STEAM_BLOCK and not leg.get("sharp_moved_same_way"):
        blocks.append("G7_steam_against")
    if s60 is None:
        notes.append("G8_steam_not_evaluated")
    if ev["model_p"]["state"] == NOT_FOUND:
        if is_prop:
            blocks.append("G10_model_missing_prop"); action = "REPLACE"
        else:
            notes.append("G10s_model_missing_nonprop_shadow")    # v2 change: not a block in shadow
    # G12 news inside the Kalshi lag window -> re-quote, price at post-news mid
    p_leg = mid
    if news and news.get("age_min") is not None and news["age_min"] <= NEWS_LAG_MIN:
        notes.append("G12_requote_news")
        if book_after and book_after.get("mid") is not None:
            moved = book_after["mid"] - (mid or book_after["mid"])
            p_leg = book_after["mid"]
            if news.get("own_player_downgrade") and moved > -NEWS_ABSORB_MOVE:
                blocks.append("G12_news_not_absorbed"); action = "REPLACE" if is_prop else action
        else:
            blocks.append("G12_requote_failed")
    if leg.get("phase_build") and leg.get("phase_build") != leg.get("phase_place"):
        notes.append("PH_phase_flip_since_build")
    if blocks and action == "PASS":
        action = "BLOCK"
    return {"blocks": blocks, "notes": notes, "decision": action, "p_leg": p_leg, "p_source": "mid_post_requote" if "G12_requote_news" in notes else "mid"}


def shadow_row(run_id: str, leg: dict, ticket: dict, t_place: datetime, ev: dict, dec: dict) -> str:
    row = {
        "schema": "cla674.found_live.v2", "run_id": run_id, "t_place_utc": t_place.isoformat(),
        "ticket_label": ticket.get("label"), "ticker": leg.get("ticker"), "side": leg.get("side"),
        "sport": leg.get("sport"), "cls": leg.get("cls"), "game_key": leg.get("game_key"), "player": leg.get("player"),
        "phase_build": leg.get("phase_build"), "phase_place": leg.get("phase_place"),
        "minutes_to_start": leg.get("minutes_to_start"), "start_source": leg.get("start_source"),
        "mid": leg.get("mid"), "ask": leg.get("ask"), "bid": leg.get("bid"),
        "evidence": ev, "steam60": leg.get("steam60"),
        "blocks": dec["blocks"], "notes": dec["notes"], "decision": dec["decision"],
        "replacement_for": leg.get("replacement_for"), "p_leg": dec["p_leg"], "p_source": dec["p_source"],
        "graded": None,
    }
    return json.dumps(row, sort_keys=True)


if __name__ == "__main__":
    now = datetime(2026, 12, 28, 23, 0, tzinfo=timezone.utc)
    tk = {"label": "TEST", "protected_picks_request": True}
    # case 1: NO_MODEL_P *PROT prop, no model row, no report row -> REPLACE (G3 + G10 prop)
    l1 = {"ticker": "KXNBAPTSPROT-X", "side": "yes", "sport": "nba", "cls": "PROT_FLOOR_YES", "series": "KXNBAPTSPROT",
          "mid": 0.965, "model_p": None, "phase_build": "pregame", "phase_place": "pregame", "steam60": None}
    e1 = evidence(l1, now, {"ask": 0.97, "bid": 0.95, "fetched_utc": "2026-12-28T22:59:00+00:00"}, None, None, None)
    d1 = decide(l1, tk, now, e1, None, None)
    assert d1["decision"] == "REPLACE" and "G3_injury_not_found" in d1["blocks"], d1
    # case 2: NHL tail-total NO booster with no model_p, fresh sharp payload -> not blocked by G10 in v2
    l2 = {"ticker": "KXNHLTOTAL-X", "side": "no", "sport": "nhl", "cls": "TAIL_TOTAL_NO", "mid": 0.92, "model_p": None,
          "phase_build": "pregame", "phase_place": "pregame", "goalie_state": FOUND_FRESH, "steam60": 0.0}
    e2 = evidence(l2, now, {"ask": 0.93, "bid": 0.91, "fetched_utc": "2026-12-28T22:59:30+00:00"}, None, None,
                  {"fetched_utc": "2026-12-28T22:45:00+00:00"})
    d2 = decide(l2, tk, now, e2, None, None)
    assert d2["decision"] == "PASS" and "G10s_model_missing_nonprop_shadow" in d2["notes"], d2
    # case 3: own-player downgrade 8 min ago, mid unmoved -> REPLACE (news not absorbed)
    l3 = dict(l1, model_p=0.97)
    e3 = evidence(l3, now, {"ask": 0.97, "bid": 0.95, "fetched_utc": "2026-12-28T22:59:50+00:00"}, {"reported_utc": "2026-12-28T22:00:00+00:00"}, None, None)
    d3 = decide(l3, tk, now, e3, {"age_min": 8, "own_player_downgrade": True}, {"mid": 0.96})
    assert d3["decision"] == "REPLACE" and "G12_news_not_absorbed" in d3["blocks"], d3
    print("ok")
