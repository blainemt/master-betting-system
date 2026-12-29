"""CLA-607 prototype: drive/paint x live, sharp-market and injury-news gate (shadow only).

Research prototype. NOT EXECUTED in the worker session (python3 refused there).
Never places orders, never sends RFQs, never touches SQLite. Pure functions over
dicts; callers supply quotes (Kalshi GET), Odds API featured-line snapshots,
injury status rows and as-of drive features (CLA-233 stage B).

Spec: report sections 5 and 6. Leg probability is ALWAYS the current Kalshi mid;
drive/paint context and the halftime model are logged only (promoted=False).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Optional

SCHEMA = "cla607.nba06_live.v1"

# Thresholds (pre-registered; do not tune on forward data)
QUOTE_MAX_AGE_MIN = 120.0
NEWS_SETTLE_MIN = 20.0
NEWS_MIN_PRIOR10 = 20.0
DK_TOTAL_DRIFT = 2.0
DK_SPREAD_DRIFT = 1.5
KAL_MOVE = 0.02
ODDS_MAX_AGE_MIN_LATE = 15.0  # inside T-90 min
VAC_DRV4 = 4.0
OPP_BIG8 = 8.0
DRIVE36_CUTS = (2.1368, 3.4643)

# Halftime model coefficients fitted on Dec 3-14 2026 (report 4.2)
HT = {
    "points": {"phi": 2.9, "m1": (0.071, 0.126), "m2": (0.061, 0.110, 0.204)},
    "assists": {"phi": 1.22, "m1": (-0.027, 0.0736), "m2": (-0.038, 0.0818, 0.116)},
}


@dataclass
class StatusChange:
    player_id: str
    rel: str  # "teammate" | "opponent"
    status_from: str
    status_to: str
    stamp_ts: float  # unix seconds
    prior10_min: float
    asof_drives_pg: float = 0.0
    asof_reb_pg: float = 0.0


@dataclass
class LegInput:
    ticker: str
    side: str  # "yes" | "no"
    market: str  # "points" | "assists" | "threes"
    k: float
    player_id: str
    team: str
    opp: str
    tip_ts: float
    quote_ts: float
    bid: float
    ask: float
    mid_t6h: Optional[float] = None
    drive36: Optional[float] = None
    features_stale: bool = False
    statuses: list = field(default_factory=list)  # list[StatusChange], current statuses + changes
    dk_total_at_quote: Optional[float] = None
    dk_total_now: Optional[float] = None
    dk_spread_at_quote: Optional[float] = None  # player team spread
    dk_spread_now: Optional[float] = None
    odds_last_update_ts: Optional[float] = None


def _mid(bid: float, ask: float) -> float:
    return (bid + ask) / 2.0


def drive_tercile(d36: Optional[float]) -> Optional[str]:
    if d36 is None:
        return None
    if d36 < DRIVE36_CUTS[0]:
        return "lo"
    if d36 < DRIVE36_CUTS[1]:
        return "mid"
    return "hi"


def _is_out(s: str) -> bool:
    return (s or "").lower().startswith("out")


def context_flags(leg: LegInput) -> dict:
    """Shadow drive/paint context; action is always NONE."""
    outs = [s for s in leg.statuses if _is_out(s.status_to) and s.prior10_min >= NEWS_MIN_PRIOR10]
    vac = sum(s.asof_drives_pg for s in outs if s.rel == "teammate" and s.player_id != leg.player_id)
    oreb = sum(s.asof_reb_pg for s in outs if s.rel == "opponent")
    flags = []
    if vac >= VAC_DRV4:
        flags.append("VAC_DRV4")
    if oreb >= OPP_BIG8:
        flags.append("OPP_BIG8")
    return {"vac_drv": round(vac, 3), "opp_reb_out": round(oreb, 3), "flags": flags}


def gate(leg: LegInput, now_ts: float) -> dict:
    """Timing gates G0-G3. Returns flags and action (NONE or HOLD_REQUOTE)."""
    flags: list[str] = []
    age_min = (now_ts - leg.quote_ts) / 60.0
    if age_min > QUOTE_MAX_AGE_MIN:
        flags.append("G0_STALE_QUOTE")
    news = [
        s for s in leg.statuses
        if s.stamp_ts > leg.quote_ts and s.prior10_min >= NEWS_MIN_PRIOR10 and s.player_id != leg.player_id
    ]
    if news:
        flags.append("G1_NEWS_AFTER_QUOTE")
    tdrift = sdrift = None
    if leg.dk_total_at_quote is not None and leg.dk_total_now is not None:
        tdrift = leg.dk_total_now - leg.dk_total_at_quote
    if leg.dk_spread_at_quote is not None and leg.dk_spread_now is not None:
        sdrift = leg.dk_spread_now - leg.dk_spread_at_quote
    if (tdrift is not None and abs(tdrift) >= DK_TOTAL_DRIFT) or (sdrift is not None and abs(sdrift) >= DK_SPREAD_DRIFT):
        flags.append("G2_SHARP_DRIFT")
    odds_age = None
    if leg.odds_last_update_ts is not None:
        odds_age = (now_ts - leg.odds_last_update_ts) / 60.0
        if (leg.tip_ts - now_ts) <= 90 * 60 and odds_age > ODDS_MAX_AGE_MIN_LATE:
            flags.append("G2_ODDS_FEED_STALE")
    mid = _mid(leg.bid, leg.ask)
    kal_move = None if leg.mid_t6h is None else mid - leg.mid_t6h
    if kal_move is not None and abs(kal_move) >= KAL_MOVE:
        flags.append("G3_KAL_MOVE")
        if leg.market == "assists" and leg.side == "yes" and kal_move <= -KAL_MOVE:
            flags.append("KAL_DN2_AST_YES")  # watch flag only
    settle_until = max([s.stamp_ts for s in news], default=None)
    hold = any(f in flags for f in ("G0_STALE_QUOTE", "G1_NEWS_AFTER_QUOTE", "G2_SHARP_DRIFT", "G2_ODDS_FEED_STALE"))
    if news and settle_until is not None and now_ts < settle_until + NEWS_SETTLE_MIN * 60:
        hold = True
    return {
        "flags": flags,
        "quote_age_min": round(age_min, 1),
        "kal_move_c": None if kal_move is None else round(kal_move * 100, 1),
        "dk_total_drift": tdrift,
        "dk_spread_drift": sdrift,
        "odds_last_update_age_min": None if odds_age is None else round(odds_age, 1),
        "news_after_quote": [s.__dict__ for s in news],
        "requote_not_before_ts": None if settle_until is None else settle_until + NEWS_SETTLE_MIN * 60,
        "action": "HOLD_REQUOTE" if hold else "NONE",
    }


def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def halftime_p(market: str, side: str, k: float, mean: float, s1: float, d1: float,
               drive36: float, proj_min: float, fouls_h1: int, model: str = "m1") -> Optional[float]:
    """Live re-price at half (shadow). Returns side probability or None if not live."""
    if market not in HT or s1 >= k:
        return None  # YES already won / NO already lost
    c = HT[market]
    fa = 0.8 if fouls_h1 >= 3 else 1.0
    x1 = s1 - 0.5 * mean
    xd = d1 - 0.5 * drive36 * proj_min / 36.0
    if model == "m0":
        mu = 0.5 * mean * fa
    elif model == "m1":
        mu = 0.5 * mean * fa + c["m1"][0] + c["m1"][1] * x1
    else:
        mu = 0.5 * mean * fa + c["m2"][0] + c["m2"][1] * x1 + c["m2"][2] * xd
    mu = max(mu, 0.05)
    need = k - s1
    p_yes = 1.0 - _ncdf((need - 0.5 - mu) / math.sqrt(c["phi"] * mu))
    return p_yes if side == "yes" else 1.0 - p_yes


def haircut_live(p: float) -> float:
    """Report 4.2: M1 overconfident ~1 pt at 95%+, ~5 pts at 85-90%."""
    if p >= 0.95:
        return p - 0.01
    if 0.85 <= p < 0.90:
        return p - 0.05
    return p


def shadow_row(leg: LegInput, now_ts: float, slate: str, event_id: str, live: Optional[dict] = None) -> dict:
    g = gate(leg, now_ts)
    ctx = context_flags(leg)
    flags = g["flags"] + ctx["flags"] + (["FEATURES_OK_STALE"] if leg.features_stale else [])
    return {
        "schema": SCHEMA,
        "eval_ts": now_ts,
        "slate": slate,
        "event_id": event_id,
        "ticker": leg.ticker,
        "side": leg.side,
        "market": leg.market,
        "k": leg.k,
        "player_id": leg.player_id,
        "team": leg.team,
        "opp": leg.opp,
        "tip_ts": leg.tip_ts,
        "quote_ts": leg.quote_ts,
        "quote_age_min": g["quote_age_min"],
        "bid": leg.bid,
        "ask": leg.ask,
        "mid": _mid(leg.bid, leg.ask),
        "width": round(leg.ask - leg.bid, 4),
        "mid_t6h": leg.mid_t6h,
        "kal_move_c": g["kal_move_c"],
        "news_after_quote": g["news_after_quote"],
        "vac_drv": ctx["vac_drv"],
        "opp_reb_out": ctx["opp_reb_out"],
        "drive36": leg.drive36,
        "drive36_tercile": drive_tercile(leg.drive36),
        "dk_total_drift": g["dk_total_drift"],
        "dk_spread_drift": g["dk_spread_drift"],
        "odds_last_update_age_min": g["odds_last_update_age_min"],
        "flags": flags,
        "p_leg": _mid(leg.bid, leg.ask),  # never shifted
        "live": live,
        "action": g["action"],
        "promoted": False,
    }


def _selfcheck() -> None:
    """Minimal assertions (not run in the worker session)."""
    t0 = 1_800_000_000.0
    leg = LegInput(ticker="T", side="no", market="points", k=25, player_id="1", team="AAA", opp="BBB",
                   tip_ts=t0 + 3600, quote_ts=t0 - 3 * 3600, bid=0.90, ask=0.92, mid_t6h=0.88,
                   drive36=4.0,
                   statuses=[StatusChange("2", "teammate", "NL", "Out", t0 - 600, 30, asof_drives_pg=5.0)])
    r = shadow_row(leg, t0, "2026-12-30", "E1")
    assert r["action"] == "HOLD_REQUOTE"
    assert "G0_STALE_QUOTE" in r["flags"] and "G1_NEWS_AFTER_QUOTE" in r["flags"]
    assert "VAC_DRV4" in r["flags"] and "G3_KAL_MOVE" in r["flags"]
    assert abs(r["p_leg"] - 0.91) < 1e-9 and r["promoted"] is False
    assert halftime_p("points", "yes", 20, 20.0, 20, 1, 3.0, 32, 1) is None
    p = halftime_p("points", "yes", 20, 20.0, 15, 1, 3.0, 32, 1)
    assert p is not None and 0.5 < p < 1.0


if __name__ == "__main__":
    _selfcheck()
    print("selfcheck ok")
