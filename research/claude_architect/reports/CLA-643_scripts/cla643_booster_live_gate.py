"""CLA-643 prototype: live and sharp-market gate for the all-sport booster engine.

RESEARCH PROTOTYPE. NEVER EXECUTED (python3 needed approval in the Claude Architect
parallel runner on 2026-12-28). It places no orders, sends no RFQs and reads no database.
It implements report sections 5-7 so a later session can run it in shadow mode next to
research/live_snipe/tail_total_boosters.py and compare verdicts with the jq stage in the
same folder (shadow_cla643_pool_20261228_0431.jsonl).

Design rules (all from measured results, see the report):
  * The leg probability is the current tight Kalshi mid. Steam, injury news and quote age
    never shift it (CLA-635, CLA-114, this brief P1-P3, P6). They only HOLD for a re-quote.
  * Live legs never enter a pregame combo (CLA-635 live NBA -5.5 pp; this brief P5).
  * *PROT is mandatory on YES player props and must be at 96c or more (CLA-296/452/635).
  * NCAAB is blocked on live tickets. Core sports only.
  * Booster = independent tail-total NO from a game not already on the ticket.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Mapping, Optional, Sequence

SCHEMA = "cla643.booster_engine.live.v1"
CORE_SPORTS = frozenset({"NBA", "NFL", "NHL", "NCAAF", "MLB"})  # NCAAB research-only
# Exact base series, not prefixes: KXNBA1HSPREAD / KXNBA1HTOTAL do allow NO legs.
YES_ONLY_SERIES = frozenset({"KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE"})

# ---- thresholds (report section 6) ----
MAX_WIDTH = 0.04            # BP-87 guard; tracker evidence: first quotes over 5c are 10 pts off
KALSHI_QUOTE_MAX_AGE_S = 60   # placement-time re-quote, as live_state.check does
BOOK_STAMP_MAX_AGE_S = 600    # book_last_update must be within 10 min at decision
BOOK_STAMP_MAX_AGE_LAST_HOUR_S = 180
NEWS_HOLD_S = 1200            # Kalshi lags ESPN by 10-20 min (CLA-114)
PROT_MIN_ASK = 0.96
BOOSTER_MIN_ASK = 0.85
BOOSTER_MAX_ASK = 0.985       # 99c+ legs can drive away the best maker (GB-145 finding 3)
SHARP_DISAGREE = 0.05         # flag only; never a probability input
ADVERSE_MOVE = {"NBA": 2.0, "NFL": 1.5, "NCAAF": 2.0, "NHL": 0.25, "MLB": 0.5}
REUSE_CAP = 3                 # CLA-452 gradient: -2.8 pp at 4-6 tickets per leg
UNIT_DOLLAR_CAP = 10.0        # CLA-298 per-unit cap, dollars across a wave
MIN_RFQ_CREDIT = 0.97         # marginal multiplier / (1/ask); independent legs got 0.99-1.01
NHL_PP_FREEZE_GOALS_NEEDED = 2  # CLA-619: live PP shifts 3-8c when 1-2 goals needed


@dataclass
class Quote:
    ask: Optional[float]
    bid: Optional[float]
    ts: Optional[float]          # epoch seconds of the Kalshi orderbook GET

    @property
    def width(self) -> Optional[float]:
        if self.ask is None or self.bid is None:
            return None
        return self.ask - self.bid

    @property
    def mid(self) -> Optional[float]:
        if self.ask is None or self.bid is None or self.bid <= 0:
            return None
        return (self.ask + self.bid) / 2.0


@dataclass
class BookLine:
    total: Optional[float]
    spread: Optional[float]
    book_last_update: Optional[float]   # epoch seconds from the Odds API bookmaker record
    books: int = 0


@dataclass
class NewsEvent:
    team: str
    player: str
    to_state: str            # e.g. "Out", "Doubtful", "Questionable"
    minutes_prior10: float
    stamp: float             # ESPN item time (or first-seen time when missing)


@dataclass
class LiveState:
    started: bool
    state_ts: Optional[float] = None
    on_power_play: bool = False
    goals_needed_to_lose: Optional[int] = None   # NHL NO Over: goals until the rung is hit


@dataclass
class Verdict:
    ticker: str
    side: str
    family: str
    verdict: str
    p_leg: Optional[float]
    block: list = field(default_factory=list)
    hold: list = field(default_factory=list)
    flag: list = field(default_factory=list)
    detail: dict = field(default_factory=dict)

    def to_row(self, build_ts: float) -> dict:
        return {"schema": SCHEMA, "build_ts": build_ts, "ticker": self.ticker, "side": self.side,
                "fam": self.family, "verdict": self.verdict, "p_leg": self.p_leg,
                "block": self.block, "hold": self.hold, "flag": self.flag, **self.detail}


def family(leg: Mapping) -> str:
    series = str(leg.get("series") or leg.get("ticker", "").split("-")[0]).upper()
    side = str(leg.get("side", "yes")).lower()
    if "PROT" in series and side == "yes":
        return "PROT_YES"
    if "TOTAL" in series:
        return "TAIL_TOTAL_NO" if side == "no" else "TOTAL_YES_FLOOR"
    if "SPREAD" in series or "WINMARGIN" in series:
        return "ALT_SPREAD_NO" if side == "no" else "SPREAD_YES"
    if side == "no":
        return "PROP_NO_CEILING"
    return "PROP_YES_UNPROTECTED"


def _adverse_move(leg: Mapping, sport: str, book_at_quote: Optional[BookLine],
                  book_now: Optional[BookLine]) -> Optional[float]:
    """Book total move since the Kalshi quote, signed so that + hurts the leg."""
    if book_at_quote is None or book_now is None:
        return None
    if book_at_quote.total is None or book_now.total is None:
        return None
    move = book_now.total - book_at_quote.total
    side = str(leg.get("side", "yes")).lower()
    return move if side == "no" else -move


def gate_leg(leg: Mapping, *, now: float, quote: Quote, tip_ts: Optional[float],
             book_now: Optional[BookLine] = None, book_at_quote: Optional[BookLine] = None,
             news: Sequence[NewsEvent] = (), live: Optional[LiveState] = None,
             tickets_holding: int = 0, unit_dollars: float = 0.0,
             combo_mode: str = "pregame") -> Verdict:
    sport = str(leg.get("sport", "")).upper()
    fam = family(leg)
    v = Verdict(str(leg.get("ticker")), str(leg.get("side", "yes")).lower(), fam, "BLOCK", None)
    d = v.detail
    d.update(sport=sport, ask=quote.ask, bid=quote.bid, width=quote.width, mid=quote.mid,
             quote_age_s=None if quote.ts is None else now - quote.ts,
             lead_min=None if tip_ts is None else (tip_ts - now) / 60.0)

    # --- compliance blocks (standing orders) ---
    if sport == "NCAAB":
        v.block.append("B_NCAAB")
    elif sport not in CORE_SPORTS:
        v.block.append("B_NOT_CORE_SPORT")
    if fam == "PROP_YES_UNPROTECTED":
        v.block.append("B_YES_PROP_NOT_PROT")
    if fam == "PROT_YES" and (quote.ask is None or quote.ask < PROT_MIN_ASK):
        v.block.append("B_PROT_LT96")
    if fam == "PROT_YES" and leg.get("protected") is not True:
        v.block.append("B_PROT_FLAG_FALSE")
    if v.side == "no" and str(leg.get("series", "")).upper() in YES_ONLY_SERIES:
        v.block.append("B_NO_ON_YES_ONLY_EVENT")
    started = (live is not None and live.started) or (tip_ts is not None and now >= tip_ts)
    if combo_mode == "pregame" and started:
        v.block.append("B_LIVE_IN_PREGAME_COMBO")
    if tickets_holding >= REUSE_CAP:
        v.block.append("B_REUSE_CAP")
    if unit_dollars >= UNIT_DOLLAR_CAP:
        v.block.append("B_UNIT_DOLLAR_CAP_SWITCH_PLAYER")
    player = str(leg.get("player") or "")
    for ev in news:
        if player and ev.player == player and ev.to_state.startswith(("Out", "Doubtful")):
            v.block.append("B_OWN_STATUS_OUT")
            break

    # --- holds: re-quote, never re-price ---
    if quote.mid is None:
        v.hold.append("H_NO_TWO_SIDED_QUOTE")
    if quote.width is not None and quote.width > MAX_WIDTH + 1e-9:
        v.hold.append("H_WIDE_GT4C")
    if quote.ts is None or now - quote.ts > KALSHI_QUOTE_MAX_AGE_S:
        v.hold.append("H_KALSHI_QUOTE_STALE")
    is_team_leg = fam in ("TAIL_TOTAL_NO", "TOTAL_YES_FLOOR", "ALT_SPREAD_NO", "SPREAD_YES")
    if is_team_leg:
        stamp = None if book_now is None else book_now.book_last_update
        d["book_age_s"] = None if stamp is None else now - stamp
        last_hour = d["lead_min"] is not None and d["lead_min"] <= 60
        limit = BOOK_STAMP_MAX_AGE_LAST_HOUR_S if last_hour else BOOK_STAMP_MAX_AGE_S
        if stamp is None:
            v.hold.append("H_NO_BOOK_STAMP")       # cache mtime is not a book stamp (CLA-635)
        elif now - stamp > limit:
            v.hold.append("H_BOOK_STAMP_STALE")
        adv = _adverse_move(leg, sport, book_at_quote, book_now)
        d["adverse_move"] = adv
        if adv is not None and adv >= ADVERSE_MOVE.get(sport, 9e9) and quote.ts is not None \
                and book_now is not None and book_now.book_last_update is not None \
                and book_now.book_last_update > quote.ts:
            v.hold.append("H_BOOK_MOVED_AFTER_KALSHI_QUOTE")
    for ev in news:
        if ev.minutes_prior10 >= 20 and ev.to_state.startswith("Out") and now - ev.stamp < NEWS_HOLD_S:
            if quote.ts is None or quote.ts < ev.stamp + NEWS_HOLD_S:
                v.hold.append("H_NEWS_WINDOW")
                break
    if combo_mode == "live" and live is not None:
        if live.state_ts is None or now - live.state_ts > 60:
            v.hold.append("H_LIVE_STATE_STALE")
        if sport == "NHL" and live.on_power_play and live.goals_needed_to_lose is not None \
                and live.goals_needed_to_lose <= NHL_PP_FREEZE_GOALS_NEEDED:
            v.hold.append("H_NHL_PP_FREEZE")

    # --- flags: logged, never acted on until promoted ---
    if book_now is not None and leg.get("sharp_p") is not None and quote.mid is not None:
        if abs(float(leg["sharp_p"]) - quote.mid) > SHARP_DISAGREE:
            v.flag.append("F_SHARP_DISAGREE_5C")
    if "model" in str(leg.get("sharp_source", "")):
        v.flag.append("F_SHARP_DERIVED")
    if quote.ask is not None and quote.ask > BOOSTER_MAX_ASK:
        v.flag.append("F_MAKER_RISK_99C")
    if fam == "ALT_SPREAD_NO":
        v.flag.append("F_SHADOW_ONLY_FAMILY")

    v.p_leg = quote.mid
    if v.block:
        v.verdict = "BLOCK"
    elif v.hold:
        v.verdict = "HOLD_REQUOTE"
    elif fam == "ALT_SPREAD_NO":
        v.verdict = "SHADOW_ONLY"
    elif fam == "TAIL_TOTAL_NO" and quote.ask is not None and quote.ask >= BOOSTER_MIN_ASK:
        v.verdict = "ELIGIBLE_BOOSTER"
    elif fam == "PROT_YES":
        v.verdict = "ELIGIBLE_ANCHOR"
    else:
        v.verdict = "ELIGIBLE_FILLER"
    return v


def rfq_credit(base_mult: float, new_mult: float, ask: float) -> float:
    """Share of the added leg's standalone multiplier that the best combo quote paid."""
    return (new_mult / base_mult) / (1.0 / ask)


def add_boosters(anchors: Sequence[Verdict], pool: Iterable[Verdict], game_of: Mapping[str, str],
                 max_boosters: int) -> list:
    """Greedy: highest-mid tail-total NO legs from games not already on the ticket.

    One booster per game; never two legs from one game (same-game legs got 92-96% credit).
    The caller re-quotes the RFQ after each addition and drops the leg if
    rfq_credit(...) < MIN_RFQ_CREDIT or the best maker stops quoting.
    """
    used = {game_of.get(a.ticker) for a in anchors}
    out = []
    cands = sorted((v for v in pool if v.verdict == "ELIGIBLE_BOOSTER"),
                   key=lambda v: -(v.p_leg or 0.0))
    for v in cands:
        g = game_of.get(v.ticker)
        if g is None or g in used:
            continue
        out.append(v)
        used.add(g)
        if len(out) >= max_boosters:
            break
    return out


def dabble_sixteen(pool: Sequence[dict], per_event_cap: int = 4) -> list:
    """Exactly 16 legs or nothing. Rows need p (devigged sharp probability), event, player.

    No CBB legs on Dabble either when the slip is built for Blaine's live use. Rows must
    already have passed the news window and, on NHL slates, the goalie confirmation.
    """
    rows = sorted((r for r in pool if str(r.get("sport", "")).upper() != "NCAAB"),
                  key=lambda r: -float(r.get("p", 0.0)))
    out, per_event, players = [], {}, set()
    for r in rows:
        ev, pl = r.get("event"), r.get("player")
        if per_event.get(ev, 0) >= per_event_cap or (pl and pl in players):
            continue
        out.append(r)
        per_event[ev] = per_event.get(ev, 0) + 1
        if pl:
            players.add(pl)
        if len(out) == 16:
            return out
    return []   # never ship 15 or 17
