#!/usr/bin/env python3
"""CLA-665 shadow gate: harvest coverage x live/sharp state (schema cla665.cov_live.v1).

RESEARCH PROTOTYPE. NOT EXECUTED in the worker (python script runs are refused
there). Stdlib only. Reads candidate legs and quote/news snapshots that the caller
passes in; it never touches a database, the network, Kalshi orders or RFQs.

Design rule (from CLA-201/291/389/480/572/665): coverage NEVER shifts p and
NEVER vetoes. It is logged so the pre-bet audit and the post-mortem can stratify.
The live/sharp checks below are the ones earlier briefs already validated
(CLA-635/640/641/644/645/651/653/658); this module only evaluates them per leg,
reports NOT_EVALUATED when inputs are missing, and attaches coverage context.
"""
from __future__ import annotations

import bisect
import json
from dataclasses import asdict, dataclass, field
from typing import Iterable, Optional

SCHEMA = "cla665.cov_live.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# Thresholds (fixed before any forward data; see report section 5)
STEAM_BIN = 0.02            # Kalshi first->now mid move that counts as steam
STEAM_BLOCK = 0.04          # unabsorbed steam against the leg -> block (CLA-640)
STEAM60_BIN = 0.03          # 60-minute move bin used by the placed-leg panels
QUOTE_AGE_REQUOTE_MIN = 90  # last quote older than this -> re-quote (CLA-629/658)
NEWS_HOLD_MIN = 20          # same-team Out news this fresh -> hold and re-quote
BOOK_STAMP_MAX_MIN = 30     # book consensus older than this -> NOT_EVALUATED
MAX_WIDTH = 0.05            # tight-quote screen used by every panel
MIN_BID = 0.30              # one-sided book trap (CLA-637)
PROT_YES_MIN_MID = 0.96     # *PROT YES rule from earlier briefs (CLA-276/296)
LIVE_P_CAP = 0.85           # in-play legs hit ~85% whatever the ask (CLA-644)


@dataclass
class Leg:
    ticker: str             # e.g. KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-10
    side: str               # "yes" | "no"
    sport: str
    cls: str                # PROT_FLOOR_YES, TAIL_TOTAL_NO, ...
    tip_ts: int             # epoch seconds, true UTC
    bid: float
    ask: float
    first_mid: Optional[float] = None
    mid_60: Optional[float] = None
    last_quote_ts: Optional[int] = None
    book_p_now: Optional[float] = None     # devigged consensus, Odds API
    book_p_60: Optional[float] = None
    book_stamp_ts: Optional[int] = None    # bookmaker last_update, not poll time
    same_team_out_ts: Optional[int] = None # latest ESPN Out event, same team
    live_p: Optional[float] = None         # in-play model p, if any

    @property
    def game_token(self) -> str:
        return self.ticker.split("-")[1]

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0


@dataclass
class ShadowRow:
    schema: str
    decided_at: int
    ticker: str
    side: str
    sport: str
    cls: str
    game_token: str
    # coverage context (annotation only)
    gmb_asof: int
    gq_asof: int
    sport_flag: bool
    harvest_live_threads_hi: int
    # live/sharp state
    lead_min: float
    in_play: bool
    mid: float
    width: float
    steam_k: Optional[float]
    steam_k_bin: str
    steam60: Optional[float]
    quote_age_min: Optional[float]
    book_move60: Optional[float]
    book_age_min: Optional[float]
    news_age_min: Optional[float]
    # decisions
    p_leg: float
    p_shift_cov: float = 0.0
    checks: dict = field(default_factory=dict)
    action: str = "PASS"     # PASS | REQUOTE | HOLD | BLOCK
    reasons: list = field(default_factory=list)


def gmb_asof(first_seen_by_ticker: dict[str, int], at_ts: int) -> int:
    """Distinct market tickers for the game whose first quote is <= at_ts.
    The end-of-day count leaks markets listed later (CLA-665 section 3.6)."""
    times = sorted(first_seen_by_ticker.values())
    return bisect.bisect_right(times, at_ts)


def tercile(value: int, same_sport_date_values: list[int]) -> int:
    v = sorted(same_sport_date_values)
    n = len(v)
    if n == 0:
        return 0
    lo, hi = v[n // 3], v[(2 * n) // 3]
    return 1 if value < lo else (2 if value < hi else 3)


def evaluate(leg: Leg, now_ts: int, gmb: int, gq: int, sport_flag: bool,
             harvest_live_hi: int) -> ShadowRow:
    if leg.sport not in CORE_SPORTS:
        raise ValueError("non-core sport")
    lead = (leg.tip_ts - now_ts) / 60.0
    in_play = lead <= 0          # recomputed at submit time, never read from pool
    mid, width = leg.mid, leg.ask - leg.bid
    sk = None if leg.first_mid is None else mid - leg.first_mid
    # mids are side-specific (NO mid = 1 - YES mid), so negative = against this leg
    skb = "NOT_EVALUATED" if sk is None else (
        "against" if sk <= -STEAM_BIN else ("with" if sk >= STEAM_BIN else "flat"))
    s60 = None if leg.mid_60 is None else mid - leg.mid_60
    qage = None if leg.last_quote_ts is None else (now_ts - leg.last_quote_ts) / 60.0
    bage = None if leg.book_stamp_ts is None else (now_ts - leg.book_stamp_ts) / 60.0
    bmove = None
    if leg.book_p_now is not None and leg.book_p_60 is not None and bage is not None \
            and bage <= BOOK_STAMP_MAX_MIN:
        bmove = leg.book_p_now - leg.book_p_60
    nage = None if leg.same_team_out_ts is None else (now_ts - leg.same_team_out_ts) / 60.0

    p = mid                                   # the mid is the leg probability
    if in_play:
        p = min(p, leg.live_p if leg.live_p is not None else LIVE_P_CAP)

    row = ShadowRow(SCHEMA, now_ts, leg.ticker, leg.side, leg.sport, leg.cls,
                    leg.game_token, gmb, gq, sport_flag, harvest_live_hi, round(lead, 1),
                    in_play, round(mid, 4), round(width, 4), sk, skb, s60, qage, bmove,
                    bage, nage, round(p, 4))
    c, why = row.checks, row.reasons

    c["width"] = "PASS" if width <= MAX_WIDTH + 1e-9 else "FAIL"
    c["bid_floor"] = "PASS" if leg.bid >= MIN_BID else "FAIL"
    c["prot_yes"] = ("PASS" if (leg.cls != "PROT_FLOOR_YES" or mid >= PROT_YES_MIN_MID)
                     else "FAIL")
    c["quote_age"] = ("NOT_EVALUATED" if qage is None else
                      ("PASS" if qage <= QUOTE_AGE_REQUOTE_MIN else "REQUOTE"))
    c["kalshi_steam"] = ("NOT_EVALUATED" if sk is None else
                         ("BLOCK" if sk <= -STEAM_BLOCK else "PASS"))
    c["book_steam"] = ("NOT_EVALUATED" if bmove is None else
                       ("REQUOTE" if bmove <= -STEAM60_BIN and (s60 is None or s60 > -STEAM60_BIN / 2)
                        else "PASS"))
    c["news"] = ("NOT_EVALUATED" if nage is None else
                 ("HOLD" if nage <= NEWS_HOLD_MIN else "PASS"))
    c["in_play"] = ("PASS" if not in_play else
                    ("PASS" if leg.live_p is not None else "LIVE_P_CAPPED"))
    c["coverage"] = "ANNOTATE_ONLY"           # never a gate (sections 3-4)

    order = {"FAIL": 4, "BLOCK": 4, "HOLD": 3, "REQUOTE": 2}
    worst = max((order.get(v, 0) for v in c.values()), default=0)
    row.action = {4: "BLOCK", 3: "HOLD", 2: "REQUOTE"}.get(worst, "PASS")
    why.extend(k for k, v in c.items() if order.get(v, 0) > 0)
    return row


def run(legs: Iterable[Leg], now_ts: int, first_seen: dict[str, dict[str, int]],
        sport_flags: dict[str, bool], harvest_live_hi: dict[str, int]) -> list[dict]:
    legs = list(legs)
    g = {l.ticker: gmb_asof(first_seen.get(l.game_token, {}), now_ts) for l in legs}
    by_sport: dict[str, list[int]] = {}
    for l in legs:
        by_sport.setdefault(l.sport, []).append(g[l.ticker])
    out = []
    for l in legs:
        row = evaluate(l, now_ts, g[l.ticker], tercile(g[l.ticker], by_sport[l.sport]),
                       sport_flags.get(l.sport, False), harvest_live_hi.get(l.sport, 0))
        assert row.p_shift_cov == 0.0
        out.append(asdict(row))
    return out


if __name__ == "__main__":
    # Fixture: one NHL tail-total NO, quote 100 min old, steam -0.05 -> BLOCK.
    t = 1_800_000_000
    leg = Leg("KXNHLTOTAL-26DEC21BOSTOR-10", "no", "nhl", "TAIL_TOTAL_NO",
              tip_ts=t + 3 * 3600, bid=0.92, ask=0.93, first_mid=0.975,
              last_quote_ts=t - 6000)
    rows = run([leg], t, {"26DEC21BOSTOR": {"A": t - 9000, "B": t + 60}},
               {"nhl": True}, {"nhl": 0})
    r = rows[0]
    assert r["gmb_asof"] == 1 and r["action"] == "BLOCK", r
    assert r["checks"]["quote_age"] == "REQUOTE" and r["p_shift_cov"] == 0.0
    print(json.dumps(r, indent=1))
