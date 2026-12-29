"""CLA-187 shadow logger prototype: placement lead, floor re-check and price residual.

STATUS: written 2026-12-27, NEVER EXECUTED (Python is refused in the Claude
Architect parallel runner). Research prototype only. It must not block, veto or
reorder legs, place bets, create or accept RFQs, or open any SQLite database.

Golden values from the jq runs in the CLA-187 report (use them to test a port):
  hz_bucket(47)   -> "u60"       hz_bucket(-3)  -> "live"
  hz_bucket(60)   -> "h1_3"      hz_bucket(1500) -> "h24p"
  price_from_allin(2.5091 / 3350) -> about 0.0007
  curve_markup(ln 1000) = 0.149*ln(50) + 0.284*ln(10/3) = 0.925   (from CLA-177)
  recheck_fail(ask0=.93,bid0=.91, ask1=.89,bid1=.87) -> True  (ask under floor)
  recheck_fail(ask0=.93,bid0=.91, ask1=.92,bid1=.86) -> True  (wide, and mid fell 3c)
  recheck_fail(ask0=.93,bid0=.91, ask1=.92,bid1=.90) -> False

Measured on Dec 3-25 2026 (report sections 3.6-3.8), none of it a live rule:
  legs picked on the 6h as-of quote: re-check kept set hit 93.3% vs 93.0% for all picked
  (NBA+NHL: 92.6 vs 92.4)
  placed legs under 1h vs 1h+ before start: +1.2 pp vs ask, SE 0.7
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional

EPS = 1e-9
WIDTH_MAX = 0.05
FLOOR_ASK = 0.90
DRIFT_FLAG = -0.03
EARLY_MIN = 60.0
_EDGES = [(60.0, "u60"), (180.0, "h1_3"), (360.0, "h3_6"), (720.0, "h6_12"), (1440.0, "h12_24")]


@dataclass(frozen=True)
class Quote:
    ask: float  # own-side ask, dollars per $1 contract
    bid: float  # own-side bid
    ts: datetime  # timezone-aware quote time

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2.0

    @property
    def width(self) -> float:
        return self.ask - self.bid


def no_side(yes_ask: float, yes_bid: float, ts: datetime) -> Quote:
    """Own-side quote for a NO leg from the YES book."""
    return Quote(ask=1.0 - yes_bid, bid=1.0 - yes_ask, ts=ts)


def hz_bucket(lead_min: float) -> str:
    if lead_min < 0:
        return "live"
    for hi, name in _EDGES:
        if lead_min < hi:
            return name
    return "h24p"


def recheck_fail(sel: Quote, now: Quote, floor_ask: float = FLOOR_ASK) -> bool:
    return (
        now.ask < floor_ask - EPS
        or now.width > WIDTH_MAX + EPS
        or (now.mid - sel.mid) <= DRIFT_FLAG + EPS
    )


def leg_row(leg: str, sport: str, cls: str, prot: bool, sel: Quote, now: Quote,
            start: datetime, ticket_tag: str, floor_ask: float = FLOOR_ASK) -> dict:
    lead = (start - now.ts).total_seconds() / 60.0
    tight = now.width <= WIDTH_MAX + EPS
    return {
        "ts_pt": now.ts.isoformat(),
        "ticket_tag": ticket_tag,
        "leg": leg,
        "sport": sport,
        "cls": cls,
        "prot": prot,
        "start_pt": start.isoformat(),
        "lead_min": round(lead, 1),
        "hz_bucket": hz_bucket(lead),
        "ask": now.ask,
        "bid": now.bid,
        "mid": round(now.mid, 4),
        "width": round(now.width, 4),
        "tight": tight,
        "p_leg": round(now.mid, 4) if tight else None,
        "quote_age_min": round((now.ts - sel.ts).total_seconds() / 60.0, 1),
        "mid_drift": round(now.mid - sel.mid, 4),
        "recheck_fail": recheck_fail(sel, now, floor_ask),
        "early_flag": lead >= EARLY_MIN,
        "result": None,
        "graded_at": None,
    }


def price_from_allin(c: float) -> float:
    """Contract price before the 7% * P * (1 - P) fee, from all-in dollars per contract."""
    return (1.07 - math.sqrt(1.1449 - 0.28 * c)) / 0.14


def curve_markup(u: float) -> float:
    """Posted-multiple curve (CLA-079 slopes, replicated walk-forward in CLA-177)."""
    return (
        0.149 * max(u - math.log(20.0), 0.0)
        + 0.284 * max(u - math.log(300.0), 0.0)
        + 0.407 * max(u - math.log(3000.0), 0.0)
    )


def ticket_row(ticket_tag: str, ts: datetime, asks: Iterable[float], stake_usd: float,
               contracts: float, n_games: int, leg_rows: list[dict],
               protected_picks: bool) -> dict:
    asks = list(asks)
    a_prod = math.prod(asks)
    u = -math.log(a_prod)
    price = price_from_allin(stake_usd / contracts)
    ln_markup = math.log(price / a_prod)
    curve = curve_markup(u)
    yes_props = [r for r in leg_rows if r["cls"] in ("PROT_YES", "YES_PROP")]
    return {
        "ts_pt": ts.isoformat(),
        "ticket_tag": ticket_tag,
        "stake_usd": round(stake_usd, 2),
        "contracts": contracts,
        "n_legs": len(asks),
        "n_games": n_games,
        "legs_per_game": round(len(asks) / max(n_games, 1), 2),
        "posted_mult": round(1.0 / a_prod, 1),
        "price": price,
        "ln_markup": round(ln_markup, 4),
        "curve_markup": round(curve, 4),
        "resid": round(ln_markup - curve, 4),
        "n_recheck_fail": sum(1 for r in leg_rows if r["recheck_fail"]),
        "n_early": sum(1 for r in leg_rows if r["early_flag"]),
        # Standing rules: both must be True; False is an audit error, not a choice.
        "protected_picks": protected_picks,
        "all_yes_props_prot": all(r["prot"] for r in yes_props),
        "won": None,
    }


def append_jsonl(path: str, rows: Iterable[dict]) -> None:
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")


def gap_vs_mid(rows: list[dict], flag: Optional[str] = None) -> dict:
    """Post-mortem: hit rate minus mid for graded rows, optionally for one flag."""
    graded = [r for r in rows if r.get("result") in (0, 1) and r.get("p_leg") is not None]
    if flag is not None:
        graded = [r for r in graded if r.get(flag)]
    n = len(graded)
    if n == 0:
        return {"n": 0, "hit": None, "mid": None, "gap_pp": None}
    hit = sum(r["result"] for r in graded) / n
    mid = sum(r["p_leg"] for r in graded) / n
    return {"n": n, "hit": round(hit, 4), "mid": round(mid, 4), "gap_pp": round(100 * (hit - mid), 2)}
