"""CLA-650 shadow prototype: FOUND x FRESH evidence gate (schema cla650.found_live.v1).

Research only. NOT EXECUTED in the authoring session (python3 needed approval in the
parallel-worker runner). Stdlib only, no network I/O, no order path, no RFQ path.
Leg probability is always the mid: evidence state never changes p (CLA-650 section 7).

Usage (shadow): rows = [gate_leg(leg, t_place, ctx) for leg in pool_legs]
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Optional

FOUND_FRESH, FOUND_STALE, NOT_FOUND = "FOUND_FRESH", "FOUND_STALE", "NOT_FOUND"
SCHEMA = "cla650.found_live.v1"

ASK_FRESH_PRE_S = 300.0        # pregame orderbook quote must be <= 5 min old
ASK_FRESH_LIVE_S = 60.0        # in-play quote must be <= 60 s old
ONE_SIDED_BID = 0.30           # CLA-637
QUOTE_STALE_MIN = 90.0         # CLA-629 / CLA-637
HIST_LO_MIN, HIST_HI_MIN = 45.0, 75.0   # "quote about 60 min earlier" window
STEAM_BLOCK = -0.04            # CLA-640
SHARP_GAME_FRESH_MIN = 20.0
SHARP_PROP_FRESH_MIN, SHARP_PROP_MAX_MIN = 60.0, 720.0
LATE_WINDOW_MIN, REPORT_MAX_AGE_MIN = 90.0, 120.0   # BP-85
BOOSTER_KINDS = {"game_total", "team_total_tail", "tail_total", "alt_spread"}
PLAYER_KINDS = {"prot_prop", "player_prop", "std_prop"}


def _dt(v: Any) -> Optional[datetime]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _item(state: str, age_s: Optional[float] = None, source: Optional[str] = None) -> dict:
    return {"state": state, "age_s": None if age_s is None else round(age_s, 1), "source": source}


def _mid_at(hist: list, t: datetime) -> Optional[tuple]:
    """Last (t_quote, mid) at or before t. hist = [(datetime, bid, ask), ...] sorted."""
    pre = [h for h in hist if h[0] <= t and h[1] is not None and h[2] is not None]
    if not pre:
        return None
    q = pre[-1]
    return q[0], (q[1] + q[2]) / 2.0


def evidence(leg: Mapping[str, Any], t_place: datetime, ctx: Mapping[str, Any]) -> dict:
    """ctx keys (all optional): book={ask,bid,t}, tracker=[(t,bid,ask)], sharp_game={last_update},
    sharp_prop={last_update}, injury={found:bool, reported_at}, goalies={confirmed:bool}, pp:bool."""
    ev: dict = {}
    commence = _dt(leg.get("sharp_commence_utc") or leg.get("start_utc"))
    live = commence is not None and commence <= t_place
    ev["start"] = _item(FOUND_FRESH if leg.get("start_source") == "odds_api_commence" and commence else NOT_FOUND,
                        source=leg.get("start_source"))

    book = ctx.get("book") or {}
    ask, bid, tq = book.get("ask"), book.get("bid"), _dt(book.get("t"))
    if ask is None:
        ev["ask"] = _item(NOT_FOUND)
    else:
        age = (t_place - tq).total_seconds() if tq else None
        lim = ASK_FRESH_LIVE_S if live else ASK_FRESH_PRE_S
        ev["ask"] = _item(FOUND_FRESH if age is not None and age <= lim else FOUND_STALE, age, "orderbook")
    if bid is None or bid <= 0:
        ev["bid"] = _item(NOT_FOUND)
    else:
        ev["bid"] = _item(FOUND_FRESH if bid >= ONE_SIDED_BID else FOUND_STALE, source="orderbook")

    hist = sorted((_dt(t), b, a) for (t, b, a) in (ctx.get("tracker") or []) if _dt(t) is not None)
    now_q = _mid_at(hist, t_place)
    steam = None
    no_prior = False
    if now_q is None:
        ev["quote_hist"] = _item(NOT_FOUND)
    else:
        age_min = (t_place - now_q[0]).total_seconds() / 60.0
        prior = [h for h in hist if timedelta(minutes=HIST_LO_MIN) <= (t_place - h[0]) <= timedelta(minutes=HIST_HI_MIN)]
        no_prior = not prior
        fresh = age_min <= QUOTE_STALE_MIN and not no_prior
        ev["quote_hist"] = _item(FOUND_FRESH if fresh else FOUND_STALE, age_min * 60.0, "forward_tracker")
        if fresh:
            p = prior[-1]
            steam = now_q[1] - (p[1] + p[2]) / 2.0
    ev["steam60"] = _item(FOUND_FRESH if steam is not None else NOT_FOUND, source="forward_tracker")

    for key, fresh_min, max_min in (("sharp_game", SHARP_GAME_FRESH_MIN, None),
                                    ("sharp_prop", SHARP_PROP_FRESH_MIN, SHARP_PROP_MAX_MIN)):
        rec = ctx.get(key) or {}
        lu = _dt(rec.get("last_update"))   # bookmaker last_update, NOT cache-file mtime
        if lu is None:
            ev[key] = _item(NOT_FOUND)
        else:
            a = (t_place - lu).total_seconds() / 60.0
            if max_min is not None and a > max_min:
                ev[key] = _item(NOT_FOUND, a * 60.0, "odds_api")
            else:
                ev[key] = _item(FOUND_FRESH if a <= fresh_min else FOUND_STALE, a * 60.0, "odds_api")

    inj = ctx.get("injury")
    if not inj or not inj.get("found"):
        ev["injury"] = _item(NOT_FOUND)
    else:
        rep = _dt(inj.get("reported_at"))
        ok = (rep is not None and commence is not None and rep >= commence - timedelta(minutes=LATE_WINDOW_MIN)
              and (t_place - rep) <= timedelta(minutes=REPORT_MAX_AGE_MIN))
        ev["injury"] = _item(FOUND_FRESH if ok else FOUND_STALE, None if rep is None else (t_place - rep).total_seconds(),
                             inj.get("source"))

    g = ctx.get("goalies")
    ev["goalie"] = _item(NOT_FOUND if g is None else (FOUND_FRESH if g.get("confirmed") else FOUND_STALE))
    ev["model_p"] = _item(FOUND_FRESH if leg.get("model_p") is not None else NOT_FOUND)
    ev["pp"] = _item(FOUND_FRESH if ctx.get("pp") is True else NOT_FOUND)
    return {"items": ev, "live": live, "steam60": steam, "no_prior": no_prior, "commence": commence}


def gate_leg(leg: Mapping[str, Any], t_place: datetime, ctx: Mapping[str, Any]) -> dict:
    e = evidence(leg, t_place, ctx)
    ev, live = e["items"], e["live"]
    sport = str(leg.get("sport") or "").lower()
    kind = str(leg.get("kind") or "")
    series = str(leg.get("series") or str(leg.get("ticker") or "").split("-")[0])
    side = str(leg.get("side") or "yes").lower()
    is_player = kind in PLAYER_KINDS or bool(leg.get("player"))
    blocks, notes = [], []
    if is_player and side == "yes" and not series.endswith("PROT"):
        blocks.append("G2_not_prot")
    if is_player and not live and sport in ("nba", "nfl", "nhl") and ev["injury"]["state"] == NOT_FOUND:
        blocks.append("G3_injury_not_found")
    if live and ev["ask"]["state"] != FOUND_FRESH:
        blocks.append("G4_live_quote_not_fresh")
    if kind in BOOSTER_KINDS and ev["sharp_game"]["state"] == NOT_FOUND:
        blocks.append("G5_booster_sharp_not_found")
    if sport == "nhl" and not live and ev["goalie"]["state"] != FOUND_FRESH:
        blocks.append("G6_goalie")
    sm = ctx.get("sharp_move60")
    if e["steam60"] is not None and e["steam60"] <= STEAM_BLOCK and not (sm is not None and sm <= STEAM_BLOCK):
        blocks.append("G7_steam_against")
    if ev["steam60"]["state"] == NOT_FOUND:
        notes.append("G8_steam_not_evaluated")
    if ev["quote_hist"]["state"] == FOUND_STALE and e["no_prior"]:
        notes.append("S650_1_shallow_history")
    if ev["model_p"]["state"] == NOT_FOUND:
        blocks.append("G10_model_missing")
    if ev["pp"]["state"] != FOUND_FRESH:
        blocks.append("G1_pp_off")          # ticket-level; repeated per leg for the audit row
    bid, ask = leg.get("side_bid"), leg.get("side_ask")
    mid = (bid + ask) / 2.0 if bid is not None and ask is not None else None
    mins = None if e["commence"] is None else round((e["commence"] - t_place).total_seconds() / 60.0, 1)
    decision = "BLOCK" if blocks else ("NOT_EVALUATED" if "G8_steam_not_evaluated" in notes else "PASS")
    return {"schema": SCHEMA, "run_id": ctx.get("run_id"), "t_place_utc": t_place.isoformat(),
            "ticket_label": ctx.get("label"), "ticker": leg.get("ticker"), "side": side, "sport": sport,
            "cls": kind, "game_key": leg.get("game_key"), "player": leg.get("player"),
            "phase": "live" if live else "pregame", "is_live": live, "minutes_to_start": mins,
            "start_source": leg.get("start_source"), "mid": mid, "ask": ask, "bid": bid,
            "width": None if mid is None else round(ask - bid, 4), "evidence": ev,
            "steam60": e["steam60"], "sharp_move60": sm, "blocks": blocks, "notes": notes,
            "decision": decision, "p_leg": mid, "p_source": "mid", "graded": None}


if __name__ == "__main__":
    t = datetime(2026, 12, 28, 23, 0, tzinfo=timezone.utc)
    # Case 1 (seen in the Dec 28 04:31 pool): NO_MODEL_P *PROT prop, injury_status null.
    leg1 = {"ticker": "KXNBASTLPROT-26DEC28CLEBOS-BOSPGEORGE13-1", "series": "KXNBASTLPROT", "side": "yes",
            "sport": "NBA", "kind": "prot_prop", "player": "Paul George", "model_p": None,
            "side_ask": 0.9, "side_bid": 0.86, "start_utc": "2026-12-29T00:30:00+00:00",
            "start_source": "odds_api_commence"}
    r1 = gate_leg(leg1, t, {"pp": True, "book": {"ask": 0.9, "bid": 0.86, "t": t.isoformat()}})
    assert r1["decision"] == "BLOCK" and "G3_injury_not_found" in r1["blocks"] and "G10_model_missing" in r1["blocks"], r1
    assert abs(r1["p_leg"] - 0.88) < 1e-9
    # Case 2: pregame NBA spread leg, no tracker history -> PASS-with-note (NOT_EVALUATED), p unchanged.
    leg2 = {"ticker": "KXNBASPREAD-26DEC28CLEBOS-BOS5", "series": "KXNBASPREAD", "side": "no", "sport": "NBA",
            "kind": "spread", "model_p": 0.9, "side_ask": 0.91, "side_bid": 0.89,
            "start_utc": "2026-12-29T00:30:00+00:00", "start_source": "odds_api_commence"}
    r2 = gate_leg(leg2, t, {"pp": True, "book": {"ask": 0.91, "bid": 0.89, "t": t.isoformat()}})
    assert r2["decision"] == "NOT_EVALUATED" and not r2["blocks"] and abs(r2["p_leg"] - 0.90) < 1e-9, r2
    print(json.dumps([r1["decision"], r1["blocks"], r2["decision"], r2["notes"]]))
