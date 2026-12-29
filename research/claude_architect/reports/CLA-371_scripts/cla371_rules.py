"""CLA-371 leg-selection rulebook prototype (SHADOW ONLY).

Research/spec code. It never places orders, never sends RFQs, never imports a
trading client and never opens a database. Inputs are leg dicts read from JSON
files that already exist on disk; outputs are shadow rows (schema
`cla371.leg_rule.v1`) and rung proposals (`cla371.rung.v1`).

Every threshold below cites the report section that justifies it
(research/claude_architect/reports/cla-371_leg_selection_rules_not_done.md).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED_SPORTS = {"ncaab"}          # standing order: no CBB legs on live tickets

# ---- thresholds (report section 4) -------------------------------------
W_MAX = 0.03            # R2: quote width cap (ask - bid); >0.05 is a hard veto anywhere
W_HARD = 0.05
BOOST_ASK_LO = 0.85     # R3: booster band, ask in [0.85, 0.95)
BOOST_ASK_HI = 0.95
PROT_ASK_MIN = 0.96     # R4: *PROT YES must be asked at 96c or more
PROT_ASK_MAX = 0.97     # R4: 98c+ protected anchors add drag (kappa_real 0.31) -> anchors 96-97c
ANCHOR_MAX = 3          # R4: at most 3 protected anchors per ticket
PER_GAME_MAX = 2        # R6: at most 2 legs per game
GAME_LEVEL_PER_GAME = 1 # R6: at most 1 game-level leg (spread/total/ML) per game
DRAG_MIN = 0.75         # R8: ticket drag R = prod(p_hit/ask) must stay >= 0.75 (P(win) >= 0.75/M)
# NOTE: an expected-miss budget below ln(M) is infeasible at fair prices (misses ~ ln M,
# CLA-357), so the budget is expressed as drag, not as a miss count.

# Posted multiple needed to clear each rung after the dollar floor (CLA-361 s1)
POSTED_NEEDED = {100: 118.0, 250: 404.0, 500: 2105.0, 1000: None}


def qp(u: float) -> float:
    """Marginal RFQ credit schedule fitted by CLA-360 (log posted -> log fill)."""
    if u <= 3.0:
        return u
    if u <= 5.70:
        return 3.0 + 0.90 * (u - 3.0)
    if u <= 6.91:
        return 5.43 + 0.73 * (u - 5.70)
    if u <= 8.01:
        return 6.3133 + 0.53 * (u - 6.91)
    return 6.8963 + 0.42 * (u - 8.01)


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    game: str
    leg_type: str           # prot_yes_floor | spread_no | team_total_yes | team_total_no | tail_total_no | moneyline_yes | player_no_ceiling | std_prop_yes
    ask: float
    bid: float | None
    player: str | None = None
    in_play: bool = False
    source_tags: tuple = ()  # provenance of any non-price feature used (rule R0)
    extra: dict = field(default_factory=dict)

    @property
    def width(self) -> float | None:
        return None if self.bid is None else round(self.ask - self.bid, 4)

    @property
    def mid(self) -> float:
        if self.bid is None or self.bid <= 0:
            return self.ask - 0.01
        return (self.ask + self.bid) / 2.0

    @property
    def p_hit(self) -> float:
        """R1: the leg probability is the mid; *PROT YES under 96c is haircut 4c (and vetoed by R4)."""
        m = self.mid
        if self.leg_type == "prot_yes_floor" and self.ask < PROT_ASK_MIN:
            return min(m, self.ask - 0.04)
        return m

    @property
    def kappa(self) -> float:
        """ln(ask)/ln(p): payout bought per unit of log-probability spent (CLA-356)."""
        p = min(self.p_hit, 0.9999)
        return math.log(self.ask) / math.log(p)

    @property
    def is_game_level(self) -> bool:
        return self.leg_type in {"spread_no", "team_total_yes", "team_total_no", "tail_total_no", "moneyline_yes"}

    @property
    def unit(self) -> str:
        return f"{self.game}:{self.player}" if self.player else f"{self.game}:{self.leg_type}"


APPROVED_SOURCES = {"kalshi_quote", "injury_report", "goalie_confirm", "lineup_confirm"}


def veto_reasons(leg: Leg) -> list[str]:
    """Hard vetoes (report section 4.2). Any reason -> the leg never enters a live ticket."""
    r = []
    if leg.sport not in CORE_SPORTS:
        r.append("V0_NON_CORE_SPORT")
    if leg.sport in LIVE_EXCLUDED_SPORTS:
        r.append("V1_NCAAB_LIVE_EXCLUDED")
    # R0: provenance gate. Features from unreached / unvalidated sources carry no weight.
    bad_src = [s for s in leg.source_tags if s not in APPROVED_SOURCES]
    if bad_src:
        r.append("V2_UNVALIDATED_SOURCE:" + ",".join(sorted(bad_src)))
    if leg.in_play:
        r.append("V3_IN_PLAY")
    if leg.bid is None or leg.bid <= 0:
        r.append("V4_NO_BID")
    elif leg.width > W_HARD:
        r.append("V5_WIDTH_GT_5C")
    if leg.leg_type == "player_no_ceiling":
        r.append("V6_PLAYER_NO_CEILING")      # standing order
    if leg.leg_type == "std_prop_yes":
        r.append("V7_YES_PROP_NOT_PROT")      # *PROT mandatory on YES player props
    if leg.leg_type == "prot_yes_floor" and leg.ask < PROT_ASK_MIN:
        r.append("V8_PROT_UNDER_96C")
    return r


def tier(leg: Leg) -> str:
    """Admission tier after vetoes (report section 4.3)."""
    if veto_reasons(leg):
        return "EXCLUDE"
    w = leg.width
    if leg.leg_type == "prot_yes_floor":
        if PROT_ASK_MIN <= leg.ask <= PROT_ASK_MAX and w <= W_MAX:
            return "ANCHOR"
        return "ANCHOR_RESERVE"       # 98c+ or 4-5c wide: only if no ANCHOR exists for that slot
    if BOOST_ASK_LO <= leg.ask < BOOST_ASK_HI and w <= W_MAX and leg.mid >= 0.85:
        return "BOOSTER"
    return "EXCLUDE_BAND"


def build_rung(legs: list[Leg], target: int, used_units: Counter | None = None,
               max_unit_reuse: int = 1) -> dict:
    """Greedy rung builder (report section 4.5).

    1. Take up to ANCHOR_MAX protected anchors, highest p_hit first, one per player.
    2. Add BOOSTERs by kappa descending (ties: p_hit), honouring per-game caps and
       cross-ticket unit reuse, until qp(sum ln(1/ask)) >= ln(posted_needed).
    3. Reject the rung if expected misses exceed the rung budget.
    """
    need = POSTED_NEEDED.get(target)
    if need is None:
        return {"schema": "cla371.rung.v1", "target": target, "status": "INFEASIBLE_ABOVE_CAP", "legs": []}
    used_units = used_units if used_units is not None else Counter()
    per_game = Counter(); game_level = Counter(); units = set(); chosen = []

    def ok(l: Leg) -> bool:
        if l.unit in units or used_units[l.unit] >= max_unit_reuse:
            return False
        if per_game[l.game] >= PER_GAME_MAX:
            return False
        if l.is_game_level and game_level[l.game] >= GAME_LEVEL_PER_GAME:
            return False
        return True

    def add(l: Leg):
        chosen.append(l); units.add(l.unit); per_game[l.game] += 1
        if l.is_game_level:
            game_level[l.game] += 1

    anchors = sorted([l for l in legs if tier(l) == "ANCHOR"], key=lambda l: (-l.p_hit, l.ask))
    for l in anchors:
        if sum(1 for c in chosen if c.leg_type == "prot_yes_floor") >= ANCHOR_MAX:
            break
        if ok(l):
            add(l)
    boosters = sorted([l for l in legs if tier(l) == "BOOSTER"], key=lambda l: (-l.kappa, -l.p_hit))
    u = sum(-math.log(l.ask) for l in chosen)
    for l in boosters:
        if qp(u) >= math.log(need):
            break
        if ok(l):
            add(l); u += -math.log(l.ask)
    reached = qp(u) >= math.log(need)
    exp_miss = sum(1 - l.p_hit for l in chosen)
    p_all = math.prod(l.p_hit for l in chosen) if chosen else 0.0
    drag = math.prod(l.p_hit / l.ask for l in chosen) if chosen else 1.0
    status = "OK" if reached else "POOL_SHORT"
    if reached and drag < DRAG_MIN:
        status = "DRAG_FAIL"
    return {
        "schema": "cla371.rung.v1", "target": target, "status": status, "n_legs": len(chosen),
        "posted_proxy": round(math.exp(u), 1), "fill_proxy": round(math.exp(qp(u)), 1),
        "posted_needed": need, "exp_misses": round(exp_miss, 3), "p_all_mid": round(p_all, 5),
        "drag_R": round(drag, 3), "r_over_m": round(p_all * math.exp(qp(u)), 3),
        "games": len(per_game), "max_legs_per_game": max(per_game.values()) if per_game else 0,
        "legs": [{"ticker": l.ticker, "side": l.side, "type": l.leg_type, "sport": l.sport, "ask": l.ask,
                  "bid": l.bid, "mid": round(l.mid, 3), "kappa": round(l.kappa, 3)} for l in chosen],
    }


def lint_ticket(legs: list[Leg], target: int | None = None) -> list[str]:
    """Pre-bet lint (report section 6). Empty list = pass."""
    out = []
    for l in legs:
        for v in veto_reasons(l):
            out.append(f"{l.ticker}:{v}")
    pg = Counter(l.game for l in legs)
    for g, c in pg.items():
        if c > PER_GAME_MAX:
            out.append(f"GAME_CAP:{g}:{c}")
    gl = Counter(l.game for l in legs if l.is_game_level)
    for g, c in gl.items():
        if c > GAME_LEVEL_PER_GAME:
            out.append(f"GAME_LEVEL_CAP:{g}:{c}")
    pu = Counter(l.unit for l in legs)
    for u_, c in pu.items():
        if c > 1:
            out.append(f"SAME_PLAYER_STACK:{u_}:{c}")
    for l in legs:
        t = tier(l)
        if t in ("EXCLUDE_BAND",):
            out.append(f"{l.ticker}:BAND")
    if sum(1 for l in legs if l.leg_type == "prot_yes_floor") > ANCHOR_MAX:
        out.append("ANCHOR_COUNT")
    drag = math.prod(l.p_hit / l.ask for l in legs) if legs else 1.0
    if drag < DRAG_MIN:
        out.append(f"DRAG:{drag:.3f}<{DRAG_MIN}")
    return out


def shadow_row(leg: Leg, as_of: str) -> dict:
    return {
        "schema": "cla371.leg_rule.v1", "shadow_only": True, "as_of": as_of,
        "ticker": leg.ticker, "side": leg.side, "sport": leg.sport, "game": leg.game,
        "leg_type": leg.leg_type, "player": leg.player, "ask": leg.ask, "bid": leg.bid,
        "width": leg.width, "mid": round(leg.mid, 4), "p_hit": round(leg.p_hit, 4),
        "kappa": round(leg.kappa, 4), "unit": leg.unit, "tier": tier(leg),
        "vetoes": veto_reasons(leg), "source_tags": list(leg.source_tags),
    }


# ---- Dabble 16 (report section 5) -------------------------------------
DABBLE_SIZE = 16
DABBLE_Q_MIN = 0.70        # D2: market (no-vig) probability floor
DABBLE_GAP_MAX = 0.03      # D3: model may not exceed market by more than 3 pp (rank by market)
DABBLE_PER_GAME = 2        # D4
DABBLE_PER_TEAM_SIDE = 1   # D4: one leg per team per stat-side bucket


def dabble_select(cands: list[dict]) -> dict:
    """cands: dicts with player, team, ev (game id), lg, stat, side, line, q (market no-vig), pe (model).
    Returns exactly 16 legs or status SHORT. Ranking: market q descending (D1)."""
    elig = []; vetoed = Counter()
    for c in cands:
        if c.get("lg") not in CORE_SPORTS and c.get("lg") not in {"cfb", "cbb"}:
            vetoed["NON_CORE"] += 1; continue
        q = c.get("q")
        if q is None:
            vetoed["NO_MARKET_Q"] += 1; continue
        pe = c.get("pe")
        if pe is not None and pe - q > DABBLE_GAP_MAX:
            # D3: big model-over-market gaps are where the model is wrong, not the market
            vetoed["MODEL_GAP_GT_3PP"] += 1; continue
        elig.append(c)
    elig.sort(key=lambda c: (-c["q"], c.get("player") or ""))
    n_games = len({c["ev"] for c in elig}) or 1
    game_cap = max(DABBLE_PER_GAME, math.ceil(DABBLE_SIZE / n_games))   # D4: relax only on small slates
    per_game = Counter(); seen_player = set(); team_side = Counter(); out = []; low_q_fill = 0
    # pass 1: q >= DABBLE_Q_MIN ; pass 2 (only if short): best remaining q, flagged LOW_Q_FILL
    for pass_no in (1, 2):
        for c in elig:
            if len(out) == DABBLE_SIZE:
                break
            if c in out or (pass_no == 1 and c["q"] < DABBLE_Q_MIN):
                continue
            if c["player"] in seen_player:
                continue
            if per_game[c["ev"]] >= game_cap:
                continue
            ts = (c["ev"], c.get("team"), c.get("stat"), c.get("side"))
            if team_side[ts] >= DABBLE_PER_TEAM_SIDE:
                continue
            out.append(c); seen_player.add(c["player"]); per_game[c["ev"]] += 1; team_side[ts] += 1
            if pass_no == 2:
                low_q_fill += 1
    status = "OK" if len(out) == DABBLE_SIZE else "SHORT"
    return {"schema": "cla371.dabble16.v1", "status": status, "n": len(out), "low_q_fill": low_q_fill,
            "game_cap": game_cap, "games": n_games,
            "vetoed": dict(vetoed),
            "exp_hits_q": round(sum(c["q"] for c in out), 3),
            "p16_q": round(math.prod(c["q"] for c in out), 6) if out else 0.0,
            "legs": out}
