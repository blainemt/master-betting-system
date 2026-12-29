"""CLA-639 shadow gate: live RFQ multiplier experiments x sharp steam x injury news x live state.

Schema: cla639.rfq_live_gate.v1. RESEARCH / SHADOW ONLY. This module never calls an API, never sends or
accepts an RFQ, never reads a database and never edits production code. It scores legs and a candidate
ticket from plain dicts and returns verdicts to be logged beside the pre-bet receipt.

Leg verdicts:   PASS | FLAG | REQUOTE | SWAP | BLOCK
Ticket verdicts: ACCEPT_OK | WARN | DEFER | TRIM | REFUSE

Every threshold below is a shadow default with its evidence tag in the CLA-639 report. Nothing here
promotes into fast_parlay_placer.py, prewarm_pool.py or Dabble slips without Blaine's sign-off.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SCHEMA = "cla639.rfq_live_gate.v1"
CORE6 = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")

# ---- thresholds (shadow defaults; see report section 6) ----
MIN_START_MIN = 10.0            # legs starting within 10 min: BLOCK (tipping window, widening books)
LATE_SLATE_OK_MIN = 60.0        # preferred window lower edge
EARLY_WARN_MIN = 360.0          # > 6 h before start: books widen (p9)
MAX_SPREAD = 0.045              # 5c+ side spread: BLOCK leg (CLA-461 width -7.0 pp; CLA-125)
EMPTY_BID = 0.30                # bid under 30c: anchor = ask (CLA-470)
PROT_MIN_ASK = 0.96             # *PROT YES under 96c under-hits (CLA-360/454/485)
STEAM_FLAG_PP = 0.02            # book move against the side since the Kalshi quote (CLA-090)
STEAM_BLOCK_PP = 0.04
KALSHI_BLOCK_C = 0.05           # Kalshi side mid fell 5c+ since pool build: re-quote the leg
SHARP_GAME_MAX_AGE_MIN = 20.0   # prewarm_pool.load_sharp_payloads max_age_min default
SHARP_PROP_MAX_AGE_MIN = 60.0   # tighter than prewarm's 720-min prop cache
INJURY_SNAPSHOT_MAX_MIN = 180.0 # ESPN tier only trusted under 3 h (CLA-300/370)
ACCEPT_REREAD_MAX_S = 15.0      # leg asks must be re-read within 15 s of accept
ACCEPT_MOVE_C = 0.02            # any leg ask moved 2c+ between build read and re-read: re-quote
HIDDEN_SPREAD_PER_LEG = 0.020   # mean ln(ask/anchor) per leg above 2%: DEFER (D28_OPEN 2.6%)
WIDE_SHARE_DEFER = 0.25         # >25% of legs 5c+ wide: DEFER
EV_MID_WARN = 0.30              # quote_mult x prod(anchor) under $0.30 per $1: WARN
KNEE_POSTED = 3000.0            # payout plateau (CLA-485)
STOP_ADD_POSTED = 300.0         # added legs stop paying (CLA-265 finding 3)
MIN_FILL_RATIO = 0.5            # existing placer gate (fast_parlay_placer.py:805)
CURVE_OUTLIER_RATIO = 0.5       # quote below half the walk-forward curve: REFUSE (maker outlier)
# knee curve frozen from CLA-639 p1 K0 (fit Dec 1-26, 223 fills): ln(posted/fill) = b0 + b1 lnF + b2 knee
CURVE_B = (0.0802, 0.0289, 0.5339)
PLATEAU_FILL = 800.0            # payout flattens near 816x net (CLA-454); never predict above it


def _f(x: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return default


def anchor_p(ask: float, bid: Optional[float]) -> float:
    """Leg probability anchor: mid if bid >= 30c, else ask (empty-book rule)."""
    if bid is None or bid < EMPTY_BID:
        return ask
    return (ask + bid) / 2.0


def curve_fill(posted: float) -> float:
    """Walk-forward knee curve: predicted fill multiple for a posted multiple."""
    lnF = math.log(max(posted, 1.0000001))
    lm = CURVE_B[0] + CURVE_B[1] * lnF + CURVE_B[2] * max(0.0, lnF - math.log(300.0))
    return min(posted / math.exp(lm), PLATEAU_FILL)


def is_player_prop(ticker: str) -> bool:
    return len(str(ticker).split("-")) >= 4


@dataclass
class LegVerdict:
    ticker: str
    side: str
    verdict: str
    reasons: List[str] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)
    anchor: Optional[float] = None
    spread: Optional[float] = None
    min_to_start: Optional[float] = None
    steam_pp: Optional[float] = None
    kalshi_move_c: Optional[float] = None


_RANK = {"PASS": 0, "FLAG": 1, "REQUOTE": 2, "SWAP": 3, "BLOCK": 4}


def _worse(a: str, b: str) -> str:
    return a if _RANK[a] >= _RANK[b] else b


def gate_leg(leg: Mapping[str, Any], *, now_s: float, venue: str = "kalshi", live_ticket: bool = False) -> LegVerdict:
    """Score one leg at RFQ build time.

    Expected keys (missing ones degrade to flags, never to a silent pass):
      ticker, side, sport, side_ask, side_bid, start_s (epoch), protected (bool),
      kalshi_mid_at_pool (side mid when the pool was built), sharp_p_now, sharp_p_at_quote
      (book no-vig probability for this side now and when the Kalshi quote last changed),
      sharp_age_min, sharp_kind ('game'|'prop'|None), injury_tier ('OUT','DOUBTFUL','Q_FRESH','Q_OLD',
      'PROBABLE','NOT_LISTED',None), injury_snapshot_age_min, live_state (dict or None).
    """
    t = str(leg.get("ticker") or "")
    side = str(leg.get("side") or "yes").lower()
    v = LegVerdict(ticker=t, side=side, verdict="PASS")

    def hit(verdict: str, reason: str):
        v.verdict = _worse(v.verdict, verdict)
        v.reasons.append(reason)

    sport = str(leg.get("sport") or "").upper()
    if sport not in CORE6:
        hit("BLOCK", "non-core sport %s" % (sport or "?"))
    if venue == "kalshi" and sport == "NCAAB":
        hit("BLOCK", "NCAAB excluded from live Kalshi tickets")
    ask, bid = _f(leg.get("side_ask")), _f(leg.get("side_bid"))
    if ask is None:
        hit("BLOCK", "no ask")
        return v
    v.anchor = round(anchor_p(ask, bid), 4)
    v.spread = round(ask - bid, 4) if bid is not None else None
    if v.spread is None or v.spread >= MAX_SPREAD:
        hit("BLOCK", "side spread %s >= 5c or empty bid" % v.spread)
    # standing rules: *PROT on every YES player prop; no player NO ceilings on Kalshi
    if venue == "kalshi" and is_player_prop(t):
        if side == "yes" and "PROT" not in t.split("-")[0]:
            hit("BLOCK", "YES player prop without *PROT")
        if side == "no":
            hit("BLOCK", "player NO ceiling (standing order)")
        if side == "yes" and "PROT" in t.split("-")[0] and ask < PROT_MIN_ASK:
            hit("SWAP", "*PROT YES ask %.2f < 0.96 (switch player, never a tighter rung)" % ask)
    # timing and live state
    st = _f(leg.get("start_s"))
    if st is None:
        hit("FLAG", "no start time")
    else:
        v.min_to_start = round((st - now_s) / 60.0, 1)
        if v.min_to_start <= 0 and not live_ticket:
            hit("BLOCK", "game started (pregame ticket)")
        elif 0 < v.min_to_start < MIN_START_MIN and not live_ticket:
            hit("BLOCK", "starts within %.0f min" % MIN_START_MIN)
        elif v.min_to_start > EARLY_WARN_MIN:
            v.flags.append("EARLY_WIDE_BOOK_RISK")
    if live_ticket:
        ls = leg.get("live_state") or {}
        age = _f(ls.get("score_age_s"))
        if not ls or age is None or age > 60:
            hit("BLOCK", "live leg without a score feed under 60 s old (stale-score trap)")
        elif not ls.get("ladder_consistent", False):
            hit("BLOCK", "live score disagrees with Kalshi ladder / previous poll")
        else:
            v.flags.append("LIVE_UNMODELED")
    # injury news
    tier = leg.get("injury_tier")
    snap = _f(leg.get("injury_snapshot_age_min"))
    if is_player_prop(t):
        if tier is None:
            v.flags.append("INJURY_UNVERIFIED")
        elif tier in ("OUT", "DOUBTFUL") and snap is not None and snap <= INJURY_SNAPSHOT_MAX_MIN:
            hit("SWAP", "player %s on a %.0f-min-old ESPN snapshot" % (tier, snap))
        elif tier == "Q_FRESH":
            hit("REQUOTE", "fresh Questionable: confirm status before the RFQ")
        if snap is not None and snap > INJURY_SNAPSHOT_MAX_MIN:
            v.flags.append("INJURY_SNAPSHOT_STALE")
    # sharp-book steam since the Kalshi quote last changed (the maker prices the displayed ask)
    sp_now, sp_q = _f(leg.get("sharp_p_now")), _f(leg.get("sharp_p_at_quote"))
    sage = _f(leg.get("sharp_age_min"))
    kind = leg.get("sharp_kind")
    max_age = SHARP_PROP_MAX_AGE_MIN if kind == "prop" else SHARP_GAME_MAX_AGE_MIN
    if sp_now is None or sp_q is None:
        v.flags.append("STEAM_UNKNOWN")
    elif sage is None or sage > max_age:
        v.flags.append("STEAM_STALE")
        if not is_player_prop(t):
            hit("REQUOTE", "booster leg needs a sharp read under %.0f min" % max_age)
    else:
        v.steam_pp = round(100 * (sp_now - sp_q), 2)
        if sp_now - sp_q <= -STEAM_BLOCK_PP:
            hit("SWAP", "book moved %.1f pp against the side since the Kalshi quote" % v.steam_pp)
        elif sp_now - sp_q <= -STEAM_FLAG_PP:
            hit("FLAG", "book moved %.1f pp against the side" % v.steam_pp)
        elif sp_now - sp_q >= STEAM_FLAG_PP:
            v.flags.append("STEAM_TOWARD_LOG_ONLY")  # never a boost: pass-through is ~1:1 (CLA-113)
    # Kalshi path since the pool was built
    km = _f(leg.get("kalshi_mid_at_pool"))
    if km is not None:
        v.kalshi_move_c = round(100 * (v.anchor - km), 1)
        if v.anchor - km <= -KALSHI_BLOCK_C:
            hit("REQUOTE", "Kalshi mid fell %.1fc since pool build" % -v.kalshi_move_c)
    return v


@dataclass
class TicketVerdict:
    schema: str
    ticket_id: str
    verdict: str
    reasons: List[str]
    n_legs: int
    posted_ask: float
    posted_anchor: float
    hidden_spread_per_leg: float
    wide_share: float
    quote_mult: Optional[float]
    curve_mult: float
    ev_per_dollar_anchor: Optional[float]
    stake_dollars: float
    legs_blocked: int
    legs_swap: int
    legs_requote: int
    leg_verdicts: List[Dict[str, Any]]


_TR = {"ACCEPT_OK": 0, "WARN": 1, "TRIM": 2, "DEFER": 3, "REFUSE": 4}


def gate_ticket(ticket: Mapping[str, Any], *, now_s: float, venue: str = "kalshi") -> TicketVerdict:
    """Ticket-level RFQ gate. ticket keys: ticket_id, stake (dollars), target_multiple, legs (list of leg
    dicts as in gate_leg), quote_mult (best RFQ quote multiple, optional), reread (optional dict:
    {'age_s': seconds since the re-read, 'asks': {ticker: ask}}), sibling_fills (optional list of
    (target_multiple, fill_multiple) already placed in the same wave), live_ticket (bool)."""
    legs = list(ticket.get("legs") or [])
    live_ticket = bool(ticket.get("live_ticket"))
    lv = [gate_leg(l, now_s=now_s, venue=venue, live_ticket=live_ticket) for l in legs]
    reasons: List[str] = []
    verdict = "ACCEPT_OK"

    def hit(vv: str, r: str):
        nonlocal verdict
        if _TR[vv] > _TR[verdict]:
            verdict = vv
        reasons.append(r)

    n = len(legs)
    stake = float(ticket.get("stake") or 0.0)
    if venue == "dabble":
        if n != 16:
            hit("REFUSE", "Dabble slip must have exactly 16 legs (has %d)" % n)
    if n == 0:
        hit("REFUSE", "empty ticket")
        return TicketVerdict(SCHEMA, str(ticket.get("ticket_id")), verdict, reasons, 0, 0, 0, 0, 0, None, 0, None, stake, 0, 0, 0, [])
    la = sum(math.log(_f(l.get("side_ask"), 1.0) or 1.0) for l in legs)
    lm = sum(math.log(v.anchor or (_f(l.get("side_ask"), 1.0) or 1.0)) for l, v in zip(legs, lv))
    posted_ask = math.exp(-la)
    posted_anchor = math.exp(-lm)
    hidden = (lm - la) / n * -1.0
    wide = sum(1 for v in lv if v.spread is None or v.spread >= MAX_SPREAD) / n
    nb = sum(1 for v in lv if v.verdict == "BLOCK")
    ns = sum(1 for v in lv if v.verdict == "SWAP")
    nr = sum(1 for v in lv if v.verdict == "REQUOTE")
    if nb:
        hit("REFUSE", "%d leg(s) BLOCK" % nb)
    if ns:
        hit("REFUSE", "%d leg(s) need a player swap before the RFQ" % ns)
    if nr:
        hit("DEFER", "%d leg(s) need a fresh read before the RFQ" % nr)
    if venue == "kalshi":
        if hidden > HIDDEN_SPREAD_PER_LEG or wide > WIDE_SHARE_DEFER:
            hit("DEFER", "books too wide: %.2f%% hidden spread per leg, %.0f%% legs 5c+ (wait for T-4h..T-1h)" % (100 * hidden, 100 * wide))
        if posted_ask > KNEE_POSTED:
            hit("TRIM", "posted %.0fx above the ~3,000x payout knee: trim to the smallest rung that earns the same fill" % posted_ask)
        elif posted_ask > STOP_ADD_POSTED:
            reasons.append("STOP_ADDING_LEGS: posted above 300x")
        if any(_f(l.get("start_s")) is not None and _f(l.get("start_s")) <= now_s for l in legs) and not live_ticket:
            hit("REFUSE", "a leg is already in play on a pregame ticket (in-play quotes carry a same-game surcharge)")
    qm = _f(ticket.get("quote_mult"))
    cm = curve_fill(posted_ask)
    ev = None
    if venue == "kalshi" and qm is not None:
        target = _f(ticket.get("target_multiple"), 0.0) or 0.0
        ev = qm * math.exp(lm)
        if target and qm < target * MIN_FILL_RATIO:
            hit("REFUSE", "quote %.1fx below %.0f%% of target %.0fx" % (qm, 100 * MIN_FILL_RATIO, target))
        if qm < cm * CURVE_OUTLIER_RATIO:
            hit("REFUSE", "quote %.1fx under half the curve (%.1fx): maker outlier, re-RFQ" % (qm, cm))
        if ev < EV_MID_WARN:
            hit("WARN", "EV at the mid $%.2f per $1 before fees" % ev)
        for tgt, fill in ticket.get("sibling_fills") or []:
            if tgt < (target or 0) and fill >= qm:
                hit("REFUSE", "DOMINATED_RUNG: %.0fx sibling already filled at %.1fx >= this quote %.1fx" % (tgt, fill, qm))
        rr = ticket.get("reread")
        if not rr or _f(rr.get("age_s"), 1e9) > ACCEPT_REREAD_MAX_S:
            hit("DEFER", "no leg re-read within %.0f s of accept" % ACCEPT_REREAD_MAX_S)
        else:
            moved = [l["ticker"] for l in legs if l.get("ticker") in rr.get("asks", {})
                     and abs(float(rr["asks"][l["ticker"]]) - float(l.get("side_ask"))) >= ACCEPT_MOVE_C - 1e-9]
            if moved:
                hit("DEFER", "%d leg ask(s) moved 2c+ since build: rebuild and re-RFQ" % len(moved))
    return TicketVerdict(SCHEMA, str(ticket.get("ticket_id")), verdict, reasons, n, round(posted_ask, 2), round(posted_anchor, 2),
                         round(hidden, 5), round(wide, 3), qm, round(cm, 2), None if ev is None else round(ev, 4), stake,
                         nb, ns, nr, [asdict(v) for v in lv])


def shadow_row(tv: TicketVerdict, *, as_of_utc: str, slate_date: str, wave: str) -> Dict[str, Any]:
    """Flat shadow-output row (one per candidate ticket); see report section 7 for the schema."""
    d = asdict(tv)
    d.update(as_of_utc=as_of_utc, slate_date=slate_date, wave=wave, mode="shadow", promotes=False)
    return d
