"""CLA-671 live/sharp/news leg gate v2: follow-through on CLA-641. Research prototype, shadow only.

NOT wired into production. It places nothing, sends no RFQs and calls no API. Every input is passed in.

Changes vs the CLA-641 spec (section 4), and the reasons:
  * in_play is recomputed at submit time from the start time (`start_utc`), never read from pool `phase`
    (CLA-650/651: `phase` is stamped at pool build; preplacement_gate.leg_is_live reads only is_live/live).
  * PREGAME_ONLY replaces the minutes-in buckets as the primary control. CLA-641's first-20-min cell (-10.2 pp) and
    CLA-655's 20+-min cell (-10.4 pp) come from different leg subsets and contradict each other (CLA-671 A8), so
    no minutes-in threshold is used.
  * For an in-play leg (shadow path only), the floor test uses the PREGAME ANCHOR: the last pre-start mid, with
    a *PROT series mapped to its standard twin (CLA-303). CLA-671 A4: that anchor is calibrated on in-play legs
    (-0.9 pp, n 180), but the live fill ask is not (-6.0 pp). Legs that clear the floor on the ask but fail it on the
    anchor hit 79.7% at a 92.9c ask (n 69).
  * G_CUSHION (in play, ask >= 97c) is dropped as a separate rule. Dec 26 went 16 for 16 at 98.7c, and the anchor
    test already catches cushion-chased legs.
  * No boost. B-STEAM-FOR is removed (CLA-635/651/655: steam is absorbed by the current mid; WF weight 1.0).
  * A check with no data returns NOT_EVALUATED, never PASS (CLA-650). For an in-play leg a missing anchor is a BLOCK.
  * Sharp freshness uses the Odds API `last_update` of the books used, never the pool `sharp_age_min`
    (= cache-file mtime age; it read 0.0 on every leg of the Dec 28 04:31 pool).
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any

SCHEMA = "cla671.live_sharp_gate.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_TICKET_EXCLUDED = {"ncaab", "cbb"}          # standing order: no NCAAB legs on live tickets
NEWS_HOLD_S = 1200                               # 20 min (CLA-114: teammate mids move 10-20 min after the stamp)
BOOK_MAX_AGE_S = 2.0                             # same-second book read at RFQ (CLA-076)
POOL_GAP_AGAINST = 0.02
SHARP_FRESH_PRE_S = 600
SHARP_FRESH_LIVE_S = 120
STEAM90_AGAINST = -0.02                          # CLA-113 pass-through: re-price to min(mid, sharp)
STEAM30_HARD = -0.04                             # hold 15 min
POSTED_LIVE_MAX = 25.0                           # in-play legs never on tickets posted >= 25x (markup, CLA-641/671 A7)
ANCHOR_MAX_AGE_MIN = 240                         # pregame anchor must be quoted within 4 h of start


@dataclass
class LegState:
    ticker: str
    side: str                       # "yes" | "no"
    sport: str                      # lower-case
    game_key: str
    is_player_prop: bool
    is_prot: bool
    start_utc: Optional[float]      # epoch seconds; None = unknown
    k_bid: Optional[float]          # own-side bid at the book read
    k_ask: Optional[float]          # own-side ask at the book read
    k_read_ts: Optional[float]      # epoch seconds of that read
    pool_ask: Optional[float] = None
    # pregame anchor: last mid quoted before start, own series or *PROT standard twin
    anchor_mid: Optional[float] = None
    anchor_ts: Optional[float] = None
    # sharp books (Odds API), own side, devigged, moved to the leg threshold
    sharp_p: Optional[float] = None
    sharp_p_30: Optional[float] = None
    sharp_p_90: Optional[float] = None
    sharp_last_update_ts: Optional[float] = None   # max(book last_update) of the books used
    sharp_books_fresh: int = 0
    sharp_exact: bool = False                      # False when only a derived/model mapping exists
    # injury / lineup news
    news_own_status: Optional[str] = None          # None = player found, no change; "NOT_FOUND" = not in report
    news_own_confirmed_active: bool = False
    news_team_ts: Optional[float] = None           # stamp of latest teammate/opponent/goalie/QB change


@dataclass
class TicketCtx:
    mode: str                       # "live_ticket" | "shadow" | "dabble"
    posted: Optional[float]         # 1 / product of leg asks
    floor: float                    # Blaine's requested probability floor
    same_game_n: int = 0            # other legs from this leg's game on the ticket


@dataclass
class GateResult:
    action: str                     # PASS | REPRICE | HOLD | REQUOTE | BLOCK
    p_leg: Optional[float]
    in_play: Optional[bool]
    min_in: Optional[float]
    checks: Dict[str, str] = field(default_factory=dict)   # check -> PASS/FAIL/HOLD/NOT_EVALUATED
    flags: List[str] = field(default_factory=list)


def _mid(b, a):
    if b is None or a is None:
        return None
    return (b + a) / 2.0


def recompute_in_play(start_utc: Optional[float], now: float):
    if start_utc is None:
        return None, None
    lead_s = start_utc - now
    if lead_s < 0:
        return True, -lead_s / 60.0
    return False, None


def gate_leg(leg: LegState, ctx: TicketCtx, now: float) -> GateResult:
    chk: Dict[str, str] = {}
    fl: List[str] = []
    sp = leg.sport.lower()
    in_play, min_in = recompute_in_play(leg.start_utc, now)

    def out(action, p=None):
        return GateResult(action, p, in_play, None if min_in is None else round(min_in, 1), chk, fl)

    # 0. scope and standing orders
    if sp not in CORE_SPORTS:
        chk["scope"] = "FAIL"; fl.append("NON_CORE_SPORT"); return out("BLOCK")
    if ctx.mode == "live_ticket" and sp in LIVE_TICKET_EXCLUDED:
        chk["scope"] = "FAIL"; fl.append("NCAAB_EXCLUDED_LIVE"); return out("BLOCK")
    if leg.is_player_prop and leg.side == "yes" and not leg.is_prot and ctx.mode == "live_ticket":
        chk["scope"] = "FAIL"; fl.append("YES_PROP_NOT_PROT"); return out("BLOCK")
    chk["scope"] = "PASS"

    # 1. phase, recomputed now
    if in_play is None:
        chk["phase"] = "NOT_EVALUATED"; fl.append("START_UNKNOWN"); return out("BLOCK")
    if in_play:
        if ctx.mode in ("live_ticket", "dabble"):
            chk["phase"] = "FAIL"; fl.append("PREGAME_ONLY"); return out("BLOCK")
        chk["phase"] = "SHADOW_INPLAY"
        if ctx.posted is not None and ctx.posted >= POSTED_LIVE_MAX:
            chk["posted"] = "FAIL"; fl.append("INPLAY_POSTED_25X"); return out("BLOCK")
        if ctx.same_game_n > 0:
            chk["same_game"] = "FAIL"; fl.append("INPLAY_SAME_GAME"); return out("BLOCK")
        # pregame anchor required (fail closed)
        if leg.anchor_mid is None or leg.anchor_ts is None or leg.start_utc is None \
                or leg.anchor_ts > leg.start_utc or (leg.start_utc - leg.anchor_ts) / 60.0 > ANCHOR_MAX_AGE_MIN:
            chk["anchor"] = "NOT_EVALUATED"; fl.append("NO_PREGAME_ANCHOR"); return out("BLOCK")
        chk["anchor"] = "PASS"
    else:
        chk["phase"] = "PASS"

    # 2. own-player news
    if leg.is_player_prop:
        if leg.news_own_status == "NOT_FOUND":
            chk["news_own"] = "NOT_EVALUATED"; fl.append("PLAYER_NOT_IN_INJURY_REPORT"); return out("BLOCK")
        if leg.news_own_status not in (None, "", "active", "Active") and not leg.news_own_confirmed_active:
            chk["news_own"] = "FAIL"; fl.append("NEWS_OWN_UNRESOLVED")
            return out("BLOCK" if leg.side == "yes" else "REQUOTE")
        chk["news_own"] = "PASS"
    # 3. team news hold
    if leg.news_team_ts is not None and now - leg.news_team_ts < NEWS_HOLD_S:
        chk["news_team"] = "HOLD"; fl.append("NEWS_TEAM_HOLD_20MIN"); return out("HOLD")
    chk["news_team"] = "PASS" if leg.news_team_ts is not None else "NOT_EVALUATED"

    # 4. book freshness
    if leg.k_ask is None or leg.k_bid is None or leg.k_read_ts is None:
        chk["book"] = "NOT_EVALUATED"; fl.append("NO_BOOK"); return out("REQUOTE")
    if now - leg.k_read_ts > BOOK_MAX_AGE_S:
        chk["book"] = "HOLD"; fl.append("BOOK_STALE_REREAD"); return out("REQUOTE")
    chk["book"] = "PASS"
    if leg.pool_ask is not None and leg.k_ask - leg.pool_ask >= POOL_GAP_AGAINST:
        fl.append("POOL_GAP_ASK_ROSE")   # payout shrinks; re-score at the new mid
    mid = _mid(leg.k_bid, leg.k_ask)

    # 5. sharp steam (pregame and shadow in-play)
    lim = SHARP_FRESH_LIVE_S if in_play else SHARP_FRESH_PRE_S
    fresh = (leg.sharp_p is not None and leg.sharp_last_update_ts is not None
             and now - leg.sharp_last_update_ts <= lim and leg.sharp_books_fresh >= 2 and leg.sharp_exact)
    p_leg = mid
    if not fresh:
        chk["steam"] = "NOT_EVALUATED"; fl.append("NO_FRESH_EXACT_SHARP")
    else:
        s30 = None if leg.sharp_p_30 is None else leg.sharp_p - leg.sharp_p_30
        s90 = None if leg.sharp_p_90 is None else leg.sharp_p - leg.sharp_p_90
        if s30 is not None and s30 <= STEAM30_HARD:
            chk["steam"] = "HOLD"; fl.append("STEAM30_HARD_HOLD_15MIN"); return out("HOLD")
        if s90 is not None and s90 <= STEAM90_AGAINST:
            chk["steam"] = "FAIL"; fl.append("STEAM90_AGAINST_REPRICE"); p_leg = min(mid, leg.sharp_p)
        else:
            chk["steam"] = "PASS"

    # 6. anchor floor (in play) and probability floor
    if in_play:
        p_leg = min(p_leg, leg.anchor_mid)
        if leg.k_ask - leg.anchor_mid >= 0.03:
            fl.append("ASK_ROSE_SINCE_PREGAME")
    if p_leg < ctx.floor:
        chk["floor"] = "FAIL"; fl.append("BELOW_FLOOR")
        return out("BLOCK", round(p_leg, 4))
    chk["floor"] = "PASS"
    return out("REPRICE" if "STEAM90_AGAINST_REPRICE" in fl else "PASS", round(p_leg, 4))


def accept_ok(asks_now: List[float], asks_at_rfq: List[float]) -> bool:
    """Order-authorised role only: cancel and re-RFQ if any own-side ask moved >= 2c against since the RFQ second."""
    return all(n - t < 0.02 for n, t in zip(asks_now, asks_at_rfq))


def dabble_sixteen(candidates: List[Dict[str, Any]], results: Dict[str, GateResult]) -> List[Dict[str, Any]]:
    """Exactly 16 legs, pregame PASS/REPRICE only; a blocked leg is replaced by the next pregame leg, never a live one."""
    ok = [c for c in candidates if results[c["id"]].action in ("PASS", "REPRICE") and results[c["id"]].in_play is False]
    ok.sort(key=lambda c: -results[c["id"]].p_leg)
    if len(ok) < 16:
        raise ValueError(f"only {len(ok)} pregame legs pass; a Dabble slip must have exactly 16")
    return ok[:16]


def shadow_row(leg: LegState, ctx: TicketCtx, now: float, res: GateResult, extra: Optional[Dict[str, Any]] = None):
    mid = _mid(leg.k_bid, leg.k_ask)
    row = {
        "schema": SCHEMA, "ts_decision": now, "mode": ctx.mode,
        "ticker": leg.ticker, "side": leg.side, "sport": leg.sport, "game_key": leg.game_key,
        "is_prot": leg.is_prot, "is_player_prop": leg.is_player_prop,
        "start_utc": leg.start_utc, "in_play": res.in_play, "min_in": res.min_in,
        "k_bid": leg.k_bid, "k_ask": leg.k_ask, "k_mid": mid,
        "k_age_s": None if leg.k_read_ts is None else round(now - leg.k_read_ts, 3),
        "pool_ask": leg.pool_ask, "anchor_mid": leg.anchor_mid,
        "anchor_age_min": None if (leg.anchor_ts is None or leg.start_utc is None) else round((leg.start_utc - leg.anchor_ts) / 60.0, 1),
        "sharp_p": leg.sharp_p, "sharp_exact": leg.sharp_exact,
        "sharp_age_s": None if leg.sharp_last_update_ts is None else round(now - leg.sharp_last_update_ts, 1),
        "steam30": None if (leg.sharp_p is None or leg.sharp_p_30 is None) else round(leg.sharp_p - leg.sharp_p_30, 4),
        "steam90": None if (leg.sharp_p is None or leg.sharp_p_90 is None) else round(leg.sharp_p - leg.sharp_p_90, 4),
        "news_own_status": leg.news_own_status,
        "news_team_age_s": None if leg.news_team_ts is None else round(now - leg.news_team_ts, 1),
        "posted": ctx.posted, "floor": ctx.floor, "same_game_n": ctx.same_game_n,
        "action": res.action, "p_leg": res.p_leg, "checks": res.checks, "flags": res.flags,
        "result": None,
    }
    if extra:
        row.update(extra)
    return row
