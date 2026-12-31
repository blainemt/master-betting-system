"""CLA-918 shadow tagger and walk-forward helper for PP1 time-on-ice share (NHL-04).

LOG ONLY. Nothing here changes a leg probability, a ticket or a slip.
NOT EXECUTED in the CLA-918 session (python3 is refused in that runner). The executed
reference is the jq in README.md; check this port against its golden values before use.

Pure standard library. No database, no network, no production imports.
"""
from __future__ import annotations

import math
from typing import Iterable, Optional

SCHEMA = "cla918.nhl04.wf.v1"
PP1_SHARE = 0.45          # CLA-152 cut, not retuned
PP2_SHARE = 0.15
MIN_GAMES = 5
WINDOW = 10
HVPP_MIN = 2.9124673      # expected PP minutes, upper panel tercile
HVPP_MID = 0.90
HVPP_SHIFT = -0.45        # last-fold flag coefficient; intercept left at 0 on purpose
SEAL = "2026-12-27"       # no outcome on or after this date may be read for research


def sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def logit(p: float) -> float:
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1.0 - p))


def asof_share(player_games: list[dict], slate_date: str) -> Optional[float]:
    """player_games: dicts with d (YYYY-MM-DD), pp (player PP s), tpp (team PP s = skater sum / 5)."""
    prior = sorted((g for g in player_games if g["d"] < slate_date), key=lambda g: g["d"])[-WINDOW:]
    if len(prior) < MIN_GAMES:
        return None
    den = sum(g["tpp"] for g in prior)
    if den <= 0:
        return None
    return min(sum(g["pp"] for g in prior) / den, 1.0)


def asof_mean(team_games: list[dict], slate_date: str, field: str) -> Optional[float]:
    """team_games: dicts with d, tpp (PP s drawn), con (PP s conceded)."""
    prior = sorted((g for g in team_games if g["d"] < slate_date), key=lambda g: g["d"])[-WINDOW:]
    if not prior:
        return None
    return sum(g[field] for g in prior) / len(prior)


def pp_class(share: Optional[float], team_rank: Optional[int] = None) -> str:
    if share is None:
        return "unknown"
    if share >= PP1_SHARE and (team_rank is None or team_rank <= 5):
        return "PP1"
    if share >= PP2_SHARE:
        return "PP2"
    return "noPP"


def shadow_row(leg: dict, player_games: list[dict], team_games: list[dict], opp_games: list[dict]) -> dict:
    """leg: slate_date, leg, team, opp, player, stat, rung, side, mid, ask, width, quote_age_min."""
    if leg["slate_date"] >= SEAL and leg.get("result") is not None:
        raise ValueError("sealed outcome passed to a research function")
    share = asof_share(player_games, leg["slate_date"])
    tpp10 = asof_mean(team_games, leg["slate_date"], "tpp")
    con10 = asof_mean(opp_games, leg["slate_date"], "con")
    exp_team = None if tpp10 is None or con10 is None else (tpp10 + con10) / 2.0
    exp_min = None if share is None or exp_team is None else share * exp_team / 60.0
    cls = pp_class(share, leg.get("team_rank"))
    tags = []
    if cls == "PP1":
        tags.append("PP1")
    if share is None:
        tags.append("ROLE_UNKNOWN")
    mid = leg.get("mid")
    hv = (leg.get("side") == "no" and mid is not None and mid >= HVPP_MID
          and exp_min is not None and exp_min >= HVPP_MIN)
    if hv:
        tags.append("HVPP_NO90")
    p_shadow = sigmoid(logit(mid) + HVPP_SHIFT) if hv else mid
    return {
        "schema": SCHEMA, "slate_date": leg["slate_date"], "leg": leg["leg"],
        "team": leg.get("team"), "opp": leg.get("opp"), "player": leg.get("player"),
        "stat": leg.get("stat"), "rung": leg.get("rung"), "side": leg.get("side"),
        "mid": mid, "ask": leg.get("ask"), "width": leg.get("width"),
        "quote_age_min": leg.get("quote_age_min"),
        "pp_share_l10": share, "pp_class": cls,
        "exp_team_pp_sec": exp_team, "exp_pp_min": exp_min, "tags": tags,
        "p_leg": mid, "p_shadow": p_shadow, "verdict": "LOG_ONLY",
        "result": None, "realised_pp_share": None, "realised_pp_min": None, "deploy_delta": None,
    }


def fit_offset(rows: Iterable[dict], steps: int = 20) -> tuple[float, float]:
    """rows: dicts with o (offset), x, y. Returns (a, c) of p = sigmoid(o + a + c x)."""
    rows = list(rows)
    a = c = 0.0
    for _ in range(steps):
        s0 = s1 = h00 = h01 = h11 = 0.0
        for r in rows:
            p = sigmoid(r["o"] + a + c * r["x"])
            w = p * (1.0 - p)
            s0 += r["y"] - p
            s1 += (r["y"] - p) * r["x"]
            h00 += w
            h01 += w * r["x"]
            h11 += w * r["x"] * r["x"]
        A, C = h00 + 1e-4, h11 + 1e-4
        det = A * C - h01 * h01
        a += (C * s0 - h01 * s1) / det
        c += (A * s1 - h01 * s0) / det
    return a, c


def walk_forward(rows: list[dict], min_train_dates: int = 5) -> list[dict]:
    """rows: dicts with d, y, mid, x. Expanding per-date folds; returns out-of-fold rows with p."""
    dates = sorted({r["d"] for r in rows})
    out = []
    for i in range(min_train_dates, len(dates)):
        train = [{"o": logit(r["mid"]), "x": r["x"], "y": r["y"]} for r in rows if r["d"] < dates[i]]
        a, c = fit_offset(train)
        for r in rows:
            if r["d"] == dates[i]:
                out.append({**r, "p": sigmoid(logit(r["mid"]) + a + c * r["x"]), "b0": a, "b1": c})
    return out


def paired_brier(oof: list[dict]) -> dict:
    """Arm minus mid, with a date-clustered standard error on the paired difference."""
    n = len(oof)
    diff = [(r["p"] - r["y"]) ** 2 - (r["mid"] - r["y"]) ** 2 for r in oof]
    m = sum(diff) / n
    by_date: dict[str, list[float]] = {}
    for r, d in zip(oof, diff):
        by_date.setdefault(r["d"], []).append(d)
    g = len(by_date)
    ss = sum((sum(v) - len(v) * m) ** 2 for v in by_date.values())
    se = math.sqrt(ss * g / (g - 1)) / n if g > 1 else float("nan")
    return {"n": n, "dates": g, "dB": m, "se": se, "t": m / se if se else float("nan")}
