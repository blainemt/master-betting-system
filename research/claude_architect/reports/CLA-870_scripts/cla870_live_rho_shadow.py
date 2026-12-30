#!/usr/bin/env python3
"""CLA-870 shadow layer: live / sharp-market integration of the CLA-809 rho builder.

RESEARCH ONLY. Not executed in the parallel runner (python3 is refused there).
Never imports kq, never sends orders or RFQs, never opens SQLite. Reads a pool JSON
and an optional quote-history JSONL (prices only) and writes shadow rows.

Schema: cla870.live_rho_shadow.v1 (one row per pool snapshot x variant x rung).

Stages (all point-in-time; every input must be stamped at or before `asof`):
  L0 fail-closed start check   (CLA-745 / CLA-804): unknown or past start -> block
  L1 re-quote at placement     (CLA-809 R6 + CLA-870 S5): every leg re-read; draft is advisory
  L2 staleness                 (CLA-870 S2 + odds_cache mtime): quote age and sharp-cache age
  L3 steam features            (CLA-870 S1): sp = mid_now - mid_6h; large moves pass through
  L4 sharp gap                 (CLA-799 V1 + CLA-870 S8): veto only at 90-96c with >= 2 books
  L5 builder                   (CLA-809 R1/R3 + caps): rho order, fewest legs to reach M
  L6 shadow-only re-rank ADJ   (CLA-870 S870-1): p_adj = mid - lam * sp for |sp| < 2.75c
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

SCHEMA = "cla870.live_rho_shadow.v1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}
LIVE_EXCLUDED = {"NCAAB"}            # standing order: no CBB legs on live tickets
FLOOR_LIVE, FLOOR_SHADOW, CEIL = 0.80, 0.70, 0.99
MAX_WIDTH_C = 4                      # CLA-809 V_WIDE / V_PROT_WIDE
PROT_MIN_ASK = 0.96                  # CLA-276/716/781/796
SMALL_MOVE_C = 2.75                  # |sp| below this is "small" (S1b)
LARGE_MOVE_C = 3.0                   # >= 3c moves pass through to the mid (S1)
LAM_PRIOR = 1.0                      # shadow only; walk-forward lam ranged 0.89-1.35 (S5)
QUOTE_MAX_AGE_MIN = 20               # re-quote if older (placement quote must be fresh)
SHARP_MAX_AGE_MIN = 30               # odds_cache file age; pool sharp_age_min is always 0 (CLA-801)
MIN_LEAD_MIN = 10                    # never place inside the last 10 minutes (CLA-809 R6)
TAX_BUDGET = 0.35                    # CLA-809 R3
MAX_PER_GAME = 3


@dataclass
class Leg:
    ticker: str
    side: str
    sport: str
    game: str
    entity: str
    ask: float
    bid: Optional[float]
    quote_ts: Optional[float]        # epoch seconds of the placement quote
    start_ts: Optional[float]        # verified scheduled start (epoch s)
    protected: bool = False
    yes_player_prop: bool = False
    player_no_ceiling: bool = False
    mid_6h: Optional[float] = None   # mid of the last quote at or before start - 6 h
    sharp_p: Optional[float] = None
    sharp_books: int = 0
    sharp_cache_age_min: Optional[float] = None
    flags: List[str] = field(default_factory=list)

    @property
    def width_c(self) -> Optional[int]:
        return None if self.bid is None else int(round((self.ask - self.bid) * 100))

    @property
    def mid(self) -> Optional[float]:
        return None if self.bid is None or self.bid <= 0 else (self.ask + self.bid) / 2

    @property
    def sp(self) -> float:
        if self.mid is None or self.mid_6h is None:
            return 0.0
        return self.mid - self.mid_6h


def veto(leg: Leg, asof: float, live: bool, floor: float) -> Optional[str]:
    """Return a veto code or None. Order matters only for the funnel counts."""
    if leg.sport not in CORE_SPORTS:
        return "V_SPORT"
    if live and leg.sport in LIVE_EXCLUDED:
        return "V_NCAAB"
    if leg.start_ts is None:
        return "L0_START_UNVERIFIED"
    if leg.start_ts - asof < MIN_LEAD_MIN * 60:
        return "L0_TOO_LATE_OR_INPLAY"
    if leg.yes_player_prop and not leg.protected:
        return "V_YES_PROP_NOT_PROT"
    if leg.player_no_ceiling:
        return "V_NO_CEILING"
    if leg.mid is None:
        return "V_NO_BID"
    if leg.quote_ts is None or (asof - leg.quote_ts) / 60 > QUOTE_MAX_AGE_MIN:
        return "L1_REQUOTE"           # not a veto on the leg: caller must re-read and retry
    w = leg.width_c
    if w is None or w > MAX_WIDTH_C:
        return "V_WIDE"
    if leg.protected and leg.side == "yes" and leg.ask < PROT_MIN_ASK:
        return "V_PROT_LT96"
    if not leg.protected and leg.ask >= 0.97 and w >= 2:
        return "V_97_WIDE"
    if not leg.protected and not (floor <= leg.mid <= CEIL):
        return "V_FLOOR"
    # L4: sharp-gap veto, the CLA-799 V1 carve-out only (90-96c, >= 2 books, fresh cache)
    if (leg.sharp_p is not None and leg.sharp_books >= 2 and 0.90 <= leg.ask < 0.96
            and (leg.sharp_cache_age_min is not None and leg.sharp_cache_age_min <= SHARP_MAX_AGE_MIN)
            and leg.sharp_p <= leg.ask - 0.03):
        return "L4_SHARP_V1"
    return None


def annotate(leg: Leg) -> None:
    """Telemetry flags (no gating): steam size class and stale sharp cache."""
    spc = leg.sp * 100
    if abs(spc) >= LARGE_MOVE_C:
        leg.flags.append("STEAM_LARGE_PASS_THROUGH")   # use the new mid, never the 6 h mid
    elif abs(spc) >= 1.0:
        leg.flags.append("STEAM_SMALL_FALL" if spc < 0 else "STEAM_SMALL_RISE")
    if leg.sharp_p is not None and (leg.sharp_cache_age_min is None
                                    or leg.sharp_cache_age_min > SHARP_MAX_AGE_MIN):
        leg.flags.append("SHARP_STALE")


def p_adj(leg: Leg, lam: float) -> float:
    """S870-1 shadow probability. Small moves revert; large moves pass through."""
    m = leg.mid
    assert m is not None
    if abs(leg.sp * 100) < SMALL_MOVE_C:
        return min(0.989, max(0.5, m - lam * leg.sp))
    return m


def rho(ask: float, p: float) -> float:
    return math.log(1 / ask) / math.log(1 / p)


def build(legs: List[Leg], M: float, key) -> Dict:
    """CLA-809 R1: anchors are handled by the caller; this fills multiplier legs."""
    target, lnM, used_ent, per_game, out = math.log(M), 0.0, set(), {}, []
    for lg in sorted(legs, key=key, reverse=True):
        if lnM >= target:
            break
        if lg.entity in used_ent or per_game.get(lg.game, 0) >= MAX_PER_GAME:
            continue
        used_ent.add(lg.entity)
        per_game[lg.game] = per_game.get(lg.game, 0) + 1
        lnM += math.log(1 / lg.ask)
        out.append(lg)
    tax = sum(math.log(lg.ask / lg.mid) for lg in out)
    return {
        "reached": lnM >= target,
        "n_legs": len(out),
        "posted_mult": math.exp(lnM),
        "p_win_mid": math.exp(sum(math.log(lg.mid) for lg in out)),
        "spread_tax": tax,
        "fair_share": math.exp(-tax),
        "within_tax_budget": tax <= TAX_BUDGET,
        "exp_misses_mid": sum(1 - lg.mid for lg in out),
        "n_small_rise": sum("STEAM_SMALL_RISE" in lg.flags for lg in out),
        "n_small_fall": sum("STEAM_SMALL_FALL" in lg.flags for lg in out),
        "legs": [f"{lg.ticker}:{lg.side}" for lg in out],
    }


def run(legs: List[Leg], asof: float, rungs=(100, 250, 500, 1000), live=True,
        floor=FLOOR_LIVE, lam=LAM_PRIOR, pool_generated: str = "") -> List[Dict]:
    funnel: Dict[str, int] = {}
    ok: List[Leg] = []
    for lg in legs:
        v = veto(lg, asof, live, floor)
        if v:
            funnel[v] = funnel.get(v, 0) + 1
            continue
        annotate(lg)
        ok.append(lg)
    non_anchor = [lg for lg in ok if not lg.protected]
    rows = []
    for M in rungs:
        for variant, key in (("rho_mid", lambda l: rho(l.ask, l.mid)),
                             ("rho_adj_shadow", lambda l: rho(l.ask, p_adj(l, lam)))):
            r = build(non_anchor, M, key)
            r.update({"schema": SCHEMA, "pool_generated": pool_generated, "asof": asof,
                      "variant": variant, "rung": M, "live_universe": live, "floor": floor,
                      "lam": lam if variant == "rho_adj_shadow" else None,
                      "eligible_legs": len(ok), "veto_counts": funnel})
            rows.append(r)
    return rows


def _selftest() -> None:
    a = Leg("T1", "no", "NHL", "G1", "E1", 0.80, 0.79, 1000.0, 1000.0 + 7200, mid_6h=0.80)
    assert a.width_c == 1 and abs(a.mid - 0.795) < 1e-9
    assert veto(a, 1000.0, True, 0.70) is None
    assert abs(p_adj(a, 1.0) - 0.80) < 1e-9          # fell 0.5c -> adj back up 0.5c
    b = Leg("T2", "yes", "NCAAB", "G2", "E2", 0.85, 0.84, 1000.0, 1000.0 + 7200)
    assert veto(b, 1000.0, True, 0.70) == "V_NCAAB"
    c = Leg("T3", "yes", "NBA", "G3", "E3", 0.95, 0.94, 1000.0, 1000.0 + 7200, protected=True)
    assert veto(c, 1000.0, True, 0.70) == "V_PROT_LT96"
    d = Leg("T4", "no", "NBA", "G4", "E4", 0.85, 0.84, 1000.0 - 3600, 1000.0 + 7200)
    assert veto(d, 1000.0, True, 0.70) == "L1_REQUOTE"
    e = Leg("T5", "no", "NBA", "G5", "E5", 0.85, 0.84, 1000.0, 1000.0 + 300)
    assert veto(e, 1000.0, True, 0.70) == "L0_TOO_LATE_OR_INPLAY"
    f = Leg("T6", "no", "NBA", "G6", "E6", 0.80, 0.79, 1000.0, 1000.0 + 7200, mid_6h=0.75)
    annotate(f)
    assert "STEAM_LARGE_PASS_THROUGH" in f.flags and abs(p_adj(f, 1.0) - f.mid) < 1e-9
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _selftest()
    else:
        print(json.dumps({"schema": SCHEMA, "note": "library; call run() from a shadow driver"}))
