"""cla868.timing_shadow.v1 -- shadow-only timing and in-game-phase layer (CLA-868).

UNEXECUTED SPECIFICATION. python3 needs approval in the research runner, so
neither this module nor the tests at the bottom have been run. It reads
nothing and writes nothing on its own. A caller passes leg dicts and gets
back annotations for a shadow log. It never places, cancels or re-prices
anything, and it must not be imported by fast_parlay_placer.py or
prewarm_pool.py without Blaine's approval.

Layering: run after CLA-763's pass2_pregate (G-START-SRC, G-LIVE-ALL,
G-REBUY, G-PROT-NOSHARP) and CLA-641's live_sharp_gate. This layer adds only:
  * T-PHASE: an in-game elapsed-fraction label, with G-LIVE-EARLY as a hard
    block inside any future in-play exception path;
  * T-HORIZON: a time-to-start bucket and the selection-to-submit drift
    (telemetry only, never a block, because waiting buys no accuracy);
  * T-REQUOTE: the submit-time re-read requirement (the submit quote binds).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

GATE_VERSION = "cla868-p3"

# Typical wall-clock game length in minutes, used only for the elapsed fraction.
GAME_MIN: Dict[str, float] = {
    "nba": 140.0, "nhl": 150.0, "nfl": 195.0,
    "ncaaf": 210.0, "mlb": 170.0, "ncaab": 125.0,
}
EARLY_FRAC = 0.25          # first quarter of game time: -8.4 pp (C1), -7.8 pp forward (C3)
DRIFT_FLAG = 0.03          # |mid_submit - mid_select| >= 3c: telemetry only (B2 null)
MAX_WIDTH = 0.05           # existing 5c execution guard (CLA-781)
HORIZON_EDGES = [10, 30, 60, 120, 270, 540, 1080]  # minutes before start


@dataclass
class TimingLeg:
    ticker: str
    side: str
    sport: str
    is_prot: bool
    start_ts: Optional[float]          # trusted start (CLA-700/763: min(ESPN, Odds API), start_src_ok)
    select_ts: float                   # when the leg was chosen for the ticket/slip
    submit_ts: Optional[float]         # when the RFQ/slip is submitted (None in research)
    mid_select: Optional[float]
    mid_submit: Optional[float]
    width_submit: Optional[float]
    injury_select: Optional[str]
    injury_submit: Optional[str]


def horizon_bucket(minutes_to_start: Optional[float]) -> str:
    if minutes_to_start is None:
        return "UNKNOWN"
    if minutes_to_start < 0:
        return "IN_PLAY"
    for edge in HORIZON_EDGES:
        if minutes_to_start <= edge:
            return f"<= {edge}m"
    return "> 1080m"


def elapsed_frac(sport: str, start_ts: Optional[float], t: float) -> Optional[float]:
    if start_ts is None or t < start_ts:
        return None
    return (t - start_ts) / 60.0 / GAME_MIN.get(sport, 150.0)


def timing_annotate(leg: TimingLeg, live_ticket: bool = True) -> dict:
    t = leg.submit_ts if leg.submit_ts is not None else leg.select_ts
    flags: List[str] = []
    mts = None if leg.start_ts is None else (leg.start_ts - t) / 60.0
    hb = horizon_bucket(mts)
    fr = elapsed_frac(leg.sport, leg.start_ts, t)
    action = "PASS"
    if hb == "UNKNOWN":
        flags.append("NO_TRUSTED_START")   # CLA-763 G-START-SRC treats this as in play
        action = "BLOCK" if live_ticket else "SHADOW_ONLY"
    elif hb == "IN_PLAY":
        flags.append("G_LIVE_ALL")
        if fr is not None and fr < EARLY_FRAC:
            flags.append("G_LIVE_EARLY")  # hard block even inside a future exception path
        action = "BLOCK" if live_ticket else "SHADOW_ONLY"
    drift = None
    if leg.mid_select is not None and leg.mid_submit is not None:
        drift = leg.mid_submit - leg.mid_select
        if abs(drift) >= DRIFT_FLAG:
            flags.append("DRIFT_3C")      # telemetry: re-price on mid_submit, no boost/demote
    if leg.submit_ts is not None and leg.mid_submit is None:
        flags.append("NO_SUBMIT_QUOTE")   # T-REQUOTE: submit quote binds (CLA-778)
        if action == "PASS":
            action = "REQUOTE"
    if leg.width_submit is not None and leg.width_submit > MAX_WIDTH and action == "PASS":
        flags.append("WIDE_AT_SUBMIT")
        action = "REQUOTE"
    if leg.injury_select != leg.injury_submit:
        flags.append("NEWS_SINCE_SELECT")  # re-run the news hold; never boost on news
        if action == "PASS":
            action = "REQUOTE"
    p_leg = leg.mid_submit if leg.mid_submit is not None else leg.mid_select
    return {
        "gate_version": GATE_VERSION,
        "leg": f"{leg.ticker}:{leg.side}",
        "horizon_bucket": hb,
        "minutes_to_start": None if mts is None else round(mts, 1),
        "elapsed_frac": None if fr is None else round(fr, 3),
        "drift_select_to_submit": None if drift is None else round(drift, 4),
        "p_leg": p_leg,                    # mid at submit; no horizon calibrator (A1/B4 null)
        "action": action,
        "flags": flags,
    }


def ticket_timing_summary(rows: List[dict]) -> dict:
    """Ticket-level shadow summary. Joint p is the product of submit mids (CLA-796)."""
    ps = [r["p_leg"] for r in rows if r.get("p_leg") is not None]
    joint = math.prod(ps) if ps else None
    return {
        "gate_version": GATE_VERSION,
        "n_legs": len(rows),
        "n_block": sum(r["action"] == "BLOCK" for r in rows),
        "n_requote": sum(r["action"] == "REQUOTE" for r in rows),
        "n_live_early": sum("G_LIVE_EARLY" in r["flags"] for r in rows),
        "n_drift3c": sum("DRIFT_3C" in r["flags"] for r in rows),
        "joint_p_mid": joint,
        "min_minutes_to_start": min((r["minutes_to_start"] for r in rows
                                     if r["minutes_to_start"] is not None), default=None),
    }


# ---- tests (unexecuted) ---------------------------------------------------
def _leg(**kw) -> TimingLeg:
    base = dict(ticker="KXNBAPTSPROT-26DEC30AAABBB-AAAX1-15", side="yes", sport="nba",
                is_prot=True, start_ts=10_000.0, select_ts=10_000.0 - 270 * 60,
                submit_ts=10_000.0 - 260 * 60, mid_select=0.965, mid_submit=0.965,
                width_submit=0.02, injury_select="Available", injury_submit="Available")
    base.update(kw)
    return TimingLeg(**base)


def test_pregame_pass():
    r = timing_annotate(_leg())
    assert r["action"] == "PASS" and r["horizon_bucket"] == "<= 270m"


def test_live_early_block():
    r = timing_annotate(_leg(select_ts=10_000.0 + 20 * 60, submit_ts=10_000.0 + 20 * 60))
    assert r["action"] == "BLOCK" and "G_LIVE_EARLY" in r["flags"]


def test_live_late_still_blocked_on_live_ticket():
    r = timing_annotate(_leg(select_ts=10_000.0 + 100 * 60, submit_ts=10_000.0 + 100 * 60))
    assert r["action"] == "BLOCK" and "G_LIVE_EARLY" not in r["flags"]


def test_drift_is_telemetry_not_block():
    r = timing_annotate(_leg(mid_submit=0.93))
    assert "DRIFT_3C" in r["flags"] and r["action"] == "PASS" and r["p_leg"] == 0.93


def test_news_requote():
    r = timing_annotate(_leg(injury_submit="Questionable"))
    assert r["action"] == "REQUOTE"


def test_unknown_start_blocks():
    r = timing_annotate(_leg(start_ts=None))
    assert r["action"] == "BLOCK" and "NO_TRUSTED_START" in r["flags"]
