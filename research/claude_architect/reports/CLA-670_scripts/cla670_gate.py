"""CLA-670 gate prototype (research only, NOT executed in the runner).

Revision of CLA-640 G640:
  * marginal need from the empirical RFQ price curve r(A) = P/A (replaces flat f)
  * steam against (ADV / u <= -0.04) -> REQUOTE + HOLD one poll, no p change
  * shadow U85 (asks 0.80-0.85: p = ask - 0.04) and shadow live haircut (4c)
  * ticket-level EV per dollar and the two-half split alternative (display only)

Never places orders, never sends RFQs, never reads any database.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

SCHEMA = "cla670.marginal_add_live.v2"

# (ln posted, ln r) knots: band medians of P/A on Dec 1-25 2026 fills.
# Refit weekly, walk-forward, from earlier-day fills only.
KNOTS = [(1.19, 0.0227), (2.61, 0.162), (4.20, 0.323), (5.09, 0.435), (6.93, 0.813)]
TAIL_SLOPE = 0.206

MAX_QUOTE_AGE_S = 300
MAX_WIDTH = 0.05
MAX_BOOK_AGE_S = 600
MAX_INJ_EDITION_AGE_S = 900
TAU = 0.02
LIVE_HAIRCUT = 0.04
U85_HAIRCUT = 0.04
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}


def ln_r(A: float) -> float:
    x = math.log(1.0 / A)
    if x <= KNOTS[0][0]:
        return KNOTS[0][1] * x / KNOTS[0][0]
    if x >= KNOTS[-1][0]:
        return KNOTS[-1][1] + (x - KNOTS[-1][0]) * TAIL_SLOPE
    for (x0, y0), (x1, y1) in zip(KNOTS, KNOTS[1:]):
        if x0 <= x < x1:
            return y0 + (x - x0) * (y1 - y0) / (x1 - x0)
    raise ValueError(A)


def r_hat(A: float) -> float:
    return math.exp(ln_r(A))


def need_curve(ask: float, A_base: float) -> float:
    """Break-even hit probability for adding a leg at `ask` to a base with ask product A_base."""
    return ask * math.exp(ln_r(A_base * ask) - ln_r(A_base))


def ticket_ev_per_dollar(p_hats: list[float], asks: list[float]) -> float:
    A = math.prod(asks)
    return math.prod(p_hats) / (A * r_hat(A))


def split_ev_per_dollar(legs: list[tuple[str, float, float]]) -> float:
    """legs: (ticker, p_hat, ask). Deterministic split: sort by ticker, cut at midpoint."""
    legs = sorted(legs)
    h = len(legs) // 2
    halves = [legs[:h], legs[h:]]
    return 0.5 * sum(ticket_ev_per_dollar([l[1] for l in hv], [l[2] for l in hv]) for hv in halves)


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    cls: str                      # PROT_YES, TAIL_NO, TEAM_YES, PLAYER_NO, ...
    ask: float
    bid: float
    quote_age_s: int
    phase: str                    # PRE / LIVE
    is_yes_player_prop: bool = False
    is_prot_series: bool = False
    is_player_no_ceiling: bool = False
    own_status_changed_after_quote: bool = False
    injury_edition_age_s: int | None = None
    minutes_to_tip: float | None = None
    book_p_open: float | None = None
    book_p_now: float | None = None
    book_age_s: int | None = None
    kalshi_mid_open: float | None = None


@dataclass
class Ctx:
    A_base: float
    stake: float
    protected_picks_on: bool = True
    live_requested: bool = False
    safer_rung_capped: bool = False
    tags: list[str] = field(default_factory=list)


def decide(L: Leg, C: Ctx, t: int) -> dict:
    tags: list[str] = []
    mid = (L.ask + L.bid) / 2
    width = L.ask - L.bid
    row = {"schema": SCHEMA, "ticker": L.ticker, "side": L.side, "sport": L.sport, "cls": L.cls,
           "t": t, "phase": L.phase, "ask": L.ask, "mid": mid, "width": width,
           "quote_age_s": L.quote_age_s, "book_p_open": L.book_p_open, "book_p_now": L.book_p_now,
           "book_age_s": L.book_age_s, "A_base": C.A_base}

    def out(action: str, **kw) -> dict:
        row.update(kw)
        row["tags"] = tags
        row["action"] = action
        return row

    # 0 hard standing orders
    if L.sport not in CORE6 or L.sport == "ncaab":
        tags.append("SPORT_BLOCK"); return out("BLOCK")
    if L.is_yes_player_prop and not L.is_prot_series:
        tags.append("YES_PROP_NOT_PROT"); return out("BLOCK")
    if L.cls == "PROT_YES" and L.ask < 0.96:
        tags.append("PROT_UNDER_96"); return out("BLOCK")
    if L.is_player_no_ceiling:
        tags.append("PLAYER_NO_CEILING"); return out("BLOCK")
    if not C.protected_picks_on:
        tags.append("PROTECTED_PICKS_OFF"); return out("BLOCK")
    if C.safer_rung_capped:
        tags.append("SWITCH_PLAYER"); return out("BLOCK")
    if L.phase == "LIVE" and not C.live_requested:
        tags.append("LIVE_NOT_REQUESTED"); return out("BLOCK")

    # 1 freshness
    if L.quote_age_s > MAX_QUOTE_AGE_S or width > MAX_WIDTH:
        tags.append("STALE_OR_WIDE"); return out("REQUOTE")
    if L.own_status_changed_after_quote:
        tags.append("OWN_NEWS"); return out("REQUOTE")
    if (L.cls == "PROT_YES" and L.minutes_to_tip is not None and L.minutes_to_tip <= 90
            and (L.injury_edition_age_s is None or L.injury_edition_age_s > MAX_INJ_EDITION_AGE_S)):
        tags.append("INJURY_EDITION_STALE"); return out("REQUOTE")
    if L.book_p_now is not None and (L.book_age_s is None or L.book_age_s > MAX_BOOK_AGE_S):
        tags.append("BOOK_STALE"); return out("REQUOTE")

    # 2 steam -> requote/hold (CLA-670: real-leg walk-forward null, so no p shift)
    u = None
    if None not in (L.book_p_open, L.book_p_now, L.kalshi_mid_open):
        u = (L.book_p_now - L.book_p_open) - (mid - L.kalshi_mid_open)
    adv = (L.book_p_open is not None and L.book_p_now is not None
           and (L.book_p_now - L.book_p_open) <= -0.02 and (L.book_p_now - L.ask) <= -0.04)
    row["u"], row["adv"] = u, adv
    if adv or (u is not None and u <= -0.04):
        tags.append("ADV"); return out("REQUOTE")
    if u is not None and u >= 0.02:
        tags.append("STEAM_FOR")

    # 3 probability (shadow arms logged, not used)
    p = mid
    p_u85 = (L.ask - U85_HAIRCUT) if 0.80 <= L.ask < 0.85 else None
    if p_u85 is not None:
        tags.append("U85")
    p_live = None
    if L.phase == "LIVE":
        p_live = mid - LIVE_HAIRCUT
        p = p_live
        tags.append("LIVE_HAIRCUT")

    # 4 price
    need = need_curve(L.ask, C.A_base)
    cost = 1 - p / need
    row.update({"r_hat_base": r_hat(C.A_base), "r_hat_with": r_hat(C.A_base * L.ask),
                "need_curve": need, "p_hat": p, "p_hat_u85": p_u85, "p_hat_live": p_live,
                "cost_pct": 100 * cost, "cost_dollars": C.stake * max(cost, 0.0)})
    if p >= need:
        return out("ADD")
    if cost <= TAU:
        return out("ADD_COSTED")
    return out("REJECT_COST")


if __name__ == "__main__":
    assert abs(need_curve(0.9, 1 / 30) - 0.910) < 0.003
    assert abs(need_curve(0.9, 1 / 1000) - 0.920) < 0.003
    demo = Leg(ticker="KXNBATOTAL-26DEC30AAABBB-240", side="no", sport="nba", cls="TAIL_NO",
               ask=0.90, bid=0.88, quote_age_s=40, phase="PRE", minutes_to_tip=100,
               book_p_open=0.89, book_p_now=0.85, book_age_s=120, kalshi_mid_open=0.89)
    r = decide(demo, Ctx(A_base=0.01, stake=2.50), t=0)
    assert r["action"] == "REQUOTE" and "ADV" in r["tags"], r
    print(r)
