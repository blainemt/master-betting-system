"""CLA-386 leg-selection rules for the "Queued for Freebuff Pro" topic (EXT-001/002/003).

RESEARCH / SHADOW ONLY. NOT EXECUTED in the authoring session (python3 was refused there);
every threshold below comes from the inline jq programs in README.md (P1-P8).
This module never places orders, never sends RFQs, never reads a database and never
moves a rung. It annotates candidate legs and tickets and returns shadow rows.

Rules implemented (report section 5):
  G1  admit on the tight mid, never on the ask or a model edge
  G2  quote width <= 4c (BP-87 MAX_SPREAD), 98c+ veto on boosters
  B1  EXT-001 distance gate for NFL / MLB game-total tails (walk-forward minimum distance)
  B2  one tail booster per game; at most 3 game-line legs per sport per ticket
  B3  safer rung capped -> switch game, never a tighter rung on the same game
  P1  every YES player prop must be *PROT; *PROT YES needs mid >= 0.96
  P2  EXT-002a / EXT-002b are tags only (no admission effect)
  X1  EXT-003: no side tilt, no 50-70c band preference, no maker / RFQ path
  T1  Protected Picks on every Kalshi parlay; no NCAAB legs on live tickets
  D1  Dabble slips exactly 16 legs, NHL legs only after goalie confirmation
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

SCHEMA = "cla386.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_TICKET_EXCLUDED_SPORTS = {"ncaab"}  # standing order: no CBB legs on live tickets

MAX_WIDTH = 0.04          # BP-87 guardrail (tail_total_boosters.MAX_SPREAD)
BOOSTER_MAX_MID = 0.98    # CLA-363: 98c+ legs waste multiplier
PROT_YES_MIN_MID = 0.96   # CLA-359/369/377: *PROT YES under 96c fails forward
MAX_BOOSTERS_PER_GAME = 1
MAX_GAME_LINE_LEGS_PER_SPORT = 3
MAX_LEGS_PER_GAME = 3     # CLA-377 compliant capacity at <= 3 per game
DABBLE_LEGS = 16

# EXT-001 walk-forward minimum distances from the market median (points / runs).
# Chosen as the largest distance any recent fold selected, so the rule is conservative.
# NFL: README P2 (2018-2026 folds), MLB: P2 (2022-2025 folds).
DIST_GATE = {
    ("nfl", "ceiling", 0.90): 18.0,   # wf hit 90.3 (mean p 90.6), 2,455 games
    ("nfl", "ceiling", 0.95): 24.0,   # wf hit 94.9 (95.4)
    ("nfl", "floor", 0.90): 17.0,     # wf hit 92.1 (90.9)
    ("nfl", "floor", 0.95): 22.0,     # wf hit 96.2 (95.4)
    ("mlb", "ceiling", 0.90): 6.5,    # wf hit 91.1 (91.1), 8,665 games
    ("mlb", "ceiling", 0.95): 8.5,    # wf hit 95.6 (95.5)
    ("mlb", "floor", 0.90): 5.0,      # wf hit 91.5 (91.4)
    ("mlb", "floor", 0.95): 6.0,      # wf hit 95.4 (95.6)
}
# Classes with no reliable history in this desk's files: no distance gate, mid only + tag.
NO_GATE_TAG = "ext001_no_distance_history"


@dataclass
class Leg:
    ticker: str
    sport: str
    kind: str                  # "game_total" | "spread" | "player_prop" | "moneyline" | "team_total"
    side: str                  # "yes" | "no"
    bid: float
    ask: float
    game_id: str
    player_id: Optional[str] = None
    leg_class: Optional[str] = None      # "ceiling" | "floor" for game-line tails
    dist: Optional[float] = None         # |rung - market median|
    protected: bool = False              # *PROT market
    is_booster: bool = False
    goalie_confirmed: Optional[bool] = None
    tags: List[str] = field(default_factory=list)

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0

    @property
    def width(self) -> float:
        return self.ask - self.bid


def distance_class(leg: Leg) -> Optional[float]:
    """Return the probability class (0.90 / 0.95) the leg qualifies for, or None."""
    if leg.kind != "game_total" or leg.leg_class is None or leg.dist is None:
        return None
    best = None
    for q in (0.90, 0.95):
        need = DIST_GATE.get((leg.sport, leg.leg_class, q))
        if need is not None and leg.dist >= need:
            best = q
    return best


def admit_leg(leg: Leg, floor_p: float, live_ticket: bool = True) -> Dict:
    """Leg-level admission. Returns {"admit": bool, "reasons": [...], "tags": [...]}."""
    reasons: List[str] = []
    tags: List[str] = list(leg.tags)
    if leg.sport not in CORE_SPORTS:
        reasons.append("non_core_sport")
    if live_ticket and leg.sport in LIVE_TICKET_EXCLUDED_SPORTS:
        reasons.append("ncaab_excluded_on_live_tickets")
    if leg.width > MAX_WIDTH + 1e-9:
        reasons.append("width_gt_4c")
    if leg.mid < floor_p:                       # G1: admit on the mid
        reasons.append("mid_below_floor")
    if leg.kind == "player_prop" and leg.side == "yes":
        if not leg.protected:
            reasons.append("yes_prop_not_prot")
        elif leg.mid < PROT_YES_MIN_MID:
            reasons.append("prot_yes_mid_lt_96c")
    if leg.kind == "player_prop" and leg.side == "no" and leg.leg_class == "ceiling":
        reasons.append("player_no_ceiling_trap")
    if leg.is_booster:
        if leg.mid >= BOOSTER_MAX_MID:
            reasons.append("booster_98c_plus")
        if leg.kind == "game_total" and leg.sport in ("nfl", "mlb"):
            q = distance_class(leg)
            if q is None:
                reasons.append("ext001_distance_short")
            else:
                tags.append(f"ext001_class_{int(q * 100)}")
        elif leg.kind == "game_total":
            tags.append(NO_GATE_TAG)
        if leg.sport == "nhl" and leg.goalie_confirmed is not True:
            reasons.append("nhl_goalie_unconfirmed")
    return {"admit": not reasons, "reasons": reasons, "tags": tags}


def ticket_checks(legs: Sequence[Leg], protected_picks_on: bool) -> Dict:
    """Ticket-level independence and exposure caps (rules T1, B2)."""
    fails: List[str] = []
    if not protected_picks_on:
        fails.append("protected_picks_off")
    per_game: Dict[str, int] = {}
    boosters_per_game: Dict[str, int] = {}
    line_legs_per_sport: Dict[str, int] = {}
    players: Dict[str, int] = {}
    for lg in legs:
        per_game[lg.game_id] = per_game.get(lg.game_id, 0) + 1
        if lg.is_booster:
            boosters_per_game[lg.game_id] = boosters_per_game.get(lg.game_id, 0) + 1
        if lg.kind in ("game_total", "spread", "team_total"):
            line_legs_per_sport[lg.sport] = line_legs_per_sport.get(lg.sport, 0) + 1
        if lg.player_id:
            players[lg.player_id] = players.get(lg.player_id, 0) + 1
    if any(n > MAX_LEGS_PER_GAME for n in per_game.values()):
        fails.append("gt_3_legs_one_game")
    if any(n > MAX_BOOSTERS_PER_GAME for n in boosters_per_game.values()):
        fails.append("gt_1_booster_one_game")
    if any(n > MAX_GAME_LINE_LEGS_PER_SPORT for n in line_legs_per_sport.values()):
        fails.append("gt_3_game_line_legs_one_sport")
    if any(n > 1 for n in players.values()):
        fails.append("same_player_stack")          # CLA-282/362: stacks under-hit
    log_mult = sum(-math.log(lg.ask) for lg in legs)
    log_fair = sum(-math.log(lg.mid) for lg in legs)
    return {
        "ok": not fails,
        "fails": fails,
        "approx_multiplier_at_asks": math.exp(log_mult),
        "p_all_hit_at_mids": math.exp(-log_fair),
        "expected_misses_at_mids": sum(1 - lg.mid for lg in legs),
        "kappa": (log_mult / log_fair) if log_fair > 0 else None,
    }


def replace_capped_booster(capped: Leg, pool: Sequence[Leg], floor_p: float) -> Optional[Leg]:
    """Rule B3: when the safer rung is at its cap, take the best admitted booster from a
    DIFFERENT game; never a tighter rung (smaller dist) on the capped game."""
    cands = [lg for lg in pool
             if lg.is_booster and lg.game_id != capped.game_id
             and admit_leg(lg, floor_p)["admit"]]
    return max(cands, key=lambda lg: (lg.mid, -lg.width), default=None)


def dabble_checks(legs: Sequence[Dict]) -> Dict:
    fails = []
    if len(legs) != DABBLE_LEGS:
        fails.append("dabble_not_16_legs")
    if any(lg.get("sport") not in CORE_SPORTS for lg in legs):
        fails.append("non_core_sport")
    if any(lg.get("sport") == "nhl" and lg.get("goalie_confirmed") is not True for lg in legs):
        fails.append("nhl_goalie_unconfirmed")
    players = [lg.get("player_id") for lg in legs if lg.get("player_id")]
    if len(players) != len(set(players)):
        fails.append("same_player_twice")
    return {"ok": not fails, "fails": fails}


def shadow_row(leg: Leg, floor_p: float, ts_utc: str, slate_date: str) -> Dict:
    a = admit_leg(leg, floor_p)
    return {
        "schema": SCHEMA, "row_type": "leg_rule", "ts_utc": ts_utc, "slate_date": slate_date,
        "ticker": leg.ticker, "sport": leg.sport, "kind": leg.kind, "side": leg.side,
        "bid": leg.bid, "ask": leg.ask, "mid": round(leg.mid, 4), "width": round(leg.width, 4),
        "leg_class": leg.leg_class, "dist": leg.dist, "protected": leg.protected,
        "is_booster": leg.is_booster, "ext001_class": distance_class(leg),
        "admit": a["admit"], "reasons": a["reasons"], "tags": a["tags"],
        "p_leg": round(leg.mid, 4), "shadow_only": True, "shadow_stake_usd": 0.0,
    }


def selftest() -> None:
    # Worked example 6.1 (README P9 rows): NENYJ-59 passes the live envelope but not B1.
    nenyj = Leg("KXNFLTOTAL-26DEC27NENYJ-59", "nfl", "game_total", "no", 0.89, 0.92, "NENYJ",
                leg_class="ceiling", dist=17.5, is_booster=True)
    assert admit_leg(nenyj, 0.90)["reasons"] == ["ext001_distance_short"]
    sfkc = Leg("KXNFLTOTAL-26DEC27SFKC-67", "nfl", "game_total", "no", 0.91, 0.92, "SFKC",
               leg_class="ceiling", dist=19.375, is_booster=True)
    assert admit_leg(sfkc, 0.90)["admit"]
    tbatl = Leg("KXNFLTOTAL-26DEC27TBATL-64", "nfl", "game_total", "no", 0.93, 0.95, "TBATL",
                leg_class="ceiling", dist=22.5, is_booster=True)
    lacmia = Leg("KXNFLTOTAL-26DEC27LACMIA-63", "nfl", "game_total", "no", 0.93, 0.95, "LACMIA",
                 leg_class="ceiling", dist=20.5, is_booster=True)
    t = ticket_checks([sfkc, tbatl, lacmia], protected_picks_on=True)
    assert t["ok"]
    assert abs(t["approx_multiplier_at_asks"] - 1.2044) < 1e-3
    assert abs(t["p_all_hit_at_mids"] - 0.8085) < 1e-3
    assert abs(t["kappa"] - 0.8748) < 1e-3
    prot = Leg("X-PROT", "nba", "player_prop", "yes", 0.94, 0.95, "G1", player_id="p1", protected=True)
    assert "prot_yes_mid_lt_96c" in admit_leg(prot, 0.90)["reasons"]
    assert dabble_checks([{"sport": "nba", "player_id": str(i)} for i in range(15)])["fails"] == ["dabble_not_16_legs"]
    print("cla386 selftest ok")


if __name__ == "__main__":
    selftest()
