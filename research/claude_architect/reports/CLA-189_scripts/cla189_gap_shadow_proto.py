#!/usr/bin/env python3
"""CLA-189 shadow prototype: external-model gap features for Kalshi and Dabble legs.

NEVER EXECUTED. Python is refused in the Claude Architect parallel runner, so this
file was written by hand from the jq programs in README.md and has not been run,
imported or compiled. Treat it as a specification with code-shaped detail.

Research only. It reads JSONL extracts and writes one JSONL shadow file. It does
not open any SQLite database, place bets, create or accept RFQs, or touch
production modules. Shadow stake is $0 on every row.

Inputs (all strictly pre-game for the leg being scored):
  box rows      : one row per player-game {g, dte, k, min, pts, reb, ast, tpm}
  leg rows      : one row per candidate leg {gid, player, market, thr, side,
                  ask, bid, mean, sd, dt}
  ladder rows   : optional, YES-probability mids per rung for the same player-stat
Output schema  : see SHADOW_FIELDS below (report section 8.3).
"""
from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from typing import Dict, Iterable, List, Optional

HALF_LIVES = [1, 2, 3, 5, 10, 20, 40, 100000]  # games; 100000 = flat season mean

# Frozen from the last walk-forward fold (training data through 2026-12-21).
# rate half-life, minutes half-life, in games.
PER_STAT_HL = {
    "pts": (40, 3),
    "reb": (100000, 3),
    "ast": (100000, 2),
    "tpm": (40, 3),
}
GLOBAL_HL = 10
MINUTES_ONLY_HL = 2

# NB2 dispersion: production forecast value times the walk-forward multiplier.
NB_ALPHA_PROD = {"pts": 0.24, "reb": 0.14, "ast": 0.104, "tpm": 0.144}
NB_ALPHA_MULT = 0.5  # in-sample best; walk-forward picked 0.25 on most early folds

SHADOW_FIELDS = [
    "slate_date", "asof_utc", "venue", "ticker_or_leg_id", "sport", "player",
    "stat", "rung", "side", "prot", "ask", "bid", "mid", "width",
    "n_prior_games", "proj_per_stat", "proj_global", "proj_flat",
    "min_short", "min_flat", "l5", "l10", "l20", "light",
    "p_inv_median", "p_inv_mean", "inv_main_rung", "inv_main_q",
    "flag_red_light", "flag_wide", "action", "shadow_stake_usd",
    "result", "graded_utc",
]


def ew_projection(prior: List[dict], stat: str, hl_rate: float, hl_min: float) -> Optional[float]:
    """Per-minute rate (minutes-weighted, half-life hl_rate) times minutes (half-life hl_min).

    `prior` is the player's earlier games, most recent first, minutes > 0 only.
    Age 0 = most recent game. Returns None with fewer than 3 prior games.
    """
    if len(prior) < 3:
        return None
    num = den = 0.0
    for age, g in enumerate(prior):
        w = 0.5 ** (age / hl_rate)
        num += w * g[stat]
        den += w * g["min"]
    if den <= 0:
        return None
    rate = num / den
    mnum = mden = 0.0
    for age, g in enumerate(prior):
        w = 0.5 ** (age / hl_min)
        mnum += w * g["min"]
        mden += w
    return rate * (mnum / mden)


def light(prior: List[dict], stat_cols: List[str], thr: float, side: str, venue: str):
    """Last-5/10/20 leg hit frequency at the posted rung and a three-colour band.

    Kalshi rungs are 'k or more' (YES wins on value >= thr). Dabble lines are
    half-points (More wins on value > line).
    """
    def won(g: dict) -> int:
        v = sum(g[c] for c in stat_cols)
        if venue == "kalshi":
            return int(v >= thr) if side == "yes" else int(v < thr)
        return int(v > thr) if side == "more" else int(v < thr)

    hv = [won(g) for g in prior]  # most recent first
    out = {}
    for n in (5, 10, 20):
        out[f"l{n}"] = (sum(hv[:n]) / n) if len(hv) >= n else None
    l10 = out["l10"]
    if l10 is None:
        band = None
    elif venue == "kalshi":  # legs priced 90c or more
        band = "green" if l10 >= 0.999 else ("yellow" if l10 >= 0.9 else "red")
    else:  # Dabble legs priced near 55-65%
        band = "green" if l10 >= 0.8 else ("yellow" if l10 >= 0.5 else "red")
    out["light"] = band
    return out


def nb_sf(k: int, mu: float, alpha: float) -> float:
    """P(X >= k) for NB2 with mean mu and variance mu + alpha * mu^2."""
    r = 1.0 / alpha
    cdf = 0.0
    for x in range(0, k):
        cdf += math.exp(
            math.lgamma(x + r) - math.lgamma(r) - math.lgamma(x + 1)
            + r * math.log(r / (r + mu)) + x * math.log(mu / (r + mu))
        )
    return 1.0 - cdf


def invert_median(k0: int, q0: float, alpha: float) -> float:
    """Mean such that P(X >= k0) = q0: the 'main line is a quantile' reading."""
    lo, hi = 0.05, 90.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if nb_sf(k0, mid, alpha) < q0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def invert_mean(k0: int, q0: float, alpha: float) -> float:
    """Mean = line + sd * z(q0): the 'main line is the mean' reading."""
    line = k0 - 0.5
    sd = math.sqrt(line + alpha * line * line)
    lo, hi = -6.0, 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if 0.5 * (1 + math.erf(mid / math.sqrt(2))) < q0:
            lo = mid
        else:
            hi = mid
    return max(0.05, line + sd * (lo + hi) / 2)


def starter_cell(b2b_second: bool, n1_played_prev: bool, n1_share: float) -> str:
    """Cell key for the NHL 'No.1 goalie starts' prior (report section 6.4)."""
    share = "lo" if n1_share < 0.55 else ("md" if n1_share < 0.7 else "hi")
    return ("B" if b2b_second else "S") + ("P" if n1_played_prev else "N") + share


def starter_prob(cell_counts: Dict[str, List[int]], base: float, cell: str) -> float:
    """Shrunk cell rate with 5 pseudo-games at the running base rate."""
    k, n = cell_counts.get(cell, [0, 0])
    return (k + 5 * base) / (n + 5)


def shadow_row(leg: dict, prior: List[dict], venue: str = "kalshi") -> dict:
    stat_map = {"player_points": ["pts"], "player_rebounds": ["reb"],
                "player_assists": ["ast"], "player_threes": ["tpm"],
                "player_points_rebounds_assists": ["pts", "reb", "ast"]}
    cols = stat_map[leg["market"]]
    mid = (leg["ask"] + leg["bid"]) / 2
    width = leg["ask"] - leg["bid"]
    proj_ps = proj_gl = proj_fl = 0.0
    ok = True
    for c in cols:
        a = ew_projection(prior, c, *PER_STAT_HL[c])
        b = ew_projection(prior, c, GLOBAL_HL, GLOBAL_HL)
        f = ew_projection(prior, c, 100000, 100000)
        if a is None or b is None or f is None:
            ok = False
            break
        proj_ps, proj_gl, proj_fl = proj_ps + a, proj_gl + b, proj_fl + f
    lt = light(prior, cols, leg["thr"], leg["side"], venue)
    red = lt["light"] == "red"
    wide = width >= 0.08
    return {
        "slate_date": leg["dt"], "venue": venue, "ticker_or_leg_id": leg.get("ticker"),
        "sport": "nba", "player": leg["player"], "stat": leg["market"],
        "rung": leg["thr"], "side": leg["side"],
        "prot": "PROT" in (leg.get("ticker") or ""),
        "ask": leg["ask"], "bid": leg["bid"], "mid": mid, "width": width,
        "n_prior_games": len(prior),
        "proj_per_stat": proj_ps if ok else None,
        "proj_global": proj_gl if ok else None,
        "proj_flat": proj_fl if ok else None,
        "l5": lt["l5"], "l10": lt["l10"], "l20": lt["l20"], "light": lt["light"],
        "flag_red_light": red, "flag_wide": wide,
        # Shadow only: the flag is logged, the leg is never blocked.
        "action": "log_only", "shadow_stake_usd": 0.0,
        "result": None, "graded_utc": None,
    }


def main(argv: List[str]) -> int:
    if len(argv) != 4:
        print("usage: cla189_gap_shadow_proto.py <box_rows.jsonl> <legs.jsonl> <out.jsonl>")
        return 2
    hist: Dict[str, List[dict]] = defaultdict(list)
    with open(argv[1]) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("min", 0) > 0:
                key = "".join(ch for ch in r["k"].lower() if ch.isalpha())
                hist[key].append(r)
    for key in hist:
        hist[key].sort(key=lambda g: g["dte"], reverse=True)
    with open(argv[2]) as fh, open(argv[3], "w") as out:
        for line in fh:
            leg = json.loads(line)
            key = "".join(ch for ch in leg["player"].lower() if ch.isalpha())
            tip = leg["tip"]
            # Strictly earlier games only. Compare in UTC in a real build.
            prior = [g for g in hist.get(key, []) if g["dte"] < tip]
            out.write(json.dumps(shadow_row(leg, prior)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
