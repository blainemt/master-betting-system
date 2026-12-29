"""CLA-773 live/sharp/news pre-placement layer on top of the CLA-741 v2.1 gate.

RESEARCH PROTOTYPE. NOT EXECUTED in the CLA-773 session (python3 needs approval in
the architect runner). Stdlib only. Reads nothing, sends nothing, places nothing.

The layer never ADDS a leg. It returns one of:
  KEEP            leg passes v2.1 and every live check
  HOLD_REFRESH    a data source is stale; refresh it and re-run (does not drop the leg)
  BLOCK_INPLAY    effective start already reached, or no trusted clock (fail closed)
  REPRICE         submit quote differs from build quote; re-run v2.1 on the new quote
plus shadow flags that never change the action until promoted.

Thresholds are pre-registered here (CLA-773 section 5). None was fitted on outcomes.
"""

from dataclasses import dataclass, field
from typing import Optional, List

# ---- pre-registered thresholds -------------------------------------------------
KALSHI_QUOTE_MAX_AGE_S = 60          # submit-time re-read must be this fresh
REPRICE_CENTS = 0.01                 # ask moved more than 1c since build -> re-gate
STEAM_AGAINST = -0.03                # tracker mid change over 60 min (shadow only)
INJURY_SNAPSHOT_MAX_AGE_S = 15 * 60  # CLA-114: Kalshi lags ESPN 10-20 min
SHARP_SNAPSHOT_MAX_AGE_S = 10 * 60   # 5-minute Odds API feed -> allow two polls
PROT96_ASK = 0.96                    # CLA-741 F1: ask anchor, bid >= 0.30
PROT96_BID = 0.30


@dataclass
class LegState:
    ticker: str
    side: str                       # "yes" / "no"
    sport: str                      # nba nfl nhl ncaab ncaaf mlb only
    cls: str                        # v2.1 class, e.g. PROT_YES_96, PROP_CEILING_NO, TAIL_TOTAL_NO
    v21_action: str                 # CLA-741 gate741 action at build time
    now_ts: int                     # submit wall clock, epoch s (UTC)
    sched_tip_ts: Optional[int]     # league schedule
    espn_start_ts: Optional[int]    # ESPN event date / first live tape row
    oddsapi_commence_ts: Optional[int]
    ask_build: Optional[float]
    ask_submit: Optional[float]
    bid_submit: Optional[float]
    quote_submit_ts: Optional[int]  # when the submit-time order book was read
    mid_now: Optional[float]        # tracker mid now (side price)
    mid_60: Optional[float]         # tracker mid 60 min earlier
    first_wave_price: Optional[float]  # CLA-765 price memory (same slate, same contract)
    injury_snapshot_ts: Optional[int]  # our latest ESPN/official injury snapshot
    injury_public_unseen: Optional[bool]  # teammate Out/Doubtful public but not in snapshot (nk)
    sharp_snapshot_change_ts: Optional[int]  # last CHANGE time from stored snapshot diffs,
                                             # never bookmakers[].last_update (poll stamp)
    flags: List[str] = field(default_factory=list)


def effective_tip(s: LegState) -> Optional[int]:
    """Earliest of all trusted clocks (CLA-764: block from the earlier clock)."""
    clocks = [t for t in (s.sched_tip_ts, s.espn_start_ts, s.oddsapi_commence_ts) if t]
    return min(clocks) if clocks else None


def live_layer(s: LegState) -> str:
    assert s.sport in {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
    if s.v21_action != "PASS":
        return s.v21_action                     # the layer never re-admits a removed leg

    tip = effective_tip(s)
    if tip is None:
        s.flags.append("TIP_SOURCE_MISSING")
        return "BLOCK_INPLAY"                   # fail closed (CLA-741 D2)
    if s.now_ts >= tip:
        return "BLOCK_INPLAY"

    # C1 Kalshi quote freshness and reprice
    if s.ask_submit is None or s.quote_submit_ts is None or s.now_ts - s.quote_submit_ts > KALSHI_QUOTE_MAX_AGE_S:
        return "HOLD_REFRESH"
    if s.ask_build is not None and abs(s.ask_submit - s.ask_build) > REPRICE_CENTS:
        return "REPRICE"
    if s.cls == "PROT_YES_96" and (s.ask_submit < PROT96_ASK or s.bid_submit is None or s.bid_submit < PROT96_BID):
        return "REPRICE"                        # fell out of the 96c band at submit

    # C4 injury news freshness (NBA/NFL/NHL props); HOLD, do not drop
    if s.cls in {"PROT_YES_96", "PROP_CEILING_NO"} and s.sport in {"nba", "nfl", "nhl"}:
        if s.injury_snapshot_ts is None or s.now_ts - s.injury_snapshot_ts > INJURY_SNAPSHOT_MAX_AGE_S:
            return "HOLD_REFRESH"
        if s.injury_public_unseen:
            s.flags.append("NEWS_PUBLIC_UNSEEN")  # shadow: kept-set cell -2.5 (SE 5.3), null

    # C3 sharp-book staleness for game-line boosters
    if s.cls in {"TAIL_TOTAL_NO", "ALT_SPREAD_NO"}:
        if s.sharp_snapshot_change_ts is None:
            s.flags.append("SHARP_BLIND")
        elif s.now_ts - s.sharp_snapshot_change_ts > SHARP_SNAPSHOT_MAX_AGE_S:
            s.flags.append("SHARP_STALE")      # shadow; CLA-643: mid absorbs the DK move

    # C2 steam (shadow only; the 0.90 mid floor already drops these on history)
    if s.mid_now is None or s.mid_60 is None:
        s.flags.append("STEAM_BLIND")
    elif s.mid_now - s.mid_60 <= STEAM_AGAINST:
        s.flags.append("STEAM_AGAINST")

    # C5 price memory (CLA-765): probability used for the ticket is min(current, first wave)
    if s.first_wave_price is not None and s.ask_submit - s.first_wave_price > 0.0199:
        s.flags.append("REBUY_AFTER_RISE")
    return "KEEP"


def p_leg(s: LegState) -> Optional[float]:
    """Probability carried into p_ticket. *PROT 96c+ uses the ask (CLA-741 F1)."""
    if s.ask_submit is None:
        return None
    p = s.ask_submit
    if s.first_wave_price is not None:
        p = min(p, s.first_wave_price)
    return p


if __name__ == "__main__":
    base = dict(ticker="KXNBAREBPROT-26DEC23XXXYYY-PLAYER7-8", side="yes", sport="nba",
                cls="PROT_YES_96", v21_action="PASS", now_ts=1_000_000,
                sched_tip_ts=1_003_600, espn_start_ts=None, oddsapi_commence_ts=1_003_000,
                ask_build=0.97, ask_submit=0.97, bid_submit=0.93, quote_submit_ts=999_990,
                mid_now=None, mid_60=None, first_wave_price=None,
                injury_snapshot_ts=999_500, injury_public_unseen=False,
                sharp_snapshot_change_ts=None)
    assert live_layer(LegState(**base)) == "KEEP"
    assert live_layer(LegState(**{**base, "now_ts": 1_003_100, "quote_submit_ts": 1_003_090,
                                  "injury_snapshot_ts": 1_003_000})) == "BLOCK_INPLAY"
    assert live_layer(LegState(**{**base, "ask_submit": 0.95})) == "REPRICE"
    assert live_layer(LegState(**{**base, "injury_snapshot_ts": 990_000})) == "HOLD_REFRESH"
    assert live_layer(LegState(**{**base, "sched_tip_ts": None, "oddsapi_commence_ts": None})) == "BLOCK_INPLAY"
    print("cla773 live layer fixtures ok")
