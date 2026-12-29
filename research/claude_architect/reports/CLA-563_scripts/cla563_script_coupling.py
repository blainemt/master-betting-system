"""CLA-563 prototype: cross-sport game-script coupling linter (shadow only).

RESEARCH ONLY. NEVER EXECUTED in the Claude Architect runner (python3 is refused there).
Reads nothing but the arguments it is given; opens no database; places no order; sends no RFQ.

Purpose
-------
Score the joint-miss geometry of same-game legs on a candidate ticket or Dabble slip using the
measured cross-sport coupling table from CLA-563 (section 4 of the report). It does NOT change any
leg probability. Leg probability stays the Kalshi mid (CLA-274/CLA-552 rule). It only emits shadow
rows (schema cla563.script_coupling.v1) for pre-bet audit and post-mortem tagging.

Inputs
------
legs: list of dicts with keys
    ticker, side ("yes"/"no"), sport (nba|nfl|nhl|ncaab|ncaaf|mlb), game_key, player (or None),
    cls in {"TOTAL_OVER_TAIL_NO", "TOTAL_UNDER_TAIL_NO", "MARGIN_TAIL_NO", "PLAYER", "OTHER"},
    p_mid (float, leg probability = mid), k_sigma (float, rung distance in sport sigma; None if n/a)
venue: "kalshi" or "dabble"
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, asdict

SCHEMA = "cla563.script_coupling.v1"

# Measured joint-miss multipliers M = P(both tails) / (P(a) P(b)), all games before 2026-12-27.
# Keys: (sport, pair_class). Values: (multiplier, z, n_games, status).
# TN = total over-tail (miss of a tail-total NO Over leg); TU = total under-tail; MG = margin tail.
COUPLING = {
    ("mlb", "TN+MG"): (2.33, 9.80, 6352, "WARN"),     # am>=6 & r>2 sigma; 1.80 (z 9.9) at am>=5 & 1.5 sigma
    ("nhl", "TN+MG"): (1.31, 5.54, 4535, "WARN"),     # |M|>=3 & T>=9; 1.25 (z 5.4) at T>=8
    ("nfl", "TN+MG"): (1.14, 1.01, 4403, "NONE"),
    ("ncaaf", "TN+MG"): (0.59, -0.75, 311, "NONE"),
    ("ncaab", "TN+MG"): (1.12, 0.53, 2233, "NONE"),
    ("nba", "TN+MG"): (0.34, -1.12, 344, "NONE"),
    ("mlb", "TU+MG"): (0.00, -6.08, 6352, "BRACKET"),
    ("nhl", "TU+MG"): (0.53, -7.32, 4535, "BRACKET"),
    ("nfl", "TU+MG"): (0.44, -3.15, 4403, "BRACKET"),
    ("ncaaf", "TU+MG"): (0.00, -1.42, 311, "NONE"),
    ("ncaab", "TU+MG"): (1.12, 0.52, 2233, "NONE"),
    ("nba", "TU+MG"): (0.66, -0.60, 344, "NONE"),
}

# Player-level same-game residual correlations carried from CLA-104/282/548/549 (centered, 85c+).
PLAYER_RHO = {
    "same_player": {"nba": 0.115, "nfl": 0.129},
    "diff_player_same_game": {"nba": 0.000, "nfl": 0.009, "nhl": 0.029},
    "game_line_cluster": {"nba": 0.156, "nhl": 0.112, "ncaab": 0.208},
}

# Dabble slip factor (CLA-563 section 5): cross-game, same-side residual rho.
DABBLE_SIDE_RHO = {"same_side": 0.06, "opposite_side": -0.06}


@dataclass
class ShadowRow:
    schema: str
    ticket_id: str
    venue: str
    sport: str
    game_key: str
    leg_a: str
    leg_b: str
    pair_class: str
    p_miss_a: float
    p_miss_b: float
    p_double_indep: float
    multiplier: float
    p_double_adj: float
    status: str  # WARN | BRACKET | SAME_PLAYER | NONE
    source: str


def _pair_class(a: dict, b: dict) -> str | None:
    s = {a["cls"], b["cls"]}
    if s == {"TOTAL_OVER_TAIL_NO", "MARGIN_TAIL_NO"}:
        return "TN+MG"
    if s == {"TOTAL_UNDER_TAIL_NO", "MARGIN_TAIL_NO"}:
        return "TU+MG"
    if a.get("player") and a.get("player") == b.get("player"):
        return "SAME_PLAYER"
    return None


def lint_ticket(ticket_id: str, legs: list[dict], venue: str = "kalshi") -> list[dict]:
    rows: list[dict] = []
    for a, b in itertools.combinations(legs, 2):
        if a["game_key"] != b["game_key"]:
            continue  # cross-game rho ~ 0 at the mid in all 6 sports (CLA-087/548)
        pc = _pair_class(a, b)
        if pc is None:
            continue
        qa, qb = 1.0 - a["p_mid"], 1.0 - b["p_mid"]
        indep = qa * qb
        if pc == "SAME_PLAYER":
            rho = PLAYER_RHO["same_player"].get(a["sport"], 0.12)
            adj = indep + rho * math.sqrt(qa * (1 - qa) * qb * (1 - qb))
            mult, status, src = (adj / indep if indep > 0 else 1.0), "SAME_PLAYER", "CLA-549"
        else:
            mult, _z, _n, status = COUPLING.get((a["sport"], pc), (1.0, 0.0, 0, "NONE"))
            adj, src = indep * mult, "CLA-563"
        rows.append(asdict(ShadowRow(SCHEMA, ticket_id, venue, a["sport"], a["game_key"],
                                     a["ticker"], b["ticker"], pc, round(qa, 4), round(qb, 4),
                                     round(indep, 6), round(mult, 3), round(adj, 6), status, src)))
    return rows


def dabble_miss_pmf(p: list[float], sides: list[str], tau_side: float = 0.06, grid: int = 41):
    """Miss-count pmf for a 16-leg Dabble slip under a one-factor side-loaded Gaussian copula.

    Legs on the majority side load +sqrt(tau); minority side loads -sqrt(tau). Mixture over the
    factor by simple Gauss-Hermite-like grid. Returns list of P(misses = m), m = 0..16.
    """
    assert len(p) == 16, "Dabble slips are always exactly 16 legs"
    from statistics import NormalDist
    nd = NormalDist()
    maj = max(set(sides), key=sides.count)
    lam = [math.sqrt(tau_side) if s == maj else -math.sqrt(tau_side) for s in sides]
    thr = [nd.inv_cdf(min(max(pi, 1e-6), 1 - 1e-6)) for pi in p]
    zs = [-4 + 8 * i / (grid - 1) for i in range(grid)]
    w = [math.exp(-z * z / 2) for z in zs]
    sw = sum(w)
    pmf = [0.0] * 17
    for z, wz in zip(zs, w):
        dist = [1.0] + [0.0] * 16
        for t, l in zip(thr, lam):
            ph = nd.cdf((t - l * z) / math.sqrt(1 - l * l))  # hit prob given factor
            new = [0.0] * 17
            for m, pm in enumerate(dist):
                if pm == 0.0:
                    continue
                new[m] += pm * ph
                if m + 1 <= 16:
                    new[m + 1] += pm * (1 - ph)
            dist = new
        for m in range(17):
            pmf[m] += wz / sw * dist[m]
    return pmf


if __name__ == "__main__":
    demo = [
        {"ticker": "DEMO-TOT-NO", "side": "no", "sport": "mlb", "game_key": "G1", "player": None,
         "cls": "TOTAL_OVER_TAIL_NO", "p_mid": 0.95, "k_sigma": 2.0},
        {"ticker": "DEMO-SPR-NO", "side": "no", "sport": "mlb", "game_key": "G1", "player": None,
         "cls": "MARGIN_TAIL_NO", "p_mid": 0.95, "k_sigma": None},
    ]
    print(json.dumps(lint_ticket("demo", demo), indent=1))
