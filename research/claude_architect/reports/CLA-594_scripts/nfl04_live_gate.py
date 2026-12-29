"""CLA-594 prototype: NFL-04 (time-to-throw x opponent pressure) live/sharp integration gate.

SHADOW ONLY. Emits schema cla594.nfl04.live.v1 rows. Never changes a probability that a
placer uses; never vetoes on the pressure tag (CLA-130/220/315/409/594 all null). Its jobs:
  G0  freshness: feed ages (sharp odds, injury report, live tape) inside limits, else UNVERIFIED.
  G1  QB re-key: the CLA-220 tags are QB-specific; if the listed starter changed after the tag was
      built, or a QB-news line jump is seen, the tag is stale -> recompute or null it.
  G2  steam refresh: if the offence implied team total (player legs) or the game total/spread
      (tail and alt legs) moved past a threshold since the leg's probability timestamp, the leg
      must be re-quoted (fresh Kalshi mid) before placement. Refresh, not shift (CLA-114).
  G3  live: in-game NFL legs are UNMODELED (research/live_game/LIVE_LEG_STATUS.md); pressure
      state is logged only.
Stdlib only. All times are UTC ISO strings ending in Z.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional

SCHEMA = "cla594.nfl04.live.v1"

# thresholds (frozen for the shadow period; see report section 6)
SHARP_MAX_AGE_MIN = 10.0        # Pinnacle (or sharp family) book_last_update age at decision time
CONSENSUS_MAX_AGE_MIN = 30.0    # matches prebet_audit SHARP_STALE_MIN = 30
INJURY_MAX_AGE_MIN = 90.0       # matches prebet_audit INJURY_STALE_MIN = 90
TAPE_MAX_AGE_S = 120.0          # live tape row age (45 s cadence; two missed polls)
ITT_REFRESH_PTS = 1.0           # offence implied team total move that forces a re-quote of player legs
TOTAL_REFRESH_PTS = 1.5         # game total move that forces a re-quote of tail-total legs
SPREAD_REFRESH_PTS = 1.0        # spread move that forces a re-quote of alt-spread legs
QB_NEWS_JUMP_PTS = 2.5          # single-poll consensus spread jump treated as possible QB news
MIN_QB_GAMES = 3                # starter games (15+ attempts) needed to keep a hold/pressure tag

PLAYER_FAMS = {"qb", "rec", "rush", "sack_under"}
TAIL_FAMS = {"total_tail", "team_total_tail"}
SPREAD_FAMS = {"alt_spread"}


def _dt(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def _age_min(ts: Optional[str], now: datetime) -> Optional[float]:
    d = _dt(ts)
    return None if d is None else (now - d).total_seconds() / 60.0


def implied_team_total(total: float, home_spread: float, is_home: bool) -> float:
    """home_spread uses book sign (negative = home favoured)."""
    return total / 2 - home_spread / 2 if is_home else total / 2 + home_spread / 2


@dataclass
class LineState:
    ts: str                  # snapshot time
    home_spread: float
    total: float
    sharp_book_last_update: Optional[str] = None
    consensus_ts: Optional[str] = None


@dataclass
class Leg:
    ticker: str
    side: str                # "yes"/"no"
    fam: str                 # see *_FAMS
    offence: Optional[str]   # team code for player legs, None for game legs
    is_home: Optional[bool]
    prob_ts: str             # when the leg's probability/mid was taken
    p_leg: float             # mid (the leg probability per CLA-274) at prob_ts
    prot: bool = False
    tag_qb_id: Optional[str] = None      # starter id used when the CLA-220 tag was built
    tag: Optional[str] = None            # CLEAN / NEUTRAL / RISK / SVH etc. (shadow)
    in_game: bool = False


@dataclass
class Context:
    now: str
    listed_qb_id: Optional[str]          # current listed starter for the leg's offence
    listed_qb_games: int                 # his qualifying games in the CLA-220 window
    injury_report_ts: Optional[str]
    line_at_prob: Optional[LineState]
    line_now: Optional[LineState]
    max_poll_jump_since_prob: float = 0.0   # largest single-poll consensus spread jump since prob_ts
    tape_row_age_s: Optional[float] = None
    tape_score_mismatch: bool = False


@dataclass
class GateRow:
    schema: str
    ticker: str
    fam: str
    side: str
    prot: bool
    decision_used: bool
    g0_freshness: str
    g0_reasons: list = field(default_factory=list)
    g1_qb_rekey: str = "OK"
    g2_refresh: str = "NO_MOVE"
    g2_move_pts: Optional[float] = None
    g3_live: str = "PREGAME"
    tag_out: Optional[str] = None
    action: str = "NONE"


def evaluate(leg: Leg, ctx: Context) -> GateRow:
    now = _dt(ctx.now)
    row = GateRow(schema=SCHEMA, ticker=leg.ticker, fam=leg.fam, side=leg.side, prot=leg.prot,
                  decision_used=False, g0_freshness="FRESH", tag_out=leg.tag)
    # G0 freshness
    reasons = []
    ln = ctx.line_now
    if ln is None:
        reasons.append("no_sharp_line")
    else:
        a = _age_min(ln.sharp_book_last_update, now)
        if a is None or a > SHARP_MAX_AGE_MIN:
            reasons.append(f"sharp_age_min={None if a is None else round(a, 1)}")
        c = _age_min(ln.consensus_ts or ln.ts, now)
        if c is None or c > CONSENSUS_MAX_AGE_MIN:
            reasons.append(f"consensus_age_min={None if c is None else round(c, 1)}")
    ia = _age_min(ctx.injury_report_ts, now)
    if ia is None or ia > INJURY_MAX_AGE_MIN:
        reasons.append(f"injury_age_min={None if ia is None else round(ia, 1)}")
    if leg.in_game:
        if ctx.tape_row_age_s is None or ctx.tape_row_age_s > TAPE_MAX_AGE_S:
            reasons.append("tape_stale")
        if ctx.tape_score_mismatch:
            reasons.append("tape_score_mismatch")
    if reasons:
        row.g0_freshness = "UNVERIFIED"
        row.g0_reasons = reasons
    # G1 QB re-key (player legs and sack-unders carry QB-specific tags)
    if leg.fam in PLAYER_FAMS and leg.tag is not None:
        if ctx.listed_qb_id is None:
            row.g1_qb_rekey = "UNKNOWN_STARTER"
            row.tag_out = None
        elif leg.tag_qb_id != ctx.listed_qb_id:
            if ctx.listed_qb_games >= MIN_QB_GAMES:
                row.g1_qb_rekey = "REKEY_REQUIRED"
            else:
                row.g1_qb_rekey = "NO_QB_HISTORY"
            row.tag_out = None
        elif ctx.max_poll_jump_since_prob >= QB_NEWS_JUMP_PTS:
            row.g1_qb_rekey = "CHECK_QB_NEWS"
    # G2 steam refresh
    lp = ctx.line_at_prob
    if lp is not None and ln is not None:
        if leg.fam in PLAYER_FAMS and leg.offence is not None and leg.is_home is not None:
            mv = implied_team_total(ln.total, ln.home_spread, leg.is_home) - implied_team_total(lp.total, lp.home_spread, leg.is_home)
            thr = ITT_REFRESH_PTS
        elif leg.fam in TAIL_FAMS:
            mv = ln.total - lp.total
            thr = TOTAL_REFRESH_PTS
        elif leg.fam in SPREAD_FAMS:
            mv = ln.home_spread - lp.home_spread
            thr = SPREAD_REFRESH_PTS
        else:
            mv, thr = 0.0, float("inf")
        row.g2_move_pts = round(mv, 2)
        if abs(mv) >= thr:
            row.g2_refresh = "REQUOTE_REQUIRED"
    # G3 live
    if leg.in_game:
        row.g3_live = "UNMODELED_LOG_ONLY"
    # action (advisory text only; decision_used stays False in shadow)
    if row.g0_freshness == "UNVERIFIED":
        row.action = "REFRESH_FEEDS"
    if row.g2_refresh == "REQUOTE_REQUIRED" or row.g1_qb_rekey in ("REKEY_REQUIRED", "CHECK_QB_NEWS"):
        row.action = "REQUOTE_AND_RETAG"
    if row.g1_qb_rekey in ("NO_QB_HISTORY", "UNKNOWN_STARTER") and row.action == "NONE":
        row.action = "DROP_TAG"
    if leg.in_game:
        row.action = "LOG_ONLY"
    return row


def to_dict(row: GateRow) -> dict:
    return asdict(row)
