#!/usr/bin/env python3
"""CLA-693: corrections to the CLA-651 shadow gate (cla651_verdict_gate.py), version cla651_v2.

Research / shadow only. Stdlib only. No network, no database, no orders, no RFQs.
UNEXECUTED: python3 was refused in the parallel runner that wrote this file. Every rule
below was run as inline jq on the panels listed in ../CLA-693_scripts/README.md; this file is
a port of those rules and must be unit-tested before any use.

What changes versus cla651_v1 (see report section 4):
  D1  p_use drops the selection-mid term: p_use = min(mid_now, model_p[, live cap]).
      Tracker legs whose mid rose (>= 2c) hit at the current mid (0.905 vs 0.903, 796 legs);
      min(selection, current) under-states them by 3.2 pp and loses Brier walk-forward on 11 of 15 dates.
  D2  Prop detection. v1 tested leg_type/kind startswith("player"); the pool labels *PROT legs
      leg_type="prot_yes_floor", kind="prot_prop", so v1 never ran the *PROT YES >= 96c check.
  D3  Tape staleness. v1 used `f(age) or 1e9`, so a last-play age of exactly 0 s counted as stale.
  D4  Quote age. The pool carries no quote_ts, so v1 marked every leg REQUOTE. v2 takes the
      quote time from the placer refresh (refresh_ts) and only falls back to pool generated_pt.
  D5  ceiling_trap is not a pool field. v2 derives a NO-ceiling-trap flag only when the caller
      supplies the rung ladder; otherwise it records G0_ceiling_trap_UNCHECKED (flag, not pass).
  F1  New shadow flag ROSE_INTO_FLOOR: mid_sel < floor <= mid_now. No probability change.
"""

from __future__ import annotations

GATE_VERSION = "cla651_v2"
PROT_YES_MIN_ASK = 0.96
FLOOR_DEFAULT = 0.90
TAPE_STALE_S = 120.0
FINAL_MINUTE_S = 60.0
KALSHI_QUOTE_MAX_AGE_MIN = 5.0
LIVE_P_CAP = None  # CLA-677: drop the 0.85 cap; live legs stay UNMODELED and blocked on pregame tickets

PROP_KINDS = {"prot_prop", "player_prop", "prop"}
PROP_LEG_TYPE_PREFIXES = ("player", "prot_")


def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def is_prop_leg(leg: dict) -> bool:
    """D2: a leg is a player prop if kind/leg_type says so or the series ends in PROT."""
    kind = str(leg.get("kind") or "").lower()
    leg_type = str(leg.get("leg_type") or "").lower()
    series = str(leg.get("series") or "").upper()
    return (kind in PROP_KINDS
            or leg_type.startswith(PROP_LEG_TYPE_PREFIXES)
            or series.endswith("PROT"))


def is_protected(leg: dict) -> bool:
    return str(leg.get("series") or "").upper().endswith("PROT") or str(leg.get("kind") or "") == "prot_prop"


def p_use_v2(mid_now, model_p, live_cap=None):
    """D1: never take the selection mid; a rise is credited, a fall is followed."""
    cands = [x for x in (mid_now, model_p, live_cap) if x is not None]
    return min(cands) if cands else None


def tape_stale(state: dict) -> bool:
    """D3: missing age means stale; an age of 0 s is fresh."""
    age = _f(state.get("last_play_age_s"))
    if age is None:
        return True
    return age > TAPE_STALE_S or bool(state.get("score_mismatch_sb_vs_pbp"))


def rose_into_floor(mid_sel, mid_now, floor=FLOOR_DEFAULT) -> bool:
    """F1: shadow flag only (placed panel: 92 legs, -4.1 pp vs mid_now, SE 4.6; tracker: +1.2 pp, SE 1.5)."""
    return mid_sel is not None and mid_now is not None and mid_sel < floor <= mid_now


def g0_checks(leg: dict, ask, ticket_kind: str) -> tuple[list, list]:
    block, flags = [], []
    side = str(leg.get("side") or "yes").lower()
    if ticket_kind == "dabble":
        return block, flags
    if is_prop_leg(leg) and side == "yes":
        if not is_protected(leg):
            block.append("G0_yes_prop_not_PROT")
        elif ask is None or ask < PROT_YES_MIN_ASK:
            block.append("G0_PROT_yes_under_96c")
    if is_prop_leg(leg) and side == "no":
        ladder = leg.get("rung_ladder")  # optional: list of {"line": x, "capped": bool}
        if ladder is None:
            flags.append("G0_ceiling_trap_UNCHECKED")
    return block, flags


def evaluate_v2_delta(leg: dict, now_epoch: float, ticket_kind: str, floor=FLOOR_DEFAULT,
                      refresh: dict | None = None, tape: dict | None = None) -> dict:
    """Return only the fields v2 changes; merge over the v1 row from cla651_verdict_gate.evaluate."""
    refresh = refresh or {}
    ask = _f(refresh.get("ask", leg.get("side_ask")))
    bid = _f(refresh.get("bid", leg.get("side_bid")))
    mid_now = None if ask is None or bid is None else (ask + bid) / 2.0
    mid_sel = _f(leg.get("selection_mid"))
    model_p = _f(leg.get("best_p")) if leg.get("prob_source") == "model" else None

    block, flags = g0_checks(leg, ask, ticket_kind)
    requote = []
    q_ts = _f(refresh.get("refresh_ts"))  # D4: epoch seconds of the placer GET
    if q_ts is None:
        requote.append("G2_no_refresh_ts")
    elif (now_epoch - q_ts) / 60.0 > KALSHI_QUOTE_MAX_AGE_MIN:
        requote.append("G2_kalshi_quote_age")

    if ticket_kind == "kalshi_live" and tape is not None:
        if tape_stale(tape):
            block.append("G6_stale_tape")
        sr = _f(tape.get("sec_remaining"))
        if sr is not None and 0 < sr <= FINAL_MINUTE_S:
            block.append("G6_final_minute_ask_premium")

    if rose_into_floor(mid_sel, mid_now, floor):
        flags.append("F1_ROSE_INTO_FLOOR")
    # F2 (shadow, with CLA-689 S689-1): NBA leg already >= 90c whose mid rose >= 2c more
    if (str(leg.get("sport") or "").lower() == "nba" and mid_sel is not None and mid_now is not None
            and 0.90 <= mid_sel <= 0.99 and mid_now - mid_sel >= 0.0199):
        flags.append("F2_NBA_UP_FROM_90")

    p_use = p_use_v2(mid_now, model_p, LIVE_P_CAP)
    if p_use is not None and ask is not None and ask >= floor and p_use < floor:
        block.append("FLOOR_on_p_use")
    return {"gate_version": GATE_VERSION, "is_prop": is_prop_leg(leg), "mid_now": mid_now,
            "mid_sel": mid_sel, "p_use": p_use, "block_v2": block, "requote_v2": requote,
            "flags_v2": flags, "boost": 0.0}


def _self_check():
    prot = {"kind": "prot_prop", "leg_type": "prot_yes_floor", "series": "KXNBAPTSPROT", "side": "yes"}
    assert is_prop_leg(prot) and is_protected(prot)
    r = evaluate_v2_delta(prot, 1000.0, "kalshi_pregame", refresh={"ask": 0.93, "bid": 0.91, "refresh_ts": 990.0})
    assert "G0_PROT_yes_under_96c" in r["block_v2"], r
    r = evaluate_v2_delta(prot, 1000.0, "kalshi_pregame", refresh={"ask": 0.97, "bid": 0.96, "refresh_ts": 990.0})
    assert not r["block_v2"], r
    assert p_use_v2(0.92, None) == 0.92 and p_use_v2(0.92, 0.90) == 0.90
    assert rose_into_floor(0.88, 0.91) and not rose_into_floor(0.91, 0.92)
    assert tape_stale({}) and not tape_stale({"last_play_age_s": 0}) and tape_stale({"last_play_age_s": 121})
    spread = {"kind": "spread", "leg_type": "spread_no", "series": "KXNBASPREAD", "side": "no"}
    assert not is_prop_leg(spread)
    print("cla693 self-check: ok")


if __name__ == "__main__":
    _self_check()
