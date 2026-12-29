#!/usr/bin/env python3
"""CLA-611 NBA-10 live/sharp gate prototype (shadow only, NEVER EXECUTED in the authoring runner).

Implements report sections 9.1-9.4: pregame gate (staleness, news, shadow flags),
halftime model probability (FT state logged with zero weight), post-mortem miss tag.
Pure functions; no network, no database, no order placement. Probability anchor is
always the last Kalshi mid; nothing here shifts p for live use.

Run `python3 cla611_ft_live_gate.py --selftest` before trusting any output.
"""
from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, field, asdict
from typing import Optional

SCHEMA = "cla611.nba10.live.v1"

# Thresholds fixed in the report (section 9.2)
MAX_QUOTE_AGE_MIN = 360
MAX_WIDTH = 0.05
MAX_DK_AGE_MIN = 15
NEWS_WAIT_MIN = 20
V1_MID = 0.90
V1_USG = 0.25
L3_MOVE = 0.02
L3_STINGY = -0.08
HT_W0, HT_WZ = -0.002, -1.072   # A0 weights, fitted Dec 3-14 (ht_wf611.json)
HT_PTS_CARRY = 0.106            # h2 points per h1 points surprise (z 5.0)
FT_PCT = 0.78


@dataclass
class Leg:
    ticker: str
    side: str                      # "yes" or "no"
    rung: int
    ask: float
    bid: float
    quote_age_min: float
    first_mid_t6h: Optional[float] = None
    dk_total_open: Optional[float] = None
    dk_total_now: Optional[float] = None
    dk_age_min: Optional[float] = None
    opp_ft_allow_log: Optional[float] = None
    ft_dep: Optional[float] = None
    usg_twin: Optional[float] = None
    ctg_captured_utc: Optional[str] = None
    out_pts_vac: float = 0.0
    news_after_quote: bool = False
    minutes_since_news: Optional[float] = None
    pts_mean: Optional[float] = None
    fta_mean: Optional[float] = None
    min_mean: Optional[float] = None

    @property
    def mid(self) -> float:
        return (self.ask + self.bid) / 2 if self.bid > 0 else self.ask

    @property
    def width(self) -> float:
        return self.ask - self.bid


@dataclass
class GateResult:
    gate: str
    p_leg: float
    flags: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    kalshi_mv: Optional[float] = None
    dk_total_mv: Optional[float] = None


def ctg_attached(captured_utc: Optional[str], t_eval_utc: str) -> bool:
    """CLA-237 guard: vendor snapshot only if captured strictly before evaluation."""
    return captured_utc is not None and captured_utc < t_eval_utc


def gate_pregame(leg: Leg) -> GateResult:
    res = GateResult(gate="PASS", p_leg=leg.mid)
    if leg.first_mid_t6h is not None:
        res.kalshi_mv = round(leg.mid - leg.first_mid_t6h, 4)
    if leg.dk_total_open is not None and leg.dk_total_now is not None:
        if leg.dk_age_min is not None and leg.dk_age_min > MAX_DK_AGE_MIN:
            res.flags.append("DK_STALE")
        else:
            res.dk_total_mv = leg.dk_total_now - leg.dk_total_open
    # G1 staleness
    if leg.quote_age_min > MAX_QUOTE_AGE_MIN:
        res.gate = "REQUOTE"
        res.reasons.append("quote_age")
    if leg.width > MAX_WIDTH + 1e-9:
        res.gate = "REQUOTE"
        res.reasons.append("width")
    # G2 news
    if leg.news_after_quote:
        res.gate = "REQUOTE"
        res.reasons.append("news_after_quote")
        if leg.minutes_since_news is not None and leg.minutes_since_news < NEWS_WAIT_MIN:
            res.reasons.append("news_wait")
    # G3 V1 shadow veto
    if (leg.side == "yes" and leg.mid >= V1_MID and leg.usg_twin is not None
            and leg.usg_twin >= V1_USG):
        res.flags.append("V1_HIGH_USG_FLOOR")
        if res.gate == "PASS":
            res.gate = "SHADOW_VETO"
    # G4 L3 shadow lead (NO ceilings are banned live; log only)
    if (leg.side == "no" and res.kalshi_mv is not None and res.kalshi_mv >= L3_MOVE - 1e-9
            and leg.opp_ft_allow_log is not None and leg.opp_ft_allow_log <= L3_STINGY):
        res.flags.append("L3_NO_UP_STINGY")
    return res


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def halftime_p_over(rung: int, h1_pts: int, pts_mean: float) -> float:
    """P(final points >= rung) at halftime. FT state deliberately unused (weight 0)."""
    need = rung - h1_pts
    if need <= 0:
        return 1.0
    surprise = h1_pts - pts_mean / 2
    mu2 = max(0.0, pts_mean / 2 + HT_PTS_CARRY * surprise)
    z = (need - 0.5 - mu2) / math.sqrt(mu2 + 1)
    p = _sig(HT_W0 + HT_WZ * z)
    # 80-90 band was 85.4 rated vs 75.0 hit: continuous, monotone tent shrink,
    # 0 at 0.75 and 0.95, -0.10 at 0.85 (flat at 0.75 across 0.75-0.85).
    if abs(p - 0.85) < 0.10:
        p = p - 0.10 * (1 - abs(p - 0.85) / 0.10)
    return p


def postmortem_tag(rung: int, pts: int, fta: int, ftm: int, minutes: float,
                   pts_mean: float, fta_mean: float, min_mean: float) -> str:
    """Section 8 order: minutes, then FG shooting, then FT shortfall."""
    short = rung - pts
    if short <= 0:
        return "HIT"
    if min_mean - minutes >= 5:
        return "MINUTES"
    fg_pts = pts - ftm
    fg_mean = pts_mean - fta_mean * FT_PCT
    ft_gap = fta_mean * FT_PCT - ftm
    if fg_pts >= fg_mean and ft_gap >= short:
        return "FT_SHORTFALL"
    return "SHOOTING"


def shadow_row(leg: Leg, t_eval_utc: str, phase: str = "pregame", **ids) -> dict:
    g = gate_pregame(leg)
    row = {
        "schema": SCHEMA, "t_eval_utc": t_eval_utc, "phase": phase,
        "ticker": leg.ticker, "side": leg.side, "rung": leg.rung,
        "last_mid": round(leg.mid, 4), "ask": leg.ask, "bid": leg.bid,
        "width": round(leg.width, 4), "quote_age_min": leg.quote_age_min,
        "first_mid_t6h": leg.first_mid_t6h, "kalshi_mv": g.kalshi_mv,
        "dk_total_open": leg.dk_total_open, "dk_total_now": leg.dk_total_now,
        "dk_total_mv": g.dk_total_mv, "dk_age_min": leg.dk_age_min,
        "opp_ft_allow_log": leg.opp_ft_allow_log, "ft_dep": leg.ft_dep,
        "usg_twin": leg.usg_twin,
        "ctg_attached": ctg_attached(leg.ctg_captured_utc, t_eval_utc),
        "ctg_captured_utc": leg.ctg_captured_utc,
        "out_pts_vac": leg.out_pts_vac, "news_after_quote": leg.news_after_quote,
        "p_leg": round(g.p_leg, 4), "p_live_model": None,
        "flags": g.flags, "gate": g.gate, "reasons": g.reasons,
        "result": None, "graded_utc": None,
    }
    row.update(ids)
    return row


def _selftest() -> int:
    fails = 0

    def check(name, cond):
        nonlocal fails
        if not cond:
            fails += 1
            print("FAIL", name)

    base = dict(ticker="T", rung=20, ask=0.92, bid=0.90, quote_age_min=30)
    g = gate_pregame(Leg(side="yes", **base))
    check("pass", g.gate == "PASS" and abs(g.p_leg - 0.91) < 1e-9)
    g = gate_pregame(Leg(side="yes", **{**base, "quote_age_min": 400}))
    check("stale", g.gate == "REQUOTE" and "quote_age" in g.reasons)
    g = gate_pregame(Leg(side="yes", **{**base, "bid": 0.85}))
    check("width", g.gate == "REQUOTE")
    g = gate_pregame(Leg(side="yes", usg_twin=0.27, **base))
    check("v1", g.gate == "SHADOW_VETO" and "V1_HIGH_USG_FLOOR" in g.flags)
    g = gate_pregame(Leg(side="yes", usg_twin=0.27, news_after_quote=True, minutes_since_news=5, **base))
    check("news beats v1", g.gate == "REQUOTE" and "news_wait" in g.reasons)
    g = gate_pregame(Leg(side="no", first_mid_t6h=0.88, opp_ft_allow_log=-0.1, **base))
    check("l3", "L3_NO_UP_STINGY" in g.flags and g.gate == "PASS")
    g = gate_pregame(Leg(side="yes", dk_total_open=228, dk_total_now=231, dk_age_min=30, **base))
    check("dk stale", "DK_STALE" in g.flags and g.dk_total_mv is None)
    check("ht decided", halftime_p_over(20, 21, 20.0) == 1.0)
    p_hi = halftime_p_over(20, 16, 20.0)
    p_lo = halftime_p_over(20, 6, 20.0)
    check("ht monotone", p_hi > p_lo and 0 < p_lo < 1)
    check("pm hit", postmortem_tag(20, 22, 6, 5, 34, 20, 5, 33) == "HIT")
    check("pm minutes", postmortem_tag(20, 12, 2, 2, 24, 20, 5, 33) == "MINUTES")
    check("pm ft", postmortem_tag(20, 18, 2, 1, 33, 20, 6, 33) == "FT_SHORTFALL")
    check("pm shooting", postmortem_tag(20, 12, 6, 5, 33, 20, 5, 33) == "SHOOTING")
    row = shadow_row(Leg(side="yes", ctg_captured_utc="2026-12-26T20:00:00Z", **base), "2026-12-26T19:00:00Z")
    check("ctg guard", row["ctg_attached"] is False and row["schema"] == SCHEMA)
    json.dumps(row)
    print("selftest", "ok" if fails == 0 else f"{fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    for line in sys.stdin:
        d = json.loads(line)
        t_eval = d.pop("t_eval_utc")
        ids = {k: d.pop(k) for k in ("game_id", "player_id", "team", "opp", "slate_date") if k in d}
        print(json.dumps(shadow_row(Leg(**d), t_eval, **ids)))
