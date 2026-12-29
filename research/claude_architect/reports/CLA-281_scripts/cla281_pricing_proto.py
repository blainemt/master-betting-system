"""CLA-281 prototype: B. Pricing, Devigging & Execution (shadow only).

Research prototype. It never places orders, never sends or accepts RFQs, never
opens a database and never imports production code. Every output row carries
action="shadow_only".

Not executed in the research runner (python3 is refused there). The arithmetic
mirrors the inline jq programs in README.md; test_cla281_pricing_proto.py
asserts the golden values those programs produced. Run the tests first:

    python3 -m unittest research/claude_architect/reports/CLA-281_scripts/test_cla281_pricing_proto.py

Inputs are plain dicts so the parlay builder, the Dabble 16-leg builder and the
pre-bet audit can call it without new dependencies.
"""
from __future__ import annotations

import bisect
import math
from typing import Iterable, Optional

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
KALSHI_TICKET_EXCLUDED = {"ncaab"}  # standing order: no NCAAB legs on live tickets
TIGHT_MAX_WIDTH = 0.05              # CLA-125 / CLA-174: mids on wider quotes are not probabilities
EMPTY_BOOK_BID = 0.30               # CLA-213: own-side bid under 30c means an empty book
WORST_ASK_MARKUP = 0.02             # fair price + 2c, rounded up to the cent
MODEL_GAP_FLAG_PP = 3.0             # cal_p more than 3 pp above the tight mid
TAIL_NORMAL_GAP_FLAG_PP = 2.0       # line-centred normal more than 2 pp above the table
TAIL_MIN_TABLE_N = 300              # earlier games required before a table is trusted at 90%+
TIERS = ((0.96, "T96"), (0.90, "T90"), (0.85, "T85"))
SCHEMA_LEG = "cla281.price_leg.v1"
SCHEMA_TAIL = "cla281.tail_leg.v1"
SCHEMA_TICKET = "cla281.price_ticket.v1"
SCHEMA_DABBLE = "cla281.dabble_slip.v1"


# --------------------------------------------------------------------------
# Devig of a two-sided Kalshi quote
# --------------------------------------------------------------------------
# For a leg bought on side S, `ask` is S's ask and `bid` is S's bid, so the
# other side's ask is 1 - bid. The two asks sum to 1 + width (the overround).

def devig_proportional(ask: float, bid: float) -> float:
    other_ask = 1.0 - bid
    return ask / (ask + other_ask)


def devig_power(ask: float, bid: float, iters: int = 60) -> float:
    """Solve ask**k + other_ask**k = 1 for k > 0 (bisection), return ask**k."""
    other_ask = 1.0 - bid
    if ask <= 0 or other_ask <= 0:
        return ask
    lo, hi = 0.01, 20.0
    for _ in range(iters):
        k = 0.5 * (lo + hi)
        s = ask ** k + other_ask ** k
        if s > 1.0:
            lo = k
        else:
            hi = k
    return ask ** (0.5 * (lo + hi))


def tight_mid(ask: Optional[float], bid: Optional[float]) -> Optional[float]:
    if ask is None or bid is None:
        return None
    width = ask - bid
    if width < 0 or width > TIGHT_MAX_WIDTH + 1e-9:
        return None
    return 0.5 * (ask + bid)


def tier_of(p: Optional[float], tight: bool) -> str:
    if p is None:
        return "UNPRICED"
    if not tight:
        return "WIDE"
    for floor, name in TIERS:
        if p >= floor - 1e-12:
            return name
    return "BELOW85"


def worst_acceptable_ask(fair: float) -> float:
    return math.ceil(round((fair + WORST_ASK_MARKUP) * 100.0, 6)) / 100.0


# --------------------------------------------------------------------------
# Leg pricing (Kalshi props and game lines)
# --------------------------------------------------------------------------

def price_leg(leg: dict) -> dict:
    """leg keys: ticker, sport, side ('yes'|'no'), leg_class, ask, bid,
    cal_p (optional), model_p (optional), slate, is_prot (optional),
    is_player_prop (optional, default True for floor_yes/ceiling_no)."""
    sport = (leg.get("sport") or "").lower()
    side = (leg.get("side") or "yes").lower()
    ask, bid = leg.get("ask"), leg.get("bid")
    ticker = leg.get("ticker", "")
    is_prot = bool(leg.get("is_prot")) or "PROT" in ticker.split("-")[0]
    leg_class = leg.get("leg_class")
    is_prop = leg.get("is_player_prop", leg_class in ("floor_yes", "ceiling_no"))
    flags = []

    mid = tight_mid(ask, bid)
    tight = mid is not None
    if ask is None:
        p_leg, src = None, "none"
    elif tight:
        p_leg, src = mid, "kalshi_mid_tight"
    elif bid is not None:
        p_leg, src = 0.5 * (ask + bid), "kalshi_mid_wide"
    else:
        p_leg, src = None, "none"

    if ask is not None and bid is None:
        flags.append("NO_BID")
    if ask is not None and bid is not None and not tight:
        flags.append("WIDE_QUOTE")
    if bid is not None and bid < EMPTY_BOOK_BID:
        flags.append("EMPTY_BOOK_BID_LT_30")
    if sport not in CORE_SPORTS:
        flags.append("SPORT_NOT_CORE")
    prot_required = bool(is_prop and side == "yes")
    if prot_required and not is_prot:
        flags.append("PLACE_PROT_TWIN")  # price from the standard twin, buy the *PROT twin

    p_prop = devig_proportional(ask, bid) if (ask is not None and bid is not None) else None
    p_power = devig_power(ask, bid) if (ask is not None and bid is not None) else None
    cal_p = leg.get("cal_p")
    model_gap_pp = None
    if cal_p is not None and p_leg is not None:
        model_gap_pp = round(100.0 * (cal_p - p_leg), 2)
        if model_gap_pp >= MODEL_GAP_FLAG_PP:
            flags.append("MODEL_ABOVE_MID_3PP")

    return {
        "schema": SCHEMA_LEG, "shadow_only": True, "action": "shadow_only",
        "leg": f"{ticker}:{side}", "ticker": ticker, "sport": sport, "side": side,
        "leg_class": leg_class, "is_prot": is_prot, "prot_required": prot_required,
        "slate": leg.get("slate"), "ask": ask, "bid": bid,
        "width_c": None if (ask is None or bid is None) else round(100 * (ask - bid)),
        "tight": tight, "mid": mid,
        "p_prop": None if p_prop is None else round(p_prop, 4),
        "p_power": None if p_power is None else round(p_power, 4),
        "p_leg": p_leg if tight else None,       # only tight mids are leg probabilities
        "p_src": src, "tier": tier_of(p_leg, tight),
        "fair_price": p_leg if tight else None,
        "worst_ask": worst_acceptable_ask(p_leg) if tight else None,
        "half_spread_c": None if not tight else round(50 * (ask - bid), 2),
        "ln_ask_over_mid": None if not tight else round(math.log(ask / mid), 4),
        "cal_p": cal_p, "model_p": leg.get("model_p"), "model_gap_pp": model_gap_pp,
        "flags": flags,
        "kalshi_ok": sport in CORE_SPORTS and sport not in KALSHI_TICKET_EXCLUDED,
        "dabble_ref_p": p_leg if tight else None,
        "result": leg.get("result"),
    }


# --------------------------------------------------------------------------
# Tail totals and tail spreads: line-relative table (earlier games only)
# --------------------------------------------------------------------------

class LineTable:
    """Residuals r = outcome - line from games settled before the slate date.
    Totals: outcome = final total, line = closing (effective) total.
    Spreads: outcome = favourite margin, line = closing spread (favourite +).
    """

    def __init__(self, residuals: Iterable[float]):
        self.r = sorted(float(x) for x in residuals)
        self.n = len(self.r)

    def p_le(self, x: float) -> Optional[float]:
        """P(r <= x) with ties counted half."""
        if self.n == 0:
            return None
        lo = bisect.bisect_left(self.r, x)
        hi = bisect.bisect_right(self.r, x)
        return (lo + 0.5 * (hi - lo)) / self.n

    def p_ge(self, x: float) -> Optional[float]:
        """P(r >= x) with ties counted half."""
        if self.n == 0:
            return None
        lo = bisect.bisect_left(self.r, x)
        hi = bisect.bisect_right(self.r, x)
        return (self.n - hi + 0.5 * (hi - lo)) / self.n


def normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def tail_leg(sport: str, fam: str, line: float, thr: float, table: LineTable,
             sd: float, slate: str, game: str, outcome: Optional[float] = None) -> dict:
    """fam: T_CEIL (NO over thr), T_FLOOR (YES over thr), S_FAVCAP (favourite
    margin below thr), S_DOGCAP (favourite margin above -thr, i.e. dog +thr).
    `sd` is the per-sport outcome SD the live normal formula uses."""
    sport = sport.lower()
    x = thr - line
    if fam in ("T_CEIL", "S_FAVCAP"):
        p_table = table.p_le(x)
        p_normal = normal_cdf(x / sd)
    elif fam == "T_FLOOR":
        p_table = table.p_ge(x)
        p_normal = 1.0 - normal_cdf(x / sd)
    elif fam == "S_DOGCAP":
        p_table = table.p_ge(-thr - line)
        p_normal = 1.0 - normal_cdf((-thr - line) / sd)
    else:
        raise ValueError(fam)
    flags = []
    if sport not in CORE_SPORTS:
        flags.append("SPORT_NOT_CORE")
    if table.n < TAIL_MIN_TABLE_N:
        flags.append("THIN_TABLE")
    if p_table is not None and 100 * (p_normal - p_table) >= TAIL_NORMAL_GAP_FLAG_PP:
        flags.append("NORMAL_ABOVE_TABLE_2PP")
    # Leg probability: the table; on a thin table take the lower of table and normal.
    if p_table is None:
        p_tail = None
    elif table.n < TAIL_MIN_TABLE_N:
        p_tail = min(p_table, p_normal)
    else:
        p_tail = p_table
    eligible_90 = p_tail is not None and p_tail >= 0.90 and table.n >= TAIL_MIN_TABLE_N
    y = None
    if outcome is not None:
        if fam in ("T_CEIL", "S_FAVCAP"):
            y = int(outcome <= thr)
        elif fam == "T_FLOOR":
            y = int(outcome >= thr)
        else:
            y = int(outcome >= -thr)
    return {"schema": SCHEMA_TAIL, "shadow_only": True, "action": "shadow_only",
            "sport": sport, "slate": slate, "game": game, "fam": fam, "line": line,
            "thr": thr, "p_normal": round(p_normal, 4),
            "p_table": None if p_table is None else round(p_table, 4),
            "table_n": table.n, "p_tail": None if p_tail is None else round(p_tail, 4),
            "eligible_90": eligible_90, "flags": flags,
            "kalshi_ok": sport in CORE_SPORTS and sport not in KALSHI_TICKET_EXCLUDED,
            "result": y}


# --------------------------------------------------------------------------
# Ticket audit: Protected Picks, *PROT, spread cost, multiplier efficiency
# --------------------------------------------------------------------------

def ticket_audit(legs: list, stake_usd: float, protected_picks: Optional[bool],
                 posted_multiple: Optional[float] = None, ticket_id: str = "",
                 slate: str = "", venue: str = "kalshi") -> dict:
    """legs: price_leg() rows (tail legs may be merged in with p_leg set)."""
    flags, block = [], False
    if protected_picks is None:
        flags.append("PROTECTED_PICKS_UNKNOWN"); block = True
    elif protected_picks is False:
        flags.append("PROTECTED_PICKS_OFF"); block = True
    for lg in legs:
        if lg.get("prot_required") and not lg.get("is_prot"):
            flags.append("YES_PROP_NOT_PROT"); block = True; break
    if any(lg.get("sport") not in CORE_SPORTS for lg in legs):
        flags.append("SPORT_NOT_CORE"); block = True
    if venue == "kalshi" and any(lg.get("sport") in KALSHI_TICKET_EXCLUDED for lg in legs):
        flags.append("NCAAB_ON_KALSHI_TICKET"); block = True
    if any(not lg.get("tight") for lg in legs):
        flags.append("LEG_NOT_TIGHT")
    flags = list(dict.fromkeys(flags))

    asks = [lg["ask"] for lg in legs if lg.get("ask") is not None]
    prod_ask = math.prod(asks) if len(asks) == len(legs) and legs else None
    tight = [lg for lg in legs if lg.get("tight")]
    all_tight = bool(legs) and len(tight) == len(legs)
    prod_mid = math.prod(lg["mid"] for lg in legs) if all_tight else None
    p_ticket = prod_mid  # independence across legs; same-game legs need the copula overlay
    exp_miss = round(sum(1 - lg["p_leg"] for lg in legs), 3) if all_tight else None
    ask_mult = 1 / prod_ask if prod_ask else None
    mid_mult = 1 / prod_mid if prod_mid else None
    retention = (prod_ask and prod_mid) and prod_mid / prod_ask
    ln_spread = sum(math.log(lg["ask"] / lg["mid"]) for lg in tight) if tight else None
    ret16 = None
    if tight:
        ret16 = math.exp(-16 * ln_spread / len(tight))
    spread_cost = stake_usd * (mid_mult - ask_mult) if (mid_mult and ask_mult) else None
    haircut = posted_multiple / ask_mult if (posted_multiple and ask_mult) else None
    ret_usd = posted_multiple * p_ticket if (posted_multiple and p_ticket) else None
    weakest = sorted(({"leg": lg["leg"], "p_leg": lg["p_leg"]} for lg in legs
                      if lg.get("p_leg") is not None), key=lambda d: d["p_leg"])[:3]
    verdict = "BLOCK" if block else ("WARN" if flags else "PASS")
    return {"schema": SCHEMA_TICKET, "shadow_only": True, "action": "shadow_only",
            "ticket_id": ticket_id, "venue": venue, "slate": slate,
            "stake_usd": stake_usd, "n_legs": len(legs),
            "n_priced": sum(1 for lg in legs if lg.get("p_leg") is not None),
            "n_tight": len(tight), "all_tight": all_tight, "prod_ask": prod_ask,
            "prod_mid": prod_mid, "p_ticket": p_ticket, "exp_miss": exp_miss,
            "ask_multiple": ask_mult, "mid_multiple": mid_mult,
            "spread_retention": retention, "ln_spread_tight": ln_spread,
            "spread_retention_16": ret16, "spread_cost_usd": spread_cost,
            "posted_multiple": posted_multiple, "haircut_retention": haircut,
            "return_per_usd_at_mid": ret_usd, "weakest": weakest,
            "flags": flags, "verdict": verdict, "won": None}


# --------------------------------------------------------------------------
# Ceiling-rung exposure rule (standing order)
# --------------------------------------------------------------------------

def pick_ceiling_rung(rungs: list, exposure: dict, cap: int) -> Optional[dict]:
    """rungs: one player's NO-ceiling rungs, each {ticker, p_leg}. Returns the
    safest rung (highest p_leg). If that rung is at its exposure cap, returns
    None: the builder must switch to a different player, never a tighter rung."""
    if not rungs:
        return None
    safest = max(rungs, key=lambda r: r["p_leg"])
    if exposure.get(safest["ticker"], 0) >= cap:
        return None
    return safest


# --------------------------------------------------------------------------
# Dabble 16-leg slip check
# --------------------------------------------------------------------------

def dabble_slip(legs: list, slip_id: str = "", slate: str = "") -> dict:
    """legs: dicts with sport, p (leg probability; dabble_ref_p when a tight
    Kalshi twin exists, else the engine probability)."""
    flags = []
    if len(legs) != 16:
        flags.append("NOT_16_LEGS")
    if any((lg.get("sport") or "").lower() not in CORE_SPORTS for lg in legs):
        flags.append("SPORT_NOT_CORE")
    ps = [lg.get("p") for lg in legs]
    if any(p is None for p in ps):
        flags.append("UNPRICED_LEG")
        p_all = exp_miss = None
    else:
        p_all = math.prod(ps)
        exp_miss = round(sum(1 - p for p in ps), 3)
    return {"schema": SCHEMA_DABBLE, "shadow_only": True, "action": "shadow_only",
            "slip_id": slip_id, "slate": slate, "n_legs": len(legs),
            "p_all_hit_indep": p_all, "exp_miss": exp_miss,
            "min_p": None if p_all is None else min(ps), "flags": flags,
            "verdict": "BLOCK" if flags else "PASS"}
