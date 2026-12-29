"""CLA-640 shadow gate: marginal effect of adding one leg x live/sharp/injury state.

Research prototype only. NOT executed in the authoring run (python3 was refused in the
parallel runner); every number in the report came from the inline jq programs in README.md.
It places nothing, sends no RFQ, opens no database and reads no credentials.

Decision for one candidate leg L being added to a base ticket B:
    c     = A_base / (A_base + f_hat)            credit (CLA-266/547 dollar-floor model)
    need  = c * ask + 1 - c                      break-even hit probability of L
    p_hat = fresh Kalshi mid, adjusted by the live/sharp layer below
    cost  = 1 - p_hat / need                     share of ticket EV the add gives up
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional
import json

SCHEMA = "cla640.marginal_add_live.v1"
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
F_HAT_DEFAULT = 0.0016          # $/contract dollar floor, CLA-266 walk-forward value entering late Dec
KALSHI_QUOTE_MAX_AGE_S = 300    # re-quote if the leg's Kalshi quote is older than 5 min
BOOK_SNAPSHOT_MAX_AGE_S = 600   # Odds API 5M feed: two missed polls = stale
INJURY_EDITION_MAX_AGE_S = 900  # inside T-90 (CLA-114 T6)
WIDTH_MAX = 0.05                # CLA-125 quote-width filter
STEAM_BLOCK = -0.04             # unabsorbed book move against the leg (prob units)
STEAM_SHIFT = -0.02             # shift p_hat to the book between -4c and -2c
STEAM_BOOST_TAG = 0.02          # tag only; never raises p_hat
LIVE_HAIRCUT = 0.04             # shadow: live placements hit ~3.6 pp under the live ask
TAU_DEFAULT = 0.02              # per-leg EV budget for "costed" adds when Blaine asks for a rung
PROT_YES_MIN_ASK = 0.96


@dataclass
class Leg:
    ticker: str
    side: str                    # "yes" / "no"
    sport: str
    cls: str                     # PROT_YES, PLAYER_NO, TAIL_NO, TOTAL_YES, TEAM_YES, PLAYER_YES_STD
    bid: float
    ask: float
    quote_ts: int                # epoch s of the Kalshi quote
    game_id: str
    tip_ts: int
    is_prot_series: bool = False
    # sharp-book layer (game-level legs; props when a book prop line exists)
    book_p_open: Optional[float] = None      # devigged book prob of THIS leg at day open
    book_p_now: Optional[float] = None       # latest devigged book prob
    book_ts: Optional[int] = None
    kalshi_mid_open: Optional[float] = None  # Kalshi mid at the book-open timestamp
    # injury layer
    own_status_changed_after_quote: bool = False
    teammate_out_unpriced: bool = False      # official Out stamp < 20 min ago, own mid unchanged since
    injury_edition_ts: Optional[int] = None
    # live layer
    in_game: bool = False
    pregame_mid: Optional[float] = None


@dataclass
class Base:
    ask_product: float           # A_base: product of current asks of legs already on the ticket
    games: dict = field(default_factory=dict)   # game_id -> legs already on ticket
    protected_picks: bool = True
    stake: float = 0.0


@dataclass
class Decision:
    schema: str
    ticker: str
    side: str
    sport: str
    cls: str
    t: int
    phase: str
    ask: float
    mid: float
    width: float
    quote_age_s: int
    book_age_s: Optional[int]
    unabsorbed_steam: Optional[float]
    credit: float
    need: float
    p_hat: float
    margin_pp: float
    cost_pct: float
    cost_dollars: float
    same_game_legs: int
    tags: list
    action: str                  # ADD | ADD_COSTED | REQUOTE | BLOCK | REJECT_COST


def credit(a_base: float, f_hat: float = F_HAT_DEFAULT) -> float:
    return a_base / (a_base + f_hat)


def need(c: float, ask: float) -> float:
    return c * ask + 1.0 - c


def decide(leg: Leg, base: Base, now: int, f_hat: float = F_HAT_DEFAULT,
           tau: float = TAU_DEFAULT, live_ok: bool = False) -> Decision:
    tags: list = []
    mid = (leg.bid + leg.ask) / 2.0
    width = leg.ask - leg.bid
    q_age = now - leg.quote_ts
    b_age = (now - leg.book_ts) if leg.book_ts is not None else None
    phase = "LIVE" if (leg.in_game or now >= leg.tip_ts) else "PRE"
    sg = int(base.games.get(leg.game_id, 0))
    action = None

    # 0. standing-order compliance (hard blocks; unchanged rules)
    if leg.sport not in CORE6:
        action, tags = "BLOCK", tags + ["NOT_CORE6"]
    elif leg.sport == "ncaab":
        action, tags = "BLOCK", tags + ["NCAAB_LIVE_EXCLUDED"]
    elif leg.cls in ("PROT_YES", "PLAYER_YES_STD") and not leg.is_prot_series:
        action, tags = "BLOCK", tags + ["YES_PROP_NOT_PROT"]
    elif leg.cls == "PROT_YES" and leg.ask < PROT_YES_MIN_ASK:
        action, tags = "BLOCK", tags + ["PROT_YES_UNDER_96C"]
    elif leg.cls == "PLAYER_NO":
        action, tags = "BLOCK", tags + ["PLAYER_NO_CEILING"]
    elif not base.protected_picks:
        action, tags = "BLOCK", tags + ["PROTECTED_PICKS_OFF"]
    if phase == "LIVE" and not live_ok and action is None:
        action, tags = "BLOCK", tags + ["LIVE_NOT_REQUESTED"]

    # 1. freshness
    if action is None:
        if q_age > KALSHI_QUOTE_MAX_AGE_S or width > WIDTH_MAX + 1e-9:
            action, tags = "REQUOTE", tags + ["KALSHI_STALE_OR_WIDE"]
        elif leg.own_status_changed_after_quote:
            action, tags = "REQUOTE", tags + ["OWN_NEWS_AFTER_QUOTE"]
        elif (leg.tip_ts - now) <= 5400 and leg.cls in ("PROT_YES", "PLAYER_YES_STD") and (
                leg.injury_edition_ts is None or now - leg.injury_edition_ts > INJURY_EDITION_MAX_AGE_S):
            action, tags = "REQUOTE", tags + ["INJURY_EDITION_STALE"]
        elif leg.book_p_now is not None and b_age is not None and b_age > BOOK_SNAPSHOT_MAX_AGE_S:
            action, tags = "REQUOTE", tags + ["BOOK_SNAPSHOT_STALE"]

    # 2. p_hat
    p_hat = mid
    u = None
    if leg.book_p_now is not None and leg.book_p_open is not None and leg.kalshi_mid_open is not None:
        u = (leg.book_p_now - leg.book_p_open) - (mid - leg.kalshi_mid_open)
        if u <= STEAM_BLOCK and action is None:
            action, tags = "BLOCK", tags + ["STEAM_AGAINST_UNABSORBED"]
        elif u <= STEAM_SHIFT:
            p_hat = mid + u
            tags.append("STEAM_SHIFT")
        elif u >= STEAM_BOOST_TAG:
            tags.append("SHADOW_STEAM_FOR")
    if leg.teammate_out_unpriced:
        tags.append("SHADOW_TM_OUT_UNPRICED")
    if phase == "LIVE":
        p_hat = p_hat - LIVE_HAIRCUT
        tags.append("LIVE_HAIRCUT")
    if sg > 0:
        tags.append("SAME_GAME_ADD")

    # 3-4. credit, need, cost
    c = credit(base.ask_product, f_hat)
    nd = need(c, leg.ask)
    margin = p_hat - nd
    cost = 1.0 - p_hat / nd
    if action is None:
        if margin >= 0:
            action = "ADD"
        elif cost <= tau:
            action = "ADD_COSTED"
        else:
            action = "REJECT_COST"
    return Decision(SCHEMA, leg.ticker, leg.side, leg.sport, leg.cls, now, phase, leg.ask,
                    round(mid, 4), round(width, 4), int(q_age), b_age,
                    None if u is None else round(u, 4), round(c, 4), round(nd, 4),
                    round(p_hat, 4), round(100 * margin, 2), round(100 * cost, 2),
                    round(base.stake * max(cost, 0.0), 2), sg, tags, action)


def maker_flight(mult_without: float, mult_with: float, ask: float, c_hat: float,
                 tol: float = 0.15) -> bool:
    """GB-145 check after re-quoting with the leg: realized credit far below c_hat
    means the best maker left or haircut the add. Drop the leg."""
    import math
    c_obs = (math.log(mult_with) - math.log(mult_without)) / math.log(1.0 / ask)
    return c_obs < c_hat - tol


def protected_survival_factor(p: float, w0: float, w1: float) -> float:
    """1-miss (Protected Picks) ticket: survival multiplies by p + (1-p) * w0/(w0+w1),
    w0 = P(no miss), w1 = P(exactly one miss) of the base. Unvalidated on 1-miss fills."""
    return p + (1.0 - p) * (w0 / (w0 + w1))


def dabble_slot_rank(legs: list[Leg], now: int) -> list[tuple[float, str]]:
    """Dabble: fixed per-leg odds, so credit is 1 and the 16th slot goes to the highest
    adjusted p_hat. Blocks (steam against, own news) are removed. Slip stays at 16."""
    out = []
    base = Base(ask_product=1.0, protected_picks=True)
    for lg in legs:
        d = decide(lg, base, now, f_hat=0.0)
        if d.action in ("ADD", "ADD_COSTED", "REJECT_COST"):
            out.append((d.p_hat, lg.ticker))
    return sorted(out, reverse=True)


if __name__ == "__main__":
    demo = Leg(ticker="KXNHLTOTAL-DEMO-9:no", side="no", sport="nhl", cls="TAIL_NO", bid=0.91,
               ask=0.93, quote_ts=1_000_000, game_id="G1", tip_ts=1_010_000,
               book_p_open=0.92, book_p_now=0.87, book_ts=1_000_000, kalshi_mid_open=0.92)
    print(json.dumps(asdict(decide(demo, Base(ask_product=0.004, stake=2.5), now=1_000_100))))
