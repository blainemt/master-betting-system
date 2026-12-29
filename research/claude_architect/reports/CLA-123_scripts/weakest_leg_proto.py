"""CLA-123 weakest-leg detector and same-rung replacement proposer (prototype).

STATUS: NEVER EXECUTED. Python is refused in the research runner that wrote this file,
so nothing below has been run, imported or tested. Treat it as executable pseudocode.

Research / shadow only. Pure functions: no network, no database, no file writes except
the caller's own shadow log. It never places, quotes, creates or accepts an RFQ, and it
never edits a ticket file. Its output is a proposal that still has to pass the unchanged
placement gate (research/live_snipe/preplacement_gate.py) and the pre-bet audit.

Spec: research/claude_architect/reports/cla-123_weakest_leg_detection_before_placement_using_model_sharp_and.md
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

# ---------------------------------------------------------------------------
# Thresholds (report section 5 and Appendix A). Frozen for the shadow run.
# ---------------------------------------------------------------------------
CFG = {
    "max_quote_age_min": 10.0,        # STALE_QUOTE: re-quote before scoring
    "max_injury_age_min": 20.0,       # STALE_INJURY: refresh before scoring
    "max_model_age_min": 60.0,        # STALE_MODEL: model terms set to zero
    "steam_cents": 0.03,              # |mid_now - mid_build| that forces a re-score
    "model_below_gap": -0.10,         # raw model minus mid; WEAK (NBA props)
    "model_above_no_gap": 0.10,       # raw model minus mid on a NO leg; STRONG (NBA props)
    "low_minutes": 15.0,              # prior-10 mean minutes; YES leg below this is WEAK
    "tm_out_minutes": 20.0,           # a teammate counts when his prior-10 minutes >= this
    "tm_out_count": 2,                # NO leg with this many teammates Out is STRONG
    "adj_weak": -0.025,               # probability shift, WEAK flag (NBA props)
    "adj_strong": 0.03,               # probability shift, STRONG flag (NBA props)
    "adj_yes_selected": 0.0,          # shadow-only: logged, not applied (report 4.7)
    "sharp_min_books": 3,
    "sharp_max_age_min": 15.0,
    "sharp_block_gap": 0.08,          # |sharp - mid| at or above this = mapping check, not a signal
    "wide_spread": 0.05,              # ask - bid; price from the standard sibling or refuse
    "swap_min_gain": 0.02,            # p_hat(in) - p_hat(out)
    "swap_price_window": 0.02,        # ask(in) in [ask(out) - window, ask(out)]
    "weak_k": 3,                      # legs examined per ticket beyond mandatory ones
    "leg_cap": 1,                     # tickets per leg per slate (gate default; BP-87 for NO legs)
    "family_cap": 2,                  # tickets per (player, stat, side) per slate, all rungs
    "player_cap": 3,                  # tickets per player per slate (warning level)
    "dabble_legs": 16,
    "dabble_model_only_map": (0.09, 0.55),   # logit map for a model-only Dabble leg (CLA-111)
}

UNRESOLVED = {"QUESTIONABLE", "DOUBTFUL", "DAY-TO-DAY", "DTD", "GTD"}


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def expit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def clip(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


@dataclass
class Leg:
    venue: str                    # "kalshi" | "dabble"
    sport: str                    # one of CORE_SPORTS
    ticker: str
    side: str                     # "yes" | "no"   (Dabble: "more" -> yes, "less" -> no)
    market: str                   # player_points, player_rebounds, spread, total, ...
    player: Optional[str]
    team: Optional[str]
    game_id: str
    rung: Optional[float]         # threshold N of "N+"; None for game lines
    is_player_prop: bool
    is_prot: bool                 # ticker is a *PROT market
    prot_listed: bool             # a *PROT market exists for this player, stat and line
    phase: str                    # "pre" | "live"
    ask: float                    # price actually paid for this side (PROT ask for a PROT leg)
    bid: Optional[float]
    quote_ts: float
    sib_ask: Optional[float] = None      # standard sibling's quote, for a PROT leg
    sib_bid: Optional[float] = None
    mid_build: Optional[float] = None    # mid when the pool was built
    model_p_raw: Optional[float] = None
    model_ts: Optional[float] = None
    sharp_p: Optional[float] = None      # no-vig consensus for this side
    sharp_books: int = 0
    sharp_ts: Optional[float] = None
    own_status: str = "NL"               # NL | DTD | QUESTIONABLE | DOUBTFUL | OUT
    own_gap: Optional[int] = None        # games missed immediately before this one
    own_b10: Optional[float] = None      # prior-10 mean minutes
    tm_out20: int = 0                    # teammates (prior-10 minutes >= 20) listed Out
    tm_unres20: int = 0                  # teammates (>= 20) Questionable / Doubtful / Day-To-Day
    injury_ts: Optional[float] = None
    dabble_decimal: Optional[float] = None
    dabble_tier: Optional[str] = None    # S | D | M | N  (CLA-111)
    live_mid: Optional[float] = None     # in-game mid when phase == "live"

    @property
    def key(self) -> str:
        return f"{self.ticker}:{self.side}"

    @property
    def family(self) -> str:
        base = self.ticker.split("-")[0].replace("PROT", "")
        return f"{base}|{self.player}|{self.side}"

    @property
    def safety(self) -> Optional[float]:
        if self.rung is None:
            return None
        return self.rung if self.side == "no" else -self.rung


@dataclass
class Score:
    p_anchor: Optional[float]
    p_hat: Optional[float]
    wl: Optional[float]           # -ln p_hat
    v: Optional[float]            # p_hat - ask paid
    flags: List[str] = field(default_factory=list)
    mandatory: List[str] = field(default_factory=list)
    terms: Dict[str, float] = field(default_factory=dict)


def score_leg(leg: Leg, now_ts: float, cfg: Dict = CFG) -> Score:
    """Price-anchored hit probability plus flags. Section 5 of the report."""
    flags: List[str] = []
    mand: List[str] = []
    terms: Dict[str, float] = {}

    if leg.sport not in CORE_SPORTS:
        return Score(None, None, None, None, [], ["OUT_OF_SCOPE_SPORT"], {})

    # --- Dabble: the no-vig anchor is the probability; model-only legs are a weak class.
    if leg.venue == "dabble":
        if leg.dabble_tier in ("S", "D") and leg.sharp_p is not None:
            p = leg.sharp_p
        elif leg.dabble_tier == "M" and leg.model_p_raw is not None:
            a, b = cfg["dabble_model_only_map"]
            p = expit(a + b * logit(leg.model_p_raw))
            flags.append("DABBLE_MODEL_ONLY")
        else:
            return Score(None, None, None, None, [], ["NO_PROBABILITY"], {})
        if leg.own_status.upper() in UNRESOLVED or (leg.own_gap or 0) >= 1:
            mand.append("DABBLE_AVAILABILITY")          # a scratch breaks the 16-leg slip
        implied = 1.0 / leg.dabble_decimal if leg.dabble_decimal else None
        v = (p - implied) if implied else None
        return Score(p, p, -math.log(p), v, flags, mand, {})

    # --- Kalshi anchor: mid of the standard book (sibling for a PROT leg).
    ask, bid = (leg.sib_ask, leg.sib_bid) if leg.is_prot and leg.sib_ask else (leg.ask, leg.bid)
    if leg.phase == "live":
        if leg.live_mid is None:
            return Score(None, None, None, None, [], ["LIVE_NO_INGAME_PRICE"], {})
        anchor = leg.live_mid
        flags.append("LIVE_PRICE_ANCHOR")               # pre-game model is never used on a live leg
    else:
        if ask is None or bid is None:
            return Score(None, None, None, None, [], ["NO_TWO_SIDED_QUOTE"], {})
        anchor = (ask + bid) / 2.0
        if (ask - bid) >= cfg["wide_spread"]:
            flags.append("WIDE_SPREAD")
    if (now_ts - leg.quote_ts) / 60.0 > cfg["max_quote_age_min"]:
        mand.append("STALE_QUOTE")                      # re-quote, then score again

    if leg.mid_build is not None:
        steam = anchor - leg.mid_build
        terms["steam"] = steam
        if steam <= -cfg["steam_cents"]:
            flags.append("STEAM_AGAINST")               # informational: p_hat already uses the new mid
        elif steam >= cfg["steam_cents"]:
            flags.append("STEAM_FOR")

    # --- Mandatory rules (not probability terms).
    if leg.is_player_prop and leg.side == "yes" and leg.prot_listed and not leg.is_prot:
        mand.append("PROT_REQUIRED")
    if leg.is_player_prop and leg.side == "yes" and leg.own_status.upper() in UNRESOLVED:
        mand.append("OWN_STATUS_YES")
    if leg.injury_ts is not None and (now_ts - leg.injury_ts) / 60.0 > cfg["max_injury_age_min"]:
        if leg.sport == "nba" and leg.is_player_prop:
            mand.append("STALE_INJURY")
    if leg.sharp_p is not None and leg.sharp_books >= cfg["sharp_min_books"]:
        gs = leg.sharp_p - anchor
        terms["gap_sharp"] = gs
        fresh = leg.sharp_ts is not None and (now_ts - leg.sharp_ts) / 60.0 <= cfg["sharp_max_age_min"]
        if fresh and abs(gs) >= cfg["sharp_block_gap"]:
            mand.append("SHARP_MISMATCH_CHECK")         # line / market mapping must be confirmed
        elif fresh and gs <= -0.03:
            flags.append("SHARP_BELOW")                 # logged, zero weight until tested on props

    # --- Probability adjustments: NBA player props, pre-game only.
    adj = 0.0
    weak = strong = False
    model_ok = (
        leg.model_p_raw is not None
        and leg.model_ts is not None
        and (now_ts - leg.model_ts) / 60.0 <= cfg["max_model_age_min"]
    )
    if leg.sport == "nba" and leg.is_player_prop and leg.phase == "pre":
        if model_ok:
            g = leg.model_p_raw - anchor
            terms["gap_raw"] = g
            if g <= cfg["model_below_gap"]:
                weak = True
                flags.append("MODEL_BELOW")
            elif leg.side == "no" and g >= cfg["model_above_no_gap"]:
                strong = True
                flags.append("MODEL_ABOVE_NO")
        if leg.side == "yes" and (leg.own_b10 is None or leg.own_b10 < cfg["low_minutes"]):
            weak = True
            flags.append("LOW_MIN_YES")
        if leg.side == "no" and leg.tm_out20 >= cfg["tm_out_count"]:
            strong = True
            flags.append("TM_OUT2_NO")
        if leg.tm_unres20 > 0:
            flags.append("TM_UNRESOLVED")               # logged; triggers a re-run at the next refresh
        if (leg.own_gap or 0) >= 1:
            flags.append("OWN_RETURNING")
        if weak:
            adj += cfg["adj_weak"]
        elif strong:
            adj += cfg["adj_strong"]
        if leg.side == "yes":
            terms["yes_selected_shadow"] = -0.02        # logged only (cfg adj_yes_selected = 0)
            adj += cfg["adj_yes_selected"]
    terms["adj"] = adj

    p_hat = clip(anchor + adj, 0.01, 0.99)
    return Score(anchor, p_hat, -math.log(p_hat), p_hat - leg.ask, flags, mand, terms)


@dataclass
class WaveState:
    leg_count: Dict[str, int] = field(default_factory=dict)        # leg key -> tickets on the slate
    family_count: Dict[str, int] = field(default_factory=dict)     # family -> tickets (all rungs)
    player_count: Dict[str, int] = field(default_factory=dict)
    family_anchor: Dict[str, float] = field(default_factory=dict)  # least-safe rung safety on the slate


def admissible(c: Leg, w: Leg, ticket: List[Leg], wave: WaveState, cfg: Dict = CFG) -> Optional[str]:
    """First failed hard constraint, or None. Section 6.2."""
    if c.sport not in CORE_SPORTS:
        return "out_of_scope_sport"
    if c.key in {x.key for x in ticket}:
        return "already_on_ticket"
    if c.player is not None and c.player == w.player:
        return "same_player"                              # never a tighter (or any) rung of the same player
    if c.game_id == w.game_id:
        return "same_game_as_removed"
    if c.player is not None and any(x.player == c.player for x in ticket if x.key != w.key):
        return "player_duplicate"
    if wave.leg_count.get(c.key, 0) + 1 > cfg["leg_cap"]:
        return "leg_cap"
    if wave.family_count.get(c.family, 0) + 1 > cfg["family_cap"]:
        return "family_cap"
    fa = wave.family_anchor.get(c.family)
    if fa is not None and c.safety is not None and c.safety < fa:
        return "tighter_rung"
    if c.is_player_prop and c.side == "yes" and c.prot_listed and not c.is_prot:
        return "prot_required"
    if w.is_prot and not c.is_prot and c.is_player_prop and c.side == "yes":
        return "prot_downgrade"
    if c.venue == "dabble":
        if c.dabble_decimal is None or w.dabble_decimal is None or c.dabble_decimal < w.dabble_decimal:
            return "payout_rung_shrinks"
    else:
        if c.ask > w.ask + 1e-9:
            return "payout_rung_shrinks"
        if c.ask < w.ask - cfg["swap_price_window"] - 1e-9:
            return "price_window"
    return None


def propose_swaps(
    ticket: List[Leg], pool: Iterable[Leg], wave: WaveState, now_ts: float, cfg: Dict = CFG
) -> Dict:
    """Rank the ticket, then propose one-for-one, same-rung replacements. Never drops a leg."""
    scored: List[Tuple[Leg, Score]] = [(l, score_leg(l, now_ts, cfg)) for l in ticket]
    if any(s.p_hat is None for _, s in scored):
        return {"decision": "HOLD_TICKET", "reason": "unscored_leg", "legs": scored, "actions": []}
    if any("STALE_QUOTE" in s.mandatory or "STALE_INJURY" in s.mandatory for _, s in scored):
        return {"decision": "REFRESH_REQUIRED", "legs": scored, "actions": []}

    order = sorted(scored, key=lambda t: (t[1].p_hat, t[1].v, t[0].ticker))
    mandatory = [t for t in scored if t[1].mandatory]
    flagged = [t for t in order if not t[1].mandatory and any(
        f in t[1].flags for f in ("MODEL_BELOW", "LOW_MIN_YES", "DABBLE_MODEL_ONLY", "WIDE_SPREAD"))]
    weak = mandatory + flagged[: cfg["weak_k"]]

    pool_scored = [(c, score_leg(c, now_ts, cfg)) for c in pool]
    actions, rejects = [], []
    current = list(ticket)
    for w, sw in weak:
        best = None
        for c, sc in pool_scored:
            if sc.p_hat is None or sc.mandatory:
                continue
            why = admissible(c, w, current, wave, cfg)
            if why:
                rejects.append({"for": w.key, "cand": c.key, "reject_code": why})
                continue
            gain = sc.p_hat - sw.p_hat
            if gain < cfg["swap_min_gain"] and not sw.mandatory:
                rejects.append({"for": w.key, "cand": c.key, "reject_code": "gain_below_threshold"})
                continue
            rank = (
                1 if any(f in sc.flags for f in ("MODEL_ABOVE_NO", "TM_OUT2_NO")) else 0,
                sc.p_hat,
                -((c.ask - (c.bid or c.ask))),
                -wave.player_count.get(c.player or "", 0),
            )
            if best is None or rank > best[0]:
                best = (rank, c, sc, gain)
        if best:
            _, c, sc, gain = best
            actions.append({"type": "replace", "out": w.key, "in": c.key, "p_out": sw.p_hat,
                            "p_in": sc.p_hat, "ask_out": w.ask, "ask_in": c.ask, "gain": gain})
            current = [c if x.key == w.key else x for x in current]
            wave.leg_count[c.key] = wave.leg_count.get(c.key, 0) + 1
            wave.family_count[c.family] = wave.family_count.get(c.family, 0) + 1
            if c.player:
                wave.player_count[c.player] = wave.player_count.get(c.player, 0) + 1
        elif sw.mandatory:
            return {"decision": "HOLD_TICKET", "reason": "mandatory_leg_no_replacement",
                    "legs": scored, "actions": actions, "rejects": rejects}

    # Invariants: leg count unchanged, payout rung not shrunk.
    assert len(current) == len(ticket)
    if ticket and ticket[0].venue == "dabble":
        assert len(current) == cfg["dabble_legs"]
    else:
        m0 = math.prod(1.0 / l.ask for l in ticket)
        m1 = math.prod(1.0 / l.ask for l in current)
        assert m1 >= m0 - 1e-9
    return {"decision": "PROPOSE" if actions else "NO_CHANGE", "legs": scored,
            "actions": actions, "rejects": rejects, "ticket_after": current}
