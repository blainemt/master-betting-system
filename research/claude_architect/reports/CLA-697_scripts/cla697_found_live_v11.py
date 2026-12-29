"""CLA-697 prototype: cla697.found_live.v1.1 amendments to cla650.found_live.v1.

Research prototype only. NOT EXECUTED in the authoring runner (no Python available).
Stdlib only. No network I/O, no order path, no RFQ path. The live-book fetch is an
injected callable so tests can pass a stub; production wiring is out of scope and
needs Blaine's sign-off (Dec 27 research-only hold).

Amendments implemented:
  A1  p_evidence: model_p, else a fresh sharp_p for team-line / total kinds.
  A2  G4: in-play leg without a fresh book -> one GET via fetch_book(); on failure
      NOT_EVALUATED + exclude_live (never a probability change).
  A3  manual-path legs: G3/G10 become record requirements (reason codes are
      written; the leg probability is never lowered).
  A4  evidence_class_blind + gate_coverage fields.
Leg probability is always the mid (G11).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable, Mapping, Optional

FOUND_FRESH, FOUND_STALE, NOT_FOUND = "FOUND_FRESH", "FOUND_STALE", "NOT_FOUND"
SCHEMA = "cla697.found_live.v1.1"

TEAM_LINE_KINDS = {
    "spread_no", "spread_yes", "team_total_no", "team_total_yes", "total_no", "total_yes",
}
PLAYER_PROP_KINDS = {"prot_yes_floor", "prop_yes", "prop_ceiling_no", "prop_no"}
# Series families with no forward-tracker coverage on Dec 3-26 (CLA-650 sec 8, CLA-697 sec 4).
BLIND_SPORTS = {"nfl", "ncaaf"}

SHARP_GAME_FRESH_S = 20 * 60
SHARP_PROP_FRESH_S = 60 * 60
LIVE_BOOK_FRESH_S = 60


def _parse_utc(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _state(age_s: Optional[float], fresh_s: float, present: bool) -> str:
    if not present:
        return NOT_FOUND
    if age_s is not None and age_s <= fresh_s:
        return FOUND_FRESH
    return FOUND_STALE


def leg_kind(leg: Mapping[str, Any]) -> str:
    return str(leg.get("leg_type") or leg.get("kind") or "").lower()


def is_player_prop(leg: Mapping[str, Any]) -> bool:
    return bool(leg.get("player")) or leg_kind(leg) in PLAYER_PROP_KINDS


def evidence_class_blind(leg: Mapping[str, Any]) -> bool:
    """A4: True when the class never has a 60-min tracker path (all *PROT floors, NFL, NCAAF)."""
    if str(leg.get("series") or "").upper().endswith("PROT"):
        return True
    return str(leg.get("sport") or "").lower() in BLIND_SPORTS


def p_evidence(leg: Mapping[str, Any], sharp_age_s: Optional[float]) -> tuple[Optional[float], Optional[str]]:
    """A1: model_p if present; else a fresh sharp_p on team-line / total kinds."""
    mp = leg.get("model_p")
    if isinstance(mp, (int, float)) and 0.0 < mp < 1.0:
        return float(mp), "model"
    sp = leg.get("sharp_p")
    if (
        str(leg.get("prob_source") or "") == "sharp"
        and leg_kind(leg) in TEAM_LINE_KINDS
        and isinstance(sp, (int, float))
        and 0.0 < sp < 1.0
        and _state(sharp_age_s, SHARP_GAME_FRESH_S, True) == FOUND_FRESH
    ):
        return float(sp), "sharp"
    return None, None


def evaluate_leg(
    leg: Mapping[str, Any],
    t_place: datetime,
    *,
    sharp_age_s: Optional[float] = None,
    injury_row_found: Optional[bool] = None,
    book_age_s: Optional[float] = None,
    steam60: Optional[float] = None,
    manual_path: bool = False,
    fetch_book: Optional[Callable[[Mapping[str, Any]], Optional[float]]] = None,
) -> dict:
    """Return one shadow row. fetch_book(leg) -> age_s of a fresh GET, or None on failure."""
    commence = _parse_utc(leg.get("start_utc") or leg.get("sharp_commence_utc"))
    is_live = bool(commence and commence <= t_place)
    blocks: list[str] = []
    notes: list[str] = []
    applicable = evaluated = 0

    side = str(leg.get("side") or "yes").lower()
    if is_player_prop(leg) and side == "yes" and not str(leg.get("series") or "").upper().endswith("PROT"):
        blocks.append("G2_not_prot")

    pe, psrc = p_evidence(leg, sharp_age_s)
    applicable += 1
    if pe is None:
        blocks.append("G10_no_p_evidence_record" if manual_path else "G10_no_p_evidence")
    else:
        evaluated += 1

    if is_player_prop(leg) and not is_live:
        applicable += 1
        found = injury_row_found
        if found is None:
            found = leg.get("injury_status") not in (None, "")
        if not found:
            blocks.append("G3_injury_record_missing" if manual_path else "G3_injury_not_found")
        else:
            evaluated += 1

    g4 = None
    exclude_live = False
    if is_live:
        applicable += 1
        if _state(book_age_s, LIVE_BOOK_FRESH_S, book_age_s is not None) != FOUND_FRESH:
            age = fetch_book(leg) if fetch_book else None
            ok = age is not None and age <= LIVE_BOOK_FRESH_S
            g4 = {"attempted": fetch_book is not None, "ok": ok, "age_s": age}
            if ok:
                evaluated += 1
            else:
                notes.append("G4_no_live_book")
                exclude_live = True
        else:
            evaluated += 1

    applicable += 1
    if steam60 is None:
        notes.append("G8_steam_not_evaluated")
    else:
        evaluated += 1
        if steam60 <= -0.04:
            blocks.append("G7_steam_against")

    mid = leg.get("mid")
    if mid is None and leg.get("side_ask") is not None and leg.get("side_bid") is not None:
        mid = round((float(leg["side_ask"]) + float(leg["side_bid"])) / 2.0, 4)

    if blocks:
        decision = "BLOCK"
    elif exclude_live or "G8_steam_not_evaluated" in notes:
        decision = "NOT_EVALUATED"
    else:
        decision = "PASS"

    return {
        "schema": SCHEMA,
        "t_place_utc": t_place.astimezone(timezone.utc).isoformat(),
        "ticker": leg.get("ticker"),
        "side": side,
        "sport": str(leg.get("sport") or "").lower(),
        "phase": "live" if is_live else "pregame",
        "is_live": is_live,
        "mid": mid,
        "p_leg": mid,  # G11: never p_evidence, never a haircut or a boost
        "p_source": "mid",
        "p_evidence": pe,
        "p_evidence_source": psrc,
        "evidence_class_blind": evidence_class_blind(leg),
        "gate_coverage": round(evaluated / applicable, 4) if applicable else None,
        "g4_fetch": g4,
        "exclude_live": exclude_live,
        "manual_path": manual_path,
        "blocks": blocks,
        "notes": notes,
        "decision": decision,
        "graded": None,
    }


if __name__ == "__main__":
    t = datetime(2026, 12, 28, 12, 31, tzinfo=timezone.utc)
    # Dec 28 pool case 1: NO_MODEL_P *PROT prop with null injury -> BLOCK G3 + G10.
    prop = {"ticker": "KXNBAPTSPROT-X", "series": "KXNBAPTSPROT", "sport": "NBA", "side": "yes",
            "leg_type": "prot_yes_floor", "player": "P", "model_p": None, "injury_status": None,
            "side_ask": 0.93, "side_bid": 0.88, "start_utc": "2026-12-29T00:30:00Z"}
    r = evaluate_leg(prop, t)
    assert r["decision"] == "BLOCK" and "G3_injury_not_found" in r["blocks"] and "G10_no_p_evidence" in r["blocks"]
    assert r["evidence_class_blind"] is True and r["p_leg"] == 0.905
    # Dec 28 pool case 2: sharp-priced NBA spread NO, fresh sharp -> not blocked by G10 (A1).
    spread = {"ticker": "KXNBASPREAD-X", "series": "KXNBASPREAD", "sport": "NBA", "side": "no",
              "leg_type": "spread_no", "model_p": None, "sharp_p": 0.97, "prob_source": "sharp",
              "side_ask": 0.97, "side_bid": 0.95, "start_utc": "2026-12-29T00:30:00Z"}
    r = evaluate_leg(spread, t, sharp_age_s=300)
    assert "G10_no_p_evidence" not in r["blocks"] and r["p_evidence_source"] == "sharp"
    assert r["p_leg"] == 0.96 and r["decision"] == "NOT_EVALUATED"
    # Same leg, stale sharp -> G10 blocks.
    r = evaluate_leg(spread, t, sharp_age_s=3600)
    assert "G10_no_p_evidence" in r["blocks"]
    # In-play leg, failed live GET -> NOT_EVALUATED + exclude_live, p unchanged (A2).
    live_leg = dict(spread, start_utc="2026-12-28T12:00:00Z")
    r = evaluate_leg(live_leg, t, sharp_age_s=300, fetch_book=lambda leg: None)
    assert r["exclude_live"] and "G4_no_live_book" in r["notes"] and r["p_leg"] == 0.96
    print(json.dumps({"ok": True, "schema": SCHEMA}))
