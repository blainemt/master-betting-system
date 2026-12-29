"""CLA-471 dependence shadow: leg probability rule, ticket dependence lint, and
slate overdispersion monitor.

Status: research prototype. Python was refused in the parallel runner, so this file
has NOT been executed. The jq programs in README.md (S1, B1, P1, P4) are the executed
reference and the source of every golden value quoted in the report.

Shadow only: this script reads pool/ticket JSON and writes JSONL rows. It never sends
orders or RFQs, and it never opens a SQLite database.

Usage (shadow):
    python3 cla471_dependence_shadow.py --ticket ticket.json --out shadow.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable

GAME_UNIT_KINDS = ("game_total", "moneyline", "spread", "team_total")
MID_OK_CLASSES = {"TIGHT", "WIDE_5_7C", "WIDE_BID_BACKED"}
YES_PLAYER = {"PROT_FLOOR_YES", "STD_PROP_YES"}
NO_PLAYER = {"PROP_CEILING_NO"}
RHO_SAME_PLAYER = 0.15  # full-sample log-loss optimum (P2); shadow only, never used to rank


# ---------------------------------------------------------------- S1: leg probability
def quote_class(ask: float | None, bid: float | None) -> str:
    """CLA-453 quote classes (thresholds copied from its stage 2)."""
    if ask is None or bid is None or bid <= 0:
        return "NO_BID"
    if ask < 0.7999 or ask > 0.9801:
        return "OUT_OF_BAND"
    if bid < 0.2999:
        return "EMPTY_BOOK"
    w = round((ask - bid) * 100)
    if w >= 8:
        return "WIDE_BID_BACKED"
    if w >= 5:
        return "WIDE_5_7C"
    return "TIGHT"


def leg_probability(ask, bid, cal_p=None, p_engine=None) -> tuple[float | None, str]:
    """Mid only when the book is bid-backed; otherwise the ask (S1 rule).

    Trap fixed in this brief: a raw mid on an EMPTY_BOOK / OUT_OF_BAND quote sits
    near 0.50 and manufactures fake correlation in any residual-product statistic.
    """
    qc = quote_class(ask, bid)
    if qc in MID_OK_CLASSES:
        return (ask + bid) / 2.0, "mid"
    if ask is not None:
        return ask, "ask"
    if cal_p is not None:
        return cal_p, "cp"
    if p_engine is not None:
        return p_engine, "engine"
    return None, "none"


# ---------------------------------------------------------------- leg model
@dataclass
class Leg:
    ticker: str
    side: str
    cls: str
    game: str
    unit: str  # "<game>|<player code>" or "<game>|spread" etc.
    p: float | None
    prot: bool = False
    ask: float | None = None
    y: int | None = None  # outcome, only for post-mortem replays

    @property
    def is_player(self) -> bool:
        tail = self.unit.split("|", 1)[1] if "|" in self.unit else ""
        return not tail.startswith(GAME_UNIT_KINDS)

    @property
    def direction(self) -> int:
        if self.cls in YES_PLAYER:
            return 1
        if self.cls in NO_PLAYER:
            return -1
        return 0

    @property
    def leg_id(self) -> str:
        return f"{self.ticker}:{self.side}"


# ---------------------------------------------------------------- normal helpers (match jq B1)
def phi_cdf(x: float) -> float:
    """Abramowitz-Stegun 7.1.26, identical constants to the jq stage."""
    s = -1.0 if x < 0 else 1.0
    z = abs(x) / math.sqrt(2.0)
    t = 1.0 / (1.0 + 0.3275911 * z)
    poly = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t
    return 0.5 * (1.0 + s * (1.0 - poly * math.exp(-z * z)))


def phi_inv(p: float) -> float:
    lo, hi = -8.0, 8.0
    for _ in range(46):
        m = (lo + hi) / 2.0
        if phi_cdf(m) < p:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2.0


_Z = [-5.0 + 0.25 * j for j in range(41)]
_W0 = [math.exp(-z * z / 2.0) for z in _Z]
_W = [w / sum(_W0) for w in _W0]


def block_all_hit(probs: list[float], dirs: list[int], rho: float) -> float:
    """One-factor Gaussian copula P(all legs of one player hit); dirs +1 YES, -1 NO."""
    q = [min(max(p, 0.01), 0.995) for p in probs]
    if rho <= 0:
        return math.prod(q)
    c = [phi_inv(x) for x in q]
    sr, sq = math.sqrt(rho), math.sqrt(1.0 - rho)
    total = 0.0
    for z, w in zip(_Z, _W):
        prod = 1.0
        for ci, di in zip(c, dirs):
            prod *= phi_cdf((ci + di * sr * z) / sq)
        total += w * prod
    return total


# ---------------------------------------------------------------- ticket lint
@dataclass
class LintResult:
    flags: dict[str, list[str]] = field(default_factory=dict)
    p_indep: float | None = None
    p_copula: float | None = None
    n_legs: int = 0
    n_units_stacked: int = 0


def ticket_dependence_lint(legs: list[Leg], rho: float = RHO_SAME_PLAYER) -> LintResult:
    """Flags (shadow): D1 PLAYER_DUP, D2 MIXED_DIR, D3 PROT_LT96_IN_STACK, D4 UNPROT_YES_IN_STACK.

    D1 is the only flag that is an action candidate (one leg per player, keep the highest p).
    D2-D4 restate rules that already exist (*PROT YES needs 96c+, no unprotected YES) so the
    audit can show which rule a stacked leg violated. Game-exclusivity and anti-aligned
    vetoes are deliberately NOT included: their dropped legs hit at or above the mid (P4 R4/R5).
    """
    res = LintResult(n_legs=len(legs))
    by_unit: dict[str, list[Leg]] = defaultdict(list)
    for leg in legs:
        if leg.is_player:
            by_unit[leg.unit].append(leg)
    flags: dict[str, list[str]] = defaultdict(list)
    for unit, group in by_unit.items():
        if len(group) < 2:
            continue
        res.n_units_stacked += 1
        ranked = sorted(group, key=lambda g: -(g.p if g.p is not None else (g.ask or 0.5)))
        for extra in ranked[1:]:
            flags["D1_PLAYER_DUP"].append(extra.leg_id)
        if len({g.direction for g in group}) > 1:
            flags["D2_MIXED_DIR"].extend(g.leg_id for g in group if g.direction == 1)
        for g in group:
            if g.cls == "PROT_FLOOR_YES" and g.ask is not None and g.ask < 0.96:
                flags["D3_PROT_LT96_IN_STACK"].append(g.leg_id)
            if g.cls == "STD_PROP_YES":
                flags["D4_UNPROT_YES_IN_STACK"].append(g.leg_id)
    res.flags = dict(flags)
    if all(leg.p is not None for leg in legs):
        p_indep = math.prod(leg.p for leg in legs)
        p_cop = p_indep
        for group in by_unit.values():
            if len(group) >= 2:
                pi = math.prod(g.p for g in group)
                pc = block_all_hit([g.p for g in group], [g.direction for g in group], rho)
                p_cop *= pc / pi
        res.p_indep, res.p_copula = p_indep, p_cop
    return res


# ---------------------------------------------------------------- P1: overdispersion monitor
def pair_sum(residuals: Iterable[float]) -> float:
    r = list(residuals)
    s = sum(r)
    return (s * s - sum(x * x for x in r)) / 2.0


def overdispersion(tickets: list[list[Leg]]) -> dict:
    """Variance ratio of per-ticket miss counts and its split by relation (jq P1, raw)."""
    V = Q = tot = su = sg = sug = 0.0
    for legs in tickets:
        if any(leg.p is None or leg.y is None for leg in legs):
            continue
        r = {leg.leg_id: leg.y - leg.p for leg in legs}
        V += sum(leg.p * (1 - leg.p) for leg in legs)
        Q += sum(x * x for x in r.values())
        tot += pair_sum(r.values())
        games: dict[str, list[float]] = defaultdict(list)
        units: dict[str, tuple[bool, list[float]]] = {}
        for leg in legs:
            games[leg.game].append(r[leg.leg_id])
            units.setdefault(leg.unit, (leg.is_player, []))[1].append(r[leg.leg_id])
        sg += sum(pair_sum(v) for v in games.values())
        su += sum(pair_sum(v) for isp, v in units.values() if isp)
        sug += sum(pair_sum(v) for isp, v in units.values() if not isp)
    if V == 0:
        return {"VR": None}
    return {
        "VR": 1 + (2 * tot + Q - V) / V,
        "c_unit": 2 * su / V,
        "c_same_game_other": 2 * (sg - su - sug) / V,
        "c_cross_game": 2 * (tot - sg) / V,
    }


# ---------------------------------------------------------------- shadow row
def shadow_row(ticket_id: str, slate: str, legs: list[Leg]) -> dict:
    lint = ticket_dependence_lint(legs)
    return {
        "schema": "cla471_dependence_shadow_v1",
        "ticket_id": ticket_id,
        "slate_date": slate,
        "n_legs": lint.n_legs,
        "n_units_stacked": lint.n_units_stacked,
        "p_clean_indep": lint.p_indep,
        "p_clean_copula": lint.p_copula,
        "copula_lift": (lint.p_copula / lint.p_indep) if lint.p_indep else None,
        "flags": lint.flags,
        "n_flag_D1": len(lint.flags.get("D1_PLAYER_DUP", [])),
        "action": "SHADOW_ONLY",
    }


def _load_legs(path: str) -> tuple[str, str, list[Leg]]:
    with open(path) as fh:
        obj = json.load(fh)
    legs = []
    for raw in obj.get("legs", []):
        p, _ = leg_probability(raw.get("ask"), raw.get("bid"), raw.get("cal_p"), raw.get("p_engine"))
        legs.append(Leg(ticker=raw["ticker"], side=raw.get("side", "yes"), cls=raw["cls"],
                        game=raw["game"], unit=raw["unit"], p=p, prot=raw["ticker"].split("-")[0].endswith("PROT"),
                        ask=raw.get("ask"), y=raw.get("y")))
    return obj.get("ticket_id", "unknown"), obj.get("slate_date", ""), legs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    tid, slate, legs = _load_legs(a.ticket)
    with open(a.out, "a") as fh:
        fh.write(json.dumps(shadow_row(tid, slate, legs)) + "\n")


if __name__ == "__main__":
    main()
