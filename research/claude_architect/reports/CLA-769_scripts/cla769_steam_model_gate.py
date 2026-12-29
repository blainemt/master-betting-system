"""CLA-769 shadow gate: steam-against x stale-model veto (S769-1) plus timing/staleness checks.

Research prototype only. NOT EXECUTED in the CLA-769 session (python3 was not used; every
number in the report comes from inline jq). Stdlib only. Never imported by production code.

Schema of each output row: cla769.steam_model_gate.v1 (see report section 7).

Decision order (first BLOCK wins; SWAP means switch to a different player at the same or a
safer rung, never a tighter rung on the same player):
  1. strict standing mirror (CLA-735 g735_strict_g7)        -> BLOCK (mirror of placer)
  2. phase: live / unknown start                             -> BLOCK (LTT, CLA-763) / NOT_EVALUATED
  3. book validity: bid >= 0.30, width <= 0.08               -> REQUOTE
  4. *PROT YES submit mid < 0.955                            -> SWAP (in force)
  5. S769-1: pregame steam <= -2c AND model_p - mid >= 0.05  -> SWAP (SHADOW ONLY)
  6. S735-1: prior copies on slate >= 5                      -> SWAP (SHADOW ONLY)
  7. news label changed screen -> submit                     -> REQUOTE (safety step only)
  8. staleness flags (sharp cache, model file age)           -> WARN (no action)
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

SCHEMA = "cla769.steam_model_gate.v1"

STEAM_AGAINST_C = 2          # cents, submit mid minus screen mid (screen = 90 min earlier or pool build)
MODEL_GAP_MIN = 0.05         # model_p - submit mid
PROT_FLOOR_MID = 0.955
VALID_BID_MIN = 0.30
VALID_WIDTH_MAX = 0.08
PRIOR_COPIES_CAP = 5
GAME_ODDS_MAX_AGE_MIN = 20.0     # prewarm_pool.load_sharp_payloads default (file mtime = poll time)
PROPS_MAX_AGE_WARN_MIN = 60.0    # prewarm default accepts 720 min; CLA-769 flags anything over 60
MODEL_MAX_AGE_WARN_MIN = 360.0

_ORDER = {"KEEP": 0, "WARN": 1, "REQUOTE": 2, "SWAP": 3, "BLOCK": 4}


def _worse(a: str, b: str) -> str:
    return a if _ORDER[a] >= _ORDER[b] else b


def steam_cents(mid_submit: Optional[float], mid_screen: Optional[float]) -> Optional[int]:
    if mid_submit is None or mid_screen is None:
        return None
    return int(round((mid_submit - mid_screen) * 100))


def s769_leg_gate(leg: Mapping[str, Any], *, g7_code: Optional[str] = None,
                  prior_copies: int = 0, phase: Optional[str] = None,
                  sharp_game_age_min: Optional[float] = None,
                  sharp_props_age_min: Optional[float] = None,
                  model_age_min: Optional[float] = None) -> dict:
    """leg keys: ticker, side, bid, ask, mid_submit, mid_screen, model_p, inj_screen, inj_submit.

    g7_code comes from the CLA-735 strict mirror (None = legal). phase is "pregame", "live" or
    None (unknown). Ages are minutes at submit time.
    """
    flags: list = []
    shadow: dict = {}
    action = "KEEP"
    ticker = str(leg.get("ticker") or "")
    side = str(leg.get("side") or "yes").lower()
    series = ticker.split("-")[0]
    bid, ask = leg.get("bid"), leg.get("ask")
    mid = leg.get("mid_submit")
    if mid is None and bid is not None and ask is not None:
        mid = (bid + ask) / 2.0

    # 1 standing mirror
    if g7_code:
        flags.append(g7_code)
        action = _worse(action, "BLOCK")

    # 2 phase
    if phase == "live":
        flags.append("LTT_IN_PLAY")
        action = _worse(action, "BLOCK")
    elif phase is None:
        flags.append("PHASE_UNKNOWN")
        action = _worse(action, "BLOCK")   # production blocks unknown phase

    # 3 book
    valid = (bid is not None and ask is not None and bid >= VALID_BID_MIN
             and (ask - bid) <= VALID_WIDTH_MAX + 1e-9)
    if not valid:
        flags.append("BOOK_INVALID")
        action = _worse(action, "REQUOTE")

    # 4 *PROT floor on the submit mid
    if "PROT" in series and side == "yes" and mid is not None and mid + 1e-9 < PROT_FLOOR_MID:
        flags.append("PROT_LT96_SUBMIT_MID")
        action = _worse(action, "SWAP")

    # 5 S769-1 steam against x stale model (pregame only)
    sc = steam_cents(mid, leg.get("mid_screen"))
    mp = leg.get("model_p")
    gap = None if (mp is None or mid is None) else round(mp - mid, 4)
    s769 = bool(phase == "pregame" and sc is not None and sc <= -STEAM_AGAINST_C
                and gap is not None and gap >= MODEL_GAP_MIN)
    shadow["S769_1_steam_against_model_stale"] = s769
    shadow["S769_2_steam_against_model_agrees"] = bool(
        phase == "pregame" and sc is not None and sc <= -STEAM_AGAINST_C
        and gap is not None and abs(gap) < MODEL_GAP_MIN)
    if sc is None:
        flags.append("S769_STEAM_NOT_EVALUATED")
    if gap is None:
        flags.append("S769_MODEL_NOT_EVALUATED")

    # 6 S735-1 prior copies
    shadow["S735_1_prior_copies"] = bool(prior_copies >= PRIOR_COPIES_CAP)

    # 7 news change (safety re-quote only; no evidence of mispricing, CLA-769 section 4.3)
    inj_s, inj_p = leg.get("inj_screen"), leg.get("inj_submit")
    if (inj_s is not None or inj_p is not None) and (inj_s or "") != (inj_p or ""):
        flags.append("NEWS_CHANGED")
        action = _worse(action, "REQUOTE")

    # 8 staleness (warn only)
    if sharp_game_age_min is not None and sharp_game_age_min > GAME_ODDS_MAX_AGE_MIN:
        flags.append("SHARP_GAME_STALE")
        action = _worse(action, "WARN")
    if sharp_props_age_min is not None and sharp_props_age_min > PROPS_MAX_AGE_WARN_MIN:
        flags.append("SHARP_PROPS_STALE")
        action = _worse(action, "WARN")
    if model_age_min is not None and model_age_min > MODEL_MAX_AGE_WARN_MIN:
        flags.append("MODEL_FILE_STALE")
        action = _worse(action, "WARN")

    # ranking probability the research spec proposes (never the 50/50 blend of a stale model)
    rank_p_spec = None
    if mid is not None:
        rank_p_spec = mid if mp is None else min(mp, mid)

    return {
        "schema": SCHEMA, "leg": "%s:%s" % (ticker, side), "series": series, "side": side,
        "phase": phase, "bid": bid, "ask": ask, "mid_submit": mid, "mid_screen": leg.get("mid_screen"),
        "steam_c": sc, "model_p": mp, "model_minus_mid": gap, "prior_copies": prior_copies,
        "sharp_game_age_min": sharp_game_age_min, "sharp_props_age_min": sharp_props_age_min,
        "model_age_min": model_age_min, "rank_p_spec": rank_p_spec,
        "flags": flags, "shadow": shadow, "action_live_rules": action,
        "action_if_s769_promoted": _worse(action, "SWAP") if s769 else action,
        "selection_effect": "none", "promotion_status": "SHADOW_ONLY",
    }


if __name__ == "__main__":  # desk-check fixture (not executed in CLA-769)
    demo = {"ticker": "KXNBAREB-26DEC21CHIMIA-MIABADEBAYO13-8", "side": "no", "bid": 0.76, "ask": 0.79,
            "mid_submit": 0.775, "mid_screen": 0.805, "model_p": 0.87,
            "inj_screen": "Not listed", "inj_submit": "Not listed"}
    print(s769_leg_gate(demo, g7_code="G7_PLAYER_NO", phase="pregame"))
