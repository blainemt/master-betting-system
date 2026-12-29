"""CLA-561 shadow feature writer (cla561.feat.v1) -- UNEXECUTED PORT.

Research only. Python was refused in the Claude Architect parallel runner on 2026-12-28.
The jq programs in README.md are the reference implementation; this file mirrors them and
has not been run. It never places orders, never sends RFQs, never opens SQLite, and never
modifies a pool: it only emits shadow rows for later scoring against the Kalshi mid.

Features (report section 7.1):
  vol_short / vol_long / vol_shock, rate_long, proj_ds    -- per-stat half-lives (A1)
  anchor_r2, proj_anchor                                  -- team-total anchor (A4), NCAAB
  start_share, role_band                                  -- starter prior analog (A2)
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, asdict
from typing import Iterable, Optional, Sequence

SCHEMA = "cla561.feat.v1"
CORE_SPORTS = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"}

# Walk-forward half-life picks from CLA-189 (NBA) and CLA-561 (others).
# (volume half-life, rate half-life) in games/weeks/starts. None = flat (season-to-date).
HALF_LIVES = {
    ("NBA", "points"): (3, 40),
    ("NBA", "rebounds"): (3, 40),
    ("NBA", "assists"): (2, 40),
    ("NCAAB", "points"): (3, 20),
    ("NCAAB", "rebounds"): (3, 20),
    ("NFL", "receiving_yards"): (5, 10),
    ("NFL", "rushing_yards"): (3, 5),
    ("MLB", "strikeouts"): (5, 20),
    ("NHL", "shots"): (None, None),
    ("NHL", "points"): (None, None),
}
LONG_VOLUME_HL = 20
ANCHOR_BETA = 0.75          # NCAAB walk-forward pick (20 of 22 folds)
ANCHOR_LOW = 0.90           # S561-2 threshold
ANCHOR_STAR_PROJ = 12.0
VSHOCK_DOWN = 0.80
VSHOCK_UP = 1.25
MIN_PRIOR = 5


def ew_weights(n: int, half_life: Optional[float]) -> list[float]:
    """Weight 0.5 ** (g / h) for g = 0 (most recent) .. n-1; flat if half_life is None."""
    if half_life is None:
        return [1.0] * n
    return [0.5 ** (g / half_life) for g in range(n)]


def ew_mean(values: Sequence[float], half_life: Optional[float]) -> Optional[float]:
    """values ordered most recent first."""
    if not values:
        return None
    w = ew_weights(len(values), half_life)
    sw = sum(w)
    return sum(wi * v for wi, v in zip(w, values)) / sw if sw > 0 else None


def ew_rate(stats: Sequence[float], volumes: Sequence[float], half_life: Optional[float]) -> Optional[float]:
    """Sum(w * stat) / Sum(w * volume); both ordered most recent first."""
    if not stats or len(stats) != len(volumes):
        return None
    w = ew_weights(len(stats), half_life)
    den = sum(wi * v for wi, v in zip(w, volumes))
    if den <= 0:
        return None
    return sum(wi * s for wi, s in zip(w, stats)) / den


def poisson_ge(k: int, lam: float) -> float:
    """P(X >= k) for X ~ Poisson(lam); mirrors jq pge."""
    lam = max(lam, 0.01)
    cdf = sum(math.exp(x * math.log(lam) - lam - math.lgamma(x + 1)) for x in range(k))
    return 1.0 - cdf


def role_band(start_share: Optional[float]) -> Optional[str]:
    if start_share is None:
        return None
    if start_share < 0.2:
        return "bench"
    if start_share < 0.8:
        return "swing"
    return "starter"


@dataclass
class PriorGame:
    end_utc: str            # ISO timestamp of game end; must be < snapshot
    stat: float
    volume: float           # minutes / targets / carries / batters faced; 1.0 for NHL per-game
    started: Optional[bool] = None


@dataclass
class LegInput:
    snapshot_utc: str
    event_start_utc: str
    sport: str
    stat: str
    ticker: str
    side: str               # "yes" or "no"
    is_prot: bool
    mid: Optional[float]
    ask: Optional[float]
    width: Optional[float]
    rung: Optional[int] = None              # count rung for Poisson side probability (NHL)
    team_total: Optional[float] = None      # market implied team points (NCAAB anchor)
    team_prior_points: Sequence[float] = field(default_factory=list)


@dataclass
class ShadowRow:
    schema: str
    snapshot_utc: str
    sport: str
    ticker: str
    side: str
    is_prot: bool
    mid: Optional[float]
    ask: Optional[float]
    width: Optional[float]
    n_prior: int
    vol_short: Optional[float] = None
    vol_long: Optional[float] = None
    vol_shock: Optional[float] = None
    rate_long: Optional[float] = None
    proj_ds: Optional[float] = None
    anchor_r2: Optional[float] = None
    proj_anchor: Optional[float] = None
    start_share: Optional[float] = None
    role_band: Optional[str] = None
    p_ds_side: Optional[float] = None
    tags: list = field(default_factory=list)
    status: str = "OK"
    outcome: Optional[int] = None


def build_row(leg: LegInput, history: Iterable[PriorGame]) -> ShadowRow:
    if leg.sport not in CORE_SPORTS:
        raise ValueError("sport outside the core 6")
    if leg.snapshot_utc >= leg.event_start_utc:
        raise ValueError("snapshot must precede event start (no in-game rows)")
    prior = sorted((g for g in history if g.end_utc < leg.snapshot_utc),
                   key=lambda g: g.end_utc, reverse=True)
    row = ShadowRow(SCHEMA, leg.snapshot_utc, leg.sport, leg.ticker, leg.side, leg.is_prot,
                    leg.mid, leg.ask, leg.width, n_prior=len(prior))
    if len(prior) < MIN_PRIOR:
        row.status = "THIN"
        row.tags.append("THIN")
        return row
    hl = HALF_LIVES.get((leg.sport, leg.stat))
    if hl is None:
        row.status = "NO_MATCH"
        return row
    h_vol, h_rate = hl
    vols = [g.volume for g in prior]
    stats = [g.stat for g in prior]
    row.vol_short = ew_mean(vols, h_vol)
    row.vol_long = ew_mean(vols, LONG_VOLUME_HL if h_vol is not None else None)
    if row.vol_short is not None and row.vol_long:
        row.vol_shock = row.vol_short / row.vol_long
    row.rate_long = ew_rate(stats, vols, h_rate)
    if row.rate_long is not None and row.vol_short is not None:
        row.proj_ds = row.rate_long * row.vol_short
    starts = [g.started for g in prior if g.started is not None]
    if starts:
        row.start_share = sum(1 for s in starts if s) / len(starts)
        row.role_band = role_band(row.start_share)
    if leg.team_total is not None and len(leg.team_prior_points) >= 3:
        pm = sum(leg.team_prior_points) / len(leg.team_prior_points)
        if pm > 0:
            row.anchor_r2 = leg.team_total / pm
            if leg.sport == "NCAAB" and row.proj_ds is not None:
                row.proj_anchor = row.proj_ds * row.anchor_r2 ** ANCHOR_BETA
    if leg.rung is not None and row.proj_ds is not None:
        p_yes = poisson_ge(leg.rung, row.proj_ds)
        row.p_ds_side = p_yes if leg.side == "yes" else 1.0 - p_yes
    if row.vol_shock is not None:
        if row.vol_shock < VSHOCK_DOWN:
            row.tags.append("VSHOCK_DOWN")
        elif row.vol_shock > VSHOCK_UP:
            row.tags.append("VSHOCK_UP")
    if (row.anchor_r2 is not None and row.anchor_r2 < ANCHOR_LOW
            and row.proj_ds is not None and row.proj_ds >= ANCHOR_STAR_PROJ):
        row.tags.append("ANCHOR_LOW")
    if row.role_band == "swing":
        row.tags.append("ROLE_SWING")
    return row


def brier_delta_vs_mid(rows: Sequence[dict], prob_field: str) -> dict:
    """Paired Brier(prob) - Brier(mid), clustered by snapshot date. Negative = feature helps."""
    by_date: dict[str, list[float]] = {}
    for r in rows:
        if r.get("outcome") is None or r.get(prob_field) is None or r.get("mid") is None:
            continue
        d = (r[prob_field] - r["outcome"]) ** 2 - (r["mid"] - r["outcome"]) ** 2
        by_date.setdefault(r["snapshot_utc"][:10], []).append(d)
    n = sum(len(v) for v in by_date.values())
    if n == 0:
        return {"n": 0}
    m = sum(sum(v) for v in by_date.values()) / n
    D = len(by_date)
    q = sum((sum(v) - len(v) * m) ** 2 for v in by_date.values())
    se = math.sqrt(q * D / (D - 1)) / n if D > 1 else float("nan")
    return {"n": n, "dates": D, "diff": m, "se": se, "t": (m / se) if se and se == se else None}


def _self_test() -> None:
    hist = [PriorGame(f"2026-12-{d:02d}T03:00:00Z", stat=s, volume=v, started=st)
            for d, s, v, st in [(1, 14, 30, True), (3, 9, 22, False), (5, 18, 33, True),
                                (7, 11, 25, True), (9, 16, 31, True), (11, 12, 28, False)]]
    leg = LegInput("2026-12-13T20:00:00Z", "2026-12-14T00:00:00Z", "NCAAB", "points",
                   "TEST-TICKER", "yes", False, 0.9, 0.91, 0.02, rung=None,
                   team_total=68.0, team_prior_points=[72, 75, 70, 77])
    row = build_row(leg, hist)
    assert row.status == "OK" and row.n_prior == 6
    assert row.anchor_r2 is not None and row.anchor_r2 < 1.0
    assert row.proj_anchor is not None and row.proj_anchor < row.proj_ds
    assert row.role_band == "swing" and "ROLE_SWING" in row.tags
    assert abs(poisson_ge(1, 1.0) - (1 - math.exp(-1))) < 1e-12
    print(json.dumps(asdict(row), indent=1))


if __name__ == "__main__":
    _self_test()
