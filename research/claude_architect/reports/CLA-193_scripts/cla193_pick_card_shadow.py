#!/usr/bin/env python3
"""CLA-193 pick-card shadow builder (prototype).

STATUS: NEVER EXECUTED. The research runner refused python3, so this file has
not been run, not even its self-test. Every number in the CLA-193 report came
from the jq programs in README.md, not from this file. First step for whoever
picks it up:  python3 cla193_pick_card_shadow.py --selftest   (must print
"selftest ok").

What it does: turns one candidate leg (quote, model probability, the player's
or team's prior game log) into one shadow pick-card row with the fields in
report section 9. It reads JSON/JSONL only. It opens no database, places no
order, sends no RFQ and writes only the shadow file given on the command line.

Design rules taken from the CLA-193 results:
  * leg probability shown on the card = min(model, mid); never the raw L5/L10/L20 rate
  * "edge" (model minus market) is stored as a disagreement RISK flag, not a grade
  * the light is descriptive; it feeds one shadow ranking key and no gate
  * devig default: Kalshi two-sided quote -> mid; sportsbook two-way -> power
  * a YES player prop card always points at the *PROT contract
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Iterable, Optional

WIDE_C = 0.05          # quote width above which the ask/mid is not trusted (CLA-125)
DISAGREE = 0.05        # model minus mid at or above this = risk flag (CLA-103, CLA-193 sec 5)
FLOOR = 0.90           # a "90%+" leg needs mid >= FLOOR as well as model >= FLOOR
STAT_SERIES = {"PTS": "points", "REB": "rebounds", "AST": "assists", "3PT": "threes"}


# ---------------------------------------------------------------- lights
def side_hits(values: Iterable[float], thr: float, side: str, strict: bool = False) -> list[int]:
    """1/0 per prior game, most recent first. Kalshi rung "N+" YES hits at value >= N.
    strict=True is the Dabble convention (more: value > line, less: value < line)."""
    out = []
    for v in values:
        if side in ("yes", "more"):
            ok = (v > thr) if strict else (v >= thr)
        else:
            ok = v < thr
        out.append(1 if ok else 0)
    return out


def light_counts(hits: list[int]) -> dict:
    return {
        "l5_h": sum(hits[:5]), "l5_n": len(hits[:5]),
        "l10_h": sum(hits[:10]), "l10_n": len(hits[:10]),
        "l20_h": sum(hits[:20]), "l20_n": len(hits[:20]),
    }


def light_class(c: dict) -> Optional[str]:
    """Strict light used in the report. None when fewer than 10 prior games."""
    if c["l10_n"] < 10 or c["l20_n"] < 10:
        return None
    r20 = c["l20_h"] / c["l20_n"]
    if c["l5_h"] == 5 and c["l10_h"] == 10 and r20 >= 0.95:
        return "green"
    if c["l10_h"] <= 8 or c["l5_h"] <= 3:
        return "red"
    return "yellow"


def light_rank_key(c: dict, mid: float) -> tuple:
    """Shadow ranking S1: L20 rate, then L10, then L5, then mid (all descending)."""
    return (c["l20_h"] / max(c["l20_n"], 1), c["l10_h"] / 10.0, c["l5_h"] / 5.0, mid)


# ---------------------------------------------------------------- devig
def devig_two_way(q_a: float, q_b: float, mode: str = "power") -> float:
    """No-vig probability of side A from two raw implied probabilities that sum above 1."""
    s = q_a + q_b
    if s <= 1.0:
        return q_a
    if mode == "proportional":
        return q_a / s
    if mode in ("additive", "shin"):          # identical for two outcomes
        return q_a - (s - 1.0) / 2.0
    if mode == "power":
        lo, hi = 1.0, 4.0
        for _ in range(60):
            k = (lo + hi) / 2.0
            if q_a ** k + q_b ** k > 1.0:
                lo = k
            else:
                hi = k
        return q_a ** ((lo + hi) / 2.0)
    raise ValueError(mode)


# ---------------------------------------------------------------- card
def prot_ticker(ticker: str) -> str:
    """KXNBAREB-26DEC21PHXMIN-PHXMBRIDGES22-4 -> KXNBAREBPROT-26DEC21PHXMIN-PHXMBRIDGES22-4."""
    series, rest = ticker.split("-", 1)
    return ticker if series.endswith("PROT") else f"{series}PROT-{rest}"


def market_url(ticker: str) -> str:
    # same pattern scripts/pm/collect.py:82 stores; verify in a browser before shipping
    return "https://kalshi.com/markets/" + ticker


def build_card(leg: dict, prior_values: list[float]) -> dict:
    """leg: ticker, side, sport, market_class, ask, bid, model_p, thr.
    prior_values: the stat in the player's (or team's) earlier games, most recent first,
    games before the prediction timestamp only."""
    ask, bid = leg["ask"], leg["bid"]
    mid = (ask + bid) / 2.0
    width = ask - bid
    model = leg.get("model_p")
    hits = side_hits(prior_values, leg["thr"], leg["side"], strict=leg.get("strict", False))
    c = light_counts(hits)
    is_yes_prop = leg["side"] == "yes" and leg.get("market_class") in ("PROT_YES", "STD_YES")
    target = prot_ticker(leg["ticker"]) if is_yes_prop else leg["ticker"]
    leg_p = mid if model is None else min(model, mid)
    return {
        "ticker": leg["ticker"], "side": leg["side"], "sport": leg.get("sport"),
        "market_class": leg.get("market_class"),
        "ask": ask, "bid": bid, "mid": round(mid, 4), "width_c": round(width * 100, 1),
        "model_p": model, "leg_p": round(leg_p, 4),
        "disagreement": None if model is None else round(model - mid, 4),
        "flag_disagree": bool(model is not None and model - mid >= DISAGREE),
        "flag_price_floor": bool(model is not None and model >= FLOOR and mid < FLOOR),
        "flag_wide": bool(width > WIDE_C),
        "qualifies_90": bool(leg_p >= FLOOR and width <= WIDE_C),
        **c,
        "light": light_class(c),
        "light_rank_key": list(light_rank_key(c, mid)),
        "placement_ticker": target,
        "prot_required": is_yes_prop,
        "deep_link": market_url(target),
        "devig_mode": "kalshi_mid",
        "result": None,
    }


def top16(cards: list[dict], key: str, max_per_game: int = 3) -> list[dict]:
    """Greedy top 16: one leg per player, at most max_per_game per game.
    key = "mid" (control) or "light" (shadow S1). Cards need player and game fields."""
    pool = [c for c in cards if c["width_c"] <= WIDE_C * 100 and c["light"] is not None]
    if key == "mid":
        pool.sort(key=lambda c: (c["mid"], c.get("model_p") or 0.0), reverse=True)
    else:
        pool.sort(key=lambda c: tuple(c["light_rank_key"]), reverse=True)
    out, players, games = [], set(), {}
    for c in pool:
        if len(out) == 16:
            break
        if c.get("player") in players or games.get(c.get("game"), 0) >= max_per_game:
            continue
        out.append(c)
        players.add(c.get("player"))
        games[c.get("game")] = games.get(c.get("game"), 0) + 1
    return out


# ---------------------------------------------------------------- self-test
def _selftest() -> None:
    h = side_hits([12, 30, 8, 9, 11, 14, 7, 3, 22, 10], 25, "no")
    assert h == [1, 0, 1, 1, 1, 1, 1, 1, 1, 1], h
    c = light_counts(h + [1] * 10)
    assert c["l5_h"] == 4 and c["l10_h"] == 9 and c["l20_h"] == 19
    assert light_class(c) == "yellow"
    assert light_class(light_counts([1] * 20)) == "green"
    assert light_class(light_counts([1, 1, 0, 0, 1] + [1] * 15)) == "red"
    assert light_class(light_counts([1] * 6)) is None
    assert side_hits([2.0], 1.5, "more", strict=True) == [1]
    assert side_hits([25.0], 25, "yes") == [1] and side_hits([25.0], 25, "no") == [0]
    # devig: -298 / +240 (first NCAAB row of the report's moneyline file)
    qa, qb = 298 / 398, 100 / 340
    assert abs(devig_two_way(qa, qb, "proportional") - 0.71797) < 1e-4
    assert abs(devig_two_way(qa, qb, "additive") - 0.72731) < 1e-4
    assert abs(devig_two_way(qa, qb, "power") - 0.73228) < 1e-4
    pw = devig_two_way(qa, qb, "power")
    k = math.log(pw) / math.log(qa)
    assert abs(qa ** k + qb ** k - 1.0) < 1e-9
    card = build_card(
        {"ticker": "KXNBAREB-26DEC21PHXMIN-PHXMBRIDGES22-4", "side": "yes", "sport": "nba",
         "market_class": "STD_YES", "ask": 0.93, "bid": 0.91, "model_p": 0.98, "thr": 4},
        [5, 6, 4, 7, 9, 4, 4, 8, 6, 5, 3, 6, 7, 5, 4, 6, 8, 9, 5, 4])
    assert card["placement_ticker"].startswith("KXNBAREBPROT-")
    assert card["leg_p"] == 0.92 and card["flag_disagree"] and not card["flag_price_floor"]
    assert card["light"] == "green" and card["l20_h"] == 19
    print("selftest ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs", help="JSONL of candidate legs, each with a prior_values list")
    ap.add_argument("--out", help="shadow JSONL to append to")
    a = ap.parse_args()
    if a.selftest:
        _selftest()
        return 0
    if not (a.legs and a.out):
        ap.error("--legs and --out are required unless --selftest")
    n = 0
    with open(a.legs) as fin, open(a.out, "a") as fout:
        for line in fin:
            leg = json.loads(line)
            fout.write(json.dumps(build_card(leg, leg.get("prior_values", []))) + "\n")
            n += 1
    print(f"wrote {n} shadow cards", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
