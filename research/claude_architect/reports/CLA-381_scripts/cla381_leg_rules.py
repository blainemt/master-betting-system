"""CLA-381 card-v3 leg rules: reference port. NOT EXECUTED (python was refused in the runner).

Research/shadow only. Never imported by production code; places nothing; sends no RFQ.
Implements report sections 4.1-4.6 of
research/claude_architect/reports/cla-381_leg_selection_rules_d_picks_site_features_betting_command_ce.md

Input card: dict with keys sport, ticker, side, bid, ask, model_p, hist_n, light, game, entity,
start_passed (bool), live (bool), prot_twin (str or None), cal_p (Dabble only).
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Tuple

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
GAME_SUFFIXES = ("TOTAL", "TEAMTOTAL", "SPREAD", "GAME")
TAIL_NO_SPORTS = {"nba", "nhl", "nfl", "ncaaf"}
W_MAX_DEFAULT = 0.20
W_MAX_RELAXED = 0.35          # PROT_YES at 96c+ and tail-total NO boosters
WBAR_MAX = {100: 0.15, 250: 0.13, 500: 0.12, 1000: 0.10}
CAPS = {"per_player": 1, "per_game": 3, "lines_per_game": 2, "tail_no": 4}


def series(ticker: str) -> str:
    return ticker.split("-")[0]


def is_prot(ticker: str) -> bool:
    # suffix test, never substring: WSHIPROTAS62 is a player (CLA-193 trap)
    return series(ticker).endswith("PROT")


def is_game_line(ticker: str) -> bool:
    s = series(ticker)
    return any(s.endswith(x) or x in s for x in GAME_SUFFIXES)


def classify(card: Dict) -> str:
    t, side = card["ticker"], card["side"]
    if is_game_line(t):
        return "GAME_YES" if side == "yes" else "GAME_NO"
    if side == "no":
        return "NO_CEIL"
    return "PROT_YES" if is_prot(t) else "STD_YES"


def is_tail_no(card: Dict) -> bool:
    return (classify(card) == "GAME_NO" and "TOTAL" in series(card["ticker"])
            and card["sport"] in TAIL_NO_SPORTS)


def waste(ask: float, p: float) -> float:
    """w = ln(ask/p) / ln(1/ask); 0 when ask <= p."""
    if ask >= 1.0:
        return math.inf
    if ask <= p:
        return 0.0
    return math.log(ask / p) / math.log(1.0 / ask)


def ask_max_c(p: float, w_max: float) -> Optional[int]:
    best = None
    for c in range(1, 99):
        a = c / 100.0
        if a >= p and waste(a, p) <= w_max + 1e-12:
            best = c
    return best


def card_prob(card: Dict, allow_ask_only: bool = False) -> Tuple[Optional[float], int]:
    """Returns (p_card, quote_tier). Tier 1 width<=3c, tier 2 4-5c, tier 3 ask-only override."""
    bid, ask = card.get("bid"), card.get("ask")
    if ask is None:
        return None, 0
    if bid is not None:
        width_c = round(100 * (ask - bid))   # integer cents: avoid float compares on exact 5c
        if width_c <= 3:
            return (ask + bid) / 2.0, 1
        if width_c <= 5:
            return (ask + bid) / 2.0, 2
        return None, 0
    if allow_ask_only:
        return ask - 0.01, 3
    return None, 0


def admit(card: Dict, allow_ask_only: bool = False, include_ncaab_live: bool = False) -> Dict:
    out = dict(card)
    vetoes: List[str] = []
    flags: List[str] = []
    cls = classify(card)
    if card["sport"] not in CORE6:
        vetoes.append("V0_SPORT")
    if cls == "NO_CEIL":
        vetoes.append("V1_NO_CEIL")
    if card["sport"] == "ncaab" and card.get("live", True) and not include_ncaab_live:
        vetoes.append("V2_NCAAB_LIVE")
    if cls == "STD_YES":
        twin = card.get("prot_twin")
        if twin:
            out["ticker_original"] = card["ticker"]
            out["ticker"] = twin      # quotes must be re-read for the twin before pricing
            cls = "PROT_YES"
            flags.append("REROUTED_TO_PROT")
        else:
            vetoes.append("V3_PROT_REQUIRED")
    p, tier = card_prob(out, allow_ask_only)
    if p is None:
        vetoes.append("V5_WIDE_OR_UNQUOTED")
    else:
        if cls == "PROT_YES" and p < 0.96:
            vetoes.append("V4_PROT_UNDER_96")
        floor = 0.80 if cls.startswith("GAME") else 0.85
        if p >= 0.98 or p < floor:
            vetoes.append("V6_BAND")
        relaxed = (cls == "PROT_YES" and p >= 0.96) or is_tail_no(out)
        w_max = W_MAX_RELAXED if relaxed else W_MAX_DEFAULT
        w = waste(out["ask"], p)
        if w > w_max:
            vetoes.append("V7_PRICE")
        out.update({"w": w, "w_max": w_max, "ask_max_c": ask_max_c(p, w_max)})
    if card.get("start_passed"):
        vetoes.append("V8_STALE_OR_STARTED")
    if card["sport"] == "nhl" and not card.get("goalies_confirmed", False):
        vetoes.append("V9_NHL_GOALIE")
    mp = card.get("model_p")
    if mp is not None and p is not None and abs(mp - p) >= 0.05:
        flags.append("MODEL_DISAGREE")
    if card.get("hist_n") is not None and card["hist_n"] < 10 and not cls.startswith("GAME"):
        flags.append("THIN_HISTORY")
    if is_tail_no(out):
        flags.append("TAIL_NO_BOOST")
    out.update({"schema": "cla381.leg_card.v3", "shadow_only": True, "cls": cls,
                "p_card": p, "quote_tier": tier, "vetoes": vetoes, "flags": flags,
                "admit": not vetoes})
    return out


def rank_key(c: Dict) -> Tuple[float, float, str]:
    # waste ascending, then higher p, then ticker for determinism; never light/grade/model edge
    return (c["w"], -c["p_card"], c["ticker"])


def caps_ok(legs: List[Dict], c: Dict) -> bool:
    ent = [x["entity"] for x in legs]
    if ent.count(c["entity"]) >= CAPS["per_player"]:
        return False
    games = [x["game"] for x in legs]
    if games.count(c["game"]) >= CAPS["per_game"]:
        return False
    if c["cls"].startswith("GAME"):
        lines = [x for x in legs if x["cls"].startswith("GAME") and x["game"] == c["game"]]
        if len(lines) >= CAPS["lines_per_game"]:
            return False
        if any(series(x["ticker"]) == series(c["ticker"]) for x in lines):
            return False          # never two rungs of the same line
    if "TAIL_NO_BOOST" in c["flags"]:
        tails = [x for x in legs if "TAIL_NO_BOOST" in x["flags"]]
        if len(tails) >= CAPS["tail_no"] or any(x["game"] == c["game"] for x in tails):
            return False
    return True


def build_rung(pool: Iterable[Dict], rung: int, wave_exposure: Optional[Dict[str, int]] = None,
               max_rung_reuse: int = 2) -> Dict:
    wave_exposure = wave_exposure or {}
    admitted = sorted((c for c in pool if c["admit"]), key=rank_key)
    legs: List[Dict] = []
    mult = 1.0
    for c in admitted:
        if mult >= rung:
            break
        if wave_exposure.get(c["ticker"], 0) >= max_rung_reuse:
            continue              # safer rung capped: skip to another player, never a tighter rung
        if caps_ok(legs, c):
            legs.append(c)
            mult *= 1.0 / c["ask"]
    if mult < rung:
        return {"verdict": "CAPACITY_FAIL", "rung": rung, "fair_multiple": mult, "legs": len(legs)}
    wbar = sum(x["w"] for x in legs) / len(legs)
    p_clean = math.prod(x["p_card"] for x in legs)
    p_le1 = p_clean * (1 + sum((1 - x["p_card"]) / x["p_card"] for x in legs))
    verdict = "PASS" if wbar <= WBAR_MAX.get(rung, 0.10) else "WASTE_FAIL"
    return {"schema": "cla381.ticket_audit.v1", "shadow_only": True, "rung": rung,
            "legs": len(legs), "fair_multiple": mult, "w_bar": wbar, "p_clean_mid": p_clean,
            "p_le1_miss_mid": p_le1, "value_per_usd_mid": mult * p_clean,
            "tickers": [x["ticker"] for x in legs], "verdict": verdict}


def dabble16(pool: Iterable[Dict]) -> Dict:
    cand = sorted((c for c in pool if c["sport"] in CORE6 and c.get("cal_p") is not None),
                  key=lambda c: (-c["cal_p"], c["entity"]))
    legs: List[Dict] = []
    for c in cand:
        if len(legs) == 16:
            break
        if any(x["entity"] == c["entity"] for x in legs):
            continue
        if sum(1 for x in legs if x["game"] == c["game"]) >= 3:
            continue
        if c["sport"] == "nhl" and not c.get("goalies_confirmed", False):
            continue
        legs.append(c)
    if len(legs) != 16:
        return {"schema": "cla381.dabble16.v1", "verdict": "SHORT", "legs": len(legs)}
    p_all = math.prod(x["cal_p"] for x in legs)
    p_ge15 = p_all * (1 + sum((1 - x["cal_p"]) / x["cal_p"] for x in legs))
    return {"schema": "cla381.dabble16.v1", "verdict": "PASS", "legs": 16,
            "p_all16": p_all, "p_ge15": p_ge15, "ids": [x.get("leg", x["entity"]) for x in legs]}


if __name__ == "__main__":
    # desk-check values from the report (section 3.7 / 5): w(0.94 | 0.93) = 0.173
    assert abs(waste(0.94, 0.93) - 0.173) < 0.001
    assert ask_max_c(0.92, 0.20) == 93 and ask_max_c(0.96, 0.35) == 97
    print("ok")
